"""Fixed secondary analysis. No results here may change the locked policy."""
from paired_study import (OUT, SEARCH_SEEDS, SCENARIOS, frozen, dump,
                          load, partition, tables, plan, old_control)
from paired_eval import actor_plans, greedy_policy, evaluate, checksum
from paired_search import whole, refine, ROUNDS
from search import greedy
from time import perf_counter

import numpy as np
from numba import njit

LABELS = ['greedy', 'fast', 'RLsto', 'hybrid_long', 'HEIJUNKA+', 'RL+B', 'RL+ABC', 'RL+portfolio']


@njit(cache=True, nogil=True)
def fast(demand, mu, length, cycle, table, tail):
    # Preserve the immediate nominal criterion of Greedy. Replace its static
    # sum-of-work tie break by a precomputed conditional risk lookup.
    pending = demand.copy()
    m, k = mu.shape
    lag = np.zeros(k)
    seq = np.empty(demand.sum(), np.int64)
    a, b = m, m
    for t in range(len(seq)):
        last = t == len(seq)-1
        best = k+1
        cost = np.inf
        nxt = -1
        for i in range(m):
            if not pending[i]:
                continue
            count = 0
            for j in range(k):
                count += lag[j] + mu[i,j] > (min(length[j], cycle) if last else length[j])
                if count > best:
                    break
            price = table[a,b,i] + (tail[a,b,i] if last else 0.)
            if count < best or (count == best and price < cost):
                nxt, best, cost = i, count, price
        seq[t] = nxt
        pending[nxt] -= 1
        a, b = b, nxt
        for j in range(k):
            y = lag[j] + mu[nxt,j]
            lag[j] = 0. if y > length[j] else max(y-cycle, 0.)
    return seq


def interventions(c, actor, lock, data, setup):
    params = lock['parameters']
    alpha, beta = lock['coefficients']['alpha'], lock['coefficients']['beta']
    seed = SEARCH_SEEDS[0] + 16*c.key
    mu, length, cycle = c.times, c.length, c.cycle
    args = c.demand, mu, length, cycle
    (p, r, end), prices, _ = data
    start = perf_counter()
    q = greedy(*args)
    schedules = [(q, perf_counter()-start)]
    start = perf_counter()
    seq = fast(*args, prices[0], prices[1])
    hot = perf_counter()-start
    schedules.append((seq, hot+setup))
    (rl, rt), _ = actor_plans(c, actor)
    schedules.extend([(rl, rt), old_control(c)])
    hybrid, duration = plan(c, data, seed=seed, **params)
    schedules.append((hybrid, duration+setup))
    start = perf_counter()
    polished = refine(rl, p, r, end, mu, length, cycle, alpha, ROUNDS, True)
    schedules.append((polished, perf_counter()-start+setup+rt))
    crossed, latency = plan(c, data, alpha, beta, seed, initial=rl, pareto=True)
    schedules.append((crossed, latency+rt+setup))
    # Give RL the incumbent's measured search allowance, charging both methods
    # for line setup. A completed rollout past the deadline is never eligible.
    start = perf_counter()
    best, tried = rl, 0
    quality, nominal = whole(rl, p, r, end, mu, length, cycle, True)
    best_score = (1-alpha)*quality + alpha*nominal
    rng = np.random.default_rng([80197, c.key])
    elapsed = perf_counter()-start+rt
    while elapsed < duration:
        noise = rng.standard_normal((len(rl), len(length)))
        candidate = greedy_policy(*args, actor, noise)
        risk, nominal = whole(candidate, p, r, end, mu, length, cycle, True)
        score = (1-alpha)*risk + alpha*nominal
        elapsed = perf_counter()-start+rt
        if elapsed <= duration:
            tried += 1
            if score < best_score:
                best, best_score = candidate, score
    schedules.append((best, setup+elapsed))
    return schedules, [setup, hot, tried, duration, elapsed]


def main():
    groups = load()
    lock = frozen(groups)
    raw = np.load(OUT/'rlsto.npz')
    assert raw['steps'] == 50_000_000 and list(raw['ids']) == sorted(groups)
    weights = [raw[f'p{i}'] for i in range(6)]
    actors = {k:tuple(w[i] for w in weights) for i,k in enumerate(raw['ids'])}
    test = partition(groups)['test']
    warm = groups[test[0]][0]
    interventions(warm, actors[warm.layout], lock, tables(warm), 0.)
    ids, scores, extra, seq = [], [], [], []
    for j, idx in enumerate(test, 1):
        start = perf_counter()
        data = tables(groups[idx][0])
        setup = perf_counter()-start
        for c in groups[idx]:
            plans, info = interventions(c, actors[idx], lock, data, setup)
            x, _ = evaluate(c, plans, SCENARIOS['public'])
            ids.append(c.key)
            scores.append(x)
            extra.append(info)
            padded = np.full((len(plans), 300), -1, np.int8)
            for i, (s, _) in enumerate(plans):
                padded[i, :len(s)] = s
            seq.append(padded)
        if j % 12 == 0:
            print('Serial CPU comparison', j, 'of', len(test), flush=True)
    scores, extra = np.asarray(scores), np.asarray(extra)
    np.savez_compressed(OUT/'crossovers.npz', ids=ids, sequence=seq, methods=LABELS, values=scores,
                        lengths=[int(groups[i//10][i%10].demand.sum()) for i in ids],
                        info=extra, info_labels=['setup_s','fast_warm_s','accepted_in_time','search_s','portfolio_s'])
    result = dict(implementation=checksum(OUT/'crossovers.npz'), cases=len(scores),
                  time_ms={label:np.quantile(scores[:,i,-1], [.5,.95,1.]).tolist() for i,label in enumerate(LABELS)},
                  hot_fast_ms=np.quantile(extra[:,1]*1000, [.5,.95,1.]).tolist(),
                  price_build_ms=np.quantile(extra[:,0]*1000, [.5,.95,1.]).tolist(),
                  portfolio_extra_median=float(np.median(extra[:,2])),
                  portfolio_none=int((extra[:,2]==0).sum()),
                  portfolio_overhead_median_ms=float(np.median(extra[:,4]-extra[:,3])*1000),
                  means={label:row.tolist() for label, row in zip(LABELS, scores.mean(0))})
    dump('crossovers', result)
    print('CPU and component transfers complete.', flush=True)


if __name__ == '__main__':
    main()
