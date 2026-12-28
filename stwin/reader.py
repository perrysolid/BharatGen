"""Patram reads the strip; code decides whether the reading can be trusted.

Three questions per photo: the medicine-name line, all the small print word for
word, and the fields as JSON. A field is accepted only if it is also present in
the word-for-word text and does not contradict the name line. Patram's own
confidence is never used.
"""
import json
import os
import re
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

from .composition import FORMS, RELEASE, SALTS, STRENGTH, Composition, Unparsed, _find, parse, to_mg

MODEL = "bharatgenai/Patram1.5-7B"

PROMPTS = {
    "title": (
        "This is a photo of a medicine pack sold in India. Read only the generic (scientific) medicine name line, "
        "with the release type, the form and the strength printed in that line. Copy it exactly as printed. "
        "Leave out the brand name, the maker, colours and Hindi text. Do not add anything that is not printed. "
        "If no generic name is visible, reply only: NOT VISIBLE"),
    "text": (
        "Transcribe the English text printed on this medicine pack, word for word, including the part that starts "
        "'Each tablet contains' or 'Each capsule contains', the strengths, the number of tablets and the MRP. "
        "Write text that repeats on the strip only once. Mark any word you cannot read as [unclear]. "
        "If there is no readable text, reply only: NOT VISIBLE"),
    "fields": (
        "Extract the medicine details printed on this pack as JSON with exactly these keys:\n"
        '{"ingredients": [{"name": "", "strength": "", "unit": "", "release": ""}], "form": "", '
        '"tablets_in_pack": "", "mrp_rupees": ""}\n'
        "name: the generic drug with its salt, never the brand name. strength and unit: as printed for that drug. If the "
        "pack says 'equivalent to' another amount, use the amount after 'equivalent to'. A number inside a brand name is "
        "not a strength. release: copy words such as prolonged-release, extended release, gastro-resistant or enteric "
        "coated, otherwise null. form: such as tablet, capsule or orally disintegrating tablet. "
        "Use null for anything that is not printed or cannot be read. Reply with the JSON only."),
}
# Colours and fillers printed in the composition. Skipped only when no strength is given.
NOT_DRUGS = re.compile(r"\b(?:ferric oxide|iron oxide|oxides? of iron|titanium dioxide|sunset yellow|tartrazine|indigo carmine|"
                       r"brilliant blue|erythrosine|quinoline yellow|ponceau|excipients?|colou?rs?)\b", re.I)
MAX_TOKENS = {"title": 120, "text": 700, "fields": 350}


@dataclass
class Reading:
    composition: Composition | None
    problems: list = field(default_factory=list)
    mrp: float | None = None
    units: int | None = None

    @property
    def accepted(self):
        return self.composition is not None and not self.problems


def first_json(text):
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON")
    obj, _ = json.JSONDecoder().raw_decode(text[start:])
    if not isinstance(obj, dict):
        raise ValueError("not an object")
    return obj


def fields_to_composition(d):
    """Build the composition from the JSON alone, with no cross-checks."""
    items = d.get("ingredients")
    if not isinstance(items, list) or not items or not all(isinstance(i, dict) for i in items):
        raise Unparsed("no ingredients were read")
    items = [i for i in items if i.get("strength") or not NOT_DRUGS.search(str(i.get("name") or ""))]
    if not items:
        raise Unparsed("no ingredients were read")
    parts = []
    for i in items:
        name, amount, unit = (str(i.get(k) or "").strip() for k in ("name", "strength", "unit"))
        if not name:
            raise Unparsed("drug name not readable")
        found = STRENGTH.findall(amount) or STRENGTH.findall(amount + unit)
        if len(found) != 1:
            raise Unparsed(f"strength of {name} is not printed or not readable")
        rel = _find(RELEASE, str(i.get("release") or "")) or _find(RELEASE, name)
        tag = {"prolonged": "(SR)", "gastro": "(GR)", "immediate": "(IR)"}.get(rel, "")
        for _, pat in RELEASE:
            name = re.sub(pat, " ", name, flags=re.I)
        parts.append(f"{STRENGTH.sub(' ', name)} {found[0][0]}{found[0][1]} {tag}")
    return parse(" and ".join(parts) + " " + str(d.get("form") or ""))


def _squash(s):
    return re.sub(r"[^a-z0-9.]", "", s.lower())


KNOWN = set((Path(__file__).parent.parent / "data" / "drug_names.txt").read_text(encoding="utf-8").split("\n")) - {""}
SPECIAL = {"orally disintegrating": r"disintegrat|dissolving|\bodt\b", "dispersible": r"dispersible|\btab(?:let)?s?\s*dt\b", "sublingual": r"sub[\s-]*lingual", "effervescent": r"effervescent"}


def _has_word(word, text):
    """Whole-word start only: 'omeprazole' must not be found inside 'esomeprazole', or after 'S(-)'."""
    text = re.sub(r"-\s*\n\s*", "", text.lower())
    return any(not re.search(r"(?:^|[^a-z])(?:s|r|es|levo|dex|dextro)[\s()\-]+$", text[:m.start()])
               for m in re.finditer(rf"(?<![a-z]){re.escape(word)}", text))


def _number(v):
    m = re.search(r"\d+(?:\.\d+)?", str(v or "").replace(",", ""))
    return float(m.group()) if m else None


def judge(raw):
    """raw = {'title':..., 'text':..., 'fields':...} -> Reading with every problem listed."""
    try:
        data = first_json(raw["fields"])
        comp = fields_to_composition(data)
    except (ValueError, Unparsed) as e:
        return Reading(None, [str(e)])
    problems = []
    title, seen = raw["title"], raw["title"] + "\n" + raw["text"]
    amounts = set()
    for n, u in STRENGTH.findall(seen):
        try:
            amounts.add(to_mg(n, u))
        except Unparsed:
            pass
    printed = [str(i.get("name")) for i in data["ingredients"] if i.get("strength")]
    for p in printed:
        words = re.findall(r"[a-z]{4,}", p.lower())
        if not words or not all(_has_word(w, seen) for w in words):
            problems.append(f"the drug name {p!r} was not found in the pack's text")
    for i in comp.ingredients:
        if i.mg not in amounts:
            problems.append(f"{i.name} {i.mg:g} mg was not found in the pack's text")
    slow_seen = bool(re.search(RELEASE[0][1], seen, re.I))
    slow_read = any(i.release == "prolonged" for i in comp.ingredients)
    if slow_seen != slow_read:
        problems.append("the readings disagree about slow release")
    if not re.search(r"\bcap(?:s|sules?)?\b" if "capsule" in comp.form else r"\btab(?:s|lets?)?\b", seen, re.I):
        problems.append(f"the form ({comp.form}) was not found in the pack's text")
    # Seen in testing: a tablet passed as a capsule because "cap" was printed elsewhere on the pack.
    named = {w for w, pat in (("tablet", r"\btab(?:s|lets?)?\b"), ("capsule", r"\bcap(?:s|sules?)?\b")) if re.search(pat, title, re.I)}
    if len(named) == 1 and named != {"capsule" if "capsule" in comp.form else "tablet"}:
        problems.append("the name line shows a different form")
    for word, pat in SPECIAL.items():
        if (word in comp.form) != bool(re.search(pat, seen, re.I)):
            problems.append(f"the readings disagree about whether this is {word}")
    # Seen in testing: 'amloclodipine' and 'varfarin', misread the same way twice.
    for name in sorted(comp.names - KNOWN):
        problems.append(f"{name} is not a drug name on the lists this app knows, so it may be misread")
    # Seen in testing: one drug's strength copied onto the other drug in a combination.
    if len({i.mg for i in comp.ingredients}) < len(comp.ingredients) and len(STRENGTH.findall(title)) < len(comp.ingredients):
        problems.append("the same strength was read for two drugs, and the name line does not confirm it")
    if len(comp.ingredients) == 1 and comp.ingredients[0].salt is None:
        salts = {SALTS[w] for w in re.findall(r"[a-z]+", title.lower()) if SALTS.get(w)} - set(comp.ingredients[0].name.split())
        if salts and comp.ingredients[0].name in title.lower():
            comp = Composition((replace(comp.ingredients[0], salt=sorted(salts)[0]),), comp.form)
    # The name line is an independent reading: whatever it states must agree.
    title_mg = set()
    for n, u in STRENGTH.findall(title):
        try:
            title_mg.add(to_mg(n, u))
        except Unparsed:
            pass
    if title_mg - {i.mg for i in comp.ingredients}:
        problems.append("the name line shows a different strength")
    try:
        t = parse(title)
        if t.names != comp.names:
            problems.append("the name line shows a different drug")
        elif t.form != comp.form:
            problems.append("the name line shows a different form")
    except Unparsed:
        pass
    mrp, units = _number(data.get("mrp_rupees")), _number(data.get("tablets_in_pack"))
    digits = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", seen.replace(",", ""))}
    return Reading(comp, problems, mrp if mrp in digits else None, int(units) if units in digits and units else None)


def prepare(path):
    """Open any phone photo, upright, and enlarge very small ones."""
    from PIL import Image, ImageOps
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    scale = 1280 / max(im.size)
    if scale > 1 or max(im.size) > 2000:
        scale = scale if scale > 1 else 2000 / max(im.size)
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    return im


class Patram:
    """The open weights through Transformers. precision: bf16, 8bit or 4bit."""

    def __init__(self, precision="bf16", model=MODEL, device_map="auto"):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig
        self.torch, self.precision = torch, precision
        opts = {"trust_remote_code": True, "token": os.environ.get("HF_TOKEN")}
        self.processor = AutoProcessor.from_pretrained(model, **opts)
        quant = {"8bit": dict(load_in_8bit=True),
                 "4bit": dict(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16)}
        if precision in quant:
            # Patram casts pixels to the type of its first vision weight, so the vision part must stay
            # uncompressed: a 4-bit weight is stored as bytes, which breaks the photo.
            keep = ["model.vision_tower", "model.adapter", "lm_head"]
            opts["quantization_config"] = BitsAndBytesConfig(llm_int8_skip_modules=keep, **quant[precision])
        self.model = AutoModelForImageTextToText.from_pretrained(
            model, torch_dtype=torch.bfloat16, device_map=device_map, **opts).eval()
        self.device = self.model.get_input_embeddings().weight.device

    def ask(self, image, prompt, max_tokens):
        msg = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}]
        text = self.processor.tokenizer.apply_chat_template(msg, tokenize=False, add_generation_prompt=True)
        x = self.processor(text=text, images=[image], return_tensors="pt").to(self.device)
        with self.torch.inference_mode():
            y = self.model.generate(**x, max_new_tokens=max_tokens, do_sample=False)
        return self.processor.post_process_image_text_to_text(y[:, x["input_ids"].shape[1]:])[0].strip()

    def read(self, path, prompts=PROMPTS, limits=MAX_TOKENS):
        image, out, seconds = prepare(path), {}, {}
        for key, prompt in prompts.items():
            t = time.perf_counter()
            out[key] = self.ask(image, prompt, limits[key])
            seconds[key] = round(time.perf_counter() - t, 2)
        return {**out, "seconds": seconds}


class PatramMac(Patram):
    """The community 4-bit MLX conversion, for Apple computers. Slower and less exact than bf16."""

    def __init__(self, folder):
        import sys
        sys.path.insert(0, str(folder))
        import patram_mlx
        self.mlx, self.precision = patram_mlx, "mac 4bit"
        self.model, self.processor = patram_mlx.PatramMLX(str(folder)), patram_mlx.load_processor(folder)

    def ask(self, image, prompt, max_tokens):
        text = self.processor.tokenizer.apply_chat_template(
            [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}],
            tokenize=False, add_generation_prompt=True)
        x = self.processor(text=text, images=[image], return_tensors="pt")
        return self.mlx.generate(self.model, self.processor, x, max_tokens).strip()


def save_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False))
    tmp.replace(path)
