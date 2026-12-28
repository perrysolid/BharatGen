"""Try S Twin on your own photo, from the command line.

  python read_photo.py strip.jpg                             a medicine strip
  python read_photo.py page.jpg --kind prescription          a prescription
  python read_photo.py label.jpg --kind food                 a food or protein label

Needs a GPU and HF_TOKEN. Add --precision 4bit for a smaller GPU. The photo stays on this computer.
"""
import argparse
import json

from app.server import READ, label_out, medicine_from, prescription_out
from stwin import food
from stwin.reader import Patram

HEAD = {"SAME": "SAME MEDICINE ON THE OFFICIAL LIST", "ASK": "THERE MAY BE A TWIN: ASK YOUR DOCTOR", "NONE": "NO TWIN ON THE OFFICIAL LIST",
        "UNREAD": "NOT SURE ENOUGH TO ANSWER"}


def show(kind, raw):
    if kind == "front":
        return f"{raw['text']}\n\nRead the back too: the S Twin website compares the two sides."
    if kind == "food":
        x = label_out(food.judge(raw))
        return "\n".join([*(f"{k.replace('_', ' ')}: {v:g}" for k, v in x["values"].items()), *(f"LABEL DISAGREES WITH ITSELF: {c}" for c in x["conflicts"]),
                          *(f"Left blank: {u}" for u in x["unread"]), f"Price of 25 g of protein: {x['price_per_25g'] or 'not worked out'}"])
    if kind == "prescription":
        return "\n".join(f"{i['written']}: {i['status']}; times {', '.join(i['times']) or 'blank'}; days {i['days'] or 'blank'}"
                         + (f"\n    {'; '.join(i['problems'])}" if i["problems"] else "") for i in prescription_out(raw)["items"]) or "No medicine was read"
    d = medicine_from(raw, "Patram")
    out = [HEAD[d["decision"]]]
    if d["read_as"]:
        out.append(f"Read as: {' + '.join(d['read_as']['ingredients'])}, {d['read_as']['form']}")
    if d.get("twin"):
        t = d["twin"]
        out.append(f"Official entry: {t['name']}, code {t['code']}, pack {t['pack']}, MRP Rs. {t['mrp']:g}")
        if d["saving_percent"] is not None:
            out.append(f"Costs {d['saving_percent']:g}% less than your strip")
    return "\n".join(out + [f"  {r}" for r in d["problems"] or d.get("reasons", [])])


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("photos", nargs="+")
    a.add_argument("--kind", choices=list(READ), default="medicine")
    a.add_argument("--precision", choices=["bf16", "8bit", "4bit"], default="bf16")
    a.add_argument("--raw", action="store_true", help="also print exactly what Patram said")
    o = a.parse_args()
    patram = Patram(o.precision)
    for p in o.photos:
        raw = patram.read(p, *READ[o.kind])
        print(f"\n{p} ({sum(raw['seconds'].values()):.0f} s)\n{show(o.kind, raw)}", flush=True)
        if o.raw:
            print(json.dumps(raw, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
