# Run trace and audit log

Every answer writes a **run trace**: each step it took, in order, with what went in, what came out, whether the
model's output passed its schema check, the sources used, tokens, cost and time. The **enterprise edition**
also appends one line per answer to an **audit log** that cannot be edited without the change showing.

## Where they are

| Record | Edition | Default location | Change it with |
|---|---|---|---|
| Run trace, one JSON file per answer | Both | `./.ojrag/traces/<trace id>.json` | `--trace-dir` |
| Audit log, one line per answer | Enterprise | `./.ojrag/audit.jsonl` | `--audit-log` |

Both are local files. A trace holds the question, the retrieved text and the model outputs, so it is as
confidential as the files it was answered from: keep `.ojrag/` where only the right people can read it.
Nothing is deleted by OJ RAG; old traces stay until you remove them.

## Reading a trace

```bash
ojrag trace --list
```

```bash
ojrag trace 20261206T201512-be9984
```

A trace in plain words, one block per step:

```
Step 3: table  [agents.ask / table agent; model: claude-opus-5-5, effort low]
  in:     {"sub_question": "...", "tables": [...]}
  out:    {"sql": "SELECT ...", "table": "t0_register_csv"}
  schema: passed
  tokens: 2290 in, 180 out; cost $0.0128; 2310.4 ms
```

(The token and cost figures above show the format; they are not from a recorded run.)

| Step | Component | Model |
|---|---|---|
| router | splits the question into parts, marks table parts, names files to compare | yes |
| tool: search, tool: search_file | hybrid search for a sub-question or a named file; lists the chunks found (docs/TOOLS.md) | no |
| table | writes one SELECT for a table part | yes |
| tool: run_sql | runs that SELECT on the SELECT-only store; columns, row count, tables read | no |
| tool: load_files | when two files are compared, both are added whole | no |
| answerer | writes the answer as sentences, each with its figures and evidence ids | yes |
| figure check | code check that each figure appears in its cited evidence; notes only, never a flag in the answer | no |
| review (enterprise) | model review of each sentence; doubtful ones are flagged "[flag N]" with the reason; nothing is removed | yes |

## Schema checks

Every model output is checked by code against its JSON schema before it is used (`ojrag/trace.py`,
`validate`). The result is in each step: `passed`, `failed: <reasons>`, or `not applicable (dry run)`. **A failed
check stops that step:**

| Step that fails | What happens |
|---|---|
| router | The answer stops: "Not answered: router output failed its schema check: ..." |
| table | That query is skipped; the answer is written from the other evidence |
| answerer | The answer stops, with the reason |
| review | The answer is shown without flags, and the trace says the review did not finish |

The API's structured outputs make a failure rare; the check is there so that if one happens, it is caught and
said, never passed on.

## The audit log

Each line: time (UTC), user (login name, or `--user`), edition, question, folder read, trace id, files cited,
models, tokens, cost, number of flags, whether it was answered and, if not, why. The answer text and the
evidence are not in the log; the trace holds them.

```bash
ojrag audit
```

```bash
ojrag audit --verify
```

Each line stores the hash of the line before it. Editing, removing, adding or reordering any line breaks the
chain, and `--verify` names the first broken line. This shows tampering; it does not prevent it. Store the log
where people cannot rewrite the whole file, or copy it to write-once storage, if that matters for you.

## What is proven, and how

Free tests in `tests/test_free.py` (class `TraceAndAudit`): the validator accepts a valid plan and rejects a
missing field, a wrong type, an extra field and a value outside its list; an invalid router plan stops the
answer with a failed step; a full run records router, table, tool: run_sql, answerer, figure check and
review, each model step with "passed" and its tokens; `ojrag trace` prints a saved trace; the audit log
verifies after two answers and fails after one line is edited or one is removed.
