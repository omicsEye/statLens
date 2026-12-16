from statlens.common.input_spec import PRIMARY_CONTRASTS, QUESTION_GROUP_TIME, QUESTION_GROUPS, QUESTION_OTHER, QUESTION_TIME
from statlens.module1_perception.step2_design_card.code.study import _list, _plural, _q

_PRIMARY = {c["id"]: c for c in PRIMARY_CONTRASTS}


def _samples(s):
    if s.subset:
        return f"the {s.n} samples with {s.subset}"
    return f"all {s.n} analysed samples"


def _groups(s):
    n = len(s.group_levels)
    return f"{n} {_plural(n, 'group')} ({_list(s.group_levels)})"


def _primary_option(label, s):
    spec = _PRIMARY[label]
    if "group" in spec["uses"]:
        group = s.group
    else:
        group = None
    if "time" in spec["uses"]:
        time = s.time
    else:
        time = None

    cmp_, ref, _ = s.pair()
    if s.time_levels:
        base = s.time_levels[0]
    else:
        base = None
    g = _q(s.group, "group column")
    t = _q(s.time, "time column")
    n_g = len(s.group_levels)
    n_t = len(s.time_levels)

    others = []
    for level in s.group_levels:
        if level != ref:
            others.append(level)

    if cmp_:
        who = f"{cmp_} against the reference {ref}"
    elif others:
        who = f"each of {_list(others)} against the reference {ref}"
    else:
        who = "the groups"

    if label == "GT":
        time_points = _list(s.time_levels) or "—"
        description = (f"How the change over time in {t} differs between the groups of {g}: {who}. "
                       f"Time points: {time_points}, with {base} as the baseline. Samples: {_samples(s)}.")
        if cmp_:
            diff = f"The difference between {cmp_} and {ref}"
            alt = (f"That difference departs from its value at the baseline time point ({base}) "
                   f"at one or more time points (the trajectories differ).")
        else:
            diff = f"The differences between {_list(others)} and {ref}"
            alt = (f"Those differences depart from their values at the baseline time point ({base}) "
                   f"at one or more time points (the trajectories differ).")
        null = f"{diff} in {g} is the same at every time point of {t} (parallel trajectories)."

    elif label == "TC":
        later = _list(s.time_levels[1:]) or "—"
        description = (f"Change over time in {t}: the time points {later} compared with the "
                       f"baseline {base}. Samples: {_samples(s)}.")
        null = f"Expression does not differ from the baseline time point ({base}) at any time point of {t}."
        alt = "Expression differs from the baseline time point at one or more time points."

    elif label == "MG":
        description = (f"Overall comparison among the {n_g} groups of {g} ({_list(s.group_levels)}); "
                       f"every other group is measured against the reference {ref}. Samples: {_samples(s)}.")
        null = f"Every non-reference group of {g} has the same adjusted mean as the reference group ({ref})."
        alt = "At least one non-reference group differs from the reference group."

    elif label == "BG":
        if cmp_:
            description = f"{g}: {cmp_} compared with the reference {ref}. Samples: {_samples(s)}."
            null = f"{cmp_} and {ref} have the same adjusted mean."
        else:
            description = (f"Two groups of {g} compared ({n_g} levels: {_list(s.group_levels)}); "
                           f"which two is not stated in the Design card. Samples: {_samples(s)}.")
            null = "The two groups have the same adjusted mean."
        alt = "Their adjusted means differ."

    else:
        description = ("None of GT, TC, MG or BG fits the primary question, "
                       "so no analysis can be set up for it.")
        null = None
        alt = None

    warns = []
    if "group" in spec["uses"]:
        if not s.group:
            warns.append("the Design card has no group variable (2.1): choose the group column")
        elif n_g < 2:
            warns.append(f"the group variable has {n_g} {_plural(n_g, 'level')} in the analysed samples")
        elif label == "MG" and n_g < 3:
            warns.append(f"MG needs three or more groups, the analysed samples have {n_g}")
        elif label == "BG" and not cmp_:
            warns.append(f"BG compares two groups, but the samples have {n_g} "
                         f"and the Design card (2.2) names none")
    if "time" in spec["uses"]:
        if not s.time:
            warns.append("the Design card has no time variable (2.1): choose the time column")
        elif n_t < 2:
            warns.append(f"the time variable has {n_t} {_plural(n_t, 'time point')} in the analysed samples")

    if null is None:
        null_hypothesis = None
    else:
        null_hypothesis = {"formal": spec["h0"], "plain": null}
    if alt is None:
        alternative_hypothesis = None
    else:
        alternative_hypothesis = {"formal": spec["h1"], "plain": alt}

    return {"comparison": {"variables": {"group": group, "time": time}, "description": description},
            "null_hypothesis": null_hypothesis,
            "alternative_hypothesis": alternative_hypothesis,
            "warnings": warns}


def _derive_primary(s):
    question_type = s.answers.get("question_type")
    n_g = len(s.group_levels)
    n_t = len(s.time_levels)

    # "What the question compares" (2.2) decides
    if question_type in (QUESTION_GROUPS, QUESTION_TIME, QUESTION_GROUP_TIME, QUESTION_OTHER):
        said = f"“What the question compares” (2.2) is “{question_type}”"
        if question_type == QUESTION_GROUP_TIME:
            return "GT", "question", f"{said}."
        if question_type == QUESTION_TIME:
            return "TC", "question", f"{said}."
        if question_type == QUESTION_OTHER:
            return "OOS", "question", f"{said}: none of the four structures fits."

        # a difference between groups: BG for two groups, MG for three or more
        cmp_, ref, how = s.pair()
        if how == "design card":
            return "BG", "question", f"{said}, and 2.2 names two groups to compare ({cmp_} against {ref})."
        if n_g >= 3:
            return "MG", "question", f"{said}, among {_groups(s)}, and 2.2 names no two groups to compare."
        return "BG", "question", f"{said}, and the analysed samples have {_groups(s)}."

    # without it the structure of the analysed samples decides
    why = ("No question type is answered: the structure of the analysed samples decides, "
           "with the precedence GT > TC > MG > BG. "
           f"{_q(s.group, 'group variable')} has {n_g} {_plural(n_g, 'level')}, "
           f"{_q(s.time, 'time variable')} has {n_t} {_plural(n_t, 'time point')}")
    if n_g >= 2 and n_t >= 2:
        return "GT", "structure", why + ": groups and time points → GT."
    if n_t >= 2:
        return "TC", "structure", why + ": time points but no groups to compare → TC."
    if n_g >= 3:
        return "MG", "structure", why + ": three or more groups → MG."
    if n_g == 2:
        return "BG", "structure", why + ": two groups → BG."
    return "OOS", "structure", why + ": nothing to compare → OOS."
