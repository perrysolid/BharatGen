"""Read handwritten names from the dataset's TRAINING part, to teach the corrector how Patram misreads. The test words are never used.

  HF_TOKEN=... python scripts/read_training_words.py      three words for each of the 78 names, about 5 GPU minutes
"""
import csv
import hashlib
import io
import json
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from benchmark_handwriting import load             # noqa: E402
from stwin.reader import save_json                 # noqa: E402
from stwin.space import PatramSpace, SpaceError    # noqa: E402

EACH, MOST_SECONDS = 3, 420
STORE = ROOT / "eval" / "readings" / "handwriting_train_bf16.json"


def training_words():
    test = {hashlib.sha256(blob).hexdigest() for _, blob, _ in load()[0]}
    z = zipfile.ZipFile(ROOT / "eval" / "images" / "handwriting.zip")
    names = z.namelist()
    rows = list(csv.reader(io.StringIO(z.read(next(n for n in names if n.endswith("training_labels.csv"))).decode("utf-8-sig"))))[1:]
    files, seen, out = {n.rsplit("/", 1)[1]: n for n in names if "/training_words/" in n and not n.endswith("/")}, {}, []
    for file, name, *_ in rows:
        blob = z.read(files[file])
        if seen.setdefault(name, 0) < EACH and hashlib.sha256(blob).hexdigest() not in test:
            seen[name] += 1
            out.append((seen[name], file, blob, name))
    return [w[1:] for w in sorted(out, key=lambda w: w[0])]       # one of every name first, in case the time runs out


if __name__ == "__main__":
    done = json.loads(STORE.read_text()) if STORE.exists() else {}
    patram, spent, failed = PatramSpace(), 0, 0

    def one(w):
        try:
            return w, patram.read_word(w[1])
        except SpaceError as e:
            return w, str(e)

    todo = [w for w in training_words() if w[0] not in done]
    with ThreadPoolExecutor(4) as pool:
        for i in range(0, len(todo), 12):
            for (file, _, name), got in pool.map(one, todo[i:i + 12]):
                if isinstance(got, dict):
                    done[file] = {**got, "truth": name}
                    spent += got["seconds"]["both"]
                else:
                    failed += 1
                    print(name, "failed:", got, flush=True)
            save_json(STORE, done)
            print(f"{len(done)} read, {spent:.0f} GPU seconds, {failed} failed", flush=True)
            if spent > MOST_SECONDS or failed > 8:
                break
