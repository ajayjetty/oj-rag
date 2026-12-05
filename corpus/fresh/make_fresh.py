"""Builds the FRESH test corpus, written after the code freeze (tag freeze-fresh-1). No download.

Run: python3 corpus/fresh/make_fresh.py <retail_lines_csv>

Every company, person and figure below is made up for this test, except erp/online-retail-2011-03-01.csv,
which is the rows dated 2011-03-01 from UCI Online Retail II (CC BY 4.0, Chen 2012). The system was never
run on any of these files before the fresh run.
"""
import csv
import datetime
import os
import sys

import docx
import openpyxl
from openpyxl.styles import Font
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources")


def pdf(path, pages):
    c = canvas.Canvas(path, pagesize=A4)
    c.setTitle(os.path.basename(path))
    c.setAuthor("made up for testing")
    c.setCreator("OJ RAG fresh corpus")
    for lines in pages:
        y = 800
        for i, line in enumerate(lines):
            c.setFont("Helvetica-Bold" if i == 0 else "Helvetica", 13 if i == 0 else 10)
            c.drawString(60, y, line)
            y -= 20 if i == 0 else 15
        c.showPage()
    c.save()


def scan_pdf(path, lines):
    """A page that is only a picture of text: readable to a person, no text layer."""
    img = Image.new("L", (1240, 600), 255)
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        d.text((60, 60 + i * 40), line, fill=0)
    img = img.resize((1240, 600))
    c = canvas.Canvas(path, pagesize=A4)
    c.drawImage(ImageReader(img), 40, 450, width=515, height=250)
    c.showPage()
    c.save()


AGREEMENT = [
    ["HOSTING SERVICES AGREEMENT  Ref. HSA-2026-01",
     "Between Made-up Retail Group (\"Customer\") and Nimbusline Hosting Ltd (\"Provider\"), both made up.",
     "Effective 15 January 2026.",
     "",
     "1. Term. From 15 January 2026 to 14 January 2028.",
     "2. Fees. The Customer pays a monthly fee of $4,800 for up to 40 virtual servers.",
     "   Each server above 40 is charged at $95 per server per month.",
     "3. Service level. The Provider targets 99.9% uptime in each calendar month.",
     "4. Service credits. For each full 0.1% of uptime below the target in a month, the Customer",
     "   receives a credit of 5% of that month's fee, up to 25% in any month.",
     "Hosting services agreement HSA-2026-01, page 1 of 2"],
    ["HOSTING SERVICES AGREEMENT  Ref. HSA-2026-01 (continued)",
     "5. Support. The Provider responds to priority 1 incidents within 4 hours.",
     "6. Data location. Customer data is held in United Kingdom data centres only.",
     "7. Termination. After the first 12 months, either party may end this agreement on",
     "   ninety (90) days' written notice.",
     "8. Liability. Each party's total liability is capped at 12 months of fees.",
     "Hosting services agreement HSA-2026-01, page 2 of 2"],
]

AMENDMENT = [
    ["AMENDMENT No. 1 to Hosting Services Agreement HSA-2026-01",
     "Between Made-up Retail Group and Nimbusline Hosting Ltd (both made up). Effective 1 July 2026.",
     "",
     "The parties agree to change the agreement as follows:",
     "A. Clause 2 (Fees) now reads: the Customer pays a monthly fee of $5,200 for up to 50 virtual",
     "   servers. Each server above 50 is charged at $90 per server per month.",
     "B. Clause 5 (Support) now reads: the Provider responds to priority 1 incidents within 2 hours.",
     "C. Clause 6 (Data location) now reads: Customer data is held in United Kingdom and Ireland",
     "   data centres.",
     "All other terms of HSA-2026-01 are unchanged.",
     "Amendment No. 1, page 1 of 1"],
]

SCAN = ["Quillfeather Networks (made up)  Quote Q-7781",
        "SD-WAN managed service for 12 sites",
        "Price: $1,150 per site per month, 36 month term",
        "Valid until 31 March 2026"]

EMAILS = {
    "2026-06-02-nimbusline-uptime-credit.eml": """From: IT Operations <itops@retailgroup.example>
To: Accounts <accounts@nimbusline.example>
Date: Tue, 2 Jun 2026 09:40:00 +0000
Subject: RE: May service report, service credit claim
Content-Type: text/plain; charset=utf-8

Hello,

Your May service report shows uptime of 99.62% for May 2026, below the 99.9% target. Under clause 4
of HSA-2026-01 we claim the service credit for May.

IT Operations, Made-up Retail Group

> On 1 Jun 2026, Accounts at Nimbusline wrote:
> We confirm May 2026 uptime was 99.62%. A credit of 10% of the May fee will be applied
> to the July 2026 invoice.
""",
    "2026-08-20-brackenford-renewal.eml": """From: Renewals <renewals@brackenford.example>
To: IT Manager <itmanager@retailgroup.example>
Date: Thu, 20 Aug 2026 14:05:00 +0000
Subject: Your 2026-27 licence renewal
Content-Type: text/plain; charset=utf-8

Dear IT Manager,

Your licence renewal for the year from 1 October 2026 will be three hundred and twenty dollars
per user per year, for forty users. Your invoice will follow once you confirm the user count.

Kind regards,
Renewals, Brackenford Software (made-up company)
--
Brackenford Software | Please do not reply to this address.
""",
    "2026-09-14-fwd-quillfeather-dispute.eml": """From: Finance Lead <finance@retailgroup.example>
To: IT Manager <itmanager@retailgroup.example>
Date: Mon, 14 Sep 2026 10:12:00 +0000
Subject: Fwd: Invoice QF-0326
Content-Type: text/plain; charset=utf-8

Invoice QF-0326 for 13,800.00 stays disputed. It bills 12 sites, but only 11 sites are live.
Quillfeather say they will reissue it; they have not said for how much.

Finance Lead (made-up company)

---------- Forwarded message ----------
From: Billing <billing@quillfeather.example>
Date: Fri, 11 Sep 2026
Subject: Invoice QF-0326

We accept that 11 sites are live and will reissue invoice QF-0326. Quillfeather Networks (made up).
""",
}

STANDARD = [
    ("h", "IT Procurement Standard"),
    ("p", "Version 3.1. Effective 1 March 2026. Owner: Chief Information Officer. Made-up company, for testing."),
    ("h2", "1. Scope"),
    ("p", "This standard applies to every purchase of IT goods and services."),
    ("h2", "2. Approval thresholds"),
    ("table", [["Purchase value", "Approver"],
               ["Up to £10,000", "IT Manager"],
               ["£10,001 to £50,000", "Chief Information Officer"],
               ["Above £50,000", "Chief Financial Officer and Chief Information Officer"]]),
    ("h2", "3. Hosting"),
    ("p", "Hosted services must keep data in United Kingdom or European Union data centres."),
    ("h2", "4. Service credits"),
    ("p", "Service credits must be claimed within 30 days of the end of the month they relate to."),
    ("h2", "5. Contract length"),
    ("p", "Contracts longer than 36 months need review by Legal before signature."),
]

MINUTES = """IT STEERING GROUP: MINUTES
Meeting of 5 October 2026. Made-up Retail Group (made up, for testing).
Attendees: Chief Information Officer (chair), IT Manager, Finance Lead.

Decisions
1. Move the helpdesk to Ashgrove Support's premium tier from 1 January 2027, at £2,600 per month.
2. Do not renew Quillfeather Networks when the current term ends.

Actions
1. Finance Lead to chase the reissued Quillfeather invoice by 19 October 2026.
2. IT Manager to confirm the Brackenford user count by 30 October 2026.
"""

INVOICES = [
    ["Invoice No", "Vendor", "Period", "Amount (USD)", "Status", "Paid on"],
    ["NH-0126", "Nimbusline Hosting", "2026-01", "4,800.00", "Paid", "2026-02-10"],
    ["NH-0226", "Nimbusline Hosting", "2026-02", "4,990.00", "Paid", "2026-03-09"],
    ["NH-0326", "Nimbusline Hosting", "2026-03", "4,800.00", "Paid", "2026-04-08"],
    ["QF-0326", "Quillfeather Networks", "2026-03", "13,800.00", "Disputed", ""],
    ["AS-0426", "Ashgrove Support Ltd", "2026-04", "2,250.00", "Paid", "2026-05-02"],
    ["NH-0726", "Nimbusline Hosting", "2026-07", "5,200.00", "Unpaid", ""],
    ["NH-0826", "Nimbusline Hosting", "2026-08", "5,380.00", "Unpaid", ""],
    ["BS-0826", "Brackenford Software", "2026-08", "TBC", "Unpaid", ""],
]

SPEND = [  # line, Q1 budget, Q1 actual, Q2 budget, Q2 actual, notes
    ("INFRASTRUCTURE",),
    ("Hosting", 15000, 14400, 15600, 15600, ""),
    ("Network", 9000, 9450, 9000, "n/a", "Invoice disputed"),
    ("Infrastructure subtotal", 24000, 23850, 24600, None, ""),
    ("SUPPORT",),
    ("Helpdesk", 6000, 6000, 6000, 6750, "Extra on-site days in June"),
    ("Licences", 12000, 11200, 4000, 4000, ""),
    ("Support subtotal", 18000, 17200, 10000, 10750, ""),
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
        else:
            t = d.add_table(rows=len(val), cols=len(val[0]))
            for i, row in enumerate(val):
                for j, cell in enumerate(row):
                    t.cell(i, j).text = cell
    d.core_properties.created = datetime.datetime(2026, 12, 5)
    d.save(path)


def spend_xlsx(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Spend"
    ws["A1"] = "IT spend 2026, budget against actual (made up, for testing)"
    ws["A1"].font = Font(bold=True)
    ws.merge_cells("A1:F1")
    ws["A3"], ws["B3"], ws["D3"], ws["F3"] = "Cost line", "Q1", "Q2", "Notes"
    ws.merge_cells("A3:A4"); ws.merge_cells("B3:C3"); ws.merge_cells("D3:E3"); ws.merge_cells("F3:F4")
    for col, v in zip("BCDE", ["Budget", "Actual", "Budget", "Actual"]):
        ws[f"{col}4"] = v
    for row in SPEND:
        ws.append(list(row))
    ws2 = wb.create_sheet("Notes")
    ws2["A1"] = "All figures are in GBP."
    ws2["A2"] = "Q2 actuals are provisional."
    wb.save(path)


def retail(src, folder):
    rows = []
    with open(src, newline="") as f:
        for r in csv.DictReader(f):
            if r["InvoiceDate"].startswith("2011-03-01"):
                rows.append(r)
            elif rows:
                break
    cols = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
    with open(os.path.join(folder, "online-retail-2011-03-01.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] for c in cols])
    return len(rows)


def main():
    folders = ["contracts", "scans", "finance", "email", "policies", "notes", "erp"]
    for f in folders:
        os.makedirs(os.path.join(OUT, f), exist_ok=True)
    pdf(os.path.join(OUT, "contracts", "nimbusline-hosting-agreement-2026-01.pdf"), AGREEMENT)
    pdf(os.path.join(OUT, "contracts", "nimbusline-amendment-1-2026-07.pdf"), AMENDMENT)
    scan_pdf(os.path.join(OUT, "scans", "quillfeather-quote-q7781.pdf"), SCAN)
    spend_xlsx(os.path.join(OUT, "finance", "it-spend-2026.xlsx"))
    with open(os.path.join(OUT, "finance", "vendor-invoices.csv"), "w", newline="") as f:
        csv.writer(f).writerows(INVOICES)
    for name, body in EMAILS.items():
        with open(os.path.join(OUT, "email", name), "w") as f:
            f.write(body)
    write_docx(os.path.join(OUT, "policies", "it-procurement-standard-v3.1.docx"), STANDARD)
    with open(os.path.join(OUT, "notes", "2026-10-05-it-steering-minutes.txt"), "w") as f:
        f.write(MINUTES)
    n = retail(sys.argv[1], os.path.join(OUT, "erp"))
    print("retail rows", n)
    for root, _, files in sorted(os.walk(OUT)):
        for fn in sorted(files):
            p = os.path.join(root, fn)
            print(os.path.relpath(p, OUT), os.path.getsize(p))


if __name__ == "__main__":
    main()
