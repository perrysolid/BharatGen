"""Score printed prescriptions, line by line.

  python evaluate_prescriptions.py                 score the saved Patram readings (no GPU)
  python evaluate_prescriptions.py --live bf16     read the pages again with Patram, then score (GPU)
  python evaluate_prescriptions.py --hard          the harder set: handwriting-style fonts, phone-photo look
"""
import argparse
import json
from pathlib import Path

from stwin import brands, match, prescription
from stwin.reader import Patram, save_json

HERE = Path(__file__).parent


def meaning(text, table):
    """Drug, strength and form. Salts and coats are left out because the brand list does not always give them."""
    c = brands.resolve(text, table, match.load()[0])[0]
    return c.form, sorted((i.name, i.mg, i.release == "prolonged") for i in c.ingredients)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--live", choices=["bf16", "8bit", "4bit"])
    a.add_argument("--hard", action="store_true")
    o = a.parse_args()
    kind = "prescriptions_hard" if o.hard else "prescriptions"
    PAGES = HERE / "eval" / kind
    truth = json.loads((PAGES / "truth.json").read_text())
    store = HERE / "eval" / "readings" / f"{kind}_{o.live or 'bf16'}{'_live' if o.live else ''}.json"
    raw = json.loads(store.read_text()) if store.exists() else {}
    if o.live:
        todo = [p for p in truth if p not in raw]
        patram = Patram(o.live) if todo else None
        for p in todo:
            raw[p] = patram.read(PAGES / p, prescription.PROMPTS, prescription.MAX_TOKENS)
            save_json(store, raw)
            print(p, sum(raw[p]["seconds"].values()), flush=True)
    if set(raw) < set(truth):
        raise SystemExit(f"Readings are missing in {store}. Run with --live bf16 on a GPU.")
    table = brands.load()
    n = dict(lines=0, medicine_right=0, medicine_wrong=0, medicine_not_accepted=0, should_not_accept=0, rightly_not_accepted=0,
             times_right=0, times_wrong=0, times_left_blank=0, days_right=0, days_wrong=0, days_left_blank=0, invented_lines=0)
    for page, lines in truth.items():
        got = {i["written"].lower().split()[0] if i["written"].split() else "": i for i in prescription.judge(raw[page], table, match.load()[0])}
        n["invented_lines"] += len(set(got) - {x["name"].lower() for x in lines})
        for x in lines:
            n["lines"] += 1
            g = got.get(x["name"].lower())
            accepted = g is not None and g["status"] == "found"
            n["should_not_accept"] += x["means"] is None
            if not accepted:
                n["rightly_not_accepted" if x["means"] is None else "medicine_not_accepted"] += 1
            else:
                ok = x["means"] is not None and meaning(g["text"], table) == meaning(x["means"], table)
                n["medicine_right" if ok else "medicine_wrong"] += 1
                if not ok:
                    print("  WRONG", page, x, g["written"])
            for part in ("times", "days"):
                value = g[part] if g else None
                if not value:
                    n[f"{part}_left_blank" if x[part] else f"{part}_right"] += 1
                else:
                    n[f"{part}_right" if value == x[part] else f"{part}_wrong"] += 1
                    if value != x[part]:
                        print("  WRONG", part, page, x, value)
    print(f"{len(truth)} made-up prescriptions, {'handwriting-style fonts, phone-photo look' if o.hard else 'printed'}")
    for k, v in n.items():
        print(f"  {k.replace('_', ' '):24} {v}")
    save_json(HERE / "results" / f"{kind}_{o.live or 'bf16'}.json", n)


if __name__ == "__main__":
    main()
