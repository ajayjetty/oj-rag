# Status (2026-12-05)

| Part | State | Tested |
|---|---|---|
| Corpus, 42-question key | Done, committed before any run | n/a |
| Reading files, table store | Built | 9 free tests pass; clean-clone install checked |
| Chunking A to D, baseline, hybrid search | Built | Free retrieval run, METRICS.md |
| Router, table agent, comparer, answerer, checker | Built | Dry run only (prompts built, nothing sent) |
| `ojrag` command and README install | Built | Every README command run from a clean clone on Python 3.9.6, except `ask` with a key |
| Answer correctness, citations, not-on-file, invented facts, model cost | Not measured | Needs the paid run |

Paid run waiting for the owner: 26 test questions, estimated $7.85 on claude-opus-5-5 ($3.93 Sonnet 5.5,
$0.20 Haiku 5.5); output tokens are assumed, see METRICS.md. It needs Python 3.10+ (this Mac has 3.9.6)
and the Anthropic SDK 2.17.0: two downloads that need the owner's yes.

Only the owner decides: the paid run and its model; the two downloads; making the repository public.
