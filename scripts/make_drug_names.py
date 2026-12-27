"""Write data/drug_names.txt: every drug name on the official list or in the brand table."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from stwin import brands, match                            # noqa: E402

names = {n for p in match.load()[0] for n in p.comp.names} | {n for b in brands.load() for n in b.comp.names}
(ROOT / "data" / "drug_names.txt").write_text("\n".join(sorted(names)) + "\n", encoding="utf-8")
print(len(names), "names")
