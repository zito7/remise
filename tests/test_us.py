from datetime import date
from pathlib import Path

import pytest

from remise.cli import main
from remise.us import (analyse_us, cape_files, hts_tokens, load_us_rules, norm_entry, read_us_file, read_us_text,
                       us_results_csv, us_summary_markdown)

ROOT = Path(__file__).resolve().parents[1]
RULES = load_us_rules()
TODAY = date(2026, 12, 16)
HDR = "Entry Number,Entry Date,Liquidation Status,Liquidation Date,Importer Number,HTS Number,Line Duty Amount\n"


def run(body: str, today: date = TODAY):
    lines, cols = read_us_text(HDR + body)
    return analyse_us(lines, cols, RULES, today)


def one(body: str, today: date = TODAY):
    a = run(body, today)
    assert len(a.entries) == 1
    return a.entries[0]


def test_helpers():
    assert norm_entry("abc-0100001-2") == "ABC01000012"
    assert hts_tokens("8481.80.1040; 9903.01.10") == ["8481801040", "99030110"]
    assert hts_tokens("") == []


def test_unliquidated_goes_to_cape():
    e = one("ABC-0100001-2,2025-06-10,Unliquidated,,IOR1,9903.01.10,100\n")
    assert e.route == "cape" and e.amount == 100 and e.program == "fentanyl" and e.deadline is None


def test_liquidated_within_80_days_cape_with_deadline():
    e = one("ABC-0100001-2,2025-06-10,Liquidated,2026-10-20,IOR1,9903.01.10,100\n")
    assert e.route == "cape" and e.deadline == date(2027, 1, 8) and e.urgent


def test_boundaries_80_and_180_days():
    assert one("ABC-0100001-2,2025-06-10,Liquidated,2026-09-27,IOR1,9903.01.10,100\n").route == "cape"      # day 80
    assert one("ABC-0100001-2,2025-06-10,Liquidated,2026-09-26,IOR1,9903.01.10,100\n").route == "protest"   # day 81
    assert one("ABC-0100001-2,2025-06-10,Liquidated,2026-06-19,IOR1,9903.01.10,100\n").route == "protest"   # day 180
    assert one("ABC-0100001-2,2025-06-10,Liquidated,2026-06-18,IOR1,9903.01.10,100\n").route == "cit"       # day 181


def test_cit_deadline_by_program_and_expiry():
    fent = one("ABC-0100001-2,2025-06-10,Liquidated,2026-01-10,IOR1,9903.01.10,100\n")
    recip = one("ABC-0100001-2,2025-06-10,Liquidated,2026-01-10,IOR1,9903.02.69,100\n")
    assert fent.deadline == date(2027, 2, 4) and recip.deadline == date(2027, 4, 5)
    late = one("ABC-0100001-2,2025-06-10,Liquidated,2026-01-10,IOR1,9903.01.10,100\n", date(2027, 2, 5))
    assert late.route == "expired" and late.amount == 0


def test_mixed_programs_use_earlier_fentanyl_deadline():
    e = one("ABC-0100001-2,2025-06-10,Liquidated,2026-01-10,IOR1,9903.01.24,50\nABC-0100001-2,2025-06-10,Liquidated,2026-01-10,IOR1,9903.01.25,50\n")
    assert e.program == "fentanyl" and e.deadline == date(2027, 2, 4) and e.amount == 100


def test_usmca_exception_and_section_232_are_not_ieepa():
    assert one("ABC-0100001-2,2025-06-10,Unliquidated,,IOR1,9903.01.14,0\n").route == "no_ieepa"
    assert one("ABC-0100001-2,2025-06-10,Unliquidated,,IOR1,9903.81.90,5000\n").route == "no_ieepa"


def test_invalid_entry_number():
    e = one("ABC-010007-5,2025-06-10,Unliquidated,,IOR1,9903.01.10,100\n")
    assert e.route == "invalid" and e.amount == 0


def test_combined_line_duty_unknown_not_counted():
    e = one('ABC-0100001-2,2025-06-10,Unliquidated,,IOR1,"8481.80.1040; 9903.01.10",3000\n')
    assert e.route == "cape" and e.ieepa_duty is None and e.amount == 0 and "could not be read" in e.reason


def test_no_duty_column_still_routes():
    lines, cols = read_us_text("Entry Number,HTS Number\nABC-0100001-2,9903.01.10\n")
    a = analyse_us(lines, cols, RULES, TODAY)
    assert a.entries[0].route == "cape" and a.entries[0].ieepa_duty is None and a.potential == 0


def test_ieepa_duty_column_preferred():
    lines, cols = read_us_text("Entry Number,HTS Number,Duty,IEEPA Duty\nABC-0100001-2,8481.80.1040 9903.01.10,3500,3000\n")
    a = analyse_us(lines, cols, RULES, TODAY)
    assert a.entries[0].amount == 3000


def test_conflicting_importer_goes_to_review():
    e = one("ABC-0100001-2,2025-06-10,Unliquidated,,IOR1,9903.01.10,100\nABC-0100001-2,2025-06-10,Unliquidated,,IOR2,9903.01.10,100\n")
    assert e.route == "review" and e.amount == 200


def test_unliquidated_with_date_goes_to_review():
    e = one("ABC-0100001-2,2025-06-10,Unliquidated,2026-10-20,IOR1,9903.01.10,100\n")
    assert e.route == "review"


def test_liquidated_without_date_goes_to_review():
    assert one("ABC-0100001-2,2025-06-10,Liquidated,,IOR1,9903.01.10,100\n").route == "review"


def test_future_liquidation_date_goes_to_review():
    assert one("ABC-0100001-2,2025-06-10,Liquidated,2027-06-01,IOR1,9903.01.10,100\n").route == "review"


def test_entry_outside_collection_window_flagged():
    e = one("ABC-0100001-2,2026-03-10,Unliquidated,,IOR1,9903.01.10,100\n")
    assert any("outside the IEEPA collection period" in p for p in e.problems)


def test_missing_columns_raise():
    with pytest.raises(ValueError):
        read_us_text("HTS Number\n9903.01.10\n")
    with pytest.raises(ValueError):
        read_us_text("Entry Number,Duty\nABC01000012,5\n")


def test_cape_files_dedupe_split_by_importer_and_skip_already_filed():
    body = "".join(f"ABC-{i:07d}-1,2025-06-10,Unliquidated,,{'IOR1' if i % 2 else 'IOR2'},9903.01.10,10\n" for i in range(1, 7))
    body += "ABC-0000001-1,2025-06-10,Unliquidated,,IOR1,9903.01.10,10\n"
    a = run(body)
    files = cape_files(a, RULES, {"ABC-0000003-1"})
    assert sorted(files) == ["cape-IOR1-1.csv", "cape-IOR2-1.csv"]
    ior1 = files["cape-IOR1-1.csv"].split("\r\n")
    assert ior1[0] == "Entry Number" and "ABC00000031" not in ior1 and ior1.count("ABC00000011") == 1
    assert all(len(x) == 11 for x in ior1[1:] if x)


def test_cape_files_split_at_9999():
    rules = {**RULES, "cape_file": {**RULES["cape_file"], "max_entries": 2}}
    body = "".join(f"ABC-{i:07d}-1,2025-06-10,Unliquidated,,IOR1,9903.01.10,10\n" for i in range(1, 6))
    files = cape_files(run(body), rules)
    assert len(files) == 3 and files["cape-IOR1-3.csv"].count("\r\n") == 2


def test_sample_file_totals():
    lines, cols = read_us_file(ROOT / "examples" / "sample_ace_entries.csv")
    a = analyse_us(lines, cols, RULES, TODAY)
    s = a.summary(RULES)
    assert s["entries"] == 9
    assert s["by_route"]["cape"] == {"count": 4, "amount": 16000.0}
    assert s["by_route"]["protest"] == {"count": 1, "amount": 12000.0}
    assert s["by_route"]["cit"] == {"count": 1, "amount": 23500.0}
    assert s["potential_recovery"] == 51500.0 and s["unknown_amount_entries"] == 1 and s["urgent_entries"] == 3
    assert "US$51,500.00" in us_summary_markdown(a, RULES)
    assert us_results_csv(a).startswith("entry_number,")


def test_cli_us(tmp_path, capsys):
    filed = tmp_path / "filed.csv"
    filed.write_text("Entry Number\nABC-0100001-2\n", "utf-8")
    rc = main(["us", str(ROOT / "examples" / "sample_ace_entries.csv"), "--today", "2026-12-16", "--out", str(tmp_path / "o"),
               "--already-filed", str(filed)])
    assert rc == 0
    cape = (tmp_path / "o" / "cape-12-3456789AB-1.csv").read_text("utf-8")
    assert "ABC01000012" not in cape and "ABC01000020" in cape
    assert "Potential IEEPA refunds" in capsys.readouterr().out


def test_us_results_csv_neutralises_formulas():
    lines, cols = read_us_text("Entry Number,HTS Number,Duty,Importer Number\n=CMD()12345,9903.01.10,10,@EVIL\n")
    a = analyse_us(lines, cols, RULES, TODAY)
    out = us_results_csv(a)
    assert "'@EVIL" in out


def test_garbage_input_never_crashes():
    import random
    rnd = random.Random(7)
    alphabet = "0123456789,.;-$ ()/\"'\n=AZaz9903é\t"
    for _ in range(300):
        junk = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 120)))
        try:
            lines, cols = read_us_text(HDR + junk)
            analyse_us(lines, cols, RULES, TODAY)
        except ValueError:
            pass
