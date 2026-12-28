"""Look up a brand name, and list other brands with the same composition.

The table is a dated snapshot (March 2025), so its prices are a guide; every row links
to the shop's own page for today's price. Names are matched exactly, never by similarity:
look-alike brand names are a known cause of harm.
"""
import csv
import re
import subprocess
import sys
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from .composition import FORMS, Composition, Unparsed, _find, parse
from .match import CAREFUL, compare

TABLE = Path(__file__).parent.parent / "data" / "brands_2025-03.csv"
DATE = "March 2025"
COAT = "only one of the two states a stomach-protecting coat"
# Pages for a person to open. These shops ask robots not to crawl their search pages, so the app never fetches them.
SHOPS = [("Tata 1mg", "https://www.1mg.com/search/all?name={}"), ("PharmEasy", "https://pharmeasy.in/search/all?name={}"),
         ("Netmeds", "https://www.netmeds.com/products?q={}"), ("Apollo Pharmacy", "https://www.apollopharmacy.in/search-medicines/{}")]


@dataclass
class Brand:
    name: str
    maker: str
    comp: Composition
    units: int
    mrp: float
    url: str
    unsure: bool

    @property
    def unit_price(self):
        return round(self.mrp / self.units, 2)


@lru_cache(maxsize=50_000)
def key(text):
    """'Tab. Pantocid 40 mg' and "Pantocid 40mg Tablet 15'S" both become 'pantocid 40'."""
    t = re.sub(r"^\s*(?:tab(?:let)?s?|cap(?:sule)?s?|t|c)\s*[.:]?\s+", "", text.lower())
    t = re.split(r"\b(?:tab(?:let)?s?|cap(?:sule)?s?)\b", t)[0]
    for _, pat in FORMS[:7]:
        t = re.sub(pat, " ", t)
    t = re.sub(r"(\d)\s*mg\b", r"\1 ", t)
    return " ".join(re.findall(r"[a-z]+|\d+(?:\.\d+)?|\+", t))


def load(path=TABLE):
    if not path.exists():
        print("Building the brand table from the public dataset (32 MB, first run only)...", flush=True)
        subprocess.run([sys.executable, str(TABLE.parent.parent / "scripts" / "import_brands.py")], check=True)
    with open(path, newline="", encoding="utf-8") as f:
        return [Brand(r["brand"], r["maker"], parse(r["composition"]), int(r["units"]), float(r["mrp"]), r["url"], r["release_unsure"] == "1")
                for r in csv.DictReader(f)]


def lookup(text, brands):
    """Return (brand, choices). A brand only when the name fits one composition; otherwise names to choose from."""
    q, form = key(text), _find(FORMS, text)
    if not re.search(r"[a-z]{3}", q):
        return None, []
    hits = [b for b in brands if key(b.name) == q and (form is None or b.comp.form == form)]
    if hits and len({b.comp for b in hits}) == 1:
        return min(hits, key=lambda b: b.unit_price), []
    if not hits:
        hits = [b for b in brands if key(b.name).startswith(q + " ")]
    return None, sorted({b.name for b in hits})[:12]


def resolve(text, brands, products):
    """Turn typed or prescribed words into (composition, brand or None, choices).

    A brand name such as 'Dolo 500 mg' has the same shape as a drug name, so a name is taken
    as a drug only when the official list or the brand table knows that drug.
    """
    brand, choices = lookup(text, brands)
    if brand:
        return brand.comp, brand, []
    try:
        comp = parse(text)
    except Unparsed:
        if choices:
            return None, None, choices
        raise
    known = {n for p in products for n in p.comp.names} | {n for b in brands for n in b.comp.names}
    if comp.names <= known:
        return comp, None, []
    if choices:
        return None, None, choices
    raise Unparsed(f"{', '.join(sorted(comp.names - known))} is not a drug or brand on the lists")


def similar(name, strength, brands, limit=3):
    """Names on the list that look like a misread name and exist in the same strength. Only ever offered to a person, never chosen."""
    word, number = re.sub(r"[^a-z]", "", name.lower()), re.search(r"\d+(?:\.\d+)?", strength or "")
    if len(word) < 4 or not number:
        return []
    mg, best = float(number.group()), {}
    for b in brands:
        if not any(abs(i.mg - mg) < 1e-6 for i in b.comp.ingredients):
            continue
        drugs = [i.name for i in b.comp.ingredients]
        for first, shown in ((key(b.name).split(" ")[0], b.name), *([(drugs[0].replace(" ", ""), f"{drugs[0].capitalize()} {mg:g} mg {b.comp.form}")] if len(drugs) == 1 else [])):
            if first not in best and abs(len(first) - len(word)) < 4:
                best[first] = (SequenceMatcher(None, word, first).ratio(), shown)
    return [shown for score, shown in sorted(best.values(), key=lambda t: (-t[0], t[1]))[:limit] if score >= .6]


def alternatives(comp, brands, limit=5):
    """Cheapest brand of each maker with the same composition. Empty for medicines only a doctor should switch."""
    if comp.names & CAREFUL:
        return []
    best = {}
    for b in brands:
        if b.unsure or b.comp.names != comp.names:
            continue
        diff, doubt = compare(comp, b.comp)
        if diff or any(COAT not in d for d in doubt):
            continue
        if b.maker not in best or b.unit_price < best[b.maker].unit_price:
            best[b.maker] = b
    return sorted(best.values(), key=lambda b: (b.unit_price, b.name))[:limit]


def shop_links(comp):
    slow = any(i.release == "prolonged" for i in comp.ingredients)
    words = " ".join(f"{i.name} {i.mg:g} mg" for i in comp.ingredients) + (" sr" if slow else "") + " " + comp.form
    return [dict(shop=n, url=u.format(quote(words)), find=u.format("")) for n, u in SHOPS]
