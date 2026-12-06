# Fix 3: the checker stops deleting right answers; a slim pipeline beside the full one

Approved by the owner on 2026-12-06 ("Yes, run it"). Written and committed before any code change. Proposal
and reasons: eval/FIX-3-PROPOSAL.md. Diagnosis: METRICS.md, "Fresh run diagnosis".

## Changes

1. The code figure check never withdraws. Its failures are kept in the trace as notes only.
2. Only the model checker withdraws a sentence (when it judges the cited evidence does not support it).
3. A second configuration, **slim**: router, retrievers and table agent as now, then the answerer. No
   comparer, no checker. Selected with `--config slim` (command line) or `--system slim` (evaluation).
   Nothing else changes: retrieval, chunking, prompts, table store, scorer v2, the questions.

## Order (owner's instruction, 2026-12-06)

1. Build; 2. free checks; 3. paid check on the 42 development questions, before any fresh run; 4. freeze with
a tag; 5. write fresh-set-2 on new files and commit it with a tag before any run; 6. fresh run.

## Pass rule

Free checks:
1. All free tests pass, including new ones: a code-check failure leaves the sentence in the answer; a model
   checker verdict of "not supported" removes it; the slim configuration makes no comparer or checker call
   (dry run).
2. Replaying the saved fresh-run answers through the new checker logic shows no sentence withdrawn by the
   code check (a check of the code, not a score: fresh-set-1 is spent).

Paid development check (42 questions, scorer v2; these questions are not a clean test, this is a
regression check):
3. Full: at least 41 of 42 correct (run 2 re-scored with v2 was 42 of 42), 0 invented numbers, "not on file"
   on all 10 absent questions.
4. Slim: reported as measured; no pass mark.
5. If rule 3 fails, the cause is diagnosed and fixed before the freeze, and the development check is rerun.
   No fresh run happens on a configuration that failed the development check.

Fresh-set-2 (decided before it is written):
6. The configuration kept is the one with the most correct answers on fresh-set-2, with 0 invented numbers
   and "not on file" on every absent question. A tie goes to the cheaper one. If no multi-agent
   configuration beats the plain baseline, the recommendation is the plain baseline plus the table agent
   only, and METRICS.md says so.
