"""Deterministic change-impact engine.

Given a reference spec (vehicle that already holds approvals) and a candidate
spec (the planned variant), it checks every criterion in the rule files and
returns, per regulation, what the change triggers. No model is called here:
the same inputs always give the same output, and every result points to the
clause and quote it rests on.
"""
import re

ABSENT = "absent"
# Fields that only exist when the vehicle has an electric drive.
ELECTRIC_ONLY = {"motor_power_ps", "motor_torque_nm", "system_power_ps", "battery_capacity_kwh",
                 "battery_electrolyte", "battery_voltage_class", "reess_location", "hv_installation"}


def has_electric_drive(spec):
    return spec["fields"].get("motor_power_ps", {}).get("value") is not None


def value(spec, name, subkeys=None):
    f = spec["fields"].get(name)
    v = f.get("value") if f else None
    if v is None and name in ELECTRIC_ONLY and not has_electric_drive(spec):
        return ABSENT
    if subkeys and isinstance(v, dict):
        v = {k: v.get(k) for k in subkeys}
        if any(x is None for x in v.values()):
            return None
    return v


def same(a, b):
    """Equality that ignores case, hyphens and spacing in free text ('Torsion-Beam' == 'Torsion Beam')."""
    if isinstance(a, str) and isinstance(b, str):
        n = lambda x: re.sub(r"[\s\-_/]+", " ", x.strip().lower())
        return n(a) == n(b)
    return a == b


def _pair(ref, cand, name, subkeys=None):
    return {"field": name, "ref": value(ref, name, subkeys), "cand": value(cand, name, subkeys)}


def check(ref, cand, crit):
    """Return {'status': SAME|DIFF|SUPPORT_DIFF|UNKNOWN|NA, 'fields': [...], 'note': str}."""
    kind = crit["compare"]
    fields = crit["fields"]
    sub = crit.get("subkeys")
    out = {"id": crit["id"], "class": crit["class"], "clause": crit.get("clause"),
           "quote": crit.get("quote"), "rule_note": crit.get("note"), "fields": [], "note": ""}

    if crit.get("only_if_present"):
        k = crit["only_if_present"]
        if value(ref, k) == ABSENT and value(cand, k) == ABSENT:
            out["status"] = "NA"
            out["note"] = "neither vehicle has an electric drive"
            return out

    if kind in ("equal", "tolerance"):
        statuses = []
        for name in fields:
            p = _pair(ref, cand, name, sub)
            r, c = p["ref"], p["cand"]
            if r is None or c is None:
                st = "UNKNOWN"
            elif kind == "equal" or ABSENT in (r, c):
                st = "SAME" if same(r, c) else "DIFF"
            else:
                dev = (c - r) / r * 100.0
                lo, hi = crit["lower_pct"], crit["upper_pct"]
                p["deviation_pct"] = round(dev, 2)
                p["tolerance"] = f"-{lo}% / +{hi}%"
                st = "SAME" if -lo <= dev <= hi else "DIFF"
                if st == "SAME" and crit.get("requires"):
                    missing = [q for q in crit["requires"] if value(ref, q) is None or value(cand, q) is None]
                    if missing:
                        st = "UNKNOWN"
                        out["note"] = f"within tolerance, but the condition on {', '.join(missing)} cannot be checked"
            p["status"] = st
            out["fields"].append(p)
            statuses.append(st)
        out["status"] = "DIFF" if "DIFF" in statuses else "UNKNOWN" if "UNKNOWN" in statuses else "SAME"
        return out

    if kind == "tread_m1":
        statuses = []
        for name in fields:
            p = _pair(ref, cand, name)
            p["status"] = "UNKNOWN" if None in (p["ref"], p["cand"]) else ("SAME" if same(p["ref"], p["cand"]) else "DIFF")
            out["fields"].append(p)
            statuses.append(p["status"])
        if "DIFF" in statuses:
            tyres_changed = value(ref, "tyre_size") != value(cand, "tyre_size")
            if value(cand, "category") == "M1" and tyres_changed:
                out["status"] = "SUPPORT_DIFF"
                out["note"] = ("tread differs and the tyre size differs: treated as Pasal 55(3)(i) "
                               "(variant level) on the assumption that the tyre/rim change causes it; engineer to confirm")
            else:
                out["status"] = "DIFF"
        else:
            out["status"] = "UNKNOWN" if "UNKNOWN" in statuses else "SAME"
        return out

    if kind in ("reess_presence", "hv_added"):
        r_e, c_e = has_electric_drive(ref), has_electric_drive(cand)
        detail_field = fields[-1]
        p = _pair(ref, cand, "powertrain")
        out["fields"].append(p)
        if r_e != c_e:
            out["status"] = "DIFF"
            out["note"] = "one vehicle has an electric drive (with traction battery) and the other does not"
            return out
        q = _pair(ref, cand, detail_field)
        out["fields"].append(q)
        if kind == "reess_presence" and not r_e:
            out["status"] = "SAME"
            out["note"] = "neither vehicle has a traction battery"
        elif q["ref"] is None or q["cand"] is None:
            out["status"] = "UNKNOWN"
        else:
            out["status"] = "SAME" if same(q["ref"], q["cand"]) else "DIFF"
        return out

    raise ValueError(f"unknown compare kind {kind}")


def eval_id_type_variant(rule, ref, cand):
    items = [check(ref, cand, c) for c in rule["criteria"]]
    main_diff = [i for i in items if i["class"] == "main" and i["status"] == "DIFF"]
    main_unknown = [i for i in items if i["class"] == "main" and i["status"] == "UNKNOWN"]
    support = [i for i in items if (i["class"] == "support" and i["status"] == "DIFF") or i["status"] == "SUPPORT_DIFF"]
    support_unknown = [i for i in items if i["class"] == "support" and i["status"] == "UNKNOWN"]
    watch = rule.get("unclassified_watch", {})
    unclassified = []
    if value(cand, "category") == watch.get("when_category"):
        for name in watch.get("fields", []):
            p = _pair(ref, cand, name)
            if None not in (p["ref"], p["cand"]) and not same(p["ref"], p["cand"]):
                unclassified.append(p)
    if main_diff:
        status = "NEW_TYPE"
        summary = (f"{len(main_diff)} main-spec criteria differ: a different type, new uji tipe required "
                   f"(Pasal 54 ayat (2)). {len(main_unknown)} other main-spec criteria lack data.")
    elif main_unknown:
        status = "UNKNOWN"
        summary = (f"No main-spec difference found, but {len(main_unknown)} main-spec criteria lack data, "
                   "so 'same type' cannot be confirmed.")
    elif support:
        status = "VARIANT"
        summary = f"Only supporting specs differ ({len(support)}): pemeriksaan varian (Pasal 55 ayat (4))."
    elif unclassified:
        status = "EXPERT_REVIEW"
        summary = "Only differences that the loaded clauses do not classify for M1."
    else:
        status = "SAME"
        summary = "No difference found in the loaded criteria."
    return {"id": rule["id"], "title": rule["title"], "regime": rule["regime"], "status": status,
            "summary": summary, "items": items, "unclassified": unclassified,
            "unclassified_note": watch.get("note"), "unclassified_quote": watch.get("quote"),
            "unclassified_clause": watch.get("clause"),
            "support_diffs": [i["id"] for i in support], "support_unknown": [i["id"] for i in support_unknown],
            "consequence": rule["consequence"].get(status) if status in ("NEW_TYPE", "VARIANT") else None,
            "sources": rule["sources"]}


def eval_id_electrified(rule, ref, cand):
    base = {"id": rule["id"], "title": rule["title"], "regime": rule["regime"],
            "scope_quotes": rule["scope"]["quotes"], "sources": rule["sources"]}
    if not has_electric_drive(cand):
        return {**base, "status": "NOT_APPLICABLE", "summary": "Candidate has no electric drive.", "tests": []}
    tests = []
    keys = ("powertrain", "engine_model", "motor_power_ps", "battery_capacity_kwh", "battery_electrolyte")
    known = [(value(ref, f), value(cand, f)) for f in keys]
    drive_differs = any(r is not None and c is not None and not same(r, c) for r, c in known)
    drive_gaps = [f for f, (r, c) in zip(keys, known) if r is None or c is None]
    for t in rule["tests"]:
        r = dict(t)
        if t["status"] == "CONDITIONAL":
            v = value(cand, t["condition_field"])
            r["result"] = "DATA_NEEDED" if v is None else "CHECK_CONDITION"
            r["data_needed"] = t["condition_field"] if v is None else None
        elif t["status"] == "CHECK":
            r["result"] = "EXPERT_REVIEW"
        else:
            r["result"] = "REQUIRED"
        tests.append(r)
    if not has_electric_drive(ref):
        summary = ("Reference vehicle has no electric drive: every additional test is new work "
                   "on top of the normal uji tipe (PM 44/2020 Pasal 2 ayat (3)).")
        status = "NEW_TESTS"
    elif drive_differs:
        summary = "The electric drive differs from the reference: plan the additional tests for this type."
        status = "NEW_TESTS"
    else:
        summary = ("No difference in the electric-drive data available"
                   + (f" (missing: {', '.join(drive_gaps)})" if drive_gaps else "")
                   + ". The loaded clauses do not say whether earlier results can be reused: confirm with Ditjen Hubdat.")
        status = "EXPERT_REVIEW"
    return {**base, "status": status, "summary": summary, "tests": tests}


def eval_unr(reg, ref, cand):
    base = {"id": reg["id"], "title": reg["title"], "doc": reg["doc"], "source": reg["source"],
            "definition_clause": reg["definition_clause"], "extension": reg.get("extension"), "note": reg.get("note")}
    scope = reg.get("scope", {})
    if scope.get("requires_field"):
        if value(cand, scope["requires_field"]) in (None, ABSENT):
            return {**base, "status": "NOT_APPLICABLE", "summary": "Candidate has no electric power train.", "items": []}
        if value(ref, scope["requires_field"]) in (None, ABSENT):
            return {**base, "status": "NEW_APPROVAL",
                    "summary": "Reference vehicle has no electric power train, so there is no approval to extend: new approval needed.",
                    "items": [check(ref, cand, c) for c in reg["criteria"]]}
    items = [check(ref, cand, c) for c in reg["criteria"]]
    hard = [i for i in items if i["class"] == "hard" and i["status"] == "DIFF"]
    judg = [i for i in items if i["class"] == "judgement" and i["status"] == "DIFF"]
    unk = [i for i in items if i["status"] == "UNKNOWN"]
    if hard:
        status = "TYPE_CHANGE"
        summary = (f"{len(hard)} vehicle-type criteria differ: notify the approval authority; expect a further "
                   "test report or a new approval (see the extension clause).")
    elif judg:
        status = "EXPERT_REVIEW"
        summary = (f"{len(judg)} criteria differ that the regulation qualifies by their effect on the test: "
                   "engineer and authority decide.")
    elif unk:
        status = "UNKNOWN"
        summary = f"No difference found, but {len(unk)} criteria lack data."
    else:
        status = "NO_CHANGE_FOUND"
        summary = "No difference in the vehicle-type criteria loaded."
    return {**base, "status": status, "summary": summary, "items": items}


def referenced_fields(rules):
    names = set()
    for rule in rules:
        for c in rule.get("criteria", []):
            names.update(c["fields"])
        names.update(rule.get("unclassified_watch", {}).get("fields", []))
        for reg in rule.get("regulations", []):
            for c in reg["criteria"]:
                names.update(c["fields"])
    return names


def _title(t):
    return re.sub(r"\s+", " ", (t or "").strip().lower())


def unmapped_differences(ref, cand):
    """Raw record items that differ and that no normalised field reads.

    They are shown so an engineer can judge them; none of them changes a status.
    None when a spec has no raw record (the hypothetical specs).
    """
    if not ref.get("raw") or not cand.get("raw"):
        return None
    used = {_title(part) for spec in (ref, cand) for f in spec["fields"].values()
            for part in (f.get("raw_label") or "").split(" | ") if part.strip()}

    def table(spec):
        return {(i["group"], _title(i["title"])): i for i in spec["raw"] if _title(i["title"]) not in used}

    def blank(x):
        return x is None or x.strip() in ("", "-", "\u2013")

    a, b = table(ref), table(cand)
    out = []
    for k in sorted(set(a) | set(b)):
        va = a[k]["value"] if k in a else None
        vb = b[k]["value"] if k in b else None
        if (blank(va) and blank(vb)) or (va is not None and vb is not None and same(va, vb)):
            continue
        out.append({"group": k[0], "title": (a.get(k) or b.get(k))["title"], "ref": va, "cand": vb,
                    "kind": "value" if (k in a and k in b) else "one_side"})
    return out


def plan(ref, cand, rules):
    results = []
    for rule in rules:
        if rule["kind"] == "id_type_variant":
            results.append(eval_id_type_variant(rule, ref, cand))
        elif rule["kind"] == "id_electrified_tests":
            results.append(eval_id_electrified(rule, ref, cand))
        elif rule["kind"] == "unr_vehicle_type":
            for reg in rule["regulations"]:
                results.append(eval_unr(reg, ref, cand))
    covered = referenced_fields(rules)
    diffs, gaps = [], []
    for name in sorted(set(ref["fields"]) | set(cand["fields"])):
        r, c = value(ref, name), value(cand, name)
        if r is not None and c is not None and not same(r, c):
            d = {"field": name, "ref": r, "cand": c,
                 "label_ref": ref["fields"].get(name, {}).get("label"),
                 "label_cand": cand["fields"].get(name, {}).get("label")}
            diffs.append(d)
            if name not in covered and name not in ("tyre_diameter_mm", "transmission_label", "motor_torque_nm",
                                                    "engine_torque_nm"):
                gaps.append(d)
    unknown = set()
    for res in results:
        for it in res.get("items", []):
            if it.get("status") == "UNKNOWN":
                for p in it["fields"]:
                    if p.get("ref") is None or p.get("cand") is None:
                        unknown.add(p["field"])
        for t in res.get("tests", []):
            if t.get("data_needed"):
                unknown.add(t["data_needed"])
    return {"ref": {"id": ref["id"], "title": ref["title"], "hypothetical": ref["hypothetical"],
                    "data_quality": ref.get("data_quality", [])},
            "cand": {"id": cand["id"], "title": cand["title"], "hypothetical": cand["hypothetical"],
                     "data_quality": cand.get("data_quality", [])},
            "differences": diffs, "coverage_gaps": gaps, "data_requests": sorted(unknown),
            "unmapped": unmapped_differences(ref, cand), "results": results}
