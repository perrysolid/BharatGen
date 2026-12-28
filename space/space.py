"""S Twin on Hugging Face ZeroGPU: Patram 1.5 at full size reads a photo, then the same code as the main app judges it."""
import json
import time

import spaces                                              # must come before torch
import gradio as gr

from app.server import READ
from benchmark_handwriting import MAX_TOKENS as WORD_TOKENS, PROMPTS as WORD_PROMPTS
from read_photo import show
from stwin.reader import Patram, prepare

KINDS = {"Medicine strip": "medicine", "Prescription": "prescription", "Protein or food label": "food", "Front of a food pack": "front"}
PATRAM = Patram("bf16", device_map="cuda")


# Hugging Face refuses a visitor whose free time left is less than this, so ask for little more than the longest read of each kind.
LONGEST = {"medicine": 28, "prescription": 20, "food": 25, "front": 14}


@spaces.GPU(duration=lambda image, kind: LONGEST[kind])
def ask(image, kind):
    prompts, limits = READ[kind]
    out, seconds = {}, {}
    for key, prompt in prompts.items():
        t = time.perf_counter()
        out[key] = PATRAM.ask(image, prompt, limits[key])
        seconds[key] = round(time.perf_counter() - t, 2)
    return {**out, "seconds": seconds}


@spaces.GPU(duration=15)
def ask_word(image):
    return {k: PATRAM.ask(image, p, WORD_TOKENS[k]) for k, p in WORD_PROMPTS.items()}


def read_word(photo: gr.FileData) -> str:
    """For benchmark_handwriting.py: one handwritten medicine name, read twice."""
    t = time.perf_counter()
    raw = ask_word(prepare(photo["path"]))
    return json.dumps({**raw, "seconds": {"both": round(time.perf_counter() - t, 2)}}, ensure_ascii=False)


def read(photo, kind):
    if not photo:
        raise gr.Error("Choose a photo first")
    if KINDS.get(kind, kind) not in READ:
        raise gr.Error("Unknown kind of photo")
    try:
        image = prepare(photo)
    except Exception:
        raise gr.Error("That file is not a photo this app can open")
    raw = ask(image, KINDS.get(kind, kind))
    return show(KINDS.get(kind, kind), raw), f"{sum(raw['seconds'].values()):.0f} seconds", json.dumps(raw, indent=1, ensure_ascii=False)


with gr.Blocks(title="S Twin: Patram reads your photo", delete_cache=(600, 600)) as demo:
    gr.Markdown("# S Twin\nPatram 1.5 reads your medicine strip, printed prescription or protein label. S Twin answers only when Patram's separate readings agree.\n\n"
                "Hide any names before you upload. S Twin does not keep your photo, but Hugging Face holds it for a while so it can be read. This is not medical advice.")
    with gr.Row():
        with gr.Column():
            photo = gr.Image(type="filepath", label="Photo", sources=["upload", "webcam", "clipboard"])
            kind = gr.Radio(list(KINDS), value="Medicine strip", label="What is it?")
            go = gr.Button("Read the photo", variant="primary")
            gr.Examples([["eval/prescriptions/rx03.jpg", "Prescription"], ["eval/prescriptions_hard/hx01.jpg", "Prescription"],
                         ["eval/foods/fd09.jpg", "Protein or food label"]], [photo, kind], cache_examples=False)
        with gr.Column():
            answer = gr.Textbox(label="Answer", lines=9)
            took = gr.Textbox(label="Time on the GPU")
            with gr.Accordion("Exactly what Patram said", open=False):
                said = gr.Code(language="json", label="")
    go.click(read, [photo, kind], [answer, took, said], api_name="read", concurrency_limit=2)
    gr.api(read_word, api_name="read_word", concurrency_limit=4)

if __name__ == "__main__":
    demo.queue(max_size=20).launch(show_error=True)
