from pathlib import Path

from statlens.common import core
from statlens.common.core import ReasoningError, as_json, words
from statlens.common.input_spec import DESIGN_CARD, RANGE_SUBSET

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompt"
PROMPT_FILE = PROMPT_DIR / "describe-study.md"
MAX_TEXT = 4000
AGAIN = "try again, or go on without it"
# the code finds this one itself: the metadata column that names the samples of the matrix
NOT_ASKED = {"sample_id_column"}

# the questions of the form by key, in its order: a column is judged before what depends on it
FIELDS = {}
for section in DESIGN_CARD["sections"]:
    for field in section["fields"]:
        FIELDS[field["key"]] = field
ORDER = list(FIELDS)


def load_prompt():
    return core.load_prompt(PROMPT_FILE)


def _when(f):
    parts = []
    if f.get("needs_column"):
        parts.append(f"{f['needs_column']} names a metadata column")
    if f.get("needs_selection"):
        parts.append(f'{f["needs_selection"]} has columns selected (not its "none" answer)')
    condition = f.get("show_if")
    if condition:
        parts.append(f"{condition['field']} is “{condition['equals']}”")
    if not parts:
        return None
    return "; ".join(parts)


def _answer(f):
    kind = f["type"]
    if kind == "select":
        return "one of the options, written exactly"
    if kind == "text":
        return "a string"
    if kind == "column":
        answer = "a metadata column written exactly as in the metadata"
        if f.get("special"):
            answer += " or one of the special answers"
        return answer
    if kind == "levels":
        return (f'{{"<level of {f["needs_column"]}>": "<what it means>"}} '
                "for the levels the DESCRIPTION explains; "
                f"a single string instead if the column has more than {f.get('max_levels', 12)} levels")
    if kind == "level":
        return f"one level of {f['needs_column']}, written exactly as in the metadata"
    if kind == "subset":
        return ('{"column": "<metadata column>", "values": ["<value>", ...]} '
                "with the values written exactly as in the metadata")
    if kind == "columns":
        return f'["<metadata column>", ...], or ["{f["none_option"]}"] alone'
    if kind == "column_notes":
        if f.get("with_type"):
            types = ", ".join(f["with_type"])
            note = '{"<column>": {"meaning": "<text>", "type": "<one of ' + types + '>"}}'
        else:
            note = '{"<column>": "<text>"}'
        return note + f" for the columns selected in {f['needs_selection']}"
    return "a string"


def questions():
    out = []
    for section in DESIGN_CARD["sections"]:
        for field in section["fields"]:
            if field["key"] in NOT_ASKED:
                continue
            question = {"key": field["key"], "section": section["number"], "label": field["label"],
                        "type": field["type"], "answer": _answer(field)}
            for key in ("options", "special"):
                if field.get(key):
                    question[key] = field[key]
            if field.get("none_option"):
                question["none_option"] = field["none_option"]
            when = _when(field)
            if when:
                question["when"] = when
            if field.get("hint"):
                question["help"] = field["hint"]
            out.append(question)
    return out


def sample_column(header, body, sample_ids):
    wanted = set(sample_ids)
    best = None
    hits = 0
    for i, name in enumerate(header):
        values = set()
        for row in body:
            if i < len(row):
                values.add(row[i])
        n = len(values & wanted)
        if n > hits:
            best = name
            hits = n
    return best


def _levels(header, body, col):
    i = header.index(col)
    levels = set()
    for row in body:
        if i < len(row) and row[i] != "":
            levels.add(row[i])
    return levels


def _applies(f, values, header):
    if f.get("needs_column") and values.get(f["needs_column"]) not in header:
        return False

    selection = f.get("needs_selection")
    if selection:
        chosen = values.get(selection)
        if not isinstance(chosen, list) or not chosen:
            return False
        if FIELDS[selection].get("none_option") in chosen:
            return False

    condition = f.get("show_if")
    if condition and values.get(condition["field"]) != condition["equals"]:
        return False
    return True


def _check(f, value, values, header, body, sample_col):
    kind = f["type"]

    if kind == "select":
        if isinstance(value, str) and value in f["options"]:
            return value, None
        return None, f"“{value}” is not one of its options"

    if kind == "text":
        if not isinstance(value, str) or not value.strip():
            return None, "the text is empty"
        return value.strip()[:MAX_TEXT], None

    if kind == "column":
        if isinstance(value, str) and (value in header or value in f.get("special", [])):
            return value, None
        return None, f"“{value}” is not a column of metadata.tsv"

    if kind == "level":
        col = values[f["needs_column"]]
        if not isinstance(value, str) or value not in _levels(header, body, col):
            return None, f"“{value}” is not a level of “{col}”"
        if value == values.get(f.get("exclude")):
            return None, "the comparison group and the reference group must differ"
        return value, None

    if kind == "levels":
        col = values[f["needs_column"]]
        levels = _levels(header, body, col)
        if len(levels) > f.get("max_levels", 12):
            if isinstance(value, str) and value.strip():
                return value.strip()[:MAX_TEXT], None
            return None, f"“{col}” has too many levels to describe one by one: one text is expected"
        if not isinstance(value, dict):
            return None, "one meaning per level is expected"

        described = {}
        left_out = []
        for level, meaning in value.items():
            if level in levels and isinstance(meaning, str) and meaning.strip():
                described[level] = meaning.strip()
            else:
                left_out.append(str(level))
        if not described:
            return None, f"no level of “{col}” is described"
        if left_out:
            return described, f"left out: {', '.join(left_out)} (not a described level of “{col}”)"
        return described, None

    if kind == "subset":
        col = None
        if isinstance(value, dict):
            col = value.get("column")
        if col not in header:
            return None, "the subset needs one column of metadata.tsv"
        levels = _levels(header, body, col)
        if not 1 <= len(levels) <= f.get("max_values", 30):
            return None, f"“{col}” has no value or too many distinct values to subset by"

        raw = value.get("values")
        if not isinstance(raw, list):
            raw = []
        keep = []
        left_out = []
        for one in raw:
            if str(one) in levels:
                keep.append(str(one))
            else:
                left_out.append(str(one))
        if not keep:
            return None, f"none of the values is a value of “{col}”"
        if left_out:
            return {"column": col, "values": keep}, f"left out: {', '.join(left_out)}"
        return {"column": col, "values": keep}, None

    if kind == "columns":
        if not isinstance(value, list):
            return None, "a list of columns is expected"
        for col in value:
            if not isinstance(col, str):
                return None, "a list of columns is expected"

        none = f["none_option"]
        if none in value:
            if len(value) == 1:
                return [none], None
            return None, f"“{none}” cannot be combined with columns"

        # the columns that already have another role, or are chosen in the sibling question
        taken = set()
        for role in f.get("exclude_roles", []):
            taken.add(values.get(role))
        taken.add(sample_col)
        sibling = values.get(f.get("exclude_columns"))
        if isinstance(sibling, list):
            taken.update(sibling)

        # a column named twice counts once
        cols = []
        left_out = []
        for col in value:
            if col in cols or col in left_out:
                continue
            if col in header and col not in taken:
                cols.append(col)
            else:
                left_out.append(col)
        if not cols:
            return None, ("none of the columns can be used here "
                          "(not a metadata column, or already used for another role)")
        if left_out:
            return cols, (f"left out: {', '.join(left_out)} "
                          "(not a metadata column, or already used for another role)")
        return cols, None

    if kind == "column_notes":
        if not isinstance(value, dict):
            return None, "one note per column is expected"
        chosen = values[f["needs_selection"]]
        notes = {}
        left_out = []
        for col, note in value.items():
            if col not in chosen:
                left_out.append(col)
            elif f.get("with_type"):
                if isinstance(note, dict):
                    meaning = note.get("meaning")
                    column_type = note.get("type")
                else:
                    meaning = note
                    column_type = None
                if isinstance(meaning, str) and meaning.strip():
                    if column_type not in f["with_type"]:
                        column_type = ""
                    notes[col] = {"meaning": meaning.strip(), "type": column_type}
                else:
                    left_out.append(col)
            elif isinstance(note, str) and note.strip():
                notes[col] = note.strip()
            else:
                left_out.append(col)
        if not notes:
            return None, "no note belongs to a selected column"
        if left_out:
            return notes, f"left out: {', '.join(left_out)}"
        return notes, None

    return None, "unknown kind of question"


def validate(res, header, body, description, sample_col):
    fields = res.get("fields")
    if not isinstance(fields, dict):
        raise core.reject_reply(["fields must be an object"], str(res)[:4000], again=AGAIN)

    accepted = {}
    values = {}
    dropped = []
    text = words(description)

    def drop(key, why):
        if key in FIELDS:
            label = FIELDS[key]["label"]
        else:
            label = key
        dropped.append({"key": key, "label": label, "why": why})

    for key in fields:
        if key not in FIELDS:
            drop(key, "not a question of the Design card")
        elif key in NOT_ASKED:
            drop(key, "the code finds it")

    for key in ORDER:
        if key in NOT_ASKED:
            continue
        entry = fields.get(key)
        if not isinstance(entry, dict):
            continue
        value = entry.get("value")
        if value in (None, "", [], {}):
            continue

        field = FIELDS[key]
        if not _applies(field, values, header):
            drop(key, "it does not apply, given the answers before it")
            continue

        # no words, no answer
        evidence = entry.get("evidence")
        if not isinstance(evidence, str) or not words(evidence):
            drop(key, "no words of the description are given for it")
            continue
        if words(evidence) not in text:
            drop(key, "the words given for it are not in the description")
            continue

        kept, why = _check(field, value, values, header, body, sample_col)
        if why:
            drop(key, why)
        if kept is None:
            continue
        accepted[key] = {"value": kept, "evidence": evidence.strip()}
        values[key] = kept

    # the two groups go together
    pairs = (("comparison_group", "reference_group"), ("reference_group", "comparison_group"))
    for one, other in pairs:
        if one in accepted and other not in accepted:
            drop(one, "the comparison group and the reference group go together")
            accepted.pop(one)
            values.pop(one)

    # a subset needs its definition
    if values.get("analysis_sample_range") == RANGE_SUBSET and "subset_definition" not in accepted:
        drop("analysis_sample_range", "a subset was named but could not be used")
        accepted.pop("analysis_sample_range")
        values.pop("analysis_sample_range")

    return accepted, dropped


def generate(matrix_file, metadata_raw, description, backend):
    text = core.description_text(description)
    if not text:
        raise ReasoningError(400, "empty_description", "There is nothing to read",
                             "Write a description of the study first.")
    system, user_tmpl, version = load_prompt()
    header, body, meta_text = core.read_metadata(metadata_raw)
    mx = core.read_matrix(matrix_file)
    sample_col = sample_column(header, body, mx["sample_ids"])

    # no answers yet: the facts of the two files alone
    facts = core.file_facts({}, header, body, mx)
    facts["matrix_sample_id_column"] = sample_col

    blocks = {
        "DESCRIPTION_TEXT": text,
        "QUESTIONS_JSON": as_json(questions()),
        "FILE_FACTS_JSON": as_json(facts),
        "METADATA_TSV": core.metadata_text(meta_text),
    }
    messages = core.build_messages(system, user_tmpl, blocks)

    raw = core.ask(messages, backend)
    res = core.extract_json_object(raw, "fields")
    if res is None:
        raise core.reject_reply(["the reply contains no JSON object with fields"], raw, again=AGAIN)
    accepted, dropped = validate(res, header, body, text, sample_col)
    notes = str(res.get("notes") or "").strip()[:600]
    return {"ok": True, "fields": accepted, "dropped": dropped, "notes": notes,
            "run": core.run_info(version, backend)}
