"""Protein and food labels: do the printed numbers agree, and what does the protein really cost?

A label can only be checked against itself. Nothing here says how much protein is
actually in the pack; only a laboratory test can show that.
"""
import re
from dataclasses import dataclass, field

from .reader import _number, _squash, first_json

PROMPTS = {
    "text": (
        "Transcribe the English text on this food pack word for word: the nutrition table row by row with every column "
        "heading, the ingredients list, the serving size, the number of servings, the net weight and the MRP. "
        "Mark anything you cannot read as [unclear]. If there is no readable text, reply only: NOT VISIBLE"),
    "fields": (
        "Extract these values printed on this food pack as JSON with exactly these keys:\n"
        '{"product": "", "protein_g_per_100g": "", "protein_g_per_serving": "", "serving_size_g": "", "servings_per_pack": "", '
        '"energy_kcal_per_100g": "", "carbohydrate_g_per_100g": "", "fat_g_per_100g": "", "net_weight_g": "", '
        '"mrp_rupees": "", "ingredients": ""}\n'
        "Copy numbers as printed and do not calculate anything. Convert kg to g only for net_weight_g. "
        "Use null for anything not printed or not readable. Reply with the JSON only."),
}
MAX_TOKENS = {"text": 1100, "fields": 500}
NUMBERS = ("protein_g_per_100g", "protein_g_per_serving", "serving_size_g", "servings_per_pack",
           "energy_kcal_per_100g", "carbohydrate_g_per_100g", "fat_g_per_100g", "net_weight_g", "mrp_rupees")

# First match wins, so the specific kinds come before the general ones.
KINDS = [
    ("whey hydrolysate", r"whey\s+protein\s+hydrolysate|hydroly[sz]ed\s+whey"),
    ("whey isolate", r"whey\s+(?:protein\s+)?isolate|isolate\s+whey"),
    ("whey concentrate", r"whey\s+(?:protein\s+)?concentrate|\bwpc\b"),
    ("casein", r"casein(?:ate)?|milk\s+protein"),
    ("soy", r"soya?\s*(?:bean\s+)?(?:protein|flour|chunk)|textured\s+(?:soy|vegetable)"),
    ("pea", r"pea\s+protein"),
    ("peanut", r"peanut|groundnut"),
]
# Cheap free amino acids that a nitrogen test counts as protein. Often added openly and lawfully.
AMINOS = r"\b(?:l-)?(glycine|taurine|alanine|arginine|glutamine|creatine(?:\s+monohydrate)?)\b"


@dataclass
class Label:
    values: dict = field(default_factory=dict)       # only numbers also found in the transcription
    ingredients: str = ""
    kinds: tuple = ()
    unread: list = field(default_factory=list)
    conflicts: list = field(default_factory=list)    # the label's own numbers disagree
    notes: list = field(default_factory=list)

    @property
    def protein_percent(self):
        """Grams of protein per 100 g of product, or None. Never estimated from other nutrients."""
        v = self.values
        if "protein_g_per_100g" in v:
            return v["protein_g_per_100g"]
        if v.get("serving_size_g") and "protein_g_per_serving" in v:
            return 100 * v["protein_g_per_serving"] / v["serving_size_g"]
        return None

    @property
    def price_per_25g(self):
        p, w, m = self.protein_percent, self.values.get("net_weight_g"), self.values.get("mrp_rupees")
        if self.conflicts or not p or not w or not m:
            return None
        return round(25 * m / (w * p / 100), 2)


def protein_kinds(ingredients):
    return tuple(k for k, pat in KINDS if re.search(pat, ingredients, re.I))


def check(label):
    """Compare the label with itself. Tolerances allow for rounding on the pack."""
    v = label.values
    p100, ps, size = (v.get(k) for k in ("protein_g_per_100g", "protein_g_per_serving", "serving_size_g"))
    if p100 is not None and p100 > 100 or None not in (ps, size) and ps > size:
        label.conflicts.append("the label shows more protein than product")
    if None not in (p100, ps, size) and size > 0:
        expect = p100 * size / 100
        if abs(expect - ps) > max(.6, .03 * expect):
            label.conflicts.append(f"{p100:g} g per 100 g means {expect:.1f} g in a {size:g} g serving, but the label says {ps:g} g")
    n, w = v.get("servings_per_pack"), v.get("net_weight_g")
    if None not in (n, size, w) and abs(n * size - w) > max(size, .05 * w):
        label.conflicts.append(f"{n:g} servings of {size:g} g make {n * size:g} g, but the pack says {w:g} g")
    e, c, f = (v.get(k) for k in ("energy_kcal_per_100g", "carbohydrate_g_per_100g", "fat_g_per_100g"))
    if None not in (p100, e, c, f):
        expect = 4 * p100 + 4 * c + 9 * f
        if abs(expect - e) > max(25, .15 * expect):
            label.conflicts.append(f"protein, carbohydrate and fat add up to about {expect:.0f} kcal, but the label says {e:g} kcal")
        if p100 + c + f > 102:
            label.conflicts.append("protein, carbohydrate and fat add up to more than 100 g in 100 g")
    label.kinds = protein_kinds(label.ingredients)
    extra = sorted({m.lower() for m in re.findall(AMINOS, label.ingredients, re.I)})
    if extra:
        label.notes.append(f"contains added {', '.join(extra)}; ask the maker whether the protein figure counts it")
    return label


def judge(raw):
    """raw = {'text':..., 'fields':...}. Numbers missing from the transcription are dropped, not trusted."""
    label = Label()
    try:
        d = first_json(raw["fields"])
    except ValueError:
        label.unread.append("the label could not be read")
        return label
    text = raw["text"].replace(",", "")
    seen = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)}
    seen |= {float(x) * 1000 for x in re.findall(r"(\d+(?:\.\d+)?)\s*kg\b", text, re.I)}
    for k in NUMBERS:
        n = _number(d.get(k))
        if n is None:
            continue
        if n in seen:
            label.values[k] = n
        else:
            label.unread.append(f"{k.replace('_', ' ')} was not confirmed by the second reading")
    words, flat = str(d.get("ingredients") or ""), _squash(raw["text"])
    kept = [w for w in re.split(r"[,;()\[\]]", words) if _squash(w) and _squash(w) in flat]
    label.ingredients = ", ".join(w.strip() for w in kept)
    return check(label)


def same_protein(a, b):
    """True only when both labels state the same protein sources."""
    return bool(a.kinds) and a.kinds == b.kinds


def compare(labels):
    """labels: {name: Label}. Rank by price only within one protein type; explain everything left out."""
    groups, left_out = {}, {}
    for name, x in labels.items():
        if x.conflicts:
            left_out[name] = x.conflicts[0]
        elif not x.kinds:
            left_out[name] = "the protein source could not be read"
        elif x.price_per_25g is None:
            left_out[name] = "the protein, net weight or MRP could not be read"
        else:
            groups.setdefault(x.kinds, []).append((x.price_per_25g, name))
    return {k: sorted(v) for k, v in groups.items()}, left_out
