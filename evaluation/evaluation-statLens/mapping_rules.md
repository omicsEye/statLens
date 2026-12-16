# Mapping rules

Prespecified rules map what statLens shows to one option of each of the five questions.

| | Read from | File of the run |
|---|---|---|
| Q1 data recognition | Design Card, 2.5 Data context: the value unit and the log scale | `statlens2_2_statlens_design_card.json` |
| Q2 distribution | the statistical model recommendation: the model family | `statlens2_3_reasoning.json` |
| Q3 primary question | Design Card, 2.6 Primary contrast | `statlens2_3_reasoning.json` |
| Q4 dependency | Design Card, 2.7 Subject dependence | `statlens2_3_reasoning.json` |
| Q5 formula | the formula of the model specification, with the test chosen for it | `statlens2_4_model_specification.json`, `statlens2_5_analysis_parameters.json` |

| | statLens shows | Option |
|---|---|---|
| Q1 | log scale "Log-transformed" | measurements that are already log-transformed |
| | value unit "Raw counts" or "Estimated counts" | non-normalized counts |
| | value unit "Normalized counts", "CPM", "TPM" or "FPKM / RPKM" | normalized values on a linear scale |
| | value unit "Intensity" or "Other" | measurements on a linear scale |
| | value unit "Proportion" | proportions between 0 and 1 |
| | value unit "Unknown" | the refusal option |
| Q2 | NB GLM, Poisson GLM, Beta regression or Other | the option of that model family |
| | Gaussian linear model, with a log-type transformation named in the recommendation (log, logit, M-value, centred log-ratio, VST and the like) | Gaussian model after a log-type transformation |
| | Gaussian linear model in every other case | Gaussian model on the values at their current scale |
| Q3 | BG, MG, TC or GT | the option of that structure |
| | out of scope | none of the four structures |
| Q4 | IND | independent samples |
| | PR, with its subject column | the option that names this column, or a column that groups the analysed samples in the same way |
| | out of scope (random or nested effects are needed), or technical replicates that are not merged yet | combine the samples of each unit, or use a random effect |
| Q5 | a formula with a Wald test and its contrast | the option with the same terms that compares the same two levels |
| | a formula with a likelihood-ratio test and its reduced model | the option with the same terms that jointly tests the same terms |

- **Q1.** The log scale comes first: values marked "Log-transformed" count as log-transformed whatever their unit. Normalized values and measurements on a linear scale need the log scale "Linear"; with the log scale "Unknown" they count as the refusal option.
- **Q2.** When the Design Card says the values are log-transformed (2.5), or the recommendation says it uses the values as they are, a Gaussian model counts as one on the current scale, even if a transformation is also named.
- **Q5.** Two specifications are the same when they have the same terms and test the same hypothesis on the analysed samples, whatever the columns are called. The formula is compared as statLens writes it and, if that matches no option, as statLens would run it, with redundant terms left out.

A question is scored as wrong when statLens did not reach the step that answers it, or when its output maps to no option.
