use crate::{CYCLE, LIMIT as LENGTH, STATIONS, TIMES};
use std::cmp::Reverse;

mod line;
mod random;

use line::{Line, Prefix};
use random::Random;

const MODELS: usize = TIMES.len();
const ALPHA: f64 = 0.25;
const SEED: u32 = 891_712 + 16 * 3060;
const ROUNDS: usize = 6;
const RESTARTS: u32 = 3;

pub(crate) fn propose(original: &[u8], closed: bool) -> Vec<u8> {
    if original.windows(2).all(|w| w[0] == w[1]) {
        return original.to_vec();
    }
    let n = original.len();
    let line = Line::new(closed);
    let mut path = vec![Prefix::default(); n + 1];
    if n == 2 {
        let reversed = [original[1], original[0]];
        return if line.score(&reversed, &mut path) < line.score(original, &mut path) {
            reversed.to_vec()
        } else {
            original.to_vec()
        };
    }

    let initial = greedy(original);
    let mut best = Vec::new();
    let mut best_score = f64::INFINITY;
    let mut work = Refinement::new(n);
    for run in 0..RESTARTS {
        let mut candidate = anneal(&initial, closed, SEED + run);
        let score = work.refine(&line, &mut candidate, &mut path);
        if score < best_score {
            best = candidate;
            best_score = score;
        }
    }
    line.frontier(&mut best, &mut path, Random::new(SEED + 19));
    best
}

fn greedy(original: &[u8]) -> Vec<u8> {
    let mut remaining = [0_usize; MODELS];
    for &model in original {
        remaining[model as usize] += 1;
    }
    let rank = TIMES.map(|row| {
        let total: u16 = row.iter().map(|&t| u16::from(t)).sum();
        (Reverse(total), Reverse(*row.iter().max().unwrap()))
    });
    let mut lag = [0_u8; STATIONS];
    let mut order = Vec::with_capacity(original.len());
    for _ in 0..original.len() {
        let model = (0..MODELS)
            .filter(|&a| remaining[a] != 0)
            .min_by_key(|&a| {
                let events = (0..STATIONS)
                    .filter(|&j| lag[j] + TIMES[a][j] > LENGTH)
                    .count();
                (events, rank[a])
            })
            .unwrap();
        remaining[model] -= 1;
        order.push(model as u8);
        for (w, time) in lag.iter_mut().zip(TIMES[model]) {
            *w = next_lag(*w + time, LENGTH);
        }
    }
    order
}

fn next_lag(finish: u8, limit: u8) -> u8 {
    if finish > limit {
        0
    } else {
        finish.saturating_sub(CYCLE)
    }
}

// generate_lookup.py freezes the study's BLAS rounding and its alpha=.25, beta=.75 mix.
// A near-zero change in a move's sign changes which random draws annealing consumes.
const TABLE_SIZE: usize = (MODELS + 1) * MODELS * MODELS;
static PRICES: &[u8; 2 * TABLE_SIZE * 8] = include_bytes!("search/lookup.bin");

fn price(index: usize) -> f64 {
    let offset = index * 8;
    f64::from_le_bytes(PRICES[offset..offset + 8].try_into().unwrap())
}

fn span(order: &[u8], begin: usize, end: usize) -> f64 {
    let mut total = 0.;
    for t in begin.max(1)..end {
        let a = if t == 1 {
            MODELS
        } else {
            order[t - 2] as usize
        };
        let b = order[t - 1] as usize;
        total += price((a * MODELS + b) * MODELS + order[t] as usize);
    }
    total
}

fn tail(order: &[u8]) -> f64 {
    let n = order.len();
    let key =
        (order[n - 3] as usize * MODELS + order[n - 2] as usize) * MODELS + order[n - 1] as usize;
    price(TABLE_SIZE + key)
}

fn anneal(initial: &[u8], closed: bool, seed: u32) -> Vec<u8> {
    let mut rng = Random::new(seed);
    let n = initial.len();
    let half = 3 * 2000.max(40 * n);
    let mut order = initial.to_vec();
    let mut best = order.clone();
    let mut value = span(initial, 0, n) + if closed { tail(initial) } else { 0. };
    let mut low = value;
    let mut scale = (value / n as f64 * 0.45).max(0.02);
    for step in 0..2 * half {
        let (i, j) = rng.pair(n);
        if i == j {
            continue;
        }
        // Only two prices beyond the edited interval can see a changed predecessor.
        let end = n.min(j + 3);
        let touches_tail = closed && j >= n - 3;
        let old = span(&order, i, end);
        let old_tail = if touches_tail { tail(&order) } else { 0. };
        let mode = rng.below(3);
        match mode {
            0 => order.swap(i, j),
            1 => order[i..=j].reverse(),
            _ => order[i..=j].rotate_right(1),
        }
        let mut delta = span(&order, i, end) - old;
        if touches_tail {
            delta += tail(&order) - old_tail;
        }
        let accepted = delta <= 0. || {
            let temperature = scale * libm::pow(0.003, (step % half) as f64 / half as f64);
            rng.uniform() < libm::exp(-delta / temperature)
        };
        if accepted {
            value += delta;
            if value < low {
                low = value;
                best.copy_from_slice(&order);
            }
        } else {
            match mode {
                0 => order.swap(i, j),
                1 => order[i..=j].reverse(),
                _ => order[i..=j].rotate_left(1),
            }
        }
        if step + 1 == half {
            order.copy_from_slice(&best);
            value = low;
            scale *= 0.35;
        }
    }
    best
}

struct Refinement {
    changes: Vec<[f64; MODELS]>,
    used: Vec<bool>,
    swaps: Vec<(usize, usize)>,
}

impl Refinement {
    fn new(n: usize) -> Self {
        Self {
            changes: vec![[0.; MODELS]; n],
            used: vec![false; n],
            swaps: Vec::with_capacity(1 + n / 10),
        }
    }

    fn select(&mut self, order: &[u8]) {
        let n = order.len();
        self.used.fill(false);
        self.swaps.clear();
        while self.swaps.len() < 1 + n / 10 {
            let mut best = -1e-8;
            let mut pair = None;
            for i in 0..n {
                if self.used[i] {
                    continue;
                }
                for j in i + 2..n {
                    if self.used[j] || order[i] == order[j] {
                        continue;
                    }
                    let diff =
                        self.changes[i][order[j] as usize] + self.changes[j][order[i] as usize];
                    if diff < best {
                        best = diff;
                        pair = Some((i, j));
                    }
                }
            }
            let Some((i, j)) = pair else { break };
            self.swaps.push((i, j));
            for t in [i, j] {
                self.used[t.saturating_sub(1)..n.min(t + 2)].fill(true);
            }
        }
    }

    fn refine(&mut self, line: &Line, order: &mut [u8], path: &mut [Prefix]) -> f64 {
        let mut score = line.score(order, path);
        for _ in 0..ROUNDS {
            line.marginals(order, path, &mut self.changes);
            self.select(order);
            for &(i, j) in &self.swaps {
                order.swap(i, j);
            }
            // Two substitutions can interact. Keep only a batch that improves the full path.
            while !self.swaps.is_empty() {
                let trial = line.score(order, path);
                if trial < score - 1e-8 {
                    score = trial;
                    break;
                }
                for (i, j) in self.swaps.drain(self.swaps.len() / 2..) {
                    order.swap(i, j);
                }
            }
            if self.swaps.is_empty() {
                break;
            }
        }
        score
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn two_jobs_choose_the_cheaper_direction_without_a_third_predecessor() {
        for closed in [false, true] {
            let pair_cost = |a: usize, b: usize| {
                let index = (MODELS * MODELS + a) * MODELS + b;
                price(index)
                    + if closed {
                        price(TABLE_SIZE + index)
                    } else {
                        0.
                    }
            };
            let expected = if pair_cost(0, 2) < pair_cost(2, 0) {
                [0, 2]
            } else {
                [2, 0]
            };
            assert_eq!(propose(&[0, 2], closed), expected);
            assert_eq!(propose(&[2, 0], closed), expected);
        }
    }

    #[test]
    fn shortest_annealed_orders_preserve_repeated_models() {
        for closed in [false, true] {
            assert_eq!(propose(&[9], closed), [9]);
            assert_eq!(propose(&[7; 3], closed), [7; 3]);
            let mut plan = propose(&[9, 0, 9], closed);
            plan.sort_unstable();
            assert_eq!(plan, [0, 9, 9]);
        }
    }

    #[test]
    fn substitution_cost_includes_carried_lag_and_the_selected_end_rule() {
        let order = [0, 0, 2, 9, 7];
        for closed in [false, true] {
            let line = Line::new(closed);
            let mut path = vec![Prefix::default(); order.len() + 1];
            let baseline = line.score(&order, &mut path);
            let mut changes = [[0.; MODELS]; 5];
            line.marginals(&order, &path, &mut changes);
            for t in [0, 2, 4] {
                for model in [1, 5, 9] {
                    let mut trial = order;
                    trial[t] = model;
                    let actual = line.score(&trial, &mut path) - baseline;
                    assert!((changes[t][model as usize] - actual).abs() < 1e-8);
                }
            }
        }
    }
}
