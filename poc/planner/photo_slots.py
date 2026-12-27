"""Check that a vehicle photo fits its slot in the type-test document (front, rear, side).

The official layout has four slots: Tampak Depan, Tampak Belakang, Tampak Samping Kanan and Tampak
Samping Kiri (PM 23/2021 Lampiran II, heading "Foto Kendaraan", sources/REG03 page 33). This script
asks a free, hosted SigLIP demo which view a photo shows. Code compares the answer with the slot, and
a person looks at every photo that does not match.

usage: python -I photo_slots.py --photos <folder with labels.csv> --out out/photos

labels.csv needs the columns file and view (front / rear / side); rows with a reason in excluded are
left out. The demo runs SigLIP and CLIP on the same photo, so both are scored. Only public photos may
be sent. No account, key or paid API is used.
"""
import argparse
import csv
import json
import os
import time
from collections import Counter

SPACE = "merve/compare_clip_siglip"  # google/siglip-base-patch16-224 and openai/clip-vit-base-patch16
PROMPTS = {  # written once, before the first run; not tuned on the results
    "front": "a photo of the front of a car",
    "rear": "a photo of the rear of a car",
    "side": "a photo of the side of a car",
}
MODELS = ("clip", "siglip")  # order of the demo's two outputs


def pick(label_output):
    """Best view and its margin over the second view, from a Gradio Label output."""
    scores = {c["label"]: c["confidence"] for c in label_output["confidences"]}
    ranked = sorted(((scores.get(p, 0.0), v) for v, p in PROMPTS.items()), reverse=True)
    return ranked[0][1], ranked[0][0] - ranked[1][0], {v: round(scores.get(p, 0.0), 5) for v, p in PROMPTS.items()}


def summary(rows):
    out = {}
    for m in MODELS:
        ok = [r for r in rows if r[m] == r["view"]]
        out[m] = {"photos": len(rows), "correct": len(ok),
                  "per_view": {v: f"{sum(r['view'] == v for r in ok)}/{sum(r['view'] == v for r in rows)}" for v in PROMPTS},
                  "confusion": {f"{a} read as {b}": n for (a, b), n in sorted(Counter((r["view"], r[m]) for r in rows).items()) if a != b}}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from gradio_client import Client, handle_file  # only needed for a live run

    with open(os.path.join(a.photos, "labels.csv"), encoding="utf-8", newline="") as fh:
        labels = [r for r in csv.DictReader(fh) if not r.get("excluded")]
    os.makedirs(a.out, exist_ok=True)
    log = os.path.join(a.out, "answers.jsonl")  # one line per photo, so an interrupted run continues where it stopped
    rows = []
    if os.path.exists(log):
        with open(log, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh]
    done = {r["file"] for r in rows}
    client = Client(SPACE, token=False, verbose=False, analytics_enabled=False)
    for x in (x for x in labels if x["file"] not in done):
        start = time.time()
        outputs = client.predict(handle_file(os.path.join(a.photos, x["file"])), ", ".join(PROMPTS.values()), api_name="/infer")
        row = {"file": x["file"], "view": x["view"], "seconds": round(time.time() - start, 1)}
        for m, o in zip(MODELS, outputs):
            row[m], row[m + "_margin"], row[m + "_scores"] = pick(o)
        rows.append(row)
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        print(row["file"], row["view"], "| siglip", row["siglip"], "| clip", row["clip"], "|", row["seconds"], "s", flush=True)
    result = {"space": SPACE, "prompts": PROMPTS, "date": time.strftime("%Y-%m-%d"), "summary": summary(rows), "rows": rows}
    with open(os.path.join(a.out, "photo_slots.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
    print(json.dumps(result["summary"], indent=1))


if __name__ == "__main__":
    main()
