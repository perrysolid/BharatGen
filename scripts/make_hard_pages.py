"""Draw a harder set: prescriptions in handwriting-style fonts and protein labels, both made to look like phone photos.

The fonts imitate neat handwriting. They are not a doctor's handwriting. No real person, clinic or product. Needs a Mac for the fonts.
"""
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.make_prescriptions import DAYS, PLANS        # noqa: E402
from scripts.phone_look import phone_look                 # noqa: E402

S = "/System/Library/Fonts/"
HAND = [S + "Supplemental/Bradley Hand Bold.ttf", S + "Noteworthy.ttc", S + "MarkerFelt.ttc", S + "Supplemental/Brush Script.ttf",
        S + "Supplemental/SnellRoundhand.ttc", S + "Supplemental/Savoye LET.ttc"]
PRINT = S + "Supplemental/Arial.ttf"
MEDS = [("Telmisartan", "40 mg", "Tab", "Telmisartan 40 mg tablet"), ("Amlodipine", "5 mg", "Tab", "Amlodipine 5 mg tablet"),
        ("Cetirizine", "10 mg", "Tab", "Cetirizine 10 mg tablet"), ("Azithromycin", "500 mg", "Tab", "Azithromycin 500 mg tablet"),
        ("Glimepiride", "2 mg", "Tab", "Glimepiride 2 mg tablet"), ("Losartan", "50 mg", "Tab", "Losartan 50 mg tablet"),
        ("Pantocid", "40 mg", "Tab", "Pantoprazole 40 mg tablet"), ("Atorvastatin", "10 mg", "Tab", "Atorvastatin 10 mg tablet"),
        ("Dolo", "650 mg", "Tab", "Paracetamol 650 mg tablet"), ("Fluconazole", "150 mg", "Tab", "Fluconazole 150 mg tablet"),
        ("Quixolar", "20 mg", "Tab", None), ("Losartan", "", "Tab", None)]


def prescriptions():
    out, truth, rng = ROOT / "eval" / "prescriptions_hard", {}, random.Random(281)
    out.mkdir(parents=True, exist_ok=True)
    for n in range(12):
        face = HAND[n % len(HAND)]
        big = 1.35 if "Savoye" in face or "Snell" in face or "Brush" in face else 1
        f = lambda size: ImageFont.truetype(face, round(size * big))
        p = lambda size: ImageFont.truetype(PRINT, size)
        im = Image.new("RGB", (1240, 1200), "#fbfaf5")
        d = ImageDraw.Draw(im)
        d.text((80, 50), "SAMPLE CLINIC (made up)", font=p(40), fill="#143a6b")
        d.text((80, 105), f"Patient: Test Person {n + 1}", font=p(26), fill="black")
        d.line((80, 155, 1160, 155), fill="black", width=2)
        d.text((80, 180), "Rx", font=f(56), fill="#1b2a6b")
        lines, used, y = [], set(), 290
        while len(lines) < 3 + n % 2:
            name, strength, form, means = rng.choice(MEDS)
            if name in used:
                continue
            used.add(name)
            (plan, times), (span, count) = rng.choice(PLANS), rng.choice(DAYS)
            dy = rng.randint(-6, 6)
            d.text((85, y + dy), f"{form}. {name} {strength}".rstrip(), font=f(44), fill="#1b2a6b")
            d.text((740, y - dy), plan, font=f(44), fill="#1b2a6b")
            d.text((940, y), span, font=f(44), fill="#1b2a6b")
            y += 125
            lines.append(dict(name=name, means=means, times=times, days=count))
        d.text((80, 1130), "Synthetic page. Not a real prescription.", font=p(22), fill="#555555")
        (out / f"hx{n + 1:02d}.jpg").write_bytes(phone_look(im, 100 + n, glare=False).getvalue())
        truth[f"hx{n + 1:02d}.jpg"] = lines
    (out / "truth.json").write_text(json.dumps(truth, indent=1))
    print(len(truth), "pages,", sum(map(len, truth.values())), "medicines")


# protein, carbohydrate, fat per 100 g; serving g; servings; ingredients; what the label must be caught for
FOODS = [(80, 8, 5, 30, 33, "Whey protein concentrate, cocoa powder, sweetener (sucralose)", None), (90, 2, 1, 30, 30, "Whey protein isolate, flavour", None),
         (52, 33, 1, 25, 20, "Defatted soya flour", None), (25, 20, 48, 32, 15, "Roasted peanuts, salt", None), (78, 6, 7, 35, 28, "Whey protein concentrate, glycine, taurine, flavour", None),
         (82, 4, 6, 30, 16, "Pea protein, salt, flavour", None), (85, 5, 3, 30, 33, "Milk protein, flavour", None), (75, 10, 6, 33, 30, "Whey protein concentrate, cocoa powder", None),
         (70, 15, 6, 30, 33, "Whey protein concentrate, sugar", "serving"), (80, 6, 5, 30, 33, "Whey protein isolate, flavour", "weight"),
         (76, 9, 6, 32, 31, "Soya protein, cocoa powder", "energy"), (60, 25, 5, 40, 25, "Whey protein concentrate, sugar", "serving")]


def foods():
    out, truth, rng = ROOT / "eval" / "foods", {}, random.Random(77)
    out.mkdir(parents=True, exist_ok=True)
    f = lambda size: ImageFont.truetype(PRINT, size)
    for n, (p, c, fat, size, count, inside, wrong) in enumerate(FOODS):
        serve = round(p * size / 100 + (6 if wrong == "serving" else 0), 1)
        weight = size * count + (400 if wrong == "weight" else 0)
        kcal = 4 * p + 4 * c + 9 * fat + (170 if wrong == "energy" else 0)
        mrp = rng.randrange(299, 3999, 50)
        im = Image.new("RGB", (1000, 1150), rng.choice(["white", "#fff7e0", "#eef4ff"]))
        d = ImageDraw.Draw(im)
        d.text((50, 40), f"SAMPLE PROTEIN {n + 1} (made up)", font=f(40), fill="black")
        d.text((50, 110), f"Serving size: {size} g    Servings per pack: {count}", font=f(28), fill="black")
        per = lambda v: f"{v * size / 100:.1f}"
        rows = [("Nutrition", "Per 100 g", "Per serving"), ("Energy (kcal)", f"{kcal}", f"{kcal * size / 100:.0f}"), ("Protein (g)", f"{p}", f"{serve:g}"),
                ("Carbohydrate (g)", f"{c}", per(c)), ("Fat (g)", f"{fat}", per(fat))]
        for i, row in enumerate(rows):
            for x, cell in zip((60, 480, 740), row):
                d.text((x, 190 + 70 * i), cell, font=f(30), fill="black")
            d.line((50, 245 + 70 * i, 950, 245 + 70 * i), fill="black", width=2)
        words, line, y = f"Ingredients: {inside}.".split(), "", 600
        for w in words + [None]:
            if w is None or d.textlength(f"{line} {w}", font=f(28)) > 880:
                d.text((50, y), line, font=f(28), fill="black")
                line, y = w or "", y + 42
            else:
                line = f"{line} {w}".strip()
        d.text((50, 850), f"Net weight: {weight} g", font=f(32), fill="black")
        d.text((50, 910), f"MRP: Rs. {mrp}.00 (incl. of all taxes)", font=f(32), fill="black")
        d.text((50, 1080), "Synthetic label. Not a real product.", font=f(22), fill="#555555")
        (out / f"fd{n + 1:02d}.jpg").write_bytes(phone_look(im, 200 + n, glare=False).getvalue())
        truth[f"fd{n + 1:02d}.jpg"] = dict(conflict=wrong, values=dict(
            protein_g_per_100g=p, protein_g_per_serving=serve, serving_size_g=size, servings_per_pack=count, energy_kcal_per_100g=kcal,
            carbohydrate_g_per_100g=c, fat_g_per_100g=fat, net_weight_g=weight, mrp_rupees=mrp))
    (out / "truth.json").write_text(json.dumps(truth, indent=1))
    print(len(truth), "labels")


if __name__ == "__main__":
    prescriptions()
    foods()
