import math
import re
from collections import Counter

from statlens.common.core import MISSING, is_num, levels_in_order, subjects
from statlens.common.input_spec import NO_BATCH, NO_OTHER

# a column is dependent when this little of it is left after projection
TOL = 1e-7
# about n * columns * rank * (blocks + 1); above this the rank checks are skipped
MAX_WORK = 3e7
MAX_CROSSTAB_LEVELS = 12


# columns and rank

def _categorical(values):
    levels = sorted(set(values))
    cols = []
    for level in levels[1:]:
        col = []
        for v in values:
            if v == level:
                col.append(1.0)
            else:
                col.append(0.0)
        cols.append(col)
    return cols


def _continuous(values):
    xs = [float(v) for v in values]
    mean = sum(xs) / len(xs)
    squares = [(x - mean) ** 2 for x in xs]
    sd = math.sqrt(sum(squares) / len(xs))
    col = []
    for x in xs:
        if sd:
            col.append((x - mean) / sd)
        else:
            col.append(0.0)
    return [col]


def _interaction(a, b):
    cols = []
    for ca in a:
        for cb in b:
            cols.append([x * y for x, y in zip(ca, cb)])
    return cols


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _length(v):
    return math.sqrt(_dot(v, v))


def _gs(columns, basis):
    basis = list(basis)
    flags = []
    for col, ref in columns:
        if ref < 1e-12:
            flags.append(False)
            continue

        # take out what the basis already holds, twice for stability
        v = col
        for i in range(2):
            for q in basis:
                d = _dot(q, v)
                if d:
                    v = [a - d * b for a, b in zip(v, q)]

        norm = _length(v)
        if norm > TOL * ref and norm >= 1e-12:
            basis.append([x / norm for x in v])
            flags.append(True)
        else:
            flags.append(False)
    return basis, flags


def adds_rank(columns):
    with_length = []
    for col in columns:
        with_length.append((col, _length(col)))
    basis, flags = _gs(with_length, [])
    return flags


def rank_of(columns):
    return sum(adds_rank(columns))


def _flat(blocks):
    cols = []
    for block in blocks:
        for col in block["cols"]:
            cols.append(col)
    return cols


# the checks

def chosen(answers, key, none_option):
    cols = []
    for col in answers.get(key) or []:
        if col != none_option:
            cols.append(col)
    return cols


# names in R

# a column name that is not a plain R name goes in backticks in a formula
R_RESERVED = frozenset({"if", "else", "repeat", "while", "function", "for", "next", "break", "in",
                        "TRUE", "FALSE", "NULL", "Inf", "NaN", "NA",
                        "NA_integer_", "NA_real_", "NA_character_", "NA_complex_"})
_R_NAME = re.compile(r"(?:[A-Za-z]|\.(?![0-9]))[A-Za-z0-9._]*")
_R_DOTS = re.compile(r"\.|\.\.(?:\.|[0-9]+)")


def is_plain(name):
    if not _R_NAME.fullmatch(name):
        return False
    if name in R_RESERVED:
        return False
    if _R_DOTS.fullmatch(name):
        return False
    return True


def plain(name):
    s = re.sub(r"[^A-Za-z0-9._]", ".", name)
    if not re.match(r"[A-Za-z]|\.(?![0-9])", s) or _R_DOTS.fullmatch(s):
        s = "X" + s
    if s in R_RESERVED:
        return s + "."
    return s


def quote(name):
    if is_plain(name):
        return name
    return f"`{name}`"


# the formula the decisions give

def _decided(answers, header, rows, primary, subject):
    at = {}
    for i, name in enumerate(header):
        at[name] = i

    def pick(col):
        if isinstance(col, str) and col in at:
            return col
        return None

    def values(col):
        found = []
        for row in rows:
            if at[col] < len(row) and row[at[col]] not in MISSING:
                found.append(row[at[col]])
        return found

    types = {}
    meanings = answers.get("variable_meanings") or {}
    for col, meaning in meanings.items():
        if isinstance(meaning, dict):
            types[col] = meaning.get("type")

    def term(col, categorical):
        v = values(col)
        wrapped = bool(categorical and v and all(is_num(x) for x in v))
        if wrapped:
            text = f"factor({quote(col)})"
        else:
            text = quote(col)
        return text, (col,), (wrapped,)

    comparison = primary.get("comparison") or {}
    variables = comparison.get("variables") or {}
    group = pick(variables.get("group"))
    time = pick(variables.get("time"))
    label = primary.get("primary_contrast")
    subj = pick((subject.get("subject") or {}).get("variable"))
    if not subj:
        subj = pick(answers.get("biological_unit_id_column"))

    terms = []
    subject_term = None
    if subject.get("subject_dependence") == "PR" and subj:
        subject_term = term(subj, True)
        terms.append(subject_term)

    for col in chosen(answers, "batch_columns", NO_BATCH):
        if pick(col):
            terms.append(term(col, True))

    for col in chosen(answers, "relevant_variable_columns", NO_OTHER):
        if pick(col):
            terms.append(term(col, types.get(col) != "Continuous"))

    group_term = None
    if group:
        group_term = term(group, True)
    time_term = None
    if time:
        time_term = term(time, True)

    target = None
    if label == "GT" and group_term and time_term:
        interaction = (f"{group_term[0]}:{time_term[0]}",
                       group_term[1] + time_term[1],
                       group_term[2] + time_term[2])
        terms.append(group_term)
        terms.append(time_term)
        terms.append(interaction)
        target = len(terms) - 1
    elif label == "TC" and time_term:
        terms.append(time_term)
        target = len(terms) - 1
    elif label in ("MG", "BG") and group_term:
        terms.append(group_term)
        target = len(terms) - 1

    # a term is in the formula once
    texts = []
    out = []
    for one in terms:
        if one[0] not in texts:
            texts.append(one[0])
            out.append(one)

    target_at = None
    if target is not None:
        target_at = texts.index(terms[target][0])
    subject_at = None
    if subject_term:
        subject_at = texts.index(subject_term[0])
    return out, target_at, subject_at


def _formula_text(terms):
    if not terms:
        return "~ 1"
    texts = [term[0] for term in terms]
    return "~ " + " + ".join(texts)


def propose(answers, header, rows, primary, subject):
    terms, target_at, subject_at = _decided(answers, header, rows, primary, subject)
    return _formula_text(terms)


# one more column (step 2, Suggest)

def _centred(codes, v):
    total = {}
    count = {}
    for code, x in zip(codes, v):
        total[code] = total.get(code, 0.0) + x
        count[code] = count.get(code, 0) + 1
    return [x - total[code] / count[code] for code, x in zip(codes, v)]


class ComparisonCheck:

    def __init__(self, answers, header, rows, primary, subject, key):
        self.header = header
        self.rows = rows
        self.primary = primary
        self.subject = subject
        self.key = key
        self.at = {}
        for i, name in enumerate(header):
            self.at[name] = i

        # a proposal replaces the columns the list holds now
        self.answers = dict(answers)
        self.answers[key] = []
        if key == "relevant_variable_columns":
            self.answers["variable_meanings"] = {}
        self.cache = {}
        self.base = self._run(self.answers, None)

    def with_column(self, column, categorical):
        answers = dict(self.answers)
        answers[self.key] = [column]
        if self.key == "relevant_variable_columns":
            if categorical:
                kind = "Categorical"
            else:
                kind = "Continuous"
            answers["variable_meanings"] = {column: {"type": kind}}
        out = self._run(answers, column)
        out["samples_left_out"] = self.base["samples_used"] - out["samples_used"]
        return out

    def _cell(self, r, c):
        if self.at[c] < len(r):
            return r[self.at[c]]
        return ""

    def _codes(self, term, keep):
        if len(term[1]) != 1:
            return None
        vals = [self._cell(self.rows[i], term[1][0]) for i in keep]
        if term[2][0] or not all(is_num(v) for v in vals):
            return vals
        return None

    def _columns(self, term, keep):
        out = None
        for c, wrapped in zip(term[1], term[2]):
            vals = [self._cell(self.rows[i], c) for i in keep]
            if wrapped or not all(is_num(v) for v in vals):
                # a factor: one 0/1 column per level after the first
                cols = []
                for level in levels_in_order(vals)[1:]:
                    col = []
                    for v in vals:
                        if v == level:
                            col.append(1.0)
                        else:
                            col.append(0.0)
                    cols.append(col)
            else:
                # a number, scaled by its largest absolute value
                xs = [float(v) for v in vals]
                div = max([abs(x) for x in xs], default=0.0)
                if not div:
                    div = 1.0
                cols = [[x / div for x in xs]]

            if out is None:
                out = cols
            else:
                # an interaction: every column so far times every column of this variable
                product = []
                for b in cols:
                    for a in out:
                        product.append([x * y for x, y in zip(a, b)])
                out = product
        return out or []

    def _absorbed(self, codes, cols):
        out = []
        for col in cols:
            if codes is not None:
                left = _centred(codes, col)
            else:
                left = col
            out.append((left, _length(col)))
        return out

    def _run(self, answers, column):
        terms, target, subject_at = _decided(answers, self.header, self.rows, self.primary, self.subject)
        out = {"formula": _formula_text(terms)}

        # the rows with a value in every column of the formula
        used = []
        for term in terms:
            for c in term[1]:
                if c not in used:
                    used.append(c)
        keep = []
        for i, r in enumerate(self.rows):
            complete = True
            for c in used:
                if self._cell(r, c) in MISSING:
                    complete = False
                    break
            if complete:
                keep.append(i)
        keep = tuple(keep)
        n = len(keep)
        out["samples_used"] = n

        # the groups, time points and group x time cells of the primary term that have samples
        comparison = self.primary.get("comparison") or {}
        variables = comparison.get("variables") or {}
        group = variables.get("group")
        time = variables.get("time")
        if target is not None:
            target_vars = terms[target][1]
        else:
            target_vars = ()
        levels = {}
        if group in target_vars:
            levels["groups"] = levels_in_order([self._cell(self.rows[i], group) for i in keep])
        if time in target_vars:
            levels["time_points"] = levels_in_order([self._cell(self.rows[i], time) for i in keep])
        if group in target_vars and time in target_vars:
            cells = set()
            for i in keep:
                cells.add((self._cell(self.rows[i], group), self._cell(self.rows[i], time)))
            levels["cells"] = sorted(cells)
        out["levels"] = levels

        out["comparison_estimable"] = None
        out["comparison_columns"] = None
        if target is None:
            out["not_checked"] = "the primary contrast has no term to test it"
            return out

        if n:
            target_cols = self._columns(terms[target], keep)
        else:
            target_cols = []
        if not n or not target_cols:
            out["comparison_estimable"] = False
            out["comparison_columns"] = [0, len(target_cols)]
            return out

        subject_term = None
        if subject_at is not None:
            subject_term = terms[subject_at]
        column_term = None
        if column is not None:
            for term in terms:
                if column in term[1]:
                    column_term = term
                    break
        rest = []
        for i, term in enumerate(terms):
            if i != target and term is not subject_term and term is not column_term:
                rest.append(term)

        subject_codes = None
        if subject_term:
            subject_codes = self._codes(subject_term, keep)
        column_codes = None
        if column_term:
            column_codes = self._codes(column_term, keep)
        n_subjects = 0
        if subject_codes:
            n_subjects = len(set(subject_codes))
        n_levels = 0
        if column_codes:
            n_levels = len(set(column_codes))

        # a level of its own for every row: nothing is left
        if column_codes is not None and n_levels == n:
            out["comparison_estimable"] = False
            out["comparison_columns"] = [0, len(target_cols)]
            return out

        if column_codes is not None and n_levels > max(n_subjects, 1):
            # the column is the larger factor: it is absorbed by centring, and the subject term
            # (if any) is written as columns
            others = []
            if subject_term:
                others.append(subject_term)
            others = others + rest
            cols = []
            for term in others:
                for col in self._columns(term, keep):
                    cols.append(col)
            if n * len(cols) ** 2 > MAX_WORK:
                out["not_checked"] = "the model is too large to check here"
                return out
            basis, flags = _gs(self._absorbed(column_codes, cols), [])
            basis, flags = _gs(self._absorbed(column_codes, target_cols), basis)
            n_estimable = sum(flags)
        else:
            # the subject term is absorbed (the intercept with it); the rest are columns, kept for
            # each set of rows
            if keep not in self.cache:
                cols = []
                if subject_codes is None:
                    cols.append([1.0] * n)
                for term in rest:
                    for col in self._columns(term, keep):
                        cols.append(col)
                if n * len(cols) ** 2 > MAX_WORK:
                    self.cache[keep] = None
                else:
                    basis, flags = _gs(self._absorbed(subject_codes, cols), [])
                    self.cache[keep] = (basis, self._absorbed(subject_codes, target_cols))
            if self.cache[keep] is None:
                out["not_checked"] = "the model is too large to check here"
                return out

            basis, target_left = self.cache[keep]
            if column_term is not None:
                column_cols = self._columns(column_term, keep)
                if n * len(column_cols) * (len(basis) + len(column_cols)) > MAX_WORK:
                    out["not_checked"] = "the model is too large to check here"
                    return out
                basis, flags = _gs(self._absorbed(subject_codes, column_cols), basis)
            basis, flags = _gs(target_left, basis)
            n_estimable = sum(flags)

        out["comparison_estimable"] = n_estimable == len(target_cols)
        out["comparison_columns"] = [n_estimable, len(target_cols)]
        return out


def analyse(answers, header, rows, primary, subject):
    at = {}
    for i, name in enumerate(header):
        at[name] = i

    def pick(key):
        name = answers.get(key)
        if isinstance(name, str) and name in at:
            return name
        return None

    def cell(row, name):
        if at[name] < len(row):
            return row[at[name]]
        return ""

    comparison = primary.get("comparison") or {}
    variables = comparison.get("variables") or {}
    group_var = variables.get("group")
    time_var = variables.get("time")
    label = primary.get("primary_contrast")
    subject_var = (subject.get("subject") or {}).get("variable")
    if subject_var in at:
        subj_col = subject_var
    else:
        subj_col = pick("biological_unit_id_column")
    sample_col = pick("sample_id_column")
    has_subject_term = subject.get("subject_dependence") == "PR" and bool(subj_col)

    types = {}
    meanings = answers.get("variable_meanings") or {}
    for name, meaning in meanings.items():
        if isinstance(meaning, dict):
            types[name] = meaning.get("type")

    batch = []
    for name in chosen(answers, "batch_columns", NO_BATCH):
        if name in at:
            batch.append(name)
    covs = []
    for name in chosen(answers, "relevant_variable_columns", NO_OTHER):
        if name in at:
            covs.append(name)
    group_col = None
    if group_var in at:
        group_col = group_var
    time_col = None
    if time_var in at:
        time_col = time_var

    terms = []
    for name in batch:
        terms.append(("batch", name))
    for name in covs:
        terms.append(("covariate", name))

    # complete cases over every column the design uses
    used = []
    for name in [group_col, time_col, subj_col] + batch + covs:
        if name and name not in used:
            used.append(name)
    keep = []
    for row in rows:
        complete = True
        for name in used:
            if cell(row, name) in MISSING:
                complete = False
                break
        if complete:
            keep.append(row)
    n = len(keep)

    values_of = {}
    for name in at:
        values_of[name] = [cell(row, name) for row in keep]

    out = {"n_samples_used": n, "n_dropped_for_missing_values": len(rows) - n,
           "primary_contrast": label, "subject_term_in_design": has_subject_term}
    findings = []

    def note(column, text, severity="note", kind="other"):
        findings.append({"column": column, "severity": severity, "kind": kind, "text": text})

    if n == 0:
        out["findings"] = [{"column": None, "severity": "problem",
                            "text": "No analysed sample has a value in every column the design uses."}]
        return out

    # the blocks of the design
    blocks = [{"kind": "intercept", "name": "intercept", "cols": [[1.0] * n]}]
    target = None
    group_cols = []
    if group_col:
        group_cols = _categorical(values_of[group_col])
    time_cols = []
    if time_col:
        time_cols = _categorical(values_of[time_col])

    if label == "GT" and group_cols and time_cols:
        target = f"{group_col} x {time_col}"
        blocks.append({"kind": "primary", "name": group_col, "cols": group_cols})
        blocks.append({"kind": "primary", "name": time_col, "cols": time_cols})
        blocks.append({"kind": "primary", "name": target, "cols": _interaction(group_cols, time_cols)})
    elif label == "TC" and time_cols:
        blocks.append({"kind": "primary", "name": time_col, "cols": time_cols})
        target = time_col
    elif label in ("MG", "BG") and group_cols:
        blocks.append({"kind": "primary", "name": group_col, "cols": group_cols})
        target = group_col

    n_primary = 0
    for b in blocks:
        if b["kind"] == "primary":
            n_primary += 1

    if has_subject_term:
        blocks.append({"kind": "subject", "name": subj_col, "cols": _categorical(values_of[subj_col])})

    term_of = {}
    for role, column in terms:
        numeric = types.get(column) == "Continuous" and all(is_num(v) for v in values_of[column])
        if role == "covariate" and types.get(column) == "Continuous" and not numeric:
            note(column, f"{column} is declared Continuous but its values are not all numbers, "
                         f"so it is treated as categorical.", kind="type")
        if numeric:
            cols = _continuous(values_of[column])
        else:
            cols = _categorical(values_of[column])
        b = {"kind": role, "name": column, "cols": cols, "continuous": numeric}
        blocks.append(b)
        term_of[column] = b

    p = len(_flat(blocks))
    work = n * p * min(n, p) * (len(blocks) + 1)
    if work > MAX_WORK:
        out["skipped"] = "The design is too large for the rank checks here."
        out["findings"] = [{"column": None, "severity": "note", "text": out["skipped"]}]
        return out

    r_full = rank_of(_flat(blocks))
    out["n_columns"] = p
    out["rank"] = r_full
    out["residual_df"] = n - r_full
    out["full_column_rank"] = r_full == p

    # for each term: how many of its columns are independent of the rest of the design
    term_rows = []
    contrib = {}
    for b in blocks:
        if b["kind"] == "intercept":
            continue
        others = []
        for x in blocks:
            if x is not b:
                others.append(x)
        independent = r_full - rank_of(_flat(others))
        term_rows.append({"kind": b["kind"], "name": b["name"], "n_columns": len(b["cols"]),
                          "independent_columns": independent})
        contrib[b["name"]] = independent
    out["terms"] = term_rows

    if target:
        target_block = None
        for b in blocks:
            if b["kind"] == "primary" and b["name"] == target:
                target_block = b
                break
        out["target"] = {"term": target, "n_columns": len(target_block["cols"]),
                         "independent_columns": contrib[target],
                         "estimable": contrib[target] == len(target_block["cols"])}

    # the subject structure of the chosen columns
    if subj_col:
        rows_of = subjects(values_of[subj_col])
        out["n_subjects"] = len(rows_of)
    else:
        rows_of = {}
        out["n_subjects"] = None

    has_repeats = False
    for indexes in rows_of.values():
        if len(indexes) > 1:
            has_repeats = True
    out["subject_has_repeats"] = has_repeats

    if subj_col and group_col:
        in_more_than_one_group = 0
        for indexes in rows_of.values():
            groups = set()
            for i in indexes:
                groups.add(values_of[group_col][i])
            if len(groups) > 1:
                in_more_than_one_group += 1
        out["subjects_in_more_than_one_group"] = in_more_than_one_group

    if subj_col:
        subj_cols = _categorical(values_of[subj_col])
        r_subj = rank_of([[1.0] * n] + subj_cols)
    else:
        subj_cols = []
        r_subj = 0

    prim_cols = []
    for b in blocks:
        if b["kind"] == "primary":
            for col in b["cols"]:
                prim_cols.append(col)
    if prim_cols:
        r_prim = rank_of([[1.0] * n] + prim_cols)
    else:
        r_prim = 0

    cols_out = {}
    for role, column in terms:
        b = term_of[column]
        values = values_of[column]
        m = len(b["cols"])

        declared = types.get(column)
        if declared:
            kind = declared
        elif b["continuous"]:
            kind = "Continuous"
        else:
            kind = "Categorical"
        info = {"role": role, "type": kind, "n_columns": m, "independent_columns": contrib[column],
                "independently_estimable": contrib[column] == m}

        if group_col and not b["continuous"] and len(set(values)) <= MAX_CROSSTAB_LEVELS:
            tab = {}
            for v, group_value in zip(values, values_of[group_col]):
                if v not in tab:
                    tab[v] = Counter()
                tab[v][group_value] += 1
            crosstab = {}
            for level in sorted(tab):
                crosstab[level] = dict(sorted(tab[level].items()))
            info["crosstab_with_group"] = crosstab

        if not b["continuous"]:
            if len(set(values)) <= MAX_CROSSTAB_LEVELS:
                info["levels"] = dict(sorted(Counter(values).items()))
            else:
                info["levels"] = {}

        if subj_col:
            varying = 0
            for indexes in rows_of.values():
                within = set()
                for i in indexes:
                    within.add(values[i])
                if len(within) > 1:
                    varying += 1
            info["subjects_where_it_varies"] = f"{varying} of {len(rows_of)}"
            info["constant_within_every_subject"] = varying == 0
            info["in_span_of_subject_indicators"] = rank_of([[1.0] * n] + subj_cols + b["cols"]) == r_subj

        if prim_cols:
            info["in_span_of_primary_term"] = rank_of([[1.0] * n] + prim_cols + b["cols"]) == r_prim
        cols_out[column] = info

        # the sentences about this column
        single = None
        if len(set(values)) == 1:
            # the same value in every sample the design uses
            single = values[0]

        if single is not None and not b["continuous"]:
            note(column,
                 f"{column} has a single value (“{single}”) in the samples the design uses, "
                 f"so the design has no column for it: R cannot fit a factor with one level, "
                 f"and step 4 asks you to take {column} out of the formula.",
                 "problem", "single_value")
        elif single is not None:
            note(column,
                 f"{column} has a single value ({single}) in the samples the design uses: "
                 f"its column is a constant, which the intercept already holds, "
                 f"so {column} cannot be estimated independently.",
                 "problem", "not_estimable")
        elif subj_col and info["constant_within_every_subject"]:
            same = f"{column} has the same value in every sample of each subject ({subj_col})"
            if has_subject_term:
                note(column,
                     f"{same}, so it can be written from the subject indicator variables. With subject "
                     f"fixed effects the full design matrix is not full rank, and {column} cannot be "
                     f"estimated independently.",
                     "problem", "subject_level")
            else:
                note(column,
                     f"{same}. No subject term is included, so this does not make the design rank deficient.",
                     kind="subject_level")
        elif not info["independently_estimable"]:
            why = ""
            if info.get("in_span_of_primary_term"):
                primary_names = []
                for name in (group_col, time_col):
                    if name:
                        primary_names.append(name)
                why = (f" It is a function of the primary-design term ({', '.join(sorted(primary_names))}): "
                       f"complete confounding.")
            note(column,
                 f"{contrib[column]} of {m} column(s) of {column} are independent of the rest of the design; "
                 f"the others are linear combinations of other columns, so {column} cannot be estimated "
                 f"independently.{why}",
                 "problem", "not_estimable")

        sparse = []
        if not b["continuous"]:
            for level, k in Counter(values).items():
                if k == 1:
                    sparse.append(level)
        if sparse:
            note(column, f"{column}: level(s) {', '.join(sorted(sparse)[:5])} have a single sample.",
                 kind="sparse")

        miss = 0
        for row in rows:
            if cell(row, column) in MISSING:
                miss += 1
        if miss:
            note(column,
                 f"{column} has no value in {miss} analysed sample(s); they are left out of this check.",
                 kind="missing")
    out["columns"] = cols_out

    # the design as a whole
    if r_full < p:
        note(None,
             f"The full design matrix has {p} columns but rank {r_full}: "
             f"{p - r_full} column(s) are redundant.",
             "problem", "rank")
    if n - r_full <= 0:
        note(None, f"No residual degrees of freedom are left ({n} samples, rank {r_full}).", "problem", "df")
    if out.get("target") and not out["target"]["estimable"]:
        note(None, f"The target effect ({target}) cannot be estimated independently in the full design.",
             "problem", "target")
    elif out.get("target") and n_primary > 1:
        # other primary blocks (for GT the main effects) may be lost without harming the target
        lost = []
        for b in blocks:
            if b["kind"] == "primary" and b["name"] != target and contrib[b["name"]] < len(b["cols"]):
                lost.append(b["name"])
        if lost:
            note(None, f"Not independently estimable here: {', '.join(lost)} (the target {target} still is).",
                 kind="lost")
    note(None, f"Design: {n} samples, {p} columns, rank {r_full}, residual df {n - r_full}.", kind="summary")

    # the other metadata columns, for the "possibly missed" note
    role_cols = set(batch) | set(covs)
    for name in (sample_col, subj_col, group_col, time_col):
        if name:
            role_cols.add(name)
    if subj_col:
        other_columns = {}
        for name in header:
            if name in role_cols:
                continue
            # `indexes` index the complete cases
            constant = True
            for indexes in rows_of.values():
                within = set()
                for i in indexes:
                    within.add(cell(keep[i], name))
                if len(within) != 1:
                    constant = False
            other_columns[name] = {"constant_within_every_subject": constant}
        out["other_columns"] = other_columns

    out["findings"] = findings
    return out


# present() gives three levels: nothing redundant; a redundant column is excluded and the target
# is still estimable; the target is not estimable or no residual df are left
REDUNDANT_KINDS = ("subject_level", "not_estimable", "rank", "lost")


def level_of(checks):
    if "rank" not in checks:
        return None
    t = checks.get("target")
    if (t and not t["estimable"]) or checks["residual_df"] <= 0:
        return 3

    redundant = not checks.get("full_column_rank", True)
    for info in (checks.get("columns") or {}).values():
        if not info.get("independently_estimable", True):
            redundant = True
        if info.get("constant_within_every_subject") and checks.get("subject_term_in_design"):
            redundant = True
    if redundant:
        return 2
    return 1


def present(checks):
    lvl = level_of(checks)
    if lvl is None:
        shown = dict(checks)
        shown["level"] = None
        return shown

    t = checks.get("target")
    still = ""
    if t and lvl == 2:
        still = f" Your primary contrast ({t['term']}) is still estimable."

    out = []
    for finding in checks.get("findings", []):
        f = dict(finding)
        kind = f.get("kind")
        col = f.get("column")
        text = f["text"]
        if f["severity"] == "problem" and kind in REDUNDANT_KINDS:
            f["severity"] = "redundant"
            if kind == "subject_level":
                start = text.split(". With subject fixed effects")[0]
                start = start.split(", so it can be written")[0]
                f["text"] = (start + ", so it can be written from the subject indicator variables "
                             "and is already contained in them. "
                             f"It is excluded from the model that is run.{still}")
            elif kind == "not_estimable":
                # the redundant columns, or the column
                if "the others are" in text:
                    what = "they are"
                else:
                    what = "it is"
                text = text.replace(f"so {col} cannot be estimated independently.",
                                    f"so {what} excluded from the model that is run.")
                f["text"] = text + still
            elif kind == "rank":
                f["text"] = (text.rstrip(".")
                             + f". The redundant columns are excluded from the model that is run.{still}")
        elif f["severity"] == "note" and kind == "lost":
            f["severity"] = "redundant"
            lost = text.split("Not independently estimable here: ")[-1]
            lost = lost.split(" (the target")[0]
            f["text"] = ("Already contained in the other terms and excluded from the model that is run: "
                         f"{lost}.")
            if t:
                f["text"] += f" The target ({t['term']}) is still estimable."
        out.append(f)

    shown = dict(checks)
    shown["findings"] = out
    shown["level"] = lvl
    return shown


def summarise(checks):
    keys = ("n_samples_used", "n_dropped_for_missing_values", "n_columns", "rank", "residual_df",
            "full_column_rank", "target", "skipped")
    shown = present(checks)
    design = {}
    for key in keys:
        if key in checks:
            design[key] = checks[key]
    design["level"] = shown["level"]
    return {"design": design, "findings": shown["findings"]}
