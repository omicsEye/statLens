from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

here = Path(__file__).resolve().parent
df = pd.read_csv(here / "panel_b.csv", index_col="model")

models = ["gpt-5.5", "deepseek-v4.1-flash", "claude-haiku-5.5", "gemma-4-26b-a4b-vertex",
          "qwen3.5-9b", "phi-4", "gemma-3-12b"]
model_labels = ["GPT-5.5", "DeepSeek-\nV4.1-Flash", "Claude\nHaiku 5.5", "Gemma 4\n26B-A4B",
                "Qwen3.5-9B", "Phi-4", "Gemma 3\n12B"]
conditions = ["statLens", "autonomous_agent", "LLM_only"]
condition_labels = ["statLens", "Autonomous agent", "LLM-only"]
colors = ["#F28E2B", "#08306B", "#9ECAE1"]

plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.linewidth": 0.7,
                     "pdf.fonttype": 42, "ps.fonttype": 42})

# the axes have the size they have in the complete figure (inches)
left, bottom = 0.6, 0.8
ax_width, ax_height = 3.4788, 3.6306
fig_width = left + ax_width + 0.1
fig_height = bottom + ax_height + 0.5
fig = plt.figure(figsize=(fig_width, fig_height), facecolor="white")
ax = fig.add_axes([left / fig_width, bottom / fig_height, ax_width / fig_width, ax_height / fig_height])

# one bar per model and condition
x = np.arange(len(models))
bar_width = 0.25
bars = []
for i in range(len(conditions)):
    values = df.loc[models, conditions[i]].tolist()
    offset = (i - 1) * bar_width
    bars.extend(ax.bar(x + offset, values, bar_width, color=colors[i], edgecolor="white",
                       linewidth=0.4, zorder=3))

ax.set_title("Answer rate", loc="left", fontsize=10, fontweight="bold", pad=14)
ax.set_xticks(x)
ax.set_xticklabels(model_labels, rotation=35, ha="right", fontsize=9.5)
y_max = 118
ax.set_ylim(0, y_max)
ax.set_yticks([0, 20, 40, 60, 80, 100])
ax.set_ylabel("Answer rate (%)", fontsize=9)
ax.tick_params(axis="y", labelsize=9)
ax.grid(axis="y", color="#E5E7EB", linewidth=0.6)
ax.set_axisbelow(True)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.tick_params(axis="both", length=2.5, width=0.6)

handles = []
for color in colors:
    handles.append(Patch(facecolor=color))
ax.legend(handles, condition_labels, frameon=False, fontsize=8, loc="lower right",
          bbox_to_anchor=(1.0, 1.0), ncol=3, handlelength=1.4, columnspacing=0.9,
          handletextpad=0.5, borderpad=0.0, borderaxespad=0.15)

# the value above each bar
for bar in bars:
    value = bar.get_height()
    ax.text(bar.get_x() + bar.get_width() / 2, value + 0.017 * y_max, f"{value:.1f}",
            ha="center", va="bottom", fontsize=7, rotation=90)

# panel letter
fig.text((left - 0.2) / fig_width, (bottom + ax_height + 0.2457) / fig_height, "b",
         fontsize=10, fontweight="bold", ha="right", va="bottom")

fig.savefig(here / "panel_b.pdf", bbox_inches="tight", pad_inches=0.04, metadata={"CreationDate": None})
fig.savefig(here / "panel_b.png", dpi=300, bbox_inches="tight", pad_inches=0.04)
