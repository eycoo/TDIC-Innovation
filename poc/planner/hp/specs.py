"""Normalise Toyota-Astra public spec records into the planner's spec schema.

Every field carries provenance: the source ID (see sources/INDEX.md), the raw
label and raw value it came from, and a label:
  V = copied from the official record, H = computed from V fields,
  I = mapping or inference by us (shown in reports so an engineer can check it).
A field the record does not contain stays None and is reported as UNKNOWN.

The records do not share one format. Seen so far:
  - thousands separators: '4,755' and '4.310';
  - '-' for "not stated";
  - English-only labels ('Max Power (ps/rpm)') next to bilingual ones;
  - several values in one cell: '186 (System), 152 / 6,000 (Engine)';
  - torque in kgm or in Nm, stated in the label.
quality_notes() lists values that look misplaced. Nothing is corrected silently.
"""
import re

KGM_TO_NM = 9.80665
BLANK = {"", "-", "\u2013", "\u2014"}


def _val(v):
    """Stripped record value, or None when the record leaves it empty or '-'."""
    v = (v or "").strip()
    return None if v in BLANK else v


def _num(s):
    """'4,395' -> 4395.0 ; '4.310' -> 4310.0 ; '12.34' -> 12.34 ; '20,9' -> 20.9"""
    s = s.strip().replace(" ", "")
    if re.fullmatch(r"\d{1,3}(,\d{3})+", s):
        s = s.replace(",", "")
    elif re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+", s):
        s = s.replace(".", "")
    return float(s.replace(",", "."))


def _lead(v):
    """First number in a string, or None."""
    m = re.match(r"\s*([\d.,]+)", v or "")
    return _num(m.group(1)) if m else None


def field(value, src, raw_label=None, raw_value=None, label="V", note=None):
    return {"value": value, "src": src, "raw_label": raw_label,
            "raw_value": raw_value, "label": label, "note": note}


TYRE_RE = re.compile(r"(\d{3})\s*/\s*(\d{2})\s*R\s*(\d{2})")


def tyre_diameter_mm(size):
    """'195/60 R16 ...' -> overall diameter in mm (2*section height + rim)."""
    m = TYRE_RE.search(size or "")
    if not m:
        return None
    w, a, r = (int(x) for x in m.groups())
    return round(2 * w * a / 100 + r * 25.4, 1)


AIRBAG_TOKENS = {"d": "driver", "driver": "driver", "pengemudi": "driver",
                 "p": "passenger", "passenger": "passenger", "penumpang": "passenger",
                 "side": "side", "samping": "side", "curtain": "curtain", "tirai": "curtain",
                 "knee": "knee", "lutut": "knee"}


def airbag_positions(text):
    """'D+P' and '2 Airbags (Driver + Passenger)' -> 'driver+passenger'. None if a word is not recognised."""
    if not text:
        return None
    inner = re.search(r"\(([^)]*)\)", text)
    body = inner.group(1) if inner else text
    pos = set()
    for tok in re.split(r"[+,&/]|\band\b|\bdan\b", body):
        tok = re.sub(r"\bairbags?\b", "", tok, flags=re.I).strip().lower()
        if not tok:
            continue
        if tok not in AIRBAG_TOKENS:
            return None
        pos.add(AIRBAG_TOKENS[tok])
    return "+".join(sorted(pos)) or None


RAW_GROUPS = ("dimensions", "engines", "chassis", "safeties")


def raw_items(record):
    """Every item of the record groups that matter for homologation, as published."""
    out = []
    for g in RAW_GROUPS:
        for it in record.get(g) or []:
            t = (it.get("title") or "").strip()
            if t:
                out.append({"group": g, "title": t, "value": (it.get("value") or "").strip()})
    return out


def _find(items, *keys):
    """(title, stripped value) of the first item whose title contains every key."""
    for it in items or []:
        t = (it.get("title") or "").lower()
        if all(k.lower() in t for k in keys):
            return it.get("title"), (it.get("value") or "").strip()
    return None, None


def _tagged(items, tag, title_key):
    """(title, value) of the first item whose value carries a tag such as '(Motor)'."""
    for it in items or []:
        v = (it.get("value") or "").strip()
        if tag.lower() in v.lower() and title_key in (it.get("title") or "").lower():
            return it.get("title"), v
    return None, None


def normalise(record, src):
    """record = one element of the TAM product_specifications 'data' array."""
    dims, eng, ch = record.get("dimensions"), record.get("engines"), record.get("chassis")
    out = {}

    def put(name, value, raw_label, raw_value, label="V", note=None):
        out[name] = field(value, src, raw_label, raw_value, label, note)

    for name, keys in [("length_mm", ("length",)), ("width_mm", ("width",)),
                       ("height_mm", ("height",)), ("wheelbase_mm", ("wheelbase",)),
                       ("tread_front_mm", ("front", "tread")),
                       ("tread_rear_mm", ("rear", "tread")),
                       ("ground_clearance_mm", ("ground clearance",))]:
        t, v = _find(dims, *keys)
        put(name, _num(_val(v)) if _val(v) else None, t, v)

    # Engine code: its own row in most records; otherwise the start of the engine-type text.
    t, v = next(((it.get("title"), (it.get("value") or "").strip()) for it in eng or []
                 if (it.get("title") or "").strip().lower() == "mesin / engine"), (None, None))
    tt, tv = _find(eng, "tipe mesin")
    code = re.match(r"\s*([0-9A-Z]{2,}-[0-9A-Z]+)\b", tv or "")
    if _val(v):
        put("engine_model", _val(v), t, v)
    elif code:
        put("engine_model", code.group(1), tt, tv, "H", "engine code taken from the start of the engine-type text")
    else:
        put("engine_model", None, t, v)
    etype = _val(tv)
    if etype:
        cyl = re.search(r"(\d+)\s*Cylinders?", etype, re.I)
        valves = re.search(r"(\d+)[\s-]*valves?", etype, re.I)
        cons = {"cylinders": int(cyl.group(1)) if cyl else None,
                "layout": "inline" if re.search(r"in-?line", etype, re.I) else None,
                "valves": int(valves.group(1)) if valves else None,
                "camshaft": "DOHC" if "DOHC" in etype else None,
                "vvt": "dual VVT-i" if re.search(r"dual[\s-]*vvt", etype, re.I) else None}
        put("engine_construction", cons, tt, tv, "H", "parsed from the engine-type text")
    else:
        put("engine_construction", None, None, None)

    t, v = _find(eng, "displacement")
    put("displacement_cc", _num(_val(v)) if _val(v) else None, t, v)

    # Engine power. One record states '186 (System), 152 / 6,000 (Engine)' in one cell.
    t, v = _find(eng, "daya maksim", "engine")
    if not _val(v):
        t, v = _find(eng, "daya maksimum")
    if not _val(v):
        t, v = _find(eng, "max power", "rpm")
    power_cell = _val(v)
    if power_cell:
        p = (re.search(r"(\d[\d.,]*)\s*/\s*(\d[\d.,]*)[^()/]*\(Engine\)", power_cell, re.I)
             or re.match(r"\s*([\d.,]+)\s*/\s*([\d.,]+)", power_cell))
        put("engine_power_ps", _num(p.group(1)) if p else None, t, v)
        put("engine_power_rpm", _num(p.group(2)) if p else None, t, v)
    else:
        put("engine_power_ps", None, t, v)
        put("engine_power_rpm", None, t, v)
    power_label, power_raw = t, v

    # Engine torque, in Nm or kgm as the label says. A cell tagged '(Motor)' is the motor's.
    t, v = _find(eng, "torsi", "mesin")
    if not _val(v):
        t, v = _find(eng, "torsi maksimum")
    tq = _val(v)
    if tq and "(motor)" in tq.lower():
        tq = None
    if tq and "nm" in (t or "").lower():
        put("engine_torque_nm", _lead(tq), t, v)
    elif tq:  # kgm/rpm
        kgm = _lead(tq)
        put("engine_torque_nm", round(kgm * KGM_TO_NM, 1) if kgm is not None else None, t, v, "H",
            "converted from kgm (1 kgm = 9.80665 Nm)")
    else:
        put("engine_torque_nm", None, t, v)

    # Electric motor.
    t, v = _find(eng, "electric motor", "daya")
    if t is None:
        t, v = _find(eng, "max power (ps)")
    put("motor_power_ps", _lead(_val(v)) if _val(v) else None, t, v)

    t, v = _find(eng, "torsi", "electric motor")
    if t is None:
        t, v = _tagged(eng, "(motor)", "torque")
    mt = _lead(_val(v)) if _val(v) else None
    if mt is not None and "kgm" in (t or "").lower() and "nm" not in (t or "").lower():
        put("motor_torque_nm", round(mt * KGM_TO_NM, 1), t, v, "H", "converted from kgm (1 kgm = 9.80665 Nm)")
    else:
        put("motor_torque_nm", mt, t, v)

    t, v = _find(eng, "sistem daya")
    sysm = re.search(r"(\d[\d.,]*)\s*\(System\)", power_cell or "", re.I)
    if _val(v):
        put("system_power_ps", _num(_val(v)), t, v)
    elif sysm:
        put("system_power_ps", _num(sysm.group(1)), power_label, power_raw, "V",
            "taken from the '(System)' part of the engine-power cell")
    else:
        put("system_power_ps", None, t, v)

    has_motor = out["motor_power_ps"]["value"] is not None
    put("powertrain", "HEV (gasoline engine + electric motor)" if has_motor else "ICE (gasoline)",
        None, None, "I",
        "HEV: record lists electric-motor power. ICE: record lists no electric motor and the "
        "product is not sold as a hybrid. Fuel type for Avanza is not stated in the record.")

    t, v = _find(eng, "emission")
    put("emission_cert", _val(v), t, v)

    t, v = _find(ch, "transmis")
    if not _val(v):
        t, v = _find(eng, "transmission")
    if _val(v):
        manual = bool(re.search(r"M/T|manual", v, re.I))
        gears = re.search(r"(\d+)\s*M/T", v)
        put("transmission_label", v, t, v)
        put("transmission_operation", "manual" if manual else "otomatis", t, v, "I",
            "CVT mapped to 'otomatis', M/T to 'manual' (PM 33/2018 Pasal 52(7)(c)(1) options)")
        put("gear_count", int(gears.group(1)) if gears else None, t, v,
            "H" if gears else "V", None if gears else "not stated for CVT")
    else:
        for n in ("transmission_label", "transmission_operation", "gear_count"):
            put(n, None, None, None)

    t, v = _find(ch, "penggerak roda")
    d = _val(v)
    if d and ("FWD" in d or re.search(r"front[\s-]*wheel[\s-]*drive", d, re.I)):
        d = "FWD"
    put("drive", d, t, v)

    t, v = _find(ch, "suspensi depan")
    put("suspension_front", _val(v), t, v)
    t, v = _find(ch, "suspensi belakang")
    put("suspension_rear", _val(v), t, v)
    t, v = _find(ch, "stabilizer")
    put("stabilizer", _val(v), t, v)

    tf, vf = _find(ch, "rem depan")
    tr, vr = _find(ch, "rem belakang")
    if _val(vf) and _val(vr):
        kinds = {("disc" if "disc" in x.lower() else "drum" if "drum" in x.lower() else "?") for x in (vf, vr)}
        combo = "cakram" if kinds == {"disc"} else "kombinasi cakram dan teromol" if kinds == {"disc", "drum"} else "?"
        put("brake_type", combo, f"{tf} | {tr}", f"{vf} | {vr}", "I",
            "front/rear brake kinds mapped to PM 33/2018 Pasal 52(7)(e)(1) options")
    else:
        put("brake_type", None, None, None)

    t, v = _find(ch, "rem parkir")
    if _val(v):
        op = ("tombol" if re.search(r"switch|tombol|\bEPB\b|electric parking", v, re.I)
              else "tuas" if re.search(r"lever|tuas", v, re.I) else "?")
        put("parking_brake_operation", op, t, v, "I",
            "mapped to PM 33/2018 Pasal 52(7)(e)(3) options; 'Electrical Switch' and "
            "'Electric Parking Brake (EPB)' read as 'tombol'")
    else:
        put("parking_brake_operation", None, None, None)

    t, v = _find(ch, "ukuran ban")
    if not _val(v):
        t, v = _find(ch, "tire size")
    ts = _val(v)
    m = TYRE_RE.search(ts or "")
    put("tyre_size", f"{m.group(1)}/{m.group(2)} R{m.group(3)}" if m else ts, t, v)
    put("tyre_diameter_mm", tyre_diameter_mm(ts) if ts else None, t, v, "H",
        "overall diameter = 2 x width x aspect/100 + rim x 25.4 mm")

    t, v = _find(ch, "sistem kemudi")
    put("steering_system", _val(v), t, v)

    t, v = _find(record.get("safeties"), "airbag")
    bags = airbag_positions(_val(v))
    if bags:
        put("airbag_config", bags, t, v, "H", "airbag positions read from the record text")
    else:
        put("airbag_config", _val(v), t, v)

    # Fields the public record does not contain: kept explicit so reports list them.
    for n in ("frame_type", "engine_position", "power_transfer", "brake_control",
              "brake_axles", "axle_config", "steering_axles", "axle_capacity_kg",
              "curb_mass_kg", "gvw_kg", "battery_capacity_kwh", "battery_electrolyte",
              "reess_location", "hv_installation", "electrical_architecture",
              "engine_compartment", "body_material", "silencer", "final_drive_ratio",
              "max_design_speed_kmh", "headlamp_design", "speedometer_type",
              "wiper_layout", "door_layout", "seat_layout", "horn", "tyre_load_index"):
        put(n, None, None, None)

    put("category", "M1", None, None, "I",
        "passenger car (mobil penumpang); M1 = max 8 seats incl. driver (PM 44/2020 Pasal 5). "
        "Seat count is not in the record.")
    put("steering_side", "RHD", None, None, "I", "Indonesian-market vehicle; not in the record")
    return out


def quality_notes(record):
    """Values in the public record that look misplaced or contradictory.

    These are flags for an engineer, never corrections: the planner does not use
    a flagged value, and the report prints the flag next to the vehicle.
    """
    notes = []
    eng, ch = record.get("engines") or [], record.get("chassis") or []
    motor = any("(motor)" in (it.get("value") or "").lower() for it in eng) or any(
        "electric motor" in (it.get("title") or "").lower() and _val(it.get("value")) for it in eng)
    for it in eng:
        t, v = it.get("title") or "", _val(it.get("value"))
        tl = t.lower()
        if not v:
            continue
        if "combined power" in tl and ("/" in v or "(engine)" in v.lower()):
            notes.append(f"'{t}' = '{v}': a power cell that carries an rpm figure"
                         + (" and an '(Engine)' tag" if "(engine)" in v.lower() else "")
                         + ". It reads like an engine torque value (Nm/rpm) in the wrong cell. Not used.")
        elif "combined power" in tl and not motor:
            notes.append(f"'{t}' = '{v}' is filled for a vehicle without an electric motor. Not used.")
        if "torque" in tl and "(kgm)" in tl and "nm" not in tl and not re.search(r"\(\w+\)", v):
            if any("(motor)" in (x.get("value") or "").lower() for x in eng):
                notes.append(f"'{t}' = '{v}': no tag says whether this is the engine, the motor or the "
                             "system. Not used.")
    for it in ch:
        t, v = it.get("title") or "", _val(it.get("value"))
        if v and "penggerak roda" in t.lower() and re.search(r"\bFR\b", v) and "FWD" in v:
            notes.append(f"'{t}' = '{v}': 'FR' (front engine, rear-wheel drive) contradicts 'FWD'. Read as FWD.")
    return notes
