"""Run the change-impact planner on every scenario and write JSON, Markdown and HTML.

usage: python -I run_planner.py --specs specs --rules rules --scenarios scenarios.json
                                --out out [--sources ../../sources]
"""
import argparse
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hp.engine import plan  # noqa: E402
from hp.report import render_html, render_md  # noqa: E402


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def page_counts(sources_dir, ids):
    """Pages a reader would face in the regulation PDFs the rules quote."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return {}
    out = {}
    for sid in sorted(ids):
        for pdf in glob.glob(os.path.join(sources_dir, f"{sid}_*", "*.pdf")):
            try:
                out[sid] = out.get(sid, 0) + len(PdfReader(pdf).pages)
            except Exception as e:  # malformed file: report, do not guess
                out[sid] = f"error: {e.__class__.__name__}"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--specs", required=True)
    ap.add_argument("--rules", required=True)
    ap.add_argument("--scenarios", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sources")
    a = ap.parse_args()

    specs = {os.path.splitext(f)[0]: load_json(os.path.join(a.specs, f))
             for f in os.listdir(a.specs) if f.endswith(".json")}
    rules = [load_json(p) for p in sorted(glob.glob(os.path.join(a.rules, "*.json")))]
    scenarios = load_json(a.scenarios)
    os.makedirs(a.out, exist_ok=True)

    plans = []
    t0 = time.perf_counter()
    for sc in scenarios:
        p = plan(specs[sc["ref"]], specs[sc["cand"]], rules)
        p["scenario"] = sc
        plans.append(p)
        with open(os.path.join(a.out, f"plan_{sc['id']}.json"), "w", encoding="utf-8") as f:
            json.dump(p, f, ensure_ascii=False, indent=1)
    elapsed = time.perf_counter() - t0

    src_ids = set()
    n_clauses = 0
    for r in rules:
        src_ids.update(r.get("sources", []))
        n_clauses += len(r.get("criteria", [])) + len(r.get("tests", []))
        for reg in r.get("regulations", []):
            src_ids.add(reg["source"])
            n_clauses += len(reg["criteria"])
    pages = page_counts(a.sources, src_ids) if a.sources else {}
    meta = {"generated": time.strftime("%Y-%m-%d %H:%M"), "n_scenarios": len(plans),
            "n_criteria": n_clauses, "pages": pages, "runtime_s": round(elapsed, 3)}
    with open(os.path.join(a.out, "report.html"), "w", encoding="utf-8") as f:
        f.write(render_html(plans, meta))
    with open(os.path.join(a.out, "summary.md"), "w", encoding="utf-8") as f:
        f.write(render_md(plans, meta))
    with open(os.path.join(a.out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    print(json.dumps(meta, indent=1))
    for p in plans:
        print(p["scenario"]["id"], " | ".join(f"{r['id']}={r['status']}" for r in p["results"]))


if __name__ == "__main__":
    main()
