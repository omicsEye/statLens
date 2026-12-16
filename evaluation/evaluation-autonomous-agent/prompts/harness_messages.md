# What the harness sends besides the two prompts

`task_prompt.md` has three fill-ins; everything else below is a reply or a reminder the harness sends during an
episode. Text in `{braces}` is filled in per task or per step.

## The fill-ins of task_prompt.md

`{{DESCRIPTION}}` is the text of `study_description.txt`. `{{FIRST_QUESTION}}` is question 1, shown as below.
`{{SUBMIT_INSTRUCTIONS}}` is, for a model with function calling:

~~~~text
[Use the submit_answer tool to submit each answer as a single string with the letter choice]
IMPORTANT: Wrap your answer in XML tags <answer> </answer>
Example output:
```
submit_answer("<answer>A</answer>") or submit_answer("<answer>B</answer>")
```
~~~~

and for a model without function calling (which also gets `text_protocol.md` at the end of the system prompt):

~~~~text
[Use the <submit_answer> action to submit each answer as a single letter choice]
IMPORTANT: Wrap your answer in XML tags <answer> </answer>
Example:
```
<submit_answer><answer>A</answer></submit_answer>
```
~~~~

## A question as shown

~~~~text
{stem}

A. {option}
B. {option}
...
{last letter}. Insufficient information to decide (decline to answer)
~~~~

The stems and options are in `../../example/questions.jsonl`. The substantive options are shuffled with a seed per task, question
and repetition; the refusal option is always last.

## The notebook state

Sent as a user message after the task prompt and again after every step:

~~~~text
Markdown representation of notebook contents ({path}/notebook.ipynb):

### Cell 0:
```python
%load_ext rpy2.ipython
```
### Cell 1:
```python
{code}
```
### Output 1:
```
{output, cut to its first and last 1,500 characters when longer than 3,000}
```
~~~~

When a new state is sent, every earlier one is replaced with:

~~~~text
[Previous environment state - hidden]
~~~~

## Tool replies

| Tool | Reply |
|---|---|
| `edit_cell` | `Appended new cell (#{n}).` or `Edited cell #{idx}.`; the new notebook state follows as its own message |
| `list_workdir` | the working directory as nested JSON |
| any tool, on an error | `Encountered exception during tool call: {type}: {message}` |

`submit_answer`:

| Case | Reply |
|---|---|
| answer read | `Answer to question {k} recorded: {X}. It cannot be changed.` followed by the next question (below) |
| fifth answer | `Answer to question 5 recorded: {X}. It cannot be changed. All five questions have been answered; the episode is over.` |
| no option letter could be read (attempts 1 and 2) | `Could not read one option letter (A-{last letter}) from your answer {answer, quoted}. Submit again as submit_answer("<answer>X</answer>"). (Attempt {n} of 3.)` |
| still no letter at attempt 3 | `No valid option letter after 3 attempts: question {k} is recorded as unanswered.` followed by the next question |
| a second answer in the same message | `Not accepted: an answer was already submitted in this message and the next question has just been shown. Read it and answer it in your next message.` |

The next question is shown as:

~~~~text
Here is the next question:

<question>
{question, as above}
</question>

Submit your answer with submit_answer("<answer>X</answer>"), where X is the letter of one option.
~~~~

## A reply without a tool call

With function calling:

~~~~text
No tool was called. Continue by calling one of the tools: edit_cell, list_workdir or submit_answer.
~~~~

Without function calling:

~~~~text
No action was found in your reply. Write at least one action: <edit_cell>code</edit_cell>, <list_workdir/> or <submit_answer><answer>X</answer></submit_answer>.
~~~~

Without function calling, the results of a reply's actions come back together in one user message:
`Results of your actions:` followed by `[1] {action}: {reply}`, `[2] …`, one per action.
