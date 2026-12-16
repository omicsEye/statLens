from statlens.common.design_checks import chosen
from statlens.common.input_spec import NO_BATCH, NO_OTHER
from statlens.module2_reasoning.step4_model_specification.code.rows import _axes, _card, _formula, _names, _row


def _target_row(c, answers, primary):
    title = "Target estimability"
    question = "Can the model answer your primary contrast?"
    t = c.get("target")
    label = primary.get("primary_contrast")
    ex = c.get("executable") or {}
    if t is None:
        return _row("target", title, question, "note",
                    "Not applicable: there is no term of a primary contrast to test.")

    change = _axes("primary", "Change the primary contrast (step 2, 2.6)")

    if not t["present"]:
        summary = f"The formula has no {t['term']} term, so it does not test your primary contrast ({label})."
        actions = [_formula(f"Add the {t['term']} term to the design formula (here)"), change]
        return _row("target", title, question, "decide", summary, actions=actions)

    if t["estimable"]:
        df = ex.get("target_df")
        if df == t["n_columns"]:
            test = f"; a test of it has {df} degree(s) of freedom."
        elif df:
            test = (f"; a likelihood-ratio test of it, with the interactions that contain it, "
                    f"has {df} degree(s) of freedom.")
        else:
            test = "."
        summary = f"{t['term']}: all {t['n_columns']} column(s) can be estimated" + test

        # terms excluded because the dropped terms hold them: the test counts them too
        held = []
        for x in ex.get("excluded", []):
            if x.get("test_df_added"):
                held.append(x["term"])
        if held:
            if len(held) == 1:
                verb = "is"
                them = "it"
            else:
                verb = "are"
                them = "them"
            detail = (f"The test drops {t['term']} and the terms that contain it, "
                      f"and with them {_names(held)}, which {verb} excluded because those terms hold {them}. "
                      f"The reduced model of your formula would keep {them}: its test would have "
                      f"{ex.get('formula_test_df')} degree(s) of freedom, not {df}.")
            return _row("target", title, question, "note", summary, [detail])
        return _row("target", title, question, "pass", summary)

    # the term cannot be estimated: say why, and what the user can choose
    cause = t.get("cause")
    problem = f"{t['term']} cannot be fully estimated."
    for finding in c.get("findings", []):
        if finding["severity"] == "problem" and finding.get("term") == t["term"]:
            problem = finding["text"]
            break

    if cause == "subject":
        subject_action = _axes("subject", "Change the subject dependence (step 2, 2.7): treat the samples as "
                                          "independent, only if they really are")
        actions = [subject_action, change]
    elif cause == "empty_cell":
        range_action = _card("analysis_sample_range",
                             "Restrict the analysed samples to combinations that all "
                             "have samples (step 2, analysis sample range)")
        actions = [range_action, change]
    elif cause == "confounded":
        hid = t.get("hidden_by") or []
        batch = chosen(answers, "batch_columns", NO_BATCH)
        picked = set(batch) | set(chosen(answers, "relevant_variable_columns", NO_OTHER))
        actions = []
        if t.get("missing_margins"):
            margins = _names(t["missing_margins"])
            actions.append(_formula(f"Write the term with its main effect(s) {margins} "
                                    f"in the design formula (here)"))
        else:
            hidden_picked = []
            in_batch = False
            for h in hid:
                if h in picked:
                    hidden_picked.append(h)
                if h in batch:
                    in_batch = True
            if hidden_picked:
                if in_batch:
                    field = "batch_columns"
                else:
                    field = "relevant_variable_columns"
                actions.append(_card(field, f"Remove {_names(hidden_picked)} from the batch or covariate "
                                            f"columns chosen in 2.4 (step 2)"))
            actions.append(_formula(f"Remove {_names(hid)} from the design formula (here)"))
        actions.append(change)
    else:
        actions = [_formula("Change the design formula (here)"), change]

    return _row("target", title, question, "decide", problem, actions=actions)
