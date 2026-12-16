import csv
import io

from statlens.common import core
from statlens.common.core import ReasoningError, matrix_of, primary_for_prompt, select_rows, subject_for_prompt
from statlens.common.input_spec import ANALYSIS_PARAMETERS, PRIMARY_CONTRASTS
from statlens.module2_reasoning.step4_model_specification.design_formula.code.model_formula import check


def _bad(title, message, kind="bad_parameters"):
    return ReasoningError(400, kind, title, message)


def check_parameters(raw, executable, levels, primary):
    if not isinstance(raw, dict):
        raise _bad("The analysis parameters are missing",
                   "Step 6 sends the test and the four settings with the request.")

    test = raw.get("test")
    test_ids = [t["id"] for t in ANALYSIS_PARAMETERS["tests"]]
    if test not in test_ids:
        raise _bad("The test is not Wald or LRT", f"Got {test!r}.")

    given = raw.get("settings")
    if not isinstance(given, dict):
        given = {}

    out = {"test": test, "settings": {}}
    for setting in ANALYSIS_PARAMETERS["settings"]:
        key = setting["key"]
        value = str(given.get(key, "")).strip()
        if setting["valid"] is None:
            # no list of valid values: a number between 0 and 1
            try:
                ok = 0 < float(value) < 1
            except ValueError:
                ok = False
            if not ok:
                raise _bad(f"{key} cannot be used",
                           f"{setting['information']} must be a number between 0 and 1; got {value!r}.")
            value = repr(float(value))
        elif value not in setting["valid"]:
            valid = ", ".join(setting["valid"])
            raise _bad(f"{key} cannot be used",
                       f"{setting['information']} must be one of {valid}; got {value!r}.")
        out["settings"][key] = value

    if test == "Wald":
        # a Wald test answers a primary contrast only when one coefficient is that contrast
        if primary not in ANALYSIS_PARAMETERS["wald_single_contrast"]:
            name = primary or "This primary contrast"
            for known in PRIMARY_CONTRASTS:
                if known["id"] == primary:
                    name = known["name"]
                    break
            raise _bad("A Wald test cannot answer this primary contrast",
                       f"statLens2 tests {name} with the likelihood-ratio test; a Wald test is used only "
                       f"for a basic two-group comparison (BG). Choose LRT in step 6.")

        contrast = raw.get("contrast")
        if not isinstance(contrast, dict):
            contrast = {}
        variable = contrast.get("variable")
        comparison = contrast.get("comparison")
        reference = contrast.get("reference")
        if not contrast:
            raise _bad("The Wald test needs a contrast",
                       "Step 6 sends none: name the comparison group and the reference group "
                       "in the Design card.")
        if variable not in levels:
            raise _bad("The Wald contrast cannot be used",
                       f"It compares levels of {variable!r}, "
                       f"which is not a categorical variable of the design that is run.")
        known_levels = levels[variable]
        if comparison not in known_levels or reference not in known_levels or comparison == reference:
            raise _bad("The Wald contrast cannot be used",
                       f"{comparison!r} and {reference!r} must be two different levels of {variable} "
                       f"({', '.join(known_levels[:12])}).")
        out["contrast"] = {"variable": variable, "comparison": comparison, "reference": reference}
    elif not executable.get("reduced"):
        raise _bad("The LRT has no reduced model",
                   "The formula has no term for the primary contrast to take out (step 4).")

    return out


def _fmt(v):
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    return f"{v:.12g}"


def model_matrix(matrix_sample_ids, metadata_raw, answers, primary, subject, formula, references=None):
    primary = primary_for_prompt(primary)
    subject = subject_for_prompt(subject)
    header, body, _ = core.read_metadata(metadata_raw)
    rows = select_rows(answers, header, body, matrix_of(matrix_sample_ids))[0]
    c = check(formula or "", answers, header, rows, primary, subject, references, with_matrix=True)

    parse = c.get("parse") or {}
    if not parse.get("ok"):
        raise core.ReasoningError(400, "bad_formula", "The design formula cannot be read",
                                  parse.get("error", ""))
    if "matrix" not in c:
        why = c.get("skipped") or "No analysed sample has a value in every column the formula uses."
        raise core.ReasoningError(400, "no_matrix", "The model matrix cannot be built here", why)

    at = {}
    for position, name in enumerate(header):
        at[name] = position
    sid = answers.get("sample_id_column")
    if sid not in at:
        sid = None

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow([sid or "sample"] + c["matrix"]["columns"])
    for i, values in zip(c["matrix"]["rows"], c["matrix"]["values"]):
        row = rows[i]
        # the sample ID, or the number of the row when no column holds the IDs
        if sid:
            if at[sid] < len(row):
                label = row[at[sid]]
            else:
                label = ""
        else:
            label = str(i + 1)
        writer.writerow([label] + [_fmt(v) for v in values])
    return out.getvalue()
