import numpy as np
from numba import njit

FEATURES = 11


@njit(cache=True, nogil=True)
def rollout(demand, times, length, cycle, weights, train):
    m, k = times.shape
    n = demand.sum()
    remaining = demand.copy()
    seq = np.empty(n, np.int64)
    w = np.zeros(k)
    features = np.empty((n, m, FEATURES))
    probabilities = np.zeros((n, m))
    rewards = np.zeros(n)
    state = np.empty((n, 5))
    work = np.zeros(m)
    for a in range(m):
        work[a] = (times[a].mean() - 78.0) / 10.0
    for t in range(n):
        best = -np.inf
        chosen = -1
        risks = 0.0
        for a in range(m):
            if remaining[a] == 0:
                continue
            q1, q2, q3, lag, tight = 0.0, 0.0, 0.0, 0.0, 0.0
            for j in range(k):
                p = times[a, j]
                slack = length[j] - w[j] - p
                q1 += slack < -6.7448975
                q2 += slack < 0
                q3 += slack < 6.7448975 and w[j] > 0
                lag += max(0.0, w[j] + p - cycle) if slack >= 0 else 0.0
                if w[j] > 0:
                    tight += 1.0 / (1.0 + np.exp(slack / 6.0))
            left = remaining[a] * m / (n - t)
            progress = t / n
            features[t, a, 0] = q1
            features[t, a, 1] = q2
            features[t, a, 2] = q3
            features[t, a, 3] = tight
            features[t, a, 4] = lag / k / 10.0
            features[t, a, 5] = work[a]
            features[t, a, 6] = min(4.0, left)
            features[t, a, 7] = work[a] * progress
            features[t, a, 8] = q2 * progress
            features[t, a, 9] = remaining[a] / (1.0 + n / m)
            features[t, a, 10] = tight * progress
            logit = 0.0
            for j in range(FEATURES):
                logit += weights[j] * features[t, a, j]
            risks += tight * remaining[a] / (n - t)
            probabilities[t, a] = logit
            if logit > best:
                best, chosen = logit, a
        state[t, 0] = 1.0
        state[t, 1] = risks
        state[t, 2] = k / 30.0
        state[t, 3] = w.mean() / 10.0
        state[t, 4] = t / n
        if train:
            z = 0.0
            for a in range(m):
                if remaining[a]:
                    probabilities[t, a] = np.exp(probabilities[t, a] - best)
                    z += probabilities[t, a]
            probabilities[t] /= z
            u = np.random.random()
            for a in range(m):
                u -= probabilities[t, a]
                if u < 0:
                    chosen = a
                    break
        seq[t] = chosen
        remaining[chosen] -= 1
        for j in range(k):
            p = times[chosen, j]
            if train:
                p += 10 * np.random.randn()
                while p < 0 or p > length[j]:
                    p = times[chosen, j] + 10 * np.random.randn()
            w[j] += p
            if w[j] > length[j]:
                rewards[t] -= 1.0
                w[j] = 0.0
            else:
                w[j] = max(0.0, w[j] - cycle)
    return seq, features, probabilities, rewards, state


@njit(cache=True, nogil=True)
def update(demand, times, length, cycle, weights, critic, seed, rate):
    np.random.seed(seed)
    actions, x, old, reward, states = rollout(demand, times, length, cycle, weights, True)
    n, m = old.shape
    value = states @ critic
    adv = np.empty(n)
    gae, future = 0.0, 0.0
    for t in range(n - 1, -1, -1):
        gae = reward[t] + 0.99 * future - value[t] + 0.99 * 0.9 * gae
        adv[t] = gae
        future = value[t]
    critic += 0.005 * (states.T @ adv) / n
    adv = (adv - adv.mean()) / max(1e-6, adv.std())
    scores = np.empty(m)
    for _ in range(4):
        grad = np.zeros(FEATURES)
        for t in range(n):
            a = actions[t]
            peak = -np.inf
            for b in range(m):
                if old[t, b] > 0:
                    scores[b] = 0.0
                    for f in range(FEATURES):
                        scores[b] += weights[f] * x[t, b, f]
                    peak = max(peak, scores[b])
            total = 0.0
            for b in range(m):
                if old[t, b] > 0:
                    scores[b] = np.exp(scores[b] - peak)
                    total += scores[b]
            ratio = scores[a] / total / old[t, a]
            if (adv[t] > 0 and ratio > 1.2) or (adv[t] < 0 and ratio < 0.8):
                continue
            for b in range(m):
                if old[t, b] > 0:
                    direction = adv[t] * ratio * ((a == b) - scores[b] / total)
                    for f in range(FEATURES):
                        grad[f] += direction * x[t, b, f]
        weights += rate * grad / n
    return -reward.sum()


def learn(cases, seed):
    rng = np.random.default_rng(seed)
    actor, critic = np.zeros(FEATURES), np.zeros(5)
    log = []
    for epoch in range(8):
        losses = []
        for i in rng.permutation(len(cases)):
            c = cases[i]
            losses.append(update(c.demand, c.times, c.length, c.cycle, actor, critic,
                                 int(rng.integers(2**30)), 0.04 / (1 + epoch / 4)))
        log.append({'epoch': epoch + 1, 'mean_train_overloads': float(np.mean(losses)),
                    'actor': actor.tolist(), 'critic': critic.tolist()})
    if not np.isfinite(actor).all() or not np.isfinite(critic).all():
        raise ArithmeticError('PPO diverged')
    return actor, log
