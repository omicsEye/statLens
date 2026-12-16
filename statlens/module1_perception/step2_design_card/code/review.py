from statlens.common import core
from statlens.common.core import ReasoningError
from statlens.common.input_spec import REVIEW_VERDICT_IDS as VERDICTS

from . import derive_axes


def validate(res, label, labels):
    errors = []
    verdict = res.get("verdict")
    explanation = res.get("explanation")
    more = res.get("more_suitable")

    if verdict not in VERDICTS:
        errors.append(f"verdict must be one of {', '.join(VERDICTS)}; got {verdict!r}")
    if not (isinstance(explanation, str) and explanation.strip()):
        errors.append("explanation is empty")

    if more is not None:
        if not isinstance(more, dict):
            errors.append("more_suitable must be null or an object with a label and a reason")
        else:
            if more.get("label") not in labels:
                errors.append(f"more_suitable.label must be one of {', '.join(labels)}; "
                              f"got {more.get('label')!r}")
            elif more["label"] == label:
                errors.append(f"more_suitable.label must differ from the label in force ({label})")
            if not str(more.get("reason") or "").strip():
                errors.append("more_suitable.reason is empty")
            if verdict == "fits":
                errors.append("more_suitable must be null when the verdict is fits")

    if errors:
        return errors, None

    if more is None:
        more_suitable = None
    else:
        more_suitable = {"label": more["label"], "reason": str(more["reason"]).strip()}
    review = {"verdict": verdict, "explanation": explanation.strip(), "more_suitable": more_suitable}
    return [], review


def _refuse_oos(what):
    title = f"The {what} is out of scope"
    message = "No analysis can be set up for it, so there is nothing to review. Change it in step 2."
    return ReasoningError(400, "out_of_scope", title, message)


def _study(matrix_file, metadata_raw, answers):
    matrix = core.read_matrix(matrix_file)
    header, body, text = core.read_metadata(metadata_raw)
    facts = core.file_facts(answers, header, body, matrix)
    meta_text = core.metadata_text(text)
    derived = derive_axes.derive(matrix["sample_ids"], metadata_raw, answers)
    return facts, meta_text, derived


def _review(prompt_file, blocks, label, labels, code_warnings, backend):
    system, user_tmpl, version = core.load_prompt(prompt_file)
    messages = core.build_messages(system, user_tmpl, blocks)
    raw = core.ask(messages, backend)

    res = core.extract_json_object(raw, "verdict")
    if res is None:
        errors = ["the reply contains no JSON object with verdict"]
        review = None
    else:
        errors, review = validate(res, label, labels)
    if errors:
        raise core.reject_reply(errors, raw)

    # a verdict that says "fits" against what the code found is shown together with it
    warns = []
    if review["verdict"] == "fits" and code_warnings:
        found = "; ".join(code_warnings)
        warns.append(f"the model says it fits, but the code found: {found}")

    out = {"ok": True}
    out.update(review)
    out["label"] = label
    out["warnings"] = warns
    out["run"] = core.run_info(version, backend)
    return out
