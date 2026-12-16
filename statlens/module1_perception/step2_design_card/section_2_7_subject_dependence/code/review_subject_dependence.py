from pathlib import Path

from statlens.common import core
from statlens.common.core import as_json, primary_for_prompt, subject_for_prompt
from statlens.common.input_spec import SUBJECT_LABELS
from statlens.module1_perception.step2_design_card.code.review import _refuse_oos, _review, _study

# the prompt of this section, next to code/
PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompt"
PROMPT_FILE = PROMPT_DIR / "review-subject-dependence.md"


def load_prompt():
    return core.load_prompt(PROMPT_FILE)


def review_subject(matrix_file, metadata_raw, answers, card, primary, subject, backend):
    primary = primary_for_prompt(primary)
    subject = subject_for_prompt(subject)
    label = subject["subject_dependence"]
    primary_label = primary["primary_contrast"]
    if primary_label == "OOS":
        raise _refuse_oos("primary contrast")
    if label == "OOS":
        raise _refuse_oos("subject dependence")

    facts, meta_text, derived = _study(matrix_file, metadata_raw, answers)
    derived_subject = derived["subject"]["derived_for"][primary_label]
    code_warnings = derived["subject"]["options"][label]["warnings"]

    # the decision under review, with what the code derives from the files
    decision = dict(subject)
    decision["derivation"] = {"derived_label": derived_subject["label"],
                              "reason": derived_subject["reason"],
                              "code_warnings": code_warnings}

    blocks = {"DESIGN_CARD_JSON": as_json(card),
              "PRIMARY_CONTRAST_JSON": as_json(primary),
              "SUBJECT_DEPENDENCE_JSON": as_json(decision),
              "FILE_FACTS_JSON": as_json(facts),
              "METADATA_TSV": meta_text}
    return _review(PROMPT_FILE, blocks, label, SUBJECT_LABELS, code_warnings, backend)
