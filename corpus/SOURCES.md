# Corpus sources

Nothing was downloaded for this corpus. Every file was already on disk. Rebuild with:
`python3 corpus/make_corpus.py <Reader>/examples <Correlate-Packs-data>/retail_lines.csv`

| Folder (stands for) | Files | Origin | Licence |
|---|---|---|---|
| supplier-portal | 4 PDFs: two monthly price lists, a price survey with a phone quote, a half-scanned list | Reader example files, copied unchanged; every company and figure made up | MIT (OpenJetty Reader) |
| scans | 1 PDF with no text layer | Reader example files | MIT |
| purchasing-share | stock export with section and subtotal rows, quotation with merged two-row headers, price update CSV | Reader example files | MIT |
| legal | 3 contracts in three clause styles | Reader example contracts | MIT |
| accounts | invoice register CSV with blanks and "TBC" | Reader example collections file | MIT |
| email | 4 emails: quoted replies, a forward, a price in words, a signature | written for this corpus, made up | MIT (this repository) |
| policies | supplier policy v1 and v2 as Word files, each with a table | written for this corpus, made up | MIT (this repository) |
| erp | 3,223 order lines dated 2009-12-01 | UCI Online Retail II, rows for that day only | CC BY 4.0. Chen, D. (2012). Online Retail II. UCI Machine Learning Repository, doi:10.24432/C5CG6D. Licence page opened 2026-11-24 (Correlate-Packs/DATA-SOURCES.md) |
| finance | summary workbook by country with merged headers and a total row | computed by make_corpus.py from the erp rows | CC BY 4.0 (derived, same credit) |

The scans are grey bars, not text: a question about them has the known answer "not readable".
The UK payment practices file on disk was not used: its licence page has not been opened.

## Fresh question sets

The two fresh sets have their own corpora, built after the code freezes: `corpus/fresh/` (IT vendors, 11 files)
and `corpus/fresh2/` (a freight company's fleet files, 12 files). Each is made up for testing except one slice
of UCI Online Retail II (CC BY 4.0, Chen 2012): rows dated 2011-03-01 and 2010-06-15. Details:
eval/fresh/README.md and eval/fresh2/README.md.
