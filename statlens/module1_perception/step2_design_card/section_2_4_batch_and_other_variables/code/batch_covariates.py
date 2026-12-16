from pathlib import Path

from statlens.common import core, design_checks
from statlens.common.core import as_json, primary_for_prompt, selection, subject_for_prompt
from statlens.common.input_spec import NO_BATCH, NO_OTHER, REVIEW_VERDICT_IDS as VERDICTS

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompt"
PROMPT_FILE = PROMPT_DIR / "batch-covariates.md"
ROLES = ("batch", "covariate")


def load_prompt():
    return core.load_prompt(PROMPT_FILE)


def chosen(answers):
    return {"batch": design_checks.chosen(answers, "batch_columns", NO_BATCH),
            "covariates": design_checks.chosen(answers, "relevant_variable_columns", NO_OTHER)}


def _review(name, part, want, errors):
    if not isinstance(part, dict):
        errors.append(f"{name} must be an object")
        return None
    items = part.get("columns")
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        errors.append(f"{name}.columns must be a list of objects")
        return None

    by_col = {}
    for item in items:
        col = item.get("column")
        if col in by_col:
            errors.append(f"{name}.columns lists {col!r} twice")
        elif col not in want:
            errors.append(f"{name}.columns lists {col!r}, which the user did not choose")
        else:
            by_col[col] = item

    missing = []
    for col in want:
        if col not in by_col:
            missing.append(repr(col))
    if missing:
        errors.append(f"{name}.columns is missing {', '.join(missing)}")

    for col, item in by_col.items():
        verdict = item.get("verdict")
        if verdict not in VERDICTS:
            errors.append(f"{name}.{col}: verdict must be one of {', '.join(VERDICTS)}; got {verdict!r}")
        if not str(item.get("explanation") or "").strip():
            errors.append(f"{name}.{col}: explanation is empty")
    if not str(part.get("summary") or "").strip():
        errors.append(f"{name}.summary is empty")
    if errors:
        return None

    reviewed = []
    for col in want:
        item = by_col[col]
        reviewed.append({"column": col, "verdict": item["verdict"],
                         "explanation": str(item["explanation"]).strip()})
    return {"items": reviewed, "summary": str(part["summary"]).strip()}


def validate(res, want, header, roles, checks):
    errors = []
    for key in ("batch", "covariates"):
        if key not in res:
            errors.append(f"missing key: {key}")
    if errors:
        return None, errors, []

    batch = _review("batch", res["batch"], want["batch"], errors)
    covs = _review("covariates", res["covariates"], want["covariates"], errors)
    if errors:
        return None, errors, []

    # columns the model thinks were missed: kept only with an unchosen column, a role and a reason
    warns = []
    missed = []
    extra = res.get("possibly_missed") or []
    if not isinstance(extra, list):
        extra = []
    for m in extra:
        ok = (isinstance(m, dict) and m.get("column") in header and m.get("column") not in roles
              and m.get("role") in ROLES and str(m.get("reason") or "").strip())
        if ok:
            missed.append({"column": m["column"], "role": m["role"], "reason": str(m["reason"]).strip()})
        else:
            warns.append(f"a possibly_missed note was left out because it does not name an unchosen "
                         f"metadata column with a role and a reason: {m!r}")

    # the code found a problem with a column and the model still says it fits
    problems = set()
    for finding in checks.get("findings", []):
        if finding["severity"] == "problem" and finding["column"]:
            problems.add(finding["column"])
    for part in (batch, covs):
        for item in part["items"]:
            if item["verdict"] == "fits" and item["column"] in problems:
                warns.append(f"{item['column']}: the model says it fits, but the design checks found a "
                             f"problem with it (see the design checks)")

    return {"batch": batch, "covariates": covs, "possibly_missed": missed}, [], warns


def generate(matrix_file, metadata_raw, answers, card, primary, subject, backend):
    primary = primary_for_prompt(primary)
    subject = subject_for_prompt(subject)
    want = chosen(answers)
    system, user_tmpl, version = load_prompt()
    st = core.study(matrix_file, metadata_raw, answers)
    checks = design_checks.analyse(answers, st["header"], st["rows"], primary, subject)

    blocks = {"DESIGN_CARD_JSON": as_json(card), "SELECTION_JSON": as_json(selection(answers)),
              "PRIMARY_CONTRAST_JSON": as_json(primary), "SUBJECT_DEPENDENCE_JSON": as_json(subject),
              "FILE_FACTS_JSON": as_json(st["facts"]), "DESIGN_CHECKS_JSON": as_json(checks),
              "METADATA_TSV": st["meta_text"]}
    messages = core.build_messages(system, user_tmpl, blocks)
    raw = core.ask(messages, backend)
    res = core.extract_json_object(raw, "batch")
    if res is None:
        raise core.reject_reply(["the reply contains no JSON object with batch"], raw)

    # the columns that already have a role or were chosen
    structure = st["facts"]["design_structure"]
    roles = set(want["batch"]) | set(want["covariates"])
    for key in ("sample_id_column", "group_column", "time_column", "subject_column"):
        if structure[key]:
            roles.add(structure[key])

    review, errors, warns = validate(res, want, st["header"], roles, checks)
    if errors:
        raise core.reject_reply(errors, raw)

    batch = {"selected": want["batch"]}
    batch.update(review["batch"])
    covariates = {"selected": want["covariates"]}
    covariates.update(review["covariates"])
    return {"ok": True,
            "batch": batch,
            "covariates": covariates,
            "possibly_missed": review["possibly_missed"],
            "design_checks": design_checks.summarise(checks),
            "warnings": warns,
            "run": core.run_info(version, backend)}
