from datetime import date

import pytest

from remise.ingest import map_columns, normalise_end_use, parse_date, parse_money, read_text


@pytest.mark.parametrize("raw,expected", [
    ("$1,234.56", 1234.56), ("1 234,56 $", 1234.56), ("1.234,56", 1234.56), ("(12.50)", -12.5),
    ("-3", -3.0), ("", 0.0), (None, 0.0), ("1,234", 1234.0), ("12,5", 12.5), ("18400", 18400.0),
    ("1 234,56 $", 1234.56),
])
def test_parse_money(raw, expected):
    assert parse_money(raw) == pytest.approx(expected)


@pytest.mark.parametrize("raw,expected", [
    ("2026-09-15", date(2026, 9, 15)), ("2026-09-15T10:22:00", date(2026, 9, 15)),
    ("2026/09/15", date(2026, 9, 15)), ("15/09/2026", date(2026, 9, 15)),
    ("Sep 15, 2026", date(2026, 9, 15)), ("15 sept. 2026", date(2026, 9, 15)), ("", None), ("garbage", None),
])
def test_parse_date(raw, expected):
    assert parse_date(raw) == expected


def test_map_columns_english_and_french():
    assert map_columns(["Release Date", "Surtax", "Special Authority"]) == {"date": 0, "surtax": 1, "code": 2}
    assert map_columns(["Date de mainlevée", "Surtaxe", "Numéro tarifaire"]) == {"date": 0, "surtax": 1, "tariff": 2}


def test_read_text_semicolon_and_bom():
    text = "﻿Date;Surtaxe;Usage\n2026-10-01;1 000,00 $;fabrication\n"
    lines, cols = read_text(text)
    assert cols["surtax"] == 1
    assert lines[0].surtax == 1000.0 and lines[0].end_use == "production"


def test_missing_surtax_column_raises():
    with pytest.raises(ValueError):
        read_text("Date,Value\n2026-01-01,10\n")


def test_unreadable_date_is_reported():
    lines, _ = read_text("Date,Surtax\nnot-a-date,10\n")
    assert lines[0].date is None and lines[0].problems


def test_end_use_aliases():
    assert normalise_end_use("Sold to hospital") == "health_care"
    assert normalise_end_use("Revente") == "resale"
    assert normalise_end_use("something else") == "unknown"
    assert normalise_end_use("") == ""


def test_garbage_never_crashes_canadian_engine():
    import random
    from remise.engine import analyse, load_rules
    rnd = random.Random(11)
    alphabet = "0123456789,.;-$ ()/\"'\n=AZaz7219é\t"
    for _ in range(300):
        junk = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 120)))
        lines, _ = read_text("Date,Surtax,End Use,Tariff\n" + junk)
        analyse(lines, "manufacturer", load_rules(), date(2026, 12, 16))
