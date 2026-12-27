"""Download the catalog of Toyota tests from the NHTSA Crash Test Database API.

Usage: python -I fetch_catalog.py <out_dir> [MAKE]
Writes <out_dir>/catalog_<make>.json (list of test summaries).
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

BASE = "https://nrd.api.nhtsa.dot.gov/nhtsa/vehicle/api/v1/vehicle-database-test-results/by-search"
UA = {"User-Agent": "Mozilla/5.0"}


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main(out_dir: Path, make: str = "TOYOTA") -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    results, page = [], 0
    while True:
        d = get_json(f"{BASE}?vehicleMake={make}&pageNumber={page}")
        batch = d.get("results") or []
        results.extend(batch)
        total = d["meta"]["pagination"]["total"]
        print(f"page {page}: +{len(batch)} -> {len(results)}/{total}", flush=True)
        if not batch or len(results) >= total:
            break
        page += 1
        time.sleep(0.3)
    (out_dir / f"catalog_{make.lower()}.json").write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), *(sys.argv[2:3]))
