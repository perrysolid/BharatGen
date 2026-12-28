"""S Twin web app.

  python app/server.py                                   no model: saved photos and typed details only
  python app/server.py --patram bf16                     Patram on this computer's GPU (also 8bit, 4bit)
  python app/server.py --patram space                    full-size Patram in our Hugging Face Space; needs HF_TOKEN
  python app/server.py --patram mac --mac-model FOLDER   the 4-bit conversion on an Apple computer

This server reads photos in memory and never stores them.
"""
import argparse
import csv
import io
import json
import os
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
from stwin import account, bag, brands, claims, food, handwriting, prescription, reader     # noqa: E402
from stwin.composition import Unparsed                        # noqa: E402
from stwin.match import find, load                            # noqa: E402
from stwin.space import PatramSpace, SpaceError               # noqa: E402

STATIC = Path(__file__).parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".ttf": "font/ttf", ".svg": "image/svg+xml", ".json": "application/json"}
IMAGES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}   # what browsers can show
MAX_BYTES = 15_000_000
PRODUCTS, _ = load()
BRANDS = brands.load()
MOLECULES = json.loads((ROOT / "data" / "molecules.json").read_text())      # pictures only
LIST_DATE = "27 December 2026"
READ = {"medicine": (reader.PROMPTS, reader.MAX_TOKENS), "food": (food.PROMPTS, food.MAX_TOKENS),
        "prescription": (prescription.PROMPTS, prescription.MAX_TOKENS), "front": (claims.PROMPTS, claims.MAX_TOKENS)}


UNSURE = "a slow-release version of this medicine also exists, and the brand list does not say which one this is"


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


def answer(comp, mrp=None, units=None, source="typed", raw=None, problems=(), brand=None):
    """Everything the page shows for one medicine."""
    out = dict(source=source, raw=raw, problems=list(problems), mrp=mrp, units=units, list_date=LIST_DATE)
    if comp is None or problems:
        return {**out, "decision": "UNREAD", "read_as": describe(comp) if comp else None}
    r = find(comp, PRODUCTS, mrp, units)
    if brand and brand.unsure:
        r.reasons = [*(r.reasons if r.decision == "ASK" else []), UNSURE]
        r.decision = "ASK" if r.product else r.decision
    p = r.product
    others = [] if brand and brand.unsure else brands.alternatives(comp, BRANDS)
    out.update(brand=brand and dict(name=brand.name, maker=brand.maker, url=brand.url), brand_date=brands.DATE, shops=brands.shop_links(comp),
               others=[dict(name=b.name, maker=b.maker, units=b.units, mrp=b.mrp, unit_price=b.unit_price, url=b.url)
                       for b in others if not (r.brand_unit_price and b.unit_price >= round(r.brand_unit_price, 2))])
    return {**out, "decision": r.decision, "read_as": describe(comp), "reasons": r.reasons, "saving_percent": r.saving_percent,
            "your_unit_price": r.brand_unit_price,
            "twin": p and dict(code=p.code, name=p.name, pack=p.pack, mrp=p.mrp, unit_price=p.unit_price),
            "near": [dict(name=q.name, pack=q.pack, why=why) for q, why in r.near[:4]]}


def describe(comp):
    return dict(ingredients=[str(i) for i in comp.ingredients], form=comp.form, drugs=[i.name for i in comp.ingredients if MOLECULES.get(i.name)])


def medicine_from(raw, source):
    r = reader.judge(raw)
    return answer(r.composition, r.mrp, r.units, source, raw, r.problems)


def medicine_typed(d):
    text = str(d.get("text") or "")[:400]
    mrp, units = number(d.get("mrp")), number(d.get("units"))
    try:
        comp, brand, choices = brands.resolve(text, BRANDS, PRODUCTS)
    except Unparsed as e:
        raise BadRequest(f"Cannot use that yet: {e}. Write it like: Ramipril 5 mg tablets")
    if choices:
        return dict(choices=choices)
    if not brand:
        return answer(comp, mrp, units)
    given = mrp and units
    return {**answer(comp, mrp if given else brand.mrp, units if given else brand.units, "brand list", brand=brand),
            "price_from": None if given else brands.DATE}


def composition_of(text):
    """(composition, brand or None) from a generic or brand name."""
    try:
        comp, brand, choices = brands.resolve(text, BRANDS, PRODUCTS)
    except Unparsed as e:
        raise BadRequest(f"Cannot use {text!r}: {e}")
    if choices:
        raise BadRequest(f"{text!r} could be more than one medicine. Use its full name")
    return comp, brand


def prescription_out(raw):
    return dict(items=prescription.judge(raw, BRANDS, PRODUCTS), raw=raw)


def judged(kind, raw, precision):
    if kind == "front":
        return dict(raw=raw)
    if kind == "medicine":
        return medicine_from(raw, f"Patram, {precision}")
    return prescription_out(raw) if kind == "prescription" else {**label_out(food.judge(raw)), "raw": raw}


def label_out(x):
    return dict(values=x.values, ingredients=x.ingredients, kinds=list(x.kinds), unread=x.unread, conflicts=x.conflicts,
                notes=x.notes, protein_percent=x.protein_percent, price_per_25g=x.price_per_25g)


def typed_label(d):
    values = {k: number((d.get("values") or {}).get(k)) for k in food.NUMBERS}
    return food.check(food.Label(values={k: v for k, v in values.items() if v is not None},
                                 ingredients=str(d.get("ingredients") or "")[:3000]))


def check_claims(d):
    """Front readings against the back as the person has confirmed it."""
    front, text = d.get("front"), d.get("back_text")
    if not isinstance(front, dict) or not all(isinstance(front.get(k), str) and len(front[k]) < 20_000 for k in ("text", "fields")):
        raise BadRequest("Read the front of the pack first")
    return dict(claims=claims.check(front, typed_label(d), str(text or "")[:20_000]))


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
        comp, brand = composition_of(str(x.get("text") or "")[:400])
        times = sorted(set(re.findall(r"[^\s,]+", str(x.get("times") or ""))))
        if len(times) > 12 or not all(bag.TIME.fullmatch(t) for t in times):
            raise BadRequest("Write times like 08:00, 20:00")
        tablets, days = number(x.get("tablets")), number(x.get("days"))
        if days and (days != int(days) or days > 366) or tablets and tablets > 20:
            raise BadRequest("Check the number of days and tablets")
        r = find(comp, PRODUCTS, number(x.get("mrp")), number(x.get("units")))
        if brand and brand.unsure and r.decision == "SAME":
            r.decision = "ASK"
        title = f"{' + '.join(map(str, comp.ingredients))}, {comp.form}"
        title = f"{brand.name} ({title})" if brand else title
        full = bool(times and tablets and days)
        rows.append(dict(title=title, decision=r.decision, last_day=full and bag.last_day(start, int(days)).strftime("%d %B %Y"),
                         saving=bag.course_saving(r, tablets * len(times), days) if full else None))
        if full:
            events.append((title, tablets, times, int(days)))
        comps.append(comp)
    known = [r["saving"] for r in rows if r["saving"] is not None]
    return dict(items=rows, repeats=[dict(drug=n, at=at) for n, at in bag.repeats(comps)], counted=len(known),
                saving=round(sum(known), 2), calendar=bag.calendar(events, start) if events else None,
                google=bag.google_links(events, start))


def word_out(raw, salts):
    """A handwritten name: three similar names, each with its salt and what the government list has for that salt."""
    names = {handwriting.flat(k): k for k in salts}
    out = []
    for n in handwriting.shortlist(raw, sorted(names)):
        text = salts[names[n]]
        out.append(dict(name=names[n], salt=handwriting.salt(text), products=[
            dict(name=p.name, pack=p.pack, mrp=p.mrp, unit_price=p.unit_price) for p in handwriting.official(text, PRODUCTS)]))
    return dict(read=raw["word"], choices=out)


class Examples:
    """Photos already read by Patram, for trying the app without a GPU."""

    def __init__(self):
        self.items, self.pictures, folder = {}, {}, ROOT / "eval"
        self.pages, saved = {}, folder / "readings" / "prescriptions_bf16.json"
        if saved.exists():
            self.pages = {k: (folder / "prescriptions" / k, v) for k, v in json.loads(saved.read_text()).items()}
        hard = folder / "readings" / "prescriptions_hard_bf16.json"
        if hard.exists():
            self.pages = {**{k: (folder / "prescriptions_hard" / k, v) for k, v in json.loads(hard.read_text()).items()}, **self.pages}
        self.packs = {}
        for name in ("everyday", "foods"):
            sides = [folder / "readings" / f"{n}_bf16.json" for n in (f"{name}_front", name)]
            if all(s.exists() for s in sides):
                front, back = (json.loads(s.read_text()) for s in sides)
                for k in front:
                    self.packs[k] = (front[k], back[k])
                    self.pictures.update({f"front-{k}": folder / f"{name}_front" / k, f"back-{k}": folder / name / k})
        self.words, self.salts, hand = {}, {}, folder / "readings" / "handwriting_bf16.json"
        if hand.exists():
            saved = json.loads(hand.read_text())
            self.salts = json.loads((folder / "handwriting" / "salts.json").read_text())
            self.words = {f"word-{p.stem}": saved[p.name] for p in sorted((folder / "handwriting").glob("*.png")) if p.name in saved}
            self.pictures.update({k: folder / "handwriting" / f"{k[5:]}.png" for k in self.words})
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
    clicks = account.Clicks()
    lock = threading.Semaphore(3 if isinstance(patram, PatramSpace) else 1)

    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, kind="application/json", code=200, cookies=(), cache="no-cache"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", cache)
            for c in cookies:
                self.send_header("Set-Cookie", c)
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob:; connect-src 'self' https://perrysolidd-s-twin.hf.space")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlparse(self.path)
            path = url.path
            if path == "/api/me":
                try:
                    name, cookies = account.person(self.headers.get("Cookie"), self.site(), parse_qs(url.query).get("verifier", [None])[0])
                    items = account.saved_list(self.headers.get("Cookie") if not cookies else "; ".join(c.split(";")[0] for c in cookies), self.site()) if name else []
                    return self.reply(dict(name=name, items=items), cookies=cookies, cache="no-store")
                except account.AccountError as e:
                    print("account:", e, file=sys.stderr, flush=True)
                    return self.reply(dict(name=None, items=[], error="Sign-in did not work. You can continue as a guest."), cache="no-store")
            if path == "/api/molecule":
                shape = MOLECULES.get(parse_qs(url.query).get("name", [""])[0])
                return self.reply(shape, cache="max-age=86400")
            if path == "/api/status":
                return self.reply(dict(patram=patram.precision if patram else None, away=isinstance(patram, PatramSpace), products=len(PRODUCTS),
                                       list_date=LIST_DATE, examples=list(examples.items), pages=list(examples.pages), packs=list(examples.packs), words=list(examples.words)))
            if path.startswith("/api/example/"):
                name = path.rsplit("/", 1)[1]
                photo = (examples.items.get(name) or examples.pages.get(name) or [examples.pictures.get(name)])[0]
                if photo:
                    return self.reply(photo.read_bytes(), IMAGES[photo.suffix.lower()])
            f = STATIC / ("index.html" if path == "/" else path.lstrip("/"))
            if f.parent == STATIC and f.suffix in TYPES and f.is_file():
                return self.reply(f.read_bytes(), TYPES[f.suffix])
            self.reply(dict(error="Not found"), code=404)

        def site(self):
            """The address the visitor sees, if it is one of ours. Vercel passes requests on, so the Host header is not enough."""
            origin = self.headers.get("Origin") or "/".join((self.headers.get("Referer") or "").split("/")[:3])
            return origin if origin in account.SITES else "https://s-twin.vercel.app"

        def account_post(self, path, d):
            if self.headers.get("Origin") not in account.SITES:
                raise BadRequest("Open this from the S Twin website")
            cookies, site = self.headers.get("Cookie"), self.site()
            if path == "/api/click":
                if d.get("what") in account.CLICKS:
                    clicks.add(d["what"], site, "Mobi" in (self.headers.get("User-Agent") or ""))
                return self.reply({}, cache="no-store")
            try:
                if path == "/api/login":
                    url, new = account.login(site)
                    return self.reply(dict(url=url), cookies=new, cache="no-store")
                if path == "/api/logout":
                    return self.reply({}, cookies=account.logout(cookies, site), cache="no-store")
                items = d.get("items")
                if not isinstance(items, list) or len(items) > 20 or len(json.dumps(items)) > 15_000 or not all(isinstance(x, dict) for x in items):
                    raise BadRequest("Add up to 20 medicines")
                account.save_list(cookies, site, items)
                return self.reply({}, cache="no-store")
            except account.AccountError as e:
                print("account:", e, file=sys.stderr, flush=True)
                raise BadRequest("Sign-in did not work. You can continue as a guest." if path == "/api/login" else "Your list could not be saved")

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
                if url.path in ("/api/click", "/api/login", "/api/logout", "/api/list"):
                    return self.account_post(url.path, d)
                if url.path == "/api/medicine":
                    return self.reply(medicine_typed(d))
                if url.path == "/api/judge":                  # the visitor's browser asked our Space to read the photo
                    kind, raw = d.get("kind"), d.get("raw")
                    if kind not in READ or not isinstance(raw, dict) or not all(isinstance(raw.get(k), str) and len(raw[k]) < 20_000 for k in READ[kind][0]):
                        raise BadRequest("Expected Patram's readings")
                    return self.reply(judged(kind, raw, "bf16 on Hugging Face"))
                if url.path == "/api/example":
                    if d.get("id") not in examples.items:
                        raise BadRequest("That example is not available")
                    raw = examples.items[d["id"]][1]
                    return self.reply(medicine_from(raw, f"saved Patram reading, {examples.precision}"))
                if url.path == "/api/page":
                    if d.get("id") not in examples.pages:
                        raise BadRequest("That example is not available")
                    return self.reply(prescription_out(examples.pages[d["id"]][1]))
                if url.path == "/api/word":
                    if d.get("id") not in examples.words:
                        raise BadRequest("That example is not available")
                    return self.reply(word_out(examples.words[d["id"]], examples.salts))
                if url.path == "/api/pack":
                    if d.get("id") not in examples.packs:
                        raise BadRequest("That example is not available")
                    front, back = examples.packs[d["id"]]
                    label = food.judge(back)
                    return self.reply(dict(front=front, back={**label_out(label), "raw": back}, claims=claims.check(front, label, back["text"])))
                if url.path == "/api/food":
                    return self.reply(label_out(typed_label(d)))
                if url.path == "/api/claims":
                    return self.reply(check_claims(d))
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
                image = reader.prepare(io.BytesIO(body))
            except Exception:
                raise BadRequest("That file is not a photo this app can open")
            with lock:
                t = time.perf_counter()
                if isinstance(patram, PatramSpace):
                    small = io.BytesIO()
                    image.save(small, "JPEG", quality=95)         # smaller to send, and without the phone's location data
                    try:
                        raw = patram.read_kind(small.getvalue(), kind)
                    except SpaceError as e:
                        print("space:", e, file=sys.stderr, flush=True)
                        raise BadRequest("Today's free photo reading is used up on this connection. Try a sample, or type the details." if "quota" in str(e).lower()
                                         else "Patram is busy. Try again in a minute, or type the details.")
                else:
                    raw = patram.read(io.BytesIO(body), *READ[kind])
            return {**judged(kind, raw, patram.precision), "seconds": round(time.perf_counter() - t, 1)}

        def log_message(self, *args):
            pass

    return Handler


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--patram", choices=["bf16", "8bit", "4bit", "mac", "space"])
    a.add_argument("--mac-model", type=Path, help="folder of the MLX conversion")
    a.add_argument("--host", default="127.0.0.1", help="0.0.0.0 lets other computers open the app")
    a.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8200)))
    o = a.parse_args()
    if o.patram == "mac" and not o.mac_model:
        a.error("--patram mac needs --mac-model")
    patram = reader.PatramMac(o.mac_model) if o.patram == "mac" else PatramSpace() if o.patram == "space" else reader.Patram(o.patram) if o.patram else None
    ThreadingHTTPServer.request_queue_size = 64          # a page of photos opens many connections at once
    server = ThreadingHTTPServer((o.host, o.port), make_handler(patram, Examples()))
    print(f"S Twin is ready at http://{o.host}:{o.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
