# Autonomous agent

The agent works in a Jupyter notebook, inspects the data with code and then answers the five questions one at a time, as in [BixBench](https://github.com/Future-House/BixBench).

- `prompts/`: the system prompt, the task prompt and the other messages the agent receives.
- `tools.json`: the three tools the agent can call.
- `example_run/`: one complete run on the example task: the conversation (`transcript.md`, `trajectory.jsonl`), the notebook the agent wrote, its answers and their scores.

## License

`prompts/system_prompt.txt`, `prompts/task_prompt.md`, `prompts/harness_messages.md` and `tools.json` are adapted from [BixBench](https://github.com/Future-House/BixBench) and its agent framework [finch](https://github.com/Future-House/finch) (Copyright 2025 FutureHouse). They are distributed under the Apache License 2.0 ([`LICENSE-APACHE-2.0`](LICENSE-APACHE-2.0)). See [`NOTICE`](NOTICE) for what was changed.
