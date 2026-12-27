"""S Twin web app.

  python app/server.py                                   no model: saved photos and typed details only
  python app/server.py --patram bf16                     Patram on this computer's GPU (also 8bit, 4bit)
  python app/server.py --patram mac --mac-model FOLDER   the 4-bit conversion on an Apple computer

Photos are read in memory and never stored.
"""
import argparse
import csv
import io
import json
import re
import sys
import threading
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from stwin import bag, food, reader                           # noqa: E402
from stwin.composition import Unparsed, parse                 # noqa: E402
from stwin.match import find, load                            # noqa: E402

STATIC = Path(__file__).parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".ttf": "font/ttf", ".svg": "image/svg+xml"}
IMAGES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}   # what browsers can show
MAX_BYTES = 15_000_000
PRODUCTS, _ = load()
LIST_DATE = "27 December 2026"
READ = {"medicine": (reader.PROMPTS, reader.MAX_TOKENS), "food": (food.PROMPTS, food.MAX_TOKENS)}


class BadRequest(ValueError):
    pass


def number(v):
    if v in (None, ""):
        return None
    try:
        n = float(v)
    except (TypeError, ValueError):
        raise BadRequest(f"{v!r} is not a number")
    if not 0 < n < 1e7:
        raise BadRequest("Numbers must be more than zero")
    return n


def answer(comp, mrp=None, units=None, source="typed", raw=None, problems=()):
    """Everything the page shows for one medicine."""
    out = dict(source=source, raw=raw, problems=list(problems), mrp=mrp, units=units, list_date=LIST_DATE)
    if comp is None or problems:
        return {**out, "decision": "UNREAD", "read_as": describe(comp) if comp else None}
    r = find(comp, PRODUCTS, mrp, units)
    p = r.product
    return {**out, "decision": r.decision, "read_as": describe(comp), "reasons": r.reasons, "saving_percent": r.saving_percent,
            "your_unit_price": r.brand_unit_price,
            "twin": p and dict(code=p.code, name=p.name, pack=p.pack, mrp=p.mrp, unit_price=p.unit_price),
            "near": [dict(name=q.name, pack=q.pack, why=why) for q, why in r.near[:4]]}


def describe(comp):
    return dict(ingredients=[str(i) for i in comp.ingredients], form=comp.form)


def medicine_from(raw, source):
    r = reader.judge(raw)
    return answer(r.composition, r.mrp, r.units, source, raw, r.problems)


def medicine_typed(d):
    text = str(d.get("text") or "")[:400]
    try:
        comp = parse(text)
    except Unparsed as e:
        raise BadRequest(f"Cannot use that yet: {e}. Write it like: Ramipril 5 mg tablets")
    return answer(comp, number(d.get("mrp")), number(d.get("units")))


def label_out(x):
    return dict(values=x.values, ingredients=x.ingredients, kinds=list(x.kinds), unread=x.unread, conflicts=x.conflicts,
                notes=x.notes, protein_percent=x.protein_percent, price_per_25g=x.price_per_25g)


def typed_label(d):
    values = {k: number((d.get("values") or {}).get(k)) for k in food.NUMBERS}
    return food.check(food.Label(values={k: v for k, v in values.items() if v is not None},
                                 ingredients=str(d.get("ingredients") or "")[:3000]))


def compare_foods(d):
    items = d.get("items")
    if not isinstance(items, list) or len(items) > 20:
        raise BadRequest("Send up to 20 products")
    labels = {str(i): typed_label(x) for i, x in enumerate(items)}
    groups, left_out = food.compare(labels)
    return dict(groups=[dict(kinds=list(k), items=[dict(index=int(n), price=p) for p, n in v]) for k, v in groups.items()],
                left_out=[dict(index=int(n), why=w) for n, w in left_out.items()])


def check_bag(d):
    items = d.get("items")
    if not isinstance(items, list) or not 0 < len(items) <= 20:
        raise BadRequest("Add between 1 and 20 medicines")
    try:
        start = date.fromisoformat(str(d.get("start")))
    except ValueError:
        raise BadRequest("Choose the first day")
    comps, rows, events = [], [], []
    for x in items:
        try:
            comp = parse(str(x.get("text") or "")[:400])
        except Unparsed as e:
            raise BadRequest(f"Cannot use one of the medicines: {e}")
        times = sorted(set(re.findall(r"[^\s,]+", str(x.get("times") or ""))))
        if len(times) > 12 or not all(bag.TIME.fullmatch(t) for t in times):
            raise BadRequest("Write times like 08:00, 20:00")
        tablets, days = number(x.get("tablets")), number(x.get("days"))
        if days and (days != int(days) or days > 366) or tablets and tablets > 20:
            raise BadRequest("Check the number of days and tablets")
        r = find(comp, PRODUCTS, number(x.get("mrp")), number(x.get("units")))
        title = f"{' + '.join(map(str, comp.ingredients))}, {comp.form}"
        full = bool(times and tablets and days)
        rows.append(dict(title=title, decision=r.decision, last_day=full and bag.last_day(start, int(days)).strftime("%d %B %Y"),
                         saving=bag.course_saving(r, tablets * len(times), days) if full else None))
        if full:
            events.append((title, tablets, times, int(days)))
        comps.append(comp)
    known = [r["saving"] for r in rows if r["saving"] is not None]
    return dict(items=rows, repeats=[dict(drug=n, at=at) for n, at in bag.repeats(comps)], counted=len(known),
                saving=round(sum(known), 2), calendar=bag.calendar(events, start) if events else None)


class Examples:
    """Photos already read by Patram, for trying the app without a GPU."""

    def __init__(self):
        self.items, folder = {}, ROOT / "eval"
        for name in ("bf16", "4bit"):
            f = folder / "readings" / f"{name}.json"
            if f.exists():
                readings, self.precision = json.loads(f.read_text()), name
                break
        else:
            return
        with open(folder / "labels.csv", newline="") as fh:
            for r in csv.DictReader(fh):
                photo = folder / "images" / r["file"]
                if r["id"] in readings and photo.exists() and photo.suffix.lower() in IMAGES:
                    self.items[r["id"]] = (photo, readings[r["id"]])


def make_handler(patram, examples):
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, kind="application/json", code=200):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob:")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/api/status":
                return self.reply(dict(patram=patram.precision if patram else None, products=len(PRODUCTS),
                                       list_date=LIST_DATE, examples=list(examples.items)))
            if path.startswith("/api/example/"):
                photo = examples.items.get(path.rsplit("/", 1)[1])
                if photo:
                    return self.reply(photo[0].read_bytes(), IMAGES[photo[0].suffix.lower()])
            f = STATIC / ("index.html" if path == "/" else path.lstrip("/"))
            if f.parent == STATIC and f.suffix in TYPES and f.is_file():
                return self.reply(f.read_bytes(), TYPES[f.suffix])
            self.reply(dict(error="Not found"), code=404)

        def do_POST(self):
            try:
                size = int(self.headers.get("Content-Length") or 0)
                if not 0 < size <= MAX_BYTES:
                    raise BadRequest("Use a photo smaller than 15 MB")
                body, url = self.rfile.read(size), urlparse(self.path)
                if url.path == "/api/read":
                    return self.reply(self.read_photo(body, parse_qs(url.query).get("kind", ["medicine"])[0]))
                try:
                    d = json.loads(body)
                except ValueError:
                    raise BadRequest("Expected JSON")
                if not isinstance(d, dict):
                    raise BadRequest("Expected a JSON object")
                if url.path == "/api/medicine":
                    return self.reply(medicine_typed(d))
                if url.path == "/api/example":
                    if d.get("id") not in examples.items:
                        raise BadRequest("That example is not available")
                    raw = examples.items[d["id"]][1]
                    return self.reply(medicine_from(raw, f"saved Patram reading, {examples.precision}"))
                if url.path == "/api/food":
                    return self.reply(label_out(typed_label(d)))
                if url.path == "/api/bag":
                    return self.reply(check_bag(d))
                if url.path == "/api/compare":
                    return self.reply(compare_foods(d))
                self.reply(dict(error="Not found"), code=404)
            except BadRequest as e:
                self.reply(dict(error=str(e)), code=400)
            except Exception as e:                            # keep serving, and show the cause in the terminal
                print("error:", repr(e), file=sys.stderr)
                self.reply(dict(error="Something failed while reading. Try the photo again."), code=500)

        def read_photo(self, body, kind):
            if kind not in READ:
                raise BadRequest("Unknown kind of photo")
            if not patram:
                raise BadRequest("Patram is not running on this computer. Type the details instead, or start the app with --patram.")
            try:
                reader.prepare(io.BytesIO(body))
            except Exception:
                raise BadRequest("That file is not a photo this app can open")
            with lock:
                t = time.perf_counter()
                raw = patram.read(io.BytesIO(body), *READ[kind])
            out = medicine_from(raw, f"Patram, {patram.precision}") if kind == "medicine" else {**label_out(food.judge(raw)), "raw": raw}
            return {**out, "seconds": round(time.perf_counter() - t, 1)}

        def log_message(self, *args):
            pass

    return Handler


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--patram", choices=["bf16", "8bit", "4bit", "mac"])
    a.add_argument("--mac-model", type=Path, help="folder of the MLX conversion")
    a.add_argument("--port", type=int, default=8200)
    o = a.parse_args()
    if o.patram == "mac" and not o.mac_model:
        a.error("--patram mac needs --mac-model")
    patram = reader.PatramMac(o.mac_model) if o.patram == "mac" else reader.Patram(o.patram) if o.patram else None
    server = ThreadingHTTPServer(("127.0.0.1", o.port), make_handler(patram, Examples()))
    print(f"S Twin is ready at http://127.0.0.1:{o.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
