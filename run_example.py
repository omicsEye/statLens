"""Run the code-only steps of statLens on the example task, without a language model.

The example task is GSE233985 (evaluation/example/GSE233985). The steps that call a
language model (1, 3 and 5) are taken from a saved statLens run of that task
(evaluation/evaluation-statLens/example_run). This script then reruns the steps that are
pure code, checks that they reproduce the saved run, and runs the analysis:

  step 4  Model specification  build the design formula from the Design Card decisions
                               and check rank, residual df and target estimability
  step 6  Model fitting        check the test and DESeq2 settings, build the model matrix
  step 7  Analysis code        write the DESeq2 R script and, if R and DESeq2 are
                               installed, run it

Usage, from the root of the repository:

    python run_example.py            # steps 4, 6 and 7, then run the R script
    python run_example.py --no-r     # stop after writing the R script

The results are written to example_output/ (not tracked by git).
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from statlens.common import core  # noqa: E402
from statlens.module2_reasoning.step4_model_specification.design_formula.code import model_formula  # noqa: E402
from statlens.module3_execution.step6_model_fitting.code import analysis_parameters  # noqa: E402
from statlens.module3_execution.step7_analysis_code.code import analysis_code  # noqa: E402

TASK = ROOT / "evaluation" / "example" / "GSE233985"
RUN = ROOT / "evaluation" / "evaluation-statLens" / "example_run"


def load(name):
    return json.loads((RUN / name).read_text(encoding="utf-8"))


def saved_inputs():
    """The decisions of the saved run, in the form the statLens functions take."""
    card = load("statlens2_2_statlens_design_card.json")
    reasoning = load("statlens2_3_reasoning.json")["reasoning"]
    spec = load("statlens2_4_model_specification.json")
    table = {row["code_parameter"]: row["value"]
             for row in load("statlens2_5_analysis_parameters.json")["analysis_parameters"]}

    # the Design Card answers, flattened from their sections to one dict
    answers = {key: value for section in card["answers"].values() for key, value in section.items()}

    parameters = {"test": table["test"],
                  "settings": {key: table[key] for key in ("sfType", "fitType", "pAdjustMethod", "alpha")}}
    if table["test"] == "Wald":
        # the saved contrast is R code, c("variable", "comparison", "reference")
        variable, comparison, reference = json.loads("[" + table["contrast"][2:-1] + "]")
        parameters["contrast"] = {"variable": variable, "comparison": comparison, "reference": reference}

    return {"answers": answers,
            "primary": reasoning["primary_contrast"]["decision"],
            "subject": reasoning["subject_dependence"]["decision"],
            "family": reasoning["model_recommendation"]["model_family"],
            "spec": spec,
            "parameters": parameters}


def compare(label, got, saved):
    ok = got == saved
    print(f"  {'ok  ' if ok else 'DIFF'} {label}: {got!r}" + ("" if ok else f" (saved run: {saved!r})"))
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--no-r", action="store_true", help="write the R script but do not run it")
    parser.add_argument("--out", default=str(ROOT / "example_output"), help="output folder")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    s = saved_inputs()
    metadata_raw = (TASK / "metadata.tsv").read_bytes()
    with open(TASK / "omics_feature_matrix.tsv", "rb") as fh:
        matrix = core.read_matrix(fh)
    sample_ids = matrix["sample_ids"]
    print(f"Task GSE233985: {matrix['n_features']} features x {len(sample_ids)} samples")
    print(f"Decisions from the saved run: primary contrast {s['primary']['primary_contrast']}, "
          f"subject dependence {s['subject']['subject_dependence']}, model {s['family']['family']}\n")

    # ---- step 4: model specification ----
    print("Step 4  Model specification")
    spec = s["spec"]
    step4 = model_formula.formulate(sample_ids, metadata_raw, s["answers"], s["primary"], s["subject"],
                                    spec["formula"], spec["references"])
    check = step4["check"]
    same = [
        compare("formula built from the decisions", step4["proposed"], spec["proposed_formula"]),
        compare("samples analysed", check["n_samples_used"], spec["check"]["n_samples_used"]),
        compare("rank of the model matrix", check["rank"], spec["check"]["rank"]),
        compare("residual df", check["residual_df"], spec["check"]["residual_df"]),
        compare("primary contrast estimable", check["target"]["estimable"], spec["check"]["target"]["estimable"]),
        compare("formula that is run", check["executable"]["formula"], spec["check"]["executable"]["formula"]),
    ]
    for finding in check.get("findings", []):
        print(f"  note: {finding['text']}")
    (out / "step4_model_specification.json").write_text(json.dumps(step4, indent=2), encoding="utf-8")

    # ---- step 6: model fitting (test, settings and model matrix) ----
    print("\nStep 6  Model fitting")
    mm = analysis_parameters.model_matrix(sample_ids, metadata_raw, s["answers"], s["primary"], s["subject"],
                                          spec["formula"], spec["references"])
    (out / "model_matrix.csv").write_text(mm, encoding="utf-8")
    n_rows = len(mm.strip().splitlines()) - 1
    n_cols = len(mm.splitlines()[0].split(",")) - 1
    print(f"  model matrix: {n_rows} samples x {n_cols} columns -> {out / 'model_matrix.csv'}")
    p = s["parameters"]
    print(f"  test {p['test']}, " + ", ".join(f"{k} {v}" for k, v in p["settings"].items()))

    # ---- step 7: analysis code ----
    print("\nStep 7  Analysis code")
    step7 = analysis_code.generate(sample_ids, metadata_raw, s["answers"], s["primary"], s["subject"],
                                   spec["formula"], spec["references"], p, family=s["family"])
    script = out / step7["filename"]
    script.write_text(step7["code"], encoding="utf-8")
    for name in ("omics_feature_matrix.tsv", "metadata.tsv"):
        shutil.copyfile(TASK / name, out / name)
    print(f"  R script: {script}")

    if not all(same):
        print("\nThe rerun does not match the saved run (see DIFF above).")
        return 1

    if args.no_r:
        print("\nDone (--no-r). To run the analysis: cd example_output && Rscript " + script.name)
        return 0

    rscript = shutil.which("Rscript")
    if not rscript:
        print("\nRscript was not found, so the analysis was not run. Install R and DESeq2 (see README), "
              "or rerun with --no-r.")
        return 1
    has_deseq2 = subprocess.run([rscript, "-e", "quit(status = !requireNamespace('DESeq2', quietly = TRUE))"],
                                capture_output=True).returncode == 0
    if not has_deseq2:
        print("\nR is installed but DESeq2 is not. In R: install.packages('BiocManager'); "
              "BiocManager::install('DESeq2')")
        return 1

    print("\nRunning the R script with DESeq2 ...")
    run = subprocess.run([rscript, script.name], cwd=out, capture_output=True, text=True)
    if run.returncode != 0:
        print(run.stdout[-2000:], run.stderr[-2000:], sep="\n")
        return run.returncode
    print("  " + run.stdout.strip().splitlines()[-1])
    print(f"  results: {out / 'results_all.csv'}, {out / 'results_significant.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
