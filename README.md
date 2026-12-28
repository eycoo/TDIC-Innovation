<h2 align="center">HEIJUNKA+ for Stochastic Mixed-Model Sequencing<br>A Paired Comparison of Fifteen Scheduling Methods</h2>

<p align="center">
  <a href="https://www.python.org/downloads/release/python-3100/"><img src="https://img.shields.io/badge/Python-3.10-28658a.svg" alt="Python 3.10"></a>
  <a href="web/heijunka/"><img src="https://img.shields.io/badge/Rust-WebAssembly-713d26.svg" alt="Rust and WebAssembly"></a>
  <a href="experiments/heijunka/HEIJUNKA.pdf"><img src="https://img.shields.io/badge/TDIC%202026-Enterprise%20DX-a50032.svg" alt="TDIC 2026, Enterprise DX"></a>
  <a href="#51-public-benchmark"><img src="https://img.shields.io/badge/Public%20plans-2%2C160-34465e.svg" alt="2,160 public plans"></a>
  <a href="#52-new-orders-on-known-layouts"><img src="https://img.shields.io/badge/New%20orders%20%C2%B7%20return-7.51%25%20fewer%20handoffs-086549.svg" alt="7.51% fewer simulated handoffs on new orders under the return rule"></a>
</p>

<p align="center">
  <b>Toyota Indonesia Digital Innovation Challenge 2026</b> · Innovation Idea · Enterprise DX (Manufacturing)<br>
  Organised by PT Toyota Motor Manufacturing Indonesia. Independent student research using public benchmark data.
</p>

<table align="center">
  <tr><th>Innovator</th><th>Campus</th><th>Programme</th></tr>
  <tr><td>Ahmad Naufal Farras</td><td>Institut Teknologi Sepuluh Nopember, Indonesia</td><td>Rekayasa Kecerdasan Artifisial</td></tr>
</table>

| Deliverable | File |
|---|---|
| Pre-shift planner | [Open HEIJUNKA+](https://eycoo.github.io/TDIC-Innovation/) · [Rust and WebAssembly source](web/heijunka/) · [Walkthrough](#10-pre-shift-planning-application) |
| Technical report | [HEIJUNKA.pdf](experiments/heijunka/HEIJUNKA.pdf), 13 pages including appendices · [LaTeX](experiments/heijunka/paper.tex) · [Vector figures](experiments/heijunka/figures/) |
| Final method | [Sequence search](experiments/heijunka/paired_search.py) · [Common evaluator](experiments/heijunka/paired_eval.py) · [Frozen choice](experiments/heijunka/results/paired/lock.json) |
| Benchmark | [15 methods on 2,160 public plans](experiments/heijunka/results/paired/public.npz) · [Five methods on 720 new orders](experiments/heijunka/results/paired/fresh.npz) · [Estimates, intervals and hashes](experiments/heijunka/results/paired/summary.json) |
| Experiments | [Research history](#6-research-history) · [Reproduction guide in Indonesian](experiments/heijunka/README.md) · [Offline verifier](experiments/heijunka/check_results.py) |
| Demo video | [HEIJUNKA-demo.mp4](web/assets/HEIJUNKA-demo.mp4) · [Play in browser](https://eycoo.github.io/TDIC-Innovation/assets/HEIJUNKA-demo.mp4) |

## Demo

<p align="center">
  <a href="https://eycoo.github.io/TDIC-Innovation/assets/HEIJUNKA-demo.mp4">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="image/heijunka-poster.webp">
      <img src="image/heijunka-demo.webp" width="768" alt="A planner compares two station maps, reviews the change at one vehicle position and opens the selected order on a mobile shift brief. Select to play the full video.">
    </picture>
  </a>
</p>

[Watch the full demo (37 s, 1080p60)](https://eycoo.github.io/TDIC-Innovation/assets/HEIJUNKA-demo.mp4) · [Try the 15-vehicle example](https://eycoo.github.io/TDIC-Innovation/) · [Inspect the station map](image/heijunka-map.webp)

---

## Abstract

A production planner can change the order of vehicles without changing how many of each model the line must build. Which order will require fewer tasks to pass to a relief worker? HEIJUNKA+ estimates how much work each operator carries into the next vehicle, searches for an alternative order and checks where that order moves the need for help. The decisive question is **where the operator must finish the last vehicle**.

We scored 15 scheduling methods on 2,160 public demand plans using 100 shared scenarios per plan. When operators must return to the start of their stations, HEIJUNKA+ averaged **47.87 handoffs** per schedule, compared with **51.92** for the strongest earlier method in this comparison, the long hybrid. On 720 new demand plans for 72 previously studied layouts, the mean fell from 49.35 to 45.64, a **7.51% reduction**. The paired difference was −3.71 handoffs (95% interval −4.12 to −3.29). When operators could finish anywhere within their stations, the long hybrid won instead, 42.25 against 43.13. Changing only that rule turned 549 wins into losses.

The local reproduction of the published reinforcement learning method did not match the authors’ score. The comparison establishes a result for the schedules and simulator in this repository, not a new state of the art. The browser application lets a planner inspect either order before choosing a draft. No factory records, measured downtime or financial savings enter the study.

## Contents

- [Abstract](#abstract)
- [Contents](#contents)
- [1. Problem and metric](#1-problem-and-metric)
- [2. Data analysis](#2-data-analysis)
- [3. Method](#3-method)
- [4. Training data and protocol](#4-training-data-and-protocol)
- [5. Results](#5-results)
  - [5.1 Public benchmark](#51-public-benchmark)
  - [5.2 New orders on known layouts](#52-new-orders-on-known-layouts)
  - [5.3 Weight and method selection](#53-weight-and-method-selection)
  - [5.4 Failures and the last vehicle](#54-failures-and-the-last-vehicle)
  - [5.5 Component ablations](#55-component-ablations)
  - [5.6 Policy reproduction and training diagnostics](#56-policy-reproduction-and-training-diagnostics)
  - [5.7 Robustness and computation time](#57-robustness-and-computation-time)
- [6. Research history](#6-research-history)
- [7. Limitations and threats to validity](#7-limitations-and-threats-to-validity)
- [8. Reproducibility](#8-reproducibility)
- [9. Repository layout](#9-repository-layout)
- [10. Pre-shift planning application](#10-pre-shift-planning-application)
- [11. Challenge, licence and citation](#11-challenge-licence-and-citation)

---

## 1. Problem and metric

A mixed-model line builds several vehicle models on the same equipment. If two consecutive vehicles both need a long task at one station, the operator may run out of space on the second. The sequence determines whether a shorter task gives the operator time to recover. [Toyota Times](https://toyotatimes.jp/en/toyota_news/1041_1.html) describes mixed-model production in practice. The numerical assumptions here come from the [Freiburg benchmark](https://github.com/InformationSystemsFreiburg/stochastic_mms_dataset/tree/3561435eb646b1eaab0f6a18ba6a7c726be0b2e0), not a Toyota plant.

| Quantity | Definition |
|---|---|
| Input | Required units of each model, nominal task times by model and station, station limits, cycle time and final-position rule. |
| Output | One fixed sequence containing exactly the required number of each model. A method cannot change the order after seeing a scenario. |
| Handoff | One station needs a relief worker to take over the entire task for one vehicle. A handoff need not stop the line. |
| Primary metric ↓ | Mean handoffs per schedule under **return**. Every schedule has equal weight. |
| Alternative rule ↓ | Mean handoffs under **open**, using the same schedules and random draws. |
| Operational checks ↓ | Handoffs at nominal times, simultaneous excess calls and residual work under a separate partial-assistance model. |

**Scoring one vehicle.** Let $w$ be the operator’s position when the task begins, expressed in benchmark time units (TU). Each station starts at zero. For model $m$ at station $k$, the nominal task time is $\mu_{mk}$, the station limit is $L_k$ and the cycle is $c=90$ TU. Following Algorithm 2 of [Brammer, Lutz and Neumann (2022)](https://doi.org/10.1007/s00291-021-00652-x), we clip a normal draw with standard deviation 10 TU to the station’s range.

$$
p = \min(L_k,\max(0,\mu_{mk}+10Z)), \qquad Z \sim N(0,1), \qquad f = w+p.
$$

The handoff indicator $y$ is one when the finish $f$ exceeds the applicable limit $b$ and zero otherwise. Equality fits. With a handoff, the operator starts the next vehicle at zero. Otherwise the operator recovers up to one cycle.

$$
y = \mathbf{1}[f>b], \qquad w' = (1-y)\max(0,f-c).
$$

For ordinary jobs, $b=L_k$. On the last vehicle, **return** sets $b=\min(c,L_k)$ so an unassisted operator can get back to the entrance. **Open** keeps $b=L_k$ and clears the position after the schedule. Neither rule passes work into another shift.

**Scoring a schedule.** Sum the handoffs across stations $k$ and vehicle positions $t$, then average over the same 100 scenarios $r$ for every method.

$$
\bar H(s) = \frac{1}{100}\sum_{r=1}^{100}\sum_{k=1}^{K}\sum_{t=1}^{T} y_{ktr}(s).
$$

A single vehicle can require help at several stations. The score is a count, not the percentage of vehicles affected. [Evaluator](experiments/heijunka/paired_eval.py) · [Boundary and pairing tests](experiments/heijunka/test_paired.py)

## 2. Data analysis

The [input audit](experiments/heijunka/results/audit.json) and [paired results](experiments/heijunka/results/paired/summary.json) explain why a single average can mislead a planner.

| Observation | Evidence | Consequence for the comparison |
|---|---|---|
| Demand plans share equipment | 216 layouts, 10 plans per layout | Resample entire layouts for uncertainty. Ten orders on one line are not ten independent lines. |
| Order lengths differ by a factor of 20 | 15, 20, 25, 100, 200 or 300 vehicles, with 36 layouts at each length | Report short and long orders separately. A longer order offers more chances for a handoff. |
| Some public files repeat a demand vector | 2,160 files, 2,157 distinct layout and demand pairs | Keep the full benchmark for comparison and repeat the calculation after removing duplicates. |
| A fixed cycle does not imply fixed work | 5,616,000 station and vehicle pairs before scenario sampling | A change early in a sequence can affect later vehicles even if their models stay in place. |
| The final task has a different constraint | The example line allows 150 TU at a station but only 90 TU for an immediate return | Price the last job separately. Score both end rules before interpreting a ranking. |

The browser example makes the distinction visible. At position 15, moving from model C to F raises calls at station 3 from 39 to 100 scenarios while reducing calls at station 7 from 99 to zero. The total falls, but a planner who only sees that total may put the relief worker at the wrong station. [Inspect the example](#10-pre-shift-planning-application).

## 3. Method

![Paper pipeline showing a fixed model mix, station risk, three search starts, final swaps and paired scoring under both end rules](experiments/heijunka/figures/pipeline.png)

*Figure 1. [Original diagram from the paper](experiments/heijunka/figures/pipeline.pdf). Read the two grids row by row. They show the Greedy start and the selected order for new plan 3060. The digits identify models. Only the best of three candidates enters the final swap step.*

### What changed from earlier methods?

| Method | How it chooses an order | What HEIJUNKA+ does differently |
|---|---|---|
| Greedy | Appends the model with the fewest immediate nominal handoffs. | Uses Greedy as a starting point, then revisits earlier choices and checks their downstream effects. |
| Annealing, genetic and tabu search | Explore permutations using the earlier scoring rules. | Uses a task-time distribution to price moves and checks the full sequence before accepting a batch of swaps. |
| Earlier long hybrid | Prices two preceding vehicles using a normal distribution conditioned to stay within the station. Uses the ordinary limit throughout, then repairs the sequence. | Keeps the probability mass at the clipping limits, prices the last job separately and balances expected and nominal counts. |
| Published RLsto and local reproduction | A learned policy chooses the next model from remaining demand and overload indicators at three time quantiles. | Uses no learned policy. The planner searches complete feasible orders for the current demand. The policy is a comparator, not a component. |

**Estimating risk.** A station’s starting position depends on earlier jobs. Following the Markov model of [Zhao et al. (2007)](https://doi.org/10.1002/nav.20241), the search tracks a probability distribution over positions. When $L_k>c$, it keeps zero, seven interior cell centres and the far endpoint $L_k-c$. Clipping makes an exact finish at the endpoint possible. Treating it as just another interior point changes the risk on the next job. If $L_k$ does not exceed the cycle, only zero is reachable.

The search propagates the position probabilities through each task and sums the probability of a handoff at every station and vehicle. This gives the estimate $\hat S(s)$. The independent evaluator keeps continuous positions rather than rounding them to those nine states.

**Choosing what to optimise.** Let $D(s)$ count handoffs at nominal times. Both terms count events, so the search can combine them without a conversion to labour cost.

$$
J_{\alpha}(s)=(1-\alpha)\hat S(s)+\alpha D(s).
$$

At $\alpha=0.25$, one extra nominal handoff must save more than one third of an expected handoff to improve the score. The weight is not the probability of a normal shift. To examine moves quickly, the search prices one or two preceding jobs, starting each short history at zero.

$$
C_{\alpha,\beta}=(1-\beta)J_{\alpha}^{(1)}+\beta J_{\alpha}^{(2)}.
$$

The selected $\beta=0.75$ puts three quarters of the local score on two predecessors. The full check uses the entire history. Neither weight enters the simulator. [Selection evidence](#53-weight-and-method-selection) · [Derivation and references](experiments/heijunka/HEIJUNKA.pdf)

**Building a sequence.** All three starts use the same Greedy order and different random streams.

1. **A · Annealing.** Swap vehicles, reverse a segment or move a vehicle earlier. At temperature $\tau$, a local cost increase $\delta>0$ is accepted with probability $\exp(-\delta/\tau)$. This lets the search leave a local minimum.
2. **B · Whole-sequence refinement.** Estimate the later effects of each replacement and propose disjoint swaps. Recompute the full score. If the batch fails to improve it, halve the batch until it improves or no swap remains.
3. **C · Final swaps.** Keep the candidate with the lowest full score across the three runs of A and B. Accept a final swap only when it lowers estimated risk without increasing nominal handoffs.

Every scored order must preserve the demand vector. The procedure is a heuristic and does not certify optimality. [Python search](experiments/heijunka/paired_search.py) · [Rust implementation](web/heijunka/engine/src/search.rs) · [Whole-line refinement](web/heijunka/engine/src/search/line.rs)

## 4. Training data and protocol

HEIJUNKA+ does not train a model. Training applies to the earlier learned baselines and the local RLsto reproduction. The study uses the `main_analysis` files from [Freiburg revision `3561435`](https://github.com/InformationSystemsFreiburg/stochastic_mms_dataset/tree/3561435eb646b1eaab0f6a18ba6a7c726be0b2e0). The [loader](experiments/heijunka/benchmark.py) checks the input digest.

| Panel | Layouts | Plans | Use |
|---|---:|---:|---|
| Public fit | 108 | 1,080 | Earlier model fitting. |
| Public development | 36 | 360 | Choose weights and search operations. |
| Public test | 72 | 720 | Component ablations, crossover and timing studies. Earlier experiments had seen these orders. |
| All public | 216 | 2,160 | The three rows above combined. Main comparison against the earlier methods, not an independent test. |
| New orders | Same 72 test layouts | 720 | Ten new demand vectors per layout after the method choice. No overlap with public vectors on that layout. |

**New demand.** The generator assigns the required number of vehicles to models with equal probabilities, using seed `20261229`. It rejects repeated vectors on each layout. These are new combinations of model counts on known equipment. The policy’s training distribution may also generate such combinations.

**Shared evaluation.** Each scheduler commits to one order before scoring. For a given plan, position, station and scenario, all methods receive the same normal draw even when they place different models there. The evaluator first checks counts and the 300-second planning ceiling. This ceiling does not give every method the same computing budget.

**Uncertainty.** Subtract the comparator’s result from HEIJUNKA+ on each plan. Average the ten differences on a layout, then resample whole layouts within each order length 10,000 times. The reported 95% intervals use the 2.5th and 97.5th percentiles. Negative differences favour HEIJUNKA+. Intervals describe variation across these layouts, not uncertainty about a factory deployment.

**Policy training.** The local reproduction trains a separate two-layer network with 64 hidden units per layer for **each of the 216 layouts**, including the test layouts. It uses proximal policy optimisation (PPO), a training seed of `20261228` and 50 million actions per layout. The input contains remaining demand and indicators of overload at the 25th, 50th and 75th percentiles of processing time. At inference the policy takes the highest-scoring available model. The nominal and sampled variants differ in how they update the simulated operator position while building the order.

[Protocol and source hashes](experiments/heijunka/results/paired/protocol.json) · [Selection record](experiments/heijunka/results/paired/lock.json) · [Training configuration](experiments/heijunka/results/paired/training.json) · [Paired analysis](experiments/heijunka/paired_report.py)

## 5. Results

### 5.1 Public benchmark

![Fifteen local scheduling methods ranked by return handoffs, with open-rule results alongside](image/heijunka/benchmark.png)

*Figure 2. Mean handoffs per schedule on all 2,160 public plans. Circles require return. Triangles allow an open finish. The two leading methods exchange places when the rule changes. [Source](experiments/heijunka/results/paired/summary.json)*

**Table 1. All 15 methods under one evaluator.** Short and long give return means for 15–25 and 100–300 vehicles respectively, with 1,080 plans in each group. Nominal, excess and residual use return. Arrows indicate the preferred direction. Bold marks the smallest mean, not a significance test.

| Method | Short ↓ | Long ↓ | Return ↓ | Open ↓ | Nominal ↓ | Excess ↓ | Residual TU ↓ |
|---|---:|---:|---:|---:|---:|---:|---:|
| **HEIJUNKA+** | **6.33** | **89.41** | **47.87** | 45.40 | **11.57** | **6.95** | **637.27** |
| Long hybrid | 8.51 | 95.34 | 51.92 | **44.36** | 22.59 | 7.18 | 723.38 |
| Original hybrid | 8.53 | 98.41 | 53.47 | 46.08 | 23.89 | 7.64 | 733.90 |
| No annealing | 8.46 | 101.97 | 55.21 | 48.26 | 24.11 | 8.19 | 761.90 |
| Short memory | 8.61 | 105.14 | 56.87 | 49.62 | 26.86 | 8.56 | 819.55 |
| Adaptive selector | 8.61 | 121.13 | 64.87 | 58.86 | 28.39 | 11.86 | 1,042.16 |
| Tabu search | 8.52 | 121.37 | 64.94 | 59.08 | 28.17 | 12.08 | 1,059.15 |
| Simulated annealing | 8.66 | 123.52 | 66.09 | 60.55 | 29.95 | 12.63 | 1,123.34 |
| Genetic search | 8.46 | 124.89 | 66.68 | 61.44 | 29.85 | 13.36 | 1,192.03 |
| Greedy | 8.99 | 140.37 | 74.68 | 70.87 | 15.89 | 15.19 | 1,207.10 |
| Local RLsto | 8.49 | 152.64 | 80.56 | 74.80 | 49.96 | 20.67 | 1,635.75 |
| Sampled RLsto | 8.90 | 161.06 | 84.98 | 79.07 | 62.71 | 22.31 | 1,767.47 |
| Linear PPO | 11.92 | 164.40 | 88.16 | 82.22 | 54.18 | 27.17 | 2,460.96 |
| Random order | 11.01 | 184.73 | 97.87 | 92.67 | 78.14 | 24.11 | 1,790.16 |
| Model blocks | 14.86 | 358.60 | 186.73 | 182.37 | 185.16 | 75.72 | 6,699.58 |

Under return, HEIJUNKA+ reduced the long hybrid’s mean by **7.80%**, or 4.05 handoffs per schedule (95% interval 3.78 to 4.33 fewer). It won on 2,126 plans, tied on none and lost on 34. Counting each distinct demand vector only once gives 47.93 against 51.98. **The long hybrid leads under open.**

**How to read the last two columns.** Excess counts calls beyond the first for one helper covering up to 20 consecutive stations in the same physical cycle. Vehicle position and station offset together determine that cycle. The grouping follows the setting discussed by [Kotani et al. (2004)](https://doi.org/10.11221/jima.54.399). Residual measures unfinished work when a helper takes only the remainder. This changes the operator’s path, so we simulate it separately. Residual TU are not seconds saved. [Partial-assistance analysis](experiments/heijunka/partial_time.py)

### 5.2 New orders on known layouts

**Table 2. Paired comparison on 720 new demand plans.** The comparator is the long hybrid, the best earlier method under return in Table 1. Differences use unrounded plan scores.

| Outcome ↓ | Long hybrid | HEIJUNKA+ | Difference | 95% layout interval |
|---|---:|---:|---:|---:|
| Return handoffs | 49.35 | **45.64** | −3.71 | [−4.12, −3.29] |
| Open handoffs | **42.25** | 43.13 | +0.88 | [+0.51, +1.26] |
| Nominal handoffs | 21.35 | **10.98** | −10.37 | [−11.62, −9.12] |
| Excess calls | 6.63 | **6.38** | −0.25 | [−0.32, −0.19] |
| Residual work (TU) | 675.72 | **602.18** | −73.54 | [−102.93, −45.48] |

The 7.51% reduction concerns return handoffs. Simultaneous excess calls fell by only 0.25 per schedule. A lower total does not establish that a shift needs fewer relief workers.

<p align="center"><img src="experiments/heijunka/figures/boundary.png" width="560" alt="Paired differences on 72 layouts. The overall return estimate lies left of zero and the open estimate right of zero."></p>

*Figure 3. Each line joins two scores for the same layout, averaged over ten new orders. Points left of zero favour HEIJUNKA+. The bottom row shows the means and 95% intervals. [Vector figure](experiments/heijunka/figures/boundary.pdf) · [Per-order evidence](experiments/heijunka/results/paired/fresh.npz)*

### 5.3 Weight and method selection

![Development grid of simulated and nominal handoffs over 25 pairs of alpha and beta, with rejected pairs crossed out and the selected pair outlined](experiments/heijunka/figures/weights.png)

*Figure 4. Each cell is a mean over 360 development plans. Crosses mark violations of either nominal constraint. The outline marks the selected pair. [Grid results](experiments/heijunka/results/paired/grid.npz) · [Vector figure](experiments/heijunka/figures/weights.pdf)*

We varied both weights from 0 to 1 in increments of 0.25. Each pair used one run of A and B. A candidate had to match or beat Greedy’s mean nominal count under **both** rules. Fifteen of the 25 pairs passed. The selection rule then minimised simulated return handoffs, breaking ties by nominal count and then by name. We used the same rule to choose the search operations.

| Development candidate | Return ↓ | Nominal return ↓ | Nominal open ↓ | Decision |
|---|---:|---:|---:|---|
| Greedy | 68.89 | 14.60 | 11.53 | Nominal ceilings |
| AB, α = 0, β = 0.75 | 43.55 | 18.07 | 16.43 | Lowest simulated mean, fails both ceilings |
| AB, α = 0.25, β = 0.50 | 44.86 | 11.85 | 10.42 | Eligible neighbouring pair |
| AB, α = 0.25, β = 0.75 | 44.72 | 12.04 | 10.65 | Selected weights |
| ABC, one start | 44.65 | 11.97 | 10.59 | Eligible |
| ABC, one sixth of the search budget | 46.52 | 12.47 | 11.01 | Not selected |
| AB optimised for open | 48.36 | 17.23 | 9.72 | Fails the return ceiling |
| Risk only with C | 44.13 | 19.43 | 17.81 | Fails both ceilings |
| **Three AB starts, then C** | **44.37** | **11.59** | **10.20** | **Selected among eligible variants** |

This procedure selects among the settings tested. It does not show that either weight is optimal between grid points. [All candidate scores and decisions](experiments/heijunka/results/paired/lock.json)

### 5.4 Failures and the last vehicle

![Return-rule difference for every new order against the long hybrid, grouped by order length. Thirteen of the sixteen losses are in the 300-vehicle group.](image/heijunka/failures.png)

*Figure 5. Each point is one new order. HEIJUNKA+ won 704 comparisons, tied none and lost 16. The largest loss was order 5810, with 259.08 handoffs against 253.56. [Source](experiments/heijunka/results/paired/fresh.npz)*

**Why the ranking reverses.** Until the last vehicle, return and open give identical operator positions for a fixed sequence and scenario. The extra handoffs are exactly the stations where the last task fits inside the station but finishes beyond one cycle. The long hybrid adds 7.10 such handoffs per schedule and HEIJUNKA+ adds 2.51. That difference of 4.59 offsets HEIJUNKA+’s 0.88 disadvantage under open.

Of the 704 return wins, 149 remained wins, 549 became losses and six became ties. All 16 return losses remained losses. The comparison above **rescores the same schedules**. A second experiment changed the objective before the search, holding the other operations fixed.

| Three starts of AB without C, 720 public test plans | Return ↓ | Open ↓ | Nominal return ↓ |
|---|---:|---:|---:|
| Search for return | **45.60** | 43.06 | **11.04** |
| Search for open | 49.11 | **41.96** | 16.09 |

A planner should establish the actual end-of-shift rule before requesting a new order. [Objective experiment](experiments/heijunka/results/paired/numerics.json)

### 5.5 Component ablations

**Table 3. All eight combinations of A, B and C.** The first eight rows start once from Greedy. The last two provide context. All rows use the same 720 public test plans, not the 720 new orders.

| Search operations | Return ↓ | Nominal ↓ | Excess ↓ | Residual TU ↓ |
|---|---:|---:|---:|---:|
| Greedy only | 72.14 | 15.69 | 14.01 | 1,165.61 |
| C · Final swaps | 64.99 | 13.38 | 11.61 | 907.41 |
| B · Refinement | 50.87 | 12.84 | 7.70 | 672.39 |
| B + C | 50.61 | 12.50 | 7.64 | 665.25 |
| A · Annealing | 47.11 | 15.40 | 6.69 | 665.02 |
| A + C | 46.80 | 14.56 | 6.62 | 652.90 |
| A + B | 45.97 | 11.55 | 6.47 | 614.60 |
| A + B + C | 45.89 | 11.43 | 6.45 | 612.17 |
| **HEIJUNKA+ · Three starts, then C** | **45.55** | **10.99** | **6.37** | **602.73** |
| Earlier long hybrid | 49.41 | 21.31 | 6.69 | 678.74 |

![Factorial effects of annealing, refinement and final swaps, plus pairwise and three-way interactions with 95 percent intervals](experiments/heijunka/figures/contrasts.png)

*Figure 6. Each main effect averages the change from switching one operation on over the four settings of its partners. Diamonds show interactions. Bars are 95% layout intervals. [Contrasts](experiments/heijunka/results/paired/sensitivity.json) · [Vector figure](experiments/heijunka/figures/contrasts.pdf)*

**The starting order changes the value of a step.** C alone removes 7.15 handoffs from Greedy. After A and B it removes just 0.073. A and B overlap in the improvements they find. Their interaction is +8.40 handoffs (95% interval +7.91 to +8.89), so adding their separate gains overstates what they achieve together.

**Restarts versus final swaps.** Moving from one to three starts with C reduced the mean by 0.341 (95% interval 0.261 to 0.424 fewer). Adding C to three AB starts reduced it by 0.047 (0.025 to 0.073 fewer). Extra starts also cost more computation. [Factorial runs](experiments/heijunka/results/paired/holdout_factors.npz) · [Paper, Tables 4–6](experiments/heijunka/HEIJUNKA.pdf)

**Can a learned policy supply a better start?** The [crossover experiment](experiments/heijunka/results/paired/crossovers.json) applies the same search operations to two different initial orders. The difference is local RLsto minus Greedy.

| Operation after initial order | Greedy start ↓ | RLsto start ↓ | Difference | 95% interval |
|---|---:|---:|---:|---:|
| None | **72.14** | 75.10 | +2.96 | [−1.89, +8.45] |
| B | 50.87 | **49.98** | −0.88 | [−1.22, −0.57] |
| ABC, one start | **45.89** | 45.93 | +0.04 | [−0.07, +0.15] |

RLsto gave B a better starting order on average. After the full sequence of operations the interval included zero. That does not establish equivalence.

### 5.6 Policy reproduction and training diagnostics

[Brammer et al. (2022), §7.1](https://doi.org/10.1007/s00291-021-00652-x) report 57.84 handoffs for RLsto and 62.44 for simulated annealing. These are published results, not rows produced by our evaluator. The local RLsto result is **80.56 under return and 74.80 under open**. Dropping the return requirement alone does not recover the reported score.

![Cumulative training cost across 216 local policies declines and then rises before the end of the 50 million actions per policy](image/heijunka/training-curve.png)

*Figure 7. The lowest logged cumulative mean cost was 1.0353 at 16,167,680 actions per policy. It rose to 1.7286 at 50 million. An invalid choice incurs ten penalty points. Training cost per action is not handoffs per schedule. [Training log](experiments/heijunka/results/paired/training_curve.tsv)*

<p align="center"><img src="experiments/heijunka/figures/training.png" width="600" alt="Each point is one layout policy. Invalid training actions occur much more often for the longer orders. Diamonds mark length-group means."></p>

*Figure 8. A policy can select a model whose demand is exhausted during training. That consumes an action without advancing the order. The dashed line marks 50%. At inference only available models can be selected. [Diagnostics](experiments/heijunka/results/paired/training_diagnostics.json) · [Vector figure](experiments/heijunka/figures/training.pdf)*

Across 10.8 billion actions, 14.35% were invalid. In 28 of 216 policies, more than half were invalid. On the other 188 layouts, local RLsto averaged 63.00 handoffs, Greedy 62.97 and HEIJUNKA+ 40.73. Removing those layouts also changes the mix of schedule lengths. This diagnostic cannot explain the replication gap by itself.

We matched the reported action budget but did not have the authors’ training code, weights or complete settings. Our [PyTorch implementation](experiments/heijunka/rlsto.py) and [CUDA kernel](experiments/heijunka/rlsto.cu) differ from the original software. We used one training seed and did not select a checkpoint from the curve. [Saved policy weights](experiments/heijunka/results/paired/rlsto.npz) · [Action accounting](experiments/heijunka/training_diagnostics.py)

### 5.7 Robustness and computation time

**Noise sensitivity.** We rescored fixed sequences on the 720 public test plans while changing the standard deviation of task times. The evaluator retained the return rule. These are sensitivity runs with a separate random stream, not new selection results.

| Standard deviation (TU) | Long hybrid ↓ | HEIJUNKA+ ↓ |
|---:|---:|---:|
| 5 | 29.31 | **23.71** |
| 7.5 | 37.97 | **33.45** |
| 10 | 49.40 | **45.60** |
| 12.5 | 62.77 | **59.47** |
| 15 | 77.39 | **74.47** |

The advantage narrowed as variability rose. Three [search seeds](experiments/heijunka/results/paired/summary.json) gave 45.552, 45.534 and 45.517 return handoffs. Changing the position grid from 5 to 9 to 17 states gave 45.633, 45.552 and 45.531. The final method retained nine states. [Noise and seed results](experiments/heijunka/results/paired/sensitivity.json) · [Position-grid results](experiments/heijunka/results/paired/numerics.json)

**Planning cost.** Median single-thread CPU times were 0.523 ms for trained local RLsto, 17.687 ms for the long hybrid and 52.929 ms for HEIJUNKA+. These exclude policy training and simulation. They are research timings, not browser latency. The selected search traded speed for fewer return handoffs. [Timing and crossover runs](experiments/heijunka/crossovers.py) · [Report, Appendix D](experiments/heijunka/HEIJUNKA.pdf)

## 6. Research history

The identifiers below index the experiments in this guide. The archive retains the original filenames and method keys. The first studies used a different duration sampler. We kept their orders and rescored them for Table 1 rather than comparing incompatible scores.

| ID | Question | Result and decision | Evidence |
|---|---|---|---|
| E00 | Are the public files distinct? | Three duplicate files beyond the first occurrence. Retain the published panel and check a distinct subset. | [Audit](experiments/heijunka/results/audit.json) |
| E01 | Which of the earlier methods should serve as control? | The long hybrid led the earlier development comparison. Keep its sequences, not its old scores. | [Selection](experiments/heijunka/results/selection.json) · [Plans](experiments/heijunka/results/plans.npz) |
| E02 | Does the earlier result persist with matched proposal counts and new draws? | The long hybrid beat the matched annealing and tabu controls under the earlier evaluator. | [Confirmation](experiments/heijunka/results/confirmation.json) · [Stress runs](experiments/heijunka/results/stress.json) |
| E03 | What should all methods share? | Fix clipping, 100 draws, both end rules, layout splits and count checks. | [Protocol](experiments/heijunka/results/paired/protocol.json) |
| E04 | Can the local policy repeat the published result? | Trained 216 policies. The reproduction fell short. | [Training](experiments/heijunka/results/paired/training.json) · [Diagnostics](experiments/heijunka/results/paired/training_diagnostics.json) |
| E05 | Which local weights meet the nominal constraints? | 15 of 25 pairs passed. Select 0.25 and 0.75. | [Grid](experiments/heijunka/results/paired/grid.npz) |
| E06 | Which search should proceed to comparison? | Select three starts and one final swap pass. Reject the unconstrained risk-only alternative. | [Candidates](experiments/heijunka/results/paired/components.npz) · [Lock](experiments/heijunka/results/paired/lock.json) |
| E07 | Which operations contribute? | All eight combinations show diminishing gains from C after A and B. | [Factors](experiments/heijunka/results/paired/holdout_factors.npz) |
| E08 | Does the seed determine the result? | The range across three runs was below 0.04 handoffs. No seed selection. | [Second seed](experiments/heijunka/results/paired/seed2.npz) · [Third seed](experiments/heijunka/results/paired/seed3.npz) |
| E09 | Does the final-position objective matter? | Search for open improved open scores but hurt return scores. | [Numerical study](experiments/heijunka/results/paired/numerics.json) |
| E10 | Which of the 15 methods leads on the public panel? | HEIJUNKA+ leads under return. The long hybrid leads under open. | [Public panel](experiments/heijunka/results/paired/public.npz) |
| E11 | Does the result hold on new demand? | 704 wins and 16 losses against the long hybrid under return. | [New orders](experiments/heijunka/results/paired/fresh.npz) |
| E12 | Should a learned policy replace Greedy as the starting point? | Improvement with B alone. No clear advantage after ABC. | [Crossovers](experiments/heijunka/results/paired/crossovers.json) |
| E13 | Does variability erase the difference? | The gap narrowed but remained favourable across the five tested noise levels under return. | [Sensitivity](experiments/heijunka/results/paired/sensitivity.json) |

[Experiment guide](experiments/heijunka/README.md) · [Earlier archive](experiments/heijunka/results/) · [Paired archive](experiments/heijunka/results/paired/)

## 7. Limitations and threats to validity

- **Exposure to earlier results.** The public benchmark includes tuning cases. The new orders reuse physical layouts. Neither comparison estimates performance on an unseen factory.
- **Scope of the baseline.** A local port with the same action budget is not the authors’ implementation. The results do not establish superiority over published RLsto or all available scheduling methods.
- **End-of-shift policy.** The return result does not apply unchanged to open schedules. Neither model describes a handover with unfinished work carried into the next shift.
- **Shared resources.** The excess-call calculation omits travel time and help spanning multiple cycles. A handoff count cannot determine staffing, lost output, injury risk or money saved.
- **Uncertainty.** The intervals keep plans on a layout together. They do not account for multiple exploratory comparisons, alternative modelling assumptions or independent policy retraining.
- **Deployment.** The planner uses a fixed public line profile. It cannot verify parts availability, locked customer sequences, due dates or the availability of a relief worker. The 3D illustrations do not show measured vehicle positions.

## 8. Reproducibility

### Check the archived results without a GPU or a dataset download

Use a clean checkout and CPython 3.10 in a virtual environment. Run from the repository root. The study has its own dependency file.

```bash
python -m pip install -r experiments/heijunka/requirements.txt
python experiments/heijunka/check_results.py
python -m pytest -q experiments/heijunka
python experiments/heijunka/readme_figures.py
```

The [verifier](experiments/heijunka/check_results.py) checks the hashes of 20 archived files and the frozen study sources. It recomputes means from scenario counts, checks method tables and selection decisions, compares order mixes and rebuilds the paired intervals used by the [web application](web/heijunka/evidence.json). This checks saved evidence. It does not run training or generate new schedules. [GitHub Actions](.github/workflows/heijunka.yml) runs the verifier and the evaluator tests.

To inspect a single result, use the panel and the plan ID together. IDs repeat across panels. This example retrieves the largest loss from Figure 5.

```python
import numpy as np

with np.load('experiments/heijunka/results/paired/fresh.npz') as panel:
    row, = np.flatnonzero(panel['ids'] == 5810)
    methods = panel['methods'].tolist()
    counts = panel['counts'][row]
    for method in ('hybrid_long', 'HEIJUNKA+'):
        print(method, counts[methods.index(method)].mean())
```

### Rebuild the paper and figures

```bash
python experiments/heijunka/paper.py
```

The [report builder](experiments/heijunka/paper.py) checks the result hashes, fills the [LaTeX source](experiments/heijunka/paper.tex) and renders [five diagrams and plots](experiments/heijunka/paper_figures.py) as vector PDFs and PNGs. It requires pdfLaTeX and Times New Roman for the plots. The [experiment guide](experiments/heijunka/README.md) lists the TeX packages. No training or original demand files are needed for this step.

### Resimulate or retrain

Use a separate checkout to avoid overwriting the stored results and timings. The first data-dependent command downloads the pinned Freiburg archive and verifies `main_analysis`. The full [run order](experiments/heijunka/README.md#menjalankan-ulang) covers the earlier study, the selection lock, schedule generation, policy diagnostics and paired evaluation.

1. **Replay saved schedules.** From `experiments/heijunka/`, run `python training_diagnostics.py` and `python paired_report.py`. The report checks demand, replays five core schedules per plan and rebuilds the paired estimates.
2. **Generate schedules with saved policies.** Run `python paired_study.py select`, then `python paired_study.py factors`, `python numerics.py` and `python paired_study.py compare`. Follow the guide for crossovers, sensitivity and the final report.
3. **Retrain the policies.** The recorded run used PyTorch `2.13.0+cu126` on an NVIDIA GeForce RTX 4060 Laptop GPU. In a clean workspace with a compatible CUDA installation, run `python rlsto.py --smoke` before `python rlsto.py`. The trainer resumes a matching local checkpoint if present. Training and timing can vary by machine.

## 9. Repository layout

```text
README.md                          Study, results and planner walkthrough
CITATION.cff                       Project citation
experiments/heijunka/
  HEIJUNKA.pdf                     Technical report with appendices
  paper.tex, paper.py               Manuscript and table builder
  paper_figures.py, figures/        Paper diagrams in PDF and PNG
  readme_figures.py                 Benchmark, failure and training plots
  benchmark.py, run.py, confirm.py  Earlier comparison and input loader
  paired_search.py, paired_eval.py  Final search and common evaluator
  paired_study.py, paired_report.py Selection, schedules and paired estimates
  rlsto.py, rlsto.cu                Policy training and GPU environment
  crossovers.py, numerics.py        Initial order and position-grid experiments
  robustness.py, partial_time.py    Noise, interactions and residual work
  results/                          Earlier method records and schedules
    paired/                         Frozen protocol, decisions, weights and scores
  check_results.py, test_*.py       Offline replay checks and evaluator tests
image/heijunka/                     Additional README plots
web/heijunka/                       Rust and WebAssembly planner
  engine/                           CSV validation, sequence search and scenarios
  src/                              Preparation, map, settings and shift brief
  evidence.json                     Paired results displayed in the app
web/assets/HEIJUNKA-demo.mp4        Full video, separate from the README preview
web/publish.py                      Static site builder
```

The raw Freiburg archive and optimizer checkpoints stay outside the research package. The saved evaluation arrays contain orders, scores and scenario counts. The [previous HomoloGuard project](HOMOLOGUARD.md), its [experiment registry](experiments/REGISTRY.md) and its [web review](https://eycoo.github.io/TDIC-Innovation/homologuard/) are separate from HEIJUNKA+.

## 10. Pre-shift planning application

[Open the planner](https://eycoo.github.io/TDIC-Innovation/). The interface is in Indonesian. A [Rust engine](web/heijunka/engine/src/lib.rs) runs locally through WebAssembly in a [browser worker](web/heijunka/worker.js). After the static assets load, no server needs the order. Export the draft before reloading or changing devices.

![The browser station map with the proposed sequence and the selected position compared against the original order](image/heijunka-map.webp)

*Figure 9. Rows are stations. Columns are positions in the vehicle order, not physical clock cycles. A cell counts scenarios requiring help out of 100. A heavy outline marks an increase, so colour is not the only cue.*

**Try the example.** The built-in profile uses 15 stations, a 90 TU cycle, a 150 TU station limit and models A–J. The example uses eight of those models. Leave **Wajib kembali ke awal stasiun** enabled to reproduce the comparison below. **Selesai di posisi terakhir** changes the rule for a new calculation.

| Demo | What to do |
|---|---|
| 00:04 · [Validate](web/heijunka/src/prepare.rs) | Choose **Uji CSV bermasalah**. Model K is unknown on data rows 4 and 11. Both actions stay blocked until the file is valid. Select **Muat data contoh valid**. |
| 00:10 · [Compare](web/heijunka/src/review.rs) | Choose **Susun usulan**, then switch between **Urutan awal** and **Peta usulan**. Eight positions change. Every model count stays the same. |
| 00:17 · Inspect | Select unit 7, then unit 15. At the last position, compare stations 3, 7, 9 and 11 in the right panel. |
| 00:23 · [Decide](web/heijunka/src/brief.rs) | Choose **Pakai usulan ke lembar pengarahan** or **Pertahankan urutan awal**. Check materials, sequence commitments and deadlines before using the draft. |
| [Brief and export](web/heijunka/src/dialogs.rs) | On mobile, use **Urutan**, **Stasiun** and **Ringkas**. Choose **Unduh CSV lokal** or print the briefing. This does not dispatch an order to a production line. |

For a locked sequence choose **Periksa saja**. It skips the search and maps the original order. To use a local CSV, supply exactly the columns `posisi,model`, with each position from 1 to the order length present once, up to 400 vehicles. Importing a file does not replace the line profile. [CSV parser](web/heijunka/engine/src/csv.rs) · [Scenario generator](web/heijunka/engine/src/scenarios.rs)

| Built-in example | Model sequence in position order | Mean handoffs ↓ |
|---|---|---:|
| Original or fixed-order check | `FIECJBDJFGBJCEC` | 11.48 |
| Proposal | `CIECJBDJECJFGBF` | 7.57 |

The last position changes from C to F. These cells compare the same **position**, not the same vehicle. They explain why a planner may need to move help even when the total improves.

| Station at position 15 | Original, out of 100 ↓ | Proposal, out of 100 ↓ | Change |
|---|---:|---:|---:|
| 3 | 39 | 100 | ↑ 61 |
| 7 | 99 | 0 | ↓ 99 |
| 9 | 99 | 4 | ↓ 95 |
| 11 | 0 | 76 | ↑ 76 |

**Run locally.** Use stable Rust with 2024 edition support and Python 3.10 or later. The engine tests use the checked-in tables and do not need the research dependencies. Run from the repository root.

```bash
cargo test --locked --manifest-path web/heijunka/Cargo.toml -p engine
rustup target add wasm32-unknown-unknown
cargo install wasm-bindgen-cli --version 0.2.131 --locked
python -I web/publish.py
python -m http.server 8094 --bind 127.0.0.1 --directory build/pages
```

Open [localhost:8094](http://127.0.0.1:8094/). The server delivers static files only. [Build script](web/publish.py) · [Pages workflow](.github/workflows/pages.yml) · [3D scenes](web/heijunka/scenes/)

## 11. Challenge, licence and citation

**Challenge.** HEIJUNKA+ is an independent Innovation Idea project for the Toyota Indonesia Digital Innovation Challenge 2026, Enterprise DX (Manufacturing). The study evaluates a pre-shift planning decision. It does not report a competition score, a deployment at Toyota or production savings.

**Data and rights.** The [Freiburg dataset](https://github.com/InformationSystemsFreiburg/stochastic_mms_dataset/tree/3561435eb646b1eaab0f6a18ba6a7c726be0b2e0) supplies the public instances. The example profile derives from `main_analysis/Unique_Mut_0/instance306.mix`. Consult the source repository for data terms. No open-source licence is granted for this project as a whole. Third-party material retains its own terms. [NumPy notice](web/heijunka/engine/NUMPY-LICENSE.txt) · [Inter font licence](web/assets/Inter-LICENSE.txt)

**Citation.** Cite the [project](CITATION.cff), [underlying study](https://doi.org/10.1007/s00291-021-00652-x) and dataset separately. The [technical report](experiments/heijunka/HEIJUNKA.pdf) includes the mathematical derivation, experimental details and full references.

```bibtex
@software{farras_heijunka_plus,
  author = {Farras, Ahmad Naufal},
  title  = {{HEIJUNKA+}: Pre-Shift Sequencing for Mixed-Model Assembly Lines},
  url    = {https://github.com/eycoo/TDIC-Innovation}
}

@article{brammer2022stochastic,
  author  = {Brammer, J. and Lutz, B. and Neumann, D.},
  title   = {Stochastic mixed model sequencing with multiple stations using
             reinforcement learning and probability quantiles},
  journal = {OR Spectrum},
  year    = {2022}, volume = {44}, pages = {29--56},
  doi     = {10.1007/s00291-021-00652-x}
}

@misc{freiburg_stochastic_mms,
  title = {Dataset with Stochastic Mixed Model Sequencing Problems},
  url   = {https://github.com/InformationSystemsFreiburg/stochastic_mms_dataset/tree/3561435eb646b1eaab0f6a18ba6a7c726be0b2e0}
}
```

The figures use Matplotlib and the archived study outputs. The writing and figure review followed procedures from [Kassis et al., Scientific Agent Skills](https://arxiv.org/abs/2609.00065).
