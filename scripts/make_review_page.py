"""Write eval/images/review.html: every photo beside its answer, for a person to check. Stays on this computer."""
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evaluate import IMAGES, fetch, labels                 # noqa: E402
from stwin.reader import prepare                           # noqa: E402

rows = labels("all")
fetch(rows)
(IMAGES / "review").mkdir(exist_ok=True)
cards = []
for r in rows:
    small = IMAGES / "review" / f"{r['id']}.jpg"
    if not small.exists():
        im = prepare(IMAGES / r["file"])
        im.thumbnail((1000, 1000))
        im.save(small, quality=85)
    answer = html.escape(r["truth"]) if r["truth"] else f"<i>Must be refused:</i> {html.escape(r['note'])}"
    note = f"<br><small>{html.escape(r['note'])}</small>" if r["truth"] and r["note"] else ""
    cards.append(f"<section><img src='review/{r['id']}.jpg' loading=lazy><div><label><input type=checkbox data-id={r['id']}> wrong</label>"
                 f"<h2>{r['id']}</h2><p>{answer}{note}</p></div></section>")
(IMAGES / "review.html").write_text(f"""<!doctype html><meta charset=utf-8><title>Check the answers</title><style>
body{{font:18px/1.5 system-ui;margin:0 auto;max-width:1100px;padding:1rem}} section{{display:grid;grid-template-columns:3fr 2fr;gap:1.5rem;border-top:1px solid #aaa;padding:1.5rem 0}}
img{{width:100%;max-height:80vh;object-fit:contain}} p{{font-size:1.3rem;font-weight:600}} label{{float:right}} #out{{position:sticky;top:0;background:#fff3b0;padding:.7rem}}
</style><h1>Does each answer match what is printed?</h1><p>Check drug, strength, release type, and tablet or capsule. Tick only the wrong ones.</p>
<div id=out>Wrong so far: none</div>{''.join(cards)}<script>
onchange=()=>{{const w=[...document.querySelectorAll(':checked')].map(x=>x.dataset.id);out.textContent='Wrong so far: '+(w.join(', ')||'none')}}</script>""", encoding="utf-8")
print(len(cards), "photos:", IMAGES / "review.html")
