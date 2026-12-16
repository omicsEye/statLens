from statlens.api.config import masked_key
from statlens.common.core import ReasoningError


def answers_by_key(sections):
    answers = {}
    for section in sections.values():
        if isinstance(section, dict):
            for key, value in section.items():
                answers[key] = value
    return answers


# who gave an answer, as a prompt is told: the user's answer and the model's reading of the user's
# description are both the user's own statement of the study
PROMPT_PROVENANCE = {"user": "sourced", "llm": "sourced"}


def card_for_prompts(card):
    rows = card.get("design_card")
    if not isinstance(rows, list):
        return card

    for_prompts = []
    for row in rows:
        if isinstance(row, dict):
            provenance = row.get("field_provenance")
            row = dict(row)
            row["field_provenance"] = PROMPT_PROVENANCE.get(provenance, provenance)
        for_prompts.append(row)

    out = dict(card)
    out["design_card"] = for_prompts
    return out


def need_key(agent="spec"):
    has_key = masked_key(agent)[0]
    if not has_key:
        raise ReasoningError(400, "no_api_key", "No API key is saved",
                             "Save one with statlens.api.config.save_all_agents(provider, endpoint, model, "
                             "api_key), or set STATLENS2_LLM_API_KEY.")
