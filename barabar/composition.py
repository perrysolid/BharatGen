"""Turn a printed medicine name into an exact composition.

The same parser reads the strip (as transcribed by Patram) and the official
price list, so both sides are held to the same rules. Anything it cannot parse
with certainty raises Unparsed: it never guesses.
"""
import re
from dataclasses import dataclass


class Unparsed(ValueError):
    """The text does not state a full, unambiguous composition."""


# Different spellings or names of one drug. Deliberately explicit: there is no
# fuzzy matching, because look-alike drug names are a known cause of harm.
SYNONYMS = {
    "acetaminophen": "paracetamol", "frusemide": "furosemide",
    "amoxycillin": "amoxicillin", "acetylsalicylic acid": "aspirin",
    "acetyl salicylic acid": "aspirin", "ciclosporin": "cyclosporine",
    "cyclosporin": "cyclosporine", "thyroxine": "levothyroxine",
    "l-thyroxine": "levothyroxine", "chlorthalidon": "chlorthalidone",
    "salbutamol": "albuterol", "torasemide": "torsemide",
    "cetrizine": "cetirizine", "levocetrizine": "levocetirizine",
    "glimipride": "glimepiride", "rosuvastain": "rosuvastatin",
    "sulphamethoxazole": "sulfamethoxazole", "cephalexin": "cefalexin",
    "lignocaine": "lidocaine", "hydroxy chloroquine": "hydroxychloroquine",
    "sulphasalazine": "sulfasalazine", "ethinyl estradiol": "ethinylestradiol",
}
SALTS = {
    "hydrochloride": "hydrochloride", "hcl": "hydrochloride", "hydrchloride": "hydrochloride",
    "sodium": "sodium", "potassium": "potassium", "calcium": "calcium", "magnesium": "magnesium",
    "succinate": "succinate", "tartrate": "tartrate", "besylate": "besylate", "besilate": "besylate",
    "maleate": "maleate", "fumarate": "fumarate", "hydrobromide": "hydrobromide",
    "phosphate": "phosphate", "sulphate": "sulfate", "sulfate": "sulfate", "mesylate": "mesylate",
    "mesilate": "mesylate", "etexilate": "etexilate", "medoxomil": "medoxomil",
    "oxalate": "oxalate", "citrate": "citrate", "acetate": "acetate", "nitrate": "nitrate",
    "bisulphate": "bisulfate", "bisulfate": "bisulfate", "trihydrate": None, "dihydrate": None,
    "monohydrate": None, "anhydrous": None, "hemihydrate": None,
}
# Here the word is the drug itself, not a salt of something else.
WHOLE_NAMES = ("potassium chloride", "sodium bicarbonate", "calcium carbonate", "ferrous sulphate",
               "magnesium sulphate", "sodium valproate", "valproate sodium", "lithium carbonate",
               "sodium citrate", "potassium citrate", "zinc sulphate", "sodium chloride",
               "calcium citrate", "calcium acetate", "sodium picosulfate", "isosorbide mononitrate")

RELEASE = [
    ("prolonged", r"(?:prolonged|extended|sustained|controlled|modified|slow)[\s-]*rel[ea]*se[d]?|\((?:sr|er|xr|xl|cr|mr|pr)\)|\b(?:sr|er|xr|xl|cr)\b"),
    ("gastro", r"(?:gastro|gastric)[\s-]*resist[ae]n(?:t|ce)|enteric[\s-]*coated|delayed[\s-]*rel[ea]*se|\((?:gr|ec|dr)\)"),
    ("immediate", r"(?:conventional|immediate)[\s-]*release|\(ir\)"),
]
FORMS = [
    ("orally disintegrating tablet", r"(?:oral(?:ly)?|mouth)[\s-]*(?:disintegrating|dissolving)[\s-]*tab(?:let)?s?|\bodt\b"),
    ("dispersible tablet", r"dispersible[\s-]*tab(?:let)?s?|\btab(?:let)?s?\s*dt\b"),
    ("chewable tablet", r"chewable[\s-]*tab(?:let)?s?"),
    ("sublingual tablet", r"sub[\s-]*lingual[\s-]*tab(?:let)?s?"),
    ("effervescent tablet", r"effervescent[\s-]*tab(?:let)?s?"),
    ("vaginal tablet", r"vaginal[\s-]*(?:tab(?:let)?s?|pessar\w+)"),
    ("softgel capsule", r"soft[\s-]*(?:gel(?:atin)?)[\s-]*cap(?:sule)?s?"),
    ("tablet", r"\btab(?:let)?s?\b"),
    ("capsule", r"\bcap(?:sule)?s?\b"),
    ("other", r"injection|\binj\b|syrup|suspension|cream|gel\b|ointment|drops|solution|lotion|powder|sachet|inhaler|respules|rotacap|spray|infusion|vial|patch|soap|granules|pessar|suppositor|mouth ?wash|strips"),
]
STRENGTH = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(mg|mcg|µg|μg|ug|g|gm|iu|million|billion|%)(?![a-z])", re.I)
NOISE = re.compile(r"\b(?:i\.?p\.?|b\.?p\.?|u\.?s\.?p\.?|ph\.? ?eur|film[\s-]*coated|uncoated|coated|hard gelatin|"
                   r"tab(?:let)?s?|cap(?:sule)?s?|softgel|each|contains?|fixed dose|combination|of|as|for|oral|use|pellets|form|only)\b", re.I)


@dataclass(frozen=True)
class Ingredient:
    name: str
    salt: str | None
    mg: float
    release: str | None = None      # prolonged | gastro | immediate | None = not stated

    def __str__(self):
        kind = {"prolonged": " (slow release)", "gastro": " (stomach-protected)"}.get(self.release, "")
        return f"{self.name}{' ' + self.salt if self.salt else ''} {self.mg:g} mg{kind}"


@dataclass(frozen=True)
class Composition:
    ingredients: tuple[Ingredient, ...]
    form: str

    @property
    def names(self):
        return frozenset(i.name for i in self.ingredients)


def _find(patterns, text):
    for label, pat in patterns:
        if re.search(pat, text, re.I):
            return label
    return None


def _strip(patterns, text):
    for _, pat in patterns:
        text = re.sub(pat, " ", text, flags=re.I)
    return text


def to_mg(number, unit):
    unit = unit.lower()
    value = float(number.replace(",", ""))
    factor = {"mg": 1, "g": 1000, "gm": 1000, "mcg": .001, "µg": .001, "μg": .001, "ug": .001}.get(unit)
    if factor is None:
        raise Unparsed(f"strength in {unit} is not supported")
    return round(value * factor, 6)


def drug_name(text):
    """Return (name, salt) from words such as 'Metoprolol Succinate IP'."""
    t = re.sub(r"\([^)]*\)", " ", text.lower())
    t = re.sub(r"[^a-z0-9\s-]", " ", NOISE.sub(" ", t))
    t = re.sub(r"\s+", " ", t).strip(" -")
    t = SYNONYMS.get(t, t)
    if t.replace("sulfate", "sulphate") in WHOLE_NAMES:
        return ("sodium valproate" if t == "valproate sodium" else t), None
    words, salt = [], None
    for w in t.split():
        if w in SALTS and words:
            salt = SALTS[w] or salt
        else:
            words.append(w)
    name = " ".join(words)
    name = SYNONYMS.get(name, name)
    if not re.search(r"[a-z]{4}", name) or re.search(r"\d", name) or len(words) > 3:
        raise Unparsed(f"no clear drug name in {text!r}")
    return name, salt


def parse(text):
    """Parse e.g. 'Pantoprazole 40mg (Gastro-resistant) and Domperidone 30mg (SR) Capsules IP'."""
    text = re.sub(r"\s+", " ", text.replace("\n", " ")).strip()
    form = _find(FORMS, text)
    if form is None:
        raise Unparsed("form (tablet, capsule...) not stated")
    if form == "other":
        raise Unparsed("only tablets and capsules are supported")
    if re.search(r"\bkit\b|combi ?pack|\bper \d", text, re.I):
        raise Unparsed("combination pack")
    body = _strip(FORMS, text)
    # 'Metoprolol + Chlorthalidone (25/6.25 Mg)' gives strengths in the same order as the names.
    slash = re.search(r"\(?\s*(\d+(?:\.\d+)?(?:\s*mg)?(?:\s*/\s*\d+(?:\.\d+)?(?:\s*mg)?)+)\s*(mg|mcg)?\s*\)?", body, re.I)
    shared = None
    if slash and re.search("mg|mcg", slash.group(0), re.I):
        unit = "mcg" if re.search("mcg", slash.group(0), re.I) else "mg"
        shared = [to_mg(n, unit) for n in re.findall(r"\d+(?:\.\d+)?", slash.group(1))]
        body = body.replace(slash.group(0), " ")
    parts = [p for p in re.split(r"\s+and\s+|\s*&\s*|\s*\+\s*|,(?!\d{3})|\bwith\b", body, flags=re.I) if re.search("[a-z]{3}", p, re.I)]
    if not parts:
        raise Unparsed("no drug name")
    if shared and len(shared) != len(parts):
        raise Unparsed("number of strengths and drugs differ")
    out = []
    for k, part in enumerate(parts):
        release = _find(RELEASE, part)
        core = _strip(RELEASE, part)
        found = STRENGTH.findall(core)
        if shared and not found:
            mg = shared[k]
        elif len(found) == 1:
            mg = to_mg(*found[0])
        elif not found:
            raise Unparsed(f"strength of {part.strip()!r} not stated")
        else:
            raise Unparsed(f"more than one strength for {part.strip()!r}")
        rest = STRENGTH.sub(" ", core)
        if re.search(r"\d", re.sub(r"\([^)]*\)", " ", rest)):
            raise Unparsed(f"unexplained number in {part.strip()!r}")
        name, salt = drug_name(rest)
        out.append(Ingredient(name, salt, mg, release))
    if len({i.name for i in out}) != len(out):
        raise Unparsed("the same drug is listed twice")
    return Composition(tuple(sorted(out, key=lambda i: i.name)), form)


def pack_units(text):
    """Units in a pack: \"10's\" -> 10, '10 Tablets' -> 10. None when not a simple count."""
    m = re.fullmatch(r"\s*(\d+)\s*(?:'?s|tab(?:let)?s?|cap(?:sule)?s?)\s*", text.replace("’", "'"), re.I)
    return int(m.group(1)) if m and int(m.group(1)) else None
