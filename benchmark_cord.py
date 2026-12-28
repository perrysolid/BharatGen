"""Public benchmark: does reading twice and cross-checking catch Patram's mistakes on documents other than medicine packs?

CORD v2 (NAVER Clova, CC BY 4.0): 100 test photos of real receipts, with the printed total as the answer.
The test photos are only read and scored. Nothing is trained or tuned on them.

  python benchmark_cord.py                 score the saved Patram readings (no GPU)
  python benchmark_cord.py --live 4bit     read the receipts again with Patram, then score (GPU; pip install datasets)
"""
import argparse
import json
import re
from pathlib import Path

from stwin.reader import Patram, first_json, save_json

HERE = Path(__file__).parent
REVISION = "7f0115a4b758a71d6473b8d085751692da2fef98"
PROMPTS = {
    "text": ("Transcribe this receipt word for word, one printed line per line, with every number. "
             "Mark anything you cannot read as [unclear]. If there is no readable text, reply only: NOT VISIBLE"),
    "fields": ('Read the final total amount on this receipt. Reply with JSON only: {"total": ""}\n'
               "total: the amount to pay as printed, not the subtotal, the cash given or the change. Use null if it is not printed or not readable."),
}
MAX_TOKENS = {"text": 900, "fields": 60}


def amount(text):
    """'Rp 45.500', '45,500' and '45,500.00' are all 45500."""
    t = re.sub(r"[.,]00$", "", re.sub(r"[^\d.,]", "", str(text or "")).strip(".,"))
    digits = re.sub(r"\D", "", t)
    return int(digits) if digits else None


def one_prompt(raw):
    # Patram often replies "28,000" without the JSON around it. Accepted since the first scoring, for both methods.
    if re.fullmatch(r'\s*"?(?:rp\.?)?\s*\d[\d.,]*"?\s*', raw["fields"], re.I):
        return amount(raw["fields"])
    try:
        return amount(first_json(raw["fields"]).get("total"))
    except ValueError:
        return None


def checked(raw):
    """Keep the answer only if the separate transcription also prints that amount on a total line."""
    got = one_prompt(raw)
    lines = raw["text"].lower().splitlines()
    near = [" ".join(lines[i:i + 2]) for i, line in enumerate(lines) if "total" in line and not re.search(r"sub\s*-?\s*total", line)]
    seen = {amount(x) for line in near for x in re.findall(r"\d[\d.,]*", line)}
    return got if got in seen else None


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--live", choices=["bf16", "8bit", "4bit"])
    a.add_argument("--read-only", action="store_true", help="with --live: save readings without showing any score")
    o = a.parse_args()
    store = HERE / "eval" / "readings" / f"cord_4bit{'_live' if o.live else ''}.json"
    raw = json.loads(store.read_text()) if store.exists() else {}
    if o.live:
        from datasets import load_dataset
        rows = load_dataset("naver-clova-ix/cord-v2", split="test", revision=REVISION)
        patram, tmp = Patram(o.live), HERE / "cord_page.png"
        for n, row in enumerate(rows):
            if str(n) in raw:
                continue
            total = json.loads(row["ground_truth"])["gt_parse"].get("total")
            row["image"].convert("RGB").save(tmp)
            raw[str(n)] = {**patram.read(tmp, PROMPTS, MAX_TOKENS), "truth": total.get("total_price") if isinstance(total, dict) else None}
            save_json(store, raw)
            print(n, sum(raw[str(n)]["seconds"].values()), flush=True)
        tmp.unlink(missing_ok=True)
        if o.read_only:
            return print(f"Saved {len(raw)} readings to {store}")
    if len(raw) != 100:
        raise SystemExit(f"{len(raw)} of 100 readings in {store}. Run with --live 4bit on a GPU.")
    rows = [r for r in raw.values() if isinstance(r["truth"], str) and amount(r["truth"])]
    out = dict(receipts=len(rows), left_out_no_single_total=len(raw) - len(rows))
    print(f"CORD v2 test: {len(rows)} receipts with one labelled total ({out['left_out_no_single_total']} left out)")
    for name, method in (("one_prompt", one_prompt), ("cross_checked", checked)):
        got = [(method(r), amount(r["truth"])) for r in rows]
        given = sum(g is not None for g, _ in got)
        right = sum(g == t for g, t in got)
        out[name] = dict(answered=given, right=right, wrong=given - right)
        print(f"  {name:14} answered {given}, right {right}, wrong {given - right}")
    secs = sorted(sum(r["seconds"].values()) for r in raw.values())
    out["median_seconds"] = secs[len(secs) // 2]
    print(f"  median {out['median_seconds']:.1f} s a receipt")
    save_json(HERE / "results" / "cord_4bit.json", out)


if __name__ == "__main__":
    main()
