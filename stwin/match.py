"""Decide whether a price-list product is the same medicine as the strip.

SAME   every detail agrees and an official price exists
ASK    looks the same, but a pharmacist or doctor must confirm (reason given)
NONE   nothing in the list is the same; near misses are explained, never offered
UNREAD the strip could not be read with certainty
"""
import csv
from dataclasses import dataclass, field
from pathlib import Path

from .composition import Composition, Unparsed, pack_units, parse

LIST = Path(__file__).parent.parent / "data" / "janaushadhi_2026-12-27.csv"

# Small dose changes matter for these, so even an exact match goes to a doctor.
CAREFUL = {"warfarin", "levothyroxine", "phenytoin", "carbamazepine", "oxcarbazepine", "sodium valproate",
           "divalproex", "valproic acid", "lithium carbonate", "digoxin", "cyclosporine", "tacrolimus",
           "sirolimus", "everolimus", "mycophenolate mofetil", "theophylline", "methotrexate", "lamotrigine", "levetiracetam",
           "topiramate", "phenobarbitone", "phenobarbital", "acenocoumarol", "flecainide", "azathioprine",
           "misoprostol", "mifepristone", "dabigatran", "rivaroxaban", "apixaban", "edoxaban"}
# Salts of these are not interchangeable, so an unstated salt cannot be ignored.
SALT_MATTERS = {"metoprolol", "diclofenac"}


@dataclass
class Product:
    code: str
    name: str
    pack: str
    mrp: float
    comp: Composition

    @property
    def unit_price(self):
        n = pack_units(self.pack)
        return round(self.mrp / n, 4) if n and self.mrp > 0 else None


@dataclass
class Result:
    decision: str
    reasons: list = field(default_factory=list)
    product: Product | None = None
    near: list = field(default_factory=list)      # (product, why it is not the same)
    brand_unit_price: float | None = None

    @property
    def saving_percent(self):
        if self.decision != "SAME" or not self.brand_unit_price:
            return None
        return round(100 * (1 - self.product.unit_price / self.brand_unit_price), 1)


def load(path=LIST):
    products, skipped = [], []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            try:
                comp = parse(r["generic_name"])
            except Unparsed as e:
                skipped.append((r["generic_name"], str(e)))
                continue
            products.append(Product(r["drug_code"], r["generic_name"], r["unit_size"], float(r["mrp"] or 0), comp))
    return products, skipped


def compare(a: Composition, b: Composition):
    """Return (blocking differences, doubts) between strip a and product b."""
    diff, doubt = [], []
    if a.names != b.names:
        return ["different drugs"], []
    for x, y in zip(a.ingredients, b.ingredients):
        if abs(x.mg - y.mg) > 1e-6:
            diff.append(f"{x.name}: your strip is {x.mg:g} mg, this is {y.mg:g} mg")
        rx, ry = x.release or "plain", y.release or "plain"
        rx, ry = ("plain" if r == "immediate" else r for r in (rx, ry))
        if rx != ry:
            if "prolonged" in (rx, ry):
                slow = "your strip is" if rx == "prolonged" else "this one is"
                diff.append(f"{x.name}: {slow} slow release, the other is not")
            else:
                doubt.append(f"{x.name}: only one of the two states a stomach-protecting coat")
        if x.salt and y.salt and x.salt != y.salt:
            (diff if x.name in SALT_MATTERS else doubt).append(f"{x.name}: different salt ({x.salt} and {y.salt})")
        elif x.salt != y.salt and x.name in SALT_MATTERS:
            doubt.append(f"{x.name}: the salt is stated on only one of the two")
    if a.form != b.form:
        doubt.append(f"your strip is a {a.form}, this is a {b.form}")
    return diff, doubt


def find(strip: Composition, products, brand_mrp=None, brand_units=None):
    unit = round(brand_mrp / brand_units, 4) if brand_mrp and brand_units else None
    exact, ask, near = [], [], []
    for p in products:
        diff, doubt = compare(strip, p.comp)
        if diff == ["different drugs"]:
            continue
        if diff:
            near.append((p, "; ".join(diff + doubt)))
        elif p.unit_price is None:
            near.append((p, "same medicine, but the official list gives no usable price"))
        elif doubt:
            ask.append((p, doubt))
        else:
            exact.append(p)
    near.sort(key=lambda t: t[0].name)
    careful = sorted(strip.names & CAREFUL)
    if exact:
        best = min(exact, key=lambda p: p.unit_price)
        if careful:
            return Result("ASK", [f"{', '.join(careful)}: small changes matter, so only your doctor should change the brand"],
                          best, near, unit)
        return Result("SAME", ["same drug, strength, release type and form"], best, near, unit)
    if ask:
        p, doubt = min(ask, key=lambda t: (len(t[1]), t[0].unit_price))
        if careful:
            doubt = doubt + [f"{', '.join(careful)}: small changes matter"]
        return Result("ASK", doubt, p, near, unit)
    return Result("NONE", ["no product in the official list is the same"], None, near, unit)
