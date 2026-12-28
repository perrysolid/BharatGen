"""Turn docs/writeup.md into docs/writeup.pdf with Google Chrome on a Mac. Needs: pip install markdown."""
import subprocess
import tempfile
from pathlib import Path

import markdown

DOCS = Path(__file__).resolve().parent.parent / "docs"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CSS = """@page { size: A4; margin: 13mm 15mm } body { font: 9.4pt/1.34 Helvetica, Arial, sans-serif; color: #111 }
h1 { font-size: 17pt; margin: 0 0 4pt } h2 { font-size: 11.5pt; margin: 8pt 0 2pt } p, ul, ol { margin: 3pt 0 } ul, ol { padding-left: 15pt }
table { border-collapse: collapse; width: 100%; margin: 5pt 0 } th, td { border-bottom: .5pt solid #999; padding: 2pt 4pt; text-align: left }
code { font-size: 8.6pt } img { width: 100% } .two { display: flex; gap: 10pt } .two img { width: 48.5%; object-fit: contain }"""

with tempfile.TemporaryDirectory() as tmp:
    page = Path(tmp) / "w.html"
    body = markdown.markdown((DOCS / "writeup.md").read_text(encoding="utf-8"), extensions=["tables", "sane_lists"]).replace('src="charts/', f'src="{(DOCS / "charts").as_uri()}/')
    page.write_text(f"<!doctype html><meta charset=utf-8><title>S Twin</title><style>{CSS}</style>{body}", encoding="utf-8")
    subprocess.run([CHROME, "--headless", "--disable-gpu", f"--user-data-dir={tmp}/profile", "--no-pdf-header-footer",
                    f"--print-to-pdf={DOCS / 'writeup.pdf'}", page.as_uri()], check=True, timeout=90, capture_output=True)
print("wrote", DOCS / "writeup.pdf")
