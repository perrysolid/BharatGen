"""Get the real 3D structure of each drug from PubChem (US National Library of Medicine), for the pictures in the app.

Asks by exact name, under PubChem's limit of 5 requests a second. Hydrogens on carbon are left out to keep the picture clear.
A drug without a 3D record gets no picture. These are pictures only: no answer depends on them.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from stwin import brands, match                            # noqa: E402

OUT = ROOT / "data" / "molecules.json"
URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{}/record/SDF?record_type=3d"


def fetch(name):
    for wait in (2, 6, 0):
        try:
            with urllib.request.urlopen(URL.format(urllib.parse.quote(name, safe="")), timeout=20) as r:
                return r.read().decode()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except OSError:
            pass
        time.sleep(wait)
    return None


def compact(sdf):
    lines = sdf.split("\n")
    n, m = int(lines[3][:3]), int(lines[3][3:6])
    atoms = [(x[31:34].strip(), [round(float(x[i:i + 10]), 2) for i in (0, 10, 20)]) for x in lines[4:4 + n]]
    bonds = [(int(x[:3]) - 1, int(x[3:6]) - 1, int(x[6:9])) for x in lines[4 + n:4 + n + m]]
    hidden = {h for a, b, _ in bonds for h, c in ((a, b), (b, a)) if atoms[h][0] == "H" and atoms[c][0] == "C"}
    keep = {old: new for new, old in enumerate(i for i in range(n) if i not in hidden)}
    return dict(cid=int(lines[0]), atoms=[atoms[i][0] for i in keep], at=[c for i in keep for c in atoms[i][1]],
                bonds=[v for a, b, k in bonds if a in keep and b in keep for v in (keep[a], keep[b], k)])


def main():
    names = sorted({i.name for p in match.load()[0] for i in p.comp.ingredients} | {i.name for b in brands.load() for i in b.comp.ingredients})
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    todo = [n for n in names if n not in out]

    def one(job):
        k, name = job
        time.sleep(max(0, start + k / 4.5 - time.time()))
        sdf = fetch(name)
        return name, compact(sdf) if sdf else None

    start = time.time()
    with ThreadPoolExecutor(8) as pool:
        for i, (name, mol) in enumerate(pool.map(one, enumerate(todo))):
            out[name] = mol
            if i % 50 == 49 or i == len(todo) - 1:
                OUT.write_text(json.dumps({k: v for k, v in out.items() if v}, separators=(",", ":"), sort_keys=True))
                print(i + 1, "of", len(todo), sum(v is not None for v in out.values()), "found", flush=True)


if __name__ == "__main__":
    main()
