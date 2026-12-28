"""A doctor's handwritten medicine name: Patram reads it, a trained ranker offers three names, the person picks, code compares the salt.

Similar names are only ever offered. Nothing here chooses a medicine.
"""
import re
from difflib import SequenceMatcher

from . import learned
from .composition import Unparsed, drug_name


def flat(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


def readable(raw):
    return "" if "not visible" in raw["word"].lower() else flat(raw["word"])


def closest(raw, names, n=3):
    """The names spelled most like the reading. Used before we trained a model, and kept to compare with."""
    w = readable(raw)
    return sorted(names, key=lambda x: -SequenceMatcher(None, w, x).ratio())[:n] if w else []


def shortlist(raw, names, n=3):
    """The names a person chooses from, ranked by the model trained on Patram's own mistakes."""
    return learned.rank(raw, names, n)


def salt(text):
    """The drug alone: 'Cetirizine Hydrochloride' and 'Cetirizine' are the same drug, 'Ketoconazole (Cream)' is ketoconazole."""
    plain = re.sub(r"\(.*?\)", "", text).strip()
    try:
        got = drug_name(plain)
        return got if isinstance(got, str) else got[0]
    except Unparsed:
        return plain.lower()


def official(text, products):
    """Every strength of that drug alone on the government list, with a usable price."""
    want = salt(text)
    return [p for p in products if p.unit_price and len(p.comp.ingredients) == 1 and p.comp.ingredients[0].name == want]
