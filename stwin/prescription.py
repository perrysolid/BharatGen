"""Read a printed prescription into medicines, times and days that a person then checks.

Patram transcribes the page and extracts a list. Each strength, schedule and duration
must appear in the transcription next to its own medicine, so one line's dose cannot
silently move to another. Handwriting is outside what has been tested.
"""
import re

from .brands import resolve
from .composition import Unparsed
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
    page = _flat(raw["text"])
    names = [_flat(m["name"]) for m in meds]
    at = [page.find(n) for n in names]
    out = []
    for i, m in enumerate(meds):
        name, strength = str(m["name"]).strip(), str(m.get("strength") or "").strip()
        written = name if not strength or _flat(strength) in names[i] else f"{name} {strength}"
        item = dict(written=" ".join(filter(None, [written, m.get("form")])), status="unread", text=None, times=[], tablets=None, days=None,
                    choices=[], problems=[], unsure=False)
        out.append(item)
        if at[i] < 0:
            item["problems"].append("the name was not found in the second reading")
            continue
        if page.count(names[i]) > 1:
            item["problems"].append("this name appears more than once on the page")
            continue
        own = page[at[i]:min([p for p in at if p > at[i]], default=len(page))]
        if strength and _flat(strength) not in own:
            item["problems"].append("the strength was not confirmed beside this name")
            continue
        for part, value in (("times", m.get("schedule")), ("days", m.get("duration"))):
            if not value:
                item["problems"].append(f"no {part} printed")
            elif _flat(value) not in own:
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
            continue
        if item["choices"]:
            item["status"] = "choose"
        else:
            item.update(status="found", text=item["written"], unsure=bool(brand and brand.unsure))
    return out
