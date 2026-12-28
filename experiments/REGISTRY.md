# HomoloGuard experiment registry

The IDs below index the archived work by research question. They are not run dates or a claim of preregistration. Links point to the actual programs and records rather than copies of the same experiment. [Return to HomoloGuard](../HOMOLOGUARD.md) · [Public deck](../submission/HomoloGuard_v5.pdf) · [Workbook](../submission/HomoloGuard_bukti_v5.xlsx)

**Two namespaces.** In the crash experiments, `S6_slower_than_reported` is an injected signal change. In the planner, `S6` is a hypothetical steering change. They share no observations. A photo, a clause, a form cell and a crash record are also different units. Do not average their scores.

## 1. Verify: crash-test evidence

| ID | Question and method | Evidence | Result and decision |
|---|---|---|---|
| V01 | Can recorded metadata and raw signals be reconciled? [Reader](../poc/src/hg/load.py), [signal processing](../poc/src/hg/signal.py), [unmodified pass](../poc/src/run_clean.py) | [37 unmodified development records](../poc/results/clean_findings.json) | Inspect the reported head injury time window on test 15682. A discrepancy is a review item, not a finding of misconduct. |
| V02 | Which controlled changes escape the development checks? [Injection definitions](../poc/src/hg/inject.py) | [Development evaluation](../poc/results/eval_dev.json) | 380/420 applicable injections signalled. Development evidence only. |
| V03 | Would the first frozen rules transfer to older Toyota tests? [Frozen checks](../poc/results/checks_v1_frozen.py) | [v1 results](../poc/results/eval_final.json), [log](../poc/results/eval_final.log) | 413/420 development and 537/537 first-holdout injections. Of 51 unmodified holdout tests, 17 were flagged. Manual triage attributed all flags on 11 tests to false alarms. Revise treatment of sensor status and test editions. |
| V04 | Does the revision transfer across makes? [Current checks](../poc/src/hg/checks.py), [evaluation](../poc/src/run_eval.py) | [v2 results](../poc/results/eval_v2.json), [log](../poc/results/eval_v2.log), [triage record](../poc/results/RESULTS.md) | 413/420, 536/537 and 375/379 injections across the three groups. Only the second holdout was new to v2. All four misses there were in the slower-impact test. Keep Verify separate from the v5 planning claim. |

**Reproduction.** `python -I experiments/check_results.py` checks record membership, denominators and missed IDs against the saved JSON. For a raw v2 rerun, follow [the acquisition procedure](../poc/README.md#how-to-reproduce). [fetch_crashes.py](fetch_crashes.py) restores the exact test numbers listed under `clean`, using each record's `set`. Source exports can change. The earliest program state is not available as a complete environment; v1 has a frozen checks file, not an independent installation. The archived findings and manual triage are not interchangeable with a fresh run.

## 2. Plan: changes, omissions and review

| ID | Inputs and implementation | Inspect | Result and decision |
|---|---|---|---|
| P01 | Toyota-Astra TOY12–TOY17, [normalisation](../poc/planner/hp/specs.py), [record selection](../poc/planner/build_specs.py) | [Spec snapshots](../poc/planner/specs/), [source log](../sources/manifest.tsv) | Ten public trim records. Two `HYP_` records are constructed examples. Preserve labels, raw values and the distinction between missing and inferred data. |
| P02 | Five Indonesian instruments and seven UN texts, [rule tables](../poc/planner/rules/), [amendments](../poc/planner/law/amendments.json) | [Quote matching](../poc/planner/verify_quotes.py), [citation tests](../poc/planner/tests/test_current_law.py), workbook `Pengujian!B9:C10` | 84/84 rule quotes and 5/5 amendment quotes matched after normalisation. This does not establish currency or correct legal interpretation. |
| P03 | Hold all other fields constant and change one specification. [Cases and expected limits](../poc/planner/tests/test_single_changes.py) | `Pengujian!B6:C8`, slide 7 | 29/29 principal changes identified with the expected clause; 10/10 supporting changes classified as variants. Eight tolerance fields tested on both sides of each limit. Fixtures include synthetic values. |
| P04 | Compare the same vehicle with itself. [Rule engine](../poc/planner/hp/engine.py) | [S0 control](../poc/planner/out/plan_S0.json) | No observed difference. Missing fields still prevent a positive finding of identical type. |
| P05 | Compare four public pairs under the same rules. [Planner](../poc/planner/run_planner.py) | [S1](../poc/planner/out/plan_S1.json), [S2](../poc/planner/out/plan_S2.json), [S3](../poc/planner/out/plan_S3.json), [S4](../poc/planner/out/plan_S4.json) | A principal difference in three pairs. In S4, no observed principal difference and 14 unresolved principal criteria. See `Tipe` and slides 2 and 7. |
| P06 | Stress test electrification and a gap in coverage | [S5 hypothetical power train](../poc/planner/out/plan_S5.json), [S6 hypothetical steering](../poc/planner/out/plan_S6.json) | S5 triggers additional tests. S6 exposes a change no loaded clause covers. Both are excluded from business impact. |
| P07 | Measure a warm in-memory batch of S1–S4, excluding parsing, rendering and human review | `Mesin!B5:B55`, `Pengujian!B18`; [median check](check_results.py) | 51 recorded repetitions after one warm-up, median 4.6331 ms for the four pairs together. The seven-case demo includes JSON writing and reports a different duration. Neither measures labour. |

**Reproduction.** The [offline replay](check_results.py) selects S0–S6, regenerates the reports in `build/public/`, and checks every public JSON and the HTML body. It excludes the HTML metadata line because the clock, generation time and presence of the PDF archive vary. To reconstruct the input transformations, restore the 18 named files in [the input manifest](../sources/inputs.sha256) with `.pdf` or `.json` suffixes and use `--sources sources`. The output never replaces the public or blind snapshots.

## 3. Prepare, model experiments and impact

| ID | Inputs and method | Evidence | Result and decision |
|---|---|---|---|
| F01 | S4, [form definitions](../poc/planner/forms/), [field mapping](../poc/planner/prepare.py), [Word renderer](../poc/planner/hp/form_docx.py) | [Word draft](../poc/planner/out/forms/form_veloz_hev_V__veloz_hev_Q_modellista.docx), [per-cell JSON](../poc/planner/out/forms/form_veloz_hev_V__veloz_hev_Q_modellista.json), [tests](../poc/planner/tests/test_prepare.py) | 37/110 applicable cells on the main form and 1/17 on the battery sheet. Missing cells are explicit. This is a draft, not evidence that the pair has official variant status. |
| B01 | Can a vision-language model read clauses? [Extraction, split strategy and scoring](../poc/planner/extract_rules.py), [prompts](../poc/planner/out/extract/image/sent/) | [Nine saved responses](../poc/planner/out/extract/image/), [per-target score](../poc/planner/out/extract/image/score.md), [failure example](../poc/planner/out/extract/image/PM33-52.json) | The initial long Article 52 responses were incomplete. The split run found 55/59 reference clauses and matched 86/90 quotations. The reference itself was AI-assisted. Retain an independent text check and expert review. |
| B02 | Does the submitted photograph match its front, rear or side slot? [Prompts and scoring](../poc/planner/photo_slots.py) | [Photo credits and exclusions](../sources/PHOTO01_commons_toyota_views/labels.csv), [per-photo scores](../poc/planner/out/photos/answers.jsonl), [confusions](../poc/planner/out/photos/photo_slots.json) | SigLIP 39/43 vs CLIP 29/43. Left versus right was not tested. Not a v5 planning feature. |
| I01 | Estimate reading, typing and checking time from assumed rates. [Historical model](../poc/planner/impact_estimate.py) | [Model output](../poc/planner/out/impact/impact.json), [method sources](../sources/INDEX.md) | The 19% and 32% figures combine S1 reading and S4 form filling. The assumed clinical entry error rate is not automotive evidence. Reject these as measured impact. |
| I02 | Count repeated data needs on S1–S4 by pair and parameter. [Recalculation](check_results.py) | `Kebutuhan`, `Ringkasan!C5:H10`, slide 9 | 96 to 94 rows domestically; 165 to 124 with seven UN definitions added. Retain clause references. No assumption about emails or time saved. |
| I03 | Count source-derived characters from F01 and model a typing-only threshold | `Formulir`, `Ringkasan!C17:H21`, slide 10 | 349 characters at 0.28 s per key give 97.72 s. Additional review of that duration would use up the entire typing allowance, all else equal. |
| I04 | Compare released capacity with the cost of a pilot and apply quality gates | `Pilot!B5:B26`, slides 11–12 | The demo budget is Rp1,591,747. Actual pilot inputs are blank. A critical omission, more late findings or no positive net capacity blocks an expansion recommendation. |

**What the checker does not do.** It does not query live model endpoints, rate legal conclusions or run the 125 raw crash records. It recomputes model coverage from saved responses, validates archived photo predictions against labels and checks workbook totals. Literal quote rescoring needs the original PDFs. [Optional live model instructions](../poc/planner/README.md#run) explain what would leave the machine.

## 4. Human protocols

| Protocol | Evidence required | State |
|---|---|---|
| A | [Blind worksheet instructions](../poc/planner/protocol_a/PETUNJUK_PROTOKOL_A.md), [kit generator](../poc/planner/protocol_a/make_kit.py), [paired comparison](../poc/planner/protocol_a/compare.py) | No manual answers or participant times published. Finish all selected manual cases before opening any full report or inspecting fixtures. |
| B | B01 above; the PDF match, clause mapping and interpretation are separate tests | Archived extraction scored. No engineer sign-off on the reference. |
| C | `Protokol C!A8:G61` in the [workbook](../submission/HomoloGuard_bukti_v5.xlsx) | 36 real-pair and 18 hypothetical status rows await authorised expert review. Blank is not disagreement. “Belum yakin” counts as rated but is excluded from the decisive agreement ratio. |
