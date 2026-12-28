"""Score protein labels: every number, and whether planted contradictions are caught.

  python evaluate_foods.py                 score the saved Patram readings (no GPU)
  python evaluate_foods.py --live bf16     read the labels again with Patram, then score (GPU)
"""
import argparse
import json
from pathlib import Path

from stwin import food
from stwin.reader import Patram, _number, first_json, save_json

HERE = Path(__file__).parent
PAGES = HERE / "eval" / "foods"


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--live", choices=["bf16", "8bit", "4bit"])
    o = a.parse_args()
    truth = json.loads((PAGES / "truth.json").read_text())
    store = HERE / "eval" / "readings" / f"foods_{o.live or 'bf16'}{'_live' if o.live else ''}.json"
    raw = json.loads(store.read_text()) if store.exists() else {}
    if o.live:
        todo = [p for p in truth if p not in raw]
        patram = Patram(o.live) if todo else None
        for p in todo:
            raw[p] = patram.read(PAGES / p, food.PROMPTS, food.MAX_TOKENS)
            save_json(store, raw)
            print(p, sum(raw[p]["seconds"].values()), flush=True)
    if set(raw) < set(truth):
        raise SystemExit(f"Readings are missing in {store}. Run with --live bf16 on a GPU.")
    n = dict(numbers=0, one_prompt_right=0, one_prompt_wrong=0, checked_right=0, checked_wrong=0,
             contradictions=0, contradictions_caught=0, good_labels=0, good_labels_wrongly_flagged=0)
    for page, t in truth.items():
        try:
            one = first_json(raw[page]["fields"])
        except ValueError:
            one = {}
        got = food.judge(raw[page])
        for k, v in t["values"].items():
            n["numbers"] += 1
            for name, x in (("one_prompt", _number(one.get(k))), ("checked", got.values.get(k))):
                if x is not None:
                    n[f"{name}_{'right' if abs(x - v) < .051 else 'wrong'}"] += 1
                    if abs(x - v) >= .051:
                        print("  WRONG", name, page, k, "read", x, "printed", v)
        kind = "contradictions" if t["conflict"] else "good_labels"
        n[kind] += 1
        n["contradictions_caught" if t["conflict"] else "good_labels_wrongly_flagged"] += bool(got.conflicts)
    print(f"{len(truth)} made-up protein labels, made to look like phone photos")
    for k, v in n.items():
        print(f"  {k.replace('_', ' '):28} {v}")
    save_json(HERE / "results" / f"foods_{o.live or 'bf16'}.json", n)


if __name__ == "__main__":
    main()
