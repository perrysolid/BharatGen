import json
from datetime import date

from app.server import BRANDS, PRODUCTS, check_bag, medicine_typed
from stwin.bag import google_links
from stwin.brands import alternatives, key, lookup
from stwin.composition import parse
from stwin.prescription import days, judge, schedule


def test_key():
    assert key("Tab. Pantocid 40 mg") == key("Pantocid 40mg Tablet 15'S") == "pantocid 40"


def test_brand_is_found_or_choices_are_given():
    b, _ = lookup("Dolo 500", BRANDS)
    assert str(b.comp.ingredients[0]) == "paracetamol 500 mg"
    b, choices = lookup("Pantocid", BRANDS)
    assert b is None and len(choices) > 3
    assert lookup("Pantocod 40", BRANDS) == (None, [])            # one wrong letter is never corrected


def test_typed_brand_gives_twin_and_links():
    d = medicine_typed({"text": "Dolo 500"})
    assert d["decision"] == "SAME" and d["price_from"] == "March 2025" and d["brand"]["url"].startswith("https://www.netmeds.com/")
    assert d["others"] == sorted(d["others"], key=lambda b: (b["unit_price"], b["name"])) and len(d["shops"]) == 4


def test_unclear_release_is_never_called_the_same():
    d = medicine_typed({"text": "Pantocid L"})
    assert d["decision"] != "SAME" and d["others"] == []


def test_no_alternatives_for_doctor_only_medicines():
    assert alternatives(parse("Warfarin 2 mg tablets"), BRANDS) == []


def test_alternatives_have_the_same_strength_and_release():
    for b in alternatives(parse("Metformin 500 mg (SR) tablets"), BRANDS, 50):
        assert b.comp.ingredients[0].mg == 500 and b.comp.ingredients[0].release == "prolonged"


def test_schedule_and_days():
    assert schedule("1-0-1") == (["08:00", "20:00"], 1.0) and schedule("½-0-0") == (["08:00"], .5)
    assert schedule("1-0-2") == ([], None) and schedule("SOS") == ([], None) and schedule("BD") == ([], None)
    assert days("5 days") == 5 and days("2 weeks") == 14 and days("till review") is None


def rx(text, *meds):
    keys = ("name", "strength", "form", "schedule", "duration")
    return judge({"text": text, "fields": json.dumps({"medicines": [dict(zip(keys, m)) for m in meds]})}, BRANDS, PRODUCTS)


PAGE = "1. Tab Dolo 500 mg 1-0-1 5 days\n2. Tab Ramipril 5 mg 1-0-0 30 days"


def test_prescription():
    a, b = rx(PAGE, ("Dolo", "500 mg", "Tab", "1-0-1", "5 days"), ("Ramipril", "5 mg", "Tab", "1-0-0", "30 days"))
    assert a["status"] == b["status"] == "found" and a["times"] == ["08:00", "20:00"] and a["days"] == 5 and b["days"] == 30


def test_dose_from_another_line_is_refused():
    a, b = rx(PAGE, ("Dolo", "500 mg", "Tab", "1-0-0", "30 days"), ("Ramipril", "500 mg", "Tab", "1-0-0", "30 days"))
    assert a["times"] == [] and a["days"] is None and b["status"] == "unread"


def test_google_calendar():
    d = check_bag(dict(start="2026-12-28", items=[dict(text="Dolo 500", times="08:00, 23:55", tablets=1, days=5)]))
    assert len(d["google"]) == 2 and "COUNT%3D5" in d["google"][0]["url"]
    assert "20261228T235500%2F20261229T000500" in google_links([("x", 1, ["23:55"], 1)], date(2026, 12, 28))[0]["url"]


def test_brand_name_is_not_mistaken_for_a_drug():
    d = medicine_typed({"text": "Dolo 500 mg tab"})
    assert d["brand"]["name"].startswith("Dolo 500") and d["read_as"]["ingredients"] == ["paracetamol 500 mg"]
    import pytest
    from app.server import BadRequest
    with pytest.raises(BadRequest, match="not a drug or brand"):
        medicine_typed({"text": "Zorvexin 10 mg tablet"})


def test_only_cheaper_brands_are_listed_when_the_price_is_known():
    d = medicine_typed({"text": "Ramipril 5 mg tablets", "mrp": "98", "units": "10"})
    assert d["others"] and all(b["unit_price"] < 9.8 for b in d["others"])
    assert medicine_typed({"text": "Dolo 500"})["others"] == []
