import numpy as np
from numba import njit

from benchmark import fixed_score


@njit(cache=True, nogil=True)
def greedy(demand, times, length, cycle):
    remaining = demand.copy()
    seq = np.empty(demand.sum(), np.int64)
    w = np.zeros(len(length))
    total = times.sum(axis=1)
    peak = np.array([row.max() for row in times])
    for t in range(len(seq)):
        best = (len(length) + 1, 0.0, 0.0)
        chosen = -1
        for a in range(len(remaining)):
            if remaining[a]:
                count = 0
                for j in range(len(w)):
                    count += w[j] + times[a, j] > length[j]
                candidate = (count, -total[a], -peak[a])
                if candidate < best:
                    best, chosen = candidate, a
        seq[t] = chosen
        remaining[chosen] -= 1
        for j in range(len(w)):
            finish = w[j] + times[chosen, j]
            w[j] = max(0.0, finish - cycle) if finish <= length[j] else 0.0
    return seq


@njit(cache=True)
def move(s, i, j, mode):
    if mode == 0:
        s[i], s[j] = s[j], s[i]
    elif mode == 1:
        while i < j:
            s[i], s[j] = s[j], s[i]
            i += 1
            j -= 1
    else:
        item = s[j]
        for p in range(j, i, -1):
            s[p] = s[p - 1]
        s[i] = item


@njit(cache=True, nogil=True)
def anneal(start, times, length, cycle, steps, seed):
    np.random.seed(seed)
    s, best = start.copy(), start.copy()
    value = low = fixed_score(s, times, length, cycle)
    trial = s.copy()
    for step in range(steps):
        i = np.random.randint(len(s))
        j = np.random.randint(len(s))
        trial[:] = s
        move(trial, min(i, j), max(i, j), np.random.randint(3))
        score = fixed_score(trial, times, length, cycle)
        temp = max(0.8, len(length) * 0.13) * 0.018 ** (step / steps)
        if score <= value or np.random.random() < np.exp((value - score) / temp):
            s, trial = trial, s
            value = score
            if score < low:
                best[:] = s
                low = score
                if low == 0:
                    break
    return best


@njit(cache=True, nogil=True)
def genetic(start, demand, times, length, cycle, steps, seed):
    np.random.seed(seed)
    pop = np.empty((10, len(start)), np.int64)
    scores = np.empty(10)
    for i in range(10):
        pop[i] = start
        if i:
            np.random.shuffle(pop[i])
        scores[i] = fixed_score(pop[i], times, length, cycle)
    child = np.empty_like(start)
    for _ in range((steps - 10) // 5):
        ranking = np.argsort(scores)
        if scores[ranking[0]] == 0:
            break
        for victim in ranking[5:]:
            a, b = ranking[np.random.randint(5)], ranking[np.random.randint(5)]
            cut = np.random.randint(len(start))
            child[:cut] = pop[a, :cut]
            remaining = demand.copy()
            for i in range(cut):
                remaining[child[i]] -= 1
            for model in pop[b]:
                if remaining[model]:
                    child[cut] = model
                    remaining[model] -= 1
                    cut += 1
            i, j = np.random.randint(len(start)), np.random.randint(len(start))
            move(child, min(i, j), max(i, j), np.random.randint(3))
            pop[victim] = child
            scores[victim] = fixed_score(child, times, length, cycle)
    return pop[np.argmin(scores)].copy()


@njit(cache=True, nogil=True)
def tabu(start, times, length, cycle, steps, seed):
    np.random.seed(seed)
    s, best = start.copy(), start.copy()
    n = len(s)
    lowest = fixed_score(s, times, length, cycle)
    banned = np.zeros((n, n), np.int64)
    used, epoch = 0, 0
    while used < steps and lowest > 0:
        selected, bi, bj = np.inf, -1, -1
        for _ in range(min(steps - used, 2 * n)):
            i, j = np.random.randint(n), np.random.randint(n)
            used += 1
            if s[i] == s[j]:
                continue
            s[i], s[j] = s[j], s[i]
            score = fixed_score(s, times, length, cycle)
            s[i], s[j] = s[j], s[i]
            if banned[i, j] > epoch and score >= lowest:
                continue
            if score < selected:
                selected, bi, bj = score, i, j
        if bi < 0:
            break
        s[bi], s[bj] = s[bj], s[bi]
        epoch += 1
        banned[bi, bj] = banned[bj, bi] = epoch + max(1, n // 16)
        if selected < lowest:
            lowest = selected
            best[:] = s
    return best
