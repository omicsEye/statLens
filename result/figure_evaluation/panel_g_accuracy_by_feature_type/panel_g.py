from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

here = Path(__file__).resolve().parent
df = pd.read_csv(here / "panel_g.csv")

models = ["gpt-5.5", "deepseek-v4.1-flash", "claude-haiku-5.5", "gemma-4-26b-a4b-vertex",
          "qwen3.5-9b", "phi-4", "gemma-3-12b"]
model_names = ["GPT-5.5", "DeepSeek-V4.1-Flash", "Claude Haiku 5.5", "Gemma 4 26B-A4B",
               "Qwen3.5-9B", "Phi-4", "Gemma 3 12B"]
# clockwise from the top of each radar
features = ["RNA-seq", "Metabolomics", "Proteomics", "Microbiome (amplicon)", "Other"]
feature_names = ["RNA-seq", "Metabolomics", "Proteomics", "Microbiome\n(amplicon)", "Other"]
conditions = ["statLens", "autonomous_agent", "LLM_only"]
condition_labels = ["statLens", "Autonomous agent", "LLM-only"]
colors = {"statLens": "#F28E2B", "autonomous_agent": "#08306B", "LLM_only": "#9ECAE1"}
grid_color = "#E5E7EB"

plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.linewidth": 0.7,
                     "pdf.fonttype": 42, "ps.fonttype": 42})

# the label of each spoke: the feature type and its number of tasks
labels = []
for i in range(len(features)):
    tasks = df[df["feature_type"] == features[i]]["tasks"].iloc[0]
    labels.append(f"{feature_names[i]}\n(n={tasks})")

# four radars to a row, at the size and spacing they have in the complete figure (inches)
columns = 4
side = 1.2
column_pitch = 3.7757
row_pitch = 2.45
left, bottom = 0.8, 0.6
fig_width = left + 3 * column_pitch + side + 1.0
fig_height = bottom + row_pitch + side + 1.0
top = fig_height - 1.0
fig = plt.figure(figsize=(fig_width, fig_height), facecolor="white")

angles = np.linspace(0, 2 * np.pi, len(features), endpoint=False).tolist()
closed = angles + angles[:1]

for k in range(len(models)):
    x0 = left + (k % columns) * column_pitch
    y0 = top - side - (k // columns) * row_pitch
    ax = fig.add_axes([x0 / fig_width, y0 / fig_height, side / fig_width, side / fig_height],
                      projection="polar")
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)

    # the accuracy of this model per feature type, one list per condition
    accuracy = {}
    for condition in conditions:
        one = df[(df["model"] == models[k]) & (df["condition"] == condition)].set_index("feature_type")
        accuracy[condition] = one.loc[features, "accuracy"].tolist()

    # every fill lies under every outline; the agent is drawn last, on top
    draw_order = ["statLens", "LLM_only", "autonomous_agent"]
    for condition in draw_order:
        values = accuracy[condition]
        ax.fill(closed, values + values[:1], color=colors[condition], alpha=0.08, zorder=1)
    for depth in range(len(draw_order)):
        condition = draw_order[depth]
        values = accuracy[condition]
        ax.plot(closed, values + values[:1], color=colors[condition], linewidth=1.2, zorder=10 + depth)
        ax.scatter(angles, values, s=8, color=colors[condition], zorder=10 + depth)

    ax.set_ylim(0, 100)
    ax.set_xticks(angles)
    ax.set_xticklabels(labels, fontsize=8)
    # each label grows away from the ring, so a long name cannot reach back over the plot
    for label, angle in zip(ax.get_xticklabels(), angles):
        x = np.cos(np.pi / 2 - angle)
        y = np.sin(np.pi / 2 - angle)
        if x > 0.1:
            label.set_horizontalalignment("left")
        elif x < -0.1:
            label.set_horizontalalignment("right")
        else:
            label.set_horizontalalignment("center")
        if y > 0.5:
            label.set_verticalalignment("bottom")
        elif y < -0.5:
            label.set_verticalalignment("top")
        else:
            label.set_verticalalignment("center")
    ax.set_yticks([25, 50, 75, 100])
    ax.set_yticklabels([])
    ax.yaxis.grid(True, color=grid_color, linewidth=0.5)
    ax.xaxis.grid(True, color=grid_color, linewidth=0.5)
    ax.spines["polar"].set_color("#D6D6D6")
    ax.spines["polar"].set_linewidth(0.55)
    ax.set_title(model_names[k], fontsize=9, fontweight="bold", pad=0)

# panel letter and heading
heading_x = left + 1.3717
heading_y = top + 0.6956
fig.text((heading_x - 0.2) / fig_width, heading_y / fig_height, "g",
         fontsize=10, fontweight="bold", ha="right")
fig.text(heading_x / fig_width, heading_y / fig_height, "Accuracy by feature type",
         fontsize=10, fontweight="bold", ha="left")

# legend, in the empty slot after the last radar
k = len(models)
x0 = left + (k % columns) * column_pitch
y0 = top - side - (k // columns) * row_pitch
handles = []
for condition in conditions:
    handles.append(Line2D([0], [0], color=colors[condition], linewidth=1.6))
fig.legend(handles, condition_labels, frameon=False, fontsize=10, loc="center",
           bbox_to_anchor=((x0 + side / 2) / fig_width, (y0 + side / 2) / fig_height), handlelength=1.5)

fig.savefig(here / "panel_g.pdf", bbox_inches="tight", pad_inches=0.04, metadata={"CreationDate": None})
fig.savefig(here / "panel_g.png", dpi=300, bbox_inches="tight", pad_inches=0.04)
