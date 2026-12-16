# Evaluation figure

The figure of the paper that compares statLens, the autonomous agent and LLM-only: seven language models, 102 tasks, five questions per task.

Each panel has a folder with its data (`panel_x.csv`), the script that draws it (`panel_x.py`) and the panel itself (`panel_x.pdf`, `panel_x.png`). To draw a panel again, run its script, for example `python panel_a_accuracy/panel_a.py`.

- `panel_a_accuracy/`: accuracy of each model in the three conditions.
- `panel_b_answer_rate/`: answer rate.
- `panel_c_accuracy_time_cost/`: accuracy against mean time and mean cost.
- `panel_d_accuracy_statLens/`, `panel_e_accuracy_autonomous_agent/`, `panel_f_accuracy_LLM_only/`: overall accuracy and accuracy on each of the five questions.
- `panel_g_accuracy_by_feature_type/`: accuracy by the feature type of the data.
