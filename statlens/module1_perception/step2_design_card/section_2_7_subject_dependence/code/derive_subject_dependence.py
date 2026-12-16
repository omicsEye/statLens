from statlens.common.input_spec import SUBJECT_DEPENDENCES, YES
from statlens.module1_perception.step2_design_card.code.study import _plural, _q

_SUBJECT = {c["id"]: c for c in SUBJECT_DEPENDENCES}
# characters of the user's own words quoted in a description
MAX_QUOTE = 300


def _subject_facts(s, groups=True):
    lo, hi = s.sizes
    if lo == hi:
        samples = f"{lo}"
    else:
        samples = f"{lo}–{hi}"
    parts = [f"{s.n_units} subjects", f"{samples} {_plural(hi, 'sample')} each"]

    if s.with_all_times is not None and s.repeated:
        n_times = len(s.time_levels)
        if s.with_all_times == s.n_units:
            parts.append(f"every subject has all {n_times} values of {_q(s.time)}")
        else:
            parts.append(f"{s.with_all_times} of {s.n_units} subjects "
                         f"have all {n_times} values of {_q(s.time)}")

    if groups and s.crossing is not None and s.repeated:
        if not s.crossing:
            parts.append(f"each subject stays within one {_q(s.group)} level")
        else:
            parts.append(f"{s.crossing} of {s.n_units} subjects appear in more than one {_q(s.group)} level")

    return ", ".join(parts)


def _quote(s):
    text = (s.answers.get("sampling_relationship") or "").strip()
    if not text:
        return ""
    quoted = text[:MAX_QUOTE]
    if len(text) > MAX_QUOTE:
        quoted += "…"
    return f" The Design card (2.3) describes the sampling: “{quoted}”"


def _independent_why(s):
    if s.answers.get("shared_biological_origin") != YES:
        return ("The Design card says no samples share a biological origin (2.3), "
                "so every analysed sample is independent.")
    if not s.unit:
        return ("The Design card names no subject column (2.3), "
                "so every analysed sample is treated as independent.")
    if not s.repeated:
        return (f"Each analysed sample has its own value in {_q(s.unit)} "
                f"({s.n_units} subjects, one sample each), so no subject contributes more than one sample "
                f"and the samples are independent.")
    return "Every analysed sample is treated as independent: no subject term is included."


def _subject_option(label, s):
    spec = _SUBJECT[label]
    warns = []

    if label == "IND":
        variable = None
        description = _independent_why(s)
        if s.unit and s.repeated:
            if s.n_repeated == 1:
                have = "has"
            else:
                have = "have"
            warns.append(f"{s.n_repeated} {_plural(s.n_repeated, 'subject')} of {_q(s.unit)} "
                         f"{have} more than one analysed sample")
        term = {"formal": spec["formal"], "plain": spec["plain"]}

    elif label == "PR":
        variable = s.unit
        if s.unit:
            description = f"{_q(s.unit)} identifies the subjects: {_subject_facts(s)}.{_quote(s)}"
            if not s.repeated:
                warns.append("no subject has more than one analysed sample, "
                             "so there is nothing for subject effects to pair")
        else:
            description = f"One fixed effect per subject; the subject column is not chosen.{_quote(s)}"
            warns.append("the Design card names no subject column (2.3): choose the subject column")
        plain = (f"A separate fixed effect for every subject in {_q(s.unit, 'subject column')}, "
                 f"so each subject has its own level.")
        term = {"formal": spec["formal"], "plain": plain}

    else:
        variable = None
        term = None
        description = ("The dependence among the samples cannot be written with subject fixed effects: "
                       "it needs random, mixed or nested effects, which this analysis does not have.")
        if s.unit and s.group and s.repeated and not s.crossing:
            description += (f" In these samples every subject of {_q(s.unit)} stays within one "
                            f"{_q(s.group)} level, so subject fixed effects would absorb a comparison "
                            f"between groups.")

    return {"subject": {"variable": variable, "description": description},
            "subject_term": term,
            "warnings": warns}


def _derive_subject(s, primary):
    if s.answers.get("shared_biological_origin") != YES:
        return "IND", "2.3 says the samples share no biological origin."
    if not s.unit:
        return "IND", "2.3 names no subject column."
    if not s.repeated:
        facts = _subject_facts(s, groups=False)
        return "IND", f"No subject of {_q(s.unit)} has more than one analysed sample ({facts})."

    between_groups = primary in ("BG", "MG")
    if between_groups and s.crossing == 0:
        # no subject is seen in more than one group
        facts = _subject_facts(s, groups=False)
        why = (f"The primary contrast is {primary} and every subject of {_q(s.unit)} stays within one "
               f"{_q(s.group)} level ({facts}): subject fixed effects would absorb the group effect, "
               f"so the group comparison cannot be estimated with this model. "
               f"It would need random or mixed effects.")
        return "OOS", why
    if between_groups and s.crossing:
        if s.crossing == s.n_units:
            note = "every subject is seen in more than one level, so the groups are compared within subjects"
        else:
            note = (f"the group comparison is informed only by the {s.crossing} of {s.n_units} subjects "
                    f"seen in more than one level")
        return "PR", f"Subjects repeat ({_subject_facts(s)}); {note}."
    return "PR", f"Subjects repeat ({_subject_facts(s)})."
