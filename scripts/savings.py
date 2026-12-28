"""How many real brands have an exact twin, and how much less does it cost?

Brand MRPs are from March 2025 and Jan Aushadhi MRPs from December 2026. Each brand counts once, however much it sells.
"""
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from stwin import brands, match                            # noqa: E402
from stwin.reader import save_json                         # noqa: E402

products, _ = match.load()
table = [b for b in brands.load() if not b.unsure]
known = {}
saved = []
for b in table:
    if b.comp not in known:
        known[b.comp] = match.find(b.comp, products)
    r = known[b.comp]
    if r.decision == "SAME":
        saved.append(100 * (1 - r.product.unit_price / b.unit_price))
out = dict(brands=len(table), with_exact_twin=len(saved), twin_costs_less=sum(s > 0 for s in saved),
           median_saving_percent=round(median(saved), 1), costs_half_or_less=sum(s >= 50 for s in saved))
for k, v in out.items():
    print(f"{k.replace('_', ' '):24} {v}")
save_json(ROOT / "results" / "savings.json", out)
