import csv
import os
import re
import secrets
import shutil
import signal
import subprocess
import threading
import time
from pathlib import Path

from statlens.api.config import config_path
from statlens.common.core import ReasoningError

from . import analysis_code

LOG_FILE = "run.log"
KEEP_RUNS = 20
TAIL_BYTES = 64 * 1024
PREVIEW_ROWS = 100
MAX_SCRIPT_BYTES = 1_000_000
RUN_ID = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{4}$")
# environment variables that are not passed on to R
SECRET_NAME = re.compile(r"API_?KEY|SECRET|TOKEN|PASSW", re.I)
EXTRA_PLACES = ("/usr/local/bin", "/opt/homebrew/bin", "/usr/bin",
                "/Library/Frameworks/R.framework/Resources/bin")
INSTALL_HINT = ("Install R from https://cran.r-project.org, then DESeq2 from R: "
                "install.packages('BiocManager'); BiocManager::install('DESeq2'). "
                "To use another R, set STATLENS2_RSCRIPT to its Rscript.")


def timeout_seconds():
    try:
        return max(1, int(os.environ.get("STATLENS2_RUN_TIMEOUT", "3600")))
    except ValueError:
        return 3600


def runs_dir():
    return config_path().parent / "runs"


def rscript():
    given = os.environ.get("STATLENS2_RSCRIPT")
    if given:
        if os.access(given, os.X_OK):
            return given
        return None
    found = shutil.which("Rscript")
    if found:
        return found
    for place in EXTRA_PLACES:
        path = Path(place) / "Rscript"
        if os.access(path, os.X_OK):
            return str(path)
    return None


_R_PROBE = ('cat(R.version.string, "\\n", sep = ""); '
            'for (p in c("DESeq2", "glmGamPoi")) cat(p, if (nzchar(system.file(package = p))) '
            'as.character(packageVersion(p)) else "-", "\\n")')
_r_cache = None


def r_status(refresh=False):
    global _r_cache
    if _r_cache is not None and not refresh:
        return _r_cache

    exe = rscript()
    if not exe:
        out = {"ok": False,
               "problem": "Rscript was not found, so the script cannot be run here.",
               "hint": INSTALL_HINT}
    else:
        try:
            probe = subprocess.run([exe, "-e", _R_PROBE], capture_output=True, text=True, timeout=60,
                                   stdin=subprocess.DEVNULL)
            lines = probe.stdout.strip().splitlines()
            # after the first line, one "package version" pair per line
            versions = {}
            for line in lines[1:]:
                words = line.split()
                if len(words) == 2:
                    versions[words[0]] = words[1]
            if probe.returncode != 0 or not lines:
                raise RuntimeError((probe.stderr or "R did not start").strip().splitlines()[-1])
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
            return {"ok": False, "problem": f"R did not start: {e}", "hint": INSTALL_HINT}

        deseq2 = versions.get("DESeq2")
        if deseq2 in (None, "-"):
            deseq2 = None
        glmgampoi = versions.get("glmGamPoi")
        if glmgampoi in (None, "-"):
            glmgampoi = None
        out = {"ok": deseq2 is not None, "r": lines[0], "path": exe, "deseq2": deseq2, "glmgampoi": glmgampoi}
        if not out["ok"]:
            out["problem"] = f"{lines[0]} is installed, but not the DESeq2 package."
            out["hint"] = INSTALL_HINT

    _r_cache = out
    return out


class Run:
    def __init__(self, id, dir, proc, started, timeout, ended=None, status="running", cancelled=False,
                 returncode=None, lock=None):
        self.id = id
        self.dir = dir
        self.proc = proc
        self.started = started
        self.timeout = timeout
        self.ended = ended
        # running, ok, failed, cancelled or timeout
        self.status = status
        self.cancelled = cancelled
        self.returncode = returncode
        if lock is None:
            lock = threading.Lock()
        self.lock = lock


_runs = {}
_start_lock = threading.Lock()


def _env():
    env = {}
    for name, value in os.environ.items():
        if not SECRET_NAME.search(name):
            env[name] = value
    # an app started from the Finder has no locale
    if not (env.get("LC_ALL") or env.get("LANG")):
        env["LANG"] = "en_US.UTF-8"
    return env


def _kill(run):
    # no process groups on this system: stop R itself
    if not hasattr(os, "killpg"):
        run.proc.kill()
        return
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(os.getpgid(run.proc.pid), sig)
        except (ProcessLookupError, PermissionError, OSError):
            return
        try:
            run.proc.wait(timeout=3)
            return
        except subprocess.TimeoutExpired:
            continue


def _watch(run):
    try:
        rc = run.proc.wait(timeout=run.timeout)
        timed_out = False
    except subprocess.TimeoutExpired:
        _kill(run)
        rc = run.proc.returncode
        timed_out = True

    with run.lock:
        run.ended = time.time()
        run.returncode = rc
        if timed_out:
            run.status = "timeout"
        elif run.cancelled:
            run.status = "cancelled"
        elif rc == 0:
            run.status = "ok"
        else:
            run.status = "failed"


def running():
    for run in _runs.values():
        if run.status == "running":
            return run
    return None


def current():
    run = running()
    if run:
        return run.id
    return None


def _prune():
    def by_name(path):
        return path.name

    folders = []
    for path in runs_dir().iterdir():
        if path.is_dir() and RUN_ID.match(path.name):
            folders.append(path)
    folders.sort(key=by_name)

    for path in folders[:-KEEP_RUNS]:
        still_running = path.name in _runs and _runs[path.name].status == "running"
        if not still_running:
            shutil.rmtree(path, ignore_errors=True)
            _runs.pop(path.name, None)


def start(code, counts, metadata):
    exe = rscript()
    if not exe:
        raise ReasoningError(400, "r_missing", "R is not installed",
                             r_status()["problem"] + " " + INSTALL_HINT)
    if not code.strip():
        raise ReasoningError(400, "empty_script", "There is no script to run", "The editor is empty.")
    if len(code.encode("utf-8")) > MAX_SCRIPT_BYTES:
        raise ReasoningError(400, "script_too_large", "The script is too large",
                             "A script over 1 MB is not run here.")

    with _start_lock:
        if running():
            raise ReasoningError(409, "run_in_progress", "A run is already in progress",
                                 "Wait for it to finish, or cancel it, before starting another.")
        run_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}"
        folder = runs_dir() / run_id
        folder.mkdir(parents=True)

        # the two tables the script reads, and the script exactly as it was sent
        (folder / analysis_code.METADATA_FILE).write_bytes(metadata)
        with open(folder / analysis_code.COUNTS_FILE, "wb") as out:
            shutil.copyfileobj(counts, out, 1024 * 1024)
        (folder / analysis_code.SCRIPT_FILE).write_text(code, encoding="utf-8")

        # R runs in a process group of its own, so that it can be stopped with what it started
        with open(folder / LOG_FILE, "wb") as log:
            proc = subprocess.Popen([exe, analysis_code.SCRIPT_FILE], cwd=folder, env=_env(),
                                    stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                    start_new_session=True)
        run = Run(run_id, folder, proc, time.time(), timeout_seconds())
        _runs[run_id] = run
        threading.Thread(target=_watch, args=(run,), daemon=True).start()
        _prune()

    return {"ok": True, "run_id": run_id}


def _get(run_id):
    run = None
    if RUN_ID.match(run_id or ""):
        run = _runs.get(run_id)
    if run is None:
        raise ReasoningError(404, "no_such_run", "There is no such run",
                             "It may belong to an earlier session of the app.")
    return run


def _tail(path):
    size = path.stat().st_size
    with open(path, "rb") as f:
        f.seek(max(0, size - TAIL_BYTES))
        data = f.read()
    return data.decode("utf-8", errors="replace"), size > TAIL_BYTES


def _table(path):
    if not path.exists():
        return None
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f)
        columns = next(reader, [])
        rows = []
        n = 0
        for row in reader:
            if n < PREVIEW_ROWS:
                rows.append(row)
            n += 1
    return {"columns": columns, "rows": rows, "n_rows": n, "shown": len(rows)}


def status(run_id):
    run = _get(run_id)
    with run.lock:
        state = run.status
        rc = run.returncode
        ended = run.ended
    log, truncated = _tail(run.dir / LOG_FILE)

    # the files of the run, without the two tables it read
    inputs = {analysis_code.COUNTS_FILE, analysis_code.METADATA_FILE}
    files = []
    for path in sorted(run.dir.iterdir()):
        if path.is_file() and path.name not in inputs:
            files.append({"name": path.name, "size": path.stat().st_size})

    elapsed = (ended or time.time()) - run.started
    out = {"ok": True, "run_id": run_id, "status": state, "returncode": rc, "elapsed": elapsed,
           "log": log, "log_truncated": truncated, "files": files, "timeout": run.timeout,
           "folder": str(run.dir), "results": None}
    if state == "ok":
        all_ = _table(run.dir / analysis_code.RESULT_FILES[0])
        sig = _table(run.dir / analysis_code.RESULT_FILES[1])
        out["results"] = {"all": all_, "significant": sig}
    return out


def cancel(run_id):
    run = _get(run_id)
    with run.lock:
        if run.status != "running":
            return {"ok": True, "status": run.status}
        run.cancelled = True
    _kill(run)
    return {"ok": True, "status": "cancelling"}


def file_path(run_id, name):
    run = _get(run_id)
    path = run.dir / name
    is_input = name in (analysis_code.COUNTS_FILE, analysis_code.METADATA_FILE)
    if Path(name).name != name or not path.is_file() or is_input:
        raise ReasoningError(404, "no_such_file", "There is no such file",
                             f"The run has no file {name!r} to download.")
    return path


def stop_all():
    for run in list(_runs.values()):
        if run.status == "running":
            run.cancelled = True
            _kill(run)
