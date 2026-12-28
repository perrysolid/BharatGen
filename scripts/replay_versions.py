"""How did S Twin improve? Run each past version of its checks on the same saved Patram readings and the same answer key.

  python scripts/replay_versions.py        needs the git history; writes results/versions.json
"""
import csv
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSIONS = [("1da81d0", "Readings compared"), ("05c2278", "Copied strengths refused"), ("8826147", "Whole words, form confirmed"), ("HEAD", "Unknown drugs refused")]
INSIDE = """
import json, sys
sys.path.insert(0, sys.argv[1])
from stwin.reader import judge
from stwin.composition import parse
key = lambda c: (c.form, [(i.name, i.mg, i.release == "prolonged") for i in c.ingredients])
rows, raw = json.load(sys.stdin)
out = dict(right=0, wrong=0, none=0)
for r in rows:
    j = judge(raw[r["id"]])
    got = j.composition if j.accepted else None
    out["none" if got is None else "right" if r["truth"] and key(parse(r["truth"])) == key(got) else "wrong"] += 1
print(json.dumps(out))
"""


def main():
    sys.path.insert(0, str(ROOT))
    from evaluate import _same, one_prompt
    from stwin.composition import parse
    rows = [r for r in csv.DictReader(open(ROOT / "eval" / "labels.csv", newline="")) if r["split"] in ("test", "fresh")]
    raw = json.loads((ROOT / "eval" / "readings" / "bf16.json").read_text())
    first = dict(right=0, wrong=0, none=0)
    for r in rows:
        got = one_prompt(raw[r["id"]])
        first["none" if got is None else "right" if r["truth"] and _same(got, parse(r["truth"])) else "wrong"] += 1
    out = [dict(version="Patram, one prompt", commit=None, **first)]
    for commit, name in VERSIONS:
        with tempfile.TemporaryDirectory() as tmp:
            blob = subprocess.run(["git", "archive", commit, "stwin", "data"], cwd=ROOT, capture_output=True, check=True).stdout
            tarfile.open(fileobj=io.BytesIO(blob)).extractall(tmp, filter="data")
            r = subprocess.run([sys.executable, "-c", INSIDE, tmp], input=json.dumps([rows, raw]), capture_output=True, text=True, check=True)
        out.append(dict(version=name, commit=commit, **json.loads(r.stdout)))
    for v in out:
        print(f"  {v['version']:30} right {v['right']}, wrong {v['wrong']}, no answer {v['none']}")
    (ROOT / "results" / "versions.json").write_text(json.dumps(dict(photos=len(rows), versions=out), indent=1))


if __name__ == "__main__":
    main()
