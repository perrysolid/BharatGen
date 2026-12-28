"""Corrupt readings the way a model misreads, and count how many mistakes get through the checks.

  python scripts/stress_reader.py

Strips: Patram's real full-size readings of all 118 photos, with one of the three readings changed.
Prescriptions: perfect readings of the made-up pages, with one line changed.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evaluate import _same, labels                         # noqa: E402
from stwin import brands, match, prescription              # noqa: E402
from stwin.composition import Unparsed, parse              # noqa: E402
from stwin.reader import judge                             # noqa: E402

NUMBER = re.compile(r"\d+(?:\.\d+)?(?=\s*(?:mg|mcg))", re.I)
CHANGES = {
    "strength x10": lambda t: NUMBER.sub(lambda m: f"{float(m[0]) * 10:g}", t),
    "strength halved": lambda t: NUMBER.sub(lambda m: f"{float(m[0]) / 2:g}", t),
    "mg read as mcg": lambda t: re.sub(r"(?<=\d)(\s*)mg\b", r"\1mcg", t, flags=re.I),
    "tablet read as capsule": lambda t: re.sub("tablet", "capsule", t, flags=re.I),
    "slow release dropped": lambda t: re.sub(r"(?:prolonged|extended|sustained)[ -]*release", "", t, flags=re.I),
}


def strips():
    readings = json.loads((ROOT / "eval" / "readings" / "bf16.json").read_text())
    n, wrong = Counter(), []
    for r in labels("all"):
        raw = readings.get(r["id"])
        if not raw or not r["truth"]:
            continue
        truth = parse(r["truth"])
        first = judge(raw)
        if not first.accepted or not _same(first.composition, truth):
            continue
        for kind, change in CHANGES.items():
            for which in ("title", "text", "fields", "two", "all"):
                parts = {"two": ("text", "fields"), "all": ("title", "text", "fields")}.get(which, (which,))
                bad = {**raw, **{p: change(raw[p]) for p in parts}}
                if all(bad[p] == raw[p] for p in parts):
                    continue
                got = judge(bad)
                ok = not got.accepted or _same(got.composition, truth)
                group = "one reading wrong" if len(parts) == 1 else f"{len(parts)} readings wrong the same way"
                n[group] += 1
                n[group + ", accepted wrongly"] += not ok
                if not ok and len(parts) == 1:
                    wrong.append((r["id"], kind, which, "; ".join(map(str, got.composition.ingredients)), got.composition.form))
    return n, wrong


def prescriptions():
    table, products = brands.load(), match.load()[0]
    truth = json.loads((ROOT / "eval" / "prescriptions" / "truth.json").read_text())
    n, wrong = Counter(), []
    plan = {(): "SOS", ("08:00", "20:00"): "1-0-1", ("08:00",): "1-0-0", ("20:00",): "0-0-1", ("08:00", "14:00", "20:00"): "1-1-1"}
    for page, lines in truth.items():
        meds = []
        for x in lines:
            m = NUMBER.search(x["means"] or "")
            meds.append(dict(name=x["name"], strength=f"{m[0]} mg" if m else None, form="Tab" if "tablet" in (x["means"] or "tablet") else "Cap",
                             schedule=plan[tuple(x["times"])], duration=f"{x['days']} days" if x["days"] else None))
        text = "\n".join(" ".join(str(v) for v in (m["form"], m["name"], m["strength"], m["schedule"], m["duration"]) if v) for m in meds)
        base = prescription.judge(dict(text=text, fields=json.dumps(dict(medicines=meds))), table, products)
        for i, x in enumerate(lines):
            n["prescription lines, read perfectly"] += 1
            n["  accepted"] += base[i]["status"] == "found"
            if x["means"] is None and base[i]["status"] == "found":
                wrong.append((page, "accepted an unusable line", base[i]["written"]))
            if x["means"] and (base[i]["times"] != x["times"] or base[i]["days"] != x["days"]):
                wrong.append((page, "times or days", base[i]["written"], base[i]["times"], base[i]["days"]))
            for j in range(len(lines)):
                for field in ("strength", "schedule", "duration"):
                    if i == j or meds[i][field] == meds[j][field] or not meds[j][field]:
                        continue
                    moved = [dict(m) for m in meds]
                    moved[i][field] = meds[j][field]
                    got = prescription.judge(dict(text=text, fields=json.dumps(dict(medicines=moved))), table, products)[i]
                    n["another line's value moved here"] += 1
                    taken = {"strength": got["status"] != "unread", "schedule": bool(got["times"]), "duration": bool(got["days"])}[field]
                    if taken:
                        n["  taken wrongly"] += 1
                        wrong.append((page, field, meds[i]["name"], meds[i][field], "became", meds[j][field]))
    return n, wrong


if __name__ == "__main__":
    bad = []
    for part in (strips, prescriptions):
        counts, wrong = part()
        bad += wrong
        for k, v in counts.items():
            print(f"{k:52} {v}")
    print("mistakes that got through with only one reading wrong:", len(bad))
    for b in bad[:25]:
        print("  ", *b, sep=" | ")
