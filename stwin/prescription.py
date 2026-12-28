"""Read a printed prescription into medicines, times and days that a person then checks.

Patram transcribes the page and extracts a list. Each strength, schedule and duration
must appear in the transcription next to its own medicine, so one line's dose cannot
silently move to another. Doctors' handwriting is often misread, so an unknown
name only brings up similar names for the person to choose from.
"""
import re

from .brands import resolve, similar
from .composition import RELEASE, SALTS, STRENGTH, Unparsed, _find
from .reader import first_json

PROMPTS = {
    "text": (
        "Transcribe this prescription word for word, one printed line per line, including every medicine, strength, schedule "
        "such as 1-0-1, and number of days. Mark anything you cannot read as [unclear]. If there is no readable text, reply only: NOT VISIBLE"),
    "fields": (
        "List every medicine on this prescription as JSON with exactly these keys:\n"
        '{"medicines": [{"name": "", "strength": "", "form": "", "schedule": "", "duration": ""}]}\n'
        "name: as printed, without the strength. form: tablet, capsule or other, as printed. schedule: as printed, such as 1-0-1, BD or SOS. "
        "duration: as printed, such as 5 days. Do not explain, correct or guess. Use null for anything not printed or not readable. "
        "Reply with the JSON only."),
}
MAX_TOKENS = {"text": 900, "fields": 700}

# Starting times the person can change. The prescription says morning, noon or night, not the clock time.
CLOCK = ("08:00", "14:00", "20:00")
CODES = {"od": 1, "bd": 2, "bid": 2, "tds": 3, "tid": 3}
UNITS = {"day": 1, "days": 1, "week": 7, "weeks": 7}


def _flat(s):
    return re.sub(r"\s+", "", str(s or "").lower())


def _find_whole(value, text):
    """Positions of a printed value, spaces ignored, never inside a longer number or word: 5 mg is not in 6.25 mg."""
    chars = _flat(value)
    if not chars:
        return []
    body = r"\s*".join(re.escape(c) for c in chars)
    before = r"(?<![\d.])(?<!\d[-/])" if chars[0].isdigit() else r"(?<![a-z])" if chars[0].isalpha() else ""
    after = r"(?![\d½]|[./-]\d)" if chars[-1].isdigit() else r"(?![a-z])" if chars[-1].isalpha() else ""
    return [m.span() for m in re.finditer(before + body + after, text)]


# Words that may stand between a name and its strength without changing which medicine it is.
PLAIN = {"tab", "tabs", "tablet", "tablets", "cap", "caps", "capsule", "capsules", "ip", "bp", "usp", "i", "p", "x", "sos", "for", "days", "day",
         *CODES, *SALTS}
MANY = {"strength": STRENGTH, "times": re.compile(r"[\d½/.]+\s*-\s*[\d½/.]+\s*-\s*[\d½/.]+"), "days": re.compile(r"\d+\s*(?:days?|weeks?)\b")}


def schedule(text):
    """'1-0-1' -> (['08:00', '20:00'], 1.0). Anything else that is not plain returns ([], None)."""
    t = _flat(text).replace("–", "-")
    m = re.fullmatch(r"(\d(?:\.5)?|½|1/2)-(\d(?:\.5)?|½|1/2)-(\d(?:\.5)?|½|1/2)", t)
    if m:
        n = [.5 if x in ("½", "1/2") else float(x) for x in m.groups()]
        given = {x for x in n if x}
        if len(given) == 1:
            return [c for c, x in zip(CLOCK, n) if x], given.pop()
    return [], None


def days(text):
    m = re.search(r"(\d{1,3})\s*(days?|weeks?)\b", str(text or "").lower())
    return int(m.group(1)) * UNITS[m.group(2)] if m else None


def judge(raw, brands, products):
    """Return [dict(written, status, text, times, tablets, days, choices, problems)], status found | choose | unread."""
    try:
        meds = first_json(raw["fields"]).get("medicines")
    except ValueError:
        return []
    meds = [m for m in meds if isinstance(m, dict) and str(m.get("name") or "").strip()] if isinstance(meds, list) else []
    page = raw["text"].lower()
    names = [_flat(m["name"]) for m in meds]
    spots = [_find_whole(n, page) for n in names]
    starts = [s[0][0] for s in spots if s]
    out = []
    for i, m in enumerate(meds):
        name, strength = str(m["name"]).strip(), str(m.get("strength") or "").strip()
        written = name if not strength or _flat(strength) in names[i] else f"{name} {strength}"
        item = dict(written=" ".join(filter(None, [written, m.get("form")])), status="unread", text=None, times=[], tablets=None, days=None,
                    choices=[], maybe=[], problems=[], unsure=False)
        out.append(item)
        if not spots[i]:
            item["problems"].append("the name was not found in the second reading")
            continue
        if len(spots[i]) > 1:
            item["problems"].append("this name appears more than once on the page")
            continue
        start, end = spots[i][0]
        own = page[start:min([p for p in starts if p > start], default=len(page))]
        rest = own[end - start:]
        # If a table was transcribed column by column, the last name is followed by every line's values.
        many = {k: len({_flat(m.group()) for m in p.finditer(own)}) > 1 for k, p in MANY.items()}
        here = _find_whole(strength, own)
        if strength and (not here or many["strength"]):
            item["problems"].append("the strength was not confirmed beside this name")
            continue
        gap = own[end - start:here[0][0]] if here and here[0][0] >= end - start else re.split(r"[\d\n]", rest)[0]
        extra = [w for w in re.findall(r"[a-z]+", gap) if w not in PLAIN]
        if extra or _find(RELEASE, own) != _find(RELEASE, written):
            item["problems"].append("more words are printed beside this name, so it may be a different medicine")
            continue
        for part, value in (("times", m.get("schedule")), ("days", m.get("duration"))):
            if not value:
                item["problems"].append(f"no {part} printed")
            elif many[part] or not _find_whole(value, own):
                item["problems"].append(f"the {part} were not confirmed beside this name")
            elif part == "times":
                item["times"], item["tablets"] = schedule(value)
                if not item["times"]:
                    item["problems"].append(f"it says “{value}”; enter the times yourself")
            else:
                item["days"] = days(value)
        try:
            _, brand, item["choices"] = resolve(item["written"], brands, products)
        except Unparsed as e:
            item["problems"].insert(0, str(e))
            item["maybe"] = similar(name, strength, brands)
            continue
        if item["choices"]:
            item["status"] = "choose"
        else:
            item.update(status="found", text=item["written"], unsure=bool(brand and brand.unsure))
    return out
