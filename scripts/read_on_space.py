"""Read a test set with full-size Patram in our Hugging Face Space, instead of on a local GPU. Saves readings, shows no score.

  HF_TOKEN=... python scripts/read_on_space.py phone|prescriptions_hard|foods|foods_front|everyday|everyday_front
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evaluate import IMAGES, fetch, labels, phone_rows     # noqa: E402
from scripts.phone_look import phone_look                  # noqa: E402
from stwin.reader import prepare, save_json                # noqa: E402
from stwin.space import PatramSpace, SpaceError            # noqa: E402

which = sys.argv[1]
if which == "phone":
    rows, kind, store = phone_rows(labels("all")), "medicine", "bf16_phone"
    fetch(rows)
    jobs = {r["id"]: lambda r=r: phone_look(prepare(IMAGES / r["file"]), int(r["id"][1:])).getvalue() for r in rows}
else:
    folder, kind, store = ROOT / "eval" / which, {"foods": "food", "foods_front": "front", "everyday": "food", "everyday_front": "front"}.get(which) or "prescription", f"{which}_bf16"
    jobs = {p: (folder / p).read_bytes for p in json.loads((folder / "truth.json").read_text())}
store = ROOT / "eval" / "readings" / f"{store}.json"
done = json.loads(store.read_text()) if store.exists() else {}
patram = PatramSpace()


def one(name):
    for _ in range(3):
        try:
            return name, patram.read_kind(jobs[name](), kind)
        except SpaceError as e:
            problem = e
    return name, problem


with ThreadPoolExecutor(2) as pool:
    for name, got in pool.map(one, [n for n in jobs if n not in done]):
        if isinstance(got, dict):
            done[name] = got
            save_json(store, {k: done[k] for k in jobs if k in done})
        else:
            print(name, "failed:", got, flush=True)
print(f"{which}: {len(done)} of {len(jobs)} read, {sum(sum(r['seconds'].values()) for r in done.values()):.0f} GPU seconds")
