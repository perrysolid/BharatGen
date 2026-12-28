"""Failures found by scripts/stress_reader.py, kept as tests."""
import json

import pytest

from app.server import BRANDS, PRODUCTS
from stwin.prescription import judge as read_page
from stwin.reader import judge


def page(text, **m):
    return read_page(dict(text=text, fields=json.dumps(dict(medicines=[m]))), BRANDS, PRODUCTS)[0]


@pytest.mark.parametrize("text,strength", [("Tab Carvedilol 6.25 mg 1-0-1", "5 mg"), ("Tab Carvedilol 12.5 mg", "2.5 mg"), ("Tab Ramipril 50 mg", "5 0 0 mg")])
def test_part_of_a_number_is_not_a_strength(text, strength):
    assert page(text, name=text.split()[1], strength=strength, form="Tab")["status"] == "unread"


def test_part_of_a_number_is_not_a_duration():
    x = page("Tab Ramipril 5 mg 1-0-1 15 days", name="Ramipril", strength="5 mg", form="Tab", schedule="1-0-1", duration="5 days")
    assert x["status"] == "found" and x["times"] and x["days"] is None


@pytest.mark.parametrize("text", ["Tab Metformin 500 mg SR 1-0-1", "Tab Metformin SR 500 mg 1-0-1", "Tab Metformin Plus 500 mg 1-0-1"])
def test_dropped_suffix_is_refused(text):
    assert page(text, name="Metformin", strength="500 mg", form="Tab")["status"] == "unread"


def test_column_by_column_text_confirms_nothing_it_should_not():
    x = page("Tab Ramipril\n5 mg\n10 mg\n1-0-1\n1-0-0", name="Ramipril", strength="10 mg", form="Tab", schedule="1-0-0")
    assert x["status"] == "unread"


def strip(name, text, title="", form="tablet"):
    return judge(dict(title=title, text=text, fields=json.dumps(dict(ingredients=[dict(name=name, strength="20", unit="mg")], form=form))))


@pytest.mark.parametrize("read,printed", [("Omeprazole", "Esomeprazole"), ("Cetirizine", "Levocetirizine"), ("Amlodipine", "S(-) Amlodipine"),
                                          ("Citalopram", "Escitalopram"), ("Cetirizine", "Levo-cetirizine")])
def test_mirror_image_drugs_are_not_confused(read, printed):
    assert not strip(read, f"{printed} 20 mg Tablets").accepted
    assert strip(read, f"{read} 20 mg Tablets").accepted


def test_form_must_be_printed():
    assert not strip("Omeprazole", "Omeprazole 20 mg Tablets", form="capsule").accepted


def test_misspelled_drug_is_refused():
    assert not strip("Amloclodipine", "Amloclodipine 20 mg Tablets").accepted


def test_special_form_must_be_printed():
    assert not strip("Omeprazole", "Omeprazole 20 mg Tablets", form="orally disintegrating tablet").accepted
    assert not strip("Omeprazole", "Omeprazole 20 mg Orally Disintegrating Tablets").accepted


def test_benchmark_scoring():
    from benchmark_cord import amount, checked, one_prompt
    assert amount("Rp 45.500") == amount("45,500") == amount("45,500.00") == 45500 and amount("") is None
    fields = '{"total": "45,500"}'
    assert one_prompt(dict(fields=fields)) == one_prompt(dict(fields='"45.500"')) == 45500
    assert one_prompt(dict(fields='null')) is None and one_prompt(dict(fields='45,500 and 50,000')) is None
    assert checked(dict(fields=fields, text="Sub Total 40,000\nTOTAL 45,500\nCash 50,000")) == 45500
    assert checked(dict(fields=fields, text="TOTAL\n45.500")) == 45500
    assert checked(dict(fields=fields, text="Sub Total 45,500\nCash 45,500")) is None
    assert checked(dict(fields=fields, text="TOTAL 145,500")) is None
