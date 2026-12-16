from statlens.common import core
from statlens.common.core import MISSING_VALUES, ReasoningError, is_num, matrix_of, primary_for_prompt, select_rows, subject_for_prompt
from statlens.common.design_checks import is_plain, plain
from statlens.common.input_spec import RANGE_SUBSET
from statlens.module3_execution.step6_model_fitting.code.analysis_parameters import check_parameters
from statlens.module2_reasoning.step4_model_specification.code import estimability
from statlens.module2_reasoning.step4_model_specification.design_formula.code import model_formula as mf

COUNTS_FILE = "omics_feature_matrix.tsv"
METADATA_FILE = "metadata.tsv"
SCRIPT_FILE = "analysis.R"
RESULT_FILES = ("results_all.csv", "results_significant.csv", "session_info.txt")
DOWNLOAD_NAME = "statlens2_analysis.R"
# a column with more levels than this has them sorted by the script
MANY_LEVELS = 12
# the longest line of the script
WIDTH = 100


def _bad(title, message, kind="bad_parameters"):
    return ReasoningError(400, kind, title, message)


def rq(s):
    escapes = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}
    text = ""
    for ch in str(s):
        if ch in escapes:
            text += escapes[ch]
        elif ord(ch) < 32:
            text += f"\\x{ord(ch):02x}"
        else:
            text += ch
    return '"' + text + '"'


def fill(head, tokens, tail=")"):
    pad = " " * len(head)
    lines = []
    cur = head
    on_line = 0
    for k, tok in enumerate(tokens):
        if k < len(tokens) - 1:
            piece = tok + ", "
        else:
            piece = tok + tail
        if on_line and len(cur) + len(piece.rstrip()) > WIDTH:
            lines.append(cur.rstrip())
            cur = pad
            on_line = 0
        cur += piece
        on_line += 1
    lines.append(cur)
    return lines


def formula_lines(prefix, formula, tail=""):
    pad = " " * len(prefix)
    lines = []
    cur = prefix
    for k, term in enumerate(formula.split(" + ")):
        if k == 0:
            piece = term
        else:
            piece = " + " + term
        if k and len(cur) + len(piece) > WIDTH:
            lines.append(cur + " +")
            cur = pad + "  "
            piece = term
        cur += piece
    lines.append(cur + tail)
    return lines


def plain_names(cols, taken):
    out = {}
    used = set(taken)
    for col in cols:
        if is_plain(col):
            continue
        name = plain(col)
        while name in used:
            name += "_"
        used.add(name)
        out[col] = name
    return out


def design_columns(executable, header):
    added = [a["name"] for a in executable["added"]]
    cols = []
    for term in mf.parse(executable["formula"], header + added)["terms"]:
        new = []
        for factor in term:
            if factor["column"] not in added and factor["column"] not in cols:
                new.append(factor["column"])
        cols += new
    for a in executable["added"]:
        new = []
        for part in a["parts"]:
            if part["column"] not in cols:
                new.append(part["column"])
        cols += new
    return cols


def coding_lines(name, values, info):
    var = f"metadata[[{rq(name)}]]"
    if info["kind"] != "categorical":
        return [f"{var} <- as.numeric({var})"]

    ref = info.get("reference")
    levels = mf.levels_of(values, ref)
    if len(levels) <= MANY_LEVELS:
        quoted = [rq(level) for level in levels]
        listed = f"levels = c({', '.join(quoted)})"
        one = f"{var} <- factor({var}, {listed})"
        if len(one) <= WIDTH:
            return [one]
        return fill(f"{var} <- factor(", [var, listed], ")")

    # many levels: the script sorts them, numbers by value and text by byte
    all_numbers = True
    for value in values:
        if not is_num(value):
            all_numbers = False
            break
    if all_numbers:
        order = f"unique({var}[order(as.numeric({var}))])"
    else:
        order = f'sort(unique({var}), method = "radix")'
    args = [var, f"levels = {order}"]
    if ref is not None and ref != mf.levels_of(values)[0]:
        return fill(f"{var} <- relevel(factor(", args, f"), ref = {rq(ref)})")
    return fill(f"{var} <- factor(", args, ")")


def made_column(added, name_of):
    flags = []
    nums = []
    for part in added["parts"]:
        column = f"metadata[[{rq(name_of(part['column']))}]]"
        if part["level"] is not None:
            flags.append(f"{column} == {rq(part['level'])}")
        else:
            nums.append(column)
    factors = nums
    if flags:
        factors = nums + [f"as.numeric({' & '.join(flags)})"]
    return " * ".join(factors)


def generate(matrix_sample_ids, metadata_raw, answers, primary, subject, formula, references, parameters, *,
             family):
    primary = primary_for_prompt(primary)
    subject = subject_for_prompt(subject)

    family_check = estimability.family_row(family, answers)
    if family_check["status"] != "pass":
        raise _bad("The model family is not the NB GLM this script fits", family_check["summary"],
                   "family_not_fitted")

    if primary.get("primary_contrast") == "OOS" or subject.get("subject_dependence") == "OOS":
        if primary.get("primary_contrast") == "OOS":
            why = "none of the four structures fits the primary contrast."
        else:
            why = "the samples depend on one another in a way that needs random, mixed or nested effects."
        raise _bad("The question is out of scope", "No analysis can be set up for it: " + why, "out_of_scope")

    header, body, _ = core.read_metadata(metadata_raw)
    rows = select_rows(answers, header, body, matrix_of(matrix_sample_ids))[0]
    c = mf.check(formula or "", answers, header, rows, primary, subject, references, with_matrix=True)

    parse = c.get("parse") or {}
    if not parse.get("ok"):
        raise _bad("The design formula cannot be read", parse.get("error", ""), "bad_formula")

    if c.get("level") == 3 or "executable" not in c or "matrix" not in c:
        problems = []
        for finding in c.get("findings", []):
            if finding["severity"] == "problem":
                problems.append(finding["text"])
        why = ("; ".join(problems) or c.get("skipped")
               or "No analysed sample has a value in every column the formula uses.")
        raise _bad("The design cannot be run", why, "design_not_runnable")

    sid = answers.get("sample_id_column")
    if sid not in header:
        raise _bad("The sample ID column is missing",
                   "Step 2 does not name a column of metadata.tsv that holds the sample IDs.")

    ex = c["executable"]
    n = c["n_samples_used"]
    at = {}
    for position, name in enumerate(header):
        at[name] = position
    kept = [rows[i] for i in c["matrix"]["rows"]]
    info = {}
    for coded in c["coding"]:
        info[coded["column"]] = coded

    # the values of the columns the design reads, in the samples that are analysed, and the levels
    # of the categorical ones
    cols = design_columns(ex, header)
    values = {}
    for col in cols:
        values[col] = []
        for row in kept:
            if at[col] < len(row):
                values[col].append(row[at[col]])
            else:
                values[col].append("")
    levels = {}
    for col in cols:
        if info[col]["kind"] == "categorical":
            levels[col] = mf.levels_of(values[col], info[col].get("reference"))

    params = check_parameters(parameters, ex, levels, primary.get("primary_contrast"))
    test = params["test"]
    settings = params["settings"]

    # the columns DESeq2 cannot read by name get a plain name; in a formula such a name is in backticks
    taken = set(header)
    for a in ex["added"]:
        taken.add(a["name"])
    rename = plain_names(cols, taken)

    def name_of(col):
        return rename.get(col, col)

    design = ex["formula"]
    reduced = ex["reduced"]
    for old, new in rename.items():
        design = design.replace(f"`{old}`", new)
        if reduced:
            reduced = reduced.replace(f"`{old}`", new)

    if test == "Wald":
        test_name = "Wald test"
    else:
        test_name = "likelihood-ratio test"
    input_formula = " ".join(formula.split())
    if ex["changed"] or rename:
        same_note = ""
    else:
        same_note = "  (the same)"
    missing = [rq(value) for value in MISSING_VALUES]

    lines = [
        f"# statLens2 analysis: differential expression with DESeq2 ({test_name})",
        "# Written from step 4 (Model specification) and step 6 (Model fitting).",
        f"#   Primary contrast : {primary.get('primary_contrast') or '?'}",
        f"#   Input formula    : {input_formula}",
        f"#   Design formula   : {design}{same_note}",
        f"# Run it in a folder that holds {COUNTS_FILE} and {METADATA_FILE}.",
        "",
        "suppressPackageStartupMessages(library(DESeq2))",
        "",
        "# ---- Read the data ----",
        (f"counts <- as.matrix(read.delim({rq(COUNTS_FILE)}, row.names = 1, check.names = FALSE, "
         "strip.white = TRUE,"),
        '                               fileEncoding = "UTF-8-BOM"))',
        (f'metadata <- read.delim({rq(METADATA_FILE)}, colClasses = "character", check.names = FALSE, '
         "strip.white = TRUE,"),
        f"                       na.strings = c({', '.join(missing)}),",
        '                       fileEncoding = "UTF-8-BOM")',
        "",
        "# ---- Choose the samples (the same as in step 4) ----",
        (f"metadata <- metadata[metadata[[{rq(sid)}]] %in% colnames(counts), ]"
         "   # the samples that are in both tables"),
    ]

    if answers.get("analysis_sample_range") == RANGE_SUBSET:
        sub = answers["subset_definition"]
        quoted = [rq(value) for value in sub["values"]]
        lines += fill(f"metadata <- metadata[metadata[[{rq(sub['column'])}]] %in% c(", quoted, "), ]")
        lines[-1] += "   # the subset of the Design card"

    used = [coded["column"] for coded in c["coding"]]
    if used:
        quoted = [rq(col) for col in used]
        lines += fill("formula_columns <- c(", quoted, ")")
        lines.append("metadata <- metadata[complete.cases(metadata[, formula_columns, drop = FALSE]), ]"
                     "   # a value in every column the formula uses")

    lines += [
        f"rownames(metadata) <- metadata[[{rq(sid)}]]",
        "counts <- counts[, rownames(metadata)]",
        (f'if (nrow(metadata) != {n}) stop("Step 4 analysed {n} samples, this script has ", '
         'nrow(metadata), ".")'),
    ]

    if rename:
        lines += [
            "",
            "# ---- Names DESeq2 can read ----",
            ("# DESeq2 cannot use a column whose name has a space, a dash or the like in a design, "
             "so these are renamed:"),
        ]
        for old, new in rename.items():
            lines.append(f"names(metadata)[names(metadata) == {rq(old)}] <- {rq(new)}")

    lines += ["", "# ---- Code the variables (the first level of a factor is its reference level) ----"]
    for col in cols:
        lines += coding_lines(name_of(col), values[col], info[col])

    if ex["added"]:
        lines += [
            "",
            "# ---- Columns made from the data (terms written as explicit columns) ----",
            ("# Each is 1 where its combination holds and 0 elsewhere. "
             "DESeq2 may print a note about numeric variables"),
            "# with integer values: it is about these columns, which are meant to be numbers.",
        ]
        for a in ex["added"]:
            head = f"metadata[[{rq(a['name'])}]] <-"
            expr = made_column(a, name_of)
            if len(head) + len(expr) + 1 <= WIDTH:
                lines.append(f"{head} {expr}")
            else:
                lines += [head, f"  {expr}"]

    lines += [
        "",
        "# ---- Build the DESeq2 dataset and fit the model ----",
        "dds <- DESeqDataSetFromMatrix(countData = counts, colData = metadata,",
    ]
    indent = " " * len("dds <- DESeqDataSetFromMatrix(")
    lines += formula_lines(indent + "design = ", design, ")")

    fit_args = ["dds", f"test = {rq(test)}"]
    if test == "LRT":
        fit_args.append(f"reduced = {reduced}")
    fit_args.append(f"fitType = {rq(settings['fitType'])}")
    fit_args.append(f"sfType = {rq(settings['sfType'])}")
    lines += fill("dds <- DESeq(", fit_args, ")")

    result_args = ["dds"]
    contrast = params.get("contrast")
    if contrast:
        variable = rq(name_of(contrast["variable"]))
        comparison = rq(contrast["comparison"])
        reference = rq(contrast["reference"])
        result_args.append(f"contrast = c({variable}, {comparison}, {reference})")
    result_args.append(f"alpha = {settings['alpha']}")
    result_args.append(f"pAdjustMethod = {rq(settings['pAdjustMethod'])}")
    result_args.append("independentFiltering = FALSE")
    lines += ["", "# 1. Extract the differential expression results",
              "# Independent filtering is off: every tested gene with a p-value gets an adjusted p-value."]
    lines += fill("res <- results(", result_args, ")")

    lines += [
        "",
        "# 2. Turn the results into a table and keep the gene IDs",
        "res_df <- data.frame(gene_id = rownames(res), as.data.frame(res), row.names = NULL)",
    ]
    if test == "LRT":
        lines += [
            ("# An LRT tests several coefficients at once. "
             "results() still reports log2FoldChange and lfcSE, but they belong"),
            "# to the last coefficient of the model, not to the test, so they are left out of the table.",
            "res_df$log2FoldChange <- NULL",
            "res_df$lfcSE <- NULL",
        ]

    lines += [
        "",
        "# 3. Sort by adjusted p-value",
        "res_df <- res_df[order(res_df$padj, res_df$pvalue), ]",
        "",
        "# 4. Select the significant differentially expressed genes",
        f"sig <- res_df[!is.na(res_df$padj) & res_df$padj < {settings['alpha']}, ]",
        "",
        "# ---- Save ----",
        f"write.csv(res_df, {rq(RESULT_FILES[0])}, row.names = FALSE)",
        f"write.csv(sig, {rq(RESULT_FILES[1])}, row.names = FALSE)",
        f"writeLines(capture.output(sessionInfo()), {rq(RESULT_FILES[2])})",
        'cat(sprintf("%d genes in the table, %d with an adjusted p-value, %d with padj < %s\\n",',
        f'            nrow(res_df), sum(!is.na(res_df$padj)), nrow(sig), {rq(settings["alpha"])}))',
        "",
    ]

    if test == "LRT":
        reduced_model = reduced
    else:
        reduced_model = None
    return {"ok": True, "code": "\n".join(lines), "filename": DOWNLOAD_NAME, "test": test, "n_samples": n,
            "design": design, "reduced": reduced_model, "renamed": rename,
            "inputs": [COUNTS_FILE, METADATA_FILE], "outputs": list(RESULT_FILES[:2])}
