import json
import math
import re
import statistics
import unicodedata
from collections import Counter
from itertools import combinations
from pathlib import Path

from statlens.common import core
from statlens.common.core import MISSING, NUMBER, ReasoningError, as_json, is_num, matrix_of, select_rows, subject_key, text_of, words
from statlens.common.design_checks import ComparisonCheck
from statlens.common.input_spec import DATA_CONTEXT, DESIGN_CARD, NO_BATCH, NO_OTHER, PRIMARY_CONTRASTS, PRIMARY_LABELS, ROLE_FIELDS, SUBJECT_LABELS, YES
from statlens.module1_perception.step2_design_card.code import derive_axes
from statlens.module1_perception.step2_design_card.code.study import Study

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompt"

# the two buttons: the list each fills, its notes, its "none" answer, and the other list
KINDS = {
    "batch": {"list": "batch_columns", "notes": "batch_meanings", "none": NO_BATCH, "typed": False,
              "other": "relevant_variable_columns", "other_none": NO_OTHER,
              "other_label": "Relevant variable columns", "prompt": PROMPT_DIR / "suggest-batch.md"},
    "variables": {"list": "relevant_variable_columns", "notes": "variable_meanings", "none": NO_OTHER,
                  "typed": True, "other": "batch_columns", "other_none": NO_BATCH,
                  "other_label": "Batch columns", "prompt": PROMPT_DIR / "suggest-variables.md"},
}

# a column with more values than this is not counted value by value
MAX_LEVELS = 12
MAX_MEANING = 1000
# the fewest characters the quoted words of a proposed variable have; fewer when they are Chinese,
# Japanese or Korean, where one character is a word
MIN_EVIDENCE = 10
MIN_EVIDENCE_CJK = 4
TYPES = ("Categorical", "Continuous")
ROLE_NAMES = {"sample_id_column": "the Sample ID column (2.1)",
              "main_condition_variable": "the group column (2.1)",
              "time_variable": "the time column (2.1)",
              "biological_unit_id_column": "the subject column (2.3)"}
AGAIN = "suggest again, or choose the columns yourself"
# how the reason of a column the model leaves out starts, and what the page makes of it
TAGS = {"[NEEDS_REVIEW]": "needs_review", "[NOT_FOR_THIS_STEP]": "not_for_this_step"}

# what the model does not read: the answers of the two lists and the data context (2.5)
NOT_READ = {"batch_columns", "batch_meanings", "relevant_variable_columns", "variable_meanings"}
for field in DATA_CONTEXT:
    NOT_READ.add(field["key"])

# the answers of the card that the user writes in their own words
FREE_TEXT = set()
for section in DESIGN_CARD["sections"]:
    for field in section["fields"]:
        if field["type"] in ("text", "levels") and field["key"] not in NOT_READ:
            FREE_TEXT.add(field["key"])

# the facts only the variables are judged on
VARIABLE_FACTS = ("group_difference", "time_point_difference", "cell_difference")
# how a group by time cell is named: "KO × 24"
CELL = " × "
USES = {c["id"]: c["uses"] for c in PRIMARY_CONTRASTS}
# what the primary term of each primary contrast compares, and the facts that describe it
FACTORS = {"GT": ("group", "time", "cell"), "TC": ("time",), "MG": ("group",), "BG": ("group",), "OOS": ()}
DIFFERENCE = {"group": "group_difference", "time": "time_point_difference", "cell": "cell_difference"}
SPLITS = {"group": "splits_groups", "time": "splits_time_points", "cell": "splits_group_time_cells"}
LEVELS = {"group": "groups", "time": "time_points", "cell": "cells"}

# how the values of a column are written; a number is in ASCII digits, as R reads it
_WORD = r"(?:[^\W\d_]|[µμ%°])[\w%°/.^-]*"
_UNIT_TEXT = rf"{_WORD}(?: [^\W\d_][\w%°/.^-]*){{0,2}}"
# 45 years, 3.5ng/ul, 25%
_UNIT = re.compile(rf"^({NUMBER})\s*({_UNIT_TEXT})$")
# 3,2 or 1,000, with or without a unit
_COMMA = re.compile(rf"^[-+]?[0-9]+(?:,[0-9]+)*(?:\s*({_UNIT_TEXT}))?$")
# 2021-03-04 10:30, 2021/03/04, 04/03/2021, 4-Mar-2021, Mar 4, 2021
_DATES = [
    re.compile(r"^[0-9]{4}-[0-9]{1,2}(?:-[0-9]{1,2})?(?:[ T][0-9]{1,2}:[0-9]{2}(?::[0-9]{2})?)?$"),
    re.compile(r"^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$"),
    re.compile(r"^[0-9]{1,2}[/.][0-9]{1,2}[/.][0-9]{2,4}$"),
    re.compile(r"^[0-9]{1,2}[- ][A-Za-z]{3,9}[- ][0-9]{2,4}$"),
    re.compile(r"^[A-Za-z]{3,9}\.? [0-9]{1,2},? [0-9]{4}$"),
]
# "age: 45", as in the characteristics of GEO
_KEY = re.compile(r"^([^\W\d_][^:]{0,39}?):(?!//)[ \t]*(.*)$")
_CJK = re.compile("[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\u8c48-\ufaff]")


def load_prompt(kind):
    return core.load_prompt(KINDS[kind]["prompt"])


def _plain(v):
    return unicodedata.normalize("NFKC", v).strip()


def _unit(v):
    m = _UNIT.match(v)
    if not m:
        return None
    number = float(m.group(1))
    if not math.isfinite(number):
        return None
    return number, m.group(2)


def _inner(v):
    m = _KEY.match(_plain(v))
    if not m:
        return None
    return m.group(2).strip()


def _number_form(v):
    if is_num(v):
        return "number"
    w = _plain(v)
    if is_num(w):
        return "number_in_other_characters"
    if _unit(w):
        return "number_with_unit"
    if "," in w and _COMMA.match(w):
        return "number_with_comma"
    return None


def _format(present):
    if all(is_num(v) for v in present):
        return {"format": "number"}

    plain = [_plain(v) for v in present]
    if all(is_num(w) for w in plain):
        return {"format": "number_in_other_characters"}

    units = [_unit(w) for w in plain]
    if None not in units:
        by_unit = Counter()
        for number, unit in units:
            by_unit[unit.lower()] += 1
        if len(by_unit) == 1:
            return {"format": "number_with_unit", "unit": units[0][1]}
        return {"format": "number_with_units", "units": dict(by_unit.most_common())}

    commas = []
    for w in plain:
        m = _COMMA.match(w)
        if m:
            commas.append(m)
    if len(commas) == len(plain) and any("," in w for w in plain):
        comma_units = set()
        every_has_unit = True
        for m in commas:
            if m.group(1):
                comma_units.add(m.group(1).lower())
            else:
                every_has_unit = False
        if len(comma_units) <= 1 and (not comma_units or every_has_unit):
            if comma_units:
                return {"format": "number_with_comma", "unit": commas[0].group(1)}
            return {"format": "number_with_comma"}

    for pattern in _DATES:
        if all(pattern.match(w) for w in plain):
            return {"format": "date"}

    keys = []
    for w in plain:
        m = _KEY.match(w)
        if m:
            keys.append(m.group(1).strip())
        else:
            keys.append(None)
    if None not in keys and len({k.lower() for k in keys}) == 1:
        # "age: NA" and "age:" hold no value
        inner = []
        for v in present:
            x = _inner(v)
            if x not in MISSING:
                inner.append(x)
        key = Counter(keys).most_common(1)[0][0]
        if inner:
            return {"format": "key_value", "key": key, "inner": _format(inner)}
        return {"format": "key_value", "key": key, "inner": {"format": "text"}}

    forms = [_number_form(v) for v in present]
    numbers = []
    others = []
    for v, form in zip(present, forms):
        if form:
            numbers.append(v)
        else:
            others.append(v)
    # most are numbers, a few are not
    if 2 * len(numbers) > len(present) and len(set(numbers)) >= 2:
        number_forms = sorted({form for form in forms if form})
        other_values = dict(Counter(others).most_common(5))
        return {"format": "mixed", "number_forms": number_forms, "other_values": other_values}

    return {"format": "text"}


def _reader(fmt):
    if fmt["format"] == "key_value":
        inner = _reader(fmt["inner"])
        if not inner:
            return None

        def read_inner(v):
            x = _inner(v)
            if x in MISSING:
                return None
            return inner(x)

        return read_inner

    if fmt["format"] == "number":
        return float

    if fmt["format"] == "number_in_other_characters":
        def read_plain(v):
            return float(_plain(v))

        return read_plain

    if fmt["format"] == "number_with_unit":
        def read_unit(v):
            found = _unit(_plain(v))
            if found is None:
                return None
            return found[0]

        return read_unit

    return None


def _like_an_identifier(fmt):
    if fmt["format"] == "text":
        return True
    return fmt["format"] == "key_value" and fmt["inner"]["format"] == "text"


def _round(x):
    if float(x).is_integer():
        return int(x)
    return float(f"{x:.4g}")


def _numbers(values, read):
    numbers = []
    for v in values:
        x = read(v)
        if x is not None:
            numbers.append(x)
    return numbers


def _in_order(counts, read):
    def by_number(v):
        x = read(v)
        return (x is None, x or 0, v)

    def by_count(v):
        return (-counts[v], v)

    if read:
        return sorted(counts, key=by_number)
    return sorted(counts, key=by_count)


def _sets(values, by, levels):
    parent = {}

    def root(x):
        if x not in parent:
            parent[x] = x
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for v, b in zip(values, by):
        if v not in MISSING and b not in MISSING:
            value_root = root(("value", v))
            level_root = root(("level", b))
            parent[level_root] = value_root

    # a level where the column has no value is in no set
    joined = {}
    for b in levels:
        if ("level", b) in parent:
            top = root(("level", b))
            if top not in joined:
                joined[top] = []
            joined[top].append(b)

    if len(joined) > 1:
        return list(joined.values())
    return []


def _spread(values, by, levels, order, read):
    if read is None and order is None:
        return None

    labels = None
    if order is not None:
        labels = {}
    number = None
    if read is not None:
        number = {}

    for lvl in levels:
        mine = []
        for v, b in zip(values, by):
            if b == lvl:
                mine.append(v)
        got = [v for v in mine if v not in MISSING]
        n_missing = len(mine) - len(got)

        if labels is not None:
            counts = Counter(got)
            entry = {}
            for value in order:
                entry[value] = counts[value]
            if n_missing:
                entry["(missing)"] = n_missing
            labels[lvl] = entry

        if number is not None:
            xs = _numbers(got, read)
            xs.sort()
            entry = {"n": len(xs)}
            if xs:
                entry["median"] = _round(statistics.median(xs))
                entry["min"] = _round(xs[0])
                entry["max"] = _round(xs[-1])
            if n_missing:
                entry["(missing)"] = n_missing
            number[lvl] = entry

    return {"as_labels": labels, "as_number": number}


def _counted(values, by, subjects):
    pairs = []
    for v, b in zip(values, by):
        if v not in MISSING and b not in MISSING:
            pairs.append((v, b))

    if subjects:
        # a sample without a subject counts as a subject of its own
        seen = {}
        for i, (v, b, u) in enumerate(zip(values, by, subjects)):
            if v not in MISSING and b not in MISSING:
                key = subject_key(u, i)
                if key not in seen:
                    seen[key] = set()
                seen[key].add((v, b))

        one_each = all(len(found) == 1 for found in seen.values())
        if seen and len(seen) < len(pairs) and one_each:
            per_subject = []
            for found in seen.values():
                per_subject.append(list(found)[0])
            return per_subject, "subject"

    return pairs, "sample"


def _as_number(at, levels, read, per):
    best = None
    best_rank = None
    for a, b in combinations(levels, 2):
        xa = _numbers(at[a], read)
        xb = _numbers(at[b], read)
        if len(xa) < 2 or len(xb) < 2:
            continue

        # numbers too large to average give no reading
        try:
            ma = statistics.fmean(xa)
            mb = statistics.fmean(xb)
            sd = math.sqrt((statistics.variance(xa) + statistics.variance(xb)) / 2)
        except (OverflowError, ValueError):
            continue
        if not all(math.isfinite(x) for x in (ma, mb, sd, ma - mb)):
            continue

        gap = abs(ma - mb)
        if sd:
            size = gap / sd
        elif ma == mb:
            size = 0.0
        else:
            size = math.inf

        if math.isinf(size):
            smd = None
        else:
            smd = round(size, 2)
        fact = {"between": [a, b], "means": [_round(ma), _round(mb)], "smd": smd,
                "n": [len(xa), len(xb)], "counted_per": per}
        if math.isinf(size):
            # each level has one value, and the two differ
            fact["no_spread_within"] = True

        rank = (size, gap)
        if best is None or rank > best_rank:
            best = fact
            best_rank = rank

    return best


def _as_labels(at, levels, order, per):
    best = None
    best_gap = None
    for a, b in combinations(levels, 2):
        na = len(at[a])
        nb = len(at[b])
        if not na or not nb:
            continue
        ca = Counter(at[a])
        cb = Counter(at[b])
        for val in order:
            pa = 100 * ca[val] / na
            pb = 100 * cb[val] / nb
            gap = abs(pa - pb)
            if best is None or gap > best_gap:
                best = {"between": [a, b], "value": val, "percent": [round(pa), round(pb)],
                        "points": round(gap), "n": [na, nb], "counted_per": per}
                best_gap = gap

    return best


def _difference(values, by, levels, subjects, read, order):
    if len(levels) < 2:
        return None
    pairs, per = _counted(values, by, subjects)

    at = {}
    for lvl in levels:
        at[lvl] = []
    for v, b in pairs:
        if b in at:
            at[b].append(v)

    labels = None
    if order is not None:
        labels = _as_labels(at, levels, order, per)
    number = None
    if read is not None:
        number = _as_number(at, levels, read, per)

    if labels or number:
        return {"as_labels": labels, "as_number": number}
    return None


def _in_force(matrix_sample_ids, metadata_raw, answers, at, primary, subject):
    def col(c):
        if isinstance(c, str) and c in at:
            return c
        return None

    given_p = None
    if isinstance(primary, dict) and primary.get("label") in PRIMARY_LABELS:
        given_p = primary
    given_s = None
    if isinstance(subject, dict) and subject.get("label") in SUBJECT_LABELS:
        given_s = subject

    d = None
    if not (given_p and given_s):
        d = derive_axes.derive(matrix_sample_ids, metadata_raw, answers)

    if given_p:
        label = given_p["label"]
        source = "2.6 of the Design Card"
    else:
        label = d["primary"]["derived"]
        source = "derived from the answers by the rules of 2.6"

    by_card = {"group": col(answers.get("main_condition_variable")),
               "time": col(answers.get("time_variable"))}
    p = {"label": label, "source": source}
    for role in ("group", "time"):
        p[role] = None
        if role in USES[label]:
            if given_p:
                p[role] = col(given_p.get(role)) or by_card[role]
            else:
                p[role] = by_card[role]

    # a subject column that is not given is the one 2.3 names
    unit = None
    if answers.get("shared_biological_origin") == YES:
        unit = col(answers.get("biological_unit_id_column"))

    if given_s:
        s_label = given_s["label"]
        s_source = "2.7 of the Design Card"
    else:
        s_label = d["subject"]["derived_for"][label]["label"]
        s_source = "derived from the answers by the rules of 2.7"

    column = None
    if s_label == "PR":
        if given_s:
            column = col(given_s.get("subject")) or unit
        else:
            column = unit

    term = {"label": s_label, "column": column, "in_model": column is not None, "source": s_source}
    return p, term


def _one_per_subject(values, subjects):
    seen = {}
    for i, (v, u) in enumerate(zip(values, subjects)):
        if v not in MISSING:
            key = subject_key(u, i)
            if key not in seen:
                seen[key] = set()
            seen[key].add(v)

    for found in seen.values():
        if len(found) > 1:
            return False
    return True


def _cells(levels):
    out = {}
    for key, value in levels.items():
        if key == "cells":
            named = []
            for g, t in value:
                named.append(f"{g}{CELL}{t}")
            out[key] = named
        else:
            out[key] = value
    return out


def candidates(matrix_sample_ids, metadata_raw, answers, exclude=(), primary=None, subject=None,
               kind="variables"):
    header, body, _ = core.read_metadata(metadata_raw)
    rows, _, kept = select_rows(answers, header, body, matrix_of(matrix_sample_ids))
    at = {}
    for i, name in enumerate(header):
        at[name] = i
    p, term = _in_force(matrix_sample_ids, metadata_raw, answers, at, primary, subject)

    # the groups and time points are those of the primary contrast in force, when it names them
    study_answers = dict(answers)
    if p["group"]:
        study_answers["main_condition_variable"] = p["group"]
    if p["time"]:
        study_answers["time_variable"] = p["time"]
    s = Study(study_answers, header, rows, kept)

    roles = {}
    for key in ROLE_FIELDS:
        value = answers.get(key)
        if isinstance(value, str) and value in at:
            roles[key] = value
        else:
            roles[key] = None
    if answers.get("shared_biological_origin") != YES:
        roles["biological_unit_id_column"] = None

    taken = set()
    for c in list(roles.values()) + [p["group"], p["time"], term["column"]]:
        if c:
            taken.add(c)

    has_groups = len(s.group_levels) >= 2
    has_times = len(s.time_levels) >= 2
    can_compare = {"group": has_groups, "time": has_times, "cell": has_groups and has_times}
    factors = []
    for f in FACTORS[p["label"]]:
        if can_compare[f]:
            factors.append(f)

    # the groups of the comparison: the two that 2.2 names, otherwise all of them
    named = (answers.get("comparison_group"), answers.get("reference_group"))
    pair = [g for g in s.group_levels if g in named]
    compared = None
    if has_groups:
        if len(pair) == 2:
            compared = pair
        else:
            compared = s.group_levels

    # the group by time cell of each sample, and the cells of the compared groups that have samples
    cells = None
    if "cell" in factors:
        cells = []
        for g, t in zip(s.group_values, s.time_values):
            if g not in MISSING and t not in MISSING:
                cells.append(f"{g}{CELL}{t}")
            else:
                cells.append("")
    cell_levels = None
    if cells:
        present_cells = set(cells)
        cell_levels = []
        for g in compared:
            for t in s.time_levels:
                cell = f"{g}{CELL}{t}"
                if cell in present_cells:
                    cell_levels.append(cell)

    variables = kind == "variables"
    k = KINDS[kind]
    # the columns of the other list are not offered
    exclude = set(exclude)
    for c in answers.get(k["other"]) or []:
        if c != k["other_none"]:
            exclude.add(c)

    def column(c):
        values = []
        for row in rows:
            if at[c] < len(row):
                values.append(row[at[c]])
            else:
                values.append("")
        return values

    term_values = None
    if term["in_model"]:
        term_values = column(term["column"])
    # who is a subject
    who = term["column"] or s.unit
    count_by = None
    if who:
        count_by = column(who)

    primary_in_force = {"primary_contrast": p["label"],
                        "comparison": {"variables": {"group": p["group"], "time": p["time"]}}}
    subject_in_force = {"subject_dependence": term["label"], "subject": {"variable": term["column"]}}
    check = ComparisonCheck(answers, header, rows, primary_in_force, subject_in_force, k["list"])
    base = check.base
    checkable = base["comparison_estimable"] is True

    def in_model(c, categorical):
        r = check.with_column(c, categorical)
        lost = {}
        for f, levels in base["levels"].items():
            still = r["levels"].get(f, [])
            lost[f] = [x for x in levels if x not in still]
        out = {"formula": r["formula"], "comparison_estimable": r["comparison_estimable"],
               "comparison_columns": r["comparison_columns"], "samples_left_out": r["samples_left_out"],
               "levels_left_without_samples": _cells(lost)}
        if "not_checked" in r:
            out["not_checked"] = r["not_checked"]
        return out

    # the columns of the metadata, each once
    names = []
    for name in header:
        if name not in names:
            names.append(name)

    # those chosen in the other list
    other = []
    for c in names:
        if c in exclude and c not in taken:
            other.append(c)

    offered = {}
    not_offered = {}
    for c in names:
        if c in taken or c in other:
            continue
        values = column(c)
        present = [v for v in values if v not in MISSING]
        counts = Counter(present)
        if not present:
            not_offered[c] = "it has no value in the analysed samples"
            continue
        if len(counts) == 1:
            not_offered[c] = f"it has a single value (“{present[0]}”) in the analysed samples"
            continue
        fmt = _format(present)
        if _like_an_identifier(fmt) and len(counts) == len(values):
            not_offered[c] = "it has a different text value in every analysed sample, like an identifier"
            continue

        numeric = fmt["format"] == "number"
        read = _reader(fmt)
        info = {"n_unique": len(counts), "n_missing": len(values) - len(present), "numeric": numeric}
        info.update(fmt)

        order = None
        if len(counts) <= MAX_LEVELS:
            order = _in_order(counts, read)
            levels = {}
            for v in order:
                levels[v] = counts[v]
            info["levels"] = levels
        # values that no two samples share are not labels to count
        labels = None
        if len(counts) < len(present):
            labels = order

        # the smallest and the largest number, as they are written
        if read:
            numbers = []
            for v in present:
                x = read(v)
                if x is not None:
                    numbers.append((x, v))
            if numbers:
                info["min"] = min(numbers)[1]
                info["max"] = max(numbers)[1]

        info["same_within_every_subject"] = None
        if s.unit and s.repeated:
            info["same_within_every_subject"] = _one_per_subject(values, column(s.unit))
        info["absorbed_by_subject_term"] = None
        if term_values is not None:
            info["absorbed_by_subject_term"] = _one_per_subject(values, term_values)

        # read as labels, whatever it holds: the sets of levels of the primary term it cannot tell apart
        info["splits_groups"] = None
        if "group" in factors:
            info["splits_groups"] = _sets(values, s.group_values, s.group_levels)
        info["splits_time_points"] = None
        if "time" in factors:
            info["splits_time_points"] = _sets(values, s.time_values, s.time_levels)
        info["splits_group_time_cells"] = None
        if "cell" in factors:
            info["splits_group_time_cells"] = _sets(values, cells, cell_levels)

        info["by_group"] = None
        if has_groups:
            info["by_group"] = _spread(values, s.group_values, compared, labels, read)
        info["by_time_point"] = None
        if has_times:
            info["by_time_point"] = _spread(values, s.time_values, s.time_levels, labels, read)

        if variables:
            info["group_difference"] = None
            if "group" in factors:
                info["group_difference"] = _difference(values, s.group_values, compared, count_by, read,
                                                       labels)
            info["time_point_difference"] = None
            if "time" in factors:
                info["time_point_difference"] = _difference(values, s.time_values, s.time_levels, count_by,
                                                            read, labels)
            info["cell_difference"] = None
            if cells:
                info["cell_difference"] = _difference(values, cells, cell_levels, count_by, read, labels)

        info["in_the_model"] = None
        if checkable:
            as_labels = in_model(c, True)
            as_number = None
            if variables and numeric:
                as_number = in_model(c, False)
            info["in_the_model"] = {"as_labels": as_labels, "as_number": as_number}

        offered[c] = info

    primary_contrast = dict(p)
    primary_contrast["factors"] = factors
    model = {"formula": base["formula"], "samples_used": base["samples_used"],
             "comparison_estimable": base["comparison_estimable"]}
    if "not_checked" in base:
        model["not_checked"] = base["not_checked"]

    return {"analysed_samples": s.n, "subset": s.subset, "role_columns": roles,
            "question_type": answers.get("question_type"),
            "primary_contrast": primary_contrast, "compared_groups": compared, "subject_term": term,
            "model_without_the_column": model,
            "in_other_list": other, "offered": offered, "not_offered": not_offered}


def _tagged(reason):
    for tag, kind in TAGS.items():
        if reason.startswith(tag):
            return kind, reason[len(tag):].strip()
    return None, reason


def _cannot(m):
    k, n = m["comparison_columns"] or [0, 0]
    if not n:
        return f"in {m['formula']}, the term that tests your primary contrast would have no column left"
    columns = "column" if n == 1 else "columns"
    return (f"in {m['formula']}, only {k} of the {n} {columns} of the term that tests your primary "
            f"contrast could be estimated")


def validate(kind, res, cands, stated=()):
    k = KINDS[kind]
    key = k["list"]
    notes_key = k["notes"]
    none = k["none"]
    typed = k["typed"]

    # a reply that does not give its list is refused; a column that does not fit is only dropped
    v = res.get(key)
    if not (isinstance(v, list) and v and all(isinstance(c, str) for c in v)):
        return [f"{key} must be a non-empty list of column names, or [\"{none}\"]"], None, {}
    if none in v and len(v) > 1:
        return [f"{key} gives “{none}” together with columns"], None, {}
    listed = []
    for c in v:
        c = c.strip()
        if c not in listed:
            listed.append(c)

    offered = cands["offered"]
    roles = cands["role_columns"]
    p = cands["primary_contrast"]
    factors = p["factors"]
    compared_groups = set(cands.get("compared_groups") or [])
    name = {"group": f"the groups of “{p['group']}”", "time": f"the time points of “{p['time']}”",
            "cell": "the group × time cells"}

    basis = res.get("basis")
    if not isinstance(basis, dict):
        basis = {}
    evidence = res.get("evidence")
    if not isinstance(evidence, dict):
        evidence = {}

    if isinstance(stated, str):
        stated = [(stated, False)]
    texts = []
    wholes = set()
    for t, whole in stated:
        w = words(t)
        if w:
            texts.append(w)
            if whole:
                wholes.add(w)

    dropped = []
    quoted = {}

    def why_not(c):
        for r, col in roles.items():
            if col == c:
                return f"it is {ROLE_NAMES[r]}"
        if c in (p["group"], p["time"]):
            return "it is a column of the primary contrast (2.6)"
        if c == cands["subject_term"]["column"]:
            return "it is the subject column of 2.7"
        if c in cands["in_other_list"]:
            return f"it is chosen in {k['other_label']}"
        if c in cands["not_offered"]:
            return f"it was not offered ({cands['not_offered'][c]})"
        return "it is not a column of the metadata"

    def lost(m, only_compared):
        out = []
        for f in factors:
            for x in m["levels_left_without_samples"].get(LEVELS[f], []):
                if f == "group":
                    group = x
                elif f == "cell":
                    group = x.split(CELL)[0]
                else:
                    group = None
                if not only_compared or group is None or group in compared_groups:
                    if f == "cell":
                        out.append(x)
                    else:
                        out.append(f"{x} (“{p[f]}”)")
        return out

    def unsupported(c, type_):
        # the quotation marks around the words are left out
        q = text_of(evidence.get(c)).strip("\"'“”‘’\u300c\u300d")
        if q:
            w = words(q)
            if w not in wholes:
                long_enough = len(w) >= MIN_EVIDENCE
                if _CJK.search(w) and len(w) >= MIN_EVIDENCE_CJK:
                    long_enough = True
                if not long_enough:
                    return f"its quoted words (“{q}”) are too short to show a reason"
                if not any(w in t for t in texts):
                    return f"its quoted words (“{q}”) are not in your description or in an answer you wrote"
            quoted[c] = q
            return ""

        o = offered[c]
        if not factors:
            return ("no words of yours ask for it, "
                    "and the primary contrast (2.6) compares nothing to adjust it for")
        if o.get("absorbed_by_subject_term"):
            return ("no words of yours ask for it, and the subject term of 2.7 already accounts for it "
                    "(it has one value in every subject)")

        if type_ == "Continuous":
            reading = "as_number"
            how = "as a number"
        else:
            reading = "as_labels"
            how = "as labels"
        m = (o.get("in_the_model") or {}).get(reading)
        if m:
            gone = lost(m, True)
            if gone:
                return (f"no words of yours ask for it, and it has no value in any sample of "
                        f"{', '.join(gone)}, so a model that adjusts for it would leave that part of the "
                        f"comparison without samples")
            if m["comparison_estimable"] is False:
                return (f"no words of yours ask for it, and adjusting for it {how} would take your primary "
                        f"contrast away: {_cannot(m)}")

        # whether a difference is large enough is the model's judgement; here it only has to be countable
        counted = False
        for f in factors:
            difference = o.get(DIFFERENCE[f]) or {}
            if difference.get(reading):
                counted = True
        if not counted:
            why = ""
            if reading == "as_labels":
                if o["n_unique"] > MAX_LEVELS:
                    why = f" (its {o['n_unique']} values are more than the {MAX_LEVELS} counted one by one)"
                elif o["n_unique"] == cands["analysed_samples"] - o["n_missing"]:
                    why = " (no two samples share a value)"
            return (f"no words of yours ask for it, and no difference that the question compares can be "
                    f"counted for it {how}{why}")
        return ""

    if listed == [none]:
        proposal = {key: [none], notes_key: None}
    else:
        notes = res.get(notes_key)
        if not isinstance(notes, dict):
            notes = {}
        cols = []
        kept = {}
        for c in listed:
            note = notes.get(c)
            if typed and isinstance(note, dict):
                meaning = text_of(note.get("meaning"))
                type_ = note.get("type")
            else:
                meaning = text_of(note)
                type_ = None

            why = None
            if c not in offered:
                why = why_not(c)
            elif not meaning:
                why = "it came without a meaning"
            elif len(meaning) > MAX_MEANING:
                why = f"its meaning is longer than {MAX_MEANING} characters"
            elif typed and type_ not in TYPES:
                why = f"its type must be Categorical or Continuous, not {type_!r}"
            elif type_ == "Continuous" and not offered[c]["numeric"]:
                why = "it was called Continuous, but its values are not all numbers R reads"
            elif not text_of(basis.get(c)):
                why = "it came without a basis"
            elif typed:
                why = unsupported(c, type_)

            if why:
                dropped.append(f"“{c}” was left out: {why}")
            else:
                cols.append(c)
                if typed:
                    kept[c] = {"meaning": meaning, "type": type_}
                else:
                    kept[c] = meaning
        proposal = {key: cols or None, notes_key: kept or None}

    # what adjusting for the columns that stay does to the primary contrast
    warnings = []
    model = cands["model_without_the_column"]
    if proposal[notes_key] and model["comparison_estimable"] is False:
        warnings.append(f"Your primary contrast cannot be estimated even without these columns "
                        f"({model['formula']}): step 4 shows why. What adjusting for each column does to it "
                        f"was not checked")
    elif proposal[notes_key] and model.get("not_checked") and factors:
        warnings.append(f"What adjusting for each column does to your primary contrast was not checked here "
                        f"({model['not_checked']}): step 4 checks it")

    for c, n in (proposal[notes_key] or {}).items():
        o = offered[c]
        # a batch is read as labels
        if typed and n["type"] == "Continuous":
            reading = "as_number"
            how = "as a number"
        else:
            reading = "as_labels"
            how = "as labels"
        m = (o.get("in_the_model") or {}).get(reading)

        if m and m["comparison_estimable"] is False:
            sets = ""
            if reading == "as_labels":
                for f in factors:
                    if o.get(SPLITS[f]):
                        apart = []
                        for x in o[SPLITS[f]]:
                            apart.append(", ".join(x))
                        sets += (f" No value of “{c}” holds samples from two of these sets of {name[f]}: "
                                 f"{' | '.join(apart)}.")
            warnings.append(f"Adjusting for “{c}” {how} takes your primary contrast away: {_cannot(m)}, "
                            f"so step 4 would stop there.{sets}")

        gone = []
        if m:
            gone = lost(m, False)
        if gone:
            part = ""
            if lost(m, True):
                part = " and, with them, part of your comparison"
            warnings.append(f"“{c}” has no value in any sample of {', '.join(gone)}: a model that adjusts "
                            f"for it leaves those samples out{part}")
        elif m and m["samples_left_out"]:
            warnings.append(f"“{c}” has no value in {m['samples_left_out']} of the {model['samples_used']} "
                            f"samples the model would otherwise use: a model that adjusts for it leaves "
                            f"them out")

        if o.get("absorbed_by_subject_term") and (not typed or c in quoted):
            warnings.append(f"“{c}” has one value in every subject, so the subject term of 2.7 already "
                            f"accounts for it: step 4 will find it redundant")

    proposed = set()
    for c in proposal[key] or []:
        if c in offered:
            proposed.add(c)

    # the columns the reply leaves out, with its reason; one entry may name several columns
    left_out = []
    mentioned = set()
    entries = res.get("left_out")
    if not isinstance(entries, list):
        entries = []
    for x in entries:
        named = None
        if isinstance(x, dict):
            named = x.get("column")
        if isinstance(named, str):
            names = [named]
        elif isinstance(named, list):
            names = named
        else:
            names = None
        if names is None or not all(isinstance(c, str) for c in names):
            entry = json.dumps(x, ensure_ascii=False)[:80]
            dropped.append(f"An entry of the reply's left_out could not be read ({entry})")
            continue
        tag, reason = _tagged(text_of(x.get("reason")))
        for c in names:
            if c in offered and c not in proposed and c not in mentioned:
                left_out.append({"column": c, "kind": tag, "reason": reason})
                mentioned.add(c)

    # the variables account for every offered column
    if typed:
        for c in offered:
            if c not in proposed and c not in mentioned and c not in listed:
                left_out.append({"column": c, "kind": None, "reason": "the reply does not mention it"})

    # each kept column has a basis; a variable's own words follow it when the basis does not hold them
    if (proposal[key] or []) == [none]:
        text = text_of(basis.get(key))
    else:
        parts = []
        for c in proposal[key] or []:
            said = text_of(basis.get(c))
            part = f"{c}: {said}"
            if c in quoted and words(quoted[c]) not in words(said):
                part += f" (“{quoted[c]}”)"
            parts.append(part)
        text = " · ".join(parts)

    shown = {"basis": {key: text}, "dropped": dropped, "warnings": warnings, "left_out": left_out}
    if typed:
        shown["evidence"] = quoted
    return [], proposal, shown


def generate(kind, matrix_file, metadata_raw, answers, card, description, backend, primary=None,
             subject=None):
    k = KINDS[kind]
    text = core.description_text(description)
    mx = core.read_matrix(matrix_file)
    header, body, _ = core.read_metadata(metadata_raw)
    facts = core.file_facts(answers, header, body, mx)

    other = []
    for c in answers.get(k["other"]) or []:
        if c != k["other_none"]:
            other.append(c)
    cands = candidates(mx["sample_ids"], metadata_raw, answers, exclude=other, primary=primary,
                       subject=subject, kind=kind)

    if not cands["offered"]:
        reasons = []
        for c, w in cands["not_offered"].items():
            reasons.append(f"“{c}”: {w}")
        why = "; ".join(reasons)
        message = "Besides the sample ID, group, time and subject columns"
        if cands["in_other_list"]:
            message += f" and those chosen in {k['other_label']}"
        message += " the metadata has no column that can be proposed"
        if why:
            message += f" ({why})"
        message += f". Choose “{k['none']}”, or the columns yourself."
        raise ReasoningError(400, "no_columns", "No column can be proposed", message)

    # the rows of the card the model reads
    rows = []
    for row in card.get("design_card") or []:
        if isinstance(row, dict) and row.get("key") in NOT_READ:
            continue
        rows.append(row)

    # the user's own words a variable's quote must be found in: the description, and the answers of the
    # card they wrote as free text; a whole answer is a quote however short
    stated = [(text, False)]
    for row in rows:
        if isinstance(row, dict) and row.get("field_provenance") == "sourced" and row.get("key") in FREE_TEXT:
            stated.append((str(row.get("label") or ""), True))

    system, user_tmpl, version = load_prompt(kind)
    blocks = {"DESCRIPTION_TEXT": text, "DESIGN_CARD_JSON": as_json({"design_card": rows}),
              "CANDIDATES_JSON": as_json(cands), "FILE_FACTS_JSON": as_json(facts)}
    messages = core.build_messages(system, user_tmpl, blocks)
    raw = core.ask(messages, backend)
    res = core.extract_json_object(raw, k["list"])
    if res is None:
        errors = [f"the reply contains no JSON object with {k['list']}"]
        proposal = None
        shown = {}
    else:
        errors, proposal, shown = validate(kind, res, cands, stated)
    if errors:
        raise core.reject_reply(errors, raw, again=AGAIN)

    out = {"ok": True, "proposal": proposal}
    out.update(shown)
    out["candidates"] = cands
    out["run"] = core.run_info(version, backend)
    return out
