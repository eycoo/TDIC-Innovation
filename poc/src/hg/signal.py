"""Signal processing used by the checks.

- CFC filter: the 4-pole phaseless Butterworth filter of SAE J211-1 (channel
  frequency class), applied forward and backward.
- HIC: 49 CFR 571.208 S6.2 — max over t1<t2, t2-t1 <= window, of
  (t2-t1) * [mean resultant head acceleration in g]^2.5.
- 3 ms clip: 49 CFR 571.208 S6.3 — the chest resultant may exceed the limit only
  for intervals whose cumulative duration is at most 3 ms, i.e. the value that
  is exceeded for 3 ms in total.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.signal import lfilter

G = 9.80665


def cfc(x: np.ndarray, dt: float, cfc_class: float) -> np.ndarray:
    wd = 2 * math.pi * cfc_class * 2.0775
    wa = math.sin(wd * dt / 2) / math.cos(wd * dt / 2)
    den = 1 + math.sqrt(2) * wa + wa * wa
    a0 = wa * wa / den
    b1 = -2 * (wa * wa - 1) / den
    b2 = (-1 + math.sqrt(2) * wa - wa * wa) / den
    b, a = [a0, 2 * a0, a0], [1.0, -b1, -b2]
    # pad with the mirrored start/end to limit edge transients, then forward + backward
    n = min(len(x) - 1, 100)
    xp = np.concatenate([2 * x[0] - x[n:0:-1], x, 2 * x[-1] - x[-2:-n - 2:-1]])
    y = lfilter(b, a, xp)
    y = lfilter(b, a, y[::-1])[::-1]
    return y[n:n + len(x)]


def hic(t: np.ndarray, a_res_g: np.ndarray, window_s: float) -> tuple[float, float, float]:
    """Return (HIC, t1_ms, t2_ms). Only t >= 0 is used."""
    m = t >= 0
    t, a = t[m], a_res_g[m]
    dt = float(np.median(np.diff(t)))
    # cumulative integral of a (trapezoid)
    ca = np.concatenate([[0.0], np.cumsum((a[1:] + a[:-1]) * 0.5 * dt)])
    best = (0.0, 0.0, 0.0)
    kmax = int(round(window_s / dt))
    for k in range(1, kmax + 1):
        dur = k * dt
        avg = (ca[k:] - ca[:-k]) / dur
        avg = np.clip(avg, 0, None)
        val = dur * avg ** 2.5
        i = int(np.argmax(val))
        if val[i] > best[0]:
            best = (float(val[i]), float(t[i] * 1000), float(t[i + k] * 1000))
    return best


def clip3ms(t: np.ndarray, a_res_g: np.ndarray) -> float:
    m = t >= 0
    a = np.sort(a_res_g[m])[::-1]
    dt = float(np.median(np.diff(t)))
    k = int(round(0.003 / dt))
    return float(a[k]) if k < len(a) else float("nan")


def delta_v_kmh(t: np.ndarray, ax_g: np.ndarray) -> np.ndarray:
    """Velocity change (km/h) from t=0, by integrating a CFC60-filtered accel."""
    dt = float(np.median(np.diff(t)))
    a = cfc(ax_g, dt, 60)
    a = a - np.mean(a[t < 0]) if np.any(t < 0) else a  # remove pre-trigger bias
    v = np.cumsum(np.where(t >= 0, a, 0.0)) * dt * G * 3.6
    return v
