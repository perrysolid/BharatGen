"""A small model that learned how Patram misreads doctors' handwriting. It ranks medicine names for a reading; a person still picks.

Trained by scripts/train_handwriting.py on the dataset's training part only. Weights are in data/handwriting_model.json.
"""
import json
import math
import re
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).parent.parent / "data" / "handwriting_model.json"


def clean(raw):
    """The two readings: the word, and the word spelled out, where ? is a letter Patram could not read."""
    word = "" if "not visible" in raw["word"].lower() else re.sub(r"[^a-z]", "", raw["word"].lower())
    letters = "" if "not visible" in raw.get("letters", "").lower() else re.sub(r"[^a-z?]", "", raw.get("letters", "").lower())
    return word, letters if len(letters) <= 24 else ""             # a very long spelling is Patram repeating itself


def distance(read, name, cost):
    """Edit distance where a swap Patram often makes costs less. cost: {'ab': price of reading a for a true b}."""
    row = [0.0]
    for c in name:
        row.append(row[-1] + cost.get("_" + c, 1.0))
    for a in read:
        new = [row[0] + cost.get(a + "_", 1.0)]
        for j, b in enumerate(name):
            swap = 0.0 if a == b else .35 if a == "?" else cost.get(a + b, 1.0)
            new.append(min(row[j] + swap, row[j + 1] + cost.get(a + "_", 1.0), new[j] + cost.get("_" + b, 1.0)))
        row = new
    return row[-1] / max(len(read), len(name), 1)


def features(word, letters, name, cost):
    out = []
    for r in (word, letters):
        if not r:
            out += [0.0] * 7
            continue
        same = next((i for i, (a, b) in enumerate(zip(r, name)) if a != b), min(len(r), len(name)))
        pairs = lambda s: {s[i:i + 2] for i in range(len(s) - 1)}
        out += [SequenceMatcher(None, r, name).ratio(), -distance(r, name, cost), same / len(name), float(r[0] == name[0]), float(r[-1] == name[-1]),
                -abs(len(r) - len(name)) / len(name), len(pairs(r) & pairs(name)) / max(len(pairs(r) | pairs(name)), 1)]
    return out


@lru_cache(1)
def model():
    return json.loads(FILE.read_text())


@lru_cache(20_000)
def parts(s):
    """The letters and letter pairs in a name, numbered so repeats count."""
    seen, out = {}, set()
    for x in [*s, *(s[i:i + 2] for i in range(len(s) - 1)), "^" + s[:1]]:
        seen[x] = seen.get(x, 0) + 1
        out.add((x, seen[x]))
    return frozenset(out)


@lru_cache(4096)
def likely(word, letters, names, keep=300):
    """A quick first pass over a long list: the names sharing most letters with either reading."""
    reads = [parts(r) for r in (word, letters.replace("?", "")) if r]
    near = lambda name: max(2 * len(r & parts(name)) / (len(r) + len(parts(name))) for r in reads)
    return sorted(names, key=lambda x: (-near(x), x))[:keep]


def rank(raw, names, n=3, m=None):
    word, letters = clean(raw)
    if len(word) < 2 and len(letters.replace("?", "")) < 3:
        return []
    m = m or model()
    if len(names) > 300:
        names = likely(word, letters, tuple(names))
    score = lambda name: math.fsum(w * f for w, f in zip(m["weights"], features(word, letters, name, m["cost"])))
    return sorted(names, key=lambda x: (-score(x), x))[:n]
