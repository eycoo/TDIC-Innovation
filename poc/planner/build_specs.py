"""Build planner spec files from the archived Toyota-Astra spec records.

usage: python -I build_specs.py <sources_dir> <out_specs_dir>

Real specs come only from the archived official records (sources/TOY12-TOY17).
Two HYPOTHETICAL specs are also written; they are labelled as such in every
field note and in the report, and they must never be presented as real vehicles.
"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hp.specs import field, normalise, quality_notes, raw_items  # noqa: E402

PICK = {
    # out name: (source id, folder, car_variant name, transmission name)
    "avanza_15G_CVT": ("TOY12", "TOY12_tam_api_specs_avanza", "G Type", "1.5 G CVT"),
    "avanza_15G_MT": ("TOY12", "TOY12_tam_api_specs_avanza", "G Type", "1.5 G M/T"),
    "avanza_13E_CVT": ("TOY12", "TOY12_tam_api_specs_avanza", "E Type", "1.3 E CVT"),
    "veloz_hev_V": ("TOY13", "TOY13_tam_api_specs_veloz_hybrid_ev", "V Hybrid EV Type",
                    "1.5 V Hybrid CVT (Non Premium Color)"),
    "veloz_hev_Q_modellista": ("TOY13", "TOY13_tam_api_specs_veloz_hybrid_ev",
                               "Q Hybrid EV Modellista Type",
                               "1.5 Q Hybrid CVT Modellista One Tone (Non Premium Color)"),
    # Two models TMMIN already builds in a gasoline and a hybrid version (NEWS32-NEWS34).
    "innova_zenix_20G_CVT": ("TOY14", "TOY14_tam_api_specs_innova_zenix_gasoline",
                             "G Gasoline Type", "2.0 G CVT (Non Premium Color)"),
    "innova_zenix_hev_20G": ("TOY15", "TOY15_tam_api_specs_innova_zenix_hybrid_ev",
                             "G Hybrid Type", "2.0 G HV CVT (Non Premium Color)"),
    "yaris_cross_15G_CVT": ("TOY16", "TOY16_tam_api_specs_yaris_cross_gasoline",
                            "G Type", "1.5 G CVT (Spot Order*)"),
    "yaris_cross_hev_15G": ("TOY17", "TOY17_tam_api_specs_yaris_cross_g_hybrid_ev",
                            "G Hybrid EV Type", "1.5 G Hybrid EV CVT (Non Premium Color)"),
    # A trim step within one model: bigger wheels, narrower tread, more airbags.
    "innova_zenix_hev_20Q_modellista": ("TOY15", "TOY15_tam_api_specs_innova_zenix_hybrid_ev",
                                        "Q Hybrid Modellista Type",
                                        "2.0 Q HV CVT TSS MODELLISTA (Non Premium Color)"),
}
TITLES = {
    "avanza_15G_CVT": "All New Avanza 1.5 G CVT",
    "avanza_15G_MT": "All New Avanza 1.5 G M/T",
    "avanza_13E_CVT": "All New Avanza 1.3 E CVT",
    "veloz_hev_V": "New Veloz Hybrid EV - V",
    "veloz_hev_Q_modellista": "New Veloz Hybrid EV - Q Modellista",
    "innova_zenix_20G_CVT": "New Kijang Innova Zenix 2.0 G CVT (gasoline)",
    "innova_zenix_hev_20G": "New Kijang Innova Zenix Hybrid EV 2.0 G HV CVT",
    "yaris_cross_15G_CVT": "New Yaris Cross 1.5 G CVT (gasoline)",
    "yaris_cross_hev_15G": "New Yaris Cross G Hybrid EV 1.5 G CVT",
    "innova_zenix_hev_20Q_modellista": "New Kijang Innova Zenix Hybrid EV 2.0 Q HV CVT TSS Modellista",
}

POWERTRAIN_FIELDS = ["engine_model", "engine_construction", "displacement_cc",
                     "engine_power_ps", "engine_power_rpm", "engine_torque_nm",
                     "motor_power_ps", "motor_torque_nm", "system_power_ps", "powertrain",
                     "emission_cert", "transmission_label", "transmission_operation",
                     "gear_count", "drive", "battery_capacity_kwh", "battery_electrolyte",
                     "reess_location", "hv_installation", "electrical_architecture"]


def load_records(src_dir, folder):
    with open(os.path.join(src_dir, folder, "specs.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


def main(src_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    built = {}
    for name, (sid, folder, variant, trans) in PICK.items():
        recs = load_records(src_dir, folder)
        rec = next(r for r in recs
                   if (r.get("car_variant") or {}).get("name") == variant
                   and (r.get("car_transmission") or {}).get("name") == trans)
        spec = {"id": name, "title": TITLES[name], "hypothetical": False,
                "source": {"id": sid, "record": f"{variant} / {trans}",
                           "api_record_id": rec.get("id")},
                "fields": normalise(rec, sid), "raw": raw_items(rec)}
        notes = quality_notes(rec)
        if notes:
            spec["data_quality"] = notes
        built[name] = spec

    # HYPOTHETICAL 1: Avanza body + Veloz Hybrid powertrain. Not a Toyota product.
    hyp = copy.deepcopy(built["avanza_15G_CVT"])
    hyp.update(id="HYP_avanza_hybrid_concept", hypothetical=True,
               title="HYPOTHETICAL: Avanza 1.5 G body + Veloz Hybrid powertrain",
               source={"id": "TOY12+TOY13", "record": "derived for illustration"}, raw=None)
    for f in POWERTRAIN_FIELDS:
        src = copy.deepcopy(built["veloz_hev_V"]["fields"][f])
        src["note"] = ("HYPOTHETICAL: taken from Veloz Hybrid V. " + (src.get("note") or "")).strip()
        hyp["fields"][f] = src
    hyp["fields"]["curb_mass_kg"] = field(None, "-", label="I",
                                          note="HYPOTHETICAL: unknown; a traction battery adds mass")
    built[hyp["id"]] = hyp

    # HYPOTHETICAL 2: export variant with the steering on the other side.
    lhd = copy.deepcopy(built["veloz_hev_V"])
    lhd.update(id="HYP_veloz_hev_V_LHD", hypothetical=True,
               title="HYPOTHETICAL: Veloz Hybrid V, left-hand-drive export variant",
               source={"id": "TOY13", "record": "derived for illustration"}, raw=None)
    lhd["fields"]["steering_side"] = field("LHD", "-", label="I",
                                           note="HYPOTHETICAL export variant")
    built[lhd["id"]] = lhd

    for name, spec in built.items():
        with open(os.path.join(out_dir, name + ".json"), "w", encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False, indent=1)
    print(f"wrote {len(built)} specs to {out_dir}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
