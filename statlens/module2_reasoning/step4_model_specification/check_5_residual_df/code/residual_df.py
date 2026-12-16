from statlens.module2_reasoning.step4_model_specification.code.rows import _formula, _row


def _df_row(c):
    title = "Residual degrees of freedom"
    question = "Are there too many parameters for the number of samples?"
    if "rank" not in c:
        return _row("df", title, question, "note", c.get("skipped") or "Not checked.")

    n = c["n_samples_used"]
    r = c["rank"]
    df = n - r
    if df <= 0:
        summary = f"No residual degrees of freedom are left ({n} samples, rank {r})."
        actions = [_formula("Remove terms from the design formula (here)")]
        return _row("df", title, question, "blocked", summary, actions=actions)

    summary = f"{n} samples − rank {r} = {df} residual degrees of freedom."
    if 2 * r > n:
        details = ["The model uses more than half of the samples' degrees of freedom."]
        return _row("df", title, question, "note", summary, details)
    return _row("df", title, question, "pass", summary, [])
