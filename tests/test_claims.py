import json
from pathlib import Path

from stwin import claims, food

ROOT = Path(__file__).resolve().parent.parent


def ask(front, claim_list=(), grams=None, per=None, back="Per 100 g\nTotal sugars (g) 4.2", inside="Whey protein concentrate, sugar", **values):
    raw = dict(text=front, fields=json.dumps(dict(protein_g=grams, protein_per=per, net_weight_g=None, claims=list(claim_list))))
    label = food.check(food.Label(values=dict(protein_g_per_100g=80, **values), ingredients=inside))
    return {c["claim"]: c["verdict"] for c in claims.check(raw, label, back)}


def test_claims_against_the_back():
    got = ask("No Added Sugar  Sugar Free  High Protein  Vegan  100% Whey Isolate  Gluten Free",
              ["No Added Sugar", "Sugar Free", "High Protein", "Vegan", "100% Whey Isolate", "Gluten Free"])
    assert got == {"No Added Sugar": claims.BAD, "Sugar Free": claims.BAD, "High Protein": claims.OK, "Vegan": claims.BAD,
                   "100% Whey Isolate": claims.BAD, "Gluten Free": claims.OK}


def test_protein_number_needs_its_basis():
    assert ask("27 g protein per serving", grams="27", per="serving", protein_g_per_serving=24)["27 g protein per serving"] == claims.BAD
    assert ask("24 g protein per serving", grams="24", per="serving", protein_g_per_serving=24)["24 g protein per serving"] == claims.OK
    assert ask("27 g protein", grams="27", protein_g_per_serving=24)["27 g protein"] == claims.UNSURE


def test_a_claim_patram_did_not_transcribe_is_ignored():
    assert ask("Tasty", ["No Added Sugar"], grams="50", per="serving") == {}


def test_unread_ingredients_never_confirm_a_claim():
    assert ask("Vegan", ["Vegan"], inside="") == {"Vegan": claims.UNSURE}


def test_a_perfect_reading_of_the_test_packs_scores_perfectly():
    truth, backs = (json.loads((ROOT / "eval" / p / "truth.json").read_text()) for p in ("foods_front", "foods"))
    from scripts.make_fronts import F
    from scripts.make_hard_pages import FOODS
    for pack, expected in truth.items():
        n = int(pack[2:4])
        (grams, per, _), (weight, _), cs = F[n]
        text = f"{grams:g} g PROTEIN PER {per}\n" + "\n".join(c for c, _ in cs) + f"\nNet weight {weight} g"
        raw = dict(text=text, fields=json.dumps(dict(protein_g=f"{grams:g}", protein_per=per, net_weight_g=str(weight), claims=[c for c, _ in cs])))
        label = food.check(food.Label(values=dict(backs[pack]["values"]), ingredients=FOODS[n - 1][5]))
        got = claims.check(raw, label, "")
        for t in expected:
            hit = next(g for g in got if g["claim"].startswith(t["claim"]))
            assert (hit["verdict"] == claims.OK) == t["agrees"], (pack, hit)


def test_everyday_packs_are_checked_as_patram_read_them():
    get = lambda n: json.loads((ROOT / "eval" / "readings" / f"{n}_bf16.json").read_text())
    truth, fronts, backs = json.loads((ROOT / "eval" / "everyday_front" / "truth.json").read_text()), get("everyday_front"), get("everyday")
    for pack, expected in truth.items():
        got = claims.check(fronts[pack], food.judge(backs[pack]), backs[pack]["text"])
        for t in expected:
            hit = next(g for g in got if g["claim"].lower().startswith(t["claim"].lower()))
            assert (hit["verdict"] == claims.OK) == t["agrees"], (pack, hit)
