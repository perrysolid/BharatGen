import pytest
from barabar.composition import Unparsed, pack_units, parse
from barabar.match import find, load

PRODUCTS, SKIPPED = load()
go = lambda text, **k: find(parse(text), PRODUCTS, **k)


def test_exact_match_and_saving():
    r = go("Metformin Hydrochloride Tablets IP 500mg", brand_mrp=30, brand_units=10)
    assert r.decision == "SAME" and "Metformin" in r.product.name and r.product.comp.ingredients[0].mg == 500
    assert 0 < r.saving_percent < 100

def test_slow_release_never_matches_plain():
    r = go("Metformin Hydrochloride Prolonged Release Tablets IP 500 mg")
    assert r.product is None or r.product.comp.ingredients[0].release == "prolonged"
    plain = go("Venlafaxine Tablets 75 mg")
    assert plain.decision == "NONE" and "slow release" in plain.near[0][1]

def test_zero_price_is_never_a_saving():
    r = go("Venlafaxine Prolonged Release Capsules 150mg", brand_mrp=200, brand_units=10)
    assert r.decision == "NONE" and r.saving_percent is None
    assert any("no usable price" in why for _, why in r.near)

def test_blood_thinner_goes_to_doctor():
    r = go("Warfarin Sodium Tablets IP 2 mg", brand_mrp=60, brand_units=10)
    assert r.decision == "ASK" and r.saving_percent is None

def test_different_strength_is_refused():
    assert go("Diltiazem Tablets IP 45 mg").decision == "NONE"

def test_metoprolol_salts_are_not_mixed():
    assert go("Metoprolol Tartrate Tablets IP 25 mg").decision == "ASK"       # list does not state the salt
    r = go("Metoprolol Succinate Prolonged Release Tablets IP 25mg")
    assert r.decision == "SAME" and r.product.comp.ingredients[0].salt == "succinate"

def test_dsr_combination():
    r = go("Pantoprazole 40 mg (Gastro-Resistant) and Domperidone 30 mg (Prolonged-Release) Capsules IP")
    assert r.decision == "SAME" and r.product.mrp == 22.69

@pytest.mark.parametrize("bad", ["Dolo 650", "Paracetamol Tablets", "Paracetamol 500 Tablets",
                                 "Amoxicillin 125mg per 5ml Syrup", "Metformin 500mg 850mg Tablets", ""])
def test_incomplete_text_is_not_guessed(bad):
    with pytest.raises(Unparsed):
        parse(bad)

def test_synonym_order_and_units():
    assert parse("Acetaminophen Tablets I.P. 650 mg").names == {"paracetamol"}
    assert parse("Paracetamol 325mg and Aceclofenac 100mg Tablets") == parse("Aceclofenac 100 mg + Paracetamol 325 mg Tablets")
    assert parse("Levothyroxine Sodium Tablets IP 125 mcg").ingredients[0].mg == .125

def test_pack_units():
    assert [pack_units(x) for x in ("10's", "15 Tablets", "Vial", "100 ml")] == [10, 15, None, None]

def test_every_priced_product_matches_itself():
    for p in PRODUCTS:
        if p.unit_price:
            r = find(p.comp, PRODUCTS)
            assert r.decision in ("SAME", "ASK"), (p.name, r)
            assert r.product.comp.names == p.comp.names

def test_list_coverage():
    oral = [n for n, _ in SKIPPED if "tablet" in n.lower() or "capsule" in n.lower()]
    assert len(PRODUCTS) > 1100, (len(PRODUCTS), len(oral))
