from statlens.common.input_spec import PRIMARY_LABELS, SUBJECT_LABELS
from statlens.module1_perception.step2_design_card.section_2_6_primary_contrast.code.derive_primary_contrast import _derive_primary, _primary_option
from statlens.module1_perception.step2_design_card.section_2_7_subject_dependence.code.derive_subject_dependence import _derive_subject, _subject_option

from .study import study_of


def derive(matrix_sample_ids, metadata_raw, answers):
    s = study_of(matrix_sample_ids, metadata_raw, answers)
    label, basis, why = _derive_primary(s)

    # every option comes back with its own words, whichever one is derived
    primary_options = {}
    for option in PRIMARY_LABELS:
        primary_options[option] = _primary_option(option, s)

    # the subject dependence follows the primary contrast: one answer for each possible primary contrast
    derived_for = {}
    for primary in PRIMARY_LABELS:
        subject_label, reason = _derive_subject(s, primary)
        derived_for[primary] = {"label": subject_label, "reason": reason}

    subject_options = {}
    for option in SUBJECT_LABELS:
        subject_options[option] = _subject_option(option, s)

    if s.unit:
        n_subjects = s.n_units
    else:
        n_subjects = None

    return {
        "ok": True,
        "primary": {"derived": label, "basis": basis, "reason": why, "options": primary_options},
        "subject": {"derived_for": derived_for, "options": subject_options},
        "samples": {"analysed": s.n, "subset": s.subset, "groups": s.group_levels,
                    "time_points": s.time_levels, "subjects": n_subjects},
    }
