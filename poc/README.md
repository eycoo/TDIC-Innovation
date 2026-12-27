# HomoloGuard proof of concept

The [v5 submission](../submission/) uses [Plan and Prepare](planner/README.md). **Verify** is the earlier, independent experiment on NHTSA crash-test evidence. Its results measure consistency checks, not the accuracy of a type-approval decision or the time a reviewer saves.

See the [experiment registry](../experiments/REGISTRY.md) for development runs, frozen rules and the two holdouts. The `S` labels in this folder's crash experiments identify injected errors, not planner scenarios.

## Layout

| Path | What it is |
|---|---|
| `src/fetch_catalog.py` | Downloads the list of tests for one make from the NHTSA API |
| `src/fetch_tests.py` | Downloads and unpacks the EV export (signals and metadata) for each test |
| `src/hg/load.py` | Reads both export formats (JSON and EV5) into one structure |
| `src/hg/signal.py` | Signal maths: CFC filter (SAE J211), HIC, 3 ms clip, delta-V |
| `src/hg/checks.py` | The checks. Each regulatory value carries its citation; tunable review thresholds are listed in `POLICY` |
| `src/hg/inject.py` | Synthetic evaluation cases, each imitating a documented irregularity pattern |
| `src/run_eval.py` | Runs every check on the unmodified tests, then runs each injected case |
| `results/` | Evaluation output (JSON), the run log, and the frozen v1 rules (`checks_v1_frozen.py`) |
| `data/` | Downloaded NHTSA data. Not tracked in git; see `.gitignore` |

## How to reproduce

The normal offline check uses the archived results, not the raw signals. To rerun the v2 checks from the repository root, download the 125 public exports first. The download is optional. The full evaluation is disk-intensive and originally took about 15 minutes.

```bash
python -I experiments/fetch_crashes.py
python -I poc/src/run_eval.py build/eval_v2.json poc/data/tests poc/data/holdout poc/data/holdout2
```

The fetcher takes the exact cohort membership from `results/eval_v2.json` and stops if any export is missing. Use a clean data directory. The evaluator reads every completed test in each directory. Compare findings and injection counts, not wall-clock times. `src/fetch_catalog.py` can query newer public catalogues but is not needed to reproduce this selection.

## Checks

| ID | Check | Basis |
|---|---|---|
| C1 | Test conditions vs regulation: speed, angle, barrier | 49 CFR 571.208 S5.1.1, S5.1.2, S16.1. For NCAP, the nominal 56.3 km/h stated in NHTSA reports |
| C2 | A channel is an exact or affine copy of another channel, or a near-copy of a sensor at another position | Physics: two sensors cannot record the same noise |
| C3 | Calibration dates vs test date; one serial number at two positions | Instrument records |
| C4 | VIN check digit, VIN model-year code, production status | 49 CFR 565.15 |
| C5 | Reported HIC, its window and the chest 3 ms clip, recomputed from the raw signals | 49 CFR 571.208 S6.2, S6.3 |
| C6 | Floorpan delta-V must be at least the reported impact speed | Physics: at a rigid barrier the vehicle loses at least its impact speed |
| C7 | Point count and time step vs header; data-status flags | Export format |
| C8 | The same signal appears in another test (data reuse) | Index across all tests |

## Evaluation protocol

Three disjoint sets of real tests were used:

1. **Development set.** 37 Toyota frontal tests: FMVSS 208 compliance and NCAP 2017–2025. The rules were written and tuned on this set.
2. **Held-out set 1.** 51 Toyota NCAP frontal tests, model years 2010–2016. The v1 rules were frozen before this set was opened, and v1's numbers on this set are its unbiased result. Its false alarms led to the v2 changes.
3. **Held-out set 2.** 37 Honda and Hyundai NCAP frontal tests, model years 2010–2016. v2 was frozen before this set was downloaded.

Synthetic cases are labelled as such. They test the tool and are never used as problem data.

## Results

See [the test record](results/RESULTS.md). In the archived v2 run, 125 records span 32,288 channels. The 12 injected error patterns apply to different subsets of those records.
