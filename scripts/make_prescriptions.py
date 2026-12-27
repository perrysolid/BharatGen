"""Draw made-up printed prescriptions with known answers. No real person, doctor or clinic. Needs a Mac for the fonts."""
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "eval" / "prescriptions"
FONTS = [f"/System/Library/Fonts/Supplemental/{n}.ttf" for n in ("Arial", "Times New Roman", "Verdana", "Courier New", "Georgia", "Trebuchet MS")]
# (printed name, strength, form word, the medicine it must resolve to; None = must not be accepted)
MEDS = [("Dolo", "500 mg", "Tab", "Paracetamol 500 mg tablet"), ("Pantocid", "40 mg", "Tab", "Pantoprazole 40 mg tablet"),
        ("Ramipril", "5 mg", "Tab", "Ramipril 5 mg tablet"), ("Metformin", "500 mg", "Tab", "Metformin 500 mg tablet"),
        ("Atenolol", "50 mg", "Tab", "Atenolol 50 mg tablet"), ("Omeprazole", "20 mg", "Cap", "Omeprazole 20 mg capsule"),
        ("Carvedilol", "6.25 mg", "Tab", "Carvedilol 6.25 mg tablet"), ("Omez", "20 mg", "Cap", "Omeprazole 20 mg capsule"),
        ("Spironolactone", "25 mg", "Tab", "Spironolactone 25 mg tablet"), ("Febuxostat", "80 mg", "Tab", "Febuxostat 80 mg tablet"),
        ("Zorvexin", "10 mg", "Tab", None), ("Ramipril", "", "Tab", None)]          # an invented brand; a missing strength
PLANS = [("1-0-1", ["08:00", "20:00"]), ("1-0-0", ["08:00"]), ("0-0-1", ["20:00"]), ("1-1-1", ["08:00", "14:00", "20:00"]), ("1-0-2", []), ("SOS", [])]
DAYS = [("5 days", 5), ("10 days", 10), ("30 days", 30), ("2 weeks", 14), ("", None)]


def main():
    rng, truth = random.Random(28), {}
    OUT.mkdir(parents=True, exist_ok=True)
    for n in range(12):
        f = lambda size: ImageFont.truetype(FONTS[n % len(FONTS)], size)
        im = Image.new("RGB", (1240, 1500), "white")
        d = ImageDraw.Draw(im)
        d.text((80, 60), "SAMPLE CLINIC (made up)", font=f(44), fill="#143a6b")
        d.text((80, 125), "Dr. Example, for testing only", font=f(28), fill="black")
        d.line((80, 180, 1160, 180), fill="black", width=3)
        d.text((80, 210), f"Patient: Test Person {n + 1}     Date: 28/12/2026", font=f(28), fill="black")
        d.text((80, 290), "Rx", font=f(56), fill="black")
        lines, used, y = [], set(), 390
        while len(lines) < 3 + n % 2:
            name, strength, form, means = rng.choice(MEDS)
            if name in used:
                continue
            used.add(name)
            (plan, times), (span, count) = rng.choice(PLANS), rng.choice(DAYS)
            d.text((90, y), f"{len(lines) + 1}. {form}. {name} {strength}".rstrip(), font=f(34), fill="black")
            if n % 3 == 0:                                                  # schedule on the line below
                d.text((150, y + 50), f"{plan}    {'x ' + span if span else ''}", font=f(30), fill="black")
                y += 135
            else:
                d.text((720, y), plan, font=f(34), fill="black")
                d.text((900, y), span, font=f(34), fill="black")
                y += 95
            lines.append(dict(name=name, means=means, times=times, days=count))
        d.text((80, 1380), "Synthetic page. Not a real prescription.", font=f(24), fill="#555555")
        if n % 4 == 1:
            im = im.rotate(rng.uniform(-3, 3), expand=True, fillcolor="#d8d4cc", resample=Image.BICUBIC)
        if n % 4 == 2:
            im = im.filter(ImageFilter.GaussianBlur(1.6))
        if n % 4 == 3:
            im = im.resize((im.width // 2, im.height // 2))
        name = f"rx{n + 1:02d}.jpg"
        im.save(OUT / name, quality=60 if n % 4 == 3 else 85)
        truth[name] = lines
    (OUT / "truth.json").write_text(json.dumps(truth, indent=1))
    print(len(truth), "pages,", sum(map(len, truth.values())), "medicines")


if __name__ == "__main__":
    main()
