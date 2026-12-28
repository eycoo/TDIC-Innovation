"""One offline sequence per method. Common scenario/time/station noise, never training draws."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np
from numba import njit

from benchmark import DRAWS, HERE, validate

OUT = HERE / 'results' / 'paired'
METRICS = ['events', 'nominal', 'partial_tu', 'excess_calls', 'open_events', 'open_nominal',
           'open_partial_tu', 'full_handoff_tu', 'plan_ms']


def checksum(path: Path):
    return sha256(path.read_bytes()).hexdigest()


def new_orders(group, seed):
    # The published cases were visible in wave one. Draw a new, non-overlapping
    # confirmation panel from the §5.1 generator, conditional on not repeating a case.
    c = group[0]
    seen = {tuple(r.demand) for r in group}
    rng = np.random.default_rng([seed, c.layout])
    size, m = c.demand.sum(), len(c.demand)
    out = []
    while len(out) < len(group):
        d = rng.multinomial(size, np.full(m, 1/m))
        if tuple(d) not in seen:
            seen.add(tuple(d))
            out.append(replace(c, demand=d, mutation=len(out)))
    return out


@njit(nogil=True, cache=True)
def station_counts(plans, times, lengths, cycle, noise, group=20):
    # Algorithm 2, lines 12–14. The final boundary enforces w_(T+1)=0 in
    # Eq. 8. Also retain the open boundary to isolate that modeling decision.
    draws = noise.shape[2]
    b, n = plans.shape
    k = len(lengths)
    values = np.zeros((b, 8))
    counts = np.zeros((b, draws), np.int32)
    w = np.empty(draws)
    side = np.empty(draws)
    busy = np.empty((n+k, draws), np.uint8)
    for a in range(b):
        for j in range(k):
            if j % group == 0:
                busy.fill(0)
            w.fill(0.)
            side.fill(0.)
            lim = lengths[j]
            nominal = 0.
            for t in range(n):
                mu = times[plans[a, t], j]
                last = t == n - 1
                boundary = min(lim, cycle) if last else lim
                nominal += mu
                values[a, 1] += nominal > boundary
                values[a, 5] += nominal > lim
                nominal = 0. if nominal > lim else max(0., nominal - cycle)
                for r in range(draws):
                    duration = min(lim, max(0., mu + noise[t, j, r]))
                    finish = w[r] + duration
                    if finish > boundary:
                        counts[a, r] += 1
                        values[a, 4] += finish > lim
                        values[a, 7] += duration
                        # The vehicle at station j in line cycle t+j is vehicle t.
                        values[a, 3] += busy[t+j, r]
                        busy[t+j, r] = 1
                        w[r] = 0.
                    else:
                        w[r] = max(0., finish - cycle)
                    partial = side[r] + duration
                    values[a, 2] += max(0., partial - boundary)
                    values[a, 6] += max(0., partial - lim)
                    side[r] = max(0., min(partial, lim) - cycle)
        values[a, 0] = counts[a].sum() / draws
        for col in (2, 3, 4, 6, 7):
            values[a, col] /= draws
    return values, counts


def evaluate(c, schedules, seed, sigma=10., draws=DRAWS):
    plans = np.stack([p for p, _ in schedules])
    validate(plans, c.demand)
    elapsed = np.array([duration for _, duration in schedules])
    if not np.isfinite(elapsed).all() or np.any(elapsed > 300):
        raise RuntimeError(f'Invalid search time for {c.key}: {elapsed.max()}')
    rng = np.random.default_rng([seed, c.layout, c.mutation])
    noise = rng.standard_normal((plans.shape[1], len(c.length), draws)) * sigma
    x, count = station_counts(plans, c.times, c.length, c.cycle, noise)
    return np.column_stack((x, elapsed * 1000)), count


@njit(cache=True, nogil=True)
def greedy_policy(d, mu, lengths, cycle, actor, standard_normals):
    m, k = mu.shape
    a, b, c, e, f, g = actor
    pending = d.copy()
    x = np.zeros(128, np.float32)
    w = np.zeros(k)
    seq = np.empty(d.sum(), np.int64)
    for t in range(len(seq)):
        for i in range(m):
            x[i] = pending[i]
            slack = np.inf
            for j in range(k):
                if w[j] > 0:
                    slack = min(slack, lengths[j] - w[j] - mu[i, j])
            x[32+i] = slack < -6.7448975
            x[64+i] = slack < 0.
            x[96+i] = slack < 6.7448975
        logits = np.tanh(np.tanh(x @ a + b[0]) @ c + e[0]) @ f + g[0]
        chosen, best = -1, -np.inf
        for i in range(m):
            if pending[i] and logits[i] > best:
                chosen, best = i, logits[i]
        if chosen < 0:
            raise ArithmeticError('No valid PPO action')
        pending[chosen] -= 1
        seq[t] = chosen
        for j in range(k):
            p = min(lengths[j], max(0., mu[chosen, j] + 10. * standard_normals[t, j]))
            w[j] += p
            w[j] = 0. if w[j] > lengths[j] else max(0., w[j] - cycle)
    return seq


def actor_plans(c, actor):
    args = (c.demand, c.times, c.length, c.cycle, actor)
    shape = (int(c.demand.sum()), len(c.length))
    result = []
    for nominal in (True, False):
        start = perf_counter()
        noise = np.zeros(shape) if nominal else np.random.default_rng([3189, c.key]).standard_normal(shape)
        plan = greedy_policy(*args, noise)
        result.append((plan, perf_counter() - start))
    return result
