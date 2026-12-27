from datetime import date

import pytest

from app.server import BadRequest, check_bag
from stwin.bag import calendar, repeats
from stwin.composition import parse

M = lambda text, **k: dict(text=text, **k)


def bag(*items, start="2026-12-28"):
    return check_bag(dict(start=start, items=list(items)))


def test_same_drug_under_two_names_is_found():
    c = [parse("Acetaminophen 500 mg tablets"), parse("Paracetamol 650 mg tablets"), parse("Ramipril 5 mg tablets")]
    assert repeats(c) == [("paracetamol", [0, 1])]


def test_repeat_inside_a_combination():
    d = bag(M("Pantoprazole 40 mg (GR) and Domperidone 30 mg (SR) capsules"), M("Domperidone 10 mg tablets"))
    assert d["repeats"] == [dict(drug="domperidone", at=[0, 1])] and d["calendar"] is None


def test_saving_over_the_course():
    d = bag(M("Ramipril 5 mg tablets", mrp=98, units=10, times="08:00", tablets=1, days=30))
    assert d["saving"] == round((9.8 - 1.032) * 30, 2) and d["items"][0]["last_day"] == "26 January 2027"


def test_doctor_only_medicine_adds_no_saving():
    d = bag(M("Warfarin 2 mg tablets", mrp=60, units=10, times="20:00", tablets=1, days=30))
    assert d["counted"] == 0 and d["calendar"]


def test_calendar():
    c = calendar([("Ramipril 5 mg, tablet", .5, ["08:00", "20:00"], 5)], date(2026, 12, 28))
    assert c.count("BEGIN:VEVENT") == 2 and "DTSTART:20261228T200000\r\n" in c and "COUNT=5" in c and "Take 0.5 x Ramipril 5 mg\\, tablet" in c


@pytest.mark.parametrize("bad", [dict(times="25:00"), dict(times="8am"), dict(days=1.5), dict(days=9999), dict(tablets=-1), dict(tablets=50)])
def test_bad_schedules_are_refused(bad):
    with pytest.raises(BadRequest):
        bag(M("Ramipril 5 mg tablets", **bad))
    with pytest.raises(BadRequest):
        bag(M("Ramipril 5 mg tablets"), start="soon")
