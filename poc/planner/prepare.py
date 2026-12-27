"""Prepare: fill the official type-test specification form from the planner's spec records.

usage:
  python -I prepare.py --std specs/veloz_hev_V.json --var specs/veloz_hev_Q_modellista.json --out out/forms

The form layout (forms/*.json) is transcribed from the official annexes. A cell is filled only
when the spec record holds the value, and every filled cell keeps its source. A row without data
is marked "belum ada data", never guessed. Where the form has one cell for all variants, a
difference between the two vehicles is flagged: that item is a main specification, so the
"variant" may be a new type (see the planner).
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hp.engine import has_electric_drive, same  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PS_TO_KW = 0.73549875  # metric horsepower, by definition 75 kgf·m/s
NA = "tidak berlaku"


def num(v, digits=0):
    """1496.0 -> '1.496', 66.9 -> '66,9' (Indonesian separators)."""
    return f"{v:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def cell(text, src, raw, label, note=None):
    return {"text": text, "src": src, "raw": raw, "label": label, "note": note}


def field(name, fmt=str):
    def get(spec):
        f = spec["fields"].get(name) or {}
        if f.get("value") is None:
            return None
        return cell(fmt(f["value"]), f["src"], f.get("raw_value"), f["label"], f.get("note"))
    return get


def raw(pattern, fmt=str, contains=None):
    """First line of the public spec record whose title matches `pattern` (and whose value has `contains`)."""
    def get(spec):
        for r in spec["raw"]:
            if re.search(pattern, r["title"], re.I) and (contains is None or re.search(contains, r["value"], re.I)):
                return cell(fmt(r["value"]), spec["source"]["id"], f"{r['title']}: {r['value']}", "V")
        return None
    return get


def not_applicable(reason, when=lambda spec: True):
    return lambda spec: cell(NA, spec["source"]["id"], None, "I", reason) if when(spec) else None


def first(*getters):
    def get(spec):
        for g in getters:
            c = g(spec)
            if c:
                return c
        return None
    return get


def power(spec):
    p, rpm = spec["fields"]["engine_power_ps"], spec["fields"]["engine_power_rpm"]
    if p["value"] is None or rpm["value"] is None:
        return None
    return cell(f"{num(p['value'] * PS_TO_KW, 1)} kW ({num(p['value'])} PS) / {num(rpm['value'])} rpm",
                p["src"], p["raw_value"], "H", "kW = PS x 0,7355")


def torque(spec):
    t = spec["fields"]["engine_torque_nm"]
    rpm = re.search(r"/\s*([\d.,]+(?:\s*-\s*[\d.,]+)?)\s*$", t.get("raw_value") or "")
    if t["value"] is None or not rpm:
        return None
    return cell(f"{num(t['value'])} Nm / {rpm.group(1).replace(',', '.')} rpm", t["src"], t["raw_value"], t["label"], t.get("note"))


def cylinders(spec):
    c = spec["fields"]["engine_construction"]
    if not c["value"] or not c["value"].get("cylinders"):
        return None
    layout = {"inline": "segaris"}.get(c["value"]["layout"], c["value"]["layout"])
    return cell(f"{c['value']['cylinders']}, {layout}", c["src"], c["raw_value"], "V")


def camshaft(spec):
    c = spec["fields"]["engine_construction"]
    return cell(c["value"]["camshaft"], c["src"], c["raw_value"], "V") if c["value"] and c["value"].get("camshaft") else None


def stabilizer(code):
    def get(spec):
        s = spec["fields"]["stabilizer"]
        return cell("Ada", s["src"], s["raw_value"], "V") if s["value"] and code in str(s["value"]) else None
    return get


passenger = lambda s: s["fields"]["category"]["value"] == "M1"  # noqa: E731
is_cvt = lambda s: s["fields"]["transmission_label"]["value"] == "CVT"  # noqa: E731
no_leaf = lambda name: lambda s: s["fields"][name]["value"] in ("MacPherson Strut", "Torsion Beam", "Torsion-Beam", "Double Wishbone")  # noqa: E731
two_axles = not_applicable("mobil penumpang dengan dua sumbu (data hanya punya jejak depan dan belakang)", passenger)

FILL = {
    "id.1": lambda s: cell("Toyota", s["source"]["id"], None, "I", "merek dari situs resmi Toyota Indonesia"),
    "id.3": lambda s: cell("Mobil penumpang (kategori M1)", s["source"]["id"], None, "I", s["fields"]["category"]["note"]) if passenger(s) else None,
    "id.4": lambda s: cell(s["title"], s["source"]["id"], s["source"]["record"], "V"),
    "frame": field("frame_type"),
    "eng.3": camshaft,
    "eng.4": raw(r"Drive System|Sistem Penggerak", lambda v: "FF", contains=r"\bFF\b"),
    "eng.6": cylinders,
    "eng.7": raw(r"Bore x Stroke|Diameter x Langkah", lambda v: v.replace(".", ",")),
    "eng.8": power,
    "eng.9": torque,
    "eng.11": field("displacement_cc", num),
    "fuel.1": raw(r"Fuel Type|Jenis Bahan Bakar", lambda v: {"Gasoline": "Bensin"}.get(v, v)),
    "fuel.2": raw(r"Bahan Bakar|Fuel", lambda v: "Injeksi (EFI)", contains=r"Electronic Fuel Injection"),
    "fuel.3": raw(r"Kapasitas Tangki"),
    "dim.1": field("length_mm", num), "dim.2": field("width_mm", num), "dim.3": field("height_mm", num),
    "dim.4": field("wheelbase_mm", num), "dim.5a": field("tread_front_mm", num), "dim.5b": field("tread_rear_mm", num),
    "dim.8": field("ground_clearance_mm", num),
    "dim.9": not_applicable("mobil penumpang tanpa bak muatan atau tangki angkut", passenger),
    "axle.cfg": field("axle_config"),
    "tyre.1": field("tyre_size"), "tyre.2": field("tyre_size"), "tyre.3": two_axles, "tyre.4": two_axles,
    "mass.1c": two_axles, "mass.1d": two_axles, "mass.1t": field("curb_mass_kg", num),
    "mass.2c": two_axles, "mass.2d": two_axles, "mass.3": field("gvw_kg", num),
    "mass.4": not_applicable("bukan kendaraan penarik", passenger),
    "trans.1": field("transmission_label"),
    "trans.2": field("transmission_operation", str.capitalize),
    "trans.3": field("power_transfer"),
    **{f"gear.{n}": not_applicable("CVT tidak memakai gigi bertingkat", is_cvt) for n in range(1, 8)},
    "gear.f": field("final_drive_ratio"),
    "brake.1a": field("brake_control"),
    "brake.1b": raw(r"Rem Depan|Front Brake"), "brake.1c": raw(r"Rem Belakang|Rear Brake"),
    "brake.3a": raw(r"Rem Parkir|Parking Brake"),
    "susp.f1": field("suspension_front"), "susp.r1": field("suspension_rear"),
    "susp.f3": not_applicable("suspensi tanpa pegas daun", no_leaf("suspension_front")),
    "susp.r3": not_applicable("suspensi tanpa pegas daun", no_leaf("suspension_rear")),
    "susp.f5": stabilizer("Fr"), "susp.r5": stabilizer("Rr"),
    "steer.1": field("steering_system"),
    "steer.2": field("steering_side", lambda v: {"RHD": "Kanan", "LHD": "Kiri"}.get(v, v)),
    "wiper.1": field("wiper_layout"), "speedo.1": field("speedometer_type"), "horn.1": field("horn"),
    "vmax": field("max_design_speed_kmh", num),
    "bat.1.9": lambda s: cell("M1", s["source"]["id"], None, "I", s["fields"]["category"]["note"]) if passenger(s) else None,
}


def fill(form, specs):
    """Rows with one result per vehicle. status: filled, missing, na or conflict (one-cell row, vehicles differ)."""
    out = []
    for sec in form["sections"]:
        for row in sec["rows"]:
            get = FILL.get(row["id"], lambda s: None)
            got = [get(s) for s in specs]
            cells = got if row.get("cols") == 3 else got[:1]
            status = ["missing" if c is None else "na" if c["text"] == NA else "filled" for c in cells]
            others = [c for c in got[1:] if c and cells[0] and not same(c["text"], cells[0]["text"])]
            if row.get("cols") != 3 and others:
                status = ["conflict"]
            out.append({"section": sec["title"], **row, "cells": cells, "status": status,
                        "differs": [c["text"] for c in others] if status == ["conflict"] else []})
    return out


def variant_rows(std, var):
    """Every line that differs between the two public records, for 'PENJELASAN BILA MEMILIKI VARIAN'."""
    dots = lambda v: v.replace(",", ".") if re.fullmatch(r"\d{1,3}(,\d{3})+", v) else v  # noqa: E731  4,475 -> 4.475
    a, b = ({r["title"]: r["value"] for r in s["raw"]} for s in (std, var))
    return [(k, dots(a[k]), dots(b[k])) for k in a if k in b and not same(a[k], b[k])]


def counts(rows):
    st = [s for r in rows for s in r["status"]]
    need = [s for s in st if s != "na"]
    return {"cells": len(st), "not_applicable": st.count("na"), "needed": len(need),
            "filled": need.count("filled"), "missing": need.count("missing"), "conflict": need.count("conflict")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--std", required=True, help="spec record for the STANDAR column")
    ap.add_argument("--var", help="spec record for the VARIAN 1 column")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    specs = []
    for p in filter(None, (a.std, a.var)):
        with open(p, encoding="utf-8") as fh:
            specs.append(json.load(fh))
    names = ["pm33_lampiran1_c3"] + (["pm44_lampiran1"] if has_electric_drive(specs[0]) else [])
    filled = []
    for n in names:
        with open(os.path.join(HERE, "forms", n + ".json"), encoding="utf-8") as fh:
            form = json.load(fh)
        filled.append((form, fill(form, specs)))
    diffs = variant_rows(*specs) if len(specs) == 2 else []

    from hp.form_docx import write_docx
    os.makedirs(a.out, exist_ok=True)
    stem = "form_" + "__".join(s["id"] for s in specs)
    write_docx(os.path.join(a.out, stem + ".docx"), specs, filled, diffs)
    summary = {"vehicles": [s["title"] for s in specs], "hypothetical": any(s["hypothetical"] for s in specs),
               "forms": {f["id"]: counts(r) for f, r in filled}, "variant_rows": len(diffs),
               "rows": {f["id"]: r for f, r in filled}}
    with open(os.path.join(a.out, stem + ".json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)
    for k, v in summary["forms"].items():
        print(k, v)
    print("variant table rows:", diffs)


if __name__ == "__main__":
    main()
