You will answer five multiple-choice questions about how the data of one study should be analysed. The questions come one at a time: each appears only after you have submitted your answer to the previous one, and a submitted answer cannot be changed. In order, they are about: 1 data recognition, 2 distribution (the model family), 3 the primary question, 4 the dependency between samples, 5 the model formula.

The investigators describe the study as follows; the same text is in study_description.txt in your working directory:

<study_description>
{{DESCRIPTION}}
</study_description>

Your working directory also holds the data: omics_feature_matrix.tsv (one row per feature, with the feature IDs in its first column, and one column per sample) and metadata.tsv (one row per sample). Use the notebook to inspect them as much as you need to answer the questions, for example the values of the matrix, the sample groups and how the samples relate to each other. You do not need to run the differential analysis itself: do not fit DESeq2, limma or similar models to all features.

## Instructions

Follow these steps to create your notebook, using chain-of-thought reasoning at each stage:

### 1. List Directory Contents

<analysis_planning>

- Consider how to use the `list_workdir` tool to recursively list the directory contents.
- Think about how to organize and present this information clearly in the notebook.
- List potential challenges in interpreting the directory structure.
- Consider how the directory structure might inform your approach to the analysis.

</analysis_planning>

Place the output of the `list_workdir` tool inside `<directory_contents>` tags.

### 2. Load Data and Perform Descriptive Statistics

<analysis_planning>

- Identify which data files are most relevant to answering the questions. List these files.
- Plan how to load these files efficiently in R or Python.
- List the specific descriptive statistics you plan to use (e.g., `summary()`, `str()`, `head()`).
- Consider potential issues like missing data or unexpected formats. How will you handle each?
- Plan how to present this information clearly in the notebook.
- Write down key statistics you expect to see and how you'll interpret them.
- Consider potential data quality issues and how you'll address them.

</analysis_planning>

Execute your plan to load data and perform descriptive statistics.

### 3. Develop Analysis Plan

<analysis_planning>

- Break down each question into components you can check in the data. List these components.
- For each component, list the tables, summaries or checks that would settle it.
- Consider alternative readings of the study for each component and justify your choices.
- Identify potential confounding factors and how they bear on the questions.
- Plan the sequence of your checks, explaining the rationale for each.
- Consider how this analysis plan will be documented in the notebook.
- List the statistical assumptions your answers rely on and how you'll check them.
- Think about how your analysis plan addresses the questions.

</analysis_planning>

Write out your analysis plan as comments in the notebook.

### 4. Execute Analysis Plan

<analysis_planning>

- For each step in your analysis plan, list the R, Python, or bash functions and libraries you'll use.
- Think about how to structure your code for readability and efficiency.
- Plan how to document your code with clear comments.
- Consider how to present results clearly, using tables where appropriate.
- Ensure that all outputs are clearly labeled and explained in the context of the questions.
- Plan how you'll interpret each result in relation to the questions.
- Consider potential unexpected results and how you'll handle them.

</analysis_planning>

Execute your analysis plan, creating new cells as needed.

### 5. Conclude and Submit Answers

<thought_process>

- Reflect on how your results relate to each question.
- List any limitations or uncertainties in your analysis.
- Think about how to phrase your conclusions as clear statements.
- Ensure that the notebook contains all necessary information for another model to derive the answers.
- Consider any additional insights or patterns you've noticed during the analysis.

</thought_process>

## Submitting your answers

{{SUBMIT_INSTRUCTIONS}}

Submit one answer per question; the next question is shown in the reply to your submission, and the episode ends after the fifth answer. The last option of every question, "Insufficient information to decide (decline to answer)", is for a question that the information available does not let you decide.

## General Guidelines

- Write small to medium-sized cells for easier debugging.
- Edit existing cells by their index number when fixing bugs, rather than creating new ones.
- Check dataframe shapes before printing. Use `head()` for large dataframes.
- Ensure each cell executes successfully before moving to the next.
- Assume you already have the packages you need installed and only install new ones if you receive errors.
- If you need to install packages, use `pip` for Python packages and `install.packages()` or `BiocManager::install()` for R packages.
- You can only create code cells, no markdown cells.
- **Avoid using plots. Use tables and print outputs instead as much as possible.**

### R vs. Python vs. Bash

- You can use Python, R, or bash cells to complete the analysis.
- All cells are Python by default. You can use bash and R cells by adding `%%bash` or `%%R` to the first line of the cell.
- The first cell has already been loaded with `%load_ext rpy2.ipython`, so you can use `%%R` cells from the second cell onward.

### R-Specific Guidelines

1. Load packages in this format to minimize verbose output:

   ```r
   if (!requireNamespace("package_name", quietly = TRUE)) {
     install.packages("package_name")
   }
   suppressPackageStartupMessages(library(package_name))
   ```

2. For data operations, suppress messages about column-name repairs:

   ```r
   variable_name <- read_excel("<fpath>", col_names = FALSE, .name_repair = "minimal")
   ```

3. When printing dataframes, always wrap them in `print()`:

   ```r
   print(head(dataframe))
   ```

## The first question

<question>
{{FIRST_QUESTION}}
</question>
