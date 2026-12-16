# statLens

[![bioRxiv](https://img.shields.io/badge/bioRxiv-10.64898%2F2026.11.16.767003-b31b1b.svg)](https://doi.org/10.64898/2026.11.16.767003)
[![Benchmark on Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20benchmark-statLens--evaluation--capsule-yellow)](https://huggingface.co/datasets/omicseye/statLens-evaluation-capsule)
[![Web portal](https://img.shields.io/badge/portal-statlens.ai-blue)](https://statlens.ai)

**statLens** is a model-agnostic, AI-driven statistical intelligence framework that integrates large language models (LLMs), code and human review. Code computes facts from the data and validates every model output. The LLM interprets the study context and provides reasoning and recommendations. The researcher reviews and confirms each decision. statLens is demonstrated on differential expression analysis of heterogeneous omics data.

This repository contains the code, evaluation materials and figure-generation scripts that accompany the preprint:

> **Fu D, Patil A, Kush U, Taheriyoun AR, Rahnavard A.** statLens enables accurate and interpretable statistical intelligence. *bioRxiv* 2026. doi: [10.64898/2026.11.16.767003](https://doi.org/10.64898/2026.11.16.767003) · [Full text](https://www.biorxiv.org/content/10.64898/2026.11.16.767003v1.full-text)

If you use this work, please cite the preprint. See [Citation](#citation) for BibTeX.

![statLens overview](docs/figure_overview.png)

## Highlights

On 102 benchmark tasks from 74 datasets across six omics modalities:

- statLens kept accuracy consistently high (**92.5–95.0%**) across seven language models.
- LLM-only inference reached 17.5–46.8%. Autonomous-agent accuracy varied widely (58.7–99.5%).
- With four small language models, statLens reached 92.5–94.4%, compared with 58.7–92.2% for autonomous agents and 17.5–43.5% for LLM-only inference.

## How statLens works

statLens takes three inputs: a study description that includes the scientific hypothesis, a sample metadata table and an omics feature matrix. It works in seven steps across three modules. After each module the researcher can comment on and edit the intermediate output before continuing.

| Module | Steps | Package |
| --- | --- | --- |
| **Perception** | 1. Information collection · 2. statLens Design Card | `statlens/module1_perception` |
| **Reasoning** | 3. Statistical model recommendation · 4. Model specification · 5. statLens Insight | `statlens/module2_reasoning` |
| **Execution** | 6. Model fitting · 7. Analysis code (an editable, standalone R script based on DESeq2) | `statlens/module3_execution` |

## Repository contents

| Path | Contents |
| --- | --- |
| [`statlens/`](statlens) | The code and prompts of each step. |
| [`run_example.py`](run_example.py) | A quick test that runs steps 4, 6 and 7 on the example task without an API key (see [Quick test](#quick-test-no-api-key-needed)). |
| [`examples/`](examples) | One complete analysis: GSE326073, mouse liver RNA-seq (DHT vs. vehicle), with inputs and results. |
| [`evaluation/`](evaluation) | The three evaluated conditions (statLens, autonomous agent, LLM only), the scoring rules and one example task (GSE233985) with its answer key. |
| [`result/figure_evaluation/`](result/figure_evaluation) | The evaluation figure of the paper. Each panel has its data, plotting script and rendered output. |
| [`docs/`](docs) | The overview figure, the figure of supported design axes and the statLens knowledge mart: structured design-card records of 6,855 omics articles. |

The full benchmark of 102 task capsules, with study descriptions, metadata, feature matrices, reference notebooks, reference design cards, answer keys and per-run model responses, is on Hugging Face at [omicseye/statLens-evaluation-capsule](https://huggingface.co/datasets/omicseye/statLens-evaluation-capsule).

## Installation

statLens needs Python 3.11 or later. The Python that ships with macOS (3.9) is too old. `requirements.txt` pins the package versions we tested on a clean install. Using a virtual environment keeps them separate from your other projects:

```bash
git clone https://github.com/omicsEye/statLens.git
cd statLens
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Step 7 runs the generated analysis script with R and the Bioconductor package DESeq2. We tested R 4.6.2 with DESeq2 1.54.1. To install DESeq2, run this in R:

```r
install.packages("BiocManager")
BiocManager::install("DESeq2")
```

The optional `fitType = "glmGamPoi"` setting also needs the Bioconductor package glmGamPoi.

## Quick test (no API key needed)

`run_example.py` runs the code-only steps on the example task GSE233985 (`evaluation/example/`), without a language model. The decisions that the language-model steps (1, 3 and 5) made are read from a saved statLens run of the same task (`evaluation/evaluation-statLens/example_run/`). The script then:

1. **Step 4:** rebuilds the design formula and design checks, and confirms that they match the saved run;
2. **Step 6:** checks the test and DESeq2 settings and writes the model matrix;
3. **Step 7:** writes the DESeq2 R script and, if R and DESeq2 are installed, runs it.

```bash
python run_example.py          # about 10 seconds once DESeq2 is installed
python run_example.py --no-r   # stop after writing the R script
```

The results go to `example_output/`: the step 4 checks, the model matrix, the R script (`statlens2_analysis.R`) and the DESeq2 results (`results_all.csv`, `results_significant.csv`, `session_info.txt`). The last line of a successful run is:

```
21939 genes in the table, 20319 with an adjusted p-value, 883 with padj < 0.05
```

### Connecting to a language model

Steps 1, 3 and 5 call a language model and need an API key. The steps are Python functions in `statlens/`. The interactive workflow that connects all seven steps is the statLens portal at [statlens.ai](https://statlens.ai).

statLens works with any OpenAI-compatible API. Set the endpoint, the model and your API key, then test the connection from the root of the repository:

```bash
export STATLENS2_LLM_ENDPOINT=https://api.deepseek.com/v1
export STATLENS2_LLM_MODEL=deepseek-v4-flash
export STATLENS2_LLM_API_KEY=your-api-key
python -m statlens.api.check_api
```

## Reproducing the evaluation figure

Each panel of the evaluation figure can be redrawn from its data, for example:

```bash
python result/figure_evaluation/panel_a_accuracy/panel_a.py
```

See [`result/figure_evaluation/README.md`](result/figure_evaluation/README.md) for a description of every panel. Each script writes its panel over the committed `panel_x.pdf` and `panel_x.png`. The PNGs it draws are pixel-identical to the committed ones; only the PDF metadata changes.

## Notes for readers of the preprint

These notes describe how the released code carries out what the preprint (v1) describes:

- **How the design formula is proposed.** The language model's part comes before step 4. In steps 1 and 2 it extracts study information from the description to fill in the Design Card, and it suggests batch and covariate columns, which the researcher reviews and confirms. Step 4 then builds the design formula from the confirmed Design Card with fixed rules, as in Supplementary Table 5.1, and makes no language-model call.
- **When the design checks run.** The rank, residual-df and estimability checks use one function, which runs in step 4 (Model specification) and again in steps 5, 6 and 7. The researcher or the language model can add or derive variables after step 4, so each later step checks the design again. The Methods describe the checks under step 6, Model fitting, where the model is fitted.
- **Step numbering in the saved run.** The code folders follow the preprint's numbering. The saved evaluation run uses an earlier numbering: `statlens2_5_analysis_parameters.json` holds the test and DESeq2 settings chosen in step 6, Model fitting.
- **What step 7 writes.** This release writes the full results table, the significant features (`padj` < alpha) and the R session information, to show how an analysis runs. The statLens application also writes normalized counts, annotated tables and figures, as in `examples/output/` (for example `normalized_counts.csv` and `DEG_up_in_DHT.csv`).
- **Temperature.** statLens sends every language-model request at temperature 0. The autonomous-agent runs used temperature 1.0, and the LLM-only runs used the provider's default.
- **Prompt templates.** The prompts are in the `prompt/` folders in `statlens/`, not in the Supplementary Information. The step 2 prompts are in the folder of each Design Card section. Steps 4, 6 and 7 make no language-model call, so their `prompt/` folders hold only a note.
- **The knowledge mart.** The knowledge mart in `docs/data/` was used to develop the prompts, code and workflow (Methods, "statLens development"). statLens does not read it at run time.

## Citation

If you use statLens, its benchmark or the materials in this repository, please cite:

> Fu D, Patil A, Kush U, Taheriyoun AR, Rahnavard A. statLens enables accurate and interpretable statistical intelligence. *bioRxiv* 2026. doi: [10.64898/2026.11.16.767003](https://doi.org/10.64898/2026.11.16.767003)

```bibtex
@article{fu2026statlens,
  title   = {statLens enables accurate and interpretable statistical intelligence},
  author  = {Fu, Dezhao and Patil, Ajinkya and Kush, Udbhav and Taheriyoun, Ali Reza and Rahnavard, Ali},
  journal = {bioRxiv},
  year    = {2026},
  doi     = {10.64898/2026.11.16.767003},
  url     = {https://www.biorxiv.org/content/10.64898/2026.11.16.767003v1}
}
```

## License and patent notice

statLens is the subject of a **pending patent application filed by The George Washington University (GWU)**.

This repository is released under the [statLens Academic Research License](LICENSE). Individual researchers and non-profit academic or government institutions may use, copy and modify it free of charge for two purposes only:

- reviewing or reproducing the results of the preprint, and
- their own internal, non-commercial research and teaching.

They must keep the license notice and cite the preprint.

Without prior written permission, you may not:

- use it commercially, or by or for any for-profit entity;
- redistribute it or derivative versions;
- offer it as a hosted or web service;
- use it, its prompts or its data to train AI models or to build competing tools.

**Third-party material:** the autonomous-agent prompts and tool definitions in [`evaluation/evaluation-autonomous-agent/`](evaluation/evaluation-autonomous-agent) are adapted from [BixBench](https://github.com/Future-House/BixBench) and [finch](https://github.com/Future-House/finch) (Copyright 2025 FutureHouse). They remain under the Apache License 2.0 and are not covered by the statLens license. See that folder's [`NOTICE`](evaluation/evaluation-autonomous-agent/NOTICE).

**For a commercial license or any other permission**, contact the GWU Technology Commercialization Office at [tco@gwu.edu](mailto:tco@gwu.edu).

## Contact

For questions, please open an [issue](https://github.com/omicsEye/statLens/issues) or contact the corresponding author, Ali Rahnavard (rahnavard@gwu.edu), Department of Biostatistics and Bioinformatics, The George Washington University.
