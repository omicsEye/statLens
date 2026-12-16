from statlens.common.input_spec import MODEL_RECOMMENDATION, SCALE_LOGGED
from statlens.module2_reasoning.step4_model_specification.code.rows import _card, _family, _row

FAMILIES = tuple(MODEL_RECOMMENDATION["models"])
# the only model family steps 5 to 7 fit (NB GLM, with DESeq2)
FITTED = MODEL_RECOMMENDATION["run_by_statlens"]
FAMILY_SOURCE = {"llm": "recommended by the model", "user": "chosen by you"}


def _count(x):
    if isinstance(x, int) and not isinstance(x, bool) and x > 0:
        return x
    return 0


def family_row(family, answers):
    title = "Model family"
    question = "Is the model an NB GLM, the one steps 5 to 7 fit?"

    if isinstance(family, dict):
        f = family
    else:
        f = {}
    name = f.get("family")
    if name not in FAMILIES:
        summary = ("No model family is in force: generate the statistical model recommendation in step 3 "
                   "(again, if it is out of date), or choose a family there.")
        actions = [_family("Choose the model family (step 3)")]
        return _row("family", title, question, "decide", summary, actions=actions)

    who = FAMILY_SOURCE.get(f.get("source"), "chosen")
    other = None
    if isinstance(f.get("name"), str) and f.get("name").strip():
        other = f.get("name")
    if name == "Other" and other:
        shown = f"{name} ({other.strip()})"
    else:
        shown = name

    if name != FITTED:
        summary = (f"{shown}, {who} in step 3. Steps 5 to 7 fit only an {FITTED} with DESeq2, "
                   f"so this model cannot be fitted here.")
        actions = [_family("Choose the model family (step 3)")]
        return _row("family", title, question, "blocked", summary, actions=actions)

    # an NB GLM cannot take decimals, values below 0 or values that were log-transformed
    values = None
    if isinstance(f.get("values"), dict):
        values = f.get("values")
    decimals = 0
    negatives = 0
    if values:
        decimals = _count(values.get("decimals"))
        negatives = _count(values.get("negatives"))

    against = []
    if decimals:
        against.append(f"{decimals:,} values of the matrix are not whole numbers")
    if negatives:
        against.append(f"{negatives:,} are below 0")
    if answers.get("log_scale") == SCALE_LOGGED:
        against.append("2.5 says the values were log-transformed")

    if against:
        reasons = "; ".join(against)
        summary = (f"{FITTED}, {who} in step 3, but {reasons}: an {FITTED} needs whole-number counts "
                   f"of 0 or more, before any log. Upload the raw counts (step 1), "
                   f"or correct what 2.5 says the matrix holds.")
        actions = [_card("value_unit", "Open 2.5 Data context")]
        return _row("family", title, question, "blocked", summary, actions=actions)

    details = []
    if not values:
        details.append("The values of the matrix were not read (2.0 Data Description), so whether they are "
                       "whole numbers of 0 or more was not checked here.")
    summary = f"{FITTED}, {who} in step 3: the model steps 5 to 7 fit."
    return _row("family", title, question, "pass", summary, details)
