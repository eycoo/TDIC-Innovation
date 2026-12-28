"""Re-score frozen plans with inverse-CDF samples, a longer SA control and same-seed ablation."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from time import perf_counter

import numpy as np
from numba import njit
from scipy.special import ndtr, ndtri

from benchmark import DRAWS, HERE, load, validate
from hybrid import anneal_risk, costs, kernel
from run import ROOT, SEED, paired, save
from search import anneal, greedy, tabu


@njit(cache=True, nogil=True)
def audit_events(process, lengths, cycle):
    n, k, draws = process.shape
    # Vehicle t enters station j in line cycle t+j, not in line cycle t.
    requests = np.zeros(((k+19)//20, n+k-1, draws), np.int16)
    lag = np.zeros((k, draws))
    partial_lag = np.zeros_like(lag)
    unfinished = 0.0
    for t in range(n):
        for j in range(k):
            for r in range(draws):
                # Alternate policy: a helper only completes the residual work at the boundary.
                finish = partial_lag[j, r] + process[t, j, r]
                unfinished += max(0.0, finish - lengths[j])
                partial_lag[j, r] = max(0.0, min(finish, lengths[j]) - cycle)
                end = lag[j, r] + process[t, j, r]
                if end > lengths[j]:
                    requests[j//20, t+j, r] += 1
                    lag[j, r] = 0.0
                else:
                    lag[j, r] = max(end - cycle, 0.0)
    return requests.sum() / draws, np.maximum(requests - 1, 0).sum() / draws, unfinished / draws


def rescore(arg):
    c, fixed, rows, multiplier = arg
    n = int(c.demand.sum())
    fn = SEED + 16 * c.key
    budget = max(2000, 40*n) * multiplier
    inflated = np.minimum(c.length, c.times + 2.5)
    start = perf_counter()
    init = greedy(c.demand, inflated, c.length, c.cycle)
    sa = anneal(init, inflated, c.length, c.cycle, budget, fn+1)
    elapsed = perf_counter() - start
    start = perf_counter()
    ts = tabu(init, inflated, c.length, c.cycle, budget, fn+3)
    ts_time = perf_counter() - start
    table = costs(*kernel(c))
    raw = anneal_risk(rows[0], table, budget, fn+(5 if multiplier == 6 else 4))
    plans = np.stack([rows[1], sa, ts, raw, fixed])
    validate(plans, c.demand)
    if max(elapsed, ts_time) > 300:
        raise RuntimeError('Matched control timed out')
    rng = np.random.default_rng(9281726 + c.key)
    u = rng.random((n, len(c.length), DRAWS))
    lo = ndtr(-c.times / 10.)
    mass = ndtr((c.length - c.times) / 10.) - lo
    values = []
    for seq in plans:
        sample = u * mass[seq, :, None]
        sample += lo[seq, :, None]
        ndtri(sample, out=sample)
        sample *= 10.
        sample += c.times[seq, :, None]
        if np.any((sample < 0) | (sample > c.length[None, :, None])):
            raise ValueError('Unbounded duration')
        values.append(audit_events(sample, c.length, c.cycle))
    return values, (elapsed, ts_time)


def read(name):
    return json.loads((ROOT / (name + '.json')).read_text(encoding='utf-8'))


def main():
    protocol, lock, scores = read('protocol'), read('selection'), read('scores')
    groups = load()
    source = ROOT / 'plans.npz'
    with np.load(source) as a:
        ids, names, seqs = a['ids'], a['methods'].tolist(), a['sequence']
        counts = a['draws'].mean(2)
        routing = a['pick']
    if len(np.unique(ids)) != 2160 or names != protocol['methods']:
        raise ValueError('Missing cases or methods')
    chosen, control = names.index(lock['selected']), names.index(lock['control'])
    idx = np.arange(len(ids))
    if not np.array_equal(seqs[idx, routing], seqs[:, names.index('adaptive')]):
        raise ValueError('Routing changed a plan')
    if not np.array_equal(counts[idx, routing], counts[:, names.index('adaptive')]):
        raise ValueError('Scenario pairing broken')
    for split in ['fit', 'dev', 'test']:
        mask = np.isin(ids // 10, protocol['layouts'][split])
        recorded = scores[split]
        for i, name in enumerate(names):
            np.testing.assert_allclose(counts[mask, i].mean(), recorded['metrics'][name]['mean'], atol=1e-10)
    test_ids = ids[mask]
    factor = 6 if lock['selected'] == 'hybrid_long' else 1
    args = []
    for i, key in enumerate(ids):
        c = groups[key//10][key%10]
        n = int(c.demand.sum())
        plans = seqs[i, :, :n].astype(np.int64)
        validate(plans, c.demand)
        if mask[i]:
            args.append((c, plans[chosen], plans[[names.index('greedy'), control]], factor))
    rescore(args[0])
    with ThreadPoolExecutor(max_workers=8) as pool:
        values, times = zip(*pool.map(rescore, args))
    values = np.array(values)
    np.savez_compressed(ROOT / 'confirmation.npz', ids=test_ids, scores=values, control_s=times)
    report = dict(source_sha256=sha256(source.read_bytes()).hexdigest(),
                  evaluator_sha256=sha256((HERE / 'confirm.py').read_bytes()).hexdigest(),
                  saved_sequences_checked=int(len(ids)*len(names)), test_plans=len(test_ids),
                  test_layouts=len(set(test_ids//10)), fresh_scenarios=DRAWS, sigma=10,
                  distribution='Inverse CDF of N(mean,10^2) conditioned on [0,station length]. New seed per case. No reselection.',
                  excess='Hypothesis only. One responder per contiguous group of up to 20 stations per line cycle. Excess calls are not downtime.',
                  residual='Alternative assistance rule. Sum of time beyond the station boundary; carry forward the capped position. Benchmark time units only.',
                  columns=[lock['control'], 'SA_matched_proposals', 'tabu_matched_proposals', 'no_polish_matched_seed', lock['selected']],
                  proposal_multiplier=factor, p95_control_ms=(np.quantile(times, .95, axis=0) * 1000).tolist(),
                  references={'metric_6_and_results_7_1':'https://doi.org/10.1007/s00291-021-00652-x',
                              'auxiliary_workers_historical':'https://doi.org/10.11221/jima.54.399',
                              'battery_loading_observation':'https://arxiv.org/html/2306.12618v1#S6.SS1',
                              'toyota_scheduling':'https://toyotatimes.jp/en/toyota_news/1041_1.html'})
    for j, name in enumerate(('overloads', 'excess_calls', 'residual_time')):
        metric = values[:, :, j]
        report[name] = dict(means=metric.mean(0).tolist(),
                            versus_selected=[paired(metric[:, i], metric[:, -1], test_ids//10)
                                             for i in range(metric.shape[1] - 1)])
    save('confirmation', report)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
