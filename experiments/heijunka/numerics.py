"""Post-lock diagnostics. Keep the same proposals and starting seeds across variants."""
from paired_study import (load, partition, frozen, OUT, SEARCH_SEEDS, SCENARIOS, tables, plan, dump)
from paired_eval import evaluate
from paired_search import whole, transitions
from time import perf_counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np

RESOLUTIONS = (5, 9, 17, 33)
LABELS = ['AB/closed', 'AB/open', 'ABC/5', 'ABC/9', 'ABC/17']


def study(args):
    orders, locked, coeff = args
    costs, setup = {}, {}
    for b in RESOLUTIONS[:-1]:
        start = perf_counter()
        costs[b] = tables(orders[0], b)
        setup[b] = perf_counter()-start
    fine = transitions(orders[0], RESOLUTIONS[-1])
    rows = []
    for c, fixed in zip(orders, locked):
        seed = SEARCH_SEEDS[0] + 16*c.key
        options, expected = [], []
        for b, last, pareto in [(9, True, False), (9, False, False), (5, True, True), (9, True, True), (17, True, True)]:
            seq, duration = plan(c, costs[b], seed=seed, **coeff, closed=last, pareto=pareto, runs=3)
            options.append((seq, duration+setup[b]))
        np.testing.assert_array_equal(options[3][0], fixed[:c.demand.sum()])
        score, _ = evaluate(c, options, SCENARIOS['public'])
        for b in RESOLUTIONS:
            p, r, end = fine if b == 33 else costs[b][0]
            val, nominal = whole(options[3][0], p, r, end, c.times, c.length, c.cycle, True)
            assert nominal == score[3, 1]
            expected.append(val)
        pad = np.full((len(options), 300), -1, np.int8)
        for i, (s, _) in enumerate(options):
            pad[i,:len(s)] = s
        rows.append((c.key, pad, score, expected))
    return rows


def main():
    groups = load()
    pick = frozen(groups)
    keys = partition(groups)['test']
    with np.load(OUT/'holdout_factors.npz') as data:
        names = data['methods'].tolist()
        saved = data['sequence'][:, names.index('HEIJUNKA+')]
        ids = data['ids']
    args = [(groups[k], saved[ids//10 == k], pick['coefficients']) for k in keys]
    rows = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, chunk in enumerate(pool.map(study, args), 1):
            rows.extend(chunk)
            if i % 24 == 0:
                print('Numerical sensitivity', i, 'of', len(keys), flush=True)
    order, seq, scores, predicted = map(np.array, zip(*rows))
    np.testing.assert_array_equal(ids, order)
    np.savez_compressed(OUT/'numerics.npz', ids=order, sequence=seq, values=scores, methods=LABELS,
                        bins=RESOLUTIONS, predicted=predicted)
    dump('numerics', dict(arms=dict(zip(LABELS,scores.mean(0).tolist())), bins=RESOLUTIONS,
                          surrogate=predicted.mean(0).tolist(), mc=float(scores[:,3,0].mean()),
                          mean_absolute_gap=np.abs(predicted-scores[:,3,0,None]).mean(0).tolist()))


if __name__ == '__main__':
    main()
