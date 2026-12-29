# Results

Model: `claude-haiku-5-5`. Each row is a single run on the 26 dev questions.

| Run | Change | Dev score | Newly right | Newly wrong |
|---|---|---|---|---|
| 1 | Baseline | 24 of 26 | - | - |
| 2 | A: list the nine provinces and territories, refuse any other place | 25 of 26 | `hard-quebec-2015` | none |
| 3 | B: answer the answerable part of a question and say what is missing | 26 of 26 | `hard-alberta-production-and-price` | none |

Saved replies (in `results/`): run 1 `2026-12-29-060041.json`, run 2 `2026-12-29-060104.json`, run 3 `2026-12-29-060127.json`.

Notes:

- Before run 1, the scorer was corrected to follow the rule already written for `hard-nfl-loose-2012`.
- After change B, the 2017 oil price question was still refused.
- The dev score is not a measure of accuracy: the prompt was changed in response to dev failures.
- The model's replies can differ between runs, and each version was run only once.

## Test set (held out, run once)

Score: 14 of 14
Missed: none

Model: `claude-haiku-5-5`, run on 2026-12-29 with the prompt from dev run 3. Saved replies: `results/2026-12-29-061513.json`.

Limits of this score:

- The questions and the prompt were written by the same people, with AI assistance for both. The test set shows the assistant handles new questions like these, not anything a stranger might ask.
- The first 10 test questions were written before the prompt, and whoever wrote the prompt had seen them. It was not tuned on test results.
- One of those questions says "conventional heavy crude", and the prompt explains which type that is.
- With 14 questions, one miss is about 7 percentage points.
