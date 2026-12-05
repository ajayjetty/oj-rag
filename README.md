# OJ RAG

Multi-agent retrieval over messy company files: PDFs, scans, Word, spreadsheets with merged headers,
CSVs and emails, spread across many places. Tables are answered by querying them; every answer cites
its file and page or cell; when the files do not hold the answer, it says "not on file".

Status: design and test set only (0.1.0). Nothing is measured yet. See [STATUS.md](STATUS.md).

- [ARCHITECTURE.md](ARCHITECTURE.md): how it works
- [docs/DESIGN-CHOICES.md](docs/DESIGN-CHOICES.md): why, in plain words
- [corpus/SOURCES.md](corpus/SOURCES.md): the test files and their licences
- [eval/README.md](eval/README.md): the 42 questions and how they are scored
- [METRICS.md](METRICS.md): results (empty until a run)

Private repository until the owner says publish. Contact: hello@openjetty.ai
