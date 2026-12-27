import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from docx import Document  # noqa: E402
from hp.form_docx import write_docx  # noqa: E402
from prepare import FILL, counts, fill, variant_rows  # noqa: E402


def load(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return json.load(f)


FORM, BATTERY = load("forms", "pm33_lampiran1_c3.json"), load("forms", "pm44_lampiran1.json")
V, Q, AVANZA = (load("specs", n + ".json") for n in ("veloz_hev_V", "veloz_hev_Q_modellista", "avanza_15G_CVT"))


def by_id(rows):
    return {r["id"]: r for r in rows}


def test_every_mapping_points_to_a_form_row():
    ids = {r["id"] for f in (FORM, BATTERY) for s in f["sections"] for r in s["rows"]}
    assert set(FILL) <= ids


def test_known_values_and_unit_conversion():
    r = by_id(fill(FORM, [V, Q]))
    assert [c["text"] for c in r["dim.1"]["cells"]] == ["4.475", "4.512"]
    assert r["eng.8"]["cells"][0]["text"] == "66,9 kW (91 PS) / 5.500 rpm"  # 91 x 0.73549875 = 66.93
    assert r["eng.8"]["cells"][0]["label"] == "H"


def test_no_value_without_a_source_and_no_guess():
    rows = fill(FORM, [V, Q])
    for r in rows:
        for c, s in zip(r["cells"], r["status"]):
            assert (c is None) == (s == "missing")
            if s == "filled":
                assert c["src"] and (c["raw"] or c["note"])
    assert by_id(rows)["mass.1t"]["status"] == ["missing", "missing"]  # curb mass is not in the public record


def test_counts_add_up():
    c = counts(fill(FORM, [V, Q]))
    assert c["needed"] + c["not_applicable"] == c["cells"]
    assert c["filled"] + c["missing"] + c["conflict"] == c["needed"]


def test_same_vehicle_gives_no_variant_rows():
    assert variant_rows(V, V) == []
    assert ("Overall Panjang / Length (mm)", "4.475", "4.512") in variant_rows(V, Q)


def test_a_main_spec_difference_is_flagged_not_merged():
    r = by_id(fill(FORM, [AVANZA, V]))
    assert r["eng.8"]["status"] == ["conflict"] and r["brake.1c"]["status"] == ["conflict"]
    assert not any(x["status"] == ["conflict"] for x in fill(FORM, [V, Q]))


def test_word_file_shows_the_same_values(tmp_path):
    rows = fill(FORM, [V, Q])
    path = tmp_path / "form.docx"
    write_docx(str(path), [V, Q], [(FORM, rows)], variant_rows(V, Q))
    table = Document(str(path)).tables[0]
    text = {tuple(dict.fromkeys(c.text for c in row.cells)) for row in table.rows}
    assert ("1", "Panjang Total [mm]", "4.475", "4.512", "") in text
    assert ("3", "JBB / GVW", "belum ada data") in text
