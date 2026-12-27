"""Estimate of the manual work HomoloGuard replaces, from counted inputs and published rates.

usage: python -I impact_estimate.py --sources ../../sources --out out/impact

This is a calculation, not a measurement. Protocol A (protocol_a/) measures the real minutes.
Rates:
  reading  238 words per minute, adult silent reading, non-fiction (Brysbaert 2019, sources/METH01)
  typing   Keystroke-Level Model times for an average non-secretarial typist (Kieras, sources/METH02)
  errors   2.8% of manually entered fields wrong (Hong et al., BMJ Open 2013, sources/METH03;
           clinical records, used here as a stand-in because no homologation figure is public)
The Keystroke-Level Model assumes an expert who makes no mistakes and never searches for a value,
so both sides are lower bounds. The side with the tool still counts the human work: reading the
whole planner report, checking every cell the tool filled and typing every cell it could not fill.
"""
import argparse
import glob
import json
import os
import re
import sys

import fitz
import html

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from extract_rules import TARGETS, segments  # noqa: E402
from prepare import fill  # noqa: E402

DOCS = ["REG02", "REG03", "REG15", "REG18", "REG19", "UNR010", "UNR013H", "UNR051", "UNR083", "UNR094", "UNR100", "UNR101"]
WPM = 238
K, P, BB, H, M = 0.28, 1.1, 0.2, 0.4, 1.2  # seconds
ERROR_RATE = 0.028
LOOK_UP = P + BB + M          # go to a value in a spec sheet and read it
ENTER = H + P + BB + H        # click the target cell and return to the keyboard


def words(text):
    return len(re.findall(r"[A-Za-zÀ-ÿ]{2,}", text))


def report_words(scenario, report):
    """Words a reviewer reads in the planner report for one scenario, quoted clauses included."""
    with open(report, encoding="utf-8") as fh:
        page = fh.read()
    section = re.search(rf"<h2 id='{re.escape(scenario)}'>.*?(?=<h2 id=|</main>)", page, re.S)
    if section is None:
        raise ValueError(f"Missing scenario {scenario} in planner report {report}")
    return words(html.unescape(re.sub(r"<[^>]+>", " ", section.group())))


def load(*parts):
    with open(os.path.join(HERE, *parts), encoding="utf-8") as fh:
        return json.load(fh)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", default=os.path.join(HERE, "..", "..", "submission", "HomoloGuard_demo.html"),
                    help="HTML containing S1; defaults to the public, non-blind demo")
    a = ap.parse_args()
    doc = lambda sid: fitz.open(glob.glob(os.path.join(a.sources, sid + "_*", "*.pdf"))[0])  # noqa: E731

    pages = sum(len(doc(s)) for s in DOCS)
    full = sum(words(p.get_text()) for s in DOCS for p in doc(s))
    segs = [s for t in TARGETS for s in segments(doc(t["source"]), t["start"], t["end"])]
    key = sum(words(p.get_text(clip=r)) for p, r in segs)

    crit = []
    for f in glob.glob(os.path.join(HERE, "rules", "*.json")):
        r = load("rules", os.path.basename(f))
        crit += r.get("criteria", []) + [c for reg in r.get("regulations", []) for c in reg["criteria"]]
    compare = sum(words(c["quote"]) / WPM * 60 + len(c["fields"]) * (2 * LOOK_UP + M) + ENTER + 2 * K for c in crit)

    specs = [load("specs", n + ".json") for n in ("veloz_hev_V", "veloz_hev_Q_modellista")]
    cells = [c for n in ("pm33_lampiran1_c3", "pm44_lampiran1") for r in fill(load("forms", n + ".json"), specs)
             for c, s in zip(r["cells"], r["status"]) if s != "na"]
    filled = [c["text"] for c in cells if c]
    mean_chars = sum(map(len, filled)) / len(filled)
    typing = len(cells) * (M + LOOK_UP + ENTER + M + mean_chars * K)

    check = M + 2 * LOOK_UP       # read the filled cell, read the source value, decide
    empty = len(cells) - len(filled)
    rep = report_words("S1", a.report)
    manual = key / WPM * 60 + compare + typing
    tool = rep / WPM * 60 + len(filled) * check + empty * (typing / len(cells))
    best = rep / WPM * 60 + len(cells) * check

    out = {"regulation_pages": pages, "regulation_words": full, "read_all_hours": round(full / WPM / 60, 1),
           "definition_page_parts": len(segs), "definition_words": key, "read_definitions_min": round(key / WPM, 1),
           "criteria": len(crit), "compare_criteria_min": round(compare / 60, 1),
           "form_cells": len(cells), "form_cells_filled_from_public_data": len(filled), "mean_characters": round(mean_chars, 1),
           "type_form_min": round(typing / 60, 1), "expected_wrong_cells": round(len(cells) * ERROR_RATE, 1),
           "manual_total_min": round(manual / 60, 1), "report_words_S1": rep, "read_report_min": round(rep / WPM, 1),
           "with_tool_public_data_min": round(tool / 60, 1), "saved_public_data_pct": round(100 * (1 - tool / manual)),
           "with_tool_all_cells_known_min": round(best / 60, 1), "saved_all_cells_known_pct": round(100 * (1 - best / manual))}
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "impact.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    for k, v in out.items():
        print(f"{k:38} {v}")


if __name__ == "__main__":
    main()
