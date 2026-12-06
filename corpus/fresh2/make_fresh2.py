"""Builds FRESH-SET-2's corpus, written after the code freeze at tag freeze-fresh-2. No download.

Run: python3 corpus/fresh2/make_fresh2.py <retail_lines_csv>

A third setting (a freight company's fleet files), different from the first corpus (hardware suppliers) and
fresh-set-1 (IT vendors). Every company, person and figure is made up for this test, except
erp/online-retail-2010-06-15.csv: the rows dated 2010-06-15 from UCI Online Retail II (CC BY 4.0, Chen 2012).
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
    for lines in pages:
        y = 800
        for i, line in enumerate(lines):
            c.setFont("Helvetica-Bold" if i == 0 else "Helvetica", 13 if i == 0 else 10)
            c.drawString(60, y, line)
            y -= 20 if i == 0 else 15
        c.showPage()
    c.save()


def scan_pdf(path, lines):
    img = Image.new("L", (1240, 500), 255)
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        d.text((60, 60 + i * 40), line, fill=0)
    c = canvas.Canvas(path, pagesize=A4)
    c.drawImage(ImageReader(img), 40, 480, width=515, height=208)
    c.showPage()
    c.save()


LEASE = [
    ["VEHICLE LEASE AGREEMENT  Ref. VLA-0226",
     "Between Made-up Freight Co (\"Lessee\") and Harlow Fleet Leasing Ltd (\"Lessor\"), both made up.",
     "Signed 20 January 2026.",
     "",
     "1. Vehicles. 12 panel vans, fleet numbers V01 to V12.",
     "2. Term. 36 months from 1 February 2026.",
     "3. Rent. GBP 640 per van per month, payable monthly in advance.",
     "4. Mileage. Allowance of 25,000 miles per van per year. Miles above the allowance are charged",
     "   at 9p per mile.",
     "Vehicle lease agreement VLA-0226, page 1 of 2"],
    ["VEHICLE LEASE AGREEMENT  Ref. VLA-0226 (continued)",
     "5. Maintenance. Servicing and repairs are included in the rent. Tyres are excluded.",
     "6. Early termination. The Lessee may end the lease early by paying 50% of the remaining rentals.",
     "7. Insurance. The Lessee insures the vans.",
     "Vehicle lease agreement VLA-0226, page 2 of 2"],
]

VARIATION = [
    ["VARIATION No. 1 to Vehicle Lease Agreement VLA-0226",
     "Between Made-up Freight Co and Harlow Fleet Leasing Ltd (both made up). Effective 1 August 2026.",
     "",
     "A. Clause 1 now reads: 15 panel vans, fleet numbers V01 to V15.",
     "B. Clause 3 now reads: GBP 640 per van per month for V01 to V12, and GBP 655 per van per month",
     "   for V13 to V15.",
     "C. Clause 5 now reads: Servicing, repairs and tyres are included in the rent.",
     "All other terms of VLA-0226 are unchanged.",
     "Variation No. 1, page 1 of 1"],
]

SCAN = ["Northway Fuels (made up)  Price notice",
        "Diesel: GBP 1.42 per litre from 1 September 2026",
        "Account: Made-up Freight Co"]

EMAILS = {
    "2026-08-05-harlow-excess-mileage.eml": """From: Accounts <accounts@harlowfleet.example>
To: Fleet Manager <fleet@freightco.example>
Date: Wed, 5 Aug 2026 10:20:00 +0000
Subject: Excess mileage charge, van V03
Content-Type: text/plain; charset=utf-8

Hello,

Van V03 has gone 1,240 miles over its mileage allowance for the first lease year to date. At 9p per mile
under clause 4, the charge is GBP 111.60. It will be added to the September invoice.

Accounts, Harlow Fleet Leasing (made-up company)
""",
    "2026-08-28-insurer-renewal.eml": """From: Renewals <renewals@castlemere-insurance.example>
To: Finance <finance@freightco.example>
Date: Fri, 28 Aug 2026 16:45:00 +0000
Subject: Fleet insurance renewal from 1 October 2026
Content-Type: text/plain; charset=utf-8

Dear customer,

Your fleet policy renews on 1 October 2026. The renewal premium is four thousand two hundred pounds
for the year, with an excess of five hundred pounds per claim.

Renewals team, Castlemere Insurance (made-up company)
""",
    "2026-08-17-fwd-v05-damage.eml": """From: Fleet Manager <fleet@freightco.example>
To: Finance <finance@freightco.example>
Date: Mon, 17 Aug 2026 09:05:00 +0000
Subject: Fwd: Van V05 damage
Content-Type: text/plain; charset=utf-8

Finance, see below. No repair quote yet; I will send it when the garage replies.

Fleet Manager (made-up company)

---------- Forwarded message ----------
From: Driver Supervisor <depot@freightco.example>
Date: Fri, 14 Aug 2026
Subject: Van V05 damage

Van V05 was damaged in the depot yard on 14 August 2026 (rear door and bumper). It is off the road.
""",
}


def handbook(version, effective, speed, phone, fuel_limit, meals, overnight):
    return [
        ("h", "Driver Handbook"),
        ("p", f"Version {version}. Effective {effective}. Owner: Fleet Manager. Made-up company, for testing."),
        ("h2", "1. Speed"),
        ("p", f"On motorways, vans must not exceed {speed} mph."),
        ("h2", "2. Driving hours"),
        ("p", "No driver may drive more than 9 hours in a day, with a break of 45 minutes after 4.5 hours."),
        ("h2", "3. Phones"),
        ("p", phone),
        ("h2", "4. Fuel cards"),
        ("p", f"Each fuel card purchase must not exceed GBP {fuel_limit}."),
        ("h2", "5. Expense limits"),
        ("table", [["Expense", "Limit per day"], ["Meals", f"GBP {meals}"], ["Overnight stay", f"GBP {overnight}"]]),
    ]


HANDBOOK_V1 = handbook("1.0", "1 March 2026", 60, "Hands-free phone calls are allowed while driving.", 150, 12, 60)
HANDBOOK_V2 = handbook("2.0", "1 September 2026", 56, "No phone use of any kind is allowed while driving.", 120, 15, 70)

MINUTES = """OPERATIONS REVIEW: MINUTES
Date: 10 September 2026
Company: Made-up Freight Co (made up, for testing)
Present: Operations Director (chair), Fleet Manager, Finance Lead

Decisions:
1. Replace the 3 oldest vans in Q1 2027.
2. Adopt telematics on every van from 1 November 2026, at GBP 18 per van per month.

Actions:
1. Fleet Manager: get the repair quote for van V05 by 24 September 2026.
2. Finance Lead: check the September lease invoice includes the V03 excess mileage charge.
"""

COSTS = [  # cost type, H1 budget, H1 actual, notes
    ("VEHICLES",),
    ("Lease", 46080, 46080, ""),
    ("Fuel", 31000, 33415, "Price rise in May"),
    ("Maintenance", 4000, 2950, ""),
    ("Vehicles subtotal", 81080, 82445, ""),
    ("PEOPLE",),
    ("Driver overtime", 12000, 14260, "Peak season"),
    ("Training", 3000, "pending", "Invoice not received"),
    ("People subtotal", 15000, None, ""),
]

MILES = [("V01", 11840), ("V02", 10920), ("V03", 13790), ("V04", 9875), ("V05", 8630), ("V06", 12410),
         ("V07", 11205), ("V08", 10060), ("V09", 12985), ("V10", 9410), ("V11", 10735), ("V12", 11590)]

FUEL = [
    ["Date", "Card", "Van", "Litres", "Amount (GBP)", "Type"],
    ["2026-07-02", "FC-11", "V01", "72.5", "104.40", "Purchase"],
    ["2026-07-03", "FC-12", "V07", "80.0", "115.20", "Purchase"],
    ["2026-07-08", "FC-13", "V03", "91.25", "131.40", "Purchase"],
    ["2026-07-09", "FC-12", "V07", "", "-15.20", "Refund"],
    ["2026-07-15", "FC-14", "V09", "68.0", "97.92", "Purchase"],
    ["2026-07-21", "FC-11", "V01", "75.0", "108.00", "Purchase"],
    ["2026-07-28", "FC-15", "V12", "70.0", "pending", "Purchase"],
    ["2026-08-04", "FC-13", "V03", "88.0", "126.72", "Purchase"],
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
    d.core_properties.created = datetime.datetime(2026, 12, 6)
    d.save(path)


def costs_xlsx(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Costs"
    ws["A1"] = "Fleet costs 2026, first half (made up, for testing)"
    ws["A1"].font = Font(bold=True)
    ws.merge_cells("A1:D1")
    ws["A3"], ws["B3"], ws["D3"] = "Cost type", "H1 2026", "Notes"
    ws.merge_cells("A3:A4"); ws.merge_cells("B3:C3"); ws.merge_cells("D3:D4")
    ws["B4"], ws["C4"] = "Budget", "Actual"
    for row in COSTS:
        ws.append(list(row))
    m = wb.create_sheet("Mileage")
    m["A1"] = "Miles driven per van, January to June 2026"
    m.append([])
    m.append(["Van", "Miles H1 2026"])
    for row in MILES:
        m.append(list(row))
    n = wb.create_sheet("Notes")
    n["A1"] = "All money figures are in GBP."
    wb.save(path)


def retail(src, folder):
    rows = []
    with open(src, newline="") as f:
        for r in csv.DictReader(f):
            if r["InvoiceDate"].startswith("2010-06-15"):
                rows.append(r)
            elif rows:
                break
    cols = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
    with open(os.path.join(folder, "online-retail-2010-06-15.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r[c] for c in cols])
    return len(rows)


def main():
    for f in ["contracts", "scans", "finance", "email", "policies", "notes", "erp"]:
        os.makedirs(os.path.join(OUT, f), exist_ok=True)
    pdf(os.path.join(OUT, "contracts", "van-lease-agreement-vla-0226.pdf"), LEASE)
    pdf(os.path.join(OUT, "contracts", "van-lease-variation-1-2026-08.pdf"), VARIATION)
    scan_pdf(os.path.join(OUT, "scans", "northway-fuel-price-notice.pdf"), SCAN)
    costs_xlsx(os.path.join(OUT, "finance", "fleet-costs-2026.xlsx"))
    with open(os.path.join(OUT, "finance", "fuel-card-transactions.csv"), "w", newline="") as f:
        csv.writer(f).writerows(FUEL)
    for name, body in EMAILS.items():
        with open(os.path.join(OUT, "email", name), "w") as f:
            f.write(body)
    write_docx(os.path.join(OUT, "policies", "driver-handbook-v1.docx"), HANDBOOK_V1)
    write_docx(os.path.join(OUT, "policies", "driver-handbook-v2.docx"), HANDBOOK_V2)
    with open(os.path.join(OUT, "notes", "2026-09-10-operations-review.txt"), "w") as f:
        f.write(MINUTES)
    print("retail rows", retail(sys.argv[1], os.path.join(OUT, "erp")))
    for root, _, files in sorted(os.walk(OUT)):
        for fn in sorted(files):
            p = os.path.join(root, fn)
            print(os.path.relpath(p, OUT), os.path.getsize(p))


if __name__ == "__main__":
    main()
