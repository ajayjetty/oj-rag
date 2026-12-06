# Governance: business-unit data domains and access rules

Next enterprise layer (owner's plan, 2026-12-06). Free work. Written and committed before any code change.

## What is built

1. **A domains file** (JSON, kept by the company, reviewed like any policy): each business unit's domain has a
   name, an owner, the folders that belong to it, and the groups allowed to read it. A users section maps each
   user to groups. A file belongs to the domain whose folder matches it most specifically. A file in no domain
   is hidden unless the file says unassigned files are open to everyone.
2. **Enforcement before anything is read for a question.** For each question, the corpus is built from the
   files the asking user may read and nothing else: the catalogue the router sees, the search index, the
   table store the table agent queries, and the comparison step. A hidden file cannot be searched, queried,
   quoted or named to the model. A user in two units' groups sees both domains; each file still follows its
   own domain's rule.
3. **Recorded.** The trace has a "governance" step (user, groups, domains readable, how many files visible and
   how many hidden; hidden file names are not written). The audit log line records the user, the domains
   readable and the hidden count.
4. **Enterprise edition only.** `ojrag ask --edition enterprise --domains <file> --user <name>`; asking the
   standard edition with `--domains` is refused with a message. `ojrag domains --corpus <folder> --domains
   <file>` shows which file is in which domain and which groups can read it.
5. **Stated limit:** OJ RAG does not log people in. The user name is given by the calling application or the
   command line; the application in front of OJ RAG must authenticate people. This is written in
   docs/GOVERNANCE.md.

Not in this change: per-file permissions read from a source (the SharePoint connector will supply them in the
same form), retention rules (OJ RAG deletes nothing; retention stays with the company's own systems).

## Pass rule (free checks only; answers for permitted files do not change)

1. All existing tests pass, plus new ones, on the test corpus with a domains file of three units:
   - a purchasing user sees only purchasing files: search never returns, the catalogue never lists, and SQL
     cannot reach a finance table (the table does not exist for that user);
   - a user in two groups sees both domains;
   - a file in no domain is hidden by default and visible when the file says unassigned is open;
   - a user with no groups sees nothing and gets "not answered: no files you may read";
   - the trace's governance step and the audit line record user, domains and hidden count, never hidden
     file names;
   - the standard edition refuses `--domains`.
2. Without a domains file, enterprise answers are exactly as before (dry-run ledger and evidence identical).
