"""Synthetic test cases: inject one documented irregularity pattern into a real test.

These are evaluation cases for the tool, not problem data. Each scenario names
the real case it imitates and the checks expected to catch it.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import timedelta
from typing import Callable

import numpy as np

from .checks import Signals
from .load import Test


@dataclass
class Scenario:
    sid: str
    imitates: str
    expect: set[str]
    apply: Callable[[Test, Signals, dict], bool]  # returns False if not applicable to this test


def _head(t: Test, loc: str):
    return {c.axis: c for c in t.channels if c.senloc == loc and c.senatt == "HDCG" and c.sentyp == "AC"
            and c.chstat in ("P", "PRIMARY") and c.axis in ("XL", "YL", "ZL")}


def _occ(t: Test, loc: str):
    return next((o for o in t.occupants if o.loc == loc and (o.hic or 0) > 0), None)


def s_lr_copy(t, sig, ctx, gain=1.0, noise_g=0.0):
    d, p = _head(t, "01"), _head(t, "02")
    if len(d) < 3 or len(p) < 3:
        return False
    rng = np.random.default_rng(t.tstno)
    for ax in ("XL", "YL", "ZL"):
        tt, v = sig.get(d[ax])
        tp, vp = sig.get(p[ax])
        if len(tt) != len(tp):
            return False
        nv = v * gain + (rng.normal(0, noise_g, len(v)) if noise_g else 0)
        sig.cache[p[ax].curno] = (tp, nv)
    return True


def s_dev_reuse(t, sig, ctx):
    """Replace the driver head X channel with the same channel from another test."""
    d = _head(t, "01")
    donor = ctx["donor"](t, "XL")
    if "XL" not in d or donor is None:
        return False
    tt, _ = sig.get(d["XL"])
    _, dv = donor
    if len(dv) != len(tt):
        return False
    sig.cache[d["XL"].curno] = (tt, dv)
    return True


def s_hic_edit(t, sig, ctx):
    o = _occ(t, "01")
    if o is None or len(_head(t, "01")) < 3:
        return False
    o.hic = float(round((o.hic or 0) * 0.85))  # reported 15% lower than measured
    return True


def s_window_typo(t, sig, ctx):
    o = _occ(t, "01")
    if o is None or o.t1 is None or len(_head(t, "01")) < 3:
        return False
    s = f"{o.t1:.1f}"
    ip, fp = s.split(".")
    if len(ip) < 2 or ip[-1] == fp:
        return False
    o.t1 = float(ip[:-1] + fp + "." + ip[-1])  # swap the units digit and the first decimal (56.2 -> 52.6)
    return True


def s_speed_out_of_range(t, sig, ctx):
    if t.clsspd is None:
        return False
    if "208" in t.tsttyp:
        belted = all(t.belted.values()) if t.belted else True
        t.clsspd = 58.0 if belted else 42.0
    else:
        t.clsspd = 58.5
    return True


def s_slower_than_reported(t, sig, ctx):
    """Physics of a ~15% slower impact, while the reported speed stays the same."""
    floor = [c for c in t.channels if c.senatt in ("FLLR", "FLRR") and c.axis in ("XG", "XL")
             and c.sentyp == "AC" and c.chstat in ("P", "PRIMARY")]
    if not floor:
        return False
    for c in floor:
        tt, v = sig.get(c)
        sig.cache[c.curno] = (tt, v * 0.85)
    return True


def s_cal_after(t, sig, ctx):
    tri = _head(t, "01")
    if "XL" not in tri or t.tstdat is None:
        return False
    tri["XL"].caldat = t.tstdat + timedelta(days=30)
    return True


def s_sn_conflict(t, sig, ctx):
    d, p = _head(t, "01"), _head(t, "02")
    if "XL" not in d or "XL" not in p or not d["XL"].serial:
        return False
    p["XL"].serial = d["XL"].serial  # one sensor claimed at two seats
    return True


def s_vin_typo(t, sig, ctx):
    v = t.vin
    if len(v) != 17:
        return False
    i = next((k for k in range(11, 16) if v[k] != v[k + 1]), None)
    if i is None:
        return False
    t.vin = v[:i] + v[i + 1] + v[i] + v[i + 2:]  # transpose two serial digits
    return True


def s_prototype(t, sig, ctx):
    t.modind = "PROTOTYPE"
    return True


SCENARIOS = [
    Scenario("S1_lr_copy", "Toyota: left-side data used for the right side", {"C2_channel_copy"}, s_lr_copy),
    Scenario("S1b_lr_copy_gain", "same, rescaled by 3%", {"C2_channel_copy"},
             lambda t, s, c: s_lr_copy(t, s, c, gain=1.03)),
    Scenario("S1c_lr_copy_noise", "same, plus 0.05 g random noise (hard case)", {"C2_channel_copy"},
             lambda t, s, c: s_lr_copy(t, s, c, noise_g=0.05)),
    Scenario("S2_dev_data_reuse", "Daihatsu/Toyota: data from another test reused", {"C8_provenance"},
             s_dev_reuse),
    Scenario("S3_reported_value_edit", "reported value differs from measured data", {"C5_reported"}, s_hic_edit),
    Scenario("S4_transcription_typo", "manual transcription error (digits swapped)", {"C5_reported"},
             s_window_typo),
    Scenario("S5_condition_out_of_range", "Toyota: test run outside the specified conditions",
             {"C1_conditions"}, s_speed_out_of_range),
    Scenario("S6_slower_than_reported", "reported speed not achieved in the physical test", {"C6_delta_v"},
             s_slower_than_reported),
    Scenario("S7_cal_after_test", "instrument evidence inconsistent with test date", {"C3_instrument"},
             s_cal_after),
    Scenario("S8_sensor_conflict", "one sensor claimed at two positions", {"C3_instrument"}, s_sn_conflict),
    Scenario("S9_vin_typo", "vehicle identity transcribed wrongly", {"C4_vehicle"}, s_vin_typo),
    Scenario("S10_not_production", "TICO/Toyota: test vehicle differs from mass production", {"C4_vehicle"},
             s_prototype),
]


def apply(sc: Scenario, t: Test, sig: Signals, ctx: dict) -> tuple[Test, Signals] | None:
    t2 = copy.deepcopy(t)
    s2 = Signals(t2)
    s2.cache = dict(sig.cache)
    ok = sc.apply(t2, s2, ctx)
    return (t2, s2) if ok else None
