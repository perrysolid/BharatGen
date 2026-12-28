import io
import json
import re
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image

import benchmark_handwriting as hand
from evaluate import labels, one_prompt, per_field, phone_rows
from read_photo import show
from scripts.phone_look import phone_look

ROOT = Path(__file__).resolve().parent.parent
READINGS = json.loads((ROOT / "eval" / "readings" / "bf16.json").read_text())


def test_every_sentence_on_the_page_has_hindi():
    class Text(HTMLParser):
        found, skip = [], False

        def handle_starttag(self, tag, attrs):
            self.skip = tag in ("title", "script", "style") or ("class", "said") in attrs      # quotes stay as printed

        def handle_data(self, d):
            if d.strip() and not self.skip:
                self.found.append(d.strip())

    page = Text()
    page.feed((ROOT / "app/static/index.html").read_text())
    hindi = (ROOT / "app/static/hindi.js").read_text()
    missing = [t for t in page.found if f"'{t}'" not in hindi and f'"{t}"' not in hindi]
    assert missing == ["S Twin"]


def test_phone_look_is_repeatable_and_keeps_a_picture():
    im = Image.new("RGB", (400, 300), "white")
    a, b, c = (phone_look(im, s).getvalue() for s in (1, 1, 2))
    assert a == b != c and Image.open(io.BytesIO(a)).size[0] > 300


def test_phone_rows_and_fields():
    rows = phone_rows(labels("all"))
    assert len(rows) == 35 and all(r["split"] == "fresh" for r in rows)
    fields = per_field(labels("fresh"), READINGS, one_prompt)
    assert fields["strength"] == [49, 50]


def test_command_line_answers_and_refuses():
    assert "Fluoxetine Hydrochloride Capsules" in show("medicine", READINGS["f000"])
    assert show("medicine", READINGS["f029"]).startswith("NOT SURE")
    page = json.loads((ROOT / "eval/readings/prescriptions_bf16.json").read_text())["rx01.jpg"]
    assert re.search(r"Metformin 500 mg.*found; times 08:00; days 14", show("prescription", page))


def test_handwritten_names_are_never_guessed():
    names = ["napa", "monas", "montex"]
    assert hand.checked(dict(word="Napa", letters="N a p a"), names) == "napa"
    assert hand.checked(dict(word="Napo", letters="N a p o"), names) is None          # near a real name, but not that name
    assert hand.checked(dict(word="Monas", letters="M o n t e x"), names) is None     # the two readings disagree
    assert hand.nearest(dict(word="Napo", letters=""), names) == "napa"
    assert hand.checked(dict(word="NOT VISIBLE", letters="?"), names) is None and hand.shortlist(dict(word="NOT VISIBLE"), names) == []
