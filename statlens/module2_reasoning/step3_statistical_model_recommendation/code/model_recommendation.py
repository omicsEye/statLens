import math
import statistics
from pathlib import Path

from statlens.common import core
from statlens.common.core import BLANK, MISSING, as_json, matrix_rows, number, plain_number, primary_for_prompt, text_of
from statlens.common.input_spec import MODEL_RECOMMENDATION, SCALE_LOGGED

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompt"
PROMPT = PROMPT_DIR / "model-recommendation.md"
MODELS = tuple(MODEL_RECOMMENDATION["models"])
VERDICTS = tuple(v["id"] for v in MODEL_RECOMMENDATION["verdicts"])
# the only model steps 5 to 7 fit (with DESeq2)
FITTED = MODEL_RECOMMENDATION["run_by_statlens"]
COUNT_MODELS = ("NB GLM", "Poisson GLM")
BETA = "Beta regression"
OTHER = "Other"
# by_mean is given for a mean below 1, from 1 to 10, and so on, and of 1000 or more
MEAN_EDGES = (1, 10, 100, 1000)


def load_prompt():
    return core.load_prompt(PROMPT)


def _cell(row, j):
    if j < len(row):
        return row[j].strip(BLANK)
    return ""


def _sig(x, digits=3):
    if x is None or x == 0 or not math.isfinite(x):
        return x
    decimals = digits - 1 - math.floor(math.log10(abs(x)))
    return plain_number(round(x, decimals))


def _ranks(xs):
    def value_at(i):
        return xs[i]

    order = sorted(range(len(xs)), key=value_at)
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def _correlation(a, b):
    if len(a) < 3:
        return None
    mean_a = statistics.fmean(a)
    mean_b = statistics.fmean(b)
    sab = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b))
    saa = sum((x - mean_a) ** 2 for x in a)
    sbb = sum((y - mean_b) ** 2 for y in b)
    if saa > 0 and sbb > 0:
        return sab / math.sqrt(saa * sbb)
    return None


def _slope(xs, ys):
    if len(xs) < 3:
        return None
    mean_x = statistics.fmean(xs)
    mean_y = statistics.fmean(ys)
    sxx = sum((x - mean_x) ** 2 for x in xs)
    if sxx > 0:
        sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        return sxy / sxx
    return None


def _samples(mx, answers, header, body, primary):
    rows = core.select_rows(answers, header, body, mx)[0]
    at = {}
    for i, name in enumerate(header):
        at[name] = i

    def column(name):
        if isinstance(name, str) and name in at:
            return name
        return None

    # the first column of each sample ID, as R's match() takes it
    first = {}
    for i, sample in enumerate(mx["sample_ids"]):
        if sample not in first:
            first[sample] = i + 1

    sample_col = column(answers.get("sample_id_column"))
    if not sample_col:
        # nothing links the metadata to the matrix: every column, no cells
        return list(first.values()), None, []

    comparison = (primary or {}).get("comparison") or {}
    named = comparison.get("variables") or {}
    group = column(named.get("group")) or column(answers.get("main_condition_variable"))
    time = column(named.get("time")) or column(answers.get("time_variable"))
    by = []
    for name in (group, time):
        if name and name not in by:
            by.append(name)

    cols = []
    cells = []
    seen = set()
    for row in rows:
        if at[sample_col] < len(row):
            sample = row[at[sample_col]]
        else:
            sample = ""
        if sample in seen or sample not in first:
            continue
        seen.add(sample)
        cols.append(first[sample])

        key = []
        in_a_cell = True
        for name in by:
            if at[name] < len(row):
                value = row[at[name]]
            else:
                value = ""
            key.append(value)
            if value in MISSING:
                in_a_cell = False
        if in_a_cell:
            cells.append(tuple(key))
        else:
            cells.append(None)
    return cols, cells, by


def value_facts(matrix_file, mx, answers, header, body, primary=None):
    cols, cells, by = _samples(mx, answers, header, body, primary)
    n = 0
    missing = 0
    not_numbers = 0
    decimals = 0
    below_0 = 0
    exactly_0 = 0
    between = 0
    exactly_1 = 0
    above_1 = 0
    lo = math.inf
    hi = -math.inf
    totals = [0.0] * len(cols)
    features = 0
    all_zero = 0
    zero_in_most = 0

    for row in matrix_rows(matrix_file):
        features += 1
        here = 0
        zeros = 0
        for k, j in enumerate(cols):
            text = _cell(row, j)
            if text in MISSING:
                missing += 1
                continue
            x = number(text)
            if x is None:
                not_numbers += 1
                continue
            here += 1
            totals[k] += x
            lo = min(lo, x)
            hi = max(hi, x)
            if not x.is_integer():
                decimals += 1
            if x < 0:
                below_0 += 1
            elif x == 0:
                exactly_0 += 1
                zeros += 1
            elif x < 1:
                between += 1
            elif x == 1:
                exactly_1 += 1
            else:
                above_1 += 1
        n += here
        if here > 0 and zeros == here:
            all_zero += 1
        if zeros * 2 > here:
            zero_in_most += 1

    # whole numbers of 0 or more are counts, scaled by their totals
    counts = n > 0 and not decimals and not below_0

    if n:
        smallest = plain_number(lo)
        largest = plain_number(hi)
        zero_share = round(100 * exactly_0 / n, 1)
        sample_totals = _totals(totals)
        mean_variance = _mean_variance(matrix_file, cols, cells, by, totals, counts)
    else:
        smallest = None
        largest = None
        zero_share = None
        sample_totals = None
        mean_variance = {"not_counted": "the analysed samples hold no value that is a number"}

    values = {"n": n, "missing": missing, "not_numbers": not_numbers, "decimals": decimals,
              "below_0": below_0, "exactly_0": exactly_0, "between_0_and_1": between,
              "exactly_1": exactly_1, "above_1": above_1, "min": smallest, "max": largest,
              "whole_numbers_at_least_0": counts}
    zero_facts = {"share_percent": zero_share, "features_all_zero": all_zero,
                  "features_zero_in_most": zero_in_most}
    return {"analysed_samples": len(cols), "features": features, "values": values, "zeros": zero_facts,
            "sample_totals": sample_totals, "mean_variance": mean_variance}


def _totals(totals):
    ordered = sorted(totals)
    mean = statistics.fmean(ordered)
    smallest = ordered[0]
    largest = ordered[-1]

    out = {"min": _sig(smallest, 4), "median": _sig(statistics.median(ordered), 4), "max": _sig(largest, 4)}
    if smallest > 0:
        out["max_over_min"] = _sig(largest / smallest, 3)
    else:
        out["max_over_min"] = None
    if len(ordered) > 1 and mean > 0:
        out["cv_percent"] = _sig(100 * statistics.stdev(ordered) / mean, 3)
    else:
        out["cv_percent"] = None
    return out


def _mean_variance(matrix_file, cols, cells, by, totals, counts):
    # for counts, a sample whose values are all 0 has no size factor
    keep = []
    for k in range(len(cols)):
        if not counts or totals[k] > 0:
            keep.append(k)

    # the samples of each cell; with no cells, all samples together
    groups = {}
    for k in keep:
        if cells is not None:
            key = cells[k]
        else:
            key = ()
        if key is None:
            continue
        if key not in groups:
            groups[key] = []
        groups[key].append(k)

    used = []
    for ks in groups.values():
        if len(ks) >= 2:
            used.append(ks)
    if not used:
        if not by:
            return {"not_counted": "fewer than two analysed samples"}
        names = []
        for name in by:
            names.append(f"“{name}”")
        where = " × ".join(names)
        return {"not_counted": f"no cell of {where} has two samples"}

    # the weight of a sample is 1 / its size factor: the geometric mean of the totals over its total
    weight = {}
    if counts:
        logs = []
        for ks in used:
            for k in ks:
                logs.append(math.log(totals[k]))
        centre = math.exp(statistics.fmean(logs))
        for ks in used:
            for k in ks:
                weight[k] = centre / totals[k]
    else:
        for ks in used:
            for k in ks:
                weight[k] = 1.0

    means = []
    variances = []
    ratios = []
    for row in matrix_rows(matrix_file):
        total = 0.0
        ss = 0.0
        poisson = 0.0
        m = 0
        df = 0
        for ks in used:
            xs = []
            ws = []
            for k in ks:
                x = number(_cell(row, cols[k]))
                if x is not None:
                    xs.append(x * weight[k])
                    ws.append(weight[k])
            if not xs:
                continue
            mean_c = sum(xs) / len(xs)
            total += sum(xs)
            m += len(xs)
            if len(xs) >= 2:
                ss += sum((x - mean_c) ** 2 for x in xs)
                df += len(xs) - 1
                # the expected sample variance of Poisson counts scaled this way
                poisson += (len(xs) - 1) * mean_c * statistics.fmean(ws)
        if not df:
            continue
        means.append(total / m)
        variances.append(ss / df)
        if counts and poisson > 0:
            ratios.append(ss / poisson)
        else:
            ratios.append(None)

    log_means = []
    log_variances = []
    for mean, variance in zip(means, variances):
        if mean > 0 and variance > 0:
            log_means.append(math.log10(mean))
            log_variances.append(math.log10(variance))
    slope = _slope(log_means, log_variances)
    rho = _correlation(_ranks(means), _ranks(variances))
    if slope is not None:
        slope = round(slope, 2)
    if rho is not None:
        rho = round(rho, 2)

    samples = 0
    for ks in used:
        samples += len(ks)
    out = {"columns": by, "cells": len(used), "samples": samples, "features": len(means),
           "scaled_by_totals": counts, "slope": slope, "slope_features": len(log_means),
           "rank_correlation": rho, "variance_over_poisson": None}

    if counts:
        pairs = []
        for mean, ratio in zip(means, ratios):
            if ratio is not None:
                pairs.append((mean, ratio))

        edges = [0] + list(MEAN_EDGES) + [math.inf]
        bins = []
        for i in range(len(edges) - 1):
            low = edges[i]
            high = edges[i + 1]
            in_bin = []
            for mean, ratio in pairs:
                if low <= mean < high:
                    in_bin.append(ratio)
            if not in_bin:
                continue
            if high == math.inf:
                to = None
            else:
                to = high
            bins.append({"from": low, "to": to, "features": len(in_bin),
                         "median": _sig(statistics.median(in_bin), 3)})

        above_1_percent = None
        if pairs:
            above_1 = 0
            for mean, ratio in pairs:
                if ratio > 1:
                    above_1 += 1
            above_1_percent = round(100 * above_1 / len(pairs), 1)
        out["variance_over_poisson"] = {"by_mean": bins, "above_1_percent": above_1_percent}

    return out


def validate(res):
    errors = []
    rec = res.get("recommended")
    models = res.get("models")
    if rec not in MODELS:
        errors.append(f"recommended must be one of {', '.join(MODELS)}; got {rec!r}")
    for key in ("link", "scale", "basis"):
        if not text_of(res.get(key)):
            errors.append(f"{key} is empty")

    judged = {}
    if not isinstance(models, dict):
        errors.append("models must be an object with one entry for each of the five models")
    else:
        extra = []
        for model in models:
            if model not in MODELS:
                extra.append(repr(model))
        if extra:
            errors.append(f"models names {', '.join(extra)}: the five are {', '.join(MODELS)}")

        for model in MODELS:
            entry = models.get(model)
            if entry is None:
                errors.append(f"models has no entry for {model}")
                continue
            if not isinstance(entry, dict):
                errors.append(f"the entry of {model} must be an object")
                continue
            judged[model] = entry
            if entry.get("verdict") not in VERDICTS:
                errors.append(f"the verdict of {model} must be one of {', '.join(VERDICTS)}; "
                              f"got {entry.get('verdict')!r}")
            if not text_of(entry.get("reason")):
                errors.append(f"the reason of {model} is empty")

        other = judged.get(OTHER)
        if other and other.get("verdict") in ("suitable", "questionable") and not text_of(other.get("name")):
            errors.append("Other is judged suitable or questionable without the model it means (name)")
        if rec in judged and judged[rec].get("verdict") == "not_suitable":
            errors.append(f"the recommended model, {rec}, is judged not_suitable")

    if errors:
        return errors, None

    name = None
    if rec == OTHER:
        name = text_of(judged[OTHER].get("name"))
    recommendation = {"recommended": rec, "name": name, "link": text_of(res["link"]),
                      "scale": text_of(res["scale"]), "basis": text_of(res["basis"])}

    judgements = []
    for model in MODELS:
        entry = judged[model]
        one = {"model": model, "verdict": entry["verdict"], "reason": text_of(entry["reason"])}
        if model == OTHER:
            one["name"] = text_of(entry.get("name")) or None
        judgements.append(one)
    recommendation["models"] = judgements
    return [], recommendation


def warnings_for(rec, facts, answers):
    values = facts["values"]
    out = []
    for entry in rec["models"]:
        model = entry["model"]
        if model != rec["recommended"] and entry["verdict"] != "suitable":
            continue

        against = []
        need = ""
        if model in COUNT_MODELS:
            if values["decimals"]:
                against.append(f"{values['decimals']:,} of the {values['n']:,} values are not whole numbers")
            if values["below_0"]:
                against.append(f"{values['below_0']:,} of them are below 0")
            if answers.get("log_scale") == SCALE_LOGGED:
                against.append("2.5 says the values were log-transformed")
            need = "a count model needs whole-number counts of 0 or more, before any log"
        elif model == BETA:
            outside = []
            for key, what in (("exactly_0", "are 0"), ("exactly_1", "are 1"),
                              ("below_0", "are below 0"), ("above_1", "are above 1")):
                if values[key]:
                    outside.append(f"{values[key]:,} {what}")
            if outside:
                against.append(f"of the {values['n']:,} values, {', '.join(outside)}")
            need = "Beta regression needs every value strictly between 0 and 1"

        if against:
            if model == rec["recommended"]:
                said = "is recommended"
            else:
                said = "is called suitable"
            out.append(f"“{model}” {said}, but {'; '.join(against)}: {need}.")
    return out


def _analysis(rec):
    if rec["recommended"] == FITTED:
        text = f"Steps 5 to 7 fit an {FITTED} with DESeq2: the model recommended here."
        return {"matches": True, "text": text}

    if rec["recommended"] == OTHER:
        name = rec["name"]
    else:
        name = rec["recommended"]
    text = (f"Steps 5 to 7 fit only an {FITTED} with DESeq2, not the {name} recommended here: "
            f"with it as the model family, step 4 does not let you on to step 5.")
    return {"matches": False, "text": text}


def generate(matrix_file, metadata_raw, answers, card, primary, backend):
    contrast = None
    if primary is not None:
        contrast = primary_for_prompt(primary)
    mx = core.read_matrix(matrix_file)
    header, body, _ = core.read_metadata(metadata_raw)
    facts = core.file_facts(answers, header, body, mx)
    values = value_facts(matrix_file, mx, answers, header, body, contrast)

    system, user_tmpl, version = load_prompt()
    blocks = {"DESIGN_CARD_JSON": as_json(card), "VALUE_FACTS_JSON": as_json(values),
              "FILE_FACTS_JSON": as_json(facts)}
    messages = core.build_messages(system, user_tmpl, blocks)
    raw = core.ask(messages, backend)

    res = core.extract_json_object(raw, "recommended")
    if res is None:
        errors = ["the reply contains no JSON object with recommended"]
        rec = None
    else:
        errors, rec = validate(res)
    if errors:
        raise core.reject_reply(errors, raw)

    out = {"ok": True}
    out.update(rec)
    out["facts"] = values
    out["warnings"] = warnings_for(rec, values, answers)
    out["analysis"] = _analysis(rec)
    out["run"] = core.run_info(version, backend)
    return out
