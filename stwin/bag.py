"""All of one person's medicines together: hidden repeats, total saving and reminders.

A repeat is the same drug in two packs, often under different brand names. This is
not an interaction checker, and the page says so. Times always come from the person,
copied from their prescription; nothing here suggests a dose.
"""
import re
from datetime import date, datetime, timedelta
from urllib.parse import urlencode

TIME = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")


def repeats(comps):
    """comps: list of Composition. Return [(drug, [positions])] for drugs found in more than one pack."""
    where = {}
    for i, c in enumerate(comps):
        for name in c.names:
            where.setdefault(name, []).append(i)
    return sorted((n, at) for n, at in where.items() if len(at) > 1)


def course_saving(result, per_day, days):
    """Rupees saved over the course, only for a confirmed twin that costs less."""
    if result.decision != "SAME" or not result.brand_unit_price or not per_day or not days:
        return None
    gap = result.brand_unit_price - result.product.unit_price
    return round(gap * per_day * days, 2) if gap > 0 else 0.0


def calendar(items, start: date):
    """items: [(title, tablets, ['08:00', ...], days)]. Daily calendar events in the phone's local time."""
    def safe(s):
        return re.sub(r"([\\;,])", r"\\\1", re.sub(r"\s+", " ", s)).strip()
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//S Twin//Medicine reminders//EN"]
    for n, (title, tablets, times, days) in enumerate(items):
        for t in times:
            at = f"{start:%Y%m%d}T{t.replace(':', '')}00"
            text = safe(f"Take {tablets:g} x {title}")
            out += ["BEGIN:VEVENT", f"UID:{n}-{at}@stwin", f"DTSTAMP:{start:%Y%m%d}T000000Z", f"DTSTART:{at}", "DURATION:PT10M",
                    f"RRULE:FREQ=DAILY;COUNT={days}", f"SUMMARY:{text}", "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{text}",
                    "TRIGGER:PT0M", "END:VALARM", "END:VEVENT"]
    return "\r\n".join(out + ["END:VCALENDAR", ""])


def google_links(items, start: date):
    """One Google Calendar link per daily time. It opens a filled-in event for the person to save."""
    out = []
    for title, tablets, times, days in items:
        for t in times:
            at = datetime.fromisoformat(f"{start:%Y-%m-%d}T{t}")
            out.append(dict(time=t, title=title, url="https://calendar.google.com/calendar/render?" + urlencode(dict(
                action="TEMPLATE", text=f"Take {tablets:g} x {title}", dates=f"{at:%Y%m%dT%H%M%S}/{at + timedelta(minutes=10):%Y%m%dT%H%M%S}",
                recur=f"RRULE:FREQ=DAILY;COUNT={days}", ctz="Asia/Kolkata"))))
    return out


def last_day(start, days):
    return start + timedelta(days=days - 1)
