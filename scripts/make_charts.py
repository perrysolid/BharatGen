"""Draw the write-up's charts from the saved results. Needs: pip install matplotlib.

  python scripts/make_charts.py
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                     # noqa: E402
from matplotlib import font_manager                 # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evaluate import _same, labels, one_prompt, phone_rows      # noqa: E402
from stwin.composition import parse                             # noqa: E402
from stwin.reader import judge                                  # noqa: E402

RIGHT, WRONG, NONE, INK, SOFT, GRID = "#257de0", "#f47230", "#d9dde3", "#191919", "#666666", "#e4e4e4"
OUT = ROOT / "docs" / "charts"
font_manager.fontManager.addfont(str(ROOT / "app" / "static" / "anek.ttf"))
plt.rcParams.update({"font.family": [font_manager.FontProperties(fname=str(ROOT / "app" / "static" / "anek.ttf")).get_name(), "sans-serif"], "font.size": 12,
                     "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GRID, "figure.facecolor": "white", "savefig.dpi": 200})


def save(fig, name):
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / f"{name}.png", bbox_inches="tight", pad_inches=.15)
    plt.close(fig)
    print("wrote", OUT / f"{name}.png")


def heading(fig, title, sub, y=1.0):
    fig.text(.01, y + .075, title, fontsize=17, weight="bold", va="bottom")
    fig.text(.01, y + .065, sub, fontsize=11.5, color=SOFT, va="top")


def journey():
    d = json.loads((ROOT / "results" / "versions.json").read_text())
    v = d["versions"]
    fig, ax = plt.subplots(figsize=(9.4, 3.1))
    y = range(len(v))[::-1]
    for part, colour, left in (("right", RIGHT, lambda r: 0), ("wrong", WRONG, lambda r: r["right"]), ("none", NONE, lambda r: r["right"] + r["wrong"])):
        ax.barh(list(y), [r[part] for r in v], left=[left(r) for r in v], height=.52, color=colour, edgecolor="white", linewidth=1.6,
                label={"right": "Right", "wrong": "Wrong, but answered", "none": "No answer given"}[part])
    for i, r in zip(y, v):
        ax.text(r["right"] / 2, i, r["right"], ha="center", va="center", color="white", weight="bold")
        ax.text(d["photos"] + 1.5, i, f"{r['wrong']} wrong", va="center", weight="bold" if r["wrong"] in (0, v[0]["wrong"]) else "normal")
    ax.set_yticks(list(y), [r["version"] for r in v])
    ax.set_xlim(0, d["photos"] + 14)
    ax.set_xticks([])
    ax.tick_params(length=0)
    ax.spines[["bottom", "left"]].set_visible(False)
    ax.legend(loc="upper left", bbox_to_anchor=(-.01, 0.02), ncols=3, frameon=False, handlelength=1, handleheight=1)
    heading(fig, f"Wrong answers fell from {v[0]['wrong']} to {v[-1]['wrong']}, version by version", f"{d['photos']} strip photos. Every version of our code, run on the same Patram readings.")
    save(fig, "journey")


def stage(rows, raw, skip):
    """Wrong answers accepted when only some checks are switched on."""
    wrong = 0
    for r in rows:
        got = one_prompt(raw[r["id"]])
        if skip is not None and got is not None:
            j = judge(raw[r["id"]])
            left = [p for p in j.problems if not any(s in p for s in skip)]
            got = None if j.composition is None or left else got
        wrong += got is not None and not (r["truth"] and _same(got, parse(r["truth"])))
    return wrong


def checks():
    read = lambda n: json.loads((ROOT / "eval" / "readings" / f"{n}.json").read_text())
    title, known = ["name line", "same strength was read"], ["not a drug name"]
    steps = [("One\nprompt", None), ("+ small\nprint", title + known), ("+ name\nline", known), ("+ drug\nlist", [])]
    sets = [("69 new photos", labels("fresh"), read("bf16")), ("The same, 4-bit Patram", labels("fresh"), read("4bit")),
            ("First 38 photos", labels("test"), read("bf16")), ("35 phone-look photos", phone_rows(labels("all")), read("bf16_phone"))]
    fig, axes = plt.subplots(1, 4, figsize=(9.4, 2.7), sharey=True)
    out = {}
    for ax, (name, rows, raw) in zip(axes, sets):
        n = out[name] = [stage(rows, raw, s) for _, s in steps]
        ax.bar(range(4), n, width=.5, color=[WRONG] + [RIGHT] * 3)
        for i, k in enumerate(n):
            ax.text(i, k + .25, k, ha="center", weight="bold")
        ax.set_xticks(range(4), [s for s, _ in steps], fontsize=9)
        ax.set_yticks([])
        ax.tick_params(length=0)
        ax.spines["left"].set_visible(False)
        ax.set_title(name, fontsize=12, loc="left", weight="bold")
    axes[0].set_ylim(0, 14)
    heading(fig, "Checking against the small print removes most mistakes", "Wrong answers accepted, as each check is switched on. Orange is Patram alone, blue is with our checks.", 1.02)
    save(fig, "checks")
    (ROOT / "results" / "checks.json").write_text(json.dumps(dict(steps=[s.replace("\n", " ") for s, _ in steps], wrong=out), indent=1))


def handwriting():
    f = ROOT / "results" / "handwriting_bf16.json"
    d = json.loads(f.read_text())
    if "learned" not in d:
        return
    a, b, n = d["spelling only"], d["learned"], d["words"]
    rows = [("Right name first", "first"), ("Right name in the three shown", "three")]
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 2.3), sharey=True)
    for ax, size in zip(axes, ("78", "all")):
        for i, (label, k) in enumerate(rows):
            for shift, (m, colour, who) in zip((.19, -.19), ((a, NONE, "Closest spelling"), (b, RIGHT, "Trained"))):
                v = m[size][k]
                ax.barh(1 - i + shift, v, height=.32, color=colour, label=who if i == 0 else None)
                ax.text(v + 2, 1 - i + shift, v, va="center", weight="bold" if who == "Trained" else "normal")
        ax.set_yticks([1, 0], [r[0] for r in rows])
        ax.set_xlim(0, n)
        ax.set_xticks([])
        ax.tick_params(length=0)
        ax.spines["bottom"].set_visible(False)
        ax.set_title("Choosing from 78 names" if size == "78" else f"Choosing from {d['all names']:,} names", fontsize=12, loc="left", weight="bold")
    axes[0].legend(loc="upper left", bbox_to_anchor=(-.02, 0.02), ncols=2, frameon=False, handlelength=1, handleheight=1)
    heading(fig, "Training on Patram's own mistakes finds more names", f"{n} names handwritten by doctors, kept out of the training.", 1.05)
    save(fig, "handwriting")


if __name__ == "__main__":
    journey()
    checks()
    handwriting()
