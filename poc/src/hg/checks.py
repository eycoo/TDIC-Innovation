"""HomoloGuard checks: deterministic consistency checks on one crash-test evidence set.

Every regulatory value carries its citation. Values that are not regulatory are
marked POLICY: they are tunable review thresholds, not legal limits.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import numpy as np

from . import signal as S
from .load import Channel, Test

# --- Requirements checklist (hand-encoded from the cited text; the LLM step would
# --- extract these from the regulation and a person would confirm them).
REQ = {
    "belted_max_kmh": (56.0, "49 CFR 571.208 S5.1.1(b)(2); S16.1(a)(2): 'up to and including 56 km/h'"),
    "unbelted_kmh": ((32.0, 40.0), "49 CFR 571.208 S5.1.2(b); S16.1(b): 'between 32 km/h and 40 km/h, inclusive'"),
    "unbelted_max_angle": (30.0, "49 CFR 571.208 S5.1.2(b): 'any angle up to 30 degrees'"),
    "belted_max_angle": (5.0, "49 CFR 571.208 S16.1(a): 'perpendicular within a tolerance of +/-5 degrees'"),
    "barrier": ("rigid", "49 CFR 571.208 S5.1: 'fixed rigid barrier'"),
    "hic36_window_ms": (36.0, "49 CFR 571.208 S6.2(a)(1): t2-t1 'not more than a 36 millisecond time interval'"),
    "hic15_window_ms": (15.0, "49 CFR 571.208 S6.2(b)(1): t2-t1 'not more than a 15 millisecond time interval'"),
    "ncap_nominal_kmh": (56.3, "NHTSA NCAP frontal reports: '56.3 km/h (35 mph) full frontal rigid barrier'"),
    "vin_check_digit": (None, "49 CFR 565.15(c): check digit, Tables III-V"),
    "vin_year_code": (None, "49 CFR 565.15(d), Table VII: model-year codes"),
}
POLICY = {
    "hic_rel_tol": 0.03,       # recomputed vs reported HIC, relative
    "hic_abs_tol": 3.0,        # ... or absolute, whichever is larger
    "hic_time_tol_ms": 0.5,    # reported t1/t2 vs recomputed
    "clip_abs_tol_g": 2.0,     # recomputed vs reported 3 ms clip
    "cal_max_age_days": 365,   # calibration age that triggers a review note
    "dup_corr": 0.99999,       # |r| at or above this = affine copy of another channel
    "near_dup_corr_other_pos": 0.999,  # different positions: dev-set maximum of real pairs was 0.9975
    "ncap_speed_tol_kmh": 1.0, # informational deviation from nominal NCAP speed
}

VIN_VAL = {**{str(i): i for i in range(10)},
           **dict(zip("ABCDEFGH", range(1, 9))), **dict(zip("JKLMN", range(1, 6))), "P": 7, "R": 9,
           **dict(zip("STUVWXYZ", range(2, 10)))}
VIN_W = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]
YEAR_CODES = "ABCDEFGHJKLMNPRSTVWXY123456789"  # 2010..2039 when VIN position 7 is alphabetic


@dataclass
class Finding:
    check: str
    level: str  # FAIL = contradicts a rule or definition; REVIEW = needs a person; INFO
    message: str
    evidence: dict = field(default_factory=dict)


class Signals:
    """Lazy signal cache; injection overrides entries without touching files."""

    def __init__(self, test: Test):
        self.test = test
        self.cache: dict[int, tuple[np.ndarray, np.ndarray]] = {}

    def get(self, ch: Channel) -> tuple[np.ndarray, np.ndarray]:
        if ch.curno not in self.cache:
            self.cache[ch.curno] = ch.read()
        return self.cache[ch.curno]


def _time_ok(sig: Signals, ch: Channel) -> bool:
    tt, _ = sig.get(ch)
    return len(tt) > 1 and float(np.median(np.diff(tt))) > 0


BAD_STATUS = {"QD", "CF", "QUESTIONABLE DATA", "CHANNEL FAILED"}  # v2: other codes (CM, MN) are not failures
HEAD = {"HDCG", "HD90"}  # v2: 9-axis head arrays report the head CG as HD90


def _pos(ch: Channel) -> tuple[str, str]:
    return ch.senloc, ("HDCG" if ch.senatt in HEAD else ch.senatt)


def _ok_status(ch: Channel) -> bool:
    return ch.dastat not in BAD_STATUS


# ---------------------------------------------------------------- C1 conditions
def check_conditions(t: Test) -> list[Finding]:
    out: list[Finding] = []
    if t.clsspd is None:
        return [Finding("C1_conditions", "FAIL", "Closing speed missing")]
    is208 = "208" in t.tsttyp
    if is208:
        belted = all(t.belted.values()) if t.belted else None
        if belted is None:
            out.append(Finding("C1_conditions", "REVIEW", "Restraint condition not recorded"))
        elif belted:
            lim, ref = REQ["belted_max_kmh"]
            if t.clsspd > lim:
                out.append(Finding("C1_conditions", "REVIEW",
                                   f"Belted test at {t.clsspd} km/h exceeds the {lim} km/h upper bound by "
                                   f"{t.clsspd - lim:.1f} km/h (more severe than required; needs written justification)",
                                   {"ref": ref}))
            alim, aref = REQ["belted_max_angle"]
            if t.impang is not None and abs(t.impang) > alim:
                out.append(Finding("C1_conditions", "FAIL", f"Impact angle {t.impang} deg > {alim}", {"ref": aref}))
        else:
            (lo, hi), ref = REQ["unbelted_kmh"]
            if not lo <= t.clsspd <= hi:
                out.append(Finding("C1_conditions", "FAIL" if t.clsspd < lo else "REVIEW",
                                   f"Unbelted test at {t.clsspd} km/h is outside {lo}-{hi} km/h", {"ref": ref}))
            alim, aref = REQ["unbelted_max_angle"]
            if t.impang is not None and abs(t.impang) > alim:
                out.append(Finding("C1_conditions", "FAIL", f"Impact angle {t.impang} deg > {alim}", {"ref": aref}))
        if t.barrier and t.barrier.upper()[0] != "R":
            out.append(Finding("C1_conditions", "FAIL", f"Barrier '{t.barrier}' is not rigid",
                               {"ref": REQ["barrier"][1]}))
    else:
        nom, ref = REQ["ncap_nominal_kmh"]
        if abs(t.clsspd - nom) > POLICY["ncap_speed_tol_kmh"]:
            out.append(Finding("C1_conditions", "REVIEW",
                               f"Speed {t.clsspd} km/h deviates {t.clsspd - nom:+.2f} km/h from nominal {nom}",
                               {"ref": ref}))
    return out


# ---------------------------------------------------------------- C2 channel copies
def fingerprints(t: Test, sig: Signals) -> dict[int, str]:
    """Hash of the standardized signal: equal for exact and affine (scaled/offset/negated) copies."""
    fp = {}
    for ch in t.channels:
        if ch.sentyp == "TB":
            continue
        _, v = sig.get(ch)
        sd = float(np.std(v))
        if sd < 1e-12:
            continue
        z = (v - np.mean(v)) / sd
        if z[np.argmax(np.abs(z))] < 0:
            z = -z  # sign-normalize so a negated (mirrored) copy hashes the same
        fp[ch.curno] = hashlib.sha1(np.round(z, 4).tobytes()).hexdigest()
    return fp


def check_channel_copies(t: Test, sig: Signals) -> list[Finding]:
    out: list[Finding] = []
    groups: dict[int, list[tuple[Channel, np.ndarray]]] = {}
    for ch in t.channels:
        if ch.sentyp == "TB":
            continue
        _, v = sig.get(ch)
        sd = float(np.std(v))
        if sd < 1e-12:
            if not _ok_status(ch):
                continue  # the lab already marked this channel as failed
            out.append(Finding("C2_channel_copy", "REVIEW", f"Channel {ch.curno} ({ch.inscom}) is flat (no signal)",
                               {"curno": ch.curno}))
            continue
        groups.setdefault(len(v), []).append((ch, (v - v.mean()) / sd))
    for n, items in groups.items():
        if len(items) < 2:
            continue
        Z = np.vstack([z for _, z in items])
        C = (Z @ Z.T) / n
        iu = np.triu_indices(len(items), 1)
        hits = np.where(np.abs(C[iu]) >= POLICY["near_dup_corr_other_pos"])[0]
        for h in hits:
            a, b = items[iu[0][h]][0], items[iu[1][h]][0]
            r = float(C[iu[0][h], iu[1][h]])
            ev = {"curno_a": a.curno, "curno_b": b.curno, "r": r}
            if abs(r) >= POLICY["dup_corr"]:
                out.append(Finding("C2_channel_copy", "FAIL",
                                   f"Channel {b.curno} ({b.inscom}) is an {'inverted ' if r < 0 else ''}copy of "
                                   f"channel {a.curno} ({a.inscom}), r={r:.6f}; two sensors cannot record "
                                   f"identical noise", ev))
            elif _pos(a) != _pos(b):
                out.append(Finding("C2_channel_copy", "REVIEW",
                                   f"Channel {b.curno} ({b.inscom}) is near-identical to channel {a.curno} "
                                   f"({a.inscom}) at another position, r={r:.6f}", ev))
    return out


# ---------------------------------------------------------------- C3 instruments
def check_instruments(t: Test) -> list[Finding]:
    out: list[Finding] = []
    by_sn: dict[str, list[Channel]] = {}
    sensors = [c for c in t.channels if c.sentyp != "TB"]  # TB = time-base channel, not a sensor
    missing = [c.curno for c in sensors if c.caldat is None]
    after = [c for c in sensors if c.caldat and t.tstdat and c.caldat > t.tstdat]
    old = [c for c in sensors if c.caldat and t.tstdat and c.caldat <= t.tstdat
           and (t.tstdat - c.caldat).days > POLICY["cal_max_age_days"]]
    for ch in sensors:
        if ch.serial:
            by_sn.setdefault(ch.serial, []).append(ch)
    if missing:
        out.append(Finding("C3_instrument", "REVIEW", f"{len(missing)} channel(s) without a calibration date",
                           {"curnos": missing}))
    if after:
        dates = sorted({str(c.caldat) for c in after})
        if len(after) == len(sensors) and len(dates) == 1:
            out.append(Finding("C3_instrument", "REVIEW",
                               f"All {len(after)} channels carry one calibration date {dates[0]}, after the test "
                               f"date {t.tstdat}: the record does not show a pre-test calibration (date field may "
                               f"hold a processing date)", {"curnos": [c.curno for c in after]}))
        else:
            out.append(Finding("C3_instrument", "FAIL",
                               f"{len(after)} channel(s) calibrated after the test date {t.tstdat}: "
                               + "; ".join(f"{c.curno} {c.inscom} ({c.caldat})" for c in after[:5]),
                               {"curnos": [c.curno for c in after]}))
    if old:
        out.append(Finding("C3_instrument", "INFO",
                           f"{len(old)} channel(s) calibrated more than {POLICY['cal_max_age_days']} days before "
                           f"the test (oldest {max((t.tstdat - c.caldat).days for c in old)} d); compare with the "
                           f"lab's calibration interval", {"curnos": [c.curno for c in old]}))
    for sn, chs in by_sn.items():
        # one multi-axis transducer legitimately has one S/N for several axes at the same place
        places = {_pos(c) for c in chs}
        if len(places) > 1:
            desc = "; ".join(f"{c.curno} {c.inscom}" for c in chs)
            barrier = all(c.senloc == "NA" and c.sentyp == "LC" for c in chs)
            # v2: on barrier load-cell walls the S/N field may name a module, not a cell
            out.append(Finding("C3_instrument", "INFO" if barrier else "FAIL",
                               f"Sensor S/N {sn} recorded at {len(places)} different positions in one test: {desc}",
                               {"serial": sn, "curnos": [c.curno for c in chs]}))
    return out


# ---------------------------------------------------------------- C4 vehicle
def vin_check_digit(vin: str) -> str | None:
    if len(vin) != 17 or any(c not in VIN_VAL for c in vin):
        return None
    r = sum(VIN_VAL[c] * w for c, w in zip(vin, VIN_W)) % 11
    return "X" if r == 10 else str(r)


def check_vehicle(t: Test) -> list[Finding]:
    out: list[Finding] = []
    vin = t.vin.upper()
    cd = vin_check_digit(vin)
    if cd is None:
        out.append(Finding("C4_vehicle", "FAIL", f"VIN '{t.vin}' is not a valid 17-character VIN",
                           {"ref": REQ["vin_check_digit"][1]}))
    else:
        if vin[8] != cd:
            out.append(Finding("C4_vehicle", "FAIL", f"VIN {vin}: check digit is '{vin[8]}', should be '{cd}'",
                               {"ref": REQ["vin_check_digit"][1]}))
        if t.year and vin[6].isalpha() and 2010 <= t.year <= 2039:
            exp = YEAR_CODES[t.year - 2010]
            if vin[9] != exp:
                out.append(Finding("C4_vehicle", "FAIL",
                                   f"VIN year code '{vin[9]}' does not match model year {t.year} (expects '{exp}')",
                                   {"ref": REQ["vin_year_code"][1]}))
    if "PRODUCTION" not in t.modind.upper():
        out.append(Finding("C4_vehicle", "REVIEW", f"Test vehicle is '{t.modind}', not a production vehicle"))
    return out


# ---------------------------------------------------------------- C5 reported vs raw
def _triad(t: Test, loc: str, att: str) -> dict[str, Channel]:
    atts = HEAD if att in HEAD else {att}
    return {c.axis: c for c in t.channels
            if c.senloc == loc and c.senatt in atts and c.sentyp == "AC" and c.chstat in ("P", "PRIMARY")
            and c.axis in ("XL", "YL", "ZL")}


def _resultant(sig: Signals, tri: dict[str, Channel], cfc_class: float):
    ts = [sig.get(tri[a]) for a in ("XL", "YL", "ZL")]
    n = min(len(x[0]) for x in ts)
    t0 = ts[0][0][:n]
    dt = float(np.median(np.diff(t0)))
    res = np.sqrt(sum(S.cfc(v[:n], dt, cfc_class) ** 2 for _, v in ts))
    return t0, res, n, max(len(x[0]) for x in ts)


def check_reported_values(t: Test, sig: Signals) -> list[Finding]:
    out: list[Finding] = []
    for o in t.occupants:
        who = {"01": "driver", "02": "passenger"}.get(o.loc, o.loc)
        tri = _triad(t, o.loc, "HDCG")
        reported = o.hic not in (None, 0.0) or (o.t1 or 0) > 0
        if not reported:
            out.append(Finding("C5_reported", "INFO", f"{who}: HIC not reported"))
        elif len(tri) < 3:
            out.append(Finding("C5_reported", "REVIEW", f"{who}: HIC reported but head triad incomplete"))
        elif not all(_time_ok(sig, c) for c in tri.values()):
            badt = [c for c in tri.values() if not _time_ok(sig, c)]
            out.append(Finding("C5_reported", "REVIEW",
                               f"{who}: reported HIC {o.hic:g} cannot be reproduced: channel {badt[0].curno} "
                               f"({badt[0].inscom}) has no valid time base", {"curnos": [c.curno for c in badt]}))
        else:
            bad = [c for c in tri.values() if not _ok_status(c)]
            tt, res, n, nmax = _resultant(sig, tri, 1000)
            if n < nmax:
                out.append(Finding("C5_reported", "REVIEW",
                                   f"{who}: reported HIC {o.hic:g} is computed on head data that end at "
                                   f"{tt[-1]*1000:.0f} ms (one axis is shorter than the others), so it is not a "
                                   f"valid result", {"curnos": [c.curno for c in tri.values()]}))
            elif bad:
                out.append(Finding("C5_reported", "REVIEW",
                                   f"{who}: reported HIC {o.hic:g} uses head data the lab flagged "
                                   f"'{bad[0].dastat}' ({bad[0].inscom}); confirm the flagged part does not drive "
                                   f"the result", {"curnos": [c.curno for c in bad]}))
            win = (o.t2 or 0) - (o.t1 or 0)
            lim, ref = REQ["hic15_window_ms"]
            metric = "HIC15"
            if lim + 0.1 + 1e-6 < win <= REQ["hic36_window_ms"][0] + 0.1 + 1e-6 and t.year and t.year < 2011:
                # v2: older protocols report HIC36 (S6.2(a)); recompute that metric instead
                lim, ref = REQ["hic36_window_ms"]
                metric = "HIC36"
                out.append(Finding("C5_reported", "INFO", f"{who}: reported HIC is {metric} (window {win:.1f} ms); "
                                   f"confirm the protocol edition", {"ref": ref}))
            if win > lim + 0.1 + 1e-6:  # two values rounded to 0.1 ms: allow 0.1 ms
                out.append(Finding("C5_reported", "FAIL",
                                   f"{who}: reported HIC window {o.t1}-{o.t2} ms = {win:.1f} ms exceeds {lim:g} ms",
                                   {"ref": ref}))
            h, t1, t2 = S.hic(tt, res, lim / 1000)  # lim is the metric's window
            tol = max(POLICY["hic_rel_tol"] * (o.hic or 0), POLICY["hic_abs_tol"])
            ev = {"reported": [o.hic, o.t1, o.t2], "recomputed": [round(h, 1), round(t1, 1), round(t2, 1)]}
            if abs(h - (o.hic or 0)) > tol:
                out.append(Finding("C5_reported", "FAIL",
                                   f"{who}: reported {metric} {o.hic:g} vs {h:.0f} recomputed from raw head data "
                                   f"(CFC1000)", ev))
            elif (o.t1 is not None and abs(t1 - o.t1) > POLICY["hic_time_tol_ms"]) or \
                    (o.t2 is not None and abs(t2 - o.t2) > POLICY["hic_time_tol_ms"]):
                out.append(Finding("C5_reported", "REVIEW",
                                   f"{who}: HIC value matches but window {o.t1}-{o.t2} ms differs from recomputed "
                                   f"{t1:.1f}-{t2:.1f} ms", ev))
        ctri = _triad(t, o.loc, "CHST")
        if o.clip3m and len(ctri) == 3 and all(_time_ok(sig, c) for c in ctri.values()):
            tt, res, _, _ = _resultant(sig, ctri, 180)
            c3 = S.clip3ms(tt, res)
            if abs(c3 - o.clip3m) > POLICY["clip_abs_tol_g"]:
                out.append(Finding("C5_reported", "FAIL",
                                   f"{who}: reported chest 3 ms clip {o.clip3m:g} g vs {c3:.1f} g recomputed (CFC180)",
                                   {"reported": o.clip3m, "recomputed": round(c3, 1)}))
    return out


# ---------------------------------------------------------------- C6 delta-V plausibility
def check_delta_v(t: Test, sig: Signals) -> list[Finding]:
    floor = [c for c in t.channels if c.senatt in ("FLLR", "FLRR") and c.axis in ("XG", "XL")
             and c.sentyp == "AC" and c.chstat in ("P", "PRIMARY") and _time_ok(sig, c) and _ok_status(c)]
    if not floor or t.clsspd is None:
        return [Finding("C6_delta_v", "INFO", "No floorpan X accelerometer; delta-V check skipped")]
    out = []
    dvs = []
    for c in floor:
        tt, v = sig.get(c)
        dv = S.delta_v_kmh(tt, v)
        dvs.append(float(-dv.min()))
    dv = float(np.median(dvs))
    if dv < t.clsspd:  # physics: at a rigid barrier the vehicle loses at least its impact speed
        out.append(Finding("C6_delta_v", "FAIL",
                           f"Floorpan delta-V {dv:.1f} km/h is below the reported closing speed {t.clsspd} km/h; "
                           f"a vehicle hitting a rigid barrier must lose at least its impact speed",
                           {"delta_v": round(dv, 1), "clsspd": t.clsspd}))
    return out


# ---------------------------------------------------------------- C7 data format
def check_format(t: Test, sig: Signals) -> list[Finding]:
    out = []
    for ch in t.channels:
        tt, _ = sig.get(ch)
        # EV5 headers count NLP inclusively, the JSON export exclusively: accept both conventions
        if ch.nfp is not None and ch.nlp is not None and len(tt) not in (int(ch.nlp - ch.nfp + 1), int(ch.nlp - ch.nfp)):
            out.append(Finding("C7_format", "FAIL",
                               f"Channel {ch.curno}: {len(tt)} points but header says {int(ch.nlp - ch.nfp + 1)}",
                               {"curno": ch.curno}))
        if ch.delt and len(tt) > 1 and abs(float(np.median(np.diff(tt))) * 1e6 - ch.delt) > 0.5:
            out.append(Finding("C7_format", "FAIL", f"Channel {ch.curno}: time step differs from header DELT"))
        if not _ok_status(ch):
            out.append(Finding("C7_format", "INFO", f"Channel {ch.curno} data status '{ch.dastat}': {ch.inscom}",
                               {"curno": ch.curno}))
    return out


def run_all(t: Test, sig: Signals | None = None) -> list[Finding]:
    sig = sig or Signals(t)
    return (check_conditions(t) + check_channel_copies(t, sig) + check_instruments(t) + check_vehicle(t)
            + check_reported_values(t, sig) + check_delta_v(t, sig) + check_format(t, sig))
