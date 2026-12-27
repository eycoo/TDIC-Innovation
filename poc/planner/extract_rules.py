"""The "AI reads" step, tested with a free vision-language model (VLM).

The vehicle-type definition of each regulation is cut out of the archived PDF as page
images. The VLM reads the images and returns criteria with quotes. Code then checks every
quote word for word against the PDF text and scores the result against the reference rule
files (AI-drafted, every quote verified by verify_quotes.py).

usage:
  python -I extract_rules.py --sources ../../sources --rules rules --specs specs --out out/extract --dry-run
  python -I extract_rules.py --sources ../../sources --rules rules --specs specs --out out/extract [--input text] [--only R94,R10]

--dry-run writes the page images and prompts and sends nothing. A real run sends them to the
public demo of Step-3.7-Flash (open weights, Apache-2.0): no account, no key, no cost. Only
public regulation pages are sent: no vehicle data, no personal or company data.
"""
import argparse
import base64
import concurrent.futures as cf
import datetime
import glob
import json
import os
import re
import sys
import time
import urllib.request

import fitz  # PyMuPDF

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_quotes import norm  # noqa: E402

MODEL = "stepfun-ai/Step-3.7-Flash"
SPACE = "https://stepfun-ai-step-3-7-flash-dev.hf.space/gradio_api/call/chat_with_step"
MAX_TOKENS = 16000
WORKERS = 3  # a shared public demo: keep the load low
PARTS = 3          # page parts per request; a longer target is split so that the answer fits in MAX_TOKENS

# Where each definition sits: (page, first words) up to (page, first words after it).
TARGETS = [
    {"id": "R100", "source": "UNR100", "start": (8, r"2\.51\."), "end": (9, r"3\.")},
    {"id": "R94", "source": "UNR094", "start": (5, r"2\.6\."), "end": (6, r"2\.7\.")},
    {"id": "R51", "source": "UNR051", "start": (4, r"2\.2\."), "end": (4, r"2\.3\.")},
    {"id": "R83", "source": "UNR083", "start": (5, r"2\.1\."), "end": (5, r"2\.2\.")},
    {"id": "R101", "source": "UNR101", "start": (5, r"2\.2\."), "end": (5, r"2\.3\.")},
    {"id": "R10", "source": "UNR010", "start": (6, r"2\.9\."), "end": (6, r"2\.10\.")},
    {"id": "R13H", "source": "UNR013H", "start": (5, r"2\.2\."), "end": (5, r"2\.3\.")},
    {"id": "PM33-52", "source": "REG03", "start": (13, r"\(7\)"), "end": (17, r"Pasal 53"),
     "about": "Pasal 52 from ayat (7): the main specifications that decide the vehicle type, and their tolerances"},
    {"id": "PM33-55", "source": "REG03", "start": (18, r"Pasal 55"), "end": (20, r"16\."),
     "about": "Pasal 55: the supporting specifications that decide the variant"},
]

SYSTEM = (
    "You extract the criteria that define a vehicle type from regulation pages, for homologation planning. "
    "Use only the pages you are given and ignore other definitions, page headers and footnotes. "
    "Every quote must be copied character for character: do not translate, fix, shorten inside, or join separate "
    "passages. If a criterion has sub-items, return one entry per lowest-level sub-item that is a criterion of its "
    "own. Mark a criterion 'judgement' when the text makes it depend on an effect or on how essential the "
    "difference is (for example 'in so far as', 'differ essentially', 'negative effect'); otherwise mark it 'hard'. "
    "Map each criterion to the spec fields it needs, choosing only from the list given; return an empty list when "
    "none fits. Answer with JSON only."
)
FORMAT = ('Return {"criteria": [{"clause": "...", "kind": "hard" or "judgement", "quote": "...", "spec_fields": ["..."]}]}')
CLAUSE_HINT = {
    "UN": "Write `clause` as the paragraph number in the text, for example 2.6.1, or 2.51(a) for a lettered item.",
    "ID": "Write `clause` as pasal.ayat.huruf.angka, for example 52.7.b.1 for Pasal 52 ayat (7) huruf b angka 1, "
          "or 52.9 for a whole ayat. Do not go below angka: the options a), b), c) under an angka belong to that entry.",
}


def page_lines(page):
    rows = {}
    for w in page.get_text("words"):
        rows.setdefault((w[5], w[6]), []).append(w)
    return sorted((min(w[1] for w in v), max(w[3] for w in v), " ".join(w[4] for w in sorted(v, key=lambda w: w[0])))
                  for v in rows.values())


def segments(doc, start, end):
    """(page, clip rectangle) for each page between the two anchors."""
    def find(page_no, pattern, after=-1.0):
        hit = [l[0] for l in page_lines(doc[page_no - 1]) if l[0] > after and re.match(pattern + r"(\s|$)", l[2])]
        return hit[0] if hit else None

    top = find(*start)
    if top is None:
        raise ValueError(f"start anchor {start} not found")
    out = []
    for p in range(start[0], end[0] + 1):
        page, ls = doc[p - 1], page_lines(doc[p - 1])
        stop = find(p, end[1], top if p == start[0] else -1.0)
        y0 = top - 3 if p == start[0] else ls[0][0] - 3
        y1 = stop - 3 if stop is not None else ls[-1][1] + 3
        xs = [w for w in page.get_text("words")]
        if y1 - y0 > 12:
            out.append((page, fitz.Rect(min(w[0] for w in xs) - 8, y0, max(w[2] for w in xs) + 8, y1)))
        if stop is not None:
            return out
    raise ValueError(f"end anchor {end} not found")


def field_names(specs_dir):
    names = set()
    for f in glob.glob(os.path.join(specs_dir, "*.json")):
        with open(f, encoding="utf-8") as fh:
            names.update(json.load(fh)["fields"])
    return sorted(names)


def clause_key(c):
    c = c.split("-")[0].strip().lower().replace(" ", "")
    c = re.sub(r"\(([a-z0-9]+)\)", r".\1", c)
    return re.sub(r"\.{2,}", ".", c).strip(".")


def gold(rules_dir):
    """Reference per target: clause -> {'kind': class, 'fields': set}."""
    out = {}

    def add(target, c):
        g = out.setdefault(target, {}).setdefault(clause_key(c["id"]), {"kind": c["class"], "fields": set()})
        g["fields"].update(c["fields"])

    for f in sorted(glob.glob(os.path.join(rules_dir, "*.json"))):
        with open(f, encoding="utf-8") as fh:
            r = json.load(fh)
        if r["kind"] == "unr_vehicle_type":
            for reg in r["regulations"]:
                for c in reg["criteria"]:
                    add(reg["id"], c)
        elif r["kind"] == "id_type_variant":
            for c in r["criteria"]:
                if c["id"].startswith(("52.", "55.")):
                    add("PM33-" + c["id"][:2], c)
    return out


def parse_answer(text):
    """The JSON object in a model answer, with or without a code fence around it."""
    return json.loads(text[text.index("{"): text.rindex("}") + 1])["criteria"]


def score(target_id, extracted, ref, doc_norm):
    rows = [(clause_key(str(c["clause"])), c) for c in extracted]
    match = {g: [c for k, c in rows if k == g or k.startswith(g + ".")] for g in ref}
    found = [g for g in ref if match[g]]
    ok = [c for c in extracted if norm(c["quote"]) and norm(c["quote"]) in doc_norm]
    kinds = [g for g in found if ref[g]["kind"] in ("hard", "judgement")]
    mapped = [g for g in found if ref[g]["fields"]]
    return {"target": target_id, "gold": len(ref), "gold_found": len(found),
            "missed": [g for g in ref if g not in found],
            "extracted": len(extracted), "quotes_verbatim": len(ok),
            "quotes_not_found": [c["clause"] for c in extracted if c not in ok],
            "kind_checked": len(kinds), "kind_agree": sum(match[g][0].get("kind") == ref[g]["kind"] for g in kinds),
            "fields_checked": len(mapped),
            "fields_agree": sum(bool(ref[g]["fields"] & {f for c in match[g] for f in c.get("spec_fields", [])})
                                for g in mapped)}


def ask(messages, effort="low", timeout=420):
    body = json.dumps({"data": [json.dumps(messages), effort, MAX_TOKENS, 0.0]}).encode()
    req = urllib.request.Request(SPACE, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        event = json.load(r)["event_id"]
    kind = None
    with urllib.request.urlopen(f"{SPACE}/{event}", timeout=timeout) as r:
        for raw in r:
            line = raw.decode("utf-8").rstrip("\n")
            if line.startswith("event:"):
                kind = line[6:].strip()
            elif line.startswith("data:") and kind in ("complete", "error"):
                if kind == "error":
                    raise RuntimeError(line[5:].strip()[:300])
                answer = json.loads(json.loads(line[5:])[0])
                if answer["status"] != "success":
                    raise RuntimeError(answer.get("message", "unknown error")[:300])
                return answer["content"]
    raise RuntimeError("the demo closed the connection without an answer")


def main():
    ap = argparse.ArgumentParser()
    for name in ("sources", "rules", "specs", "out"):
        ap.add_argument("--" + name, required=True)
    ap.add_argument("--input", choices=["image", "text"], default="image", help="send page images (default) or the PDF text")
    ap.add_argument("--only", help="comma-separated target ids")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    out = os.path.join(a.out, a.input)
    os.makedirs(os.path.join(out, "sent"), exist_ok=True)

    fields, reference = field_names(a.specs), gold(a.rules)
    texts, jobs = {}, []
    for t in TARGETS:
        if a.only and t["id"] not in a.only.split(","):
            continue
        doc = fitz.open(glob.glob(os.path.join(a.sources, t["source"] + "_*", "*.pdf"))[0])
        if t["source"] not in texts:
            texts[t["source"]] = norm(" ".join(p.get_text() for p in doc))
        segs = segments(doc, t["start"], t["end"])
        prompt = (f"Regulation: {t.get('about', t['id'])}.\n{CLAUSE_HINT['ID' if t['id'].startswith('PM') else 'UN']}\n"
                  f"Spec fields you may use: {', '.join(fields)}\n{FORMAT}")
        requests = []
        for first in range(0, len(segs), PARTS):
            content, full = [], prompt
            for n, (page, rect) in enumerate(segs[first: first + PARTS], first + 1):
                if a.input == "image":
                    png = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=rect).tobytes("png")
                    with open(os.path.join(out, "sent", f"{t['id']}_{n}.png"), "wb") as fh:
                        fh.write(png)
                    url = "data:image/png;base64," + base64.b64encode(png).decode()
                    content.append({"type": "image_url", "image_url": {"url": url}})
            if a.input == "text":
                body = "\n".join(page.get_text(clip=rect) for page, rect in segs[first: first + PARTS])
                full += f"\n\n<regulation_text>\n{body}\n</regulation_text>"
            content.append({"type": "text", "text": full})
            with open(os.path.join(out, "sent", f"{t['id']}_request{len(requests) + 1}.txt"), "w", encoding="utf-8") as fh:
                fh.write(SYSTEM + "\n\n" + full)
            requests.append([{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}])
        jobs.append((t, requests))
        print(f"{t['id']}: {len(segs)} page part(s), {len(reference[t['id']])} reference clauses")
    if a.dry_run:
        return

    def run(job):
        t, requests = job
        t0, errors, criteria = time.time(), [], []
        for n, messages in enumerate(requests, 1):
            for _ in range(2):  # one retry, recorded, for a dropped call or an answer that is not JSON
                answer = ""
                try:
                    answer = ask(messages)
                    criteria += parse_answer(answer)
                    break
                except (RuntimeError, ValueError, KeyError, OSError) as e:
                    errors.append(f"request {n}: {type(e).__name__}: {e}"[:300])
                    with open(os.path.join(out, f"{t['id']}_bad_answer.txt"), "w", encoding="utf-8") as fh:
                        fh.write(answer)
            else:
                return {"target": t["id"], "error": errors[-1]}
        result = score(t["id"], criteria, reference[t["id"]], texts[t["source"]])
        record = {"target": t["id"], "model": MODEL, "input": a.input, "date": datetime.date.today().isoformat(),
                  "requests": len(requests), "seconds": round(time.time() - t0, 1), "failed_attempts": errors, "score": result, "criteria": criteria}
        with open(os.path.join(out, f"{t['id']}.json"), "w", encoding="utf-8") as fh:
            json.dump(record, fh, ensure_ascii=False, indent=1)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        return result

    with cf.ThreadPoolExecutor(WORKERS) as ex:
        results = list(ex.map(run, jobs))
    write_score(out, a.input)
    failed = [r for r in results if "error" in r]
    for r in failed:
        print(f"{r['target']}: {r['error']}")
    sys.exit(1 if failed else 0)


def write_score(out, mode):
    """Summary of every saved answer, so a partial run (--only) can be completed later."""
    recs = []
    for t in TARGETS:
        path = os.path.join(out, f"{t['id']}.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                recs.append(json.load(fh))
    s = [r["score"] for r in recs]
    total = lambda k: sum(x[k] for x in s)  # noqa: E731
    pct = lambda n, d: f"{n}/{d}" + (f" ({n / d:.0%})" if d else "")  # noqa: E731
    lines = [f"# AI extraction check ({mode} input)", "",
             f"Model {MODEL} (free public demo), run {min(r['date'] for r in recs)} to {max(r['date'] for r in recs)}; "
             f"{len(recs)}/{len(TARGETS)} targets answered.",
             f"- Reference clauses found: {pct(total('gold_found'), total('gold'))}",
             f"- Extracted quotes found word for word in the PDF: {pct(total('quotes_verbatim'), total('extracted'))}",
             f"- Same hard/judgement label as the reference (UN regulations): {pct(total('kind_agree'), total('kind_checked'))}",
             f"- At least one spec field in common with the reference: {pct(total('fields_agree'), total('fields_checked'))}",
             "", "| Target | Reference found | Missed | Extracted | Quotes verbatim | Quotes not found | Seconds |",
             "|---|---|---|---|---|---|---|"]
    for r, x in zip(recs, s):
        lines.append(f"| {x['target']} | {x['gold_found']}/{x['gold']} | {', '.join(x['missed']) or '-'} | {x['extracted']} | "
                     f"{x['quotes_verbatim']}/{x['extracted']} | {', '.join(map(str, x['quotes_not_found'])) or '-'} | {r['seconds']} |")
    with open(os.path.join(out, "score.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
