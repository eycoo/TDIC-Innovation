<h2 align="center">HEIJUNKA+<br>Pre-Shift Sequencing for Mixed-Model Assembly Lines</h2>

<p align="center">
  <a href="web/heijunka/engine/"><img src="https://img.shields.io/badge/Rust-2024-98442b.svg" alt="Rust 2024 edition"></a>
  <a href="web/heijunka/Cargo.toml"><img src="https://img.shields.io/badge/Yew-0.23-146047.svg" alt="Yew 0.23"></a>
  <a href="web/heijunka/worker.js"><img src="https://img.shields.io/badge/WebAssembly-in%20browser-5145aa.svg" alt="WebAssembly in the browser"></a>
  <a href="web/heijunka/evidence.json"><img src="https://img.shields.io/badge/Paired%20study-720%20orders-174ba5.svg" alt="Paired simulation study on 720 orders"></a>
  <img src="https://img.shields.io/badge/TDIC%202026-Enterprise%20DX-a50024.svg" alt="TDIC 2026 Enterprise DX">
</p>

<p align="center">
  <b>Which stations will need help, and what changes if we move a vehicle?</b><br>
  Compare two build sequences before a shift, or inspect a fixed order without changing it.
</p>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="image/heijunka-poster.webp">
    <a href="https://eycoo.github.io/TDIC-Innovation/assets/HEIJUNKA-demo.mp4">
      <img src="image/heijunka-demo.webp" width="768" alt="HEIJUNKA+ walkthrough. A planner compares the original and proposed station maps, chooses a sequence and opens the mobile shift brief. Select to play the full video.">
    </a>
  </picture>
</p>

<p align="center">
  <strong><a href="https://eycoo.github.io/TDIC-Innovation/">Open the planner</a></strong> ·
  <a href="https://eycoo.github.io/TDIC-Innovation/assets/HEIJUNKA-demo.mp4">Watch the full demo (37 s, 1080p60)</a> ·
  <a href="image/heijunka-map.webp">Inspect the station map</a>
</p>

<p align="center">
  <b>Toyota Indonesia Digital Innovation Challenge 2026</b> · Innovation Idea · Enterprise DX (Manufacturing)<br>
  Organised by PT Toyota Motor Manufacturing Indonesia. Independent student prototype using public benchmark data.
</p>

<table align="center">
  <tr><th>Innovator</th><th>Campus</th><th>Programme</th></tr>
  <tr><td>Ahmad Naufal Farras</td><td>Institut Teknologi Sepuluh Nopember, Indonesia</td><td>Rekayasa Kecerdasan Artifisial</td></tr>
</table>

## Try the demo

[Open HEIJUNKA+](https://eycoo.github.io/TDIC-Innovation/) with the built-in 15-vehicle order. No sign-in or file upload is required. The interface is in Indonesian.

| In the video | Follow along in the planner |
|---|---|
| 00:04 · Validate | Select **Uji CSV bermasalah**. Model K is outside the profile. The planner flags data rows 4 and 11 and blocks both actions. Select **Muat data contoh valid** to restore the example. |
| 00:10 · Compare | Select **Susun usulan**. Switch between **Urutan awal** and **Peta usulan**. Eight positions change while the count of every model stays the same. |
| 00:17 · Inspect | Select unit 7, then unit 15. On the proposed map, compare stations 3 and 7 in the right panel. A smaller total can hide a new concentration of work. |
| 00:23 · Decide | Use **Pakai usulan ke lembar pengarahan** to draft the proposed order or **Pertahankan urutan awal** to keep the original. Select **Unduh CSV lokal** to preview the export. |
| 00:31 · Brief | On a narrow screen, **Urutan** lists vehicles, **Stasiun** groups attention points and **Ringkas** shows totals and export options. |

**If the order is locked**, choose **Periksa saja** in the first screen. The engine skips the search. The planner can still prepare a briefing for the original sequence.

## Abstract

Two consecutive vehicles can both require more than one cycle at the same station. The first leaves the operator less room to finish the next task. HEIJUNKA+ estimates where another operator would have to take over the full task. The planner can compare a different order without changing the vehicle mix.

In the built-in example, the proposal reduces the simulated mean from **11.48 to 7.57 handoffs per sequence**. At the last position, however, station 3 needs help in **100 of 100 scenarios**, up from 39. The station map makes that trade-off visible before the planner chooses a draft. A separate [paired study](#4-paired-benchmark) found fewer handoffs than the previous hybrid under one end-of-shift rule and more under the other. Neither result measures savings at a factory.

## Contents

1. [Planning inputs and outputs](#1-planning-inputs-and-outputs)
2. [Reading the station map](#2-reading-the-station-map)
3. [Search and evaluation](#3-search-and-evaluation)
4. [Paired benchmark](#4-paired-benchmark)
5. [Reproduce the example](#5-reproduce-the-example)
6. [Repository guide](#6-repository-guide)
7. [Limits, sources and citation](#7-limits-sources-and-citation)

## 1. Planning inputs and outputs

| Item | What the planner uses |
|---|---|
| Order | A local CSV with the header `posisi,model` and 1–400 data rows. Use every position from 1 to the order length exactly once and one uppercase model code from A through J. [Parser and example](web/heijunka/engine/src/csv.rs) |
| Line | One [public profile](web/heijunka/engine/src/lib.rs) with 15 stations, 10 model types, a cycle of 90 and a station limit of 150. These are benchmark time units, not seconds. |
| End rule | **Wajib kembali ke awal stasiun** requires a return to the station start after the last vehicle. **Selesai di posisi terakhir** allows the operator to finish within the normal station limit. |
| Decision | Inspect a fixed order, accept the proposal or keep the original. The planner checks material availability, sequence commitments and deadlines manually. |
| Output | A local draft with the chosen order, station priorities, a two-column CSV and a printable sheet. Export before reloading. There is no shared session or dispatch to a production line. |

The built-in order and the exported proposal contain the same quantities of all eight models.

```text
Position    01 02 03 04 05 06 07 08 09 10 11 12 13 14 15
Original     F  I  E  C  J  B  D  J  F  G  B  J  C  E  C
Proposed     C  I  E  C  J  B  D  J  E  C  J  F  G  B  F
```

## 2. Reading the station map

[![Proposed sequence with position 15 selected. Station 3 rises from 39 to 100 handoffs out of 100 trials while station 7 falls from 99 to zero.](image/heijunka-map.webp)](image/heijunka-map.webp)

A column is a **vehicle position**, not a clock time. A row is a station. Each cell counts how many of the 100 scenarios required help for that pair. The heavy outline marks an increase in the proposed order. Select a cell to inspect the change without relying on colour.

At position 15 the proposal replaces model C with F. The comparison is between positions, not between two observations of the same car.

| Station at position 15 | Original, out of 100 ↓ | Proposed, out of 100 ↓ | Change |
|---|---:|---:|---:|
| 3 | 39 | 100 | ↑ 61 |
| 7 | 99 | 0 | ↓ 99 |
| 9 | 99 | 4 | ↓ 95 |
| 11 | 0 | 76 | ↑ 76 |

These four cells illustrate a shift in workload. The headline mean uses **all 225 cells**, including those with no handoffs. The [engine test](web/heijunka/engine/src/lib.rs) records both last-position vectors and checks the example totals.

## 3. Search and evaluation

[![HEIJUNKA+ pipeline. Three searches start from the same greedy order. The best candidate undergoes final swaps before both fixed schedules face 100 shared scenarios under each end rule.](experiments/heijunka/figures/pipeline.png)](https://raw.githubusercontent.com/eycoo/TDIC-Innovation/main/experiments/heijunka/figures/pipeline.png)

*Figure 1 from the HEIJUNKA+ paper. Read each grid from left to right, one row at a time. The numbers 0 to 9 correspond to models A to J. The left grid shows the search's starting order, not the original CSV. The right grid shows the proposal.* [Open the full-size diagram](https://raw.githubusercontent.com/eycoo/TDIC-Innovation/main/experiments/heijunka/figures/pipeline.png)

**Generating a candidate.** The [Rust search](web/heijunka/engine/src/search.rs) builds a greedy order that preserves model counts. Three runs start from that order. Each run uses simulated annealing to swap, reverse or insert vehicles (A), then checks how each change affects later vehicles (B). The [whole-line refinement](web/heijunka/engine/src/search/line.rs) weights expected handoffs by 0.75 and handoffs at nominal processing times by 0.25. Only the lowest-scoring candidate enters the final swap stage (C). The search does not guarantee an optimum.

**Scoring the two orders.** The [evaluator](web/heijunka/engine/src/lib.rs) scores both sequences after the search ends. For model $m$ at station $k$, the public profile gives the nominal processing time $\mu_{mk}$. Both sequences use the same [standard normal draw](web/heijunka/engine/src/scenarios.rs) $Z$ at each position, station and scenario. The evaluator bounds the sampled processing time $p$ between 0 and 150 before adding any work carried over from the previous vehicle.

$$
p = \min(150, \max(0, \mu_{mk} + 10Z))
$$

Each station starts with zero carried work ($w=0$). If $w+p$ exceeds the station limit, a helper takes over the whole task. The evaluator counts one handoff and resets that station's carry to zero. Otherwise the next vehicle inherits $\max(0,w+p-90)$. The limit is 150, except on the last vehicle under the return rule, where it is 90.

For a sequence of $n$ vehicles, let $C_{k,i}$ be the displayed count at station $k$ and position $i$. The average number of handoffs per complete sequence is

$$
\bar H = \frac{1}{100}\sum_{k=1}^{15}\sum_{i=1}^{n} C_{k,i}.
$$

Dividing by 100 averages over scenarios, not vehicles. One vehicle can need help at several stations. A handoff is **not** a line stop, a staffing level or a duration.

## 4. Paired benchmark

The [published aggregate](web/heijunka/evidence.json) covers **720 new orders on 72 layouts**, with 100 scenarios per order. Its control is the previous hybrid search (`hybrid_long`), not the unchanged CSV in the demo. Both rows score the **same stored sequences**. Negative differences favour HEIJUNKA+.

| End rule | Previous hybrid ↓ | HEIJUNKA+ ↓ | Mean difference | 95% interval for the difference |
|---|---:|---:|---:|---:|
| Return required | 49.35 | **45.64** | −3.71 | [−4.12, −3.29] |
| Finish at last position | **42.25** | 43.13 | +0.88 | [+0.51, +1.26] |

With the return requirement, the mean falls by **7.51%** relative to the previous hybrid. Without it, the previous hybrid has the lower mean. Changing the rule in the browser runs a new search, whereas the table isolates the scoring rule by holding the sequences fixed.

The study uses public benchmark layouts, not plant observations. These figures do not establish superiority over a published reinforcement-learning model. This release includes the aggregate comparison and the runnable single-profile planner, not the complete multi-layout research archive.

## 5. Reproduce the example

The [live planner](https://eycoo.github.io/TDIC-Innovation/) runs the calculation in a browser worker. Once the static assets load, the order stays in the current browser session. Opening the link on another device starts a new session.

**Engine only.** Use stable Rust with support for the 2024 edition. The checked-in lookup table is sufficient. No Python packages or external dataset are required for the tests.

```sh
cargo test --locked --manifest-path web/heijunka/Cargo.toml -p engine
```

**Local website.** Install Python 3.10+ and Rust through rustup. Run these commands from the repository root. The CLI version matches the [locked WebAssembly bindings](web/heijunka/Cargo.lock).

```sh
rustup target add wasm32-unknown-unknown
cargo install wasm-bindgen-cli --version 0.2.131 --locked
python -I web/publish.py
python -m http.server 8094 --bind 127.0.0.1 --directory build/pages
```

Open [localhost:8094](http://127.0.0.1:8094/). The server only delivers static files. Leave the return rule enabled and follow [the demo](#try-the-demo). The exported order should read `CIECJBDJECJFGBF` from top to bottom. In fixed-order mode, the original stays `FIECJBDJFGBJCEC` and the mean stays 11.48.

## 6. Repository guide

| Component | Files |
|---|---|
| Planner screens | [Preparation](web/heijunka/src/prepare.rs) · [Map and decision](web/heijunka/src/review.rs) · [Briefing](web/heijunka/src/brief.rs) · [Rules and export](web/heijunka/src/dialogs.rs) |
| Local computation | [Rust engine](web/heijunka/engine/src/) · [Web worker](web/heijunka/worker.js) · [Browser bridge](web/heijunka/bridge.js) |
| Visuals | [Assembly line, validation gate and relief zone](web/heijunka/scenes/) · [Full video](web/assets/HEIJUNKA-demo.mp4) · [Animated preview](image/heijunka-demo.webp) |
| Results and release | [Paired study summary](web/heijunka/evidence.json) · [Static builder](web/publish.py) · [Pages workflow](.github/workflows/pages.yml) |

**Previous project.** [HomoloGuard](HOMOLOGUARD.md) has its own [vehicle type-approval review](https://eycoo.github.io/TDIC-Innovation/homologuard/), submission files and [experiment registry](experiments/REGISTRY.md). Those results are separate from the sequencing study.

## 7. Limits, sources and citation

- **Scope.** Importing a CSV changes the order, not the line profile. The station times and variability are benchmark assumptions. The tool cannot verify parts, operator availability or delivery commitments. The 3D views illustrate the workflow, not measured vehicle locations.
- **Research.** Brammer, Lutz and Neumann (2022), [OR Spectrum, DOI 10.1007/s00291-021-00652-x](https://doi.org/10.1007/s00291-021-00652-x). The line profile comes from [the Freiburg stochastic sequencing dataset](https://github.com/InformationSystemsFreiburg/stochastic_mms_dataset/tree/3561435eb646b1eaab0f6a18ba6a7c726be0b2e0), `main_analysis/Unique_Mut_0/instance306.mix`.
- **Rights.** This independent prototype is not a Toyota production system. No open-source licence is granted for the project as a whole. Third-party material retains its own terms, including the [NumPy notice](web/heijunka/engine/NUMPY-LICENSE.txt) and [Inter font licence](web/assets/Inter-LICENSE.txt).
- **Citation.** Use [CITATION.cff](CITATION.cff) for HEIJUNKA+. Cite the paper and dataset separately when using the benchmark.
