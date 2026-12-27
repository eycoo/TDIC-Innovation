import copy
import hashlib
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from hp.engine import check, plan, same  # noqa: E402
from hp.specs import _num, airbag_positions, normalise, quality_notes, tyre_diameter_mm  # noqa: E402
from verify_quotes import norm, quotes  # noqa: E402


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


SPECS = {os.path.splitext(os.path.basename(p))[0]: load(p) for p in glob.glob(os.path.join(ROOT, "specs", "*.json"))}
RULES = [load(p) for p in sorted(glob.glob(os.path.join(ROOT, "rules", "*.json")))]


def result(p, rid):
    return next(r for r in p["results"] if r["id"] == rid)


def test_tyre_diameter():
    assert tyre_diameter_mm("195/60 R16 Alloy") == 640.4
    assert tyre_diameter_mm("205/50 R17") == 636.8


def test_text_comparison_ignores_spacing_and_hyphens():
    assert same("Torsion-Beam", "Torsion Beam")
    assert not same("Drum", "Disc")


def test_control_scenario_finds_no_difference():
    p = plan(SPECS["veloz_hev_V"], SPECS["veloz_hev_V"], RULES)
    assert p["differences"] == []
    for r in p["results"]:
        for it in r.get("items", []):
            assert it["status"] not in ("DIFF", "SUPPORT_DIFF"), (r["id"], it["id"])
        assert r["status"] not in ("NEW_TYPE", "TYPE_CHANGE", "NEW_APPROVAL", "NEW_TESTS")


def test_avanza_vs_veloz_hybrid_is_a_new_indonesian_type():
    p = plan(SPECS["avanza_15G_CVT"], SPECS["veloz_hev_V"], RULES)
    r = result(p, "ID-PM33")
    assert r["status"] == "NEW_TYPE"
    diff_ids = {i["id"] for i in r["items"] if i["status"] == "DIFF"}
    assert {"52.7.b.3", "52.7.b.6", "52.7.b.7", "52.7.e.1", "52.7.e.3"} <= diff_ids
    assert "52.7.d" not in diff_ids  # 'Torsion-Beam' vs 'Torsion Beam' is the same suspension
    tread = next(i for i in r["items"] if i["id"] == "52.7.g")
    assert tread["status"] == "SUPPORT_DIFF"  # M1 tread change with a tyre change: Pasal 55(3)(i)
    assert result(p, "R100")["status"] == "NEW_APPROVAL"
    assert result(p, "ID-PM44")["status"] == "NEW_TESTS"


def _power_spec(ps):
    s = copy.deepcopy(SPECS["avanza_15G_CVT"])
    s["fields"]["engine_power_ps"]["value"] = ps
    return s


def test_power_tolerance_bounds_are_minus5_plus10():
    crit = next(c for r in RULES if r["id"] == "ID-PM33" for c in r["criteria"] if c["id"] == "52.7.b.6")
    ref = _power_spec(100.0)
    assert check(ref, _power_spec(95.0), crit)["status"] == "SAME"
    assert check(ref, _power_spec(94.9), crit)["status"] == "DIFF"
    assert check(ref, _power_spec(110.0), crit)["status"] == "SAME"
    assert check(ref, _power_spec(110.1), crit)["status"] == "DIFF"


def test_engine_size_change_is_new_type():
    p = plan(SPECS["avanza_15G_CVT"], SPECS["avanza_13E_CVT"], RULES)
    r = result(p, "ID-PM33")
    assert r["status"] == "NEW_TYPE"
    power = next(i for i in r["items"] if i["id"] == "52.7.b.6")
    assert power["fields"][0]["deviation_pct"] == -7.55


def test_hypothetical_is_flagged_and_lhd_gap_is_reported():
    p = plan(SPECS["avanza_15G_CVT"], SPECS["HYP_avanza_hybrid_concept"], RULES)
    assert p["cand"]["hypothetical"] is True
    q = plan(SPECS["veloz_hev_V"], SPECS["HYP_veloz_hev_V_LHD"], RULES)
    assert [g["field"] for g in q["coverage_gaps"]] == ["steering_side"]


def test_every_rule_entry_has_a_quote_and_a_source():
    n = 0
    for rule in RULES:
        for srcs, cid, q in quotes(rule):
            n += 1
            assert q and q.strip(), cid
            assert srcs and all(srcs), cid
    assert n >= 70


def test_quote_normaliser_does_not_invent_matches():
    text = norm("2.6.7. The locations of the REESS2, in so far as they have a negative effect")
    assert norm("The locations of the REESS, in so far as") in text
    assert norm("The locations of the battery, in so far as") not in text


# --- parsing of the record formats seen in TOY12-TOY17 (raw strings copied from the records) ---

def test_number_formats():
    assert _num("4,755") == 4755.0      # comma thousands (Innova Zenix)
    assert _num("4.310") == 4310.0      # dot thousands (Yaris Cross)
    assert _num("1.496") == 1496.0
    assert _num("12.34") == 12.34       # decimal point (Veloz kgm in brackets)
    assert _num("20,9") == 20.9         # decimal comma (Innova Zenix kgm)
    assert _num("1.5") == 1.5


def _rec(engines, chassis=(), dims=()):
    return {"engines": [{"title": t, "value": v} for t, v in engines],
            "chassis": [{"title": t, "value": v} for t, v in chassis],
            "dimensions": [{"title": t, "value": v} for t, v in dims]}


def test_hybrid_power_cell_with_system_and_engine_tags():
    rec = _rec([("Daya Maksimal / Max. Output Engine (ps/rpm)", "186 (System), 152 / 6,000 (Engine)"),
                ("Daya Maksimal Elektrik Motor / Max. Output Electric Motor (ps)", "113 (Motor)"),
                ("Torsi Maksimal Mesin / Max. Torque (kgm/rpm)", "19,1 / 4,400 - 5,200 (Engine)"),
                ("Torsi Maksimal Electric Motor / Max. Torque (kgm)", "21 (Motor)")])
    f = normalise(rec, "TEST")
    assert f["engine_power_ps"]["value"] == 152.0 and f["engine_power_rpm"]["value"] == 6000.0
    assert f["system_power_ps"]["value"] == 186.0
    assert f["motor_power_ps"]["value"] == 113.0
    assert f["engine_torque_nm"]["value"] == round(19.1 * 9.80665, 1)
    assert f["motor_torque_nm"]["value"] == round(21 * 9.80665, 1)
    assert f["powertrain"]["value"].startswith("HEV")


def test_dash_means_not_stated_and_motor_values_never_become_engine_torque():
    rec = _rec([("Max Power (ps/rpm)", "106 / 6000"), ("Max Power (ps)", "-"),
                ("Torsi Maksimal / Max. Torque (Nm/rpm)", "141 (Motor)"),
                ("Tipe Mesin", "2NR-VE 4 Cylinders, Inline 16-Valves DOHC with Dual-VVT-i")],
               chassis=[("Sistem Penggerak Roda", "2 WD - Front Wheel Drive"),
                        ("Rem Parkir", "Electric Parking Brake (EPB) + Auto Hold"),
                        ("Ukuran Ban", "215 / 60 R17 (Two-tone)")])
    f = normalise(rec, "TEST")
    assert f["engine_power_ps"]["value"] == 106.0
    assert f["engine_torque_nm"]["value"] is None
    assert f["engine_model"]["value"] == "2NR-VE" and f["engine_model"]["label"] == "H"
    assert f["drive"]["value"] == "FWD"
    assert f["parking_brake_operation"]["value"] == "tombol"
    assert f["tyre_size"]["value"] == "215/60 R17"
    assert f["tyre_diameter_mm"]["value"] == 689.8


def test_misplaced_values_are_flagged_not_used():
    rec = _rec([("Combined Power (ps)", "121 / 4000 - 4800 (Engine)"), ("Max Power (ps)", "80 (Motor)"),
                ("Torsi Maksimal / Max. Torque (kgm)", "111"),
                ("Torsi Maksimal / Max. Torque (Nm/rpm)", "141 (Motor)")])
    notes = quality_notes(rec)
    assert any("Combined Power" in n for n in notes)
    assert any("no tag says" in n for n in notes)
    f = normalise(rec, "TEST")
    assert f["system_power_ps"]["value"] is None
    assert f["engine_torque_nm"]["value"] is None


# --- end-to-end results: a change to the engine or the rules must show up here ---

GOLDEN = {  # scenario: (ref, cand, {result id: status})
    "S0": ("veloz_hev_V", "veloz_hev_V", dict(zip(
        ["ID-PM33", "ID-PM44", "R100", "R94", "R51", "R83", "R101", "R10", "R13H"],
        ["UNKNOWN", "EXPERT_REVIEW", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN"]))),
    "S1": ("avanza_15G_CVT", "veloz_hev_V", dict(zip(
        ["ID-PM33", "ID-PM44", "R100", "R94", "R51", "R83", "R101", "R10", "R13H"],
        ["NEW_TYPE", "NEW_TESTS", "NEW_APPROVAL", "EXPERT_REVIEW", "TYPE_CHANGE", "TYPE_CHANGE", "TYPE_CHANGE",
         "EXPERT_REVIEW", "TYPE_CHANGE"]))),
    "S2": ("avanza_15G_CVT", "avanza_15G_MT", dict(zip(
        ["ID-PM33", "ID-PM44", "R100", "R94", "R51", "R83", "R101", "R10", "R13H"],
        ["NEW_TYPE", "NOT_APPLICABLE", "NOT_APPLICABLE", "UNKNOWN", "UNKNOWN", "TYPE_CHANGE", "TYPE_CHANGE",
         "UNKNOWN", "TYPE_CHANGE"]))),
    "S3": ("avanza_15G_CVT", "avanza_13E_CVT", dict(zip(
        ["ID-PM33", "ID-PM44", "R100", "R94", "R51", "R83", "R101", "R10", "R13H"],
        ["NEW_TYPE", "NOT_APPLICABLE", "NOT_APPLICABLE", "UNKNOWN", "TYPE_CHANGE", "TYPE_CHANGE", "TYPE_CHANGE",
         "UNKNOWN", "TYPE_CHANGE"]))),
    "S4": ("veloz_hev_V", "veloz_hev_Q_modellista", dict(zip(
        ["ID-PM33", "ID-PM44", "R100", "R94", "R51", "R83", "R101", "R10", "R13H"],
        ["UNKNOWN", "EXPERT_REVIEW", "UNKNOWN", "EXPERT_REVIEW", "UNKNOWN", "UNKNOWN", "EXPERT_REVIEW",
         "UNKNOWN", "UNKNOWN"]))),
    "S5": ("avanza_15G_CVT", "HYP_avanza_hybrid_concept", dict(zip(
        ["ID-PM33", "ID-PM44", "R100", "R94", "R51", "R83", "R101", "R10", "R13H"],
        ["NEW_TYPE", "NEW_TESTS", "NEW_APPROVAL", "EXPERT_REVIEW", "TYPE_CHANGE", "TYPE_CHANGE", "TYPE_CHANGE",
         "EXPERT_REVIEW", "EXPERT_REVIEW"]))),
    "S6": ("veloz_hev_V", "HYP_veloz_hev_V_LHD", dict(zip(
        ["ID-PM33", "ID-PM44", "R100", "R94", "R51", "R83", "R101", "R10", "R13H"],
        ["UNKNOWN", "EXPERT_REVIEW", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN"]))),
}

# Check all nine outcomes without printing the Protocol A answer matrix.
BLIND = {
    "S7": ("innova_zenix_20G_CVT", "innova_zenix_hev_20G",
           "756ce63951f4df4ab6beefd52769b2fa370f99ae60e4fc5a9978d2f1e77eff0a"),
    "S8": ("innova_zenix_hev_20G", "innova_zenix_hev_20Q_modellista",
           "9cc6eab8584fe54cb11a46845359e8c993dbd42eee0b174c7730921a86bfbb1f"),
    "S9": ("yaris_cross_15G_CVT", "yaris_cross_hev_15G",
           "756ce63951f4df4ab6beefd52769b2fa370f99ae60e4fc5a9978d2f1e77eff0a"),
}


def test_golden_statuses_for_all_scenarios():
    for sid, (ref, cand, want) in {**GOLDEN, **BLIND}.items():
        got = {r["id"]: r["status"] for r in plan(SPECS[ref], SPECS[cand], RULES)["results"]}
        if sid in BLIND:
            assert hashlib.sha256(json.dumps(got, sort_keys=True).encode()).hexdigest() == want, sid
        else:
            assert got == want, sid


def test_real_hybrid_derivatives_trigger_the_same_core_items():
    for ref, cand in [("innova_zenix_20G_CVT", "innova_zenix_hev_20G"), ("yaris_cross_15G_CVT", "yaris_cross_hev_15G")]:
        r = result(plan(SPECS[ref], SPECS[cand], RULES), "ID-PM33")
        diff_ids = {i["id"] for i in r["items"] if i["status"] == "DIFF"}
        assert {"52.7.b.1", "52.7.b.3", "52.7.b.4-EV", "52.7.b.6"} <= diff_ids, ref
    assert SPECS["yaris_cross_hev_15G"]["fields"]["engine_torque_nm"]["value"] is None  # flagged cell, not used
    assert SPECS["yaris_cross_hev_15G"].get("data_quality")


def test_airbag_text_formats_compare_by_position():
    assert airbag_positions("D+P") == "driver+passenger"
    assert airbag_positions("2 Airbags (Driver + Passenger)") == "driver+passenger"
    assert airbag_positions("6 Airbags (Driver + Passenger + Side + Curtain)") == "curtain+driver+passenger+side"
    assert airbag_positions("Dual SRS Airbags") is None  # unknown words: keep the raw text, do not guess


def test_trim_step_flags_airbags_and_keeps_tread_at_variant_level():
    p = plan(SPECS["innova_zenix_hev_20G"], SPECS["innova_zenix_hev_20Q_modellista"], RULES)
    r94 = result(p, "R94")
    assert next(i for i in r94["items"] if i["id"] == "2.6.3")["status"] == "DIFF"
    pm33 = result(p, "ID-PM33")
    assert next(i for i in pm33["items"] if i["id"] == "52.7.g")["status"] == "SUPPORT_DIFF"
    assert next(i for i in pm33["items"] if i["id"] == "52.7.i.5")["status"] != "DIFF"  # tyre diameter within 10%
    titles = {x["title"] for x in p["unmapped"]}
    assert "Parking Sensor" in titles and "Parking Camera" in titles


def test_unmapped_differences_skip_items_the_fields_already_read():
    p = plan(SPECS["avanza_15G_CVT"], SPECS["avanza_13E_CVT"], RULES)
    titles = {x["title"] for x in p["unmapped"]}
    assert "Diameter x Langkah / Bore x Stroke (mm)" in titles
    assert not any("Kapasitas Mesin" in x or "Displacement" in x for x in titles)  # read by displacement_cc
    assert plan(SPECS["avanza_15G_CVT"], SPECS["HYP_avanza_hybrid_concept"], RULES)["unmapped"] is None
