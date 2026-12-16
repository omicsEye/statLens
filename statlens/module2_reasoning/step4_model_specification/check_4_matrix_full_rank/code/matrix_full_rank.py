from statlens.module2_reasoning.step4_model_specification.code.rows import _row


def _rank_row(c):
    title = "Matrix full rank"
    question = "Are any terms redundant or completely confounded with each other?"
    if "rank" not in c:
        return _row("rank", title, question, "note", c.get("skipped") or "The rank could not be checked.")

    p = c["n_columns"]
    r = c["rank"]
    ex = c.get("executable") or {}
    if r == p:
        return _row("rank", title, question, "pass", f"{p} columns, rank {r}: every column adds something.")

    target = (c.get("target") or {}).get("term")
    details = []
    for x in ex.get("excluded", []):
        text = f"{x['term']}: {x['reason']}"
        if x["term"] == target:
            text += " (the term of your primary contrast: see the last check)"
        details.append(text)

    summary = (f"{p - r} of {p} columns are redundant and are excluded from the model that is run; "
               f"{r} columns remain.")
    return _row("rank", title, question, "handled", summary, details)
