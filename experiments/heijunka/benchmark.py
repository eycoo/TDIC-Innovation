from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
from numba import njit

REV = '3561435eb646b1eaab0f6a18ba6a7c726be0b2e0'
SOURCE = f'https://codeload.github.com/InformationSystemsFreiburg/stochastic_mms_dataset/zip/{REV}'
DIGEST = '7dfc850df1c01689a1018c63667b5c73711100abfc19a3f5f789ec8e3afe267f'
HERE = Path(__file__).resolve().parent
DRAWS = 100


@dataclass(frozen=True)
class Case:
    layout: int
    mutation: int
    demand: np.ndarray
    length: np.ndarray
    cycle: float
    times: np.ndarray  # model × station

    @property
    def key(self):
        return self.layout * 10 + self.mutation


def load():
    path = HERE.parents[1] / 'build' / f'freiburg-{REV}.zip'
    if path.exists():
        raw = path.read_bytes()
    else:
        with urlopen(SOURCE, timeout=90) as response:
            raw = response.read()
    check = sha256()
    groups = {}
    with ZipFile(BytesIO(raw)) as archive:
        for name in sorted(archive.namelist()):
            if '/main_analysis/' not in name or not name.endswith('.mix'):
                continue
            short = name.split('/main_analysis/')[1]
            folder, file = short.split('/')
            layout = int(file[8:-4])
            mutation = int(folder.split('_')[-1])
            blob = archive.read(name)
            check.update(short.encode() + b'\0' + blob)
            rows = [list(map(int, row.split())) for row in blob.splitlines() if row.strip()]
            m, k = rows[0][0], rows[2][0]
            d = np.array(rows[1], dtype=np.int64)
            lengths = np.array(rows[3], dtype=float)
            times = np.array(rows[5:], dtype=float).T.copy()
            if (d.shape != (m,) or lengths.shape != (k,) or times.shape != (m, k)
                    or d.min() < 0 or times.min() < 0 or (times > lengths).any()):
                raise ValueError(short)
            groups.setdefault(layout, []).append(Case(layout, mutation, d, lengths, rows[4][0], times))
    if check.hexdigest() != DIGEST or len(groups) != 216:
        raise ValueError('Freiburg main_analysis contents differ from the locked revision')
    for group in groups.values():
        if ([x.mutation for x in group] != list(range(10)) or any(
                not np.array_equal(x.times, group[0].times) or not np.array_equal(x.length, group[0].length)
                or x.cycle != group[0].cycle or x.demand.sum() != group[0].demand.sum() for x in group)):
            raise ValueError(f'Inconsistent layout {group[0].layout}')
    if len({(g[0].times.tobytes(), g[0].length.tobytes()) for g in groups.values()}) != len(groups):
        raise ValueError('Duplicate layout across splits')
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    return groups


def partition(groups):
    rng = np.random.default_rng(31226)
    splits = {'fit': [], 'dev': [], 'test': []}
    for n in [15, 20, 25, 100, 200, 300]:
        ids = sorted(k for k, g in groups.items() if g[0].demand.sum() == n)
        if len(ids) != 36:
            raise ValueError(n)
        rng.shuffle(ids)
        splits['fit'].extend(ids[:18])
        splits['dev'].extend(ids[18:24])
        splits['test'].extend(ids[24:])
    return splits


def validate(sequences, demand):
    if sequences.ndim != 2 or sequences.shape[1] != demand.sum() or sequences.dtype.kind not in 'iu':
        raise ValueError('Invalid plan shape or type')
    for s in sequences:
        if not np.array_equal(np.bincount(s, minlength=len(demand)), demand):
            raise ValueError('The plan changed the demand')


@njit(cache=True, nogil=True)
def fixed_score(seq, times, length, cycle):
    count = 0
    for k in range(len(length)):
        w = 0.0
        for model in seq:
            finish = w + times[model, k]
            if finish > length[k]:
                count += 1
                w = 0.0
            else:
                w = max(0.0, finish - cycle)
    return count


@njit(cache=True, nogil=True)
def simulate(plans, times, length, cycle, sigma, seed, draws=DRAWS, clip=False):
    # Draws are indexed by station, position and scenario. Rejection attempts are shared
    # across plans too, so changing the list or order of methods cannot change a score.
    size, n = plans.shape
    counts = np.zeros((size, draws), np.int32)
    handoff = np.zeros((size, draws))
    last = np.zeros((size, draws), np.int32)
    w = np.empty((size, draws))
    for k, limit in enumerate(length):
        np.random.seed(seed + k)
        noise = np.random.standard_normal((n, draws)) * sigma
        w.fill(0.0)
        for t in range(n):
            cache = np.zeros(draws, np.int32)
            extra = np.empty((draws, 12))
            for a in range(size):
                mean = times[plans[a, t], k]
                for r in range(draws):
                    p = mean + noise[t, r]
                    if clip:
                        p = min(limit, max(0.0, p))
                    elif p > limit or p < 0.0:
                        # A separate counter seed gives the same rejection path even
                        # when no other plan happens to reject this draw.
                        j = 0
                        while p > limit or p < 0.0:
                            if j == cache[r]:
                                if j == extra.shape[1]:
                                    longer = np.empty((draws, j * 2))
                                    longer[:, :j] = extra
                                    extra = longer
                                key = (seed + k) * 1000003 + t * draws + r
                                # SplitMix64 maps attempts to independent uniforms.
                                z = np.uint64(key) + np.uint64(j + 1) * np.uint64(0x9E3779B97F4A7C15)
                                z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
                                z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
                                z = z ^ (z >> np.uint64(31))
                                u = (float(z >> np.uint64(32)) + 0.5) / 4294967296.0
                                v = (float(z & np.uint64(0xffffffff)) + 0.5) / 4294967296.0
                                extra[r, j] = sigma * np.sqrt(-2.0 * np.log(u)) * np.cos(2 * np.pi * v)
                                cache[r] += 1
                            p = mean + extra[r, j]
                            j += 1
                    finish = w[a, r] + p
                    if finish > limit:
                        counts[a, r] += 1
                        handoff[a, r] += p
                        w[a, r] = 0.0
                    else:
                        w[a, r] = max(0.0, finish - cycle)
                        if t == n - 1 and w[a, r] > 0:
                            last[a, r] += 1
    return counts, handoff, last
