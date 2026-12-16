from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

here = Path(__file__).resolve().parent
df = pd.read_csv(here / "panel_e.csv", index_col="model")

models = ["gpt-5.5", "deepseek-v4.1-flash", "claude-haiku-5.5", "gemma-4-26b-a4b-vertex",
          "qwen3.5-9b", "phi-4", "gemma-3-12b"]
model_labels = ["GPT-5.5", "DeepSeek-\nV4.1-Flash", "Claude\nHaiku 5.5", "Gemma 4\n26B-A4B",
                "Qwen3.5-9B", "Phi-4", "Gemma 3\n12B"]
rows = ["overall", "Q1", "Q2", "Q3", "Q4", "Q5"]
row_names = ["Overall", "Data Retrieval", "Statistical Model Selection",
             "Analytical Objective\nIdentification", "Sample Dependency\nAssessment", "Design Formulation"]
# panels d, e and f have the same rows; in the figure only panel d prints their names
print_row_names = False

plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.linewidth": 0.7,
                     "pdf.fonttype": 42, "ps.fonttype": 42})

# one row per entry of rows, one column per model
matrix = df.loc[models, rows].to_numpy(dtype=float).T

cmap = mcolors.LinearSegmentedColormap.from_list(
    "statlens_accuracy", ["#F7FBFF", "#D0E1F2", "#9ECAE1", "#4292C6", "#2171B5", "#08306B"])
norm = mcolors.Normalize(vmin=0.0, vmax=100.0)

# the matrix has the size it has in the complete figure (inches)
left, bottom = 2.2, 0.9
ax_width, ax_height = 3.8737, 2.4
fig_width = left + ax_width + 0.1
fig_height = bottom + ax_height + 0.4
fig = plt.figure(figsize=(fig_width, fig_height), facecolor="white")
ax = fig.add_axes([left / fig_width, bottom / fig_height, ax_width / fig_width, ax_height / fig_height])

ax.imshow(matrix, cmap=cmap, norm=norm, aspect="auto")
ax.set_title("Accuracy (%) — Autonomous agent", loc="left", fontsize=10, fontweight="bold", pad=4)
ax.set_xticks(range(len(models)))
ax.set_xticklabels(model_labels, rotation=35, ha="right", fontsize=10)
ax.set_yticks(range(len(rows)))
if print_row_names:
    ax.set_yticklabels(row_names, fontsize=11)
else:
    ax.set_yticklabels([""] * len(rows), fontsize=11)
    ax.tick_params(axis="y", length=0)

# the value in each cell, white on a dark cell and black on a light one
for i in range(matrix.shape[0]):
    for j in range(matrix.shape[1]):
        value = matrix[i, j]
        red, green, blue, alpha = cmap(norm(value))
        luminance = 0.299 * red + 0.587 * green + 0.114 * blue
        if luminance < 0.55:
            text_color = "white"
        else:
            text_color = "#1A1A1A"
        ax.text(j, i, f"{value:.1f}", ha="center", va="center", fontsize=11, fontweight="bold",
                color=text_color)

# white lines between the cells, and a heavier line under the overall row
ax.set_xticks(np.arange(-0.5, len(models), 1), minor=True)
ax.set_yticks(np.arange(-0.5, len(rows), 1), minor=True)
ax.grid(which="minor", color="white", linewidth=0.8)
ax.tick_params(which="minor", length=0)
ax.tick_params(axis="x", pad=4)
for spine in ax.spines.values():
    spine.set_linewidth(0.6)
ax.axhline(0.5, color="#1A1A1A", linewidth=0.9)

# panel letter
fig.text((left - 0.1) / fig_width, (bottom + ax_height + 0.0647) / fig_height, "e",
         fontsize=10, fontweight="bold", ha="right", va="bottom")

fig.savefig(here / "panel_e.pdf", bbox_inches="tight", pad_inches=0.04, metadata={"CreationDate": None})
fig.savefig(here / "panel_e.png", dpi=300, bbox_inches="tight", pad_inches=0.04)
