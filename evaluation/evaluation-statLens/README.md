# statLens

The model works inside statLens, and a harness plays the researcher: it opens statLens in a browser, gives it the three input files and goes through the first five steps. What statLens shows is then mapped to one option of each question.

- `mapping_rules.md`: the rules that map the output of statLens to the options of the five questions.
- `example_run/`: one complete run on the example task: the episode (`transcript.md`, `episode.json`), the model calls (`calls/`), what statLens showed at each step (`statlens2_*.json`, `page_state.json`, `final.jpg`), the mapped answers and their scores.
