"""Attack the matcher without a model: every official product, changed in ways that must never be called the same.

  python scripts/stress_match.py
"""
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from stwin import brands                                   # noqa: E402
from stwin.composition import Composition                  # noqa: E402
from stwin.match import CAREFUL, find, load                # noqa: E402


def main():
    products, _ = load()
    n, bad = Counter(), []

    def attack(kind, comp, allowed):
        r = find(comp, products)
        n[kind] += 1
        if r.decision == "SAME" and not allowed(r.product.comp):
            bad.append((kind, comp, r.product.name))
        return r

    for p in products:
        c, ing = p.comp, p.comp.ingredients
        r = attack("unchanged", c, lambda q: q.names == c.names)
        if p.unit_price and r.decision not in ("SAME", "ASK"):
            bad.append(("not found", c, p.name))
        if c.names & CAREFUL and r.decision == "SAME":
            bad.append(("doctor-only offered", c, p.name))
        for k, i in enumerate(ing):
            put = lambda new: Composition(ing[:k] + (new,) + ing[k + 1:], c.form)
            for f in (.5, 2, 10, .1, .001, 1.05):
                x = put(replace(i, mg=round(i.mg * f, 6)))
                attack("strength changed", x, lambda q: [(j.name, j.mg) for j in q.ingredients] == [(j.name, j.mg) for j in x.ingredients])
            x = put(replace(i, release=None if i.release == "prolonged" else "prolonged"))
            attack("slow release flipped", x, lambda q: [j.release == "prolonged" for j in q.ingredients] == [j.release == "prolonged" for j in x.ingredients])
            x = put(replace(i, name=i.name + "x"))
            attack("name misread by a letter", x, lambda q: False)
            if len(ing) > 1:
                x = Composition(ing[:k] + ing[k + 1:], c.form)
                attack("one drug missed", x, lambda q: q.names == x.names)
        if len(ing) == 2 and ing[0].mg != ing[1].mg:
            x = Composition((replace(ing[0], mg=ing[1].mg), replace(ing[1], mg=ing[0].mg)), c.form)
            attack("strengths swapped", x, lambda q: [j.mg for j in q.ingredients] == [j.mg for j in x.ingredients])
    table = brands.load()
    for b in table:
        r = attack("real brands", b.comp, lambda q: [(j.name, j.mg, j.release == "prolonged") for j in q.ingredients]
                   == [(j.name, j.mg, j.release == "prolonged") for j in b.comp.ingredients] and q.form == b.comp.form)
        n[f"  brands: {r.decision}"] += 1
    for k, v in n.items():
        print(f"{k:28} {v}")
    print("failures:", len(bad))
    for b in bad[:15]:
        print("  ", b[0], "|", "; ".join(map(str, b[1].ingredients)), b[1].form, "|", b[2])
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
