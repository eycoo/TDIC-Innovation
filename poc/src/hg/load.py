"""Load one NHTSA test export (JSON or EV5 format) into a common structure.

Both formats carry the same fields in the same order; the JSON export spells
codes out ("HEAD CG"), the EV5 export keeps the short codes ("HDCG").
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import numpy as np

# JSON descriptions -> EV5 codes, for the fields the checks use.
SENLOC = {"LEFT FRONT SEAT": "01", "RIGHT FRONT SEAT": "02", "NOT APPLICABLE": "NA"}
SENATT = {"HEAD CG": "HDCG", "CHEST": "CHST", "FEMUR - LEFT": "FEML", "FEMUR - RIGHT": "FEMR"}
AXIS = {"X - LOCAL": "XL", "Y - LOCAL": "YL", "Z - LOCAL": "ZL", "X - GLOBAL": "XG",
        "Y - GLOBAL": "YG", "Z - GLOBAL": "ZG", "RESULTANT": "RS", "NONE": "NO"}
MODIND = {"P": "PRODUCTION VEHICLE"}
SENTYP = {"ACCELEROMETER": "AC", "LOAD CELL": "LC"}
CHSTAT = {"PRIMARY": "P", "REDUNDANT": "R"}
SENATT.update({"FLOORPAN - LEFT REAR": "FLLR", "FLOORPAN - RIGHT REAR": "FLRR"})


@dataclass
class Channel:
    curno: int
    sentyp: str
    chstat: str
    senloc: str
    senatt: str
    axis: str
    yunits: str
    insman: str
    serial: str | None
    caldat: date | None
    nfp: float | None
    nlp: float | None
    delt: float | None
    dastat: str
    inscom: str
    path: Path

    def read(self) -> tuple[np.ndarray, np.ndarray]:
        a = np.loadtxt(self.path)
        return a[:, 0], a[:, 1]


@dataclass
class Occupant:
    loc: str
    size: str
    hic: float | None
    t1: float | None
    t2: float | None
    clip3m: float | None
    lfem: float | None
    rfem: float | None


@dataclass
class Test:
    tstno: int
    fmt: str
    title: str
    tstdat: date | None
    tsttyp: str
    performer: str
    clsspd: float | None
    impang: float | None
    offset: float | None
    vin: str
    year: int | None
    vehtwt: float | None
    modind: str
    barrier: str
    belted: dict[str, bool] = field(default_factory=dict)  # occloc -> primary restraint is a belt
    occupants: list[Occupant] = field(default_factory=list)
    channels: list[Channel] = field(default_factory=list)


def _num(x):
    if x is None:
        return None
    try:
        s = str(x).strip()
        return float(s) if s not in ("", "None") else None
    except ValueError:
        return None


def _date(x) -> date | None:
    if not x:
        return None
    s = str(x).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%b/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def _serial(insman: str) -> str | None:
    m = re.search(r"SN:\s*(\S+)", insman or "", re.I)
    return m.group(1).upper() if m else None


def load(test_dir: Path) -> Test:
    js = sorted(test_dir.glob("*.json"))
    if js:
        return _load_json(test_dir, js[0])
    ev = sorted(test_dir.glob("*.EV5"))
    if ev:
        return _load_ev5(test_dir, ev[0])
    raise FileNotFoundError(f"no JSON or EV5 metadata in {test_dir}")


def _load_json(d: Path, jf: Path) -> Test:
    r = json.loads(jf.read_text(encoding="utf-8"))["results"][0]
    T, V = r["TEST"], r["VEHICLE"][0]
    B = (r.get("BARRIER") or [{}])[0]
    t = Test(
        tstno=int(T["TSTNO"]), fmt="json", title=T["TITLE"], tstdat=_date(T["TSTDAT"]),
        tsttyp=T["TSTTYPD"], performer=T["TSTPRFD"], clsspd=_num(T["CLSSPD"]),
        impang=_num(T["IMPANG"]), offset=_num(T["OFFSET"]), vin=(V.get("VIN") or "").strip(),
        year=V.get("YEAR"), vehtwt=_num(V.get("VEHTWT")), modind=V.get("MODINDD") or "",
        barrier=B.get("BARRIGD") or "",
    )
    for o in r.get("OCCUPANT") or []:
        t.occupants.append(Occupant(o["OCCLOC"], o.get("DUMSIZD") or "", _num(o.get("HIC")),
                                    _num(o.get("T1")), _num(o.get("T2")), _num(o.get("CLIP3M")),
                                    _num(o.get("LFEM")), _num(o.get("RFEM"))))
    for rs in r.get("RESTRAINT") or []:
        if rs.get("RSTCOM") == "PRIMARY":
            loc = SENLOC.get(rs["OCCLOCD"], rs["OCCLOCD"])
            t.belted[loc] = "BELT" in (rs.get("RSTTYPD") or "")
    files = {int(p.suffix[1:]): p for p in d.glob("*tsv.*") if p.suffix[1:].isdigit()}
    for c in r["INSTRUMENTATION"]:
        n = int(c["CURNO"])
        if n not in files:
            continue
        t.channels.append(Channel(
            n, SENTYP.get(c["SENTYPD"], c["SENTYPD"] or ""), CHSTAT.get(c["CHSTATD"], c["CHSTATD"] or ""),
            SENLOC.get(c["SENLOCD"], c["SENLOCD"] or ""), SENATT.get(c["SENATTD"], c["SENATTD"] or ""),
            AXIS.get(c["AXISD"], c["AXISD"] or ""), c["YUNITSD"] or "", c.get("INSMAN") or "",
            _serial(c.get("INSMAN")), _date(c.get("CALDAT")), _num(c.get("NFP")),
            _num(c.get("NLP")), _num(c.get("DELT")), c.get("DASTATD") or "", c.get("INSCOM") or "", files[n]))
    return t


def _sections(text: str) -> dict[str, list[list[str]]]:
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"-----\s*(\w+)\s*-----", line)
        if m:
            cur = m.group(1)
            out[cur] = []
        elif cur and line.strip() and not line.startswith("#"):
            out[cur].append(line.split("|"))
    return out


def _load_ev5(d: Path, ev: Path) -> Test:
    s = _sections(ev.read_text(encoding="latin-1"))
    T = s["TEST"][0]
    V = s["VEHICLE"][0]
    B = (s.get("BARRIER") or [[""]])[0]
    m = re.search(r"(\d+)", ev.stem)
    if not m:
        raise ValueError(f"no test number in {ev.name}")
    tstno = int(m.group(1))
    t = Test(
        tstno=tstno, fmt="ev5", title=T[1], tstdat=_date(T[3]), tsttyp=T[7], performer=T[4],
        clsspd=_num(T[14]), impang=_num(T[15]), offset=_num(T[16]), vin=V[6].strip(),
        year=int(V[3]) if V[3].strip().isdigit() else None, vehtwt=_num(V[10]),
        modind=MODIND.get(V[18].strip(), V[18].strip()), barrier=B[0],
    )
    for o in s.get("OCCUPANT") or []:
        # OCCLOC=1, DUMSIZ=8, HIC..RFEM = 32..37 (same order as the JSON export)
        t.occupants.append(Occupant(o[1], o[8], _num(o[32]), _num(o[33]), _num(o[34]),
                                    _num(o[35]), _num(o[36]), _num(o[37])))
    for rs in s.get("RESTRAINT") or []:
        if rs[-1].strip() == "PRIMARY":
            t.belted[rs[1]] = rs[3] in ("3PT", "2PT", "4PT", "5PT", "LAP", "SHL")
    files = {int(p.suffix[1:]): p for p in d.iterdir() if p.suffix[1:].isdigit()}
    for c in s["INSTRUMENTATION"]:
        n = int(c[1])
        if n not in files:
            continue
        t.channels.append(Channel(
            n, c[2], c[18].strip(), c[3], c[4], c[5], c[7], c[9], _serial(c[9]), _date(c[10]), _num(c[14]),
            _num(c[15]), _num(c[16]), c[17].strip(), c[19].strip() if len(c) > 19 else "", files[n]))
    return t
