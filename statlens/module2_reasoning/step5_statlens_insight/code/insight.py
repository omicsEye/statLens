import re
from pathlib import Path

from statlens.common import core, design_checks
from statlens.common.core import ReasoningError, as_json, primary_for_prompt, selection, subject_for_prompt
from statlens.common.input_spec import INSIGHT
from statlens.module2_reasoning.step4_model_specification.design_formula.code import model_formula

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompt"
PROMPT_FILE = PROMPT_DIR / "insight.md"
# a model that thinks first spends this budget on its thinking too, and needs more time
MAX_TOKENS = 8192
TIMEOUT = 240.0
DECISIONS = tuple(d["id"] for d in INSIGHT["decisions"])

# the seven sections in the order the prompt asks for them: (id, the heading the model writes)
SECTIONS = [(INSIGHT["overview"]["id"], INSIGHT["overview"]["heading"])]
SECTIONS += [(d["id"], d["heading"]) for d in INSIGHT["decisions"]]
SECTIONS += [(INSIGHT["limitations"]["id"], INSIGHT["limitations"]["heading"])]

# what the model is told of the earlier batch & covariates review, and of the analysis parameters
REVIEW_KEYS = ("batch", "covariates", "possibly_missed")
PARAMETER_KEYS = ("test", "test_chosen_by", "reduced_model", "contrast", "test_degrees_of_freedom",
                  "alpha", "alpha_chosen_by")


def load_prompt():
    return core.load_prompt(PROMPT_FILE)


def review_for_prompt(review):
    if review is None:
        return None
    if not isinstance(review, dict):
        raise ReasoningError(400, "bad_request", "The request cannot be read",
                             "review is not valid JSON of the expected shape.")
    out = {}
    for key in REVIEW_KEYS:
        out[key] = review.get(key)
    return out


def parameters_for_prompt(params):
    if params is None:
        return None
    if not isinstance(params, dict):
        raise ReasoningError(400, "bad_request", "The request cannot be read",
                             "analysis_parameters is not valid JSON of the expected shape.")
    out = {}
    for key in PARAMETER_KEYS:
        value = params.get(key)
        if isinstance(value, (str, int, float, type(None))):
            out[key] = value
    return out


# a heading as a model writes one: "## Batch", "**Batch**", "Batch:", "3. Batch"
_ALIASES = {
    "overview": "overview",
    "primary contrast": "primary_contrast",
    "subject dependence": "subject_dependence",
    "batch": "batch",
    "batch columns": "batch",
    "other covariates": "covariates",
    "covariates": "covariates",
    "design formula": "design_formula",
    "limitations": "limitations",
    "limitations of the design": "limitations",
}
_MARK = r"(?:#{1,6}\s*|\*\*|__)"
# a colon, plain or fullwidth
_COLON = "[:\uff1a]"
_ONLY = re.compile(r"^\s*" + _MARK + r"?\s*(?:\d+[.)]\s*)?([A-Za-z][A-Za-z ]*?)\s*"
                   + _COLON + r"?\s*(?:\*\*|__)?\s*" + _COLON + r"?\s*$")
# "**Batch:** the text" or "**Batch**: the text"; a bold word without the colon is only emphasis
_WITH = re.compile(r"^\s*(?:\*\*|__)\s*(?:\d+[.)]\s*)?([A-Za-z][A-Za-z ]*?)\s*"
                   r"(?:" + _COLON + r"\s*(?:\*\*|__)|(?:\*\*|__)\s*" + _COLON + r")\s*(\S.*)$")


def _heading(line):
    for rx in (_ONLY, _WITH):
        m = rx.match(line)
        if not m:
            continue
        name = m.group(1).strip().lower()
        if name not in _ALIASES:
            continue
        if rx is _WITH:
            rest = m.group(2)
        else:
            rest = ""
        return _ALIASES[name], rest
    return None


def _plain(text):
    unmarked = re.sub(r"(\*\*|__|`)", "", text)
    return re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", unmarked).strip()


def parse(text):
    reply = (text or "").strip()
    if reply.startswith("```"):
        reply = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", reply).strip()

    lines_of = {}
    current = None
    for line in reply.splitlines():
        heading = _heading(line)
        if heading:
            current = heading[0]
            if current not in lines_of:
                lines_of[current] = []
            line = heading[1]
            if not line.strip():
                continue
        if current is not None:
            lines_of[current].append(line)

    sections = {}
    for section_id, lines in lines_of.items():
        sections[section_id] = "\n\n".join(_paragraphs(lines))
    return sections


def _paragraphs(lines):
    paragraphs = []
    current = []
    for line in lines:
        if not line.strip() or re.match(r"^\s*(?:[-*•]|\d+[.)])\s+", line):
            if current:
                paragraphs.append(" ".join(current))
            current = []
        if line.strip():
            current.append(line.strip())
    if current:
        paragraphs.append(" ".join(current))

    out = []
    for paragraph in paragraphs:
        plain = _plain(paragraph)
        if plain:
            out.append(plain)
    return out


def validate(sections, found, formula_check=None):
    errors = []
    for section_id, heading in SECTIONS:
        if sections.get(section_id):
            continue
        if sections.get(section_id) is not None:
            state = "empty"
        else:
            state = "missing"
        errors.append(f"the section '{heading}' is {state}")
    if errors:
        return None, errors, []

    decisions = {}
    for decision in DECISIONS:
        decisions[decision] = sections[decision]
    insight = {"overview": sections["overview"], "decisions": decisions,
               "limitations": sections["limitations"]}

    texts = []
    for section_id, heading in SECTIONS:
        texts.append(sections[section_id])
    blob = " ".join(texts).lower()

    # every problem the design checks found has to be named in the text: a warning, never an error
    warns = []
    for finding in found.get("findings", []):
        if finding["severity"] not in ("problem", "redundant"):
            continue
        column = finding["column"]
        if column and column.lower() not in blob:
            warns.append(f"the Insight does not mention {column}, which the design checks flagged")

    # the same for the terms the check of the formula flagged; `factor(x)` is read as x
    for finding in (formula_check or {}).get("findings", []):
        if finding["severity"] not in ("problem", "redundant"):
            continue
        base = re.sub(r"^factor\((.*)\)$", r"\1", finding["term"] or "").strip("`")
        if base and ":" not in base and base.lower() not in blob:
            warns.append(f"the Insight does not mention {base}, which the check of the formula flagged")

    return insight, [], warns


def generate(matrix_file, metadata_raw, answers, card, primary, subject, review, formula, params, backend):
    primary = primary_for_prompt(primary)
    subject = subject_for_prompt(subject)
    review = review_for_prompt(review)
    params = parameters_for_prompt(params)
    system, user_tmpl, version = load_prompt()

    st = core.study(matrix_file, metadata_raw, answers)
    checks = design_checks.analyse(answers, st["header"], st["rows"], primary, subject)
    found = design_checks.present(checks)

    # the formula is checked again here, from the text the user left
    formula_check = model_formula.check(formula or "", answers, st["header"], st["rows"], primary, subject)
    if not formula_check["parse"]["ok"]:
        raise ReasoningError(400, "bad_formula", "The design formula cannot be read",
                             formula_check["parse"]["error"] + " Fix it in step 4, Model specification.")

    # the formula step 4 proposes tells whether the user edited it; spacing does not count
    from_step_4 = design_checks.propose(answers, st["header"], st["rows"], primary, subject)
    formula_text = " ".join(formula.split())
    proposed_text = " ".join(from_step_4.split())
    design_formula = {"formula": formula_text, "formula_from_step_4": from_step_4,
                      "edited_by_user": formula_text != proposed_text}

    blocks = {
        "DESIGN_CARD_JSON": as_json(card),
        "SELECTION_JSON": as_json(selection(answers)),
        "PRIMARY_CONTRAST_JSON": as_json(primary),
        "SUBJECT_DEPENDENCE_JSON": as_json(subject),
        "BATCH_COVARIATES_REVIEW_JSON": as_json(review),
        "DESIGN_FORMULA_JSON": as_json(design_formula),
        "ANALYSIS_PARAMETERS_JSON": as_json(params),
        "FILE_FACTS_JSON": as_json(st["facts"]),
        "DESIGN_CHECKS_JSON": as_json(found),
        "FORMULA_CHECK_JSON": as_json(formula_check),
        "METADATA_TSV": st["meta_text"],
    }
    messages = core.build_messages(system, user_tmpl, blocks)

    raw = core.ask(messages, backend, MAX_TOKENS, TIMEOUT)
    insight, errors, warns = validate(parse(raw), found, formula_check)
    if errors:
        raise core.reject_reply(errors, raw)

    out = {"ok": True}
    out.update(insight)
    out["design_checks"] = design_checks.summarise(checks)
    out["warnings"] = warns
    out["run"] = core.run_info(version, backend)
    return out
