"""Run every check on the real (unmodified) tests and save the findings.

Usage: python -I run_clean.py <tests_dir> <out_json>
"""
import json
import sys
import time
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from hg.checks import Finding, Signals, fingerprints, run_all  # noqa: E402
from hg.load import load  # noqa: E402


def main(tests_dir: Path, out: Path) -> None:
    results, fp_index = {}, defaultdict(list)
    for d in sorted(tests_dir.iterdir(), key=lambda p: int(p.name)):
        t0 = time.perf_counter()
        t = load(d)
        sig = Signals(t)
        f = run_all(t, sig)
        for cur, h in fingerprints(t, sig).items():
            fp_index[h].append((t.tstno, cur))
        results[t.tstno] = {"title": t.title, "channels": len(t.channels), "seconds": time.perf_counter() - t0,
                            "findings": [asdict(x) for x in f]}
        print(t.tstno, len(t.channels), "ch", f"{results[t.tstno]['seconds']:.1f}s",
              {lvl: sum(1 for x in f if x.level == lvl) for lvl in ("FAIL", "REVIEW", "INFO")}, flush=True)
    # cross-test provenance: the same signal appearing under two test numbers
    for h, refs in fp_index.items():
        tests = sorted({a for a, _ in refs})
        if len(tests) > 1:
            for a, cur in refs:
                others = [f"{b}/ch{c}" for b, c in refs if b != a]
                results[a]["findings"].append(asdict(Finding(
                    "C8_provenance", "FAIL", f"Channel {cur} is identical to {', '.join(others[:3])}"
                    f"{' ...' if len(others) > 3 else ''} in another test", {"curno": cur, "others": others})))
    out.write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
