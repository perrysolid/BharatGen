"""Can Patram read a doctor's handwriting? A public benchmark of real handwritten medicine names.

  python benchmark_handwriting.py                 score the saved Patram readings (no GPU)
  python benchmark_handwriting.py --live bf16     read the words again with Patram, then score (GPU)

Doctor's Handwritten Prescription BD dataset, Kaggle, mamun1113: single words with no personal details. Two words for each of
its 78 medicine names, the first two in file order of its test split. Downloaded, never used for training: the ranker in
stwin/learned.py was trained on other words, from the dataset's training split. Eight words are kept in
eval/handwriting for the website, under the same licence (ODbL).
"""
import argparse
import csv
import io
import json
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

from stwin import brands
from stwin.handwriting import closest, flat, readable, salt, shortlist
from stwin.reader import Patram, save_json

HERE = Path(__file__).parent
URL = "https://www.kaggle.com/api/v1/datasets/download/mamun1113/doctors-handwritten-prescription-bd-dataset"
PROMPTS = {
    "word": "This is one medicine name written by hand by a doctor. Copy the word exactly as written. Reply with the word only. "
            "If you cannot read it, reply only: NOT VISIBLE",
    "letters": "Spell the handwritten word in this picture letter by letter, separated by spaces. If a letter cannot be read, write ?. "
               "Reply with the letters only.",
}
MAX_TOKENS = {"word": 20, "letters": 60}


def load():
    """[(id, picture bytes, name)] and all 78 names."""
    cache = HERE / "eval" / "images" / "handwriting.zip"
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "stwin-eval"}), timeout=120).read())
    z = zipfile.ZipFile(cache)
    names = z.namelist()
    rows = list(csv.reader(io.StringIO(z.read(next(n for n in names if n.endswith("testing_labels.csv"))).decode("utf-8-sig"))))[1:]
    files = {n.rsplit("/", 1)[1]: n for n in names if "/testing_words/" in n and not n.endswith("/")}
    seen, out = {}, []
    for file, name, *_ in rows:
        if seen.setdefault(name, 0) < 2:
            seen[name] += 1
            out.append((file, z.read(files[file]), name))
    return out, sorted(seen)


def lexicon(extra):
    """Every brand's first word with the dataset's own names: the hard, realistic list."""
    words = (flat(brands.key(b.name).split(" ")[0]) for b in brands.load() if brands.key(b.name))
    return sorted({w for w in words if len(w) > 2} | set(extra))


def exact(raw, names):
    return readable(raw) or None


def nearest(raw, names):
    """What many apps do: always pick the closest name on the list."""
    w = readable(raw)
    return max(names, key=lambda n: SequenceMatcher(None, w, n).ratio()) if w else None


def checked(raw, names):
    """Accept only a name that is on the list, letter for letter, and that both readings agree on."""
    w = readable(raw)
    return w if w in names and flat(raw["letters"]) == w else None


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--live", choices=["bf16", "8bit", "4bit"])
    a.add_argument("--space", action="store_true", help="read with full-size Patram in our Hugging Face Space (needs HF_TOKEN)")
    o = a.parse_args()
    store = HERE / "eval" / "readings" / f"handwriting_{o.live or 'bf16'}{'_live' if o.live else ''}.json"
    raw = json.loads(store.read_text()) if store.exists() else {}
    if o.live:
        words, _ = load()
        patram = Patram(o.live)
        for file, blob, name in words:
            if file not in raw:
                raw[file] = {**patram.read(io.BytesIO(blob), PROMPTS, MAX_TOKENS), "truth": name}
                save_json(store, raw)
        print(len(raw), "words read", flush=True)
    if o.space:
        from stwin.space import PatramSpace
        patram, todo = PatramSpace(), [w for w in load()[0] if w[0] not in raw]
        with ThreadPoolExecutor(4) as pool:
            for (file, _, name), got in zip(todo, pool.map(lambda w: patram.read_word(w[1]), todo)):
                raw[file] = {**got, "truth": name}
                save_json(store, raw)
    if not raw:
        raise SystemExit(f"No readings at {store}. Run with --live bf16 on a GPU.")
    names = sorted({flat(r["truth"]) for r in raw.values()})
    out = dict(words=len(raw), names=len(names))
    print(f"{len(raw)} real handwritten medicine names, {len(names)} different")
    for label, method in (("copied exactly", exact), ("closest name on the list", nearest), ("S Twin check", checked)):
        got = [(method(r, names), flat(r["truth"])) for r in raw.values()]
        right, answered = sum(g == t for g, t in got), sum(g is not None for g, _ in got)
        out[label] = dict(answered=answered, right=right, wrong=answered - right)
        print(f"  {label:26} answered {answered}, right {right}, wrong {answered - right}")
    out["right name in the three shown"] = sum(flat(r["truth"]) in shortlist(r, names) for r in raw.values())
    print(f"  right name in the three shown to the person: {out['right name in the three shown']}")
    salts = {flat(k): salt(v) for k, v in json.loads((HERE / "eval" / "handwriting" / "salts.json").read_text()).items()}
    out["right salt in the three shown"] = sum(salts[flat(r["truth"])] in {salts[n] for n in shortlist(r, names)} for r in raw.values())
    print(f"  right salt in the three shown to the person: {out['right salt in the three shown']}")
    everything = lexicon(names)
    out["all names"] = len(everything)
    for label, method in (("spelling only", closest), ("learned", shortlist)):
        out[label] = {}
        for size, options in (("78", names), ("all", everything)):
            got = [(method(r, options), flat(r["truth"])) for r in raw.values()]
            out[label][size] = dict(first=sum(g[:1] == [t] for g, t in got), three=sum(t in g for g, t in got))
            print(f"  {'closest spelling' if method is closest else 'trained ranker':17} {len(options):5} names to choose from: right first {out[label][size]['first']}, in three {out[label][size]['three']}")
    save_json(HERE / "results" / f"handwriting_{o.live or 'bf16'}.json", out)


if __name__ == "__main__":
    main()
