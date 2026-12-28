"""Sensitivity on the fixed 72-layout panel, never a second selection pass."""
from paired_study import load, OUT, dump, checksum, partition
from paired_eval import evaluate
from paired_report import FOCUS, paired_ci
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations

import numpy as np

SIGMA = (5., 7.5, 10., 12.5, 15.)
SEEDS = (820001, 820002, 820003, 820004, 820005)


def stress(arg):
    c, seq = arg
    cases = [(s[:c.demand.sum()].astype(np.int64), 0.) for s in seq]
    scores = [evaluate(c, cases, SEEDS[0], sigma=sd)[0][:,:4] for sd in SIGMA]
    repeats = [scores[2]] + [evaluate(c, cases, seed)[0][:,:4] for seed in SEEDS[1:]]
    return np.stack(scores), np.stack(repeats)


def contrasts(factors):
    methods = factors['methods'].tolist()[:8]
    x = factors['values'][:,:8,:2]
    results = {}
    for n in (1, 2, 3):
        for subset in combinations('ABC',n):
            sign = np.array([np.prod([1 if a in name else -1 for a in subset]) for name in methods])
            # Factorial effect is the mean at the positive half minus the negative half.
            effect = (x * sign[None,:,None]).sum(1)/4
            entry = paired_ci(effect, factors['lengths'], factors['ids'])
            results[''.join(subset)] = dict(contrast=entry['mean_delta'], ci95=entry['ci95'])
    return results


def main():
    source = OUT/'public.npz'
    groups = load()
    with np.load(source) as ar:
        mask = np.isin(ar['ids']//10, partition(groups)['test'])
        ids = ar['ids'][mask]
        methods = ar['methods'].tolist()
        plans = ar['sequence'][mask][:,[methods.index(label) for label in FOCUS]]
        lengths = ar['lengths'][mask]
    work = [(groups[i//10][i%10], s) for i,s in zip(ids, plans)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        variances, repeats = map(np.stack, zip(*pool.map(stress, work)))
    with np.load(OUT/'holdout_factors.npz') as ar:
        effects = contrasts(ar)
    np.savez_compressed(OUT/'sensitivity.npz', ids=ids, names=FOCUS, sigma=SIGMA, seeds=SEEDS,
                        stress=variances, repeated=repeats)
    results = dict(source=checksum(source), metrics=['events', 'nominal', 'partial_tu', 'excess_calls'],
                   methods=FOCUS, interactions=effects, sigma=SIGMA, seeds=SEEDS,
                   stress=variances.mean(0).tolist(), repeated=repeats.mean(0).tolist(),
                   paired500=paired_ci((repeats[:,:,-1]-repeats[:,:,2]).mean(1), lengths, ids))
    dump('sensitivity', results)
    print('Stress panel and factorial contrasts complete.', flush=True)


if __name__ == '__main__':
    main()
