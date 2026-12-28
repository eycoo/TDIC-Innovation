import numpy as np
from numba import njit
from scipy.special import ndtr

from search import move


def kernel(case, sigma=10.0, bins=9):
    # Each row tracks the next worker position. Both handoff and finishing early
    # return the worker to zero; only handoff contributes to the objective.
    length = case.length[None, :, None]
    mean = case.times[:, :, None]
    grid = np.maximum(length - case.cycle, 0) * np.linspace(0, 1, bins)
    left, right = ndtr(-mean / sigma), ndtr((length - mean) / sigma)

    def cdf(x):
        return np.clip((ndtr((x - mean) / sigma) - left) / (right - left), 0, 1)

    below = cdf(length - grid)
    risk = 1 - below
    risk[:, :, 0] = 0
    p = np.empty((*risk.shape, bins))
    prev = np.zeros_like(risk)
    for i in range(bins):
        if i < bins - 1:
            edge = (grid[:, :, i:i+1] + grid[:, :, i+1:i+2]) / 2
            cur = cdf(np.minimum(length, case.cycle + edge) - grid)
        else:
            cur = below
        p[:, :, :, i] = cur - prev
        prev = cur
    p[:, :, :, 0] += risk
    if p.min() < -1e-12 or not np.allclose(p.sum(axis=-1), 1):
        raise ArithmeticError('Invalid transition probabilities')
    return p, risk


def costs(p, risk):
    m, k, bins = risk.shape
    # Sentinel m stands for an empty prefix. The lookup prices a model after
    # its two predecessors; the final pass uses the complete preceding sequence.
    start = np.zeros((m + 1, k, bins))
    start[:m] = p[:, :, 0]
    start[m, :, 0] = 1
    two = np.einsum('aki,bkij->abkj', start, p, optimize=True)
    out = np.zeros((m + 1, m + 1, m))
    out[:, :m] = np.einsum('abkj,ckj->abc', two, risk, optimize=True)
    return out


@njit(cache=True)
def span(s, table, begin, end):
    val = 0.0
    for t in range(max(begin, 1), min(len(s), end)):
        val += table[s[t - 2] if t >= 2 else table.shape[2], s[t - 1], s[t]]
    return val


@njit(cache=True, nogil=True)
def anneal_risk(start, table, steps, seed):
    np.random.seed(seed)
    best = start.copy()
    s = start.copy()
    trial = s.copy()
    n = len(start)
    value = low = span(s, table, 0, n)
    scale = max(0.02, value / n * 0.45)
    for it in range(steps):
        i, j = np.random.randint(n), np.random.randint(n)
        if i > j:
            i, j = j, i
        if i == j:
            continue
        mode = np.random.randint(3)
        trial[i:j+1] = s[i:j+1]
        move(trial, i, j, mode)
        # Include the two terms spanning the right edge of the move.
        a, b = max(0, i - 2), min(n, j + 3)
        trial[a:i] = s[a:i]
        trial[j+1:b] = s[j+1:b]
        delta = span(trial, table, i, b) - span(s, table, i, b)
        temp = scale * 0.003 ** ((it % (steps // 2)) / (steps // 2))
        if delta < 0 or np.random.random() < np.exp(-delta / temp):
            value += delta
            s[i:j+1] = trial[i:j+1]
            if value < low:
                low = value
                best[:] = s
        if it == steps // 2 - 1:
            s[:] = best
            value = low
            scale *= 0.35
    return best


@njit(cache=True, nogil=True)
def trace(s, p, risk):
    n = len(s)
    _, k, bins = risk.shape
    forward = np.zeros((n + 1, k, bins))
    future = np.zeros_like(forward)
    forward[0, :, 0] = 1.0
    for t in range(n):
        model = s[t]
        for j in range(k):
            for u in range(bins):
                mass = forward[t, j, u]
                if mass > 0.0:
                    for v in range(bins):
                        forward[t+1, j, v] += mass * p[model, j, u, v]
    for t in range(n - 1, -1, -1):
        model = s[t]
        for j in range(k):
            for u in range(bins):
                value = risk[model, j, u]
                for v in range(bins):
                    value += p[model, j, u, v] * future[t+1, j, v]
                future[t, j, u] = value
    return future[0, :, 0].sum(), forward, future


@njit(cache=True, nogil=True)
def polish(start, p, risk, rounds):
    # Price substitutions with the suffix value function. Two substitutions can
    # interact, so a batch of swaps must also improve the full stochastic path.
    s = start.copy()
    m, k, bins = risk.shape
    n = len(s)
    current, forward, future = trace(s, p, risk)
    changes = np.empty((n, m))
    order = np.empty((n, 2), np.int64)
    for _ in range(rounds):
        for t in range(n):
            for a in range(m):
                total = 0.0
                for j in range(k):
                    for u in range(bins):
                        mass = forward[t, j, u]
                        if mass > 1e-10:
                            value = risk[a, j, u] - future[t, j, u]
                            for v in range(bins):
                                value += p[a, j, u, v] * future[t+1, j, v]
                            total += mass * value
                changes[t, a] = total
        used = np.zeros(n, np.bool_)
        count = 0
        while count < 1 + n // 10:
            delta = -1e-7
            bi = bj = -1
            for i in range(n):
                if used[i]:
                    continue
                for j in range(i+2, n):
                    if used[j] or s[i] == s[j]:
                        continue
                    diff = changes[i, s[j]] + changes[j, s[i]]
                    if diff < delta:
                        bi, bj, delta = i, j, diff
            if bi < 0:
                break
            order[count, 0] = bi
            order[count, 1] = bj
            count += 1
            used[max(0, bi-1):bi+2] = True
            used[max(0, bj-1):bj+2] = True
        while count:
            trial = s.copy()
            for z in range(count):
                i, j = order[z]
                trial[i], trial[j] = trial[j], trial[i]
            price, prefix, suffix = trace(trial, p, risk)
            if price < current - 1e-7:
                s, current, forward, future = trial, price, prefix, suffix
                break
            count //= 2
        if not count:
            break
    return s


@njit(cache=True, nogil=True)
def reinsert(s, release, p, risk, window):
    # The first uncommitted unit is on hold. All other units stay in FIFO order.
    held = len(s) // 3
    best = s.copy()
    trial = s.copy()
    price = np.inf
    pos = -1
    for t in range(held, min(len(s), release + window + 1)):
        if t > held:
            trial[t-1], trial[t] = trial[t], trial[t-1]
        if t >= release:
            val, _, _ = trace(trial, p, risk)
            if val < price - 1e-9:
                best[:] = trial
                pos, price = t, val
    return best, pos
