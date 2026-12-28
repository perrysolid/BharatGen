"""S Twin evaluation. One command prints every result.

  python evaluate.py                     score the saved Patram readings (no GPU, seconds)
  python evaluate.py --live bf16         read every photo again with Patram, then score (GPU)
  python evaluate.py --live 4bit         the same at 4-bit
"""
import argparse, csv, hashlib, io, json, urllib.request, zipfile
from pathlib import Path

from stwin.composition import Unparsed, parse
from stwin.match import Result, find, load
from stwin.reader import MODEL, Patram, fields_to_composition, first_json, judge, prepare, save_json

HERE = Path(__file__).parent
IMAGES = HERE / "eval" / "images"
URL = "https://www.kaggle.com/api/v1/datasets/download/amirbr/medicine-strip-dataset"


def labels(split):
    rows = list(csv.DictReader(open(HERE / "eval" / "labels.csv", newline="")))
    return [r for r in rows if split in ("all", r["split"])]


def fetch(rows):
    """Photos are downloaded, not redistributed; each one is checked against its hash."""
    if not all((IMAGES / r["file"]).exists() for r in rows):
        print("Downloading the public strip photos (50 MB)...", flush=True)
        blob = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "stwin-eval"}), timeout=120).read()
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for r in rows:
                (IMAGES / r["file"]).parent.mkdir(parents=True, exist_ok=True)
                (IMAGES / r["file"]).write_bytes(z.read(r["file"]))
    for r in rows:
        if hashlib.sha256((IMAGES / r["file"]).read_bytes()).hexdigest() != r["sha256"]:
            raise SystemExit(f"{r['file']} differs from the labelled photo")


def phone_rows(rows):
    """Every second photo of the second test set, for the harder phone-photo run."""
    return [r for r in rows if r["split"] == "fresh"][::2]


def read_live(rows, precision, store, phone=False):
    fetch(rows)
    done = json.loads(store.read_text()) if store.exists() else {}
    todo = [r for r in rows if r["id"] not in done]
    if todo:
        patram = Patram(precision)
        for n, r in enumerate(todo, 1):
            photo = IMAGES / r["file"]
            if phone:
                from scripts.phone_look import phone_look
                photo = phone_look(prepare(photo), int(r["id"][1:]))
            done[r["id"]] = patram.read(photo)
            save_json(store, done)
            print(f"{n}/{len(todo)} {r['id']} {sum(done[r['id']]['seconds'].values()):.1f}s", flush=True)
    return done


def one_prompt(raw):
    """Baseline: the same model, one prompt, every answer trusted."""
    try:
        return fields_to_composition(first_json(raw["fields"]))
    except (ValueError, Unparsed):
        return None


def stwin(raw):
    r = judge(raw)
    return r.composition if r.accepted else None


FIELDS = {"drug": lambda c: sorted(i.name for i in c.ingredients), "strength": lambda c: [(i.name, i.mg) for i in c.ingredients],
          "slow release": lambda c: [(i.name, i.release == "prolonged") for i in c.ingredients], "form": lambda c: c.form}


def per_field(rows, readings, method):
    """For each field, over packs with a readable answer: [right, given]."""
    out = {f: [0, 0] for f in FIELDS}
    for r in rows:
        got = method(readings[r["id"]]) if r["truth"] else None
        for f, part in FIELDS.items():
            if got is not None:
                out[f][1] += 1
                out[f][0] += part(got) == part(parse(r["truth"]))
    return out


def score(name, rows, readings, method, products):
    offered = wrong = right_offers = possible = refused_ok = refusals = read_right = read_n = readable = 0
    mistakes = []
    for r in rows:
        got = method(readings[r["id"]])
        truth = parse(r["truth"]) if r["truth"] else None
        should = find(truth, products) if truth else Result("UNREAD")
        did = find(got, products) if got else Result("UNREAD")
        readable += truth is not None
        possible += should.decision == "SAME"
        if got is not None:
            read_n += 1
            ok = truth is not None and find(truth, [_as_product(got)]).decision in ("SAME", "ASK") and _same(got, truth)
            read_right += ok
            if not ok:
                mistakes.append((r["id"], str(r["truth"] or r["note"]), "; ".join(map(str, got.ingredients)) + " " + got.form))
        if did.decision == "SAME":
            offered += 1
            good = should.decision == "SAME" and did.product.code == should.product.code
            right_offers += good
            wrong += not good
        if truth is None:
            refusals += 1
            refused_ok += got is None
    print(f"\n{name}")
    print(f"  compositions accepted            {read_n}/{len(rows)}, of which right {read_right}")
    print(f"  accepted but WRONG (silent)      {read_n - read_right}")
    print(f"  cheaper medicine offered         {offered}, of which wrong {wrong}")
    print(f"  offers found, out of possible    {right_offers}/{possible}")
    print(f"  unreadable photos refused        {refused_ok}/{refusals}")
    fields = per_field(rows, readings, method)
    print(f"  each field right, of given       " + ", ".join(f"{k} {a}/{b}" for k, (a, b) in fields.items()) + f" ({readable} readable packs)")
    for m in mistakes:
        print("   wrong:", *m, sep=" | ")
    return dict(photos=len(rows), readable=readable, accepted=read_n, accepted_right=read_right, silent_errors=read_n - read_right,
                offers=offered, wrong_offers=wrong, right_offers=right_offers, possible_offers=possible,
                refused=refused_ok, should_refuse=refusals, fields_right_of_given=fields)


def _as_product(c):
    from stwin.match import Product
    return Product("x", "x", "1's", 1.0, c)


def _same(a, b):
    """Right means drug, strength, slow release and form. A missed stomach coat only makes the app more careful."""
    key = lambda c: (c.form, [(i.name, i.mg, i.release == "prolonged") for i in c.ingredients])
    return key(a) == key(b)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--live", choices=["bf16", "8bit", "4bit"])
    a.add_argument("--precision", choices=["bf16", "8bit", "4bit"], default="bf16", help="which saved readings to score")
    a.add_argument("--split", choices=["dev", "test", "fresh", "all"], default="test",
                   help="fresh is the second test set, labelled before Patram read it")
    a.add_argument("--read-only", action="store_true", help="with --live: save readings without showing any score")
    a.add_argument("--phone", action="store_true", help="35 photos of the second test set, tilted, shaded, blurred and with glare")
    o = a.parse_args()
    precision = o.live or o.precision
    rows = phone_rows(labels("all")) if o.phone else labels(o.split)
    tag = f"{precision}_phone" if o.phone else precision
    store = HERE / "eval" / "readings" / f"{tag}{'_live' if o.live else ''}.json"
    if o.live:
        readings = read_live(rows, precision, store, o.phone)
        if o.read_only:
            return print(f"Saved {len(readings)} readings to {store}")
    elif store.exists():
        readings = json.loads(store.read_text())
    else:
        raise SystemExit(f"No saved readings at {store}. Run: python evaluate.py --live {precision}")
    missing = [r["id"] for r in rows if r["id"] not in readings]
    if missing:
        raise SystemExit(f"Readings are missing for {missing}")
    products, _ = load()
    print(f"Model {MODEL}, {precision}. {'Phone-look' if o.phone else o.split} split: {len(rows)} photos. Price list: {len(products)} matchable products.")
    out = {"one_prompt": score("Patram, one prompt, everything trusted (baseline)", rows, readings, one_prompt, products),
           "stwin": score("S Twin: three readings, checked by code", rows, readings, stwin, products)}
    secs = sorted(sum(readings[r["id"]]["seconds"].values()) for r in rows)
    out["median_seconds_per_photo"] = secs[len(secs) // 2]
    print(f"\nMedian time per photo {out['median_seconds_per_photo']:.1f} s, {60 / out['median_seconds_per_photo']:.1f} photos a minute")
    save_json(HERE / "results" / f"{tag}.json" if o.phone else HERE / "results" / f"{precision}_{o.split}.json", out)


if __name__ == "__main__":
    main()
