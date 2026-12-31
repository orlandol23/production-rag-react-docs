# Question set v2

60 questions, 45 with an answer in the docs and 15 without. Drafted by an AI assistant on 2026-12-31.
**None is reviewed yet.** `python -m evals.questions status` prints the current count.

## Why a second set

The first datasets measure the retriever well and the answers poorly: 10 reference answers, 5
unanswerable questions (all far from React), and 117 pool examples of which 15 were reviewed, with
0 corrections. A review that never disagrees usually means the reviewer saw the draft verdict first.
Version 2 asks for less at a time and shows evidence instead of verdicts.

## What each question carries

| Field | Answerable (45) | Unanswerable (15) |
|---|---|---|
| Evidence | page and literal quote that answers it | terms that appear on none of the 47 pages |
| Expected answer | key facts, each with accepted wordings | abstention |
| Difficulty | how-to, debugging, rules, comparisons, concepts | real React or ecosystem topics close to the corpus |

`python -m evals.questions check` proves the evidence against the pinned corpus on every pull
request: quotes must exist, key facts must be stated on the relevant page, absent terms must be
absent. That proves the evidence, not the judgment. Whether the question is fair and the facts are
the right ones is what the review decides.

## How to review

1. Open `evals/review/index.html` in a browser. It works offline and saves progress as you go.
2. For each question press **1** (correct), **2** (needs change, with a note) or **3** (drop).
3. Press "Save review_v2.json" and move the file to `evals/golden/review_v2.json`.
4. Commit it. A decision is tied to the exact content of the question, so any later edit makes that
   question pending again.

## Rules of use

- `dev` (31) is for tuning prompts and settings. `test` (29) is only for reporting a decision.
- Until a question is reviewed, results on it are labelled provisional and never block a change.
- The questions were written by reading the pages, so their wording is closer to the docs than a
  real user's would be. They came from no real traffic.
- The internal page `rsc-sandbox-test` is in the index. Two draft questions were replaced because
  that page mentions their topic without documenting it.
