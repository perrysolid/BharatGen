"""Add the second test set (split "fresh") to eval/labels.csv.

  python scripts/make_fresh_labels.py photo_list.json photo_folder

Answers were typed from the photos themselves before Patram read any of them. The photos were
not used while building S Twin, and near-copies of the first set were removed by image hash.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

LABELS = Path(__file__).resolve().parent.parent / "eval" / "labels.csv"
READABLE = {
    0: "Fluoxetine 20 mg Capsules", 5: "Spironolactone 25 mg Tablets", 7: "Zolpidem Tartrate 10 mg Tablets",
    8: "Betamethasone Sodium Phosphate 0.5 mg Tablets", 10: "Loperamide Hydrochloride 2 mg Tablets",
    12: "Metformin Hydrochloride 500 mg Tablets", 14: "Ofloxacin 200 mg Tablets", 15: "Loratadine 10 mg Tablets",
    17: "Pregabalin 75 mg Capsules", 18: "Paracetamol 500 mg Tablets", 19: "Allopurinol 100 mg Tablets",
    25: "Prochlorperazine Maleate 5 mg Tablets", 27: "Fexofenadine Hydrochloride 30 mg Tablets",
    29: "Metoprolol Succinate 25 mg (Prolonged-release) Tablets", 30: "Citalopram Hydrobromide 20 mg Tablets",
    34: "Betamethasone Sodium Phosphate 1 mg Tablets", 38: "Oxazepam 10 mg Tablets", 40: "Levothyroxine Sodium 50 mcg Tablets",
    42: "Metoclopramide Hydrochloride 10 mg Tablets", 45: "Fexofenadine Hydrochloride 180 mg Tablets",
    46: "Losartan Potassium 50 mg and Amlodipine 5 mg Tablets", 47: "Ticagrelor 90 mg Tablets",
    48: "Alendronate Sodium 70 mg Tablets", 49: "Pantoprazole 40 mg (Gastro-resistant) Tablets", 50: "Frusemide 40 mg Tablets",
    56: "Dabigatran Etexilate 75 mg Capsules", 57: "Diltiazem Hydrochloride 60 mg (Conventional release) Tablets",
    58: "Folic Acid 5 mg Tablets", 61: "Potassium Chloride 600 mg Tablets", 64: "Pregabalin 300 mg Capsules",
    68: "Amlodipine 5 mg Tablets", 69: "Bupropion Hydrochloride 150 mg (Extended release) Tablets", 72: "Febuxostat 40 mg Tablets",
    74: "Cyclosporine 100 mg Capsules", 76: "Ezetimibe 10 mg Tablets", 79: "Hydrochlorothiazide 12.5 mg Tablets",
    80: "Misoprostol 200 mg Tablets", 81: "Isosorbide Mononitrate 20 mg Tablets", 82: "Lansoprazole 30 mg (Gastro-resistant) Capsules",
    85: "Lorazepam 2 mg Tablets", 86: "Losartan Potassium 50 mg Tablets", 90: "Metoprolol Succinate 50 mg (Extended release) Tablets",
    92: "Metronidazole 400 mg Tablets", 93: "Ofloxacin 200 mg Tablets", 94: "Ofloxacin 200 mg and Ornidazole 500 mg Tablets",
    100: "Propranolol Hydrochloride 20 mg Tablets", 106: "Tacrolimus 1 mg Capsules", 111: "Venlafaxine 37.5 mg (Extended release) Tablets",
    112: "Verapamil Hydrochloride 40 mg Tablets", 114: "Warfarin Sodium 3 mg Tablets", 115: "Zolpidem 10 mg Tablets",
}
BRAND_ONLY = "strength only inside the brand name"
REFUSE = {
    11: "animal medicine, a bolus and not a tablet", 16: "inhalation powder", 20: "linagliptin strength not visible", 24: "injection",
    26: BRAND_ONLY, 28: "saline bag", 36: "no strength visible", 37: BRAND_ONLY, 39: "tablet side only, no text", 41: "tablet side only, no text",
    78: "no readable text", 84: BRAND_ONLY, 101: BRAND_ONLY, 102: BRAND_ONLY, 103: BRAND_ONLY, 105: "two packs of different strengths",
    108: BRAND_ONLY, 117: "no strength visible",
}
NOTE = {80: "the pack itself prints 200mg; the real product is 200 mcg"}


def main():
    photos, folder = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]).resolve()
    rows = [r for r in csv.DictReader(LABELS.open(newline="")) if r["split"] != "fresh"]
    seen = {r["sha256"] for r in rows}
    for i in sorted({**READABLE, **REFUSE}):
        path = Path(photos[i]).resolve()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in seen:
            raise SystemExit(f"{path} is already in the first set")
        rows.append(dict(id=f"f{i:03d}", split="fresh", file=str(path.relative_to(folder)), sha256=digest,
                         truth=READABLE.get(i, ""), note=REFUSE.get(i, NOTE.get(i, ""))))
    with LABELS.open("w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print(len(READABLE), "readable,", len(REFUSE), "must be refused")


if __name__ == "__main__":
    main()
