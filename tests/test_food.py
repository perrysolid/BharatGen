import json
from stwin.food import Label, check, compare, judge

def label(ing="Whey Protein Concentrate, Cocoa", **v):
    base = dict(protein_g_per_100g=75, protein_g_per_serving=24.8, serving_size_g=33, net_weight_g=1000, mrp_rupees=2250)
    return check(Label(values={k: x for k, x in {**base, **v}.items() if x is not None}, ingredients=ing))

def test_price_per_25g():
    x = label()
    assert not x.conflicts and x.price_per_25g == 75.0          # 750 g protein for Rs 2250

def test_serving_and_100g_must_agree():
    x = label(protein_g_per_serving=30)
    assert "24.8 g" in x.conflicts[0] and x.price_per_25g is None

def test_rounding_is_not_a_conflict():
    assert not label(protein_g_per_serving=25).conflicts

def test_energy_check():
    assert not label(energy_kcal_per_100g=390, carbohydrate_g_per_100g=10, fat_g_per_100g=6).conflicts
    assert "kcal" in label(energy_kcal_per_100g=250, carbohydrate_g_per_100g=10, fat_g_per_100g=6).conflicts[0]

def test_impossible_and_servings():
    assert label(protein_g_per_serving=40).conflicts
    assert label(servings_per_pack=60).conflicts and not label(servings_per_pack=30).conflicts

def test_only_same_protein_is_ranked():
    groups, out = compare({"A": label(), "B": label(mrp_rupees=1500), "C": label("Soy Protein Isolate"),
                           "D": label("Cocoa"), "E": label(protein_g_per_serving=30), "F": label(mrp_rupees=None)})
    assert [n for _, n in groups[("whey concentrate",)]] == ["B", "A"]
    assert ("soy",) in groups and set(out) == {"D", "E", "F"}

def test_blend_is_not_an_isolate():
    assert label("Whey Protein Isolate, Whey Protein Concentrate").kinds != label("Whey Protein Isolate").kinds

def test_added_aminos_are_noted_not_accused():
    x = label("Whey Protein Concentrate, Glycine, L-Taurine")
    assert "glycine, taurine" in x.notes[0] and not x.conflicts

def test_number_not_in_transcription_is_dropped():
    raw = {"text": "Protein 75 g per 100 g. Net weight 1 kg. Ingredients: Whey Protein Concentrate, Cocoa",
           "fields": json.dumps({"protein_g_per_100g": "75", "net_weight_g": "1000", "mrp_rupees": "1999",
                                 "ingredients": "Whey Protein Concentrate, Glycine"})}
    x = judge(raw)
    assert x.values == {"protein_g_per_100g": 75, "net_weight_g": 1000}
    assert "mrp" in x.unread[0] and "Glycine" not in x.ingredients and x.price_per_25g is None
    assert judge({"text": "", "fields": "I don't know"}).unread
