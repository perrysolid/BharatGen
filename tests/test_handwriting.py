import json
from pathlib import Path

from app.server import word_out
from stwin import handwriting
from stwin.match import load

EVAL = Path(__file__).resolve().parent.parent / "eval"
SALTS = json.loads((EVAL / "handwriting" / "salts.json").read_text())


def test_salt_ignores_the_salt_form_and_the_kind_of_product():
    assert handwriting.salt("Cetirizine Hydrochloride") == handwriting.salt("cetirizine")
    assert handwriting.salt("Ketoconazole (Cream)") == "ketoconazole"


def test_a_misread_name_is_offered_with_its_salt_never_chosen():
    d = word_out(dict(word="Nexium", letters="N e x i u m"), SALTS)
    assert len(d["choices"]) == 3 and "Nexum" in [c["name"] for c in d["choices"]]
    assert {c["salt"] for c in d["choices"]} == {"esomeprazole"} and "decision" not in d


def test_an_unread_word_offers_nothing():
    assert word_out(dict(word="NOT VISIBLE", letters=""), SALTS)["choices"] == []


def test_only_the_same_single_drug_is_listed():
    products = load()
    products = products[0] if isinstance(products, tuple) else products
    for text in set(SALTS.values()):
        assert all(p.mrp > 0 and len(p.comp.ingredients) == 1 and p.comp.ingredients[0].name == handwriting.salt(text) for p in handwriting.official(text, products))


def test_the_ranker_was_not_trained_on_test_words():
    from benchmark_handwriting import HERE
    train = json.loads((HERE / "eval/readings/handwriting_train_bf16.json").read_text())
    model = json.loads((HERE / "data/handwriting_model.json").read_text())
    assert model["words"] == len(train) and len(train) >= 78
    script = (HERE / "scripts/train_handwriting.py").read_text()
    assert "handwriting_train_bf16.json" in script and '"handwriting_bf16.json"' not in script


def test_the_ranker_finds_a_name_in_a_long_list_and_can_offer_nothing():
    names = ["napa", "monas", "montex", "fexofast"] + [f"zz{chr(97 + i // 26)}{chr(97 + i % 26)}ol" for i in range(400)]
    assert handwriting.shortlist(dict(word="Fexofust", letters="F e x o f u s t"), names)[0] == "fexofast"
    assert handwriting.shortlist(dict(word="NOT VISIBLE", letters="? ?"), names) == []
