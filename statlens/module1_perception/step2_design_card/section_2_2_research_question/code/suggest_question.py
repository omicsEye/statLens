from collections import Counter
from pathlib import Path

from statlens.common import core
from statlens.common.core import MISSING, ReasoningError, as_json
from statlens.common.input_spec import QUESTION_GROUP_TIME, QUESTION_GROUPS, QUESTION_TIME, SUGGESTED
from statlens.module1_perception.step2_design_card.code import derive_axes

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompt"
PROMPT_FILE = PROMPT_DIR / "suggest-question.md"
MAX_QUESTION = 2000
AGAIN = "suggest again, or write the question yourself"


def load_prompt():
    return core.load_prompt(PROMPT_FILE)


def _count(n, one, many):
    if n == 1:
        return f"{n} {one}"
    return f"{n} {many}"


def feasible(matrix_sample_ids, metadata_raw, answers):
    s = derive_axes.study_of(matrix_sample_ids, metadata_raw, answers)

    group_counts = Counter()
    for v in s.group_values:
        if v not in MISSING:
            group_counts[v] += 1
    time_counts = Counter()
    for v in s.time_values:
        if v not in MISSING:
            time_counts[v] += 1

    # the groups and the time points with their sample counts, in R's order
    groups = {}
    for g in s.group_levels:
        groups[g] = group_counts[g]
    time_points = {}
    for t in s.time_levels:
        time_points[t] = time_counts[t]

    n_g = len(s.group_levels)
    n_t = len(s.time_levels)
    if s.group:
        why_g = f"“{s.group}” has {_count(n_g, 'level', 'levels')} in the analysed samples"
    else:
        why_g = "there is no group variable"
    if s.time:
        why_t = f"“{s.time}” has {_count(n_t, 'time point', 'time points')} in the analysed samples"
    else:
        why_t = "there is no time variable"

    options = {
        QUESTION_GROUPS: {"feasible": n_g >= 2, "why": why_g},
        QUESTION_TIME: {"feasible": n_t >= 2, "why": why_t},
        QUESTION_GROUP_TIME: {"feasible": n_g >= 2 and n_t >= 2, "why": f"{why_g}; {why_t}"},
    }
    return {"group_variable": s.group, "groups": groups,
            "time_variable": s.time, "time_points": time_points,
            "analysed_samples": s.n, "subset": s.subset,
            "options": options}


def validate(res, feas):
    # no question, or a kind of question the samples cannot carry: the reply is refused
    errors = []
    question = res.get("research_question")
    kind = res.get("question_type")
    if not (isinstance(question, str) and question.strip()):
        errors.append("research_question is empty")
    elif len(question.strip()) > MAX_QUESTION:
        errors.append(f"research_question is longer than {MAX_QUESTION} characters")

    allowed = []
    for option, info in feas["options"].items():
        if info["feasible"]:
            allowed.append(option)
    if kind not in allowed:
        errors.append(f"question_type must be one of the feasible options ({'; '.join(allowed)}); "
                      f"got {kind!r}")
    if errors:
        return errors, None, []

    # two groups that do not fit are only dropped
    dropped = []
    cmp_ = res.get("comparison_group")
    ref = res.get("reference_group")
    levels = list(feas["groups"])
    comparison_group = None
    reference_group = None
    if cmp_ is not None or ref is not None:
        both_names = isinstance(cmp_, str) and isinstance(ref, str)
        if kind == QUESTION_TIME:
            dropped.append("the two groups were left out: a question about time only compares no groups")
        elif not (both_names and cmp_ in levels and ref in levels and cmp_ != ref):
            named = ", ".join(levels) or "none"
            dropped.append(f"the two groups were left out: they must be two different levels of "
                           f"“{feas['group_variable']}” ({named}); the reply gave {cmp_!r} and {ref!r}")
        else:
            comparison_group = cmp_
            reference_group = ref

    basis = res.get("basis")
    if isinstance(basis, str):
        basis = basis.strip()
    else:
        basis = ""
    proposal = {"research_question": question.strip(), "question_type": kind,
                "comparison_group": comparison_group, "reference_group": reference_group, "basis": basis}
    return [], proposal, dropped


def generate(matrix_file, metadata_raw, answers, card, description, backend):
    text = core.description_text(description)
    mx = core.read_matrix(matrix_file)
    header, body, _ = core.read_metadata(metadata_raw)
    facts = core.file_facts(answers, header, body, mx)
    feas = feasible(mx["sample_ids"], metadata_raw, answers)
    if not any(info["feasible"] for info in feas["options"].values()):
        raise ReasoningError(400, "nothing_to_compare", "No question can be proposed",
                             "The analysed samples have no group variable with two or more levels and no "
                             "time variable with two or more time points. Set them in 2.1, or check the "
                             "subset in 2.2.")

    # the rows of the card the model reads: all but the four answers it proposes
    rows = []
    for row in card.get("design_card") or []:
        if isinstance(row, dict) and row.get("key") in SUGGESTED:
            continue
        rows.append(row)

    system, user_tmpl, version = load_prompt()
    blocks = {"DESCRIPTION_TEXT": text, "DESIGN_CARD_JSON": as_json({"design_card": rows}),
              "FEASIBLE_JSON": as_json(feas), "FILE_FACTS_JSON": as_json(facts)}
    messages = core.build_messages(system, user_tmpl, blocks)
    raw = core.ask(messages, backend)
    res = core.extract_json_object(raw, "research_question")
    if res is None:
        errors = ["the reply contains no JSON object with research_question"]
        proposal = None
        dropped = []
    else:
        errors, proposal, dropped = validate(res, feas)
    if errors:
        raise core.reject_reply(errors, raw, again=AGAIN)

    basis = proposal.pop("basis")
    return {"ok": True, "proposal": proposal, "basis": basis, "dropped": dropped, "feasible": feas,
            "run": core.run_info(version, backend)}
