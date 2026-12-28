"""Score the front-and-back check: are true claims confirmed, and contradicted ones caught?

  python evaluate_claims.py       score Patram's saved readings of 12 made-up packs, both sides (no GPU)
"""
import json
from pathlib import Path

from stwin import claims, food
from stwin.reader import save_json

HERE = Path(__file__).parent


def main():
    get = lambda n: json.loads((HERE / "eval" / "readings" / f"{n}_bf16.json").read_text())
    truth = json.loads((HERE / "eval" / "foods_front" / "truth.json").read_text())
    fronts, backs = get("foods_front"), get("foods")
    n = dict(claims=0, true_claims=0, true_confirmed=0, false_claims=0, false_caught=0, wrong_verdicts=0, no_verdict=0)
    for pack, expected in truth.items():
        got = claims.check(fronts[pack], food.judge(backs[pack]), backs[pack]["text"])
        for t in expected:
            hit = [g for g in got if g["claim"].lower().startswith(t["claim"].lower())]
            verdict = hit[0]["verdict"] if hit else claims.UNSURE
            n["claims"] += 1
            n["true_claims" if t["agrees"] else "false_claims"] += 1
            if verdict == claims.UNSURE:
                n["no_verdict"] += 1
                print("  NO VERDICT", pack, t["claim"], hit)
            elif (verdict == claims.OK) == t["agrees"]:
                n["true_confirmed" if t["agrees"] else "false_caught"] += 1
            else:
                n["wrong_verdicts"] += 1
                print("  WRONG", pack, t["claim"], hit)
    print(f"{len(truth)} made-up packs, front and back, made to look like phone photos")
    for k, v in n.items():
        print(f"  {k.replace('_', ' '):18} {v}")
    save_json(HERE / "results" / "claims_bf16.json", n)


if __name__ == "__main__":
    main()
