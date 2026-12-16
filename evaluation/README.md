# statLens evaluation

The evaluation asks five multiple-choice questions about the design of a differential analysis: what the values in the matrix are, which model family to use, what the primary question is, how the samples depend on each other, and which formula and test answer the question. The same questions are put to three conditions: LLM only, statLens and an autonomous agent.

- `example/`: one task, GSE233985, with its three input files, and the five questions with their answer key (`questions.jsonl`).
- `evaluation-LLM-only/`: the prompt of the LLM-only condition.
- `evaluation-statLens/`: the rules that map the output of statLens to an answer, and one complete run.
- `evaluation-autonomous-agent/`: the prompts and tools of the agent, and one complete run.
