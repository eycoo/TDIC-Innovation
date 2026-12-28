"""Finite-horizon Markov bounds for partial utility work. No sampling or fitted policy."""
import math
import numpy as np
from numba import njit


@njit(cache=True)
def _excess(a, mu, sigma):
    z = (a-mu) / sigma
    return sigma*math.exp(-.5*z*z)/math.sqrt(2*math.pi) - (a-mu)*.5*math.erfc(z/math.sqrt(2.))


@njit(nogil=True, cache=True)
def bounds(plans, mu, length, cycle, intervals=32, sigma=10.):
    # Floor / ceil coupling of the monotone lag recursion bounds the whole
    # continuous process, including clipping atoms at 0 and L. Each entry is
    # [open lower, open upper, end-constrained lower, end-constrained upper].
    m, k = mu.shape
    n = intervals + 1
    result = np.zeros((len(plans), 4))
    if sigma <= 0 or intervals < 1:
        raise ValueError('Positive sigma and interval count required')
    if np.max(length) > 2*cycle:
        raise ValueError('Here lag and clipped excess formulas require L <= 2c')
    trans = np.empty((2, m, n, n))
    price = np.empty((m, n))
    last = np.empty_like(price)
    state, nxt = np.empty(n), np.empty(n)
    for j in range(k):
        limit = length[j]
        if limit <= cycle:
            continue
        step = (limit - cycle)/intervals
        trans.fill(0.)
        for a in range(m):
            avg = mu[a, j]
            over = _excess(limit, avg, sigma)
            for i in range(n):
                w = i*step
                price[a, i] = _excess(limit-w, avg, sigma) - over
                last[a, i] = _excess(cycle-w, avg, sigma) - over
                z = (cycle-w-avg)/(sigma*math.sqrt(2.))
                rest = .5*math.erfc(-z)
                trans[0, a, i, 0] = rest
                trans[1, a, i, 0] = rest
                before = rest
                for u in range(1, n):
                    z = (cycle + u*step - w - avg)/(sigma*math.sqrt(2.))
                    through = .5*math.erfc(-z)
                    trans[0, a, i, u-1] += through - before
                    trans[1, a, i, u] += through - before
                    before = through
                trans[0, a, i, intervals] += 1.-before
                trans[1, a, i, intervals] += 1.-before
        for b in range(len(plans)):
            for rounding in range(2):
                state.fill(0.)
                state[0] = 1.
                total, add = 0., 0.
                for t in range(plans.shape[1]):
                    a = plans[b, t]
                    nxt.fill(0.)
                    for i in range(n):
                        mass = state[i]
                        total += mass * price[a, i]
                        if t == plans.shape[1]-1:
                            add += mass*(last[a, i] - price[a, i])
                        else:
                            for u in range(n):
                                nxt[u] += mass*trans[rounding, a, i, u]
                    state, nxt = nxt, state
                result[b, rounding] += total
                result[b, 2+rounding] += total + add
    return result
