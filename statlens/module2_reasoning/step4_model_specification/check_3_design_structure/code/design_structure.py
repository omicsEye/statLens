from collections import Counter

from statlens.common.core import MISSING, levels_in_order, subjects
from statlens.common.design_checks import chosen
from statlens.common.input_spec import NO_BATCH
from statlens.module2_reasoning.step4_model_specification.code.rows import _names, _row


def structure(answers, header, rows, primary, subject):
    at = {}
    for i, name in enumerate(header):
        at[name] = i

    comparison = primary.get("comparison") or {}
    variables = comparison.get("variables") or {}
    group = variables.get("group")
    if group not in at:
        group = None
    time = variables.get("time")
    if time not in at:
        time = None

    subj = (subject.get("subject") or {}).get("variable")
    if subj not in at:
        subj = answers.get("biological_unit_id_column")
        if subj not in at:
            subj = None

    batch = []
    for col in chosen(answers, "batch_columns", NO_BATCH):
        if col in at:
            batch.append(col)

    used = []
    for col in [group, time, subj] + batch:
        if col and col not in used:
            used.append(col)

    def cell(row, col):
        if at[col] < len(row):
            return row[at[col]]
        return ""

    # the samples with a value in every column that is used
    keep = []
    for row in rows:
        complete = True
        for col in used:
            if cell(row, col) in MISSING:
                complete = False
        if complete:
            keep.append(row)

    out = {"n_samples": len(keep), "group": group, "time": time, "subject": subj, "batch": batch,
           "subject_dependence": subject.get("subject_dependence")}

    if group:
        group_values = [cell(row, group) for row in keep]
        group_counts = {}
        for level, n in sorted(Counter(group_values).items()):
            group_counts[level] = n
        out["group_counts"] = group_counts

    if group and time:
        g_levels = levels_in_order([cell(row, group) for row in keep])
        t_levels = levels_in_order([cell(row, time) for row in keep])
        counts = Counter()
        for row in keep:
            counts[(cell(row, group), cell(row, time))] += 1

        table = {}
        empty = []
        single = []
        smallest = None
        for g in g_levels:
            table[g] = {}
            for t in t_levels:
                n = counts.get((g, t), 0)
                table[g][t] = n
                if n == 0:
                    empty.append([g, t])
                if n == 1:
                    single.append([g, t])
                if smallest is None or n < smallest:
                    smallest = n
        if smallest is None:
            smallest = 0
        out["cells"] = {"table": table, "empty": empty, "single": single, "smallest": smallest}

    if subj:
        # the rows of each subject
        subject_rows = []
        for indexes in subjects([cell(row, subj) for row in keep]).values():
            subject_rows.append([keep[i] for i in indexes])

        sizes = [len(one) for one in subject_rows]
        info = {"n": len(subject_rows),
                "min_samples": min(sizes, default=0),
                "max_samples": max(sizes, default=0)}

        if group:
            in_more_than_one_group = 0
            single_groups = []
            for one in subject_rows:
                groups = set()
                for row in one:
                    groups.add(cell(row, group))
                if len(groups) > 1:
                    in_more_than_one_group += 1
                if len(groups) == 1:
                    single_groups.append(list(groups)[0])
            per_group = {}
            for level, n in sorted(Counter(single_groups).items()):
                per_group[level] = n
            info["in_more_than_one_group"] = in_more_than_one_group
            info["per_group"] = per_group

        if time:
            every_time = set()
            for row in keep:
                every_time.add(cell(row, time))
            with_every_time_point = 0
            for one in subject_rows:
                times = set()
                for row in one:
                    times.add(cell(row, time))
                if times == every_time:
                    with_every_time_point += 1
            info["with_every_time_point"] = with_every_time_point

        out["subjects"] = info

    out["batch_levels"] = []
    for col in batch:
        levels = Counter()
        for row in keep:
            levels[cell(row, col)] += 1
        entry = {"column": col, "n_levels": len(levels)}

        if group and len(levels) > 1:
            # the group levels that each batch level occurs in
            groups_of = {}
            for level in levels:
                groups_of[level] = set()
            for row in keep:
                groups_of[cell(row, col)].add(cell(row, group))

            levels_in_one_group = 0
            for groups in groups_of.values():
                if len(groups) == 1:
                    levels_in_one_group += 1
            every_level = levels_in_one_group == len(groups_of)
            entry["levels_in_one_group"] = levels_in_one_group
            entry["every_level_in_one_group"] = every_level and len(out["group_counts"]) > 1

        out["batch_levels"].append(entry)

    return out


def _structure_row(st):
    title = "Design structure"
    question = "Do the real combinations of group, time, subject and batch support the design?"
    summary = []
    notes = []
    sub = st.get("subjects")
    group = st.get("group")
    time = st.get("time")

    if sub:
        if sub["min_samples"] == sub["max_samples"]:
            each = f"{sub['max_samples']} samples each"
        else:
            each = f"{sub['min_samples']} to {sub['max_samples']} samples each"
        summary.append(f"{sub['n']} subjects ({st['subject']}), {each}.")

        if group:
            if sub["in_more_than_one_group"] == 0:
                per_group = sub.get("per_group") or {}
                counts = []
                for level, n in per_group.items():
                    counts.append(f"{level}: {n}")
                summary.append(f"Every subject stays within one {group} level ({', '.join(counts)}).")
            else:
                summary.append(f"{sub['in_more_than_one_group']} of {sub['n']} subjects have samples "
                               f"in more than one {group} level.")

        if time and sub["with_every_time_point"] < sub["n"]:
            missing = sub["n"] - sub["with_every_time_point"]
            notes.append(f"{missing} of {sub['n']} subjects miss at least one {time} value.")

        if st.get("subject_dependence") == "IND" and sub["max_samples"] > 1:
            notes.append(f"The samples are treated as independent (subject dependence IND), "
                         f"but {st['subject']} has up to {sub['max_samples']} samples per subject.")

        if st.get("subject_dependence") == "PR" and sub["max_samples"] == 1:
            notes.append(f"Subject dependence is paired / repeated, "
                         f"but every {st['subject']} has a single sample.")

    cells = st.get("cells")
    if cells:
        if not cells["empty"]:
            summary.append(f"Every {group} × {time} combination has samples "
                           f"(the smallest has {cells['smallest']}).")
        else:
            empty = []
            for g, t in cells["empty"]:
                empty.append(f"{group} = {g} and {time} = {t}")
            notes.append(f"No sample for {_names(empty)}.")

        if cells["single"]:
            single = []
            for g, t in cells["single"]:
                single.append(f"{group} = {g} and {time} = {t}")
            notes.append(f"{len(cells['single'])} combination(s) have a single sample: {_names(single)}.")
    elif group:
        counts = []
        for level, n in st["group_counts"].items():
            counts.append(f"{level} {n}")
        summary.append(f"{group}: {', '.join(counts)}.")

    for b in st.get("batch_levels", []):
        if b.get("every_level_in_one_group"):
            notes.append(f"Every {b['column']} level occurs in only one {group} level, "
                         f"so {b['column']} and {group} cannot be told apart.")

    if not summary:
        summary.append(f"{st['n_samples']} samples.")

    if notes:
        status = "note"
    else:
        status = "pass"
    return _row("structure", title, question, status, " ".join(summary), notes)
