import csv
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

from remise.cli import main
from remise.engine import analyse, load_rules
from remise.ingest import read_file
from remise.report import summary_markdown, write_adjustments_csv, write_xlsx

ROOT = Path(__file__).resolve().parents[1]
RULES = load_rules()


def _analysis():
    lines, _ = read_file(ROOT / "examples" / "sample_carm_export.csv")
    return analyse(lines, "manufacturer", RULES, date(2026, 12, 16))


def test_xlsx_has_all_sheets(tmp_path):
    p = write_xlsx(_analysis(), RULES, tmp_path / "r.xlsx", "Client")
    wb = load_workbook(p)
    assert wb.sheetnames == ["Summary", "Lines", "Adjustments", "Documents", "Sources"]
    assert wb["Summary"]["B11"].value == 63900.0
    assert wb["Lines"].max_row == 12


def test_adjustments_csv_excludes_origin_lines(tmp_path):
    p = write_adjustments_csv(_analysis(), RULES, tmp_path / "a.csv")
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    assert all(r["reason_code"] == "R2-74-1-GR-53" for r in rows)
    assert all(r["special_authority_code"] for r in rows)
    assert len(rows) == 6


def test_summary_mentions_total():
    assert "$63,900.00" in summary_markdown(_analysis(), RULES)


def test_cli_end_to_end(tmp_path, capsys):
    rc = main(["analyze", str(ROOT / "examples" / "sample_carm_export.csv"), "--profile", "manufacturer",
               "--today", "2026-12-16", "--out", str(tmp_path)])
    assert rc == 0
    assert (tmp_path / "remise-report.xlsx").exists() and (tmp_path / "adjustments.csv").exists()
    assert "Potential recovery" in capsys.readouterr().out


def test_cli_bad_profile_returns_error(capsys):
    assert main(["analyze", str(ROOT / "examples" / "sample_carm_export.csv"), "--profile", "nope"]) == 2


def test_cli_schedules(tmp_path):
    src = tmp_path / "list.csv"
    src.write_text("tariff,code,schedule,description\n7219.33,25-0466D,Schedule 1,Steel\n,bad,,\n", "utf-8")
    out = tmp_path / "rules.json"
    assert main(["schedules", str(src), "--out", str(out)]) == 0
    assert '"25-0466D"' in out.read_text("utf-8")


def test_formula_injection_is_neutralised(tmp_path):
    from remise.ingest import read_text, safe_cell
    assert safe_cell("=HYPERLINK(\"http://x\")") == "'=HYPERLINK(\"http://x\")"
    assert safe_cell("-12.50") == "-12.50" and safe_cell("-cmd") == "'-cmd" and safe_cell(5) == 5
    lines, _ = read_text('Date,Description,Transaction,Surtax,End Use\n2026-10-01,"=1+1",@SUM(A1),100,production\n')
    a = analyse(lines, "manufacturer", RULES, date(2026, 12, 16))
    wb = load_workbook(write_xlsx(a, RULES, tmp_path / "x.xlsx"))
    row = [c.value for c in wb["Lines"][2]]
    assert "'=1+1" in row and "'@SUM(A1)" in row
    assert all(c.data_type != "f" for r in wb["Lines"].iter_rows() for c in r)
    adj = write_adjustments_csv(a, RULES, tmp_path / "a.csv").read_text("utf-8")
    assert "'@SUM(A1)" in adj
