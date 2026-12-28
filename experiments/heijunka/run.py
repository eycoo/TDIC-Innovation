"""python experiments/heijunka/run.py --workers 10"""
import os
for var in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[var] = '1'

import argparse
import json
import platform
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from time import perf_counter

import numba
import numpy as np
import scipy
import sklearn
from sklearn.ensemble import ExtraTreesRegressor

from benchmark import DIGEST, DRAWS, HERE, SOURCE, fixed_score, load, partition, simulate, validate
from hybrid import anneal_risk, costs, kernel, polish, reinsert
from policy import learn, rollout
from search import anneal, genetic, greedy, tabu

ROOT = HERE / 'results'
SEED = 271226
ARMS = ['greedy', 'SA', 'GA', 'tabu', 'PPO']
NAMES = ['block', 'random', *ARMS, 'short_memory', 'no_anneal', 'hybrid', 'hybrid_long', 'adaptive']
SWEEP = [5, 7.5, 12.5, 15]


def save(name, obj):
    (ROOT / (name + '.json')).write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def timed(fn, *args):
    start = perf_counter()
    x = fn(*args)
    return x, perf_counter() - start


def features(c):
    d, p, l = c.demand, c.times, c.length
    work = d @ p / d.sum()
    return [len(d), len(l), d.sum(), d.std() / d.mean(), np.mean(d == 0),
            l.mean(), l.std(), work.mean(), work.max(), work.std(), p.std(),
            (p > c.cycle).mean(), (p > l - 10).mean(), np.mean(p.std(axis=1))]


def solve_group(args):
    cases, actor, selector = args
    (p, risk), setup = timed(kernel, cases[0])
    table, lookup = timed(costs, p, risk)
    rows = []
    for case in cases:
        d, mu, l, cycle = case.demand, case.times, case.length, case.cycle
        seed = SEED + case.key * 16
        n = int(d.sum())
        budget = max(2000, 40 * n)
        plans = np.empty((len(NAMES), n), np.int64)
        seconds = np.zeros(len(plans))
        # No arrival timestamps are published. Model-index order is a block
        # baseline, not observed FIFO; random is FIFO for a simulated arrival stream.
        plans[0] = np.repeat(np.arange(len(d)), d)
        plans[1], seconds[1] = timed(np.random.default_rng(seed).permutation, plans[0])
        plans[2], seconds[2] = timed(greedy, d, mu, l, cycle)
        inflated = np.minimum(l, mu + 2.5)
        init, init_time = timed(greedy, d, inflated, l, cycle)
        plans[3], seconds[3] = timed(anneal, init, inflated, l, cycle, budget, seed+1)
        plans[4], seconds[4] = timed(genetic, init, d, inflated, l, cycle, budget, seed+2)
        plans[5], seconds[5] = timed(tabu, init, inflated, l, cycle, budget, seed+3)
        seconds[3:6] += init_time
        episode, seconds[6] = timed(rollout, d, mu, l, cycle, actor, False)
        plans[6] = episode[0]
        plans[7], seconds[7] = timed(anneal_risk, plans[2], table, budget, seed+4)
        seconds[7] += setup + lookup + seconds[2]
        plans[8], seconds[8] = timed(polish, plans[2], p, risk, 6)
        seconds[8] += setup + seconds[2]
        plans[9], seconds[9] = timed(polish, plans[7], p, risk, 6)
        seconds[9] += seconds[7]
        long_plan, search_time = timed(anneal_risk, plans[2], table, budget * 6, seed+5)
        plans[10], seconds[10] = timed(polish, long_plan, p, risk, 6)
        seconds[10] += seconds[2] + setup + lookup + search_time
        pick = selector.get(case.key, -1)
        if pick >= 0:
            plans[11] = plans[pick]
            seconds[11] = seconds[pick]
        else:
            plans = plans[:-1]
        validate(plans, d)
        if seconds.max() > 300:
            raise RuntimeError('Exceeded 300 s search cap')
        scores, effort, terminal = simulate(plans, mu, l, cycle, 10.0, 10000000 + 40 * case.key)
        det = np.array([fixed_score(s, mu, l, cycle) for s in plans])
        rows.append(dict(case=case, plans=plans, seconds=seconds, scores=scores,
                         effort=effort.mean(1), terminal=terminal.mean(1), det=det, pick=pick))
    return rows


def disturbances(args):
    rows, selected, control = args
    p, risk = kernel(rows[0]['case'])
    out = []
    for row in rows:
        c = row['case']
        s = row['plans'][selected]
        n = len(s)
        held = n // 3
        release = held + max(1, n // 10)
        delayed = np.roll(s[held:release+1], -1)
        fifo = s.copy()
        fifo[held:release+1] = delayed
        (repair, slot), elapsed = timed(reinsert, s, release, p, risk, 10)
        if not (release <= slot <= release + 10 and np.array_equal(s[:held], repair[:held])
                and repair[slot] == s[held] and np.array_equal(np.delete(s, held), np.delete(repair, slot))):
            raise ValueError('Invalid reinsertion')
        response = np.stack([s, fifo, repair])
        validate(response, c.demand)
        dyn, _, _ = simulate(response, c.times, c.length, c.cycle, 10.0, 30000000 + 40 * c.key)
        # Re-use the same nominal schedules at every shifted variance, without re-training.
        plans = row['plans'][[control, NAMES.index('SA'), NAMES.index('PPO'), selected]]
        shifted = []
        for sigma in SWEEP + [10]:
            result, _, _ = simulate(plans, c.times, c.length, c.cycle, float(sigma),
                                    20000000 + 40 * c.key, DRAWS, sigma == 10)
            shifted.append(result.mean(1))
        out.append((np.array(shifted), dyn.mean(1), slot - release, elapsed))
    return out


def map_groups(pool, fn, args):
    result = []
    for i, rows in enumerate(pool.map(fn, args), 1):
        result.extend(rows)
        if i % 36 == 0:
            print(fn.__name__, i, 'layouts', flush=True)
    return result


def paired(base, new, ids):
    # Resample whole lines, never individual station-cycles or simulated draws.
    delta = base - new
    by_line = np.array([delta[ids == k].mean() for k in np.unique(ids)])
    rng = np.random.default_rng(SEED)
    boot = rng.choice(by_line, (5000, len(by_line)), replace=True).mean(1)
    return {'saving': float(delta.mean()), 'relative_pct': float(100 * delta.mean() / base.mean()),
            'ci95_saving': np.quantile(boot, [.025, .975]).tolist(),
            'win_tie_loss': [int((delta > 0).sum()), int((delta == 0).sum()), int((delta < 0).sum())]}


def summary(rows, selected, control) -> dict:
    count = np.array([r['scores'].mean(1) for r in rows])
    handoff = np.array([r['effort'] for r in rows])
    det = np.array([r['det'] for r in rows])
    terminal = np.array([r['terminal'] for r in rows])
    ids = np.array([r['case'].layout for r in rows])
    size = np.array([r['case'].demand.sum() for r in rows])
    seconds = np.array([r['seconds'] for r in rows])
    small = size <= 25
    metrics = {}
    for a, name in enumerate(NAMES):
        v = count[:, a]
        metrics[name] = dict(mean=v.mean(), small=v[small].mean(), large=v[~small].mean(),
                             per_100_units=100 * v.sum() / size.sum(), deterministic=det[:, a].mean(),
                             forced_end=(v + terminal[:, a]).mean(), handoff_work=handoff[:, a].mean(),
                             median_ms=1000 * np.median(seconds[:, a]), p95_ms=1000 * np.quantile(seconds[:, a], .95),
                             max_s=seconds[:, a].max(), versus_selected=paired(v, count[:, selected], ids))
    return dict(plans=len(rows), layouts=len(set(ids)), units=int(size.sum()), metrics=metrics,
                handoff_vs_control=paired(handoff[:, control], handoff[:, selected], ids),
                routing={NAMES[a]: sum(r['pick'] == a for r in rows) for a in range(2, 7)})


def main(workers):
    began = perf_counter()
    ROOT.mkdir(exist_ok=True)
    groups = load()
    split = partition(groups)
    fit = [x for i in split['fit'] for x in groups[i]]
    dev = [x for i in split['dev'] for x in groups[i]]
    test = [x for i in split['test'] for x in groups[i]]
    inputs = fit + dev + test
    manifest = dict(source=SOURCE, main_sha256=DIGEST, seed=SEED, layouts=split,
                    n_files=len(inputs), unique_cases=len({(c.layout, tuple(c.demand)) for c in inputs}),
                    station_cycles=sum(int(c.demand.sum()) * len(c.length) for c in inputs),
                    python=sys.version, os=platform.platform(), cpu=platform.processor(), workers=workers,
                    packages={m.__name__: m.__version__ for m in [np, scipy, sklearn, numba]},
                    code={f.name: sha256(f.read_bytes()).hexdigest() for f in HERE.glob('*.py')},
                    commands=['python -m pytest -q experiments/heijunka', f'python experiments/heijunka/run.py --workers {workers}'],
                    paper='https://doi.org/10.1007/s00291-021-00652-x', draws=DRAWS,
                    primary='Mean count per plan, station × cycle; reset on finish > length; no terminal penalty. Truncated normal sigma=10.',
                    decision='Lowest dev mean of SA, GA, tabu, greedy, PPO, adaptive, hybrid, hybrid_long. Compare to strongest dev fixed arm on unseen layouts.',
                    budget='300s cap; max(2000,40*T) proposals; hybrid_long 6x; polish <=6 passes. No equal-CPU claim.',
                    timings='Per plan wall seconds under parallel load. Full kernel setup charged per hybrid plan. Offline training and one batched routing call excluded.',
                    methods=NAMES, split_order=list(split), plan_ids='10 * instance number + mutation; zero-based models; padding -1',
                    deployment='Illustrative simulations, not TMMIN observations. No observed arrival timestamps; block order and random arrivals only.')
    save('protocol', manifest)
    print('E00', len(inputs), 'cases;', manifest['unique_cases'], 'unique', flush=True)
    # Warm up JIT separately, without including compilation in online times.
    solve_group(([fit[0]], np.zeros(11), {}))
    actor, training = learn(fit, SEED)
    save('ppo', training)
    print('PPO trained', training[-1]['mean_train_overloads'], flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        train_rows = map_groups(pool, solve_group, [(groups[i], actor, {}) for i in split['fit']])
        y = np.stack([r['scores'][2:7].mean(axis=1) for r in train_rows])
        model = ExtraTreesRegressor(n_estimators=120, random_state=SEED, min_samples_leaf=6)
        model.fit([features(c) for c in fit], (y - y.mean(axis=1, keepdims=True)) / (1 + y.mean(axis=1, keepdims=True)))
        forecast, gate_time = timed(model.predict, [features(c) for c in inputs])
        gate = {c.key: int(a + 2) for c, a in zip(inputs, forecast.argmin(1))}
        for row in train_rows:
            a = gate[row['case'].key]
            row['pick'] = a
            for field in ['plans', 'scores', 'effort', 'terminal', 'det']:
                values = row[field]
                row[field] = np.concatenate((values, values[a:a+1]))
            row['seconds'][-1] = row['seconds'][a]
        dev_rows = map_groups(pool, solve_group, [(groups[i], actor, gate) for i in split['dev']])
        scores = np.array([r['scores'].mean(1) for r in dev_rows]).mean(0)
        control = int(2 + np.argmin(scores[2:7]))
        selected = int(min([*range(2, 7), 11, 9, 10], key=lambda i: scores[i]))
        lock = dict(control=NAMES[control], selected=NAMES[selected], dev=dict(zip(NAMES, scores)),
                    ppo_steps=int(8 * sum(c.demand.sum() for c in fit)), gate_batch_s=gate_time)
        save('selection', lock)
        print('Decision before test', lock, flush=True)
        test_rows = map_groups(pool, solve_group, [(groups[i], actor, gate) for i in split['test']])
        rows = train_rows + dev_rows + test_rows
        summary_out = {label: summary(data, selected, control) for label, data in
                       [('fit', train_rows), ('dev', dev_rows), ('test', test_rows), ('all_descriptive', rows)]}
        save('scores', summary_out)
        ids = np.array([c.key for c in inputs])
        padded = np.full((len(rows), len(NAMES), 300), -1, dtype=np.int8)
        for i, row in enumerate(rows):
            padded[i, :, :row['plans'].shape[1]] = row['plans']
        np.savez_compressed(ROOT / 'plans.npz', ids=ids, sequence=padded, methods=NAMES,
                            draws=np.stack([r['scores'] for r in rows]).astype(np.int16),
                            pick=[r['pick'] for r in rows], seconds=[r['seconds'] for r in rows],
                            handoff=[r['effort'] for r in rows], terminal=[r['terminal'] for r in rows],
                            deterministic=[r['det'] for r in rows])
        print('Test', {a: round(m['mean'], 4) for a, m in summary_out['test']['metrics'].items()}, flush=True)
        disturbances(([train_rows[0]], selected, control))
        scenario = map_groups(pool, disturbances, [(rows[i:i+10], selected, control) for i in range(0, len(rows), 10)])
    shift, dynamic, waits, latency = map(np.array, zip(*scenario))
    np.savez_compressed(ROOT / 'stress.npz', ids=ids, mean_counts=shift, repair_counts=dynamic,
                        extra_wait=waits, repair_seconds=latency)
    stress = {'columns': [NAMES[control], 'SA', 'PPO', NAMES[selected]],
              'conditions': ['sigma5', 'sigma7.5', 'sigma12.5', 'sigma15', 'clipped10'],
              'repair': 'Hold slot floor(T/3), release after floor(T/10) slots. Keep order of others. Search earliest through earliest+10.',
              'repair_columns': ['undisturbed', 'first_available', 'optimized'],
              'handoff_work': 'Sum of full task durations at overload, in benchmark time units. Not Zhao overload time, downtime or money.'}
    for label, mask in [('test', np.isin(ids // 10, split['test'])), ('all_descriptive', ids > 0)]:
        v = dynamic[mask]
        stress[label] = dict(shift=shift[mask].mean(axis=0).tolist(), repair=v.mean(0).tolist(),
                             versus_first=paired(v[:, 1], v[:, 2], ids[mask] // 10),
                             extra_slots=waits[mask].mean(), p95_extra_slots=np.quantile(waits[mask], .95),
                             p95_repair_ms=1000 * np.quantile(latency[mask], .95))
    save('stress', stress)
    print('E08-E11', stress['test'], flush=True)
    print('Completed in', round(perf_counter() - began, 1), 's', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=10)
    main(parser.parse_args().workers)
