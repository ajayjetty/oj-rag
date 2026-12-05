"""Builds the OJ RAG test corpus from files already on disk. No download.

Run: python3 corpus/make_corpus.py <reader_examples_dir> <retail_lines_csv>

Sources (see corpus/SOURCES.md for licences):
  - Reader example files (MIT, OpenJetty, every company and figure made up): copied unchanged.
  - UCI Online Retail II (CC BY 4.0, Chen 2012): the rows dated 2009-12-01 only, plus a summary
    workbook computed from those rows by this script.
  - Emails and Word policies: written for this corpus, made up, MIT.
"""
import csv, datetime, os, shutil, sys
from collections import defaultdict
from decimal import Decimal

import docx
import openpyxl
from openpyxl.styles import Font

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "sources")

# Each folder stands for one place a company keeps information.
READER_FILES = {
    "supplier-portal": ["1-price-list-brindlewick.pdf", "3-price-survey.pdf",
                        "4-price-list-brindlewick-november.pdf", "6-half-scanned-price-list.pdf"],
    "scans": ["5-scanned-price-list.pdf"],
    "purchasing-share": ["2-stock-export-quorrin.xlsx", "7-quote-merged-headers.xlsx", "8-price-update.csv"],
}
READER_CONTRACTS = ["msa-001.txt", "msa-002.txt", "msa-003.txt"]


def copy_reader(examples):
    for folder, names in READER_FILES.items():
        os.makedirs(os.path.join(OUT, folder), exist_ok=True)
        for n in names:
            shutil.copy2(os.path.join(examples, "files", n), os.path.join(OUT, folder, n))
    os.makedirs(os.path.join(OUT, "legal"), exist_ok=True)
    for n in READER_CONTRACTS:
        shutil.copy2(os.path.join(examples, "contracts", n), os.path.join(OUT, "legal", n))
    os.makedirs(os.path.join(OUT, "accounts"), exist_ok=True)
    shutil.copy2(os.path.join(examples, "collections", "register.csv"),
                 os.path.join(OUT, "accounts", "register.csv"))


EMAILS = {
    "2026-10-20-brindlewick-coupling-quote.eml": """From: Sales Desk <sales@brindlewick.example>
To: Purchasing <purchasing@buyer.example>
Date: Tue, 20 Oct 2026 09:14:00 +0000
Subject: RE: BW-2003 compression coupling, your quote request
Content-Type: text/plain; charset=utf-8

Hello,

Following your request: the compression coupling 22 mm (BW-2003) is now $5.60 each, net,
in packs of 10. Lead time is 2 weeks from order. This price holds until 30 November 2026.

Regards,
Sales Desk, Brindlewick Supply (made-up company)

> On 19 Oct 2026, Purchasing wrote:
> Your October list says "Call for quote" for BW-2003. Can you quote us please?
""",
    "2026-10-27-pellham-voss-gate-valve.eml": """From: Quotes <quotes@pellham-voss.example>
To: Purchasing <purchasing@buyer.example>
Date: Tue, 27 Oct 2026 15:02:00 +0000
Subject: Gate valve PV-702 price
Content-Type: text/plain; charset=utf-8

Hi,

The gate valve 28 mm, code PV-702, that was "on request" in our 20 October quotation:
we can do twenty-four dollars each, net, in packs of 2, delivery in 4 weeks.

Best,
Quotes team, Pellham-Voss Fittings (made-up company)
--
Pellham-Voss Fittings | This email and any attachments are confidential.
""",
    "2026-11-03-internal-msa-002-renewal.eml": """From: Legal Desk <legal@buyer.example>
To: Purchasing <purchasing@buyer.example>
Date: Tue, 3 Nov 2026 11:30:00 +0000
Subject: Fwd: Thornbury renewal, please diarise
Content-Type: text/plain; charset=utf-8

Purchasing,

Please put the Thornbury supply contract in the diary. We want the option to leave at the
first renewal, so our notice must reach them in time. The contract itself has the notice period.
Owner on our side: the Head of Purchasing.

Legal Desk (made-up company)

---------- Forwarded message ----------
From: Accounts <accounts@thornbury.example>
Date: Mon, 2 Nov 2026
Subject: Thornbury renewal

Dear customer, a reminder that your supply contract renews automatically. Thornbury Made-up Parts Inc.
""",
    "2026-11-12-quorrin-price-correction.eml": """From: Quorrin Hardware <orders@quorrin.example>
To: Purchasing <purchasing@buyer.example>
Date: Thu, 12 Nov 2026 08:05:00 +0000
Subject: Correction to our 15 October export
Content-Type: text/plain; charset=utf-8

Good morning,

Two corrections to the stock export we sent on 15 October:
- The anchor bolt M12 x 110 (QH-0104) is still under review. We do not have a price for it yet.
- The rivet gun (QH-0301) figure of $1,204.50 is for a case of 60 guns, as the note says, not for one.

Thank you,
Orders, Quorrin Hardware (made-up company)
""",
}


POLICY_V1 = [
    ("h", "Supplier Onboarding Policy"),
    ("p", "Version 1.0. Effective 1 March 2026. Owner: Head of Purchasing. Made-up company, for testing."),
    ("h2", "1. Scope"),
    ("p", "This policy applies to every new supplier with expected annual spend above $10,000."),
    ("h2", "2. Payment terms"),
    ("p", "Standard payment terms are net 30 days. Terms longer than 30 days need approval from the Finance Director."),
    ("h2", "3. Insurance"),
    ("p", "Suppliers must hold public liability insurance of at least $1,000,000."),
    ("h2", "4. Price increases"),
    ("p", "Contracts may allow annual price increases of up to 3%."),
    ("h2", "5. Approval limits"),
    ("table", [["Annual spend", "Approver"],
               ["Up to $50,000", "Purchasing Manager"],
               ["$50,001 to $250,000", "Head of Purchasing"],
               ["Above $250,000", "Finance Director"]]),
    ("h2", "6. Review"),
    ("p", "Every supplier is reviewed once a year."),
]

POLICY_V2 = [
    ("h", "Supplier Onboarding Policy"),
    ("p", "Version 2.0. Effective 1 September 2026. Owner: Head of Purchasing. Made-up company, for testing."),
    ("h2", "1. Scope"),
    ("p", "This policy applies to every new supplier with expected annual spend above $25,000."),
    ("h2", "2. Payment terms"),
    ("p", "Standard payment terms are net 45 days. Terms longer than 60 days need approval from the Finance Director."),
    ("h2", "3. Insurance"),
    ("p", "Suppliers must hold public liability insurance of at least $2,000,000 and cyber insurance of at least $500,000."),
    ("h2", "4. Price increases"),
    ("p", "Contracts may allow annual price increases of up to 3%."),
    ("h2", "5. Approval limits"),
    ("table", [["Annual spend", "Approver"],
               ["Up to $50,000", "Purchasing Manager"],
               ["$50,001 to $300,000", "Head of Purchasing"],
               ["Above $300,000", "Finance Director"]]),
    ("h2", "6. Sanctions screening"),
    ("p", "Every new supplier is screened against sanctions lists before the first order."),
]


def write_docx(path, blocks):
    d = docx.Document()
    for kind, val in blocks:
        if kind == "h":
            d.add_heading(val, level=1)
        elif kind == "h2":
            d.add_heading(val, level=2)
        elif kind == "p":
            d.add_paragraph(val)
        elif kind == "table":
            t = d.add_table(rows=len(val), cols=len(val[0]))
            for i, row in enumerate(val):
                for j, cell in enumerate(row):
                    t.cell(i, j).text = cell
    d.core_properties.created = datetime.datetime(2026, 12, 5)
    d.save(path)


def retail(src):
    """Rows dated 2009-12-01 from UCI Online Retail II, and a summary workbook made from them."""
    folder = os.path.join(OUT, "erp")
    os.makedirs(folder, exist_ok=True)
    rows = []
    with open(src, newline="") as f:
        for r in csv.DictReader(f):
            if r["InvoiceDate"].startswith("2009-12-01"):
                rows.append(r)
            elif rows:
                break
    cols = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
    with open(os.path.join(folder, "online-retail-2009-12-01.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] for c in cols])

    agg = defaultdict(lambda: {"inv": set(), "lines": 0, "sales": Decimal(0), "returns": Decimal(0)})
    for r in rows:
        a = agg[r["Country"]]
        a["inv"].add(r["Invoice"])
        a["lines"] += 1
        v = Decimal(r["Quantity"]) * Decimal(r["Price"])
        if r["Invoice"].startswith("C"):
            a["returns"] += v
        else:
            a["sales"] += v

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "By country"
    ws["A1"] = "Daily sales summary, 1 December 2009 (computed from UCI Online Retail II, CC BY 4.0)"
    ws.merge_cells("A1:F1")
    ws["A1"].font = Font(bold=True)
    ws["A2"], ws["B2"], ws["D2"] = "Country", "Activity", "Value (GBP)"
    ws.merge_cells("A2:A3"); ws.merge_cells("B2:C2"); ws.merge_cells("D2:F2")
    for c, v in zip("BCDEF", ["Invoices", "Lines", "Sales", "Returns", "Net"]):
        ws[f"{c}3"] = v
    r = 4
    order = sorted(agg, key=lambda k: (-agg[k]["sales"], k))
    for country in order:
        a = agg[country]
        ws.append([country, len(a["inv"]), a["lines"], float(a["sales"]), float(a["returns"]),
                   float(a["sales"] + a["returns"])])
        r += 1
    ws.cell(r, 1, "Total")
    ws.cell(r, 2, sum(len(a["inv"]) for a in agg.values()))
    ws.cell(r, 3, sum(a["lines"] for a in agg.values()))
    for col, key in ((4, "sales"), (5, "returns")):
        ws.cell(r, col, float(sum(a[key] for a in agg.values())))
    ws.cell(r, 6, float(sum(a["sales"] + a["returns"] for a in agg.values())))
    ws.cell(r + 2, 1, "Returns are invoices whose number starts with C. Net = Sales + Returns.")
    ws2 = wb.create_sheet("Notes")
    ws2["A1"] = "Source: Chen, D. (2012). Online Retail II. UCI Machine Learning Repository, doi:10.24432/C5CG6D. CC BY 4.0."
    os.makedirs(os.path.join(OUT, "finance"), exist_ok=True)
    wb.save(os.path.join(OUT, "finance", "daily-sales-2009-12-01.xlsx"))
    return len(rows)


def main():
    examples, retail_csv = sys.argv[1], sys.argv[2]
    copy_reader(examples)
    os.makedirs(os.path.join(OUT, "email"), exist_ok=True)
    for name, body in EMAILS.items():
        with open(os.path.join(OUT, "email", name), "w") as f:
            f.write(body)
    os.makedirs(os.path.join(OUT, "policies"), exist_ok=True)
    write_docx(os.path.join(OUT, "policies", "supplier-onboarding-policy-v1.docx"), POLICY_V1)
    write_docx(os.path.join(OUT, "policies", "supplier-onboarding-policy-v2.docx"), POLICY_V2)
    n = retail(retail_csv)
    print(f"retail rows: {n}")
    for root, _, files in sorted(os.walk(OUT)):
        for fn in sorted(files):
            p = os.path.join(root, fn)
            print(os.path.relpath(p, OUT), os.path.getsize(p))


if __name__ == "__main__":
    main()
