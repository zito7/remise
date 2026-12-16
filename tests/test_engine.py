import json
from datetime import date
from pathlib import Path

import pytest

from remise.engine import add_years, analyse, classify, load_rules
from remise.ingest import ImportLine, read_file

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 16)
RULES = load_rules()


def L(**kw):
    base = dict(row=2, date=date(2026, 10, 1), surtax=1000.0, origin="US")
    base.update(kw)
    return ImportLine(**base)


def test_documented_production_input_is_recoverable():
    f = classify(L(end_use="production"), "manufacturer", RULES, TODAY)
    assert f.status == "recoverable" and f.code == "25-0466C" and f.amount == 1000


def test_code_already_entered_is_relieved():
    assert classify(L(end_use="production", code="25-0466C"), "manufacturer", RULES, TODAY).status == "relieved"


def test_missing_end_use_inferred_from_profile_needs_review():
    f = classify(L(), "manufacturer", RULES, TODAY)
    assert f.status == "review" and f.end_use_inferred


def test_distributor_resale_not_eligible():
    f = classify(L(), "distributor", RULES, TODAY)
    assert f.status == "not_eligible" and f.amount == 0


def test_sale_to_hospital_qualifies_for_any_profile():
    f = classify(L(end_use="health_care"), "distributor", RULES, TODAY)
    assert f.status == "recoverable" and f.code == "25-0466B"


def test_non_us_origin_flagged():
    f = classify(L(origin="MX", end_use="resale"), "distributor", RULES, TODAY)
    assert f.status == "review" and f.category == "origin"


def test_vehicle_category_requires_window_check():
    f = classify(L(end_use="vehicle_manufacturing"), "auto_parts", RULES, TODAY)
    assert f.status == "review" and f.code == "25-0466S01"


def test_expired_after_four_years():
    f = classify(L(date=date(2025, 3, 10), end_use="production"), "manufacturer", RULES, date(2029, 3, 11))
    assert f.status == "expired"


def test_urgent_when_two_year_date_within_90_days():
    f = classify(L(date=date(2025, 3, 10), end_use="production"), "manufacturer", RULES, TODAY)
    assert f.urgent and f.conservative_deadline == date(2027, 3, 10) and f.deadline == date(2029, 3, 10)


def test_no_surtax_skipped():
    assert classify(L(surtax=0), "manufacturer", RULES, TODAY).status == "no_surtax"


def test_schedule_match_uses_longest_prefix():
    rules = json.loads(json.dumps(RULES))
    rules["tariff_schedules"]["items"] = [{"tariff": "7219", "code": "X-SHORT", "schedule": "Schedule 2"},
                                         {"tariff": "72193300", "code": "X-LONG", "schedule": "Schedule 1"}]
    f = classify(L(tariff="7219330000", end_use="resale"), "distributor", rules, TODAY)
    assert f.status == "recoverable" and f.code == "X-LONG"


def test_leap_day():
    assert add_years(date(2028, 2, 29), 2) == date(2030, 2, 28)


def test_unknown_profile_raises():
    with pytest.raises(ValueError):
        analyse([], "astronaut", RULES, TODAY)


def test_sample_file_totals():
    lines, _ = read_file(ROOT / "examples" / "sample_carm_export.csv")
    a = analyse(lines, "manufacturer", RULES, TODAY)
    s = a.summary(RULES)
    assert s["lines"] == 11
    assert s["by_status"]["recoverable"]["amount"] == 41500.0
    assert s["by_status"]["review"]["amount"] == 22400.0
    assert s["potential_recovery"] == 63900.0
    assert s["fee_if_all_recovered"] == round(63900 * 0.22, 2)
    assert s["urgent_lines"] == 1


def test_minimum_fee():
    a = analyse([L(surtax=100.0, end_use="production")], "manufacturer", RULES, TODAY)
    assert a.fee(RULES) == RULES["fee"]["minimum_fee"]


def test_web_rules_identical_to_package_rules():
    web = ROOT / "web" / "rules.json"
    assert json.loads(web.read_text("utf-8")) == RULES
