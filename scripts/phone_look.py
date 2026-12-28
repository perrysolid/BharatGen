"""Make a clean picture look like a quick phone photo: tilt, perspective, shadow, glare, blur, noise, JPEG. Same seed, same result."""
import io
import random

import numpy as np
from PIL import Image, ImageFilter


def phone_look(im, seed, glare=True):
    rng = random.Random(seed)
    im = im.convert("RGB")
    im.thumbnail((1500, 1500))
    w, h = im.size
    pad = round(.08 * max(w, h))
    desk = Image.new("RGB", (w + 2 * pad, h + 2 * pad), rng.choice(["#8a7a66", "#b9b4aa", "#5d6168", "#c9b79c"]))
    desk.paste(im, (pad, pad))
    W, H = desk.size
    j = lambda: rng.uniform(0, .045)
    quad = (j() * W, j() * H, j() * W, H - j() * H, W - j() * W, H - j() * H, W - j() * W, j() * H)
    im = desk.transform((W, H), Image.QUAD, quad, Image.BICUBIC).rotate(rng.uniform(-6, 6), Image.BICUBIC, fillcolor="#77716a")
    a = np.asarray(im).astype(np.float32)
    y, x = np.mgrid[0:H, 0:W] / np.array([H, W]).reshape(2, 1, 1)
    side = rng.choice([x, 1 - x, y, 1 - y])
    a *= (1 - rng.uniform(.25, .5) * side)[..., None]                       # light falls off to one side
    if glare:
        cx, cy, r = rng.uniform(.2, .8), rng.uniform(.2, .8), rng.uniform(.05, .10)
        a += 190 * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * r * r))[..., None]
    a += np.random.default_rng(seed).normal(0, 6, a.shape)
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(rng.uniform(.6, 1.3)))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=rng.randint(55, 80))
    out.seek(0)
    return out
