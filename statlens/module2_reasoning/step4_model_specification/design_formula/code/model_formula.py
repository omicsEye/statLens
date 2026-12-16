import re

from statlens.common import core
from statlens.common.core import MISSING, is_num, levels_in_order, matrix_of, primary_for_prompt, select_rows, subject_for_prompt
from statlens.common.design_checks import MAX_WORK, adds_rank, chosen, is_plain, plain, propose, quote, rank_of
from statlens.common.input_spec import NO_BATCH, NO_OTHER
from statlens.module2_reasoning.step4_model_specification.code import estimability

_TOKEN = re.compile(
    r"\s*(?:(?P<op>[~+:*])"
    r"|(?P<fac>factor\(\s*(?:`(?P<fq>[^`]+)`|(?P<fi>[A-Za-z.][A-Za-z0-9._]*))\s*\))"
    r"|`(?P<q>[^`]+)`"
    r"|(?P<id>[A-Za-z.][A-Za-z0-9._]*)"
    r"|(?P<num>[0-9]+(?:\.[0-9]+)?)"
    r"|(?P<bad>\S))")


def parse(formula, header):
    def fail(msg):
        return {"ok": False, "error": msg}

    toks = []
    for m in _TOKEN.finditer(formula or ""):
        bare = m.group("fi") or m.group("id")
        # R would not read it as a column: if, TRUE, .5a
        if bare and not is_plain(bare):
            return fail(f"{bare} is not a name R reads as it is: write it in backticks, `{bare}`.")
        if m.group("op"):
            toks.append(("op", m.group("op")))
        elif m.group("fac"):
            toks.append(("col", (m.group("fq") or m.group("fi"), True)))
        elif m.group("q") or m.group("id"):
            toks.append(("col", (m.group("q") or m.group("id"), False)))
        elif m.group("num"):
            toks.append(("num", m.group("num")))
        else:
            bad = m.group("bad")
            return fail(f"{bad!r} is not supported here. Use metadata columns joined by +, with : or * for "
                        f"interactions, and factor(column) to make a column categorical. "
                        f"An intercept is always included.")

    if not toks or toks[0] != ("op", "~"):
        return fail("The formula must start with ~, for example ~ group + time_day.")
    toks = toks[1:]
    if not toks:
        return fail("The formula has no terms after ~ (write ~ 1 for an intercept only).")
    if toks == [("num", "1")]:
        return {"ok": True, "terms": []}

    terms = []
    i = 0
    while i < len(toks):
        # one term: columns joined by : or *
        group = []
        ops = set()
        while True:
            if i < len(toks) and toks[i][0] == "num":
                return fail("Only metadata columns can appear in the formula. An intercept is always "
                            "included; removing it (0 or -1) is not supported here.")
            if i >= len(toks) or toks[i][0] != "col":
                message = "Expected a column name"
                if i:
                    message += f" after {toks[i - 1][1]!r}"
                return fail(message + ".")
            col, as_factor = toks[i][1]
            if col not in header:
                columns = ", ".join(header)
                return fail(f"{col!r} is not a column of metadata.tsv (columns: {columns}).")
            group.append({"column": col, "as_factor": as_factor})
            i += 1
            more = i < len(toks) and toks[i] in (("op", ":"), ("op", "*"))
            if not more:
                break
            ops.add(toks[i][1])
            i += 1

        names = {f["column"] for f in group}
        if len(names) < len(group):
            return fail("A column appears twice in one term.")
        if len(ops) > 1:
            return fail("Mixing : and * in one term is not supported; write the terms out with +.")

        if ops == {"*"}:
            # a*b is a + b + a:b: every combination of the columns
            n = len(group)
            for mask in range(1, 1 << n):
                combination = []
                for k in range(n):
                    if mask >> k & 1:
                        combination.append(group[k])
                terms.append(combination)
        else:
            terms.append(group)

        if i < len(toks):
            if toks[i] != ("op", "+"):
                return fail(f"Expected + between terms, got {toks[i][1]!r}.")
            i += 1
            if i >= len(toks):
                return fail("The formula ends with +.")

    # a factor() wrapper anywhere makes that column categorical.
    # `first` is the order in which the columns first appear in the formula
    wrapped = set()
    first = {}
    for term in terms:
        for f in term:
            if f["as_factor"]:
                wrapped.add(f["column"])
            if f["column"] not in first:
                first[f["column"]] = len(first)

    # one entry per set of columns. R writes the variables of a term in the order in which they first
    # appear in the formula, and the first one is the one whose columns change fastest
    out = []
    seen = set()
    for term in terms:
        key = frozenset(f["column"] for f in term)
        if key in seen:
            continue
        seen.add(key)
        factors = []
        for column in first:
            if column in key:
                factors.append({"column": column, "as_factor": column in wrapped})
        out.append(factors)
    return {"ok": True, "terms": out}


def term_name(term):
    names = []
    for f in term:
        if f["as_factor"]:
            names.append(f"factor({quote(f['column'])})")
        else:
            names.append(quote(f["column"]))
    return ":".join(names)


def levels_of(values, ref=None):
    levels = levels_in_order(values)
    if ref not in levels:
        return levels
    others = [x for x in levels if x != ref]
    return [ref] + others


def _columns_of(values, categorical, full, ref=None, scale=True):
    if not categorical:
        xs = [float(v) for v in values]
        # scaled for the rank; as they are for the matrix that is downloaded
        div = 1.0
        if scale:
            largest = max([abs(x) for x in xs], default=0)
            if largest:
                div = largest
        return [[x / div for x in xs]]

    # one column per level; without the first level unless `full`
    levels = levels_of(values, ref)
    if not full:
        levels = levels[1:]
    columns = []
    for level in levels:
        column = []
        for v in values:
            if v == level:
                column.append(1.0)
            else:
                column.append(0.0)
        columns.append(column)
    return columns


def _labelled(var, values, categorical, full, ref=None, scale=True):
    cols = _columns_of(values, categorical, full, ref, scale)
    if not categorical:
        return [(((var, None),), cols[0])]
    levels = levels_of(values, ref)
    if not full:
        levels = levels[1:]
    labelled = []
    for level, column in zip(levels, cols):
        labelled.append((((var, level),), column))
    return labelled


def _times_labelled(a, b):
    out = []
    for label_b, col_b in b:
        for label_a, col_a in a:
            product = [x * y for x, y in zip(col_a, col_b)]
            out.append((label_a + label_b, product))
    return out


def _build_blocks(terms, col, categorical, ref_of, n, scale=True):
    blocks = [{"name": "(intercept)", "cols": [[1.0] * n], "labels": [()], "vars": frozenset(), "term": None,
               "missing_margins": []}]
    coded = []
    # the terms before the current one. R's order: by degree, then as written
    earlier = []
    for term in sorted(terms, key=len):
        names = [f["column"] for f in term]
        key = frozenset(names)
        name = term_name(term)
        labelled = None
        coding = []
        for f in names:
            # R: a factor gets one column per level (no contrast) when the term without it
            # does not lie in an earlier term
            rest = key - {f}
            marginal = not rest
            for e in earlier:
                if rest <= e:
                    marginal = True
            full = categorical[f] and not marginal
            ref = (ref_of.get(f) or (None, ""))[0]
            one = _labelled(f, col[f], categorical[f], full=full, ref=ref, scale=scale)
            if full:
                coding.append((f, ":".join(sorted(rest))))
            if labelled is None:
                labelled = one
            else:
                labelled = _times_labelled(labelled, one)
        if labelled is None:
            labelled = []

        labels = []
        cols = []
        for label, column in labelled:
            labels.append(label)
            cols.append(column)
        missing_margins = []
        for f, missing in coding:
            missing_margins.append(missing)
            coded.append((name, f, missing, len(labelled)))
        blocks.append({"name": name, "cols": cols, "labels": labels, "vars": key, "term": term,
                       "missing_margins": missing_margins})
        earlier.append(key)
    return blocks, coded


def _r_column_name(term, labels):
    parts = []
    for f, (_, level) in zip(term, labels):
        part = term_name([f])
        if level is not None:
            part += f"{level}"
        parts.append(part)
    return ":".join(parts)


def _label_name(labels):
    parts = []
    for var, level in labels:
        if level is None:
            parts.append(var)
        else:
            parts.append(f"{var}_{level}")
    return plain("_x_".join(parts))


def _cell_text(labels):
    parts = []
    for var, level in labels:
        if level is not None:
            parts.append(f"{var} = {level}")
    return " and ".join(parts)


def _label_text(labels):
    cond = _cell_text(labels)
    numeric = []
    for var, level in labels:
        if level is None:
            numeric.append(var)
    num = " × ".join(numeric)
    if cond:
        one = f"1 where {cond}, otherwise 0"
    else:
        one = ""
    if num and cond:
        return f"{num} × ({one})"
    return num or one


def _target_cause(target, blocks, in_subject, flat):
    if target["name"] in in_subject:
        return "subject", [], []

    empty = []
    for label, column in zip(target["labels"], target["cols"]):
        if not any(column):
            empty.append(_cell_text(label))
    if empty:
        return "empty_cell", [], empty

    # the terms without which the term could be estimated
    m = len(target["cols"])
    hiders = []
    for b in blocks[1:]:
        if b is target:
            continue
        rest = [x for x in blocks if x is not b]
        rest_without_target = [x for x in rest if x is not target]
        if rank_of(flat(rest)) - rank_of(flat(rest_without_target)) == m:
            hiders.append(b["name"])
    if hiders:
        return "confounded", hiders, []
    return "other", [], []


def check(formula, answers, header, rows, primary, subject, references=None, with_matrix=False):
    parsed = parse(formula, header)
    if not parsed["ok"]:
        return {"parse": parsed}
    terms = parsed["terms"]

    at = {}
    for i, name in enumerate(header):
        at[name] = i

    used = set()
    for term in terms:
        for f in term:
            used.add(f["column"])
    used = sorted(used)

    def cell(row, c):
        if at[c] < len(row):
            return row[at[c]]
        return ""

    # a row with a missing value in a column the formula uses is left out (R's na.omit)
    keep_idx = []
    for i, row in enumerate(rows):
        complete = True
        for c in used:
            if cell(row, c) in MISSING:
                complete = False
                break
        if complete:
            keep_idx.append(i)
    keep = [rows[i] for i in keep_idx]
    n = len(keep)

    out = {"parse": {"ok": True, "terms": [term_name(t) for t in terms]}, "n_samples_used": n,
           "n_dropped_for_missing_values": len(rows) - n}
    findings = []

    def note(term, severity, text):
        findings.append({"term": term, "severity": severity, "text": text})

    if n == 0:
        note(None, "problem", "No analysed sample has a value in every column the formula uses.")
        out["findings"] = findings
        return out

    # a column of numbers is numeric unless it is wrapped in factor(); any other column is categorical
    col = {}
    wrapped = {}
    categorical = {}
    for c in used:
        col[c] = [cell(row, c) for row in keep]
        wrapped[c] = False
        for term in terms:
            for f in term:
                if f["as_factor"] and f["column"] == c:
                    wrapped[c] = True
        if wrapped[c]:
            categorical[c] = True
        else:
            categorical[c] = not all(is_num(v) for v in col[c])

    for c in used:
        if categorical[c] and len(set(col[c])) < 2:
            note(None, "problem", f"{c} has only one value in the analysed samples, so it cannot be used.")

    comparison = primary.get("comparison") or {}
    variables = comparison.get("variables") or {}
    if isinstance(references, dict):
        given = references
    else:
        given = {}

    # the reference level of each categorical column, and who chose it. the group column defaults
    # to the reference group of the design card, any other column to its first level
    ref_of = {}
    for c in used:
        if not categorical[c]:
            continue
        levels = levels_of(col[c])
        if not levels:
            continue
        if given.get(c) in levels:
            ref_of[c] = (given[c], "you")
        elif c == variables.get("group") and answers.get("reference_group") in levels:
            ref_of[c] = (answers["reference_group"], "design card")
        else:
            ref_of[c] = (levels[0], "default")

    blocks, coded = _build_blocks(terms, col, categorical, ref_of, n)
    for coded_term, factor, missing, n_cols in coded:
        note(coded_term, "note",
             f"{coded_term}: {missing} is not in the formula, so R gives {factor} one column per level "
             f"inside this term ({n_cols} columns in all).")

    def flat(some_blocks):
        columns = []
        for b in some_blocks:
            for column in b["cols"]:
                columns.append(column)
        return columns

    p = len(flat(blocks))
    if n * p * min(n, p) * (len(blocks) + 1) > MAX_WORK:
        out["skipped"] = "The model is too large for the rank checks here."
        note(None, "note", out["skipped"])
        out["findings"] = findings
        return out

    # which columns add anything to the columns before them
    flags = adds_rank(flat(blocks))
    pos = 0
    for b in blocks:
        b["keep"] = flags[pos:pos + len(b["cols"])]
        pos += len(b["cols"])
        if b["cols"] and not any(b["keep"]):
            b["status"] = "dropped"
        elif not all(b["keep"]):
            b["status"] = "partial"
        else:
            b["status"] = "kept"
    r_full = sum(flags)

    # seq: how many columns of a term add something to the terms before it
    # contrib: what is left of a term when it is taken out of the full model
    seq = {}
    contrib = {}
    for b in blocks[1:]:
        others = [x for x in blocks if x is not b]
        seq[b["name"]] = sum(b["keep"])
        contrib[b["name"]] = r_full - rank_of(flat(others))

    out["n_columns"] = p
    out["rank"] = r_full
    out["residual_df"] = n - r_full
    out["full_column_rank"] = r_full == p
    term_rows = []
    for b in blocks[1:]:
        term_rows.append({"name": b["name"], "n_columns": len(b["cols"]),
                          "independent_columns": seq[b["name"]]})
    out["terms"] = term_rows

    # the term of the primary contrast
    label = primary.get("primary_contrast")
    group_var = variables.get("group")
    time_var = variables.get("time")
    wanted = {"GT": {group_var, time_var}, "TC": {time_var}, "MG": {group_var}, "BG": {group_var}}
    want = wanted.get(label)
    target = None
    tname = None
    if want and None not in want:
        for b in blocks[1:]:
            if b["vars"] == frozenset(want):
                target = b
                break
        if len(want) > 1:
            tname = ":".join(sorted(want))
        else:
            tname = list(want)[0]

        if target is None:
            out["target"] = {"term": tname, "present": False}
        else:
            target_ok = contrib[target["name"]] == len(target["cols"])
            out["target"] = {"term": target["name"], "present": True, "n_columns": len(target["cols"]),
                             "independent_columns": contrib[target["name"]], "estimable": target_ok}
            # the model without the term of the primary contrast, for a likelihood-ratio test.
            # an interaction that contains the term goes with it
            left = []
            for term in terms:
                columns = {f["column"] for f in term}
                if not frozenset(want) <= columns:
                    left.append(term_name(term))
            if left:
                out["reduced"] = "~ " + " + ".join(left)
            else:
                out["reduced"] = "~ 1"

    # the subject term: a factor of the subject column on its own
    subj_col = (subject.get("subject") or {}).get("variable") or answers.get("biological_unit_id_column")
    subj_block = None
    for b in blocks[1:]:
        if b["vars"] == frozenset({subj_col}) and subj_col in at:
            subj_block = b
            break

    # the terms that can be written from the subject indicator variables
    r_subj = None
    in_subject = set()
    if subj_block:
        r_subj = rank_of(flat([blocks[0], subj_block]))
        for b in blocks[1:]:
            if b is not subj_block and rank_of(flat([blocks[0], subj_block, b])) == r_subj:
                in_subject.add(b["name"])

    # why the term of the primary contrast cannot be estimated: the subjects, a combination with
    # no sample, or another term
    ok_target = target is not None and out["target"]["estimable"]
    cause = None
    hiders = []
    empty = []
    if target is not None and not ok_target:
        cause, hiders, empty = _target_cause(target, blocks, in_subject, flat)
        out["target"]["cause"] = cause
        out["target"]["hidden_by"] = hiders
        out["target"]["empty_cells"] = empty
        # R coded the term without its main effect
        if cause == "confounded" and target["missing_margins"]:
            out["target"]["missing_margins"] = target["missing_margins"]

    if ok_target:
        still = f" Your primary contrast ({target['name']}) is not affected."
    else:
        still = ""

    # one finding per term that cannot be fully estimated
    for b in blocks[1:]:
        m = len(b["cols"])
        if seq[b["name"]] == m and not (b is target and not ok_target):
            continue
        # the subject columns are not at fault: the terms inside them are reported
        if b is subj_block and in_subject:
            continue

        if b is target:
            if cause == "subject":
                note(b["name"], "problem",
                     f"The term that tests your primary contrast ({b['name']}) can be written from the "
                     f"subject indicator variables ({subj_col}): every sample of a subject has the same "
                     f"value of it, so it measures a difference between subjects, which the subjects' own "
                     f"baselines already absorb. It cannot be estimated while {quote(subj_col)} is in the "
                     f"formula.")
            elif cause == "empty_cell":
                if len(empty) > 1:
                    combinations = "these combinations"
                    them = "them"
                else:
                    combinations = "this combination"
                    them = "it"
                cells = "; ".join(empty)
                note(b["name"], "problem",
                     f"No sample has {combinations}, so the column(s) that compare {them} cannot be "
                     f"estimated: {cells}.")
            elif cause == "confounded":
                if len(hiders) == 1:
                    them = "it"
                else:
                    them = "them"
                terms_text = ", ".join(hiders)
                note(b["name"], "problem",
                     f"The term that tests your primary contrast ({b['name']}) cannot be told apart from "
                     f"{terms_text}: only {contrib[b['name']]} of its {m} column(s) carry information that "
                     f"is not already in {them}.")
            else:
                note(b["name"], "problem",
                     f"The term that tests your primary contrast ({b['name']}) cannot be fully estimated "
                     f"here: only {contrib[b['name']]} of its {m} column(s) are independent of the rest of "
                     f"the formula.")
        elif b["name"] in in_subject:
            note(b["name"], "redundant",
                 f"{b['name']} can be written from the subject indicator variables ({subj_col}): every "
                 f"sample of a subject has the same value of it. It is already contained in "
                 f"{quote(subj_col)}, so it is excluded from the model that is run.{still}")
        else:
            note(b["name"], "redundant",
                 f"Only {seq[b['name']]} of the {m} column(s) of {b['name']} add anything to the terms "
                 f"before it; the others can be written from earlier columns, so they are excluded from the "
                 f"model that is run.{still}")

    if r_full < p:
        note(None, "redundant",
             f"The formula has {p} columns but rank {r_full}: {p - r_full} column(s) are redundant. A "
             f"matrix like this cannot be given to DESeq2 as it is, so the model that is run excludes the "
             f"redundant columns.{still}")
    if n - r_full <= 0:
        note(None, "problem", f"No residual degrees of freedom are left ({n} samples, rank {r_full}).")
    if want and None not in want and target is None:
        note(None, "problem",
             f"The formula has no {tname} term, so it does not test your primary contrast ({label}).")
    miss = len(rows) - n
    if miss:
        note(None, "note",
             f"{miss} analysed sample(s) have no value in a column the formula uses and are left out.")
    note(None, "note", f"Model matrix: {n} samples, {p} columns, rank {r_full}, residual df {n - r_full}.")
    out["findings"] = findings

    severities = [f["severity"] for f in findings]
    if "problem" in severities:
        out["level"] = 3
    elif "redundant" in severities:
        out["level"] = 2
    else:
        out["level"] = 1

    # how each column is coded
    coding = []
    for c in used:
        entry = {"column": c}
        if categorical[c]:
            entry["kind"] = "categorical"
        else:
            entry["kind"] = "numeric"
        entry["as_factor"] = wrapped[c]
        entry["numeric_values"] = all(is_num(v) for v in col[c])
        if categorical[c]:
            entry["n_levels"] = len(set(col[c]))
        else:
            entry["n_levels"] = None
        if c in ref_of:
            entry["levels"] = levels_of(col[c], ref_of[c][0])[:100]
            entry["reference"] = ref_of[c][0]
            entry["reference_source"] = ref_of[c][1]
        else:
            entry["levels"] = None
            entry["reference"] = None
            entry["reference_source"] = None
        coding.append(entry)
    out["coding"] = coding

    # what each term is for
    batch_cols = set(chosen(answers, "batch_columns", NO_BATCH))
    cov_cols = set(chosen(answers, "relevant_variable_columns", NO_OTHER))
    if want and None not in want:
        want_set = frozenset(want)
    else:
        want_set = None
    target_text = {"GT": "Target: how the difference between the groups changes over time (your primary "
                         "contrast)",
                   "TC": "Target: how expression changes over time (your primary contrast)",
                   "MG": "Target: the difference between the groups (your primary contrast)",
                   "BG": "Target: the difference between the groups (your primary contrast)"}
    roles = []
    for b in blocks[1:]:
        v = b["vars"]
        if len(v) == 1:
            one = list(v)[0]
        else:
            one = None

        if want_set is not None and v == want_set:
            kind = "target"
            text = target_text.get(label, "Target: your primary contrast")
        elif b is subj_block:
            kind = "subject"
            text = "Subject: each subject has its own baseline (subject fixed effects)"
        elif want_set is not None and v < want_set:
            # GT: the group or the time on its own
            kind = "design"
            if one == variables.get("group"):
                text = "Baseline difference between the groups (part of the primary-contrast design)"
            else:
                text = "Change over time in the reference group (part of the primary-contrast design)"
        elif one in batch_cols:
            kind = "batch"
            text = f"Batch: adjusts for differences between the {one} levels"
        elif one in cov_cols:
            kind = "covariate"
            text = f"Covariate: adjusts for {one}"
        else:
            kind = "added"
            text = "Added by you: not one of your decisions in step 2"
        roles.append({"term": b["name"], "role": kind, "text": text, "status": b["status"]})
    out["roles"] = roles

    # the model that is run keeps only the columns that add something to the columns before them;
    # a term that loses columns is written as explicit columns
    tblocks = blocks[1:]
    # blocks are in R's order, so the terms inside a term come first
    as_term = []
    for k, b in enumerate(tblocks):
        stays = b["status"] == "kept"
        for j, inner in enumerate(tblocks):
            if inner is not b and inner["vars"] < b["vars"] and not as_term[j]:
                stays = False
        as_term.append(stays)

    taken = set(header)
    items = []
    added = []
    added_name = {}
    for k, b in enumerate(tblocks):
        if b["status"] == "dropped":
            continue
        if as_term[k]:
            items.append((b, b["name"]))
            continue

        # the terms inside this one that are not kept as terms
        inside = []
        for j, inner in enumerate(tblocks):
            if inner is not b and inner["vars"] < b["vars"] and not as_term[j]:
                inside.append(inner["name"])

        if b["status"] == "partial":
            why = (f"only {sum(b['keep'])} of its {len(b['cols'])} columns add anything to the terms "
                   f"before it, so only those stay, written as explicit columns")
        elif inside:
            if len(inside) == 1:
                was = "was"
                them = "it"
            else:
                was = "were"
                them = "them"
            inside_text = ", ".join(inside)
            why = (f"{inside_text} {was} excluded, and R codes {b['name']} differently without {them}, "
                   f"so the term is written as explicit columns")
        else:
            why = "the term is written as explicit columns"

        for j, (label_j, kept) in enumerate(zip(b["labels"], b["keep"])):
            if not kept:
                continue
            new_name = _label_name(label_j)
            while new_name in taken:
                new_name += "_"
            taken.add(new_name)
            items.append((b, quote(new_name)))
            added_name[(k, j)] = new_name
            parts = []
            for var, level in label_j:
                parts.append({"column": var, "level": level})
            added.append({"name": new_name, "text": _label_text(label_j), "from_term": b["name"],
                          "reason": why, "parts": parts})

    def write(some_items):
        if not some_items:
            return "~ 1"
        texts = [text for _, text in some_items]
        return "~ " + " + ".join(texts)

    # the reduced model drops the term of the primary contrast and every term that contains it
    reduced_items = []
    for b, text in items:
        if target is not None and target["vars"] <= b["vars"]:
            continue
        reduced_items.append((b, text))

    # a term held by the dropped terms is missing from the reduced model too, so the test counts
    # its degrees of freedom as well
    added_df = {}
    own_df = None
    if target is not None:
        red = []
        for b in blocks:
            if target["vars"] <= b["vars"]:
                continue
            for column, kept in zip(b["cols"], b["keep"]):
                if kept:
                    red.append(column)
        r_red = rank_of(red)

        all_lost = []
        for b in tblocks:
            if b["status"] == "kept" or target["vars"] <= b["vars"]:
                continue
            lost = []
            for column, kept in zip(b["cols"], b["keep"]):
                if not kept:
                    lost.append(column)
            extra = rank_of(red + lost) - r_red
            if extra:
                added_df[b["name"]] = extra
            all_lost.extend(lost)
        if added_df:
            own_df = r_full - rank_of(red + all_lost)

    excluded = []
    for b in tblocks:
        if b["status"] == "kept":
            continue
        if b["name"] in in_subject:
            why = (f"already contained in {quote(subj_col)}: "
                   f"every sample of a subject has the same value of it")
        elif b["status"] == "dropped":
            why = "its columns can be written from the terms before it"
        else:
            why = f"only {sum(b['keep'])} of its {len(b['cols'])} columns add anything to the terms before it"
        entry = {"term": b["name"], "status": b["status"], "n_columns": len(b["cols"]),
                 "kept_columns": sum(b["keep"]), "reason": why}
        if b["name"] in added_df:
            entry["test_df_added"] = added_df[b["name"]]
        excluded.append(entry)

    # the likelihood-ratio test has as many degrees of freedom as the model that is run has columns
    # that the reduced model has not
    test_df = None
    if target is not None:
        test_df = 0
        for b in tblocks:
            if target["vars"] <= b["vars"]:
                test_df += sum(b["keep"])

    run_formula = write(items)
    executable = {"formula": run_formula}
    if target is not None:
        executable["reduced"] = write(reduced_items)
    else:
        executable["reduced"] = None
    executable["n_columns"] = r_full
    executable["rank"] = r_full
    executable["excluded"] = excluded
    executable["added"] = added
    executable["target_df"] = test_df
    if own_df is not None:
        executable["formula_test_df"] = own_df
    executable["changed"] = re.sub(r"\s+", "", run_formula) != re.sub(r"\s+", "", formula)
    out["executable"] = executable

    if with_matrix:
        # the numbers as they are in the data, not as they were scaled for the rank
        raw, _ = _build_blocks(terms, col, categorical, ref_of, n, scale=False)
        names = ["(Intercept)"]
        columns = [raw[0]["cols"][0]]
        for k, b in enumerate(tblocks):
            if b["status"] == "dropped":
                continue
            raw_block = raw[k + 1]
            for j, label_j in enumerate(b["labels"]):
                if as_term[k]:
                    names.append(_r_column_name(b["term"], label_j))
                    columns.append(raw_block["cols"][j])
                elif b["keep"][j]:
                    names.append(added_name[(k, j)])
                    columns.append(raw_block["cols"][j])
        values = []
        for i in range(n):
            values.append([column[i] for column in columns])
        out["matrix"] = {"columns": names, "rows": keep_idx, "values": values}

    return out


def formulate(matrix_sample_ids, metadata_raw, answers, primary, subject, formula, references=None,
              family=None):
    primary = primary_for_prompt(primary)
    subject = subject_for_prompt(subject)
    header, body, _ = core.read_metadata(metadata_raw)
    rows, matrix, kept = select_rows(answers, header, body, matrix_of(matrix_sample_ids))

    proposed = propose(answers, header, rows, primary, subject)
    if formula is None:
        text = proposed
    else:
        text = formula
    out = check(text, answers, header, rows, primary, subject, references)
    # the six questions of the Design & Estimability Checks
    out["table"] = estimability.build(out, answers, header, rows, primary, subject, matrix, kept, family)
    return {"ok": True, "proposed": proposed, "formula": text, "check": out}
