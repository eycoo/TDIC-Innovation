"""No rule or form may cite an article that a later regulation deleted or moved."""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


REPEALED = load(os.path.join(ROOT, "law", "amendments.json"))["repealed"]


def clauses(node):
    """Every clause text in a rule or form file."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("clause", "law") and isinstance(v, str):
                yield v
            else:
                yield from clauses(v)
    elif isinstance(node, list):
        for v in node:
            yield from clauses(v)


def cites(text, law, dead):
    """True if text cites the deleted article. 'Pasal 19' matches 'Pasal 19 ayat (2)' but not 'Pasal 190'."""
    if law.split("/")[0] not in text:
        return False
    return re.search(re.escape(dead.split(" (Data")[0]) + r"(?![\dA-Z])", text) is not None


def test_the_check_itself():
    assert cites("PM 44/2020 Pasal 19 ayat (2)", "PM 44/2020", "Pasal 19")
    assert not cites("PM 44/2020 Pasal 190", "PM 44/2020", "Pasal 19")
    assert not cites("PM 33/2018 Pasal 19", "PM 44/2020", "Pasal 19")
    assert cites("PM 44/2020 Lampiran II", "PM 44/2020", "Lampiran II (Data Karakteristik Esensial dari Akumulator)")


def test_no_dead_article_is_cited():
    files = glob.glob(os.path.join(ROOT, "rules", "*.json")) + glob.glob(os.path.join(ROOT, "forms", "*.json"))
    assert len(files) >= 5
    found = [(os.path.basename(f), c, r["by"]) for f in files for c in clauses(load(f)) for r in REPEALED if cites(c, r["law"], r["clause"])]
    assert found == []
