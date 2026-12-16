from statlens.common.core import MISSING
from statlens.common.design_checks import chosen
from statlens.common.input_spec import NO_BATCH, NO_OTHER
from statlens.module2_reasoning.step4_model_specification.code.rows import _card, _formula, _names, _row


def _samples_row(c, answers, header, rows, matrix, kept):
    title = "Samples and variables"
    question = "Are the needed variables there and complete, and do the samples match?"

    at = {}
    for i, name in enumerate(header):
        at[name] = i

    used = [x["column"] for x in c.get("coding", [])]
    n = c.get("n_samples_used", 0)
    dropped = c.get("n_dropped_for_missing_values", 0)

    # how many analysed samples have no value in each column the formula uses
    missing = {}
    for col in used:
        count = 0
        for row in rows:
            if at[col] < len(row) and row[at[col]] in MISSING:
                count += 1
        if count:
            missing[col] = count

    parts = []
    if matrix.get("n_samples") is not None:
        parts.append(f"{matrix['n_samples']} samples in the matrix")
    if kept.get("metadata_rows") is not None:
        parts.append(f"{kept['metadata_rows']} metadata rows")
    parts.append(f"{len(rows)} analysed")
    summary = " · ".join(parts)
    if n != len(rows):
        summary += f" · {n} used in the fit"

    if n == 0:
        actions = [_card("sample_id_column",
                         "Check the sample ID column and the analysis sample range (step 2)")]
        return _row("samples", title, question, "blocked",
                    "No analysed sample has a value in every column the formula uses.", actions=actions)

    # a categorical column with a single value gives the model nothing to use
    one_value = []
    for finding in c.get("findings", []):
        if finding["severity"] == "problem" and "has only one value" in finding["text"]:
            one_value.append(finding["text"])
    if one_value:
        actions = [_formula("Remove the column from the design formula (here)")]
        return _row("samples", title, question, "blocked", " ".join(one_value), actions=actions)

    status = "pass"
    if used:
        details = [f"The formula uses {_names(used)}."]
    else:
        details = ["The formula uses no metadata column."]

    if kept.get("subset"):
        found = kept.get("found_in_matrix", len(rows))
        details.append(f"The analysis is limited to {kept['subset']}: {kept['kept_by_subset']} of the "
                       f"{found} samples that have a metadata row.")

    lost = matrix.get("sample_ids_not_in_metadata") or []
    if lost:
        status = "handled"
        details.append(f"{len(lost)} sample(s) of the matrix have no metadata row and are not analysed: "
                       f"{_names(lost)}.")

    if dropped:
        status = "handled"
        counts = []
        for col, count in missing.items():
            counts.append(f"{col}: {count}")
        details.append(f"{dropped} sample(s) are left out of the fit because they have no value in a column "
                       f"the formula uses ({', '.join(counts)}).")
    elif used:
        details[0] += " None of them has a missing value."

    # columns chosen in 2.4 that the formula does not use
    picked = (chosen(answers, "batch_columns", NO_BATCH)
              + chosen(answers, "relevant_variable_columns", NO_OTHER))
    in_formula = set(used)
    unused = []
    for col in picked:
        if col in at and col not in in_formula:
            unused.append(col)
    if unused:
        if status == "pass":
            status = "note"
        details.append(f"Chosen in 2.4 but not in the formula: {_names(unused)}. They are not adjusted for.")

    return _row("samples", title, question, status, summary, details)
