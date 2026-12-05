# OJ RAG

Multi-agent retrieval over messy company files: PDFs, scans, Word, spreadsheets with merged headers,
CSVs and emails, spread across many places. Tables are answered by querying them; every answer cites
its file and page or cell; when the files do not hold the answer, it says "not on file".

Status: 0.2.0. Ingestion, chunking and hybrid search are built; retrieval is measured on 42 questions at $0
(see [METRICS.md](METRICS.md)). The agents that call a model are not built yet. See [STATUS.md](STATUS.md).

Run the free retrieval measurement (Python 3.9+, `pypdf`, `openpyxl`, `python-docx`):

```bash
python3 eval/retrieval.py runs/my-run
```

- [ARCHITECTURE.md](ARCHITECTURE.md): how it works
- [docs/DESIGN-CHOICES.md](docs/DESIGN-CHOICES.md): why, in plain words
- [corpus/SOURCES.md](corpus/SOURCES.md): the test files and their licences
- [eval/README.md](eval/README.md): the 42 questions and how they are scored
- [METRICS.md](METRICS.md): results (empty until a run)

Private repository until the owner says publish. Contact: hello@openjetty.ai
