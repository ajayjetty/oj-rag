# Run trace and audit log: what is built, and the pass rule

Next items of the owner's plan (2026-12-06, through the orchestrator): the run trace with schema checks, then
the audit log. Free work. Written and committed before any code change.

## Run trace (both editions)

1. Every answer gets a trace id and a list of steps. Each step records: its number and name, the component
   that ran it, the model and effort (or "none"), its typed input, its typed output, the schema check result
   (passed, failed with the errors, or not applicable), the sources it used, tokens in and out, cost and time.
2. Every model output is checked against its JSON schema by code, before it is used. **A failed schema check
   stops that step** and the trace says why: a failed router stops the answer ("not answered", with the
   reason); a failed table query plan skips that query; a failed answerer stops the answer; a failed review
   leaves the answer unflagged and says so.
3. The code figure check is recorded in the trace as a step of its own, in both editions. **Change to the
   enterprise edition:** its notes no longer put "[flag N]" markers in the answer; the markers come from the
   model review only. Reason: on the 42 development questions all 14 code-check flags were false alarms and
   the 3 model-review flags were real (METRICS.md). The answer text and its sentences do not change.
4. `ojrag ask` writes the trace to a file (default `./.ojrag/traces/<id>.json`, `--trace-dir` to change) and
   prints its id. `ojrag trace <id>` prints it in plain words; `ojrag trace --list` lists the saved ones.

## Audit log (enterprise edition)

5. Every enterprise answer appends one line to an audit log (default `./.ojrag/audit.jsonl`, `--audit-log` to
   change): time (UTC), user, edition, question, folder read, trace id, files cited, model, tokens, cost, flag
   count, whether it was answered. Lines are only ever appended, never edited or removed.
6. Each line carries the hash of the line before it, so any edit or removal is detectable. `ojrag audit`
   lists the log and `ojrag audit --verify` checks the chain.

Not in this change: governance (who may read which folder), connectors, a local model.

## Pass rule (free checks only; no paid run is needed because answers do not change)

1. All existing tests pass, plus new ones: the schema validator accepts valid outputs and rejects a missing
   field, a wrong type and an extra field; a model that returns an invalid router plan gets "not answered"
   with the reason and a failed step in the trace; a full dry run writes a trace with router, search, table,
   answerer and figure-check steps; `ojrag trace` prints a saved trace; the audit log verifies after two
   answers, and verification fails after one line is edited or removed; enterprise flags come only from the
   model review.
2. The saved answers of the enterprise check (runs/editions-1) re-rendered with the new flag rule: the
   answer text is identical except for markers, and the flag count drops from 17 to the 3 model-review flags.
3. Re-scoring the saved runs gives the published figures.
