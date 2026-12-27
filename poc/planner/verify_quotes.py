"""Check that every quote in the rule files appears in the archived source PDF.

usage: python -I verify_quotes.py <rules_dir> <sources_dir>

Converts each source PDF in memory with markitdown (local, no files written),
normalises whitespace, table pipes, page headers, quote marks and footnote
markers the same way for both sides, then looks for each quote. Exit code 1 if
any quote is missing, so a rule cannot cite text the regulation does not have.
"""
import glob
import json
import os
import re
import sys

from markitdown import MarkItDown

def norm(t):
    t = t.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'").replace("\u2018", "'")
    t = re.sub(r"\|\s*-{2,}\s*", " ", t).replace("|", " ")
    t = re.sub(r"www\.peraturan\.go\.id\s+\d{4},\s*No\.\s*\d+\s+-\d+-", " ", t)
    t = re.sub(r"(?<=[A-Za-z])\d(?=[,.;\s])", "", t)  # footnote markers such as 'REESS2,'
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def source_text(sources_dir, sid, cache, md):
    if sid not in cache:
        parts = []
        for pdf in sorted(glob.glob(os.path.join(sources_dir, f"{sid}_*", "*.pdf"))):
            parts.append(md.convert(pdf).text_content)
        cache[sid] = norm(" ".join(parts))
    return cache[sid]


def quotes(rule):
    for c in rule.get("criteria", []):
        yield rule.get("sources", []), c["id"], c.get("quote")
        if c.get("tolerance_quote"):
            yield rule.get("sources", []), c["id"] + " (tolerance)", c["tolerance_quote"]
        if c.get("support_quote"):
            yield rule.get("sources", []), c["id"] + " (support)", c["support_quote"]
    for k, v in (rule.get("consequence") or {}).items():
        yield [v["source"]], "consequence " + k, v["quote"]
    if rule.get("unclassified_watch"):
        w = rule["unclassified_watch"]
        yield [w["source"]], "unclassified_watch", w["quote"]
    for q in (rule.get("scope") or {}).get("quotes", []):
        yield [q["source"]], "scope " + q["clause"], q["quote"]
    for t in rule.get("tests", []):
        yield [t["source"]], "test " + t["id"], t["quote"]
    for r in rule.get("repealed", []):
        yield [r["source"]], "repealed " + r["law"] + " " + r["clause"], r["quote"]
    for reg in rule.get("regulations", []):
        for c in reg["criteria"]:
            yield [reg["source"]], reg["id"] + " " + c["id"], c["quote"]
        if reg.get("extension"):
            yield [reg["source"]], reg["id"] + " extension", reg["extension"]["quote"]


def main(rules_dir, sources_dir):
    md, cache = MarkItDown(), {}
    total, missing = 0, []
    for path in sorted(glob.glob(os.path.join(rules_dir, "*.json"))):
        with open(path, encoding="utf-8") as f:
            rule = json.load(f)
        for srcs, cid, q in quotes(rule):
            if not q:
                continue
            total += 1
            nq = norm(q)
            if not any(nq in source_text(sources_dir, s, cache, md) for s in srcs):
                missing.append((os.path.basename(path), cid, srcs, q[:90]))
    print(f"quotes checked: {total}; found verbatim: {total - len(missing)}; missing: {len(missing)}")
    for m in missing:
        print("  MISSING", m)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
