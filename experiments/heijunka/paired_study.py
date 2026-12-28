"""Reproduce selection, then evaluate frozen plans. Run from the repository root."""
import os
for var in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[var] = '1'

import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from time import perf_counter

import numpy as np

from benchmark import DIGEST, DRAWS, HERE, load, partition
from hybrid import anneal_risk, costs, kernel, polish
from paired_eval import OUT, METRICS, actor_plans, checksum, evaluate, new_orders
from paired_search import BINS, GRID, plan, tables
from search import greedy

SEARCH_SEEDS = (891712, 1370051, 2569713)
SCENARIOS = dict(dev=3811418, public=4128018, fresh=7338055)
ORDERS = 20261229
FACTORS = {''.join(s): dict(use_sa=s[0]=='A', polish=s[1]=='B', pareto=s[2]=='C')
           for s in product('-A', '-B', '-C')}
ARMS = {**FACTORS, 'short': dict(long=False, pareto=True), 'restart': dict(runs=3, pareto=True),
        'open': dict(closed=False), 'stochastic': dict(alpha=0., beta=1., pareto=True)}
GRID_NAMES = {f'{a:g}/{b:g}': dict(alpha=a, beta=b) for a,b in product(GRID, repeat=2)}
FILES = ['paired_eval.py', 'paired_search.py', 'paired_study.py', 'benchmark.py', 'search.py', 'hybrid.py']


def dump(name, obj):
    path = OUT / f'{name}.json'
    path.write_text(json.dumps(obj, indent=2, allow_nan=False)+'\n', encoding='utf8')


def protocol(groups):
    return dict(source=DIGEST, files={f:checksum(HERE/f) for f in FILES}, draws=DRAWS, sigma=10,
                cutoff_s=300, split=partition(groups), seeds=SEARCH_SEEDS, scenarios=SCENARIOS,
                new_demand=ORDERS, bins=BINS, sweep=GRID_NAMES, surgery=ARMS,
                primary='Mean events with mathematical end constraint (8,13), clipping per Algorithm 2. Report open boundary in parallel.',
                gate='Require mean nominal <= Greedy on dev at both boundaries. Minimize closed events, then nominal, then name. Apply to grid first, then component combinations. No reselection.',
                fresh='10 new demand vectors per test layout excluding published vectors. Same physical layouts, not a blind factory or unseen policy test.',
                controls='Archived wave one schedules rescored, Greedy and hybrid_long timed again. New PPO policies trained per layout, only orders excluded from tuning. All methods see common noise.',
                time='CPU wall per case, including recomputed line setup for search; warm Numba, parallel single-thread jobs. Archive times only for archived controls. Training excluded.',
                statistics='Whole-layout paired bootstrap stratified by T, 10000 draws. Sign flip p for primary on each layout mean. No seed selection.')


def run_arm(label, c, data, setup, arm, seed):
    if label == '---':
        start = perf_counter()
        s = greedy(c.demand, c.times, c.length, c.cycle)
        return s, perf_counter()-start
    seq, duration = plan(c, data, seed=seed, **arm)
    return seq, duration + setup


def old_control(c):
    start = perf_counter()
    init = greedy(c.demand, c.times, c.length, c.cycle)
    p, risk = kernel(c)
    s = anneal_risk(init, costs(p, risk), max(2000, 40*len(init))*6, 271226+16*c.key+5)
    return polish(s, p, risk, 6), perf_counter()-start


def do_group(work):
    group, name, config, seed, saved, policy = work
    start = perf_counter()
    data = tables(group[0])
    setup = perf_counter() - start
    rows = []
    for c in group:
        schedules = {label:run_arm(label, c, data, setup, arm, seed+16*c.key)
                     for label, arm in config.items()}
        if name == 'public' or name == 'fresh':
            prior = old_control(c)
            if saved is not None:
                for label, item in saved[c.key].items():
                    if label == 'greedy':
                        np.testing.assert_array_equal(schedules['---'][0], item[0])
                    elif label == 'hybrid_long':
                        np.testing.assert_array_equal(prior[0], item[0])
                    else:
                        schedules['old_'+label] = item
            schedules['hybrid_long'] = prior
            if policy is not None:
                first, second = actor_plans(c, policy)
                schedules['RLsto'], schedules['RLsto_sample'] = first, second
        score, counts = evaluate(c, list(schedules.values()), SCENARIOS[name])
        seq = np.full((len(schedules), 300), -1, dtype=np.int8)
        for i, (s, _) in enumerate(schedules.values()):
            seq[i, :len(s)] = s
        rows.append((c.key, int(c.demand.sum()), list(schedules), seq, score, counts.astype(np.int16)))
    return rows


def batch(pool, groups, name, config, file, seed=SEARCH_SEEDS[0], saved=None, actors=None):
    work = [(g, name, config, seed, saved, None if actors is None else actors[g[0].layout]) for g in groups]
    rows = []
    for i, part in enumerate(pool.map(do_group, work), 1):
        rows.extend(part)
        if i % 12 == 0:
            print(file, i, 'of', len(groups), 'layouts', flush=True)
    ids, lengths, labels, seq, metrics, counts = zip(*rows)
    assert all(label == labels[0] for label in labels)
    values = np.stack(metrics)
    np.savez_compressed(OUT / f'{file}.npz', ids=ids, lengths=lengths, methods=labels[0], sequence=np.stack(seq),
                        metrics=METRICS, values=values, counts=np.stack(counts))
    return {label:dict(zip(METRICS, v)) for label, v in zip(labels[0], values.mean(0))}


def winner(scores):
    g = scores['---']
    allowed = [name for name, row in scores.items() if row['nominal'] <= g['nominal']
               and row['open_nominal'] <= g['open_nominal']]
    return min(allowed, key=lambda name:(scores[name]['events'], scores[name]['nominal'], name))


def select(groups, pool):
    cfg = protocol(groups)
    dump('protocol', cfg)
    dev = [groups[i] for i in partition(groups)['dev']]
    sweep = {'---':{}, **GRID_NAMES}
    do_group((dev[0][:1], 'dev', {'ABC':dict(alpha=.25,beta=.5,pareto=True,runs=3)}, SEARCH_SEEDS[0], None, None))
    grid = batch(pool, dev, 'dev', sweep, 'grid')
    pick = winner(grid)
    coeff = GRID_NAMES.get(pick, dict(alpha=1., beta=1.))
    candidates = {label:{**coeff, **args} for label, args in ARMS.items()}
    result = batch(pool, dev, 'dev', candidates, 'components')
    champion = winner(result)
    lock = dict(grid=grid, grid_pick=pick, coefficients=coeff, combinations=result, selected=champion,
                parameters=candidates[champion], protocol=checksum(OUT / 'protocol.json'),
                data={name:checksum(OUT/f'{name}.npz') for name in ('grid','components')})
    dump('lock', lock)
    print('Locked', champion, candidates[champion], result[champion], flush=True)


def archive():
    old = np.load(HERE / 'results' / 'plans.npz')
    seq, times = old['sequence'], old['seconds']
    names = old['methods'].tolist()
    return {int(key):{name:(s[s >= 0].astype(np.int64), sec) for name, s, sec in zip(names, plans, timing)}
            for key, plans, timing in zip(old['ids'], seq, times)}


def frozen(groups):
    lock = json.loads((OUT / 'lock.json').read_text())
    if (checksum(OUT / 'protocol.json') != lock['protocol'] or
            json.loads((OUT/'protocol.json').read_text()) != json.loads(json.dumps(protocol(groups))) or
            any(checksum(OUT/f'{key}.npz') != val for key,val in lock['data'].items())):
        raise RuntimeError('Protocol, implementation or selection artifacts changed. Re-run selection.')
    return lock


def panel(groups, pool, with_rl):
    lock = frozen(groups)
    split = partition(groups)
    test = [groups[i] for i in split['test']]
    new = [new_orders(g, ORDERS) for g in test]
    actors = None
    if with_rl:
        raw = np.load(OUT / 'rlsto.npz')
        if raw['steps'] != 50_000_000 or list(raw['ids']) != sorted(groups):
            raise ValueError('Incomplete RLsto training')
        weights = [raw[f'p{i}'] for i in range(6)]
        if not all(np.isfinite(w).all() for w in weights):
            raise ArithmeticError('Nonfinite policy')
        actors = {k:tuple(w[i] for w in weights) for i, k in enumerate(raw['ids'])}
        actor_plans(test[0][0], actors[test[0][0].layout])
    old_control(test[0][0])
    variants = {name:{**lock['coefficients'], **args} for name, args in FACTORS.items()}
    variants['HEIJUNKA+'] = lock['parameters']
    core = {'---':{}, 'HEIJUNKA+':lock['parameters']}
    do_group((test[0][:1], 'dev', variants, SEARCH_SEEDS[0], None, None))
    if not with_rl:
        batch(pool, test, 'public', variants, 'holdout_factors')
        for i, seed in enumerate(SEARCH_SEEDS[1:], 2):
            batch(pool, test, 'public', core, f'seed{i}', seed)
        return
    batch(pool, [groups[k] for k in sorted(groups)], 'public', core, 'public', saved=archive(), actors=actors)
    batch(pool, new, 'fresh', core, 'fresh', actors=actors)
    print('Frozen comparison complete.', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('stage', choices=['select', 'factors', 'compare'])
    ap.add_argument('--workers', type=int, default=8)
    cfg = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    groups = load()
    with ThreadPoolExecutor(max_workers=cfg.workers) as pool:
        if cfg.stage == 'select':
            select(groups, pool)
        else:
            panel(groups, pool, cfg.stage=='compare')


if __name__ == '__main__':
    main()
