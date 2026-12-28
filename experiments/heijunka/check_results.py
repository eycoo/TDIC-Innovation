"""Check the frozen paired study and web figures without running the simulator."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / 'results' / 'paired'
WEB = HERE.parents[1] / 'web' / 'heijunka' / 'evidence.json'
OURS, CONTROL = 'HEIJUNKA+', 'hybrid_long'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def check(ok, label):
    if not ok:
        raise SystemExit(f'FAIL: {label}')


def close(actual, expected, label):
    np.testing.assert_allclose(actual, expected, rtol=1e-11, atol=1e-10,
                               equal_nan=False, err_msg=label)


def verify_hashes(hashes):
    files = {p.name for p in OUT.iterdir() if p.suffix in ('.npz', '.json', '.tsv')}
    check(files - {'summary.json'} == hashes.keys(), 'paired archive inventory')
    for name, expected in hashes.items():
        check(sha256((OUT / name).read_bytes()).hexdigest() == expected, f'SHA-256 mismatch: {name}')
    print(f'Checked SHA-256 for {len(hashes)} archived files.')


def load_panel(name, layouts, summary, protocol):
    with np.load(OUT / f'{name}.npz') as panel:
        ids, values, methods = panel['ids'], panel['values'], panel['methods'].tolist()
        expected = np.asarray(layouts)[:, None] * 10 + np.arange(10)
        np.testing.assert_array_equal(ids, expected.ravel(), err_msg=name)
        check(values.shape == (len(ids), len(methods), len(summary['order']))
              and np.isfinite(values).all(), f'{name} metrics')
        check(len(ids) * len(methods) == summary['checks'][name], f'{name} schedules')
        if name not in ('crossovers', 'numerics'):
            check(panel['metrics'].tolist() == summary['order'], f'{name} metric order')
            counts = panel['counts']
            check(counts.shape == (*values.shape[:2], protocol['draws']), f'{name} draws')
            close(counts.mean(axis=2), values[:, :, 0], f'{name} handoffs from draws')
        lengths = panel['lengths'] if 'lengths' in panel else None
    return ids, lengths, dict(zip(methods, values.transpose(1, 0, 2)))


def winner(panel, saved, metrics):
    scores = {name: dict(zip(metrics, x.mean(0))) for name, x in panel.items()}
    check(scores.keys() == saved.keys(), 'development candidates')
    for name, row in scores.items():
        close(list(row.values()), [saved[name][m] for m in metrics], f'development {name}')
    greedy = scores['---']
    allowed = (name for name, row in scores.items() if row['nominal'] <= greedy['nominal']
               and row['open_nominal'] <= greedy['open_nominal'])
    return min(allowed, key=lambda name: (scores[name]['events'], scores[name]['nominal'], name))


def demand_keys(name, ids, lengths):
    # Fresh orders reuse public case IDs. A sorted schedule recovers the order mix.
    with np.load(OUT / f'{name}.npz') as panel:
        plans = panel['sequence']
    plans.sort(axis=2)
    check(np.all(plans == plans[:, :1]), f'{name} demand shared across methods')
    np.testing.assert_array_equal((plans[:, 0] >= 0).sum(axis=1), lengths, err_msg=name)
    return [(layout, plan.tobytes()) for layout, plan in zip(ids // 10, plans[:, 0])]


def handoff_intervals(delta, ids, lengths):
    # Keep all ten orders together and preserve the number of layouts per length.
    order = ids[::10].argsort()
    clusters = delta.reshape(-1, 10, 2).mean(axis=1)[order]
    strata = lengths[::10][order]
    rng = np.random.default_rng(7991)
    boot = np.zeros((10_000, 2))
    for size in np.unique(strata):
        rows = np.flatnonzero(strata == size)
        draws = rng.choice(rows, (len(boot), len(rows)))
        boot += clusters[draws].sum(axis=1) / len(clusters)
    return np.quantile(boot, [.025, .975], axis=0).T


def verify_table(name, ids, lengths, panel, summary):
    report = summary[name]
    metrics = summary['order']
    n = len(np.unique(ids // 10))
    check((len(ids), n) == (report['n'], report['layouts']), f'{name} cases and layouts')
    check(panel.keys() == report['by_method'].keys(), f'{name} methods')
    for method, values in panel.items():
        row = report['by_method'][method]
        for group, mask in [('all', slice(None)), ('small', lengths <= 25), ('large', lengths >= 100)]:
            close(values[mask].mean(0), [row[group][m] for m in metrics], f'{name} {method} {group}')
        for size in np.unique(lengths):
            close(values[lengths == size, :4].mean(0), row['by_length'][str(size)], f'{name} {method} T={size}')
        close(np.quantile(values[:, -1], [.5, .95, 1]), row['latency_median_p95_max_ms'], f'{name} {method} latency')
    for method, pair in report['paired'].items():
        diff = panel[OURS][:, :-1] - panel[method][:, :-1]
        events = diff[:, 0]
        close(diff.mean(0), pair['mean_delta'], f'{name} vs {method} deltas')
        close(-100 * events.mean() / panel[method][:, 0].mean(), pair['reduction_pct'], f'{name} vs {method} reduction')
        wtl = [int(op(events, 0).sum()) for op in (np.less, np.equal, np.greater)]
        check(wtl == pair['wtl_events'], f'{name} vs {method} wins/ties/losses')
    cols = [metrics.index(key) for key in ('events', 'open_events')]
    delta = panel[OURS][:, cols] - panel[CONTROL][:, cols]
    ci = handoff_intervals(delta, ids, lengths)
    pair = report['paired'][CONTROL]
    close(ci, np.asarray(pair['ci95'])[cols], f'{name} handoff intervals')
    print(f"{name}: {len(ids)} cases, {n} layouts, {len(panel)} methods; "
          f"closed {delta[:, 0].mean():+.4f}, open {delta[:, 1].mean():+.4f}, closed W/T/L {pair['wtl_events']}")
    return ci


def main():
    summary = read_json(OUT / 'summary.json')
    hashes = summary['hashes']
    verify_hashes(hashes)
    lock, protocol = (read_json(OUT / f'{name}.json') for name in ('lock', 'protocol'))
    for filename, expected in protocol['files'].items():
        check(sha256((HERE / filename).read_bytes()).hexdigest() == expected, f'Changed study source: {filename}')
    split = protocol['split']
    layouts = sorted(split['fit'] + split['dev'] + split['test'])
    check(len(set(layouts)) == len(layouts), 'overlapping layout splits')

    def load(name, keys=split['test']):
        return load_panel(name, keys, summary, protocol)

    check(lock['protocol'] == hashes['protocol.json'], 'locked protocol')
    picks = []
    for name, table in [('grid', 'grid'), ('components', 'combinations')]:
        check(lock['data'][name] == hashes[f'{name}.npz'], f'locked {name}')
        _, _, panel = load(name, split['dev'])
        picks.append(winner(panel, lock[table], summary['order']))
    grid, arm = picks
    check(grid == lock['grid_pick'] and arm == lock['selected'] == summary['selected'], 'development selection')
    coeff = protocol['sweep'][grid]
    check(coeff == lock['coefficients'] and coeff | protocol['surgery'][arm] == lock['parameters']
          == summary['parameters'], 'locked search parameters')
    print(f'Development selection: {grid}, {arm}.')

    def verify_arms(name, table):
        _, _, panel = load(name)
        check(panel.keys() == table.keys(), f'{name} arms')
        for method, values in panel.items():
            close(values.mean(0), table[method], f'{name} {method}')
        return panel

    factors = verify_arms('holdout_factors', summary['surgery'])
    verify_arms('crossovers', summary['cross'])
    verify_arms('numerics', read_json(OUT / 'numerics.json')['arms'])
    check([row['seed'] for row in summary['seeds']] == protocol['seeds'], 'search seeds')
    for i, row in enumerate(summary['seeds'], 1):
        panel = factors if i == 1 else load(f'seed{i}')[2]
        close(panel[OURS].mean(0), row['mean'], f'seed {i}')
    print(f"Checked {len(factors)} holdout arms, crossovers, numerical ablations and {len(summary['seeds'])} seeds.")

    print(f'Mean handoff deltas ({OURS} minus {CONTROL}):')
    ids, lengths, public = load('public', layouts)
    verify_table('public', ids, lengths, public, summary)
    keep = np.isin(ids // 10, split['test'])
    verify_table('test', ids[keep], lengths[keep], {m: x[keep] for m, x in public.items()}, summary)
    first = {}
    for i, key in enumerate(demand_keys('public', ids, lengths)):
        first.setdefault(key, i)
    check(len(first) == summary['unique']['n'], 'distinct public orders')
    rows = list(first.values())
    for method, values in public.items():
        close(values[rows, 0].mean(), summary['unique']['events'][method], f'unique {method}')

    ids, lengths, fresh = load('fresh')
    new = set(demand_keys('fresh', ids, lengths))
    check(len(new) == len(ids) and new.isdisjoint(first), 'repeated fresh demand')
    ci = verify_table('fresh', ids, lengths, fresh, summary)
    web = read_json(WEB)
    check(web['case_set'] == 'fresh' and web['source'] == (OUT / 'summary.json').relative_to(HERE.parents[1]).as_posix(),
          'web evidence source')
    check((web['schedules'], web['layouts'], web['scenarios']) ==
          (len(ids), len(np.unique(ids // 10)), protocol['draws']), 'web case counts')
    for i, key in enumerate(('events', 'open_events')):
        for method in (OURS, CONTROL):
            close(fresh[method][:, summary['order'].index(key)].mean(), web['mean'][method][key], f'web {key} {method}')
        close(ci[i], web['ci95_delta'][key], f'web {key} interval')
    print(f'PASS: web means and paired 95% intervals agree; {len(first)} distinct public and {len(new)} new orders.')


if __name__ == '__main__':
    main()
