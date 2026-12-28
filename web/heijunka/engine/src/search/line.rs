use super::{ALPHA, CYCLE, LENGTH, MODELS, Random, STATIONS, TIMES, next_lag};

const BINS: usize = 9;
const MAX_LAG: usize = (LENGTH - CYCLE) as usize;
const SIGMA: f64 = 10.;
type Distribution = [f64; BINS];

struct Kernel {
    transition: [Distribution; BINS],
    risk: Distribution,
    terminal: Distribution,
}

impl Kernel {
    fn new(time: u8) -> Self {
        let cdf = |x: f64| {
            let z = (x - f64::from(time)) / SIGMA;
            0.5 * libm::erfc(-z * std::f64::consts::FRAC_1_SQRT_2)
        };
        let step = MAX_LAG as f64 / (BINS - 2) as f64;
        let mut transition = [[0.; BINS]; BINS];
        let mut risk = [0.; BINS];
        let mut terminal = [0.; BINS];
        for (u, row) in transition.iter_mut().enumerate() {
            let lag = match u {
                0 => 0.,
                u if u == BINS - 1 => MAX_LAG as f64,
                _ => step * (u as f64 - 0.5),
            };
            // A clipped duration can equal the wall but never exceed it from rest.
            risk[u] = if u == 0 {
                0.
            } else {
                1. - cdf(f64::from(LENGTH) - lag)
            };
            let mut last = cdf(f64::from(CYCLE) - lag);
            terminal[u] = 1. - last;
            row[0] = risk[u] + last;
            for (v, entry) in row.iter_mut().enumerate().take(BINS - 2).skip(1) {
                let upper = cdf(f64::from(CYCLE) + v as f64 * step - lag);
                *entry = upper - last;
                last = upper;
            }
            let upper = if u == 0 {
                cdf(f64::from(LENGTH))
            } else {
                1. - risk[u]
            };
            row[BINS - 2] = upper - last;
            row[BINS - 1] = 1. - risk[u] - upper;
        }
        Self {
            transition,
            risk,
            terminal,
        }
    }

    fn events(&self, last: bool) -> &Distribution {
        if last { &self.terminal } else { &self.risk }
    }
}

#[derive(Clone, Copy, Default)]
struct Score {
    expected: f64,
    nominal: i32,
}

impl Score {
    fn weighted(self) -> f64 {
        (1. - ALPHA) * self.expected + ALPHA * f64::from(self.nominal)
    }

    fn diff(self, baseline: Self) -> Self {
        Self {
            expected: self.expected - baseline.expected,
            nominal: self.nominal - baseline.nominal,
        }
    }
}

#[derive(Clone, Copy, Default)]
pub(super) struct Prefix {
    mass: [Distribution; STATIONS],
    lag: [u8; STATIONS],
    score: Score,
}

impl Prefix {
    fn distance(&self, reference: &Self) -> f64 {
        let mut error = 0.;
        for j in 0..STATIONS {
            error += f64::from(self.lag[j].abs_diff(reference.lag[j]));
            for u in 0..BINS {
                error += (self.mass[j][u] - reference.mass[j][u]).abs();
            }
        }
        error
    }
}

struct Suffix {
    expected: [Distribution; STATIONS],
    nominal: [[i32; MAX_LAG + 1]; STATIONS],
}

impl Suffix {
    fn empty() -> Self {
        Self {
            expected: [[0.; BINS]; STATIONS],
            nominal: [[0; MAX_LAG + 1]; STATIONS],
        }
    }
}

pub(super) struct Line {
    kernels: Vec<[Kernel; STATIONS]>,
    closed: bool,
}

impl Line {
    pub(super) fn new(closed: bool) -> Self {
        let kernels = TIMES.iter().map(|row| row.map(Kernel::new)).collect();
        Self { kernels, closed }
    }

    // Frontier probes compare individual positions. Refinement needs the cumulative score.
    fn advance<const FRONTIER: bool>(&self, path: &mut [Prefix], t: usize, a: usize) {
        let (left, right) = path.split_at_mut(t + 1);
        let last = self.closed && right.len() == 1;
        let limit = if last { CYCLE } else { LENGTH };
        let cutoff = if FRONTIER { 1e-14 } else { 0. };
        let before = &left[t];
        let after = &mut right[0];
        after.score = if FRONTIER {
            Score::default()
        } else {
            before.score
        };
        for (j, kernel) in self.kernels[a].iter().enumerate() {
            let finish = before.lag[j] + TIMES[a][j];
            after.score.nominal += i32::from(finish > limit);
            after.lag[j] = next_lag(finish, limit);
            let risk = kernel.events(last);
            let next = &mut after.mass[j];
            next.fill(0.);
            for (u, &mass) in before.mass[j].iter().enumerate() {
                if mass <= cutoff {
                    continue;
                }
                after.score.expected += mass * risk[u];
                for (p, &prob) in next.iter_mut().zip(&kernel.transition[u]) {
                    *p += mass * prob;
                }
            }
        }
    }

    fn trace<const FRONTIER: bool>(&self, order: &[u8], path: &mut [Prefix]) {
        for station in &mut path[0].mass {
            station[0] = 1.;
        }
        for (t, &model) in order.iter().enumerate() {
            self.advance::<FRONTIER>(path, t, model as usize);
        }
    }

    pub(super) fn score(&self, order: &[u8], path: &mut [Prefix]) -> f64 {
        self.trace::<false>(order, path);
        path[order.len()].score.weighted()
    }

    // Price a replacement against the original prefix and the cost of its entire suffix.
    pub(super) fn marginals(&self, order: &[u8], path: &[Prefix], changes: &mut [[f64; MODELS]]) {
        let mut suffix = &mut Suffix::empty();
        let mut previous = &mut Suffix::empty();
        for (t, &model) in order.iter().enumerate().rev() {
            let last = self.closed && t + 1 == order.len();
            let limit = if last { CYCLE } else { LENGTH };
            let mut costs = [Score::default(); MODELS];
            for (a, cost) in costs.iter_mut().enumerate() {
                let current = a == model as usize;
                for (j, kernel) in self.kernels[a].iter().enumerate() {
                    let risk = kernel.events(last);
                    for (u, &mass) in path[t].mass[j].iter().enumerate() {
                        if !current && mass < 1e-12 {
                            continue;
                        }
                        let mut value = risk[u];
                        for (p, future) in kernel.transition[u].iter().zip(&suffix.expected[j]) {
                            value += p * future;
                        }
                        cost.expected += mass * value;
                        if current {
                            previous.expected[j][u] = value;
                        }
                    }
                    let nominal = |lag: u8| {
                        let finish = lag + TIMES[a][j];
                        i32::from(finish > limit)
                            + suffix.nominal[j][next_lag(finish, limit) as usize]
                    };
                    cost.nominal += nominal(path[t].lag[j]);
                    if current {
                        for (lag, value) in previous.nominal[j].iter_mut().enumerate() {
                            *value = nominal(lag as u8);
                        }
                    }
                }
            }
            let base = costs[model as usize];
            changes[t] = costs.map(|cost| cost.diff(base).weighted());
            std::mem::swap(&mut suffix, &mut previous);
        }
    }

    pub(super) fn frontier(&self, order: &mut [u8], path: &mut [Prefix], mut rng: Random) {
        self.trace::<true>(order, path);
        let n = order.len();
        let mut trial = vec![Prefix::default(); n + 1];
        for _ in 0..4 * n {
            let (i, j) = rng.pair(n);
            if order[i] == order[j] {
                continue;
            }
            order.swap(i, j);
            let mut t = i;
            let mut skipped = None;
            let mut diff = Score::default();
            trial[i] = path[i];
            while t < n {
                self.advance::<true>(&mut trial, t, order[t] as usize);
                t += 1;
                let step = trial[t].score.diff(path[t].score);
                diff.expected += step.expected;
                diff.nominal += step.nominal;
                // Once lag and mass reconverge, unchanged positions need no replay.
                if trial[t].distance(&path[t]) < 1e-7 {
                    if t > j {
                        break;
                    }
                    if t < j {
                        skipped = Some(t);
                        t = j;
                        trial[j] = path[j];
                    }
                }
            }
            if diff.nominal <= 0 && diff.expected < -1e-6 {
                if let Some(end) = skipped {
                    path[i + 1..=end].copy_from_slice(&trial[i + 1..=end]);
                    path[j + 1..=t].copy_from_slice(&trial[j + 1..=t]);
                } else {
                    path[i + 1..=t].copy_from_slice(&trial[i + 1..=t]);
                }
            } else {
                order.swap(i, j);
            }
        }
    }
}
