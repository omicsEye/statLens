# the two uploaded files
FILES = [
    {"key": "omics_feature_matrix", "label": "Omics feature matrix",
     "filename": "omics_feature_matrix.tsv", "required": True,
     "hint": "Rows are genes, columns are samples, and the first column is a unique "
             "gene ID. Values are raw counts: not normalized, not log-transformed and "
             "not batch-corrected at the expression-matrix level."},
    {"key": "metadata", "label": "Metadata",
     "filename": "metadata.tsv", "required": True,
     "hint": "One row per sample. Includes the sample ID and group, plus time, "
             "individual ID, batch and relevant covariates where they exist."},
]

# 2.1 Experimental background and variable description
BACKGROUND_AND_VARIABLES = [
    {"key": "biological_system", "label": "Biological system", "type": "text",
     "placeholder": "Tissue, cell type, disease or treatment background, e.g. "
                    "“RKO colorectal cancer cells treated with an LSD1 degrader”."},
    {"key": "biological_unit", "label": "Biological unit", "type": "text",
     "placeholder": "What one sample represents, e.g. “one blood draw from one "
                    "patient” or “one independent cell culture”."},
    {"key": "sample_id_column", "label": "Sample ID column", "type": "column",
     "special": [], "auto": "matrix_samples", "check": "holds_matrix_samples",
     "hint": "The metadata column that holds the matrix's sample IDs. Detected "
             "automatically when possible."},
    {"key": "main_condition_variable", "label": "Main condition variable", "type": "column",
     "special": ["No grouping variable"],
     "hint": "The main group or treatment column. A pure time-course study can "
             "choose “No grouping variable”."},
    {"key": "group_label_meanings", "label": "Group label meanings", "type": "levels",
     "needs_column": "main_condition_variable", "max_levels": 12,
     "hint": "What each level of the condition column means, e.g. Veh = vehicle "
             "control, Drug = drug-treated."},
    {"key": "time_variable", "label": "Time variable", "type": "column",
     "special": ["No time variable"]},
    {"key": "time_meaning_and_unit", "label": "Time meaning and unit", "type": "text",
     "needs_column": "time_variable",
     "placeholder": "e.g. “Time elapsed after treatment, in hours; 0 is before treatment”."},
]

# 2.2 Research question and comparison setup
RANGE_ALL = "All samples"
RANGE_SUBSET = "A specified subset"
QUESTION_GROUPS = "A difference between groups"
QUESTION_TIME = "A change over time"
QUESTION_GROUP_TIME = "How the change over time differs between groups"
QUESTION_OTHER = "Something else"
SUGGESTED = ["research_question", "question_type", "comparison_group", "reference_group"]

QUESTION_AND_COMPARISON = [
    {"key": "research_question", "label": "Research question", "type": "text", "suggest": SUGGESTED,
     "placeholder": "e.g. “Which genes differ between drug-treated and vehicle-treated "
                    "cells?” Two-group, multi-group, time-course and group × time "
                    "questions all go here.",
     "hints_if": [
         {"needs_column": "time_variable",
          "text": "This study has a time variable, so say in the question:\n"
                  "• the overall change across all time points, or the difference "
                  "between two specific time points\n"
                  "• an expression difference between groups, or a difference in how "
                  "the groups change over time\n"
                  "• for a change-from-baseline comparison, which time point is the baseline"},
     ]},
    {"key": "question_type", "label": "What the question compares", "type": "select",
     "options": [QUESTION_GROUPS, QUESTION_TIME, QUESTION_GROUP_TIME, QUESTION_OTHER],
     "check": "question_type",
     "blocking": {QUESTION_OTHER:
                  "Out of scope: the analysis covers a difference between groups, a change over time "
                  "and how the change over time differs between groups. For any other question no "
                  "analysis can be set up."},
     "hint": "A difference between groups at one time point is “a difference between groups”, "
             "with that time point chosen in the subset below."},
    {"key": "comparison_group", "label": "Comparison group", "type": "level",
     "needs_column": "main_condition_variable", "exclude": "reference_group",
     "pair": "reference_group", "required": False,
     "hint": "Fill in when the question compares two specific groups. Leave both "
             "groups empty for an overall test across several groups or a pure "
             "time question."},
    {"key": "reference_group", "label": "Reference group", "type": "level",
     "needs_column": "main_condition_variable", "exclude": "comparison_group",
     "pair": "comparison_group", "required": False,
     "hint": "The group the comparison group is measured against; it sets the "
             "direction of the result."},
    {"key": "analysis_sample_range", "label": "Analysis sample range", "type": "select",
     "options": [RANGE_ALL, RANGE_SUBSET], "default": RANGE_ALL},
    {"key": "subset_definition", "label": "Subset definition", "type": "subset",
     "show_if": {"field": "analysis_sample_range", "equals": RANGE_SUBSET},
     "max_values": 30,
     "hint": "Keeps the samples whose value in the chosen column is one of the "
             "selected values, e.g. time = 24. Columns with more than 30 distinct "
             "values are not offered."},
]

# 2.3 Sample dependence and technical replicates
YES = "Yes"
NO = "No"
REPLICATES_UNMERGED = "Not merged yet"

DEPENDENCE_AND_REPLICATES = [
    {"key": "shared_biological_origin", "label": "Shared biological origin", "type": "select",
     "options": [YES, NO],
     "hint": "Do several samples come from the same biological unit, e.g. the same "
             "patient, animal or original culture?"},
    {"key": "biological_unit_id_column", "label": "Subject / biological unit ID column",
     "type": "column", "special": [], "check": "links_samples",
     "show_if": {"field": "shared_biological_origin", "equals": YES},
     "hint": "The metadata column that links the samples of one patient, animal or "
             "original culture."},
    {"key": "sampling_relationship", "label": "Sampling relationship", "type": "text",
     "show_if": {"field": "shared_biological_origin", "equals": YES},
     "placeholder": "e.g. “Four consecutive blood draws from the same patient”.",
     "hint": "Say how the samples of one unit relate to each other. A repeated ID "
             "alone is not enough."},
    {"key": "technical_replicate_status", "label": "Technical replicate status",
     "type": "select", "options": ["None", "Already merged", REPLICATES_UNMERGED],
     "blocking": {REPLICATES_UNMERGED:
                  "This version does not handle technical replicates that are not "
                  "merged. Merge them first, update both files and upload them again."}},
]

# 2.4 Batch and other variables
NO_BATCH = "No known batch variable"
NO_OTHER = "No other relevant variables"
# the columns already described in 2.1 and 2.3 are not offered again here
ROLE_FIELDS = ["sample_id_column", "main_condition_variable", "time_variable",
               "biological_unit_id_column"]
SUGGESTED_BATCH = ["batch_columns", "batch_meanings"]
SUGGESTED_VARIABLES = ["relevant_variable_columns", "variable_meanings"]

BATCH_AND_OTHER = [
    {"key": "batch_columns", "label": "Batch columns", "type": "columns", "suggest": SUGGESTED_BATCH,
     "none_option": NO_BATCH, "exclude_roles": ROLE_FIELDS,
     "exclude_columns": "relevant_variable_columns", "check": "batch_facts",
     "hint": "The columns that record a technical batch, or “No known batch variable”."},
    {"key": "batch_meanings", "label": "Batch meanings", "type": "column_notes",
     "needs_selection": "batch_columns",
     "placeholder": "The technical process this column stands for, e.g. library "
                    "preparation, sequencing run or sample-handling batch."},
    {"key": "relevant_variable_columns", "label": "Relevant variable columns",
     "type": "columns", "suggest": SUGGESTED_VARIABLES, "none_option": NO_OTHER,
     "exclude_roles": ROLE_FIELDS,
     "exclude_columns": "batch_columns",
     "hint": "Other columns that may matter, e.g. age or sex, or “No other relevant "
             "variables”. Choosing one does not mean it must be put in the model."},
    {"key": "variable_meanings", "label": "Variable meanings", "type": "column_notes",
     "needs_selection": "relevant_variable_columns", "with_type": ["Categorical", "Continuous"],
     "placeholder": "What it is, its unit, and when it was measured."},
    {"key": "prespecified_adjustment_requirements",
     "label": "Pre-specified adjustment requirements", "type": "text", "required": False,
     "placeholder": "e.g. “Age and sex must be adjusted for.”",
     "hint": "Only if the study fixed this in advance. It is recorded as stated; the "
             "model is chosen later."},
]

# 2.5 Data context: what the matrix holds
UNIT_RAW = "Raw counts"
UNIT_ESTIMATED = "Estimated counts (e.g. Salmon, kallisto, RSEM)"
UNIT_PROPORTION = "Proportion"
SCALE_LINEAR = "Linear"
SCALE_LOGGED = "Log-transformed"

DATA_CONTEXT = [
    {"key": "measurement_technology", "label": "Measurement technology", "type": "select",
     "options": ["Bulk RNA-seq", "UMI scRNA-seq / snRNA-seq", "Other scRNA-seq (e.g. Smart-seq2)",
                 "Spatial transcriptomics", "Microarray", "Other", "Unknown"],
     "unknown_option": "Unknown"},
    {"key": "feature_type", "label": "Feature type", "type": "select",
     "options": ["Gene", "Transcript", "Other count-based feature", "Unknown"],
     "unknown_option": "Unknown"},
    {"key": "value_unit", "label": "Value unit", "type": "select",
     "options": [UNIT_RAW, UNIT_ESTIMATED, "Normalized counts", "CPM", "TPM", "FPKM / RPKM", "Intensity",
                 UNIT_PROPORTION, "Other", "Unknown"],
     "unknown_option": "Unknown",
     "hint": "What one number of the matrix is, before any log: log2(TPM + 1) is TPM, with the log scale "
             "“Log-transformed”.",
     "check": "matches_matrix_values", "scale_field": "log_scale",
     "whole_numbers": [UNIT_RAW],
     "never_negative": [UNIT_RAW, UNIT_ESTIMATED, "Normalized counts", "CPM", "TPM", "FPKM / RPKM",
                        UNIT_PROPORTION],
     "at_most_one": [UNIT_PROPORTION]},
    {"key": "log_scale", "label": "Log scale", "type": "select",
     "options": [SCALE_LINEAR, SCALE_LOGGED, "Unknown"], "unknown_option": "Unknown",
     "hint": "Whether the values were log-transformed (log2, log1p, VST, rlog …).",
     "check": "matches_matrix_values", "linear_option": SCALE_LINEAR, "log_option": SCALE_LOGGED},
    {"key": "other_processing", "label": "Other processing", "type": "text", "required": False,
     "placeholder": "e.g. “cells summed per donor (pseudobulk)”, "
                    "“genes with fewer than 10 reads removed”, “ComBat batch correction”.",
     "hint": "Anything else done to the values: aggregation, filtering, batch correction, transcripts summed "
             "to genes."},
]

# the Design Card form: its sections 2.1 to 2.5
DESIGN_CARD = {
    "sections": [
        {"key": "background_and_variables", "number": "2.1",
         "label": "Experimental background and variable description",
         "fields": BACKGROUND_AND_VARIABLES},
        {"key": "research_question_and_comparison", "number": "2.2",
         "label": "Research question and comparison setup",
         "fields": QUESTION_AND_COMPARISON},
        {"key": "sample_dependence_and_replicates", "number": "2.3",
         "label": "Sample dependence and technical replicates",
         "fields": DEPENDENCE_AND_REPLICATES},
        {"key": "batch_and_other_variables", "number": "2.4",
         "label": "Batch and other variables",
         "fields": BATCH_AND_OTHER},
        {"key": "data_context", "number": "2.5", "label": "Data context",
         "fields": DATA_CONTEXT},
    ],
}

# the description of the study, which the model reads to fill in the Design Card
STUDY = {
    "key": "study_description", "label": "Describe the study",
    "example_file": "study_context.txt",
    "placeholder": "In your own words: what was studied and how. What the samples are, the groups and "
                   "what they mean, the time points, whether the same subject gives several samples, "
                   "any batch or other variables, and what you want to find out.",
    "hint": "Optional. The model reads this with your two files and fills step 2; you can change every "
            "answer there. What the text does not say is left empty.",
}

# the answers of the Design Card example
EXAMPLE = {
    "answers": {
        "card": {
            "biological_system": "Human subjects receiving a treatment, classified as "
                                 "Responders or NonResponders to it. The tissue and the "
                                 "disease are not stated for this example.",
            "biological_unit": "One RNA-seq sample from one subject at one time point. "
                               "Each of the 20 subjects is sampled at all four time points.",
            "sample_id_column": "sample_id",
            "main_condition_variable": "group",
            "group_label_meanings": {
                "Responder": "Subjects who responded to the treatment",
                "NonResponder": "Subjects who did not respond to the treatment",
            },
            "time_variable": "time_day",
            "time_meaning_and_unit": "Sampling time point of the subject's repeated "
                                     "samples, in days: 0, 7, 14 and 28.",
            "research_question": "Which genes have a temporal expression trajectory that "
                                 "differs between the Responder and NonResponder groups, "
                                 "i.e. a group × time interaction? All four time points "
                                 "(days 0, 7, 14 and 28) are used.",
            "question_type": QUESTION_GROUP_TIME,
            "comparison_group": "Responder",
            "reference_group": "NonResponder",
            "analysis_sample_range": RANGE_ALL,
            "shared_biological_origin": YES,
            "biological_unit_id_column": "subject_id",
            "sampling_relationship": "Each subject is sampled four times, at days 0, 7, "
                                     "14 and 28.",
            "technical_replicate_status": "None",
            "batch_columns": [NO_BATCH],
            "relevant_variable_columns": ["age", "sex"],
            "variable_meanings": {
                "age": {"meaning": "Age of the subject. The unit and the time of "
                                   "measurement are not stated.", "type": "Continuous"},
                "sex": {"meaning": "Sex of the subject. The time of recording is not "
                                   "stated.", "type": "Categorical"},
            },
            "measurement_technology": "Bulk RNA-seq",
            "feature_type": "Gene",
            "value_unit": UNIT_RAW,
            "log_scale": SCALE_LINEAR,
        },
    },
}

# 2.6 Primary contrast: the five answers.
# uses: the metadata variables of the primary term; block: the coefficient block the hypotheses test
PRIMARY_CONTRASTS = [
    {"id": "GT", "name": "Group × time",
     "question": "Does the change over time differ between groups?",
     "uses": ["group", "time"], "block": "GT",
     "h0": "H0_i: β_GTi = 0",
     "h1": "H1_i: β_GTi ≠ 0 (at least one element is non-zero)"},
    {"id": "TC", "name": "Time course",
     "question": "Does expression change over time?",
     "uses": ["time"], "block": "T",
     "h0": "H0_i: β_Ti = 0",
     "h1": "H1_i: β_Ti ≠ 0 (at least one element is non-zero)"},
    {"id": "MG", "name": "Multi-group",
     "question": "Do three or more groups differ overall?",
     "uses": ["group"], "block": "G",
     "h0": "H0_i: β_Gi = 0",
     "h1": "H1_i: β_Gi ≠ 0 (at least one element is non-zero)"},
    {"id": "BG", "name": "Basic two-group",
     "question": "Do two groups differ?",
     "uses": ["group"], "block": "G",
     "h0": "H0_i: β_Gi = 0",
     "h1": "H1_i: β_Gi ≠ 0"},
    {"id": "OOS", "name": "Out of scope",
     "question": "None of the four structures fits the question.",
     "uses": [], "block": None, "h0": None, "h1": None},
]
PRIMARY_LABELS = tuple(c["id"] for c in PRIMARY_CONTRASTS)

# 2.7 Subject dependence: the three answers.
# formal: the subject term; plain: its fixed plain-language line (None: written per study)
SUBJECT_DEPENDENCES = [
    {"id": "IND", "name": "Independent",
     "question": "Is every sample its own biological unit?",
     "uses_subject": False,
     "formal": "I_S = 0 (no subject term is included)",
     "plain": "No subject term is included: every analysed sample is treated as independent."},
    {"id": "PR", "name": "Paired / repeated",
     "question": "Do several samples come from the same subject?",
     "uses_subject": True,
     "formal": "I_S = 1 (subject fixed effects: s_j encodes subject membership, "
               "a_i holds the corresponding coefficients)",
     "plain": None},
    {"id": "OOS", "name": "Out of scope",
     "question": "Needs random, mixed or nested effects.",
     "uses_subject": False, "formal": None, "plain": None},
]
SUBJECT_LABELS = tuple(c["id"] for c in SUBJECT_DEPENDENCES)

# the three verdicts of a review
REVIEW_VERDICTS = [
    {"id": "fits", "label": "Fits"},
    {"id": "questionable", "label": "Questionable"},
    {"id": "does_not_fit", "label": "Does not fit"},
]
REVIEW_VERDICT_IDS = tuple(v["id"] for v in REVIEW_VERDICTS)

# the statistical model recommendation: the five models it judges and the verdict it gives each
MODEL_RECOMMENDATION = {
    "models": ["NB GLM", "Gaussian linear model", "Poisson GLM", "Beta regression", "Other"],
    "verdicts": [
        {"id": "suitable", "label": "Suitable"},
        {"id": "questionable", "label": "Questionable"},
        {"id": "not_suitable", "label": "Not suitable"},
    ],
    "run_by_statlens": "NB GLM",
}

# statLens Insight: the items it explains and the headings of its answer
INSIGHT = {
    "overview": {"id": "overview", "label": "Overview", "heading": "Overview"},
    "decisions": [
        {"id": "primary_contrast", "label": "Primary contrast", "heading": "Primary contrast"},
        {"id": "subject_dependence", "label": "Subject dependence", "heading": "Subject dependence"},
        {"id": "batch", "label": "Batch", "heading": "Batch"},
        {"id": "covariates", "label": "Other covariates", "heading": "Other covariates"},
        {"id": "design_formula", "label": "Design formula", "heading": "Design formula"},
    ],
    "limitations": {"id": "limitations", "label": "Limitations of the design", "heading": "Limitations"},
}

# the analysis parameters: the test and the four settings of DESeq2.
# valid: what the analysis accepts (None: a number between 0 and 1)
ANALYSIS_PARAMETERS = {
    "tests": [{"id": "Wald", "label": "Wald"}, {"id": "LRT", "label": "LRT"}],
    "wald_single_contrast": ["BG"],
    "settings": [
        {"key": "sfType", "information": "Size-factor method", "note": "The software default.",
         "recommended": "ratio", "valid": ["ratio", "poscounts", "iterate"]},
        {"key": "fitType", "information": "Dispersion trend fit", "note": "The software default.",
         "recommended": "parametric", "valid": ["parametric", "local", "mean", "glmGamPoi"]},
        {"key": "pAdjustMethod", "information": "Multiple-testing correction",
         "note": "The software default.", "recommended": "BH",
         "valid": ["holm", "hochberg", "hommel", "bonferroni", "BH", "BY", "fdr", "none"]},
        {"key": "alpha", "information": "Significance level",
         "note": "Better stated; the software's default is 0.1.",
         "recommended": "0.05", "valid": None},
    ],
}

INPUT_SPEC = {
    "files": FILES,
    "study": STUDY,
    "design_card": DESIGN_CARD,
    "primary_contrasts": PRIMARY_CONTRASTS,
    "subject_dependences": SUBJECT_DEPENDENCES,
    "review_verdicts": REVIEW_VERDICTS,
    "model_recommendation": MODEL_RECOMMENDATION,
    "insight": INSIGHT,
    "analysis_parameters": ANALYSIS_PARAMETERS,
    "example": EXAMPLE,
}
