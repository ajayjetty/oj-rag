# Editions check: enterprise must be as accurate as standard

Owner's decision (2026-12-06, through the orchestrator): two editions. **Standard** is the slim answer path,
the default. **Enterprise** is the same answer path plus enterprise layers; its checker runs in review mode
and flags a doubtful sentence with its reason, but never deletes it. The old "full" configuration is retired
(enterprise replaces it). Written and committed before any code change.

## What changes

1. `--edition standard|enterprise` replaces `--config` (command line) and `edition=` replaces `config=`
   (library); `--system standard|enterprise|baseline` in the evaluation runner. Standard is the default.
2. The full configuration is removed: no comparer model call, and no code path that withdraws a sentence.
   Both editions load both documents whole for a comparison (as slim did).
3. Enterprise runs the checker in review mode after the answerer: the code figure check and the model checker
   both only flag. A flagged sentence keeps its text and gets a marker such as "[flag 1]"; the reason goes in
   `review_flags` (shown under the answer by `ojrag ask`) and in the trace.
4. The audit log, the run trace with schema checks, governance, connectors and a local model are added to
   enterprise as they are built (next items of the owner's plan); they are not part of this change.

The standard path is not changed: same router, search, table agent, answerer, prompts and settings as the
slim configuration that scored 42 of 42 on the development questions (run `answers-4`) and 32 of 32 on
fresh-set-2.

## Pass rule

Free checks:
1. All free tests pass, including: standard makes no checker or comparer call; enterprise makes a checker call
   and no comparer call; a flagged sentence stays in the answer with its marker; no function that removes a
   sentence remains.
2. Old-path count: no `config`, `slim`, `full`, `comparer`, `COMPARE_` or `withdraw` code path remains in
   `ojrag/` and the runnable parts of `eval/` (historical run files and their labels in the scorer excepted).

Paid check, enterprise only, the 42 development questions, `claude-opus-5-5`, scorer v3:
3. Enterprise at least 41 of 42 correct, 0 invented numbers, "not on file" on all 10 absent questions (the
   standard edition's measured result on these questions is 42 of 42).
4. In every enterprise answer, every sentence the answerer wrote is in the answer shown (checked by code on
   the saved records): nothing deleted.
5. Flag count reported, each flag with its reason; no pass mark on the count.
