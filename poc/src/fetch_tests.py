"""Download and unpack NHTSA EV exports (signals + metadata JSON) for selected tests.

Usage: python -I fetch_tests.py <out_dir> <testNo> [<testNo> ...]
Each test goes to its own directory: <out_dir>/<testNo>/
"""
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

API = "https://nrd.api.nhtsa.dot.gov/nhtsa/vehicle/api/v1/vehicle-documents/test-no/{}"
UA = {"User-Agent": "Mozilla/5.0"}


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def safe_extract(zip_path: Path, dest: Path) -> int:
    n = 0
    with zipfile.ZipFile(zip_path) as z:
        for m in z.infolist():
            name = Path(m.filename).name  # flatten; drop any directory parts
            if not name or m.is_dir():
                continue
            (dest / name).write_bytes(z.read(m))
            n += 1
    return n


def main(out_dir: Path, test_nos: list[str]) -> None:
    for t in test_nos:
        d = out_dir / t
        if (d / "done").exists():
            print(t, "cached")
            continue
        d.mkdir(parents=True, exist_ok=True)
        try:
            meta = json.loads(fetch(API.format(t)))
            ev = (meta.get("results") or [{}])[0].get("evFiles")
            if not ev:
                print(t, "no EV export")
                continue
            zp = d / "ev.zip"
            zp.write_bytes(fetch(ev))
            n = safe_extract(zp, d)
            zp.unlink()
            (d / "done").write_text("ok")
            print(t, "files:", n, flush=True)
        except Exception as e:  # keep going; report at the end
            print(t, "ERROR", type(e).__name__, e, flush=True)
        time.sleep(0.5)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])
