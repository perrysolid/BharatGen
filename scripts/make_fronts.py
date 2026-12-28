"""Draw a front for each of the 12 made-up protein labels, some with claims that its own back contradicts. Needs a Mac for the font."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.phone_look import phone_look                  # noqa: E402

# protein grams, per what, net weight, and claims with whether the back agrees (True, False)
F = {1: ((24, "serving", True), (990, True), [("High Protein", True), ("No Added Sugar", True), ("Vegan", False)]),
     2: ((27, "serving", True), (900, True), [("100% Whey Isolate", True), ("Soy Free", True)]),
     3: ((52, "100 g", True), (500, True), [("Plant Based", True), ("High Protein", True)]),
     4: ((30, "100 g", False), (480, True), [("No Palm Oil", True), ("Vegan", True)]),
     5: ((27.3, "serving", True), (1000, False), [("Gluten Free", True)]),
     6: ((24.6, "serving", True), (480, True), [("Vegan", True), ("No Soy", True)]),
     7: ((30, "serving", False), (990, True), [("Plant Based", False)]),
     8: ((24.8, "serving", True), (990, True), [("100% Whey Isolate", False), ("High Protein", True)]),
     9: ((27, "serving", True), (990, True), [("No Added Sugar", False)]),
     10: ((24, "serving", True), (1390, True), [("100% Whey Isolate", True)]),
     11: ((28, "serving", False), (992, True), [("Soy Free", False), ("Plant Based", True)]),
     12: ((60, "100 g", True), (1000, True), [("No Added Sugar", False), ("High Protein", True)])}


def main():
    out, truth = ROOT / "eval" / "foods_front", {}
    out.mkdir(parents=True, exist_ok=True)
    f = lambda s: ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", s)
    for n, ((grams, per, p_ok), (weight, w_ok), claims) in F.items():
        ink, paper = [("white", "#12355b"), ("#1c1c1c", "#f4c430"), ("white", "#7a1f2b"), ("#10301f", "#dfeee3")][n % 4]
        im = Image.new("RGB", (900, 1150), paper)
        d = ImageDraw.Draw(im)
        d.text((60, 60), f"SAMPLE PROTEIN {n}", font=f(62), fill=ink)
        d.text((60, 210), f"{grams:g} g", font=f(170), fill=ink)
        d.text((60, 400), f"PROTEIN PER {per.upper()}", font=f(44), fill=ink)
        for i, (c, _) in enumerate(claims):
            d.rounded_rectangle((60, 540 + 110 * i, 640, 625 + 110 * i), 20, outline=ink, width=4)
            d.text((85, 560 + 110 * i), c, font=f(40), fill=ink)
        d.text((60, 980), f"Net weight {weight} g", font=f(40), fill=ink)
        d.text((60, 1080), "Synthetic pack. Not a real product.", font=f(22), fill=ink)
        (out / f"fd{n:02d}.jpg").write_bytes(phone_look(im, 300 + n, glare=False).getvalue())
        truth[f"fd{n:02d}.jpg"] = [dict(claim=f"{grams:g} g protein", agrees=p_ok), dict(claim="Net weight", agrees=w_ok),
                                  *(dict(claim=c, agrees=ok) for c, ok in claims)]
    (out / "truth.json").write_text(json.dumps(truth, indent=1))
    print(len(truth), "fronts,", sum(map(len, truth.values())), "claims,", sum(not c["agrees"] for t in truth.values() for c in t), "contradicted by the back")


if __name__ == "__main__":
    main()
