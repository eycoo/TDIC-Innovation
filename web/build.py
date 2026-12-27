"""Stage the public planner snapshots for a static host, without running the planner."""
import json
from pathlib import Path
from shutil import copyfile

WEB = Path(__file__).resolve().parent
OUT = WEB.parent / 'poc' / 'planner' / 'out'
SITE = WEB.parent / 'build' / 'site'
DRAFT = OUT / 'forms' / 'form_veloz_hev_V__veloz_hev_Q_modellista.json'
ASSETS = ['index.html', 'style.css', 'app.js', 'review.js', 'assets/inter.woff2',
          'assets/Inter-LICENSE.txt', 'assets/transmisi.webp', 'assets/baterai.webp',
          'assets/HomoloGuard-demo.mp4']


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def public_plan(number):
    # Never glob out/: the other three cases are a blind exercise.
    plan = read(OUT / f'plan_S{number}.json')
    if plan['scenario']['id'] != f'S{number}':
        raise ValueError('Unexpected scenario in public snapshot')
    rules, electric, *simulation = plan['results']
    if (rules['id'], electric['id']) != ('ID-PM33', 'ID-PM44') or len(simulation) != 7:
        raise ValueError('Unexpected review groups')
    return {
        'vehicles': [plan[side]['id'] for side in ('ref', 'cand')],
        'example': plan['cand']['hypothetical'],
        'status': rules['status'], 'criteria': rules['items'],
        'dimensions': rules['unclassified'], 'gaps': plan['coverage_gaps'],
        'changes': plan['differences'], 'extra': electric['status'],
        'tests': electric['tests'], 'simulation': simulation,
    }


def build():
    expected = {*ASSETS, 'review.json', 'draf-veloz.docx'}
    if SITE.exists() and any(p.relative_to(SITE).as_posix() not in expected
                             for p in SITE.rglob('*') if p.is_file()):
        raise ValueError('Unexpected files in build/site. Use an empty output directory.')
    plans = [public_plan(i) for i in range(7)]
    draft = read(DRAFT)
    payload = {'plans': plans, 'rows': draft['rows'], 'forms': draft['forms']}
    (SITE / 'assets').mkdir(parents=True, exist_ok=True)
    for name in ASSETS:
        copyfile(WEB / name, SITE / name)
    copyfile(DRAFT.with_suffix('.docx'), SITE / 'draf-veloz.docx')
    (SITE / 'review.json').write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')),
                                     encoding='utf-8')
    print(f'{len(plans)} comparisons and one public draft in {SITE}')


if __name__ == '__main__':
    build()
