# Editions

OJ RAG ships in two editions, chosen per question with `--edition` (command line) or `edition=` (library).
Both give the same answers: they share one answer path. Enterprise adds checks around it and never removes
anything from an answer. Owner's decision, 2026-12-06.

| | Standard (default) | Enterprise |
|---|---|---|
| Who it is for | A team that wants the most accurate answers at the lowest cost | A company that must review, audit and govern what the system said |
| Answer path | Router, search, table agent, answerer | The same |
| Review | None | Every sentence is reviewed against its cited evidence by a model; a doubtful one keeps its text and is marked "[flag N]", with the reason listed under the answer and in the trace. Code figure-check notes go to the trace only |
| Deletes sentences | Never | Never |
| Audit log | No | One line per answer, hash-chained so any edit or removal shows (`ojrag audit --verify`) |
| Run trace with schema checks | Yes: a trace file per answer, a schema check on every model output, `ojrag trace <id>` | The same |
| Business-unit data domains and access rules | No | Yes: a domains file; each question sees only the files the asking user may read (docs/GOVERNANCE.md) |
| Connectors (database, SharePoint) | Yes, both editions (docs/CONNECTORS.md) | Yes, and SharePoint file permissions are enforced with governance |
| Local or open model | No | Planned for this edition |
| Model calls per question | 3 or 4 | One more (the review) |
| Measured cost per question | $0.038 (fresh proof 2); $0.049 on the development questions | $0.062 on the development questions (run editions-1) |

## Why two editions

Fresh proof 2 measured three ways of answering the same 32 unseen questions. The slim answer path (now
standard) got 32 of 32. The same path with a comparer and a checker that could delete sentences got 31 of 32:
its checker deleted a right answer, for the third time across all runs. The checker's useful part is review:
across the runs it caught a wrong cell, a claim about two files when the evidence covered one, and a remark
put in the wrong sender's mouth. So the enterprise edition keeps the review and drops the deleting: it adds
checks without taking anything out of the answer, so it should be as accurate as standard. That claim is
tested before it is published (below).

## How the enterprise review shows

```
Pellham-Voss quoted the lock nut BW-1005 at nine cents each, net [e2]. Quorrin lists it at 0.085 [e17]. [flag 1]

Review flags (the cited files may not fully support these sentences):
  [flag 1] the sheet does not say whether 0.085 is per item or per pack
```

The flag text above is an illustration of the format, not a recorded answer.

## Proof status

| Claim | Status |
|---|---|
| Standard is the most accurate path measured | Fresh proof 2: 32 of 32, 0 invented numbers (METRICS.md) |
| Enterprise is as accurate as standard | Development questions (42): enterprise 42 of 42, 0 invented, 10 of 10 absent, the same as standard (run editions-1, $2.61). Not yet measured on a fresh set |
| Enterprise never deletes a sentence | Free test passes; on all 42 saved answers, every sentence the answerer wrote is in the answer shown |
| Its flags are useful | Measured before the change below: 17 flags in 15 answers. 3 from the model review, all real citation points (a sentence citing the wrong evidence item, a name taken from a header, a claim about three contracts citing one); 14 from the code figure check, all false alarms (dates written differently, figures quoted from the question, units). Since then (eval/TRACE-AUDIT-CHECK.md): only the model review's flags appear in the answer; replayed on the same 42 answers, the flags drop from 17 to the 3 real ones and the answer text is unchanged |

## Choosing

```bash
ojrag ask --corpus <folder> "<question>"
```

Standard (the default).

```bash
ojrag ask --corpus <folder> --edition enterprise "<question>"
```

Enterprise: the same answer, plus review flags.

```python
from ojrag.agents import Corpus, ask
result = ask(Corpus("/path/to/files"), "<question>", edition="enterprise")
result["answer"]["review_flags"]   # [{"flag": 1, "sentence_index": 3, "reasons": ["..."]}]
```
