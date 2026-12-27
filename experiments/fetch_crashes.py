"""Restore the archived cohort IDs, not a new sample from today's catalogue."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'poc/src'))
import fetch_tests


def main():
    records = json.loads((ROOT / 'poc/results/eval_v2.json').read_text(encoding='utf-8'))['clean']
    for name, n in [('tests', 37), ('holdout', 51), ('holdout2', 37)]:
        ids = {k for k, v in records.items() if v['set'] == name}
        if len(ids) != n or not all(k.isdecimal() for k in ids):
            sys.exit(f'Invalid cohort: {name}')
        folder = ROOT / 'poc/data' / name
        folder.mkdir(parents=True, exist_ok=True)
        extra = {p.name for p in folder.iterdir()} - ids
        if extra:
            sys.exit(f'Unexpected entries under {folder}: {sorted(extra)}. Use a clean directory.')
        missing = [k for k in sorted(ids, key=int) if not (folder / k / 'done').is_file()]
        if missing:
            fetch_tests.main(folder, missing)
        missing = [k for k in missing if not (folder / k / 'done').is_file()]
        if missing:
            sys.exit(f'Incomplete {name} exports: {missing}. Rerun to resume.')
        print(f'{name}: {n} complete exports')
    (ROOT / 'build').mkdir(exist_ok=True)


if __name__ == '__main__':
    main()
