# Cost

Measured figures only, from the run files in `runs/` (checked by `tests/test_docs.py`). All runs used
`claude-opus-5-5` at $4 per million input tokens and $20 per million output tokens (Anthropic's list price as
cached in `ojrag/llm.py`). Search, tables, SQL, the trace, the audit log and the store cost nothing.

## Per question

| Configuration | Questions | Cost per question | Time per question |
|---|---|---|---|
| Standard edition (fresh proof 2) | 32 unseen | **$0.0381** | 9.6 s |
| Standard edition (development check) | 42 | $0.0492 | |
| Enterprise edition (development check) | 42 | $0.0622 | 12.4 s |
| Retired full configuration (fresh proof 2) | 32 unseen | $0.0524 | |
| Plain single-agent baseline (fresh proof 2) | 32 unseen | $0.0214 | |

The plain baseline is cheaper but missed every sum and count over a large table (METRICS.md).

## Where the money goes (standard edition, development check, per question)

| Step | Cost per question |
|---|---|
| Router | $0.0141 |
| Table agent | $0.0156 |
| Answerer | $0.0195 |
| Enterprise review (enterprise only, development check) | $0.0138 |

## How to cut it

| Lever | Status | Measured effect |
|---|---|---|
| Use the standard edition, not enterprise | Built | Standard $0.0492 against enterprise $0.0622 per question on the same 42 questions |
| Skip the table agent when no table is needed | Built: the router only calls it for table parts | Not measured separately |
| A smaller model (`--model claude-sonnet-5-5` or `claude-haiku-5-5`) | Possible today (`--model`, `OJRAG_MODEL`) | **Not measured**: accuracy on a smaller model is unknown |
| Prompt caching (the catalogue and table cards repeat across questions) | Not built | Not measured |
| Batch runs | Not built | Not measured |
| A local model | Not built (docs/DEPLOY.md) | Not measured |

At larger corpora the router's and table agent's prompts grow with the number of files and tables
(docs/SCALING.md), so cost per question grows too; that is the first thing to fix before a large deployment.
