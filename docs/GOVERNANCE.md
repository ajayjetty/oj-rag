# Governance: who can see what

Enterprise edition. Each business unit owns a data domain: its folders, its owner, and the groups allowed to
read it. For every question, OJ RAG builds its view of the files from what the asking user may read, and
nothing else. A hidden file never reaches search, the table store, the comparison step or the model.

## The domains file

The company keeps one JSON file and reviews changes to it like any access policy. Example for the test corpus:
[corpus/domains-example.json](../corpus/domains-example.json).

```json
{
  "unassigned": "hidden",
  "domains": [
    {"name": "finance", "owner": "Finance Director", "paths": ["accounts/", "finance/"], "readers": ["finance"]},
    {"name": "legal", "owner": "Legal Desk", "paths": ["legal/"], "readers": ["legal", "purchasing"]}
  ],
  "users": {"pat": ["purchasing"], "fin": ["finance"]}
}
```

| Rule | How it works |
|---|---|
| Which domain a file is in | The domain whose path matches the file most specifically |
| Who can read it | Users in at least one of that domain's reader groups |
| Files in no domain | Hidden, unless `"unassigned": "everyone"` |
| A user in several groups | Sees every domain any of their groups may read; each file still follows its own domain's rule |
| A user with no readable files | "Not answered: no files you may read"; no model is called |

## Using it

```bash
ojrag domains --corpus <folder> --domains domains.json --user pat
```

Lists every file, its domain, its reader groups, and whether `pat` can read it.

```bash
ojrag ask --corpus <folder> --edition enterprise --domains domains.json --user pat "<question>"
```

Answers from `pat`'s files only. The standard edition refuses `--domains`.

## What is recorded

- **Trace:** a "governance" step with the user, their groups, the domains they may read, and how many files
  were visible and hidden. Hidden file names are never written.
- **Audit log:** the same groups, domains and counts on the answer's line (docs/TRACE.md).

## Limits, stated plainly

- **OJ RAG does not log people in.** The user name comes from the calling application or `--user` (default: the
  login name of whoever runs the command). The application in front of OJ RAG must authenticate people and
  pass the right name. Anyone who can run the command directly can claim any name.
- **Retention:** OJ RAG deletes nothing. Traces and the audit log stay until the company removes them;
  retention rules belong to the company's own systems.
- **Per-file permissions from a source system** (for example SharePoint) are not read yet; the SharePoint
  connector is planned to supply them in this same form.

## Proof

Free tests (`tests/test_free.py`, class `Governance`) on the test corpus with three units: a purchasing user
never sees, searches or queries finance files (the finance table does not exist for them); a user in two groups
sees both; unassigned files are hidden by default; a user with no groups gets no answer and no model call; the
trace and audit line record user, domains and hidden count without hidden file names; the standard edition
refuses `--domains`; without a domains file nothing changes.
