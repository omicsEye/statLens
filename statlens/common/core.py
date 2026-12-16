import codecs
import csv
import io
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone

from statlens.api.llm import LLMError, LLMLengthError, chat_reply
from statlens.common.input_spec import PRIMARY_CONTRASTS, RANGE_SUBSET, SUBJECT_LABELS

MAX_METADATA_ROWS = 200
# the most characters of the study description that are read
MAX_DESCRIPTION = 20000
# the budget of a first try, and the most a retry after a cut-off reply asks for
MAX_TOKENS = 4096
MAX_TOKENS_CAP = 16384
TIMEOUT = 120.0
# what R reads as a missing value: the na.strings of the step 7 script, in this order
MISSING_VALUES = ("", "NA", "N/A", "NaN", "nan", "NULL", "null")
MISSING = frozenset(MISSING_VALUES)


class ReasoningError(Exception):

    def __init__(self, status, error_type, title, message, raw=""):
        super().__init__(message)
        self.status = status
        self.payload = {"ok": False, "error_type": error_type, "error_title": title,
                        "error_message": message, "error_raw": raw or message}


# prompts

def load_prompt(path):
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        message = (f"Expected the prompt file at {path}. It is read from the prompt folder "
                   f"of its step, next to the step's code folder.")
        raise ReasoningError(500, "prompt_missing", "A reasoning prompt is missing",
                             message, str(e)) from None

    system = re.search(r"^```system\n(.*?)\n```$", text, re.S | re.M)
    user = re.search(r"^```user\n(.*?)\n```$", text, re.S | re.M)
    version = re.search(r"^Prompt version: (\S+?)\.?$", text, re.M)
    if not (system and user and version):
        message = (f"{path.name} must hold one ```system block, one ```user block and a "
                   f"'Prompt version:' line.")
        raise ReasoningError(500, "prompt_invalid", "A reasoning prompt cannot be read", message)
    return system.group(1), user.group(1), version.group(1)


def build_messages(system, user_tmpl, blocks):
    def fill(match):
        return blocks.get(match.group(1), match.group(0))

    user = re.sub(r"\{\{(\w+)\}\}", fill, user_tmpl)
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def as_json(value):
    return json.dumps(value, ensure_ascii=False, indent=1)


# what a model is told about the primary contrast in force; nothing else of it is sent
PRIMARY_KEYS = ("source", "primary_contrast", "comparison", "null_hypothesis", "alternative_hypothesis")


def primary_for_prompt(primary):
    known = {contrast["id"] for contrast in PRIMARY_CONTRASTS}
    if not isinstance(primary, dict) or primary.get("primary_contrast") not in known:
        raise ReasoningError(400, "bad_request", "The primary contrast is missing",
                             "This needs the primary contrast of step 2 (2.6), complete.")
    out = {}
    for key in PRIMARY_KEYS:
        out[key] = primary.get(key)
    return out


# what a model is told about the subject dependence in force; nothing else of it is sent
SUBJECT_KEYS = ("source", "subject_dependence", "subject", "subject_term")


def subject_for_prompt(subject):
    if not isinstance(subject, dict) or subject.get("subject_dependence") not in SUBJECT_LABELS:
        raise ReasoningError(400, "bad_request", "The subject dependence is missing",
                             "This needs the subject dependence of step 2 (2.7), complete.")
    out = {}
    for key in SUBJECT_KEYS:
        out[key] = subject.get(key)
    return out


def selection(answers):
    keys = ("batch_columns", "batch_meanings", "relevant_variable_columns",
            "variable_meanings", "prespecified_adjustment_requirements")
    out = {}
    for key in keys:
        out[key] = answers.get(key)
    return out


def description_text(description):
    text = (description or "").strip()
    if len(text) > MAX_DESCRIPTION:
        raise ReasoningError(400, "description_too_long", "The description is too long",
                             f"The description has {len(text)} characters; "
                             f"{MAX_DESCRIPTION} is the most that is read.")
    return text


def words(text):
    text = re.sub(r"\s+", " ", text or "")
    return text.strip().lower()


def text_of(x):
    if isinstance(x, str):
        return x.strip()
    return ""


# the two uploaded files

# stripped from the ends of a value: spaces and tabs, as R's read.delim(strip.white = TRUE) does.
# A no-break space stays, as it does in R.
BLANK = " \t"


def _bad_file(name, why):
    return ReasoningError(400, "bad_file", f"{name} cannot be read", why)


def _matrix_lines(fileobj):
    fileobj.seek(0)
    text = codecs.getreader("utf-8-sig")(fileobj)
    for row in csv.reader(text, delimiter="\t"):
        if any(cell.strip(BLANK) for cell in row):
            yield row


def read_matrix(fileobj):
    header = None
    n_features = 0
    examples = []
    try:
        for row in _matrix_lines(fileobj):
            if header is None:
                header = [cell.strip(BLANK) for cell in row]
                continue
            n_features += 1
            if len(examples) < 3:
                examples.append(row[0].strip(BLANK))
    except (UnicodeDecodeError, csv.Error) as e:
        raise _bad_file("omics_feature_matrix", f"not a UTF-8 tab-separated table ({e})") from None

    if header is None or len(header) < 2 or n_features < 1:
        raise _bad_file("omics_feature_matrix",
                        "expected a gene-ID column, the sample columns, then one row per gene")
    return {"feature_id_column": header[0], "sample_ids": header[1:],
            "n_features": n_features, "feature_id_examples": examples}


def matrix_rows(fileobj):
    first = True
    for row in _matrix_lines(fileobj):
        if first:
            first = False
            continue
        yield row


def matrix_of(sample_ids):
    ids = [str(s) for s in sample_ids]
    return {"sample_ids": ids, "feature_id_column": "", "n_features": 0, "feature_id_examples": []}


def read_metadata(raw):
    try:
        text = raw.decode("utf-8-sig")
        rows = []
        for row in csv.reader(io.StringIO(text), delimiter="\t"):
            cells = [cell.strip(BLANK) for cell in row]
            if any(cells):
                rows.append(cells)
    except (UnicodeDecodeError, csv.Error) as e:
        raise _bad_file("metadata", f"not a UTF-8 tab-separated table ({e})") from None

    if len(rows) < 2 or len(rows[0]) < 2:
        raise _bad_file("metadata", "expected a header row and one row per sample")

    # two columns with the same name are refused: a name must say which column every step reads
    named = Counter(rows[0])
    repeated = []
    for name, n in named.items():
        if n > 1:
            if not name:
                repeated.append(f"{n} columns have no name")
            else:
                repeated.append(f"{n} columns are named “{name}”")
    if repeated:
        raise _bad_file("metadata", "every column needs a name of its own, and " + "; ".join(repeated)
                        + ". Rename them and upload the file again.")
    return rows[0], rows[1:], text


def metadata_text(text):
    lines = []
    for line in text.splitlines():
        if line.strip():
            lines.append(line)

    n = len(lines) - 1
    if n <= MAX_METADATA_ROWS:
        return "\n".join(lines)

    # the header and the first 20 rows
    shown = lines[:21]
    shown.append(f"... ({n - 20} more rows omitted; FILE FACTS cover all analysed rows)")
    return "\n".join(shown)


# FILE FACTS

# a number as R's as.numeric reads one: ASCII digits, a sign, a point and an exponent.
# Python's float() also takes "1_000", "inf" and other Unicode digits, which R reads as NA.
NUMBER = r"[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?"
_NUMBER = re.compile(rf"[ \t]*{NUMBER}[ \t]*")


def is_num(v):
    if not _NUMBER.fullmatch(v):
        return False
    return math.isfinite(float(v))


def number(v):
    if is_num(v):
        return float(v)
    return None


def plain_number(x):
    if x.is_integer() and abs(x) < 1e15:
        return int(x)
    return x


def levels_in_order(values):
    if values and all(is_num(v) for v in values):
        return sorted(set(values), key=float)
    return sorted(set(values))


def subject_key(subject_id, row):
    if subject_id not in MISSING:
        return subject_id
    return f"\0row{row}"


def subjects(ids):
    out = {}
    for i, subject_id in enumerate(ids):
        key = subject_key(subject_id, i)
        if key not in out:
            out[key] = []
        out[key].append(i)
    return out


def _level_key(v):
    if is_num(v):
        return (0, float(v), v)
    return (1, 0.0, v)


def summarise_column(values, max_levels=12):
    present = []
    for v in values:
        if v not in MISSING:
            present.append(v)
    counts = Counter(present)

    out = {"n_missing": len(values) - len(present), "n_unique": len(counts)}
    if values and len(counts) == len(values):
        out["kind"] = "unique_per_row"
        return out

    numeric = bool(present) and all(is_num(v) for v in present)
    if numeric:
        out["kind"] = "numeric"
        nums = [float(v) for v in present]
        out["min"] = plain_number(min(nums))
        out["max"] = plain_number(max(nums))
        order = sorted(counts, key=float)
    else:
        out["kind"] = "categorical"

        def by_count(level):
            return (-counts[level], level)

        order = sorted(counts, key=by_count)

    if len(counts) <= max_levels:
        levels = {}
        for level in order:
            levels[level] = counts[level]
        out["levels"] = levels
    return out


def select_rows(answers, header, body, mx):
    at = {}
    for i, name in enumerate(header):
        at[name] = i

    def cell(row, name):
        if at[name] < len(row):
            return row[at[name]]
        return ""

    sample_col = answers.get("sample_id_column")
    if not (isinstance(sample_col, str) and sample_col in at):
        sample_col = None

    mat_samples = mx["sample_ids"]
    duplicates = []
    for sample_id, n in Counter(mat_samples).items():
        if n > 1:
            duplicates.append(sample_id)
    mat = {
        "feature_id_column": mx["feature_id_column"],
        "n_features": mx["n_features"],
        "n_samples": len(mat_samples),
        "feature_id_examples": mx["feature_id_examples"],
        "duplicate_sample_ids": sorted(duplicates),
    }

    rows = body
    kept = {"metadata_rows": len(body)}
    if sample_col:
        in_mat = set(mat_samples)
        in_meta = set()
        for row in body:
            in_meta.add(cell(row, sample_col))
        mat["sample_ids_found_in_metadata"] = len(in_mat & in_meta)
        mat["sample_ids_not_in_metadata"] = sorted(in_mat - in_meta)[:10]
        mat["metadata_samples_not_in_matrix"] = sorted(in_meta - in_mat)[:10]

        found = []
        for row in rows:
            if cell(row, sample_col) in in_mat:
                found.append(row)
        rows = found
        kept["found_in_matrix"] = len(rows)

    if answers.get("analysis_sample_range") == RANGE_SUBSET:
        sub = answers.get("subset_definition")
        values = []
        if isinstance(sub, dict):
            for v in sub.get("values") or []:
                values.append(str(v))
        if not isinstance(sub, dict) or sub.get("column") not in at or not values:
            raise ReasoningError(
                400, "bad_subset", "The sample subset cannot be applied",
                "The Design card asks for a subset, but its column is not in metadata.tsv "
                "or it names no values.")

        subset = []
        for row in rows:
            if cell(row, sub["column"]) in values:
                subset.append(row)
        rows = subset
        kept["subset"] = f"{sub['column']} = {', '.join(values)}"
        kept["kept_by_subset"] = len(rows)

    kept["analysed"] = len(rows)
    if not rows:
        raise ReasoningError(
            400, "no_samples", "No samples to analyse",
            "No metadata row is left after matching the matrix samples and applying the subset.")
    return rows, mat, kept


def file_facts(answers, header, body, mx):
    rows, mat, kept = select_rows(answers, header, body, mx)
    return _facts(answers, header, rows, mat, kept)


def _facts(answers, header, rows, mat, kept):
    at = {}
    for i, name in enumerate(header):
        at[name] = i

    def cell(row, name):
        if at[name] < len(row):
            return row[at[name]]
        return ""

    def column_for(key):
        name = answers.get(key)
        if isinstance(name, str) and name in at:
            return name
        return None

    sample_col = column_for("sample_id_column")
    group_col = column_for("main_condition_variable")
    time_col = column_for("time_variable")
    subj_col = column_for("biological_unit_id_column")

    cols = {}
    for name in header:
        cols[name] = [cell(row, name) for row in rows]

    structure = {"sample_id_column": sample_col, "group_column": group_col,
                 "time_column": time_col, "subject_column": subj_col}

    if group_col and time_col:
        # how many analysed samples each group has at each time point
        cells = {}
        for g, t in zip(cols[group_col], cols[time_col]):
            if g not in MISSING and t not in MISSING:
                if g not in cells:
                    cells[g] = Counter()
                cells[g][t] += 1

        times = set()
        for counts in cells.values():
            for t in counts:
                times.add(t)
        times = sorted(times, key=_level_key)

        table = {}
        for g in sorted(cells):
            table[g] = {}
            for t in times:
                table[g][t] = cells[g][t]
        structure["group_by_time_counts"] = table

    if subj_col:
        rows_of = subjects(cols[subj_col])
        structure["n_subjects"] = len(rows_of)

        sizes = Counter()
        for indexes in rows_of.values():
            sizes[len(indexes)] += 1
        samples_per_subject = {}
        for size, n in sorted(sizes.items()):
            samples_per_subject[str(size)] = n
        structure["samples_per_subject"] = samples_per_subject

        if group_col:
            per_group = Counter()
            in_more_than_one_group = 0
            for indexes in rows_of.values():
                groups = set()
                for i in indexes:
                    groups.add(cols[group_col][i])
                for g in groups:
                    per_group[g] += 1
                if len(groups) > 1:
                    in_more_than_one_group += 1
            structure["subjects_per_group"] = dict(sorted(per_group.items()))
            structure["subjects_in_more_than_one_group"] = in_more_than_one_group

        if time_col:
            all_times = set(cols[time_col])
            with_every_time_point = 0
            for indexes in rows_of.values():
                times_of_subject = set()
                for i in indexes:
                    times_of_subject.add(cols[time_col][i])
                if times_of_subject == all_times:
                    with_every_time_point += 1
            structure["subjects_with_every_time_point"] = with_every_time_point

    # the levels of the group and time columns are always listed: the decisions rest on them
    columns = {}
    for name, values in cols.items():
        if name in (group_col, time_col):
            max_levels = 50
        else:
            max_levels = 12
        columns[name] = summarise_column(values, max_levels)

    return {
        "analysed_samples": kept,
        "omics_feature_matrix": mat,
        "metadata": {"n_rows": len(rows), "columns": columns},
        "design_structure": structure,
    }


def study(matrix_file, metadata_raw, answers):
    header, body, text = read_metadata(metadata_raw)
    mx = read_matrix(matrix_file)
    rows, mat, kept = select_rows(answers, header, body, mx)
    facts = _facts(answers, header, rows, mat, kept)
    return {"facts": facts, "meta_text": metadata_text(text), "header": header, "rows": rows}


# the model

def ask(messages, backend, max_tokens=MAX_TOKENS, timeout=TIMEOUT):
    endpoint, model, api_key = backend
    first = max_tokens
    budget = max_tokens
    for attempt in (1, 2):
        try:
            return chat_reply(endpoint, messages, model, api_key, timeout, budget)
        except LLMLengthError:
            bigger = min(budget * 2, MAX_TOKENS_CAP)
            if attempt == 2 or bigger <= budget:
                retried = ""
                if budget != first:
                    retried = f" (after a retry; the first try had {first})"
                raise ReasoningError(
                    502, "reply_too_long", "The model's reply was cut off",
                    f"The reply was cut off at {budget} tokens{retried}. "
                    f"A model that thinks before it answers spends the same budget on its thinking: "
                    f"try again, or use a model that answers more briefly.") from None
            budget = bigger
        except LLMError as e:
            # the API refused the bigger budget
            if attempt == 2 and "max_tokens" in str(e).lower():
                raise ReasoningError(
                    502, "reply_too_long", "The model's reply was cut off",
                    f"The reply was cut off at {first} tokens, and the API does not accept a longer "
                    f"reply ({budget}): {e}") from None
            raise ReasoningError(502, "llm_unavailable", "The model did not answer", str(e)) from None
    raise AssertionError("unreachable")


def run_info(version, backend):
    now = datetime.now(timezone.utc)
    return {"prompt_version": version, "model": backend[1], "time_utc": now.isoformat(timespec="seconds")}


def extract_json_object(text, key):
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", t).strip()

    try:
        obj = json.loads(t)
        if isinstance(obj, dict):
            return obj
        return None
    except json.JSONDecodeError:
        pass

    # an object counts only when it holds `key`, so an inner fragment of the answer is never returned
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", t):
        try:
            obj, end = decoder.raw_decode(t[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and key in obj:
            return obj
    return None


def reject_reply(res_errors, raw, again="generate again"):
    message = "; ".join(res_errors) + f" — {again}."
    return ReasoningError(502, "invalid_model_reply", "The model's answer did not follow the format",
                          message, raw=(raw or "")[:4000])
