# HomoloGuard PoC: results (12 Dec 2026)

All tests are real crash tests from the public NHTSA Crash Test Database: 125 tests, 32,288 channels. Labels: **[H]** = measured by this PoC; **[I]** = interpretation.

## 1. The recomputation is exact

- The tool recomputes HIC from the raw head accelerations (SAE J211 CFC1000, resultant, max over the window) and reproduces the NHTSA reported value exactly [H]. Examples:
  - Test 15694: driver 130 = 130, passenger 326 = 326.
  - Tests 8900 and 8901: 176, 385 and 242 all match.
- Reported t1/t2 agree to within 0.1 ms [H].
- 2010 NCAP tests report HIC36, not HIC15. The recomputed HIC36 matches them too: 362 = 362, 607 = 607, 392 = 392 [H].

## 2. Issues found in the real, unmodified public data

| Test | Finding | Status |
|---|---|---|
| 15682 (2022 Tacoma, FMVSS 208) | Driver HIC window reported as 84.7–102.4 ms, which is 17.7 ms and breaks the 15 ms definition. The recomputed window is **87.4**–102.4 ms, so the digits were swapped in transcription | True: transcription error [H][I] |
| 8901 (2014 Tundra) | Passenger HIC reported as 1.0. One head axis has "No valid data collected after 32ms", so the HIC was computed on 32 ms of data | True |
| 14257 | Passenger HIC 330 uses a head channel the lab flagged "Minor data spike at 77ms". The HIC window, 68.5–83.5 ms, contains that spike | True: needs review |
| 8191 | Barrier C-07 **Fx** channel is identical to **Mz** (r = 1.000000), and its S/N reads "DH2956MZ". The lab marked Fx failed; the tool shows why | True |
| 15244, 15339 | Every channel (276 and 277) carries one calibration date 2–3 months after the test, so the record shows no pre-test calibration | True: record issue |
| 6834 (Honda) | 11 channels were calibrated 4 days after the test date | True: record issue |
| 11075, 15011, 15244, 6757, 6784, 6823, 6857, 6951, 6953, 7076, 7516, 8049 | Channels whose time base is broken (every time value 0). Several of them are still labelled "as measured" | True |
| 15694 and 15895 | The same test (same VIN and date, all 38 channels identical) is published under two test numbers | True: database duplicate, not misconduct [I] |
| 8900 | A belted FMVSS 208 test at 56.3 km/h, above the "up to and including 56 km/h" bound | True deviation; it is more severe than required |
| 7619 (Hyundai) | A channel labelled primary that integrates to zero velocity change (probably reversed polarity). The tool flagged it, but its message ("speed not reached") explains the cause wrongly | True issue, misleading message |

## 3. Detection of injected cases (synthetic test cases)

Each scenario imitates a documented irregularity pattern. Every cell shows detected / applicable.

| Scenario (imitates) | Dev (37 Toyota) | Held-out 1 (51 Toyota) | Held-out 2 (37 Honda/Hyundai) |
|---|---|---|---|
| S1 left data copied to the right | 36/36 | 48/48 | 32/32 |
| S1b same, rescaled 3% | 36/36 | 48/48 | 32/32 |
| S1c same, plus 0.05 g noise | 36/36 | 48/48 | 32/32 |
| S2 data from another test reused | 36/36 | 47/47 | 32/32 |
| S3 reported value edited (HIC −15%) | 34/34 | 48/48 | 32/32 |
| S4 transcription typo (digits swapped) | 29/30 * | 45/45 | 31/31 |
| S5 test conditions out of range | 37/37 | 51/51 | 37/37 |
| S6 physical impact ~15% slower than reported | 23/29 | 23/24 | **18/22** |
| S7 calibration after test date | 37/37 | 48/48 | 32/32 |
| S8 one sensor claimed at two positions | 35/35 | 28/28 | 23/23 |
| S9 VIN transcription error | 37/37 | 51/51 | 37/37 |
| S10 vehicle is not a production vehicle | 37/37 | 51/51 | 37/37 |

The table shows v2. The [frozen v1 results](eval_final.json) captured 537/537 applicable injections on the first holdout, including 24/24 in S6. The [revised checks](eval_v2.json) missed one S6 case there. These fractions describe synthetic interventions, not sensitivity to naturally occurring problems. The classifications in sections 2 and 4 are the project's own triage, not independent adjudication by NHTSA.

\* The one miss in S4 is the injection itself. On test 15682 the swap turned the real typo 84.7 back into the correct 87.4.

The weakest check is S6. Barrier rebound adds 5–20% to the delta-V; the clean minimum was 1.052 × the impact speed. So an impact about 15% slower than reported is not always visible from delta-V alone [H].

## 4. False alarms on unmodified data (most important for credibility)

| Rules | Set | Tests flagged | Tests with **only** false alarms | Causes |
|---|---|---|---|---|
| v1 (frozen) | Held-out 1 (unseen) | 17/51 | **11/51 (22%)**; 13/51 had at least one false alarm | The HIC15 rule was applied to HIC36-era tests (5); lab-flagged failed channels were used in the delta-V check (2); unknown sensor coding: 9-axis head, status "CM", barrier S/N field (7) |
| v2 | Held-out 2 (unseen, other makes) | 9/37 | **1/37 (3%)** certain; up to 3/37 (8%) | Not-monitored belt channels reported as flat (1). On 2 tests one S/N appears on a vehicle accelerometer and 6 barrier cells, which is probably a data-entry error but is not confirmed |

v2 also introduced one regression: channels marked "not installed / not monitored" are now reported as flat. This happened in 1 test per set.

## 5. Time

- Time per test, with all checks (read every channel, filter, recompute, compare) [H]:
  - v1 runs: median 0.44–0.73 s, max 2.6 s.
  - v2 runs (heavier disk load): median 2–4 s, max 11 s.
- Laptop. No GPU and no LLM calls in the checks.
- **Manual time has not been measured yet.** Protocol: the participant checks 3 tests by hand with the same checklist (conditions, HIC recompute, calibration, VIN, copies) and records minutes per test.

## 6. Lessons that become product features [I]

1. **Requirements must be versioned per protocol edition** (HIC15 vs HIC36). This justifies the "AI extracts the requirements, a person confirms them" step.
2. **Honor the lab's own data-status flags everywhere.**
3. **A sensor-coding dictionary per lab or export generation** (9-axis head, status codes, barrier S/N fields).
4. **Copy detection must be position-aware.** Redundant sensors at one position reach r = 0.99995, while sensors at different positions reach at most 0.9975.
