# Entity resolution

The same supplier, customer, product or contract often appears in several files under different spellings.
OJ RAG lists every such thing once, with the files it appears in, and lets people decide which spellings are
the same.

## How it works

| Step | What happens | Who decides |
|---|---|---|
| Find mentions | By structure only: code-shaped identifiers (BW-1005, MSA-002, INV-1001) in any text or cell; values of short text columns (at most 200 distinct), with the column as their role; email senders' names and domains. Dates are left out | Code |
| Group | Mentions identical after normalising case, spaces and punctuation are one entity | Code |
| Propose | When one name's words begin another's ("quorrin" and "Quorrin Hardware") the pair is listed as a proposed merge. Nothing is merged | Code proposes |
| Merge | A person confirms a merge in the reviewed file `entities.json` | People |
| Reverse | `unmerge` marks the merge reversed in the file (it is kept) | People |
| Log | Every merge and unmerge is appended to `entities-log.jsonl`: time, user, what | Automatic, append-only |

```bash
ojrag entities --corpus <folder>
```

```bash
ojrag entities merge "Quorrin Hardware" quorrin --file entities.json
```

```bash
ojrag entities unmerge quorrin --file entities.json
```

```bash
ojrag ask --corpus <folder> --entities entities.json "<question>"
```

With `--entities`, the entities found in two or more files are added to what the router reads, so it can plan
across spellings. Without it, answers are unchanged. Whether it improves answers has not been measured (that
needs a paid run).

## Limits

- Names inside running text (for example "Brindlewick Supply" in a sentence) are not found: that is a job for a
  model, and no model extractor is run here.
- Code never merges two different spellings on its own; generic values that recur (such as "net" in two price
  files) appear as entities too, and people can ignore them.

## Proof

Free tests (`tests/test_free.py`, class `Entities`): BW-1005 is one entity across the October list, the survey
and the Quorrin export; BW-2003 across the October list and Brindlewick's email; "Made-up Builders Ltd" has the
role Customer; dates are not entities; "quorrin" and "Quorrin Hardware" are proposed, not merged; a merge joins
them and logs one line, an unmerge splits them, logs a second line and keeps the merge marked reversed; without
an entities file the router's prompt is unchanged.
