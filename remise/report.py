"""Write the claim package: an Excel workbook, an adjustment CSV and a plain-language summary."""
from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .engine import Analysis
from .ingest import safe_cell

STATUS_LABEL = {"recoverable": "Recoverable", "review": "Needs evidence", "relieved": "Already relieved",
                "not_eligible": "Not eligible", "expired": "Expired", "no_surtax": "No surtax"}
MINT = PatternFill("solid", fgColor="B8F5D0")
AMBER = PatternFill("solid", fgColor="FFE9A8")
BOLD = Font(bold=True)


def _autosize(ws):
    for col in ws.columns:
        width = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(10, width + 2), 60)


def write_xlsx(a: Analysis, rules: dict, path: Path, client: str = "") -> Path:
    wb = Workbook()
    s = a.summary(rules)
    ws = wb.active
    ws.title = "Summary"
    rows = [
        ("Remise surtax recovery report", ""),
        ("Client", client or "—"),
        ("Business profile", rules["profiles"][a.profile]["label_en"]),
        ("Analysed on", s["as_of"]),
        ("Rules version", s["rules_version"]),
        ("", ""),
        ("Lines analysed", s["lines"]),
        ("Surtax paid", s["surtax_paid"]),
        ("Recoverable (documented)", s["by_status"]["recoverable"]["amount"]),
        ("Needs evidence", s["by_status"]["review"]["amount"]),
        ("Potential recovery", s["potential_recovery"]),
        ("Fee if all recovered", s["fee_if_all_recovered"]),
        ("Lines with an urgent deadline", s["urgent_lines"]),
        ("Earliest deadline (2-year rule)", s["earliest_conservative_deadline"] or "—"),
        ("", ""),
        ("Disclaimer", rules["disclaimer"]),
    ]
    for r in rows:
        ws.append([safe_cell(x) for x in r])
    ws["A1"].font = Font(bold=True, size=14)
    for r in range(8, 13):
        ws.cell(r, 2).number_format = '#,##0.00 "$"'
    ws["A11"].font = ws["B11"].font = BOLD
    ws["B11"].fill = MINT
    ws["B16"].alignment = Alignment(wrap_text=True)
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 70

    hdr = ["Row", "Date", "Transaction", "Line", "Tariff item", "Description", "Origin", "Surtax", "Status",
           "Category", "Code to use", "End use", "End use inferred", "Deadline (4y)", "Deadline (2y)", "Urgent", "Reason"]
    wl = wb.create_sheet("Lines")
    wl.append(hdr)
    for f in a.findings:
        l = f.line
        wl.append([safe_cell(x) for x in [l.row, l.date, l.transaction, l.line, l.tariff, l.description, l.origin, l.surtax,
                   STATUS_LABEL[f.status], f.category, f.code, f.end_use, "yes" if f.end_use_inferred else "",
                   f.deadline, f.conservative_deadline, "yes" if f.urgent else "", f.reason]])
        fill = MINT if f.status == "recoverable" else AMBER if f.status == "review" else None
        if fill:
            for c in wl[wl.max_row]:
                c.fill = fill
    for c in wl[1]:
        c.font = BOLD
    wl.freeze_panes = "A2"
    for row in wl.iter_rows(min_row=2):
        row[7].number_format = '#,##0.00'
        for i in (1, 13, 14):
            row[i].number_format = "yyyy-mm-dd"
    _autosize(wl)

    wa = wb.create_sheet("Adjustments")
    wa.append(["Transaction", "Line", "Tariff item", "Surtax to refund", "Special authority (OIC) code",
               "Reason code", "File before", "Status"])
    for f in a.findings:
        if f.status in ("recoverable", "review") and f.category != "origin":
            wa.append([safe_cell(f.line.transaction), safe_cell(f.line.line), f.line.tariff, f.line.surtax, f.code,
                       rules["adjustment"]["reason_code_refund"], f.conservative_deadline, STATUS_LABEL[f.status]])
    for c in wa[1]:
        c.font = BOLD
    _autosize(wa)

    wd = wb.create_sheet("Documents")
    wd.append(["Category", "Code", "Documents to keep on file"])
    seen = set()
    for f in a.findings:
        if f.status in ("recoverable", "review") and f.category not in seen:
            seen.add(f.category)
            wd.append([f.category, f.code, "\n".join(f.documents)])
            wd.cell(wd.max_row, 3).alignment = Alignment(wrap_text=True)
    for c in wd[1]:
        c.font = BOLD
    wd.column_dimensions["A"].width = 20
    wd.column_dimensions["C"].width = 90

    wsrc = wb.create_sheet("Sources")
    wsrc.append(["Source", "Link"])
    for src in rules["sources"]:
        wsrc.append([src["name"], src["url"]])
    _autosize(wsrc)
    wb.save(path)
    return path


def write_adjustments_csv(a: Analysis, rules: dict, path: Path) -> Path:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["transaction", "line", "tariff_item", "surtax_refund", "special_authority_code", "reason_code", "file_before", "status"])
        for f in a.findings:
            if f.status in ("recoverable", "review") and f.category != "origin":
                w.writerow([safe_cell(f.line.transaction), safe_cell(f.line.line), f.line.tariff, f"{f.line.surtax:.2f}", f.code,
                            rules["adjustment"]["reason_code_refund"],
                            f.conservative_deadline.isoformat() if f.conservative_deadline else "", f.status])
    return path


def _n(c: int) -> str:
    return f"{c} line" + ("" if c == 1 else "s")


def money(x: float) -> str:
    return f"${x:,.2f}"


def summary_markdown(a: Analysis, rules: dict, client: str = "") -> str:
    s = a.summary(rules)
    st = s["by_status"]
    out = [f"# Surtax recovery report{' — ' + client if client else ''}", "",
           f"Analysed {s['lines']} lines on {s['as_of']} (rules {s['rules_version']}).", "",
           f"**Potential recovery: {money(s['potential_recovery'])}**", "",
           f"- Recoverable with records already in place: {money(st['recoverable']['amount'])} ({_n(st['recoverable']['count'])})",
           f"- Recoverable once end use is documented: {money(st['review']['amount'])} ({_n(st['review']['count'])})",
           f"- Already relieved: {money(st['relieved']['amount'])} ({_n(st['relieved']['count'])})",
           f"- Not eligible: {money(st['not_eligible']['amount'])} ({_n(st['not_eligible']['count'])})",
           f"- Past the claim window: {money(st['expired']['amount'])} ({_n(st['expired']['count'])})", "",
           f"Fee if everything is recovered: {money(s['fee_if_all_recovered'])}. No refund, no fee.", ""]
    if s["earliest_conservative_deadline"]:
        out += [f"Earliest deadline under the two-year rule: {s['earliest_conservative_deadline']}"
                f" ({_n(s['urgent_lines'])} due within 90 days).", ""]
    out += ["_" + rules["disclaimer"] + "_", ""]
    return "\n".join(out)
