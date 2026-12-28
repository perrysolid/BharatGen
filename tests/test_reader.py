import json
from stwin.reader import judge

def raw(title, text, ing, form="tablet", **k):
    return {"title": title, "text": text, "fields": "```json\n" + json.dumps({"ingredients": ing, "form": form, **k}) + "\n```"}
I = lambda n, s, u="mg", r=None: {"name": n, "strength": s, "unit": u, "release": r}

def test_clean_reading_is_accepted():
    r = judge(raw("Ramipril Tablets IP 5 mg", "Each uncoated tablet contains: Ramipril IP 5 mg MRP Rs. 98.00 for 10 tablets",
                  [I("Ramipril", "5")], mrp_rupees="98.00", tablets_in_pack="10"))
    assert r.accepted and r.mrp == 98 and r.units == 10

def test_strength_taken_from_brand_name_is_refused():
    r = judge(raw("Methotrexate Tablets IP", "Methotrexate Tablets IP Folitrax-10", [I("Methotrexate", "10")]))
    assert not r.accepted and "10 mg was not found" in r.problems[0]

def test_missing_strength_is_refused():
    assert not judge(raw("Linagliptin & Metformin HCl Tablets", "M-500", [I("Linagliptin", None, None), I("Metformin HCl", "500")])).accepted

def test_missed_slow_release_is_refused():
    r = judge(raw("Venlafaxine Extended Release Tablets 150 mg", "", [I("Venlafaxine", "150")]))
    assert not r.accepted and "slow release" in " ".join(r.problems)

def test_salt_and_equivalent_strength_conflict_is_refused():
    t = "Metoprolol Succinate Prolonged-Release Tablets IP 50mg"
    body = "Metoprolol Succinate IP 47.5 mg equivalent to Metoprolol Tartrate 50 mg"
    assert not judge(raw(t, body, [I("Metoprolol Succinate", "47.5", r="prolonged-release")])).accepted
    assert judge(raw(t, body, [I("Metoprolol Succinate", "50", r="prolonged-release")])).accepted

def test_two_sides_of_a_box_that_disagree():
    assert not judge(raw("Allopurinol Tablets 100 mg", "Allopurinol 300 mg", [I("Allopurinol", "300")])).accepted

def test_invented_drug_and_bad_json_are_refused():
    assert not judge(raw("NOT VISIBLE", "NOT VISIBLE", [I("Paracetamol", "500")])).accepted
    assert not judge({"title": "", "text": "", "fields": "I don't know"}).accepted

def test_invented_price_is_dropped():
    r = judge(raw("Ramipril Tablets IP 5 mg", "Ramipril IP 5 mg", [I("Ramipril", "5")], mrp_rupees="120"))
    assert r.accepted and r.mrp is None


def test_colouring_is_not_a_drug_but_a_missing_strength_still_refuses():
    t = ("Pantoprazole Sodium IP", "Each enteric coated tablet contains Pantoprazole 40 mg Ferric oxide Sodium")
    drug = I("Pantoprazole Sodium", "40", r="enteric coated")
    assert judge(raw(*t, [drug, I("Ferric oxide (Yellow) USP-NF", None, None)])).accepted
    assert not judge(raw(*t, [drug, I("Domperidone", None, None)])).accepted
    assert not judge(raw(*t, [I("Titanium Dioxide IP", None, None)])).accepted


def test_strength_copied_onto_the_second_drug_is_refused():
    both = [I("Linagliptin", "500"), I("Metformin HCl", "500")]
    body = "Each tablet contains 500 mg Metformin HCl and 500 mg Linagliptin"
    assert not judge(raw("Linagliptin & Metformin HCl Tablets", body, both)).accepted
    ok = [I("Amlodipine", "5"), I("Enalapril Maleate", "5")]
    assert judge(raw("Amlodipine 5 mg and Enalapril Maleate 5 mg Tablets", "Amlodipine 5 mg Enalapril Maleate 5 mg", ok)).accepted


def test_salt_in_the_name_line_is_kept():
    r = judge(raw("Dabigatran Etexilate Capsules", "Dabigatran Etexilate 110 mg", [I("Dabigatran", "110")], form="capsule"))
    assert r.accepted and r.composition.ingredients[0].salt == "etexilate"
    r = judge(raw("Potassium Chloride Tablets", "Potassium Chloride 600 mg", [I("Potassium Chloride", "600")]))
    assert r.composition.ingredients[0].salt is None


def test_form_must_match_the_name_line_even_if_the_other_word_is_printed():
    raw = dict(title="Zolpidem Tablets IP 10 mg", text="Zolpidem Tartrate Tablets IP 10 mg\nCap. removed", fields=(
        '{"ingredients": [{"name": "Zolpidem Tartrate", "strength": "10", "unit": "mg", "release": null}], "form": "capsule"}'))
    assert not judge(raw).accepted
    assert judge({**raw, "fields": raw["fields"].replace("capsule", "tablet")}).accepted
