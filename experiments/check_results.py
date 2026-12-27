"""Replay the public planner, then reconcile recorded evidence with the v5 workbook."""
import argparse
import csv
import hashlib
import json
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
PLANNER = ROOT / 'poc/planner'
OUT = PLANNER / 'out'
SUBMISSION = ROOT / 'submission'
BUILD = ROOT / 'build/public'
PUBLIC = [f'S{i}' for i in range(7)]
sys.path.insert(0, str(PLANNER))
import extract_rules as ai
import photo_slots
from hp.report import LABEL


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def check(condition, message):
    if not condition:
        raise SystemExit(f'FAIL: {message}')


def run(script, *args):
    subprocess.run([sys.executable, '-IB', '-X', 'utf8', PLANNER / script, *args], check=True)


def hashes(manifest, folder, suffixes):
    verified = set()
    for line in manifest.read_text(encoding='utf-8').splitlines():
        expected, name = line.split('  ', 1)
        path = folder / name
        if path.suffix in suffixes:
            check(path.is_file(), f'missing {name}; see sources/INDEX.md')
            check(hashlib.sha256(path.read_bytes()).hexdigest() == expected, f'changed {name}')
            verified.add(name)
    return verified


def replay(sources):
    specs = PLANNER / 'specs'
    if sources:
        files = hashes(ROOT / 'sources/inputs.sha256', sources, {'.json', '.pdf'})
        check(len(files) == 18, 'expected six Toyota records and twelve regulation PDFs')
        specs = BUILD / 'specs'
        run('build_specs.py', sources, specs)
        for original in (PLANNER / 'specs').glob('*.json'):
            check(read(original) == read(specs / original.name), f'spec changed: {original.name}')
    scenarios = [s for s in read(PLANNER / 'scenarios.json') if s['id'] in PUBLIC]
    check([s['id'] for s in scenarios] == PUBLIC, 'wrong public scenario list')
    public = BUILD / 'scenarios.json'
    public.write_text(json.dumps(scenarios, indent=2), encoding='utf-8')
    run('run_planner.py', '--specs', specs, '--rules', PLANNER / 'rules', '--scenarios', public,
        '--out', BUILD, *(['--sources', sources] if sources else []))
    plans = {}
    for sid in PUBLIC:
        name = f'plan_{sid}.json'
        plan = read(BUILD / name)
        check(plan == read(OUT / name), f'{sid} differs from the recorded plan')
        check(len(plan['results']) == 9, f'{sid}: incomplete rule groups')
        plans[sid] = plan
    # Compare the entire HTML except the run-specific metadata paragraph (clock, page count and date).
    def report(path):
        lines = path.read_text(encoding='utf-8').splitlines()
        return [line for line in lines if not line.startswith('<p class="small">7 skenario &middot;')]
    check(report(BUILD / 'report.html') == report(SUBMISSION / 'HomoloGuard_demo.html'), 'demo content differs')
    s4 = plans['S4']
    run('prepare.py', '--std', specs / (s4['ref']['id'] + '.json'), '--var', specs / (s4['cand']['id'] + '.json'),
        '--out', BUILD / 'forms')
    form = Path('forms/form_veloz_hev_V__veloz_hev_Q_modellista.json')
    check(read(BUILD / form) == read(OUT / form), 'draft values or provenance differ')
    if sources:
        run('impact_estimate.py', '--sources', sources, '--out', BUILD / 'impact', '--report', BUILD / 'report.html')
        check(read(BUILD / 'impact/impact.json') == read(OUT / 'impact/impact.json'), 'historical model differs')
    return plans, read(BUILD / form)


def requests(plan, domestic):
    keys = []
    for rule in plan['results']:
        if domestic and not rule['id'].startswith('ID-'):
            continue
        for item in rule.get('items', []):
            if item['status'] == 'UNKNOWN':
                keys.extend(f['field'] for f in item['fields'] if f['ref'] is None or f['cand'] is None)
        keys.extend(t['data_needed'] for t in rule.get('tests', []) if t.get('data_needed'))
    if not domestic:
        check(sorted(set(keys)) == plan['data_requests'], 'missing-parameter list disagrees with planner')
    return len(keys), len(set(keys))


def workbook_checks(book, plans, form):
    summary = book['Ringkasan']
    totals = Counter()
    expected = [(6, 16), (1, 15), (3, 15), (0, 14)]
    for i in range(1, 5):
        plan = plans[f'S{i}']
        check(not any(plan[k]['hypothetical'] for k in ('ref', 'cand')), 'hypothetical pair in impact table')
        principal = Counter(item['status'] for item in plan['results'][0]['items'] if item['class'] == 'main')
        check((principal['DIFF'], principal['UNKNOWN']) == expected[i - 1], f'S{i}: principal criteria')
        counts = requests(plan, True) + requests(plan, False)
        check(counts == tuple(c.value for c in summary[i + 4][2:6]), f'S{i}: workbook list counts differ')
        totals.update(dict(enumerate(counts)))
    check([totals[i] for i in range(4)] == [96, 94, 165, 124], 'list sizes')
    cells = [(state, cell) for group in form['rows'].values() for row in group
             for state, cell in zip(row['status'], row['cells'], strict=True)]
    origins = Counter(c['label'] for state, c in cells if state == 'filled')
    chars = sum(len(c['text']) for state, c in cells if state == 'filled' and c['label'] == 'V')
    need = sum(s != 'na' for s, _ in cells)
    check((need, origins, chars) == (127, {'V': 32, 'H': 1, 'I': 5}, 349), 'form coverage or character count')
    check(summary['C17'].value == need and summary['D17'].value == sum(origins.values())
          and abs(summary['C21'].value - chars * .28) < 1e-6, 'workbook form totals')
    check(book['Pilot']['B26'].value == round(24 * 3 * 18423 * 1.2), 'prototype budget')
    for name, area in [('Pilot', 'B5:B13'), ('Protokol C', 'E8:G61')]:
        check(all(c.value is None for row in book[name][area] for c in row), f'{name}: unexpected personal inputs')
    rows = [(sid, r['id'], LABEL[r['status']][0]) for sid in PUBLIC[1:] for r in plans[sid]['results']]
    check(rows == [(r[0].value, r[1].value, r[3].value) for r in book['Protokol C']['A8:D61']], 'expert review rows')
    times = [c.value for (c,) in book['Mesin']['B5:B55']]
    check(statistics.median(times) == book['Pengujian']['B18'].value, 'timing median')
    print(f'V5: ID 96 -> 94; combined 165 -> 124; draft 38/127; recorded median {statistics.median(times):.4f} ms')


def model_checks(book, sources):
    reference = ai.gold(PLANNER / 'rules')
    columns = ['gold', 'gold_found', 'extracted', 'quotes_verbatim', 'kind_checked', 'kind_agree',
               'fields_checked', 'fields_agree']
    total = Counter()
    for target in ai.TARGETS:
        name = target['id']
        row = read(OUT / f'extract/image/{name}.json')
        text = ''
        if sources:
            pdf, = sources.glob(target['source'] + '_*/*.pdf')
            with ai.fitz.open(pdf) as doc:
                text = ai.norm(' '.join(str(p.get_text('text')) for p in doc))
        actual = ai.score(name, row['criteria'], reference[name], text)
        for key, value in actual.items():
            if not sources and key in ('quotes_verbatim', 'quotes_not_found'):
                continue  # Verbatim matching requires the original PDF, not the model's text.
            check(value == row['score'][key], f'{name}: {key}')
        total.update({k: row['score'][k] for k in columns})
    check([total[k] for k in columns] == [59, 55, 90, 86, 24, 23, 55, 50]
          == [c.value for c in book['Protokol B'][14][1:9]], 'Protocol B totals')
    labels = ROOT / 'sources/PHOTO01_commons_toyota_views/labels.csv'
    with labels.open(encoding='utf-8-sig', newline='') as fh:
        views = {r['file']: r['view'] for r in csv.DictReader(fh) if not r['excluded']}
    photos = [json.loads(x) for x in (OUT / 'photos/answers.jsonl').read_text(encoding='utf-8').splitlines()]
    check(len(photos) == len(views) == 43 and {r['file']: r['view'] for r in photos} == views, 'photo selection')
    for photo in photos:
        for model in photo_slots.MODELS:
            scores = photo[model + '_scores']
            check(max(scores, key=scores.get) == photo[model], f'photo scores: {photo["file"]}')
    stats = photo_slots.summary(photos)
    check(stats == read(OUT / 'photos/photo_slots.json')['summary'] and stats['siglip']['correct'] == 39
          and stats['clip']['correct'] == 29, 'photo results')
    print('Protocol B: 55/59 clauses; 86/90 quotes (' + ('rescored from PDFs' if sources else 'archived') + ')')
    print('Photo labels: SigLIP 39/43, CLIP 29/43')


def verify_history():
    folder = ROOT / 'poc/results'
    earlier = set(read(folder / 'clean_findings.json'))
    expected = {'tests': (37, 413, 420), 'holdout': (51, 536, 537), 'holdout2': (37, 375, 379)}
    for filename, sizes in [('eval_dev', {'tests': (37, 380, 420)}),
                            ('eval_final', {'tests': (37, 413, 420), 'holdout': (51, 537, 537)}),
                            ('eval_v2', expected)]:
        results = read(folder / (filename + '.json'))
        clean = results['clean']
        check(set(results['injected']) == set(sizes) == {r['set'] for r in clean.values()}, filename)
        for group, cells in results['injected'].items():
            ids = {k for k, t in clean.items() if t['set'] == group}
            check(len(cells) == 12 and all(c['hit'] + len(c['miss']) == c['n'] and c['n'] <= len(ids)
                  and all(str(m) in ids for m in c['miss']) for c in cells.values()), f'{filename}/{group}: misses')
            counts = len(ids), sum(c['hit'] for c in cells.values()), sum(c['n'] for c in cells.values())
            check(counts == sizes[group] and (group != 'tests' or ids == earlier), f'{filename}/{group}: counts')
        print(f'{filename}: {len(clean)} records, {sum(t["channels"] for t in clean.values())} channels')
    check(sum(t['channels'] for t in clean.values()) == 32288, 'v2 channels')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources', type=Path, help='also verify original PDFs and Toyota API snapshots')
    sources = parser.parse_args().sources
    checked = hashes(SUBMISSION / 'SHA256SUMS', SUBMISSION, {'.pdf', '.pptx', '.html', '.xlsx'})
    check(checked == {p.name for p in SUBMISSION.glob('HomoloGuard*')}, 'submission manifest')
    BUILD.mkdir(parents=True, exist_ok=True)
    plans, form = replay(sources)
    book = load_workbook(SUBMISSION / 'HomoloGuard_bukti_v5.xlsx', data_only=True)
    workbook_checks(book, plans, form)
    model_checks(book, sources)
    verify_history()
    print('All evidence checks passed. Rebuilt files: build/public/')


if __name__ == '__main__':
    main()
