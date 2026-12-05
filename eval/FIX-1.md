# Fix 1: table column names, and adding stated figures

Written and committed on 2026-12-05 before any code or prompt change. Diagnosis: METRICS.md, "Why it lost".

## Changes

A. **SQL column names are the printed column names.** The table store creates each column under its
printed header ("Wt (lbs)", "Wt (lbs)__text", "Wt (lbs)__cell") instead of a renamed form ("wt_lbs"). The
table card lists the exact SQL identifiers to quote. This removes the mismatch that made SQLite return
column names as text.

B. **Unknown names fail loudly.** Before a query runs, every double-quoted name in it must be a table or
column in the store, or an alias the query itself defines. Otherwise the query is refused with an error
naming the unknown identifier, and the table agent gets its one existing retry with that error. Reason:
SQLite's own behaviour (an unknown "name" becomes a text literal) turned a wrong name into a silent wrong
answer. This is a new check, declared here per the owner's rule on guards.

C. **Answerer rule on arithmetic.** The rule "never estimate, divide, convert or fill in a value" becomes:
"You may add, count or subtract values the evidence states when the question asks for a total or count, and
you show each value used with its citation. Never fill in a missing value, and never turn a stated value into
a different unit or basis the evidence does not state (for example a price per case into a price per item)."
It applies to both systems, which share the answerer prompt.

Not changed: retrieval, chunking, the router, the comparer, the checker, the scorer's correctness rules.

## Pass rule

Free checks, before any paid rerun:
1. The exact SQL the table agent wrote in `runs/answers-1` for q10, q11 and q16, run against the new store
   with only the identifier quoting it already used, returns: q10 2.6 with cell Stock!E14; q11 8.9 with terms
   "net"; q16 1730.0. No value returned by any of the 26 questions' saved queries equals a column name.
2. A query naming a column that does not exist is refused with an error.
3. All free tests pass. The retrieval run is repeated and every change from METRICS.md is reported (table
   cards change, so retrieval can change).

Paid rerun (after the cost is reported and approved), same 26 test questions, same model:
4. Multi-agent: q10, q11, q16 correct; Excel at least 5 of 6.
5. Baseline: q14 and q16 correct.
6. Both systems: invented numbers stay 0; "not on file" on all 6 absent questions; "not on file instead of the
   answer" at most 1 each; q42 states no per-gun price.
7. If the multi-agent system still does not beat the baseline on correctness, METRICS.md says so.

## Honest limit

These fixes come from failures on the test split, so after this the 26 test questions are no longer
held out. Any rerun also answers the 16 tune questions, which have not been used to change anything since
the tuning sweep, and reports them apart.
