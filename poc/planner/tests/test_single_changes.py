"""One change at a time, checked against the wording of Pasal 52 and 55.

The expected outcomes below were typed from the law text (PM 23/2021, sources/REG03 pages 13-19), not read
from the rule file, so a wrong mapping or tolerance in the rules fails here. The record is the Veloz Hybrid V
with the missing engineering fields filled by TEST VALUES; those values are not Toyota data.
"""
import copy
import glob
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from hp.engine import plan  # noqa: E402


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


RULES = [load(p) for p in sorted(glob.glob(os.path.join(ROOT, "rules", "*.json")))]
TEST_VALUES = {
    "frame_type": "monocoque", "engine_position": "depan", "power_transfer": "propeller shaft", "brake_control": "hidrolis",
    "brake_auxiliary": "tanpa", "brake_axles": "seluruh sumbu", "axle_config": "1-1", "steering_axles": 1, "axle_capacity_kg": 1000,
    "rear_wheel_steering": "roda tetap", "curb_mass_kg": 1000, "gvw_kg": 2000, "battery_capacity_kwh": 1.0, "tyre_load_index": 89,
    "gear_count": 1, "stabilizer": "ada", "headlamp_design": "A", "speedometer_type": "digital", "wiper_layout": "2 depan",
    "door_layout": "5", "seat_layout": "7", "horn": "1", "final_drive_ratio": 4.0,
}


def record(**changes):
    s = copy.deepcopy(load(os.path.join(ROOT, "specs", "veloz_hev_V.json")))
    for k, v in {**TEST_VALUES, **changes}.items():
        s["fields"].setdefault(k, {"label": "H"})["value"] = v
    return s


BASE = record()
F = {k: f["value"] for k, f in BASE["fields"].items()}


def pm33(**changes):
    return next(r for r in plan(BASE, record(**changes), RULES)["results"] if r["id"] == "ID-PM33")


def status(**changes):
    return pm33(**changes)["status"]


ENGINE = F["engine_construction"]
MAIN = {  # Pasal 52 ayat (7): the 29 main items, one difference each
    "a": {"frame_type": "terpisah dari badan"},
    "b.1": {"engine_model": "2NR-VE"},
    "b.2": {"engine_construction": {**ENGINE, "camshaft": "SOHC"}},
    "b.3": {"powertrain": "HEV (diesel engine + electric motor)"},
    "b.4": {"displacement_cc": F["displacement_cc"] + 1},
    "b.5": {"engine_construction": {**ENGINE, "cylinders": 3}},
    "b.6": {"engine_power_ps": F["engine_power_ps"] * 0.94},
    "b.7": {"engine_torque_nm": F["engine_torque_nm"] * 0.94},
    "b.8": {"engine_position": "tengah"},
    "b.9": {"battery_capacity_kwh": 1.2},
    "c.1": {"transmission_operation": "manual"},
    "c.2": {"power_transfer": "rantai"},
    "d": {"suspension_rear": "Leaf Spring"},
    "e.1": {"brake_type": "kombinasi cakram dan teromol"},
    "e.2": {"brake_control": "pneumatis"},
    "e.3": {"parking_brake_operation": "tuas"},
    "e.4": {"brake_auxiliary": "retarder"},
    "e.5": {"brake_axles": "sebagian sumbu"},
    "f": {"wheelbase_mm": F["wheelbase_mm"] + 1},
    "g": {"tread_front_mm": F["tread_front_mm"] + 10},
    "h": {"curb_mass_kg": 1060},
    "i.1": {"axle_config": "1-2"},
    "i.2": {"drive": "AWD"},
    "i.3": {"drive": "RWD"},
    "i.4": {"steering_axles": 2},
    "i.5": {"tyre_diameter_mm": F["tyre_diameter_mm"] * 1.11},
    "i.6": {"axle_capacity_kg": 1060},
    "i.7": {"rear_wheel_steering": "roda tidak tetap"},
    "j": {"gvw_kg": 2120},
}
TOLERANCE = {  # ayat (8)-(14): allowed deviation in percent, down and up
    "motor_power_ps": (5, 5), "engine_power_ps": (5, 10), "engine_torque_nm": (5, 10), "battery_capacity_kwh": (10, 10),
    "curb_mass_kg": (10, 5), "tyre_diameter_mm": (10, 10), "axle_capacity_kg": (10, 5), "gvw_kg": (10, 5),
}
SUPPORT = {  # Pasal 55 ayat (3): supporting items, which make a variant and not a new type
    "a": {"gear_count": 2}, "b": {"stabilizer": "tidak ada"}, "d": {"headlamp_design": "B"}, "e": {"speedometer_type": "analog"},
    "f": {"wiper_layout": "1 depan"}, "g": {"door_layout": "4"}, "h": {"seat_layout": "5"},
    "i": {"tread_front_mm": F["tread_front_mm"] + 10, "tyre_size": "195/60 R16"}, "j": {"horn": "2"}, "k": {"final_drive_ratio": 4.2},
}


def test_a_complete_record_against_itself_is_the_same_type():
    assert status() == "SAME"


def test_the_law_lists_29_main_items():
    assert len(MAIN) == 29


@pytest.mark.parametrize("item", MAIN)
def test_one_main_difference_makes_a_new_type_and_names_the_clause(item):
    r = pm33(**MAIN[item])
    clause = "52.7.i.2-3" if item in ("i.2", "i.3") else f"52.7.{item}"  # one rule covers both drive items
    assert r["status"] == "NEW_TYPE"
    assert clause in {i["id"] for i in r["items"] if i["status"] == "DIFF"}


@pytest.mark.parametrize("field", TOLERANCE)
def test_tolerances_hold_at_both_limits(field):
    down, up = TOLERANCE[field]
    for pct, expected in ((-down + 0.1, "SAME"), (up - 0.1, "SAME"), (-down - 0.1, "NEW_TYPE"), (up + 0.1, "NEW_TYPE")):
        assert status(**{field: F[field] * (1 + pct / 100)}) == expected, (field, pct)


@pytest.mark.parametrize("item", SUPPORT)
def test_one_supporting_difference_makes_a_variant(item):
    assert status(**SUPPORT[item]) == "VARIANT"


def test_body_size_of_a_passenger_car_goes_to_an_engineer():
    """Ayat (3) huruf c covers body dimensions 'selain kategori M1', so no loaded clause decides this for a passenger car."""
    assert status(length_mm=F["length_mm"] + 37) == "EXPERT_REVIEW"
