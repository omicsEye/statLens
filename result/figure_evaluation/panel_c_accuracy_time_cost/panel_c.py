from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

here = Path(__file__).resolve().parent
df = pd.read_csv(here / "panel_c.csv")

models = ["gpt-5.5", "deepseek-v4.1-flash", "claude-haiku-5.5", "gemma-4-26b-a4b-vertex",
          "qwen3.5-9b", "phi-4", "gemma-3-12b"]
model_names = ["GPT-5.5", "DeepSeek-V4.1-Flash", "Claude Haiku 5.5", "Gemma 4 26B-A4B",
               "Qwen3.5-9B", "Phi-4", "Gemma 3 12B"]
markers = ["o", "s", "^", "D", "v", "P", "X"]
conditions = ["statLens", "autonomous_agent", "LLM_only"]
condition_labels = ["statLens", "Autonomous agent", "LLM-only"]
colors = {"statLens": "#F28E2B", "autonomous_agent": "#08306B", "LLM_only": "#9ECAE1"}
grid_color = "#E5E7EB"
edge_color = "#1A1A1A"

plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.linewidth": 0.7,
                     "pdf.fonttype": 42, "ps.fonttype": 42})

# a 3-D axes draws in a square; it has the size it has in the complete figure (inches)
left, bottom = 0.5, 0.8
side = 3.7246
fig_width = left + side + 1.5
fig_height = bottom + side + 0.5
fig = plt.figure(figsize=(fig_width, fig_height), facecolor="white")
with plt.rc_context({"grid.color": grid_color, "grid.linewidth": 0.5}):
    ax = fig.add_axes([left / fig_width, bottom / fig_height, side / fig_width, side / fig_height],
                      projection="3d", computed_zorder=False)
ax.set_anchor("NW")

for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
    axis.pane.set_facecolor("white")
    axis.pane.set_edgecolor(grid_color)

# one point per model and condition, with a drop line to the floor; statLens is drawn last, on top
for condition in ["autonomous_agent", "LLM_only", "statLens"]:
    for i in range(len(models)):
        row = df[(df["model"] == models[i]) & (df["condition"] == condition)].iloc[0]
        x = float(row["mean_time_s"])
        y = np.log10(float(row["mean_cost_usd"]))
        z = float(row["accuracy"])
        ax.plot([x, x], [y, y], [0, z], color="#C8C8C8", linewidth=0.5, linestyle=":", zorder=2)
        ax.scatter([x], [y], [z], marker=markers[i], s=30, color=colors[condition],
                   edgecolors=edge_color, linewidths=0.5, depthshade=False, zorder=4)

# cost is drawn as log10(USD), mplot3d has no log axis
cost_ticks = [0.0001, 0.001, 0.01, 0.1]
cost_labels = []
for cost in cost_ticks:
    cost_labels.append(f"${cost:g}")

ax.set_xlim(0.0, 260.0)
ax.set_ylim(-4.3, -0.5)
ax.set_zlim(0, 100)
ax.set_xticks([0, 50, 100, 150, 200, 250])
ax.set_yticks(np.log10(cost_ticks))
ax.set_yticklabels(cost_labels)
ax.set_zticks([0, 20, 40, 60, 80, 100])
ax.tick_params(labelsize=8, pad=1)
ax.set_xlabel("Mean time (s)", fontsize=8, labelpad=6)
ax.set_ylabel("Mean cost\n(USD, log scale)", fontsize=8, labelpad=10)
ax.set_zlabel("Accuracy (%)", fontsize=8, labelpad=20)
for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
    axis.set_rotate_label(False)
    axis.label.set_rotation(0)
ax.view_init(elev=20, azim=-58)
ax.set_box_aspect((1.25, 1.0, 0.85), zoom=1.0)
ax.set_title("Accuracy against time and cost", loc="left", fontsize=10, fontweight="bold", pad=14)

# legend of the conditions, above the axes
handles = []
for condition in conditions:
    handles.append(Patch(facecolor=colors[condition]))
ax.legend(handles, condition_labels, frameon=False, fontsize=8, loc="lower right",
          bbox_to_anchor=(1.0, 1.0), ncol=3, handlelength=1.4, columnspacing=0.9,
          handletextpad=0.5, borderpad=0.0, borderaxespad=0.15)

# legend of the model shapes, under the axes
shapes = []
for i in range(len(models)):
    shapes.append(Line2D([], [], linestyle="", marker=markers[i], markersize=6, markerfacecolor="#D9D9D9",
                         markeredgecolor=edge_color, markeredgewidth=0.5, label=model_names[i]))
fig.legend(handles=shapes, frameon=False, fontsize=8, loc="lower center",
           bbox_to_anchor=((left + 2.4818) / fig_width, (bottom - 0.6) / fig_height),
           ncol=3, handletextpad=0.3, columnspacing=1.2, borderaxespad=0.0)

# panel letter
fig.text((left - 0.2) / fig_width, (bottom + side + 0.2457) / fig_height, "c",
         fontsize=10, fontweight="bold", ha="right", va="bottom")

fig.savefig(here / "panel_c.pdf", bbox_inches="tight", pad_inches=0.04, metadata={"CreationDate": None})
fig.savefig(here / "panel_c.png", dpi=300, bbox_inches="tight", pad_inches=0.04)
