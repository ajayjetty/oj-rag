# Evaluation: golden sets, every test, the rules, the results (failures first)

Every figure here is read from the run files in `runs/`, and `tests/test_docs.py` checks that this page states
them as stored (`eval/doc_figures.py` computes them).

## Results, failures first

| Run | Questions | Result | What it showed |
|---|---|---|---|
| Fresh proof 1 (2026-12-05) | 33 unseen | **Failed**: multi-agent 24 of 33, plain baseline 30 of 33 | A checker change deleted right answers (all 9 misses) |
| Answer run 1 | 26 development (test split) | **Lost**: multi-agent 22 of 26, baseline 24 of 26 (scorer v2) | Table column names did not match the database, so queries returned names as values |
| Fix 3 development check | 42 development | **Failed its declared mark**: full 40 of 42 against 41 | The checker removed two right answers; slim did not load both versions for comparisons |
| Fix 4 development check | 42 development (used to build the fixes) | Full 42 of 42, slim 42 of 42 | A regression check, not a test of new questions |
| Fresh proof 2 (2026-12-06) | 32 unseen, 12 new files | **Slim 32 of 32**; full 31 of 32; plain baseline 28 of 32 | Slim kept as the standard edition, by a rule written before the set |
| Enterprise edition check | 42 development | 42 of 42, nothing deleted | Enterprise matches standard on these questions; not yet measured on a fresh set |

All answer runs used `claude-opus-5-5`. Full tables, costs and token counts: METRICS.md.

## The golden sets

| Set | Files | Questions | Made how | Used for | State |
|---|---|---|---|---|---|
| Development | 20 files in 9 source folders (`corpus/sources/`): Reader's example files (MIT, made up), contracts, made-up emails and Word policies, one day of UCI Online Retail II (CC BY 4.0) | 42: 8 single-document facts, 9 spreadsheet figures, 7 joins, 8 comparisons, 10 absent; split 16 tune and 26 test | Answers read from the files by hand; retail figures computed with Python `Decimal`; committed before any run | Building and checking fixes | The 26 test questions are no longer held out: fixes were built from their misses |
| Fresh set 1 | 11 new files (IT vendors), `corpus/fresh/` | 33 | Written after the code freeze `freeze-fresh-1`, committed at `fresh-set-1` before any run | Final proof | Spent: never used again |
| Fresh set 2 | 12 new files (a freight fleet), `corpus/fresh2/` | 32 | Written after the freeze `freeze-fresh-2`, committed at `fresh-set-2` before any run | Final proof | Spent: never used again |

Sources and licences: corpus/SOURCES.md, eval/fresh/README.md, eval/fresh2/README.md.

## The rules

1. **Questions with known answers are committed before any run.** Each set's commit predates its first run.
2. **A pass rule is written and committed before each change** (eval/FIX-1.md to FIX-4.md, EDITIONS-CHECK.md and
   the other check files). Pass marks are never changed after a run.
3. **A fresh set is used once**, after a code freeze, and never tuned on.
4. **Every change gets a development check before a fresh run** (added after fresh proof 1 failed because a
   change skipped it).
5. **Scoring is by code, not by a model judge** (`eval/answers.py`): a number matches exactly; a text value
   matches as a whole word; an absent question is correct only if the answer says "not on file"; an
   **invented** number is one that appears nowhere in the evidence, the question or the key and is not
   arithmetic shown in the answer. Scorer changes (v1 to v3) are published with the runs they change.
6. **Failures are published first**, with their cause from the per-question records.

## Every test

| Kind | What | How many | Cost |
|---|---|---|---|
| Free code tests | `tests/test_free.py`: reading files, tables, SELECT-only store, scoring, editions, trace, audit, governance, connectors, entities, ontology, tools, store | 51 | $0 |
| Document checks | `tests/test_docs.py`: each document's figures and links match the stored results and the code | in `tests/` | $0 |
| Retrieval measurement | `eval/retrieval.py`: recall at 3, 5 and 10 for four chunking strategies and four search modes | 1 run | $0 |
| Scaling measurement | `eval/scaling.py`, `eval/scaling_prompts.py`: 1, 5, 10 and 20 copies of the corpus | 1 run | $0 |
| Answer runs | `eval/answers.py`: development, fresh set 1, fresh set 2, editions | 7 runs | measured per run in METRICS.md |

## What is not evaluated yet

- Any company's real files (all but two data slices are made up for testing).
- Scanned pages (not read: no OCR).
- Entities and ontology as answer improvements (built; a paid run is needed).
- Live connectors (database server, Microsoft 365 tenant).
- More than 32 to 42 questions per set; one model family.
