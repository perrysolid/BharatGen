"""Does the front of a food pack agree with its own back?

Patram reads both sides. A claim counts only if it is also in the word-for-word text of the front.
Code then compares each claim with the nutrition table and the ingredients list.
Limits for "sugar free" and "high protein": FSSAI Advertising and Claims Regulations, 2018, Schedule I.
"""
import re

from .reader import _number, first_json

PROMPTS = {
    "text": (
        "Transcribe all the English text on the front of this food pack word for word, including every claim, number and the net weight. "
        "Mark anything you cannot read as [unclear]. If there is no readable text, reply only: NOT VISIBLE"),
    "fields": (
        "List what the front of this food pack claims, as JSON with exactly these keys:\n"
        '{"protein_g": "", "protein_per": "", "net_weight_g": "", "claims": []}\n'
        "protein_g: the grams of protein advertised. protein_per: serving, 100 g or pack, only if printed. net_weight_g: convert kg to g. "
        "claims: each claim copied as printed, such as No added sugar or 100% whey isolate. "
        "Do not explain or guess. Use null for anything not printed. Reply with the JSON only."),
}
MAX_TOKENS = {"text": 400, "fields": 300}

SUGAR = r"\b(?:sugar|sucrose|glucose|dextrose|fructose|jaggery|gur|honey|(?:corn|rice|invert|glucose|date|maple|golden)\s+syrup|molasses|cane juice)\b"
DAIRY = r"\b(?:whey|casein(?:ate)?|milk|butter|ghee|cheese|curd|lactose|egg|honey|gelatin)\b"
# (claim on the front, what in the ingredients contradicts it, words for the person)
RULES = [
    (r"no\s+added\s+sugars?|without\s+added\s+sugar", SUGAR, "added sugar"),
    (r"\bvegan\b|plant[\s-]*based", DAIRY, "an animal ingredient"),
    (r"no\s+palm\s+oil|palm\s+oil\s+free", r"\bpalm(?:olein|\s+(?:oil|kernel|fat))", "palm oil"),
    (r"no\s+maida|maida\s+free|zero\s+maida", r"\bmaida\b|refined\s+wheat\s+flour", "maida"),
    (r"gluten[\s-]*free", r"\b(?:wheat|barley|rye|maida|semolina|suji|atta)\b", "a grain that contains gluten"),
    (r"no\s+(?:added\s+)?preservatives?|preservative[\s-]*free", r"\bpreservatives?\b|\b(?:ins|e)\s*-?\s*2[0-3]\d\b|benzoate|sorbate", "a preservative"),
    (r"no\s+artificial\s+sweeteners?", r"sucralose|aspartame|acesulfame|saccharin|\bins\s*95[0-5]\b", "an artificial sweetener"),
    (r"no\s+artificial\s+(?:colou?rs?|dyes?)", r"tartrazine|sunset\s+yellow|carmoisine|allura|brilliant\s+blue|synthetic\s+(?:food\s+)?colou?r", "an artificial colour"),
    (r"no\s+soy\b|soy[\s-]*free", r"\bsoya?\b", "soy"),
]
RDA = (45.7, 54.0)                       # grams of protein a day for an adult woman and man, ICMR-NIN 2020
OK, BAD, UNSURE = "matches", "does not match", "cannot tell"


def _flat(s):
    return re.sub(r"[^a-z0-9%]+", " ", str(s).lower()).strip()


def _sugar_per_100g(text):
    """The total sugars figure in the first number column. Used only when the table's first column is per 100 g."""
    if not re.search(r"per\s*100\s*g", text, re.I):
        return None
    m = re.search(r"(?:total\s+)?sugars?\s*(?:\(\s*g\s*\))?[^\d\n]{0,12}(\d+(?:\.\d+)?)", text, re.I)
    return float(m.group(1)) if m else None


def check(front, label, back_text):
    """front: raw readings of the front. label: food.Label of the back. Returns [dict(claim, verdict, why)]."""
    try:
        d = first_json(front["fields"])
    except ValueError:
        return []
    seen, out = _flat(front["text"]), []
    say = lambda claim, verdict, why: out.append(dict(claim=claim, verdict=verdict, why=why))
    numbers = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", front["text"].replace(",", ""))}
    numbers |= {float(x) * 1000 for x in re.findall(r"(\d+(?:\.\d+)?)\s*kg\b", front["text"], re.I)}
    v, inside = label.values, label.ingredients

    grams = _number(d.get("protein_g"))
    if grams is not None and grams in numbers:
        per = _flat(d.get("protein_per") or "")
        want = {"serving": v.get("protein_g_per_serving"), "100": v.get("protein_g_per_100g")}
        kind = "100" if "100" in per else "serving" if "serv" in per or "scoop" in per else None
        name = f"{grams:g} g protein" + (" per 100 g" if kind == "100" else " per serving" if kind else "")
        back = want.get(kind)
        if kind is None:
            if grams in want.values():
                say(name, OK, "the same number is in the nutrition table")
            else:
                say(name, UNSURE, "the front does not say per how much")
        elif back is None:
            say(name, UNSURE, "that figure could not be read on the back")
        elif abs(back - grams) <= max(.6, .03 * back):
            say(name, OK, f"the back says {back:g} g")
        else:
            say(name, BAD, f"the back says {back:g} g")
    weight = _number(d.get("net_weight_g"))
    if weight is not None and weight in numbers and v.get("net_weight_g"):
        back = v["net_weight_g"]
        say(f"Net weight {weight:g} g", OK if abs(back - weight) < .5 else BAD, f"the back says {back:g} g")

    claims = d.get("claims") if isinstance(d.get("claims"), list) else []
    for c in dict.fromkeys(str(c).strip() for c in claims if c):
        flat = _flat(c)
        if not flat or flat not in seen:
            continue
        for claim, against, what in RULES:
            if re.search(claim, c, re.I):
                found = re.search(against, inside, re.I)
                if not inside:
                    say(c, UNSURE, "the ingredients could not be read")
                elif found:
                    word = found.group(0).lower()
                    say(c, BAD, f"the ingredients list {word}" + ("" if word in what else f", which is {what}"))
                else:
                    say(c, OK, f"no {what.removeprefix('an ').removeprefix('a ')} was found in the ingredients")
        if re.search(r"sugar[\s-]*free|zero\s+sugar", c, re.I):
            s = _sugar_per_100g(back_text)
            say(c, *((UNSURE, "total sugars per 100 g could not be read") if s is None else
                     (OK if s <= .5 else BAD, f"the back says {s:g} g of sugars in 100 g; the limit for this claim is 0.5 g")))
        if re.search(r"(?:high|rich)\s+(?:in\s+)?protein|protein[\s-]*rich", c, re.I):
            p = label.protein_percent
            best = max(p or 0, v.get("protein_g_per_serving") or 0)
            say(c, *((UNSURE, "the protein figure could not be read") if p is None else
                     (OK if best >= .2 * RDA[1] else BAD if best < .2 * RDA[0] else UNSURE,
                      f"the back says {p:g} g in 100 g; this claim needs a fifth of a day's protein, about {.2 * RDA[1]:.0f} g")))
        if re.search(r"100\s*%.*(?:isolate)|only\s+(?:whey\s+)?isolate|pure\s+(?:whey\s+)?isolate", c, re.I):
            if not label.kinds:
                say(c, UNSURE, "the protein source could not be read")
            else:
                say(c, OK if label.kinds == ("whey isolate",) else BAD, f"the ingredients list {' and '.join(label.kinds)}")
    return out
