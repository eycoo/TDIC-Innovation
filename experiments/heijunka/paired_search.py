"""Markov surrogate for search only. Final scores always come from continuous simulation."""
from time import perf_counter

import numpy as np
from numba import njit
from scipy.special import ndtr

from hybrid import costs, span, trace
from search import greedy, move

GRID = (0., .25, .5, .75, 1.)
SIGMA = 10.
BINS = 9
ROUNDS = 6


def transitions(c, bins=BINS):
    length = c.length[None, :, None]
    mean = c.times[:, :, None]
    cap = np.maximum(0., length - c.cycle)
    # Separate the atom at rest, the positive interior, and the atom at the
    # far wall. Clipping, unlike rejection sampling, puts mass at both walls.
    step = cap / (bins - 2)
    grid = np.zeros((1, len(c.length), bins))
    grid[:, :, 1:-1] = step * (np.arange(bins-2) + .5)
    grid[:, :, -1:] = cap

    def cdf(x):
        return np.where(x >= length, 1., np.where(x < 0, 0., ndtr((x-mean) / SIGMA)))

    risk = 1. - cdf(length - grid)
    terminal = 1. - cdf(np.minimum(length, c.cycle) - grid)
    transition = np.zeros((*risk.shape, bins))
    last = cdf(c.cycle - grid)
    transition[..., 0] = risk + last
    for u in range(1, bins-1):
        if u == bins - 2:
            upper = np.where((grid == 0) & (cap > 0), ndtr((length-mean)/SIGMA), 1.-risk)
        else:
            upper = cdf(c.cycle + u*step - grid)
        transition[..., u] = upper - last
        last = upper
    transition[..., -1] = 1. - risk - last
    if transition.min() < -1e-10 or not np.allclose(transition.sum(axis=3), 1.):
        raise ArithmeticError('Transition probabilities are not a distribution')
    return transition, risk, terminal


@njit(nogil=True, cache=True)
def nominal_table(mu, lengths, cycle):
    # The two most recent jobs start with no carry-in; the whole-line pass
    # later replaces this short-memory approximation with actual lag.
    m, k = mu.shape
    price = np.zeros((m+1, m+1, m))
    extra = np.zeros_like(price)
    for a in range(m+1):
        for b in range(m):
            for j in range(k):
                w = 0. if a == m else max(0., mu[a, j]-cycle)
                y = w + mu[b, j]
                w = 0. if y > lengths[j] else max(0., y-cycle)
                for i in range(m):
                    f = w + mu[i, j]
                    price[a, b, i] += f > lengths[j]
                    extra[a, b, i] += cycle < f <= lengths[j]
    return price, extra


def tables(c, bins=BINS):
    p, r, end = transitions(c, bins)
    stochastic = np.stack([costs(p, r), costs(p, end-r)])
    nominal = np.stack(nominal_table(c.times, c.length, c.cycle))
    return (p, r, end), stochastic, nominal


def mixture(tables_pair, alpha, beta):
    stochastic, nominal = tables_pair
    z = (1.-alpha)*stochastic + alpha*nominal
    if beta != 1.:
        z = beta*z + (1.-beta)*z[:, -1:, :, :]
    return z[0], z[1]


@njit(cache=True, nogil=True)
def propose(initial, table, tail, iterations, seed, closed=True):
    np.random.seed(seed)
    best, s, trial = initial.copy(), initial.copy(), initial.copy()
    n = len(s)
    value = span(s, table, 0, n)
    if closed:
        value += tail[s[-3], s[-2], s[-1]]
    low = value
    scale = max(.02, value/n*.45)
    for it in range(iterations):
        i, j = np.random.randint(n), np.random.randint(n)
        if i > j:
            i, j = j, i
        if i == j:
            continue
        left, right = max(0, i-2), min(n, j+3)
        trial[left:right] = s[left:right]
        move(trial, i, j, np.random.randint(3))
        delta = span(trial, table, i, right) - span(s, table, i, right)
        if closed and j >= n-3:
            delta += tail[trial[-3], trial[-2], trial[-1]] - tail[s[-3], s[-2], s[-1]]
        temp = scale * .003 ** ((it % (iterations//2)) / (iterations//2))
        if delta <= 0 or np.random.random() < np.exp(-delta/temp):
            value += delta
            s[i:j+1] = trial[i:j+1]
            if value < low:
                low = value
                best[:] = s
        if it == iterations//2 - 1:
            s[:] = best
            value = low
            scale *= .35
    return best


@njit(cache=True, nogil=True)
def marginal(s, p, r, end):
    # Compute the exact marginal of every single replacement on the grid.
    # A pair of changes can interact, so always check the actual joint cost.
    m, k, bins = r.shape
    n = len(s)
    _, fwd, _ = trace(s, p, r)
    cost = np.empty((n, m))
    suffix = np.zeros((k, bins))
    previous = np.empty_like(suffix)
    for t in range(n-1, -1, -1):
        for a in range(m):
            val = 0.
            for j in range(k):
                for u in range(bins):
                    mass = fwd[t, j, u]
                    if mass < 1e-12 and a != s[t]:
                        continue
                    v = end[a, j, u] if t == n-1 else r[a, j, u]
                    for h in range(bins):
                        v += p[a, j, u, h] * suffix[j, h]
                    val += mass * v
                    if a == s[t]:
                        previous[j, u] = v
            cost[t, a] = val
        suffix, previous = previous, suffix
        baseline = cost[t, s[t]]
        for a in range(m):
            cost[t, a] -= baseline
    return cost


@njit(cache=True, nogil=True)
def deterministic_delta(s, mu, length, cycle, closed):
    m, k = mu.shape
    n = len(s)
    lag = np.zeros((n+1, k), np.int64)
    for t in range(n):
        for j in range(k):
            y = lag[t, j] + mu[s[t], j]
            if y <= length[j]:
                lag[t+1, j] = max(0, int(y-cycle))
    future = np.zeros((k, int(max(0., length.max()-cycle))+1), np.int64)
    prev = np.zeros_like(future)
    change = np.zeros((n, m))
    for t in range(n-1, -1, -1):
        for j in range(k):
            lim = min(length[j], cycle) if closed and t == n-1 else length[j]
            for a in range(m):
                finish = lag[t, j] + mu[a, j]
                z = 0 if finish > lim else max(0, int(finish-cycle))
                change[t, a] += (finish > lim) + future[j, z]
            for w in range(max(0, int(length[j]-cycle))+1):
                finish = w + mu[s[t], j]
                z = 0 if finish > lim else max(0, int(finish-cycle))
                prev[j, w] = (finish > lim) + future[j, z]
        future, prev = prev, future
        base = change[t, s[t]]
        for a in range(m):
            change[t, a] -= base
    return change


@njit(cache=True, nogil=True)
def whole(s, p, risk, end, mu, lengths, cycle, closed):
    k, bins = risk.shape[1:]
    dist = np.zeros((k, bins))
    dist[:, 0] = 1.
    next_dist = np.empty_like(dist)
    w = np.zeros(k)
    event, nominal = 0., 0.
    for t in range(len(s)):
        last = t == len(s)-1 and closed
        a = s[t]
        next_dist.fill(0.)
        for j in range(k):
            f = w[j] + mu[a, j]
            limit = min(cycle, lengths[j]) if last else lengths[j]
            nominal += f > limit
            w[j] = 0. if f > limit else max(0., f-cycle)
            for u in range(bins):
                mass = dist[j, u]
                event += mass * (end[a, j, u] if last else risk[a, j, u])
                for v in range(bins):
                    next_dist[j, v] += mass*p[a, j, u, v]
        dist, next_dist = next_dist, dist
    return event, nominal


@njit(cache=True, nogil=True)
def refine(initial, p, risk, end, mu, lengths, cycle, alpha, rounds, closed):
    s = initial.copy()
    n = len(s)
    a, d = whole(s, p, risk, end, mu, lengths, cycle, closed)
    score = (1-alpha)*a + alpha*d
    for _ in range(rounds):
        delta = marginal(s, p, risk, end if closed else risk) * (1-alpha)
        if alpha:
            delta += alpha*deterministic_delta(s, mu, lengths, cycle, closed)
        used = np.zeros(n, np.bool_)
        swaps = np.empty((n, 2), np.int64)
        count = 0
        while count < 1 + n//10:
            best = -1.e-8
            left, right = -1, -1
            for i in range(n):
                if used[i]:
                    continue
                for j in range(i+2, n):
                    if used[j] or s[i] == s[j]:
                        continue
                    diff = delta[i, s[j]] + delta[j, s[i]]
                    if diff < best:
                        best, left, right = diff, i, j
            if left == -1:
                break
            swaps[count, 0], swaps[count, 1] = left, right
            used[max(0, left-1):left+2] = True
            used[max(0, right-1):right+2] = True
            count += 1
        while count:
            trial = s.copy()
            for i in range(count):
                x, y = swaps[i]
                trial[x], trial[y] = trial[y], trial[x]
            trial_a, trial_d = whole(trial, p, risk, end, mu, lengths, cycle, closed)
            value = (1-alpha)*trial_a + alpha*trial_d
            if value < score - 1.e-8:
                s, score = trial, value
                break
            count //= 2
        if not count:
            break
    return s


@njit(cache=True, nogil=True)
def frontier(s, p, risk, end, mu, lengths, cycle, steps, seed):
    # One swap affects only two neighborhoods after the intervening lag has
    # dissipated. Cache prefix distributions and stop on reconvergence.
    np.random.seed(seed)
    n, k, bins = len(s), len(lengths), risk.shape[2]
    best = s.copy()
    dist = np.zeros((n+1, k, bins))
    dist[0, :, 0] = 1.
    det = np.zeros((n+1, k))
    events = np.zeros(n)
    expected = np.zeros(n)
    probe = np.empty_like(dist)
    lag = np.empty_like(det)
    e, r = np.empty(n), np.empty(n)
    for it in range(-1, steps):
        if it == -1:
            i, j = 0, n-1
        else:
            i, j = np.random.randint(n), np.random.randint(n)
            if i > j:
                i, j = j, i
            if best[i] == best[j]:
                continue
            best[i], best[j] = best[j], best[i]
        t = i
        d_diff, s_diff = 0., 0.
        probe[i], lag[i] = dist[i], det[i]
        skip_begin = skip_end = -1
        while t < n:
            a = best[t]
            last = t == n-1
            probe[t+1].fill(0.)
            et, rt = 0., 0.
            error = 0.
            for h in range(k):
                f = lag[t, h] + mu[a, h]
                lim = min(lengths[h], cycle) if last else lengths[h]
                et += f > lim
                lag[t+1, h] = 0. if f > lim else max(0., f-cycle)
                error += abs(lag[t+1, h] - det[t+1, h])
                for u in range(bins):
                    mass = probe[t, h, u]
                    if mass > 1.e-14:
                        rt += mass * (end[a, h, u] if last else risk[a, h, u])
                        for v in range(bins):
                            probe[t+1, h, v] += mass*p[a, h, u, v]
                for u in range(bins):
                    error += abs(probe[t+1, h, u] - dist[t+1, h, u])
            e[t], r[t] = et, rt
            d_diff += et - events[t]
            s_diff += rt - expected[t]
            t += 1
            if error < 1.e-7 and it >= 0:
                if t > j:
                    break
                if t < j:
                    skip_begin, skip_end = t, j
                    t = j
                    probe[j], lag[j] = dist[j], det[j]
        if it < 0 or (d_diff <= 0 and s_diff < -1.e-6):
            for h in range(i, t):
                if skip_begin <= h < skip_end:
                    continue
                dist[h+1], det[h+1] = probe[h+1], lag[h+1]
                events[h], expected[h] = e[h], r[h]
        else:
            best[i], best[j] = best[j], best[i]
    return best


def plan(c, data, alpha, beta, seed, *, use_sa=True, polish=True, pareto=False,
         closed=True, long=True, initial=None, runs=1):
    start = perf_counter()
    mu, length, cycle = c.times, c.length, c.cycle
    (p, risk, end), stochastic, nominal = data
    if initial is None:
        initial = greedy(c.demand, mu, length, cycle)
    table, extra = mixture((stochastic, nominal), alpha, beta)
    budget = (6 if long else 1)*max(2000, 40*len(initial))
    best, cost = initial, np.inf
    for rep in range(runs):
        s = propose(initial, table, extra, budget, seed+rep, closed) if use_sa else initial
        if polish:
            s = refine(s, p, risk, end, mu, length, cycle, alpha, ROUNDS, closed)
        if runs > 1:
            a, d = whole(s, p, risk, end, mu, length, cycle, closed)
            if (1-alpha)*a + alpha*d >= cost:
                continue
            cost = (1-alpha)*a + alpha*d
        best = s
    if pareto:
        best = frontier(best, p, risk, end, mu, length, cycle, 4*len(best), seed+19)
    return best, perf_counter() - start
