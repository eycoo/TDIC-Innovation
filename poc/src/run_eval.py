"""Evaluate HomoloGuard on real tests: findings on unmodified data, and detection of injected cases.

Usage: python -I run_eval.py <out_json> <tests_dir> [<tests_dir> ...]
The first tests_dir is reported as one set; each further dir as its own set.
"""
import json
import sys
import time
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from hg.checks import Finding, Signals, fingerprints, run_all  # noqa: E402
from hg.inject import SCENARIOS, apply  # noqa: E402
from hg.load import load  # noqa: E402


def key(f: Finding) -> tuple:
    return (f.check, f.level, f.message)


def main(out: Path, dirs: list[Path]) -> None:
    tests = {}  # tstno -> (set name, Test, Signals)
    for d in dirs:
        for td in sorted(d.iterdir(), key=lambda p: int(p.name)):
            if (td / "done").exists():
                t = load(td)
                tests[t.tstno] = (d.name, t, Signals(t))
    # global provenance index over every real test
    index = defaultdict(set)
    fps = {}
    for tn, (_, t, sig) in tests.items():
        fps[tn] = fingerprints(t, sig)
        for h in fps[tn].values():
            index[h].add(tn)
        sig.cache.clear()  # keep memory flat; signals are re-read lazily

    def provenance(t, sig) -> list[Finding]:
        out = []
        for cur, h in fingerprints(t, sig).items():
            others = sorted(index.get(h, set()) - {t.tstno})
            if others:
                out.append(Finding("C8_provenance", "FAIL", f"Channel {cur} is identical to a channel in test(s) "
                                   f"{others[:3]}", {"curno": cur, "others": others}))
        return out

    def donor(t, axis):
        # same channel type from another test with the same sampling length (first match, deterministic)
        for tn, (_, o, osig) in tests.items():
            if tn == t.tstno:
                continue
            for c in o.channels:
                if c.senloc == "01" and c.senatt == "HDCG" and c.axis == axis and c.chstat in ("P", "PRIMARY"):
                    tt, v = c.read()
                    ref = [x for x in t.channels if x.senloc == "01" and x.senatt == "HDCG" and x.axis == axis]
                    if ref and len(v) == len(ref[0].read()[0]):
                        return tt, v
        return None

    ctx = {"donor": donor}
    report = {"clean": {}, "injected": defaultdict(lambda: defaultdict(lambda: {"n": 0, "hit": 0, "miss": []}))}
    for tn, (setname, t, sig) in tests.items():
        t0 = time.perf_counter()
        base = run_all(t, sig) + provenance(t, sig)
        secs = time.perf_counter() - t0
        report["clean"][tn] = {"set": setname, "title": t.title, "channels": len(t.channels), "seconds": secs,
                               "findings": [asdict(x) for x in base]}
        base_keys = {key(f) for f in base}
        for sc in SCENARIOS:
            r = apply(sc, t, sig, ctx)
            if r is None:
                continue
            t2, s2 = r
            new = [f for f in run_all(t2, s2) + provenance(t2, s2) if key(f) not in base_keys]
            hit = any(f.check in sc.expect and f.level in ("FAIL", "REVIEW") for f in new)
            cell = report["injected"][setname][sc.sid]
            cell["n"] += 1
            cell["hit"] += int(hit)
            if not hit:
                cell["miss"].append(tn)
        sig.cache.clear()
        print(setname, tn, f"{secs:.1f}s", flush=True)
    out.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), [Path(p) for p in sys.argv[2:]])
