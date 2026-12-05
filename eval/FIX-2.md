# Fix 2: withdrawn statements leave the answer; scorer v2

Written and committed on 2026-12-05 before any code change. Diagnosis: METRICS.md, "Run 2 diagnosis".

## Changes

A. **The answer is built from sentences, and a withdrawn sentence is removed.** The answerer returns its
answer as a list of sentences, each with the figures it contains and its evidence ids. The answer shown is
those sentences joined. When the checker (code figure check or model check) fails a sentence, that sentence
is left out and the answer ends with "N statement(s) withdrawn: the cited files do not state them." The
withdrawn text is kept in the trace, not shown. Before: the failed sentence stayed and a note repeated it.
Applies to the multi-agent system (the baseline has no checker; it uses the same sentence format).

B. **Scorer v2**, used for the fresh question set and shown for run 2 as a re-score next to the official
run-2 figures (never replacing them):
1. Numbers written as words count for correctness: "nine cents" = 0.09, "twenty-four dollars" = 24, "sixty"
   = 60.
2. A flagged number is not counted as invented when it is a day of the month next to a month name ("27
   October"), or a list number at the start of a line ("7.").
3. A flagged number that equals one sum, difference, product or quotient of two numbers in the evidence is
   counted as **derived**, reported in its own row. "Invented" is the rest. Both rows are published.

Not changed: retrieval, chunking, router, table agent, comparer, answerer rules, checker rules, the key.

## Freeze

After fix 2 is built and its free checks pass, the code is committed and tagged `freeze-fresh-1`. The fresh
question set and its new files are written after that tag. No code, prompt or scorer change is made between
the tag and the fresh run; if one is needed, the fresh run is reported as not clean.

## Pass rule

Free checks:
1. All free tests pass, including a new one: an answer with one sentence that fails the figure check is shown
   without that sentence and with the withdrawal line.
2. Scorer v2 re-score of run 2 (no model call): q04 and q22 scored correct for both systems; the q26 list
   number is not counted; every remaining flagged number is listed with its class.
3. A dry run of the multi-agent pipeline on 3 questions completes with the new answer format.

The fresh run (paid, after the cost is reported and approved) is the measurement; fix 2 has no paid rerun of
its own.

## Addendum (2026-12-05, found while building scorer v2, before the freeze and before any fresh question)

4. Numbers must match the key exactly in v2. Scorer v1 allowed a difference under 0.005, which let "nine
   cents" (0.09) match a key value of 0.085 once number words were read (baseline q17 in run 2). Run 1 and
   run 2 official v1 figures are re-checked with exact matching and any change is reported.
5. Money amounts written as words in the evidence ("twenty-four dollars") count as stated, so an answer
   repeating them is not flagged.
