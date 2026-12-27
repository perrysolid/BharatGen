"""Build data/brands_2025-03.csv from a public dataset of medicine brands.

  python scripts/import_brands.py [medicines.csv]     downloads the dataset when no file is given

Source: https://www.kaggle.com/datasets/drowsyng/medicines-dataset (listed as Apache 2.0, March 2025,
collected by its author from netmeds.com). Prices are the MRPs of that time, not today's.
Every brand goes through the same strict parser as the strips; anything unclear is left out.
"""
import csv
import io
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from stwin.composition import FORMS, RELEASE, Unparsed, _find, parse      # noqa: E402
from stwin.match import load                                              # noqa: E402

URL = "https://www.kaggle.com/api/v1/datasets/download/drowsyng/medicines-dataset"
# Words in a brand name that may mean a special release. If the composition does not say so too, skip the brand.
HINT = re.compile(r"(?<![a-z])(?:[a-z]?sr|er|xr|xl|cr|mr|pr|la|od|oros|retard|chrono\w*|depot|dsr|ds|td|mups|tr|cd|xt|pa|sa|forte)(?![a-z])"
                  r"|\d(?:sr|er|xr|xl|cr|mr|pr|od)\b|release", re.I)


def rows(path=None):
    csv.field_size_limit(10**9)
    if path:
        yield from csv.DictReader(open(path, newline="", encoding="utf-8", errors="replace"))
        return
    blob = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "stwin-etl"}), timeout=300).read()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        yield from csv.DictReader(io.TextIOWrapper(z.open("medicines.csv"), encoding="utf-8", errors="replace", newline=""))


def convert(r):
    name = re.sub(r"\s+", " ", r["med_name"]).strip()
    pack = re.search(r"\b(?:tablet|capsule)s?\b.*?(\d+)\s*'?s$", name, re.I)
    form = _find(FORMS, name)
    if not pack or form in (None, "other"):
        raise Unparsed("pack size or form not clear")
    generic = re.sub(r"^Generic Name\s*", "", r["generic_name"] or "")
    generic = re.sub(r"\s*Also Known As:.*", "", generic, flags=re.S).strip()
    comp = parse(f"{generic} {form}")
    slow = any(i.release == "prolonged" for i in comp.ingredients)
    if not slow and _find(RELEASE, name) == "prolonged" and len(comp.ingredients) == 1:
        generic, slow = generic + " (SR)", True                     # e.g. Dolokind SR: one drug, so no doubt which is slow
        comp = parse(f"{generic} {form}")
    if not slow and HINT.search(name):
        raise Unparsed("the brand name hints at a special release")
    price = re.search(r"MRP\s*₹\s*([\d,]+(?:\.\d+)?)", (r["price"] or "") + " " + (r["final_price"] or ""))
    if not price:
        raise Unparsed("no MRP")
    maker = re.sub(r"^\*\s*(?:Mkt|Mfr)\s*:\s*", "", r["drug_manufacturer"] or "").strip()
    return [name, maker, f"{generic} {form}", int(pack.group(1)), price.group(1).replace(",", ""), r["med_url"]], comp


def strengths(comp):
    return tuple((i.name, i.mg) for i in comp.ingredients)


def main():
    out, skipped, seen = [], {}, set()
    for r in rows(sys.argv[1] if len(sys.argv) > 1 else None):
        if r["med_url"] in seen:
            continue
        seen.add(r["med_url"])
        try:
            out.append(convert(r))
        except Unparsed as e:
            k = re.sub(r"(['\"]).*\1", "...", str(e))
            skipped[k] = skipped.get(k, 0) + 1
    # The same drugs and strengths also exist as slow release, and this brand does not say which it is.
    comps = [c for _, c in out] + [p.comp for p in load()[0]]
    slow = {strengths(c) for c in comps if any(i.release == "prolonged" for i in c.ingredients)}
    out = sorted(row + [int(strengths(c) in slow and not any(i.release == "prolonged" for i in c.ingredients))] for row, c in out)
    with open(ROOT / "data" / "brands_2025-03.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["brand", "maker", "composition", "units", "mrp", "url", "release_unsure"])
        w.writerows(out)
    print(len(seen), "medicines seen,", len(out), "brands kept,", sum(r[-1] for r in out), "with release type unsure")
    for k, n in sorted(skipped.items(), key=lambda t: -t[1])[:8]:
        print(f"  skipped {n}: {k}")


if __name__ == "__main__":
    main()
