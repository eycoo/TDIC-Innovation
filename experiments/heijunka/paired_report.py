"""Verify saved schedules and draw-level statistics before typesetting the paper."""
from paired_study import (OUT, SEARCH_SEEDS, SCENARIOS, ORDERS, dump, frozen, load, partition,
                          new_orders, checksum)
from paired_eval import METRICS, evaluate
from partial_time import bounds
from benchmark import validate
from concurrent.futures import ThreadPoolExecutor

import numpy as np

FOCUS = ['---', 'hybrid_long', 'RLsto', 'RLsto_sample', 'HEIJUNKA+']


def paired_ci(values, lengths, ids):
    # Resample each stratum of layouts separately. Keep its ten orders and
    # both methods linked. Inference is conditional on the fitted policies.
    unique, start, counts = np.unique(ids//10, return_index=True, return_counts=True)
    assert np.all(counts == 10)
    cluster = np.array([values[(ids//10) == key].mean(0) for key in unique])
    n = len(cluster)
    boot = np.zeros((10000, cluster.shape[1]))
    rng = np.random.default_rng(7991)
    for t in np.unique(lengths):
        locations = np.flatnonzero(lengths[start] == t)
        order = rng.choice(locations, (len(boot),len(locations)))
        for col in range(cluster.shape[1]):
            boot[:, col] += cluster[:, col][order].sum(1) / n
    obs = cluster[:, 0].mean()
    flips = rng.integers(0,2,size=(10000,n), dtype=np.int8)*2-1
    permuted = (flips*cluster[:,0]).mean(1)
    prob = float((1+(np.abs(permuted) >= abs(obs)-1e-12).sum()) / 10001)
    return dict(ci95=np.quantile(boot, [.025,.975], axis=0).T.tolist(),
                p_two_sided_events=prob, mean_delta=values.mean(0).tolist(),
                wtl_events=[int(op(values[:,0], 0).sum()) for op in (np.less,np.equal,np.greater)])


def stats(arr, subset):
    x = arr['values'][subset]
    sizes, ids = arr['lengths'][subset], arr['ids'][subset]
    methods = arr['methods'].tolist()
    ours = methods.index('HEIJUNKA+')
    groups = {'all':np.ones(len(x), bool), 'small':sizes<=25, 'large':sizes>=100}
    report: dict = dict(n=len(x), layouts=len(np.unique(ids//10)), by_method={}, paired={})
    for j, label in enumerate(methods):
        row: dict = {name:dict(zip(METRICS, x[mask,j].mean(0))) for name, mask in groups.items()}
        row['by_length'] = {str(size):x[sizes==size,j,:4].mean(0).tolist() for size in np.unique(sizes)}
        row['latency_median_p95_max_ms'] = np.quantile(x[:,j,-1], [.5,.95,1]).tolist()
        row['nominal_wtl'] = [int(op(x[:,ours,1], x[:,j,1]).sum()) for op in (np.less,np.equal,np.greater)]
        report['by_method'][label] = row
        if label in FOCUS and j != ours:
            d = x[:,ours,:-1] - x[:,j,:-1]
            report['paired'][label] = paired_ci(d, sizes, ids)
            report['paired'][label]['reduction_pct'] = float(-100*d[:,0].mean()/x[:,j,0].mean())
            worst = np.argmax(d[:,0])
            report['paired'][label]['largest_loss'] = dict(case=int(ids[worst]), events=float(d[worst,0]),
                                                           control=float(x[worst,j,0]), final=float(x[worst,ours,0]))
    return report


def audit_case(args):
    case, seq, values, counts, seed, indices = args
    n = int(case.demand.sum())
    if not np.all(seq[:, n:] == -1):
        raise ValueError('Invalid padding')
    plans = np.ascontiguousarray(seq[:, :n], dtype=np.int64)
    validate(plans, case.demand)
    if len(indices):
        pick = plans[indices]
        v, raw = evaluate(case, [(p, 0.) for p in pick], seed)
        np.testing.assert_allclose(v[:, :-1], values[indices,:-1], atol=1.e-9)
        np.testing.assert_array_equal(raw, counts[indices])
        return bounds(pick, case.times, case.length, case.cycle, 32)


def read_panel(file, groups, pool):
    with np.load(OUT/(file+'.npz')) as saved:
        arr = dict(saved)
    methods = arr['methods'].tolist()
    fresh = file == 'fresh'
    subset = file not in ('public', 'grid', 'components')
    cases = groups if not fresh else {k:new_orders(g,ORDERS) for k,g in groups.items()}
    split = partition(groups)
    keys = (split['test'] if subset else (sorted(groups) if file=='public' else split['dev']))
    assert np.array_equal(arr['ids'], [c.key for k in keys for c in cases[k]])
    assert np.array_equal(arr['lengths'], [c.demand.sum() for k in keys for c in cases[k]])
    assert np.isfinite(arr['values']).all() and arr['values'][:,:,-1].max() <= 300000
    indices = [methods.index(i) for i in FOCUS] if file in ('public','fresh') else []
    if 'counts' in arr:
        np.testing.assert_allclose(arr['counts'].mean(axis=2), arr['values'][:,:,0], atol=1.e-10)
        assert arr['metrics'].tolist() == METRICS
    seed = SCENARIOS['fresh' if fresh else 'public']
    rows = [(cases[int(i)//10][int(i)%10], s, x, y, seed, indices)
            for i,s,x,y in zip(arr['ids'], arr['sequence'], arr['values'], arr.get('counts', [None]*len(arr['ids'])))]
    checks = list(pool.map(audit_case, rows))
    if indices:
        arr['bounds'] = np.stack(checks)
    return arr


def overview(data, mask):
    result = stats(data, mask)
    limits = data['bounds'][mask]
    assert np.all(limits[:,:,0] <= limits[:,:,1]+1.e-9) and np.all(limits[:,:,2] <= limits[:,:,3]+1.e-9)
    result['partial_bounds'] = dict(zip(FOCUS, limits.mean(0).tolist()))
    return result


def main():
    groups = load()
    lock = frozen(groups)
    split = partition(groups)
    report: dict = dict(order=METRICS, selected=lock['selected'], parameters=lock['parameters'],
                        checks={}, seeds=[], hashes={}, surgery={})
    factors, holdout = {}, {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for file in ('grid','components','holdout_factors','seed2','seed3','public','fresh','crossovers'):
            data = read_panel(file, groups, pool)
            x, ids, methods = data['values'], data['ids'], data['methods'].tolist()
            report['checks'][file] = int(x.shape[0]*x.shape[1])
            if file in ('grid','components'):
                source = lock['grid' if file=='grid' else 'combinations']
                for key, v in zip(methods, x.mean(0)):
                    np.testing.assert_allclose(v, [source[key][m] for m in METRICS])
            if file == 'holdout_factors':
                report['surgery'] = dict(zip(methods, x.mean(0).tolist()))
                factors = data
            if file in ('holdout_factors', 'seed2', 'seed3'):
                report['seeds'].append(dict(seed=SEARCH_SEEDS[len(report['seeds'])],
                                            mean=x[:,methods.index('HEIJUNKA+')].mean(0).tolist()))
            if file in ('public','fresh'):
                report[file] = overview(data, np.ones(len(ids), bool))
            if file == 'public':
                keep = np.isin(ids//10, split['test'])
                report['test'] = overview(data, keep)
                rows = np.searchsorted(ids, factors['ids'])
                np.testing.assert_array_equal(ids[rows], factors['ids'])
                for name in ('---', 'HEIJUNKA+', 'hybrid_long'):
                    np.testing.assert_array_equal(data['sequence'][rows,methods.index(name)],
                                                  factors['sequence'][:,factors['methods'].tolist().index(name)])
                holdout = {key:data['sequence'][rows,i] for i,key in enumerate(methods)}
                seen = set()
                dedup = []
                for key in ids:
                    c = groups[key//10][key%10]
                    ident = (c.layout, c.demand.tobytes())
                    dedup.append(ident not in seen)
                    seen.add(ident)
                report['unique'] = dict(n=len(seen), events=dict(zip(methods,x[dedup,:,0].mean(0).tolist())))
            if file == 'crossovers':
                np.testing.assert_array_equal(factors['ids'], ids)
                for label in ('greedy','RLsto','hybrid_long','HEIJUNKA+'):
                    np.testing.assert_array_equal(holdout['---' if label=='greedy' else label],
                                                  data['sequence'][:,methods.index(label)])
                report['cross'] = dict(zip(methods, x.mean(0).tolist()))
            print('Validated', file, report['checks'][file], 'schedules', flush=True)
    with np.load(OUT/'numerics.npz') as extra:
        np.testing.assert_array_equal(extra['ids'], factors['ids'])
        np.testing.assert_array_equal(extra['sequence'][:,extra['methods'].tolist().index('ABC/9')],
                                      holdout['HEIJUNKA+'])
        for key, seq in zip(extra['ids'], extra['sequence']):
            c = groups[key//10][key%10]
            validate(seq[:,:c.demand.sum()], c.demand)
        report['checks']['numerics'] = int(np.prod(extra['sequence'].shape[:2]))
    weights = np.load(OUT/'rlsto.npz')
    # Individual episode counters fit in float32; the sum over 216 policies does not.
    counts = weights['stats'][:,0].astype(np.int64)
    assert weights['steps']==50_000_000 and np.array_equal(weights['ids'],sorted(groups))
    assert counts.min() > 0
    report['training'] = dict(policy_count=len(counts), actions_per_policy=int(weights['steps']),
                              episodes=int(counts.sum()), min_episodes=int(counts.min()), max_episodes=int(counts.max()))
    report['hashes'] = {f.name:checksum(f) for f in sorted(OUT.iterdir())
                        if f.suffix in ('.npz','.json','.tsv') and f.name != 'summary.json'}
    dump('summary', report)
    print('Validation complete.', report['training'], flush=True)


if __name__ == '__main__':
    main()
