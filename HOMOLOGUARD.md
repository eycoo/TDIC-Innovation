<h2 align="center">HomoloGuard: Tracing Vehicle Specification Changes<br>to Type-Approval Requirements in Indonesia</h2>

<p align="center">
  <a href="https://www.python.org/downloads/release/python-3100/"><img src="https://img.shields.io/badge/Python-3.10-3776ab.svg" alt="Python 3.10"></a>
  <a href="submission/HomoloGuard_v5.pdf"><img src="https://img.shields.io/badge/TDIC%202026-Enterprise%20DX-b21d30.svg" alt="TDIC 2026 Enterprise DX"></a>
  <a href="poc/planner/hp/engine.py"><img src="https://img.shields.io/badge/Method-Deterministic%20rules-24292f.svg" alt="Deterministic rule engine"></a>
  <a href="poc/planner/tests/"><img src="https://img.shields.io/badge/Regression%20suite-85%20cases-156448.svg" alt="85 regression cases"></a>
  <a href="experiments/REGISTRY.md"><img src="https://img.shields.io/badge/Study-Desktop%20prototype-89531b.svg" alt="Desktop study, not a production deployment"></a>
</p>

<p align="center">
  <a href="https://eycoo.github.io/TDIC-Innovation/assets/HomoloGuard-demo.mp4">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="image/poster.webp">
      <img src="image/demo.webp" width="768" alt="Watch HomoloGuard compare Avanza transmissions, show the applicable clause and check the Veloz draft.">
    </picture>
  </a>
</p>

<p align="center">
  <a href="https://eycoo.github.io/TDIC-Innovation/homologuard/">Open HomoloGuard</a> ·
  <a href="https://eycoo.github.io/TDIC-Innovation/assets/HomoloGuard-demo.mp4">Watch in Full HD (30 s)</a> ·
  <a href="submission/HomoloGuard_v5.pdf">Read the slides</a>
</p>

<p align="center">
  <b>Toyota Indonesia Digital Innovation Challenge 2026</b> · Innovation Idea · Enterprise DX (Office)<br>
  Organised by PT Toyota Motor Manufacturing Indonesia (TMMIN).<br>
  Independent student proposal using public data. No Toyota approval decisions or internal records were used.
</p>

<table align="center">
  <tr><th>Innovator</th><th>Campus</th><th>Programme</th></tr>
  <tr><td>Ahmad Naufal Farras</td><td>Institut Teknologi Sepuluh Nopember, Indonesia</td><td>Rekayasa Kecerdasan Artifisial</td></tr>
</table>

## Deliverables

| Deliverable | File and purpose |
|---|---|
| Innovation Idea v5 | [Read the 13-slide deck](submission/HomoloGuard_v5.pdf) · [Editable PowerPoint](submission/HomoloGuard_v5.pptx). Public edition, student number removed. |
| Evidence workbook | [HomoloGuard_bukti_v5.xlsx](submission/HomoloGuard_bukti_v5.xlsx) · Ten sheets covering the source data, calculations, test results and blank pilot inputs. |
| Interactive review | [Open HomoloGuard](https://eycoo.github.io/TDIC-Innovation/homologuard/) · [Web source](web/). Compare variants, inspect clauses and review the Veloz draft on desktop or mobile. |
| Demo video | [Full HD walkthrough (30 s)](web/assets/HomoloGuard-demo.mp4) · [Animated preview (15 s)](image/demo.webp) · [Dashboard screenshot](image/homologuard.png). |
| Offline demonstration | [HomoloGuard_demo.html](submission/HomoloGuard_demo.html) · Seven vehicle comparisons, nine rule groups and 63 review outcomes. Download and open in a browser. |
| Draft application | [S4 Word document](poc/planner/out/forms/form_veloz_hev_V__veloz_hev_Q_modellista.docx) · [Source, value and status of each cell](poc/planner/out/forms/form_veloz_hev_V__veloz_hev_Q_modellista.json). Not for filing. |
| Final method | [Planner](poc/planner/hp/engine.py) · [Form preparation](poc/planner/prepare.py) · [Rule definitions](poc/planner/rules/) · [Regression tests](poc/planner/tests/) |
| Research record | [Experiment registry](experiments/REGISTRY.md) · [Results checker](experiments/check_results.py) · [Source catalogue](sources/INDEX.md) · [Input hashes](sources/inputs.sha256) |
| Release integrity | [SHA-256 of all four v5 deliverables](submission/SHA256SUMS). Run `cd submission && sha256sum -c SHA256SUMS` to verify them. |

**Taking part in the blind timing exercise?** Start with the [Protocol A instructions](poc/planner/protocol_a/PETUNJUK_PROTOKOL_A.md). Complete the manual pass before inspecting source code, fixtures, scenario descriptions or a full ten-case report. The published demo stops at S6.

---

## Abstract

An engineer comparing the Avanza 1.5 G CVT with the manual version can point to one relevant change in the public specifications. Transmission operation appears in Article 52(7)(c)(1). A comparison of two Veloz Hybrid trims poses a different problem. No principal difference is visible, but 14 principal criteria cannot be assessed. Treating both cases as a routine trim change would hide the reason each needs review.

HomoloGuard maps a reference and a candidate specification to individual clauses, lists missing evidence and prepares a draft application. Python rules make the comparisons. A separate experiment tested whether a vision-language model could help transcribe regulations. It dropped the word *selain* (“except”) from one quotation, changing the meaning. Model output therefore never enters the decision path automatically.

Across **four pairs of publicly listed vehicles**, consolidating repeated parameters reduced a combined Indonesian and UN checklist from **165 rows to 124**. For the Indonesian rules alone, the reduction was **96 to 94**. The S4 draft populated **38 of 127 applicable cells**, including six calculated or interpreted entries. These are measurements of the generated documents. Whether an engineer finishes sooner, misses fewer requirements or saves money remains unmeasured.

## Contents

- [1. Problem and metrics](#1-problem-and-metrics)
- [2. Data analysis](#2-data-analysis)
- [3. Method](#3-method)
- [4. Data and evaluation protocol](#4-data-and-evaluation-protocol)
- [5. Results](#5-results)
  - [5.1 Vehicle comparisons](#51-vehicle-comparisons)
  - [5.2 Missing evidence and business impact](#52-missing-evidence-and-business-impact)
  - [5.3 Form coverage and break-even](#53-form-coverage-and-break-even)
  - [5.4 Extraction errors and photo checks](#54-extraction-errors-and-photo-checks)
  - [5.5 Earlier crash-test experiments](#55-earlier-crash-test-experiments)
  - [5.6 Pilot decision and budget](#56-pilot-decision-and-budget)
- [6. Research history](#6-research-history)
- [7. Limitations and threats to validity](#7-limitations-and-threats-to-validity)
- [8. Reproducibility](#8-reproducibility)
- [9. Repository layout](#9-repository-layout)
- [10. Offline review application](#10-offline-review-application)
- [11. Challenge, rights and citation](#11-challenge-rights-and-citation)

---

## 1. Problem and metrics

Vehicle type approval, or *homologation*, requires evidence that a vehicle meets the rules applicable to its market. A new commercial trim name does not tell an engineer whether an existing approval can cover it. The question here is narrower: **which change warrants a test review, which clause explains it, and what information is still missing?**

[PM 33/2018, Article 54(2)](https://peraturan.go.id/files/bn547-2018.pdf) provides the basis for reviewing changes to principal specifications. [PM 23/2021, Articles 52 and 55](https://peraturan.go.id/files/bn646-2021.pdf) distinguish principal from supporting specifications. An engineer still has to identify the relevant edition and the vehicle's actual approval history. The [Toyota certification progress report](https://global.toyota/en/newsroom/corporate/43290098.html) gives company-wide context, not a measurement of workload or failures at TMMIN.

| Question | Unit and comparison | What the result cannot establish |
|---|---|---|
| Which changes trigger review? | A principal or supporting criterion in a controlled one-field change | Agreement with a regulator |
| What is still unknown? | Principal criteria without enough comparable evidence | That the two vehicles share an approval |
| How long is the request list? | Missing parameter occurrences versus distinct parameters **within each pair** | Emails avoided, hours saved or tests cancelled |
| How much of a form can be drafted? | Populated cells divided by applicable cells, counting both vehicle columns | That the draft is accurate or ready to file |
| Can a model transcribe a rule reliably? | Clause coverage and normalised quotation matches, with separate denominators | Correct interpretation of the law |

## 2. Data analysis

The [source catalogue](sources/INDEX.md) links the archived editions, public Toyota-Astra records and supporting studies. The six product records used for specification extraction are `TOY12`–`TOY17`. A record can contain several trims. [The selection code](poc/planner/build_specs.py) identifies the exact trim and transmission rather than comparing product names.

| Observation | Consequence for the planner |
|---|---|
| Public specifications omit engineering values such as frame construction and battery capacity. | A missing value stays unknown even if it is absent on both sides. [S0](poc/planner/out/plan_S0.json) checks that behaviour. |
| Marketing terms and regulatory categories differ. | Keep the original value and distinguish a mapping such as CVT → automatic from a direct source value. |
| A field can appear in multiple requirements. | Ask for the value once per pair while retaining each reason for asking. In [S4](poc/planner/out/plan_S4.json), PM 44 tests `2.4.c` and `2.4.d` both need `battery_voltage_class`. |
| A changed field may have no encoded clause. | Surface coverage gaps separately. A hypothetical change of steering side in [S6](poc/planner/out/plan_S6.json) illustrates this failure mode. |
| Amendments can remove or replace earlier wording. | Check [amendments](poc/planner/law/amendments.json) and [citations](poc/planner/tests/test_current_law.py) separately from the comparisons. |

The 12 regulation PDFs span 1,057 pages. The demo loads **68 selected criteria or tests**. Page count describes the source collection, not the coverage of the implementation.

## 3. Method

![Proposed workflow separating public rule extraction and expert review from local comparison of two vehicle specifications](image/method.png)

*Figure 1. Deck slide 6. The upper row describes rule maintenance. The lower row shows where Plan and Prepare would run in a company workflow. Expert release controls and the internal deployment are proposed, not implemented.*

**Plan.** [Normalisation](poc/planner/hp/specs.py) maps published specifications to fields with source identifiers, units and provenance. The [engine](poc/planner/hp/engine.py) evaluates [type and variant criteria](poc/planner/rules/id_pm33_type_variant.json), [additional electrified-vehicle tests](poc/planner/rules/id_pm44_electrified_tests.json) and [seven UN vehicle-type definitions](poc/planner/rules/unr_vehicle_type.json) separately. There is no learned classifier deciding whether a vehicle needs approval.

For a numeric rule with non-zero reference value $x_r$, the signed change is

$$
\Delta = 100\,\frac{x_c-x_r}{x_r}.
$$

A tolerance belongs to its clause, not to the vehicle as a whole. In [S1](poc/planner/out/plan_S1.json), engine power changes from 106 to 91 PS. The change of −14.15% falls outside the encoded −5% to +10% interval. The analyst can inspect the raw values and the tolerance text together. A missing value does not become a zero in this calculation.

**Review.** The [report](poc/planner/hp/report.py) keeps the top-level outcome and its supporting items together. A visible principal difference can justify escalation while other criteria remain unknown. Conversely, a lack of visible differences is insufficient to establish the same type. Human judgement, missing inputs and non-applicability have distinct statuses.

**Prepare.** [Form mappings](poc/planner/forms/) select values for the [Word draft](poc/planner/out/forms/form_veloz_hev_V__veloz_hev_Q_modellista.docx). `V` identifies a source-derived value, possibly reformatted. `H` is a calculation and `I` an interpretation. The [sidecar JSON](poc/planner/out/forms/form_veloz_hev_V__veloz_hev_Q_modellista.json) preserves the source and notes. An engineer must check all three categories before use.

## 4. Data and evaluation protocol

| Material | Size | Role |
|---|---:|---|
| [Toyota-Astra public specifications](poc/planner/specs/) | 10 real trims, 2 constructed records | Pairwise comparisons. No production drawings or prior approvals. |
| [Indonesian instruments](sources/INDEX.md) | 5 PDFs | PM 33/2018 with PM 30/2020 and PM 23/2021, plus PM 44/2020 with PM 86/2020. |
| [UN definitions](poc/planner/rules/unr_vehicle_type.json) | 7 PDFs | R100, R94, R51, R83, R101, R10 and R13-H. A cross-rule simulation, not a list of Indonesian mandates. |
| [Extraction answers](poc/planner/out/extract/image/) | 9 targets, 90 returned entries | Score previously recorded outputs against 59 reference clauses and the PDFs. |
| [Wikimedia Commons labels](sources/PHOTO01_commons_toyota_views/labels.csv) | 45 candidates, 43 evaluated | Compare front, rear and side predictions. The two exclusions are recorded. |
| [NHTSA Crash Test Database](https://www.nhtsa.gov/research-data/research-testing-databases) | 125 tests, 32,288 channels | Earlier signal and evidence checks. Not training data for the planner. |

**Scenario allocation.** S0 is a self-comparison. S1–S4 compare public records and are the only pairs counted for business impact. S5–S6 are explicitly hypothetical. S7–S9 are reserved for manual comparison under Protocol A. No model was trained on the vehicles, the regulations or the crash records.

| Protocol | Question | Evidence status |
|---|---|---|
| [A · Manual comparison](poc/planner/protocol_a/PETUNJUK_PROTOKOL_A.md) | How long do manual analysis and tool-assisted review take on the same pairs? | Worksheet generator and comparison procedure available. No completed participant measurements. |
| [B · Rule extraction](poc/planner/out/extract/image/score.md) | What does the model miss or misquote? | Responses and scores archived. Reference clauses have not been independently adjudicated. |
| [C · Expert review](submission/HomoloGuard_bukti_v5.xlsx) | Which of the proposed statuses would an engineer accept, challenge or leave undecided? | 36 real-pair rows and 18 hypothetical rows prepared. No expert ratings. |

## 5. Results

### 5.1 Vehicle comparisons

![Transmission change and unresolved evidence on two Toyota trim comparisons](image/decisions.png)

*Figure 2. Deck slide 7. S2 has a specific reason to review approval scope. S4 needs additional evidence before a conclusion can be drawn.*

| Case | Reference → candidate | Principal differences | Principal unknowns | Interpretation under the encoded PM 33 rules |
|---|---|---:|---:|---|
| [S1](poc/planner/out/plan_S1.json) | Avanza 1.5 G CVT → Veloz Hybrid V | 6 | 16 | Review as a new type. The separate electrification rules also flag additional tests. |
| [S2](poc/planner/out/plan_S2.json) | Avanza 1.5 G CVT → 1.5 G M/T | 1 | 15 | Review transmission operation under `52.7.c.1`. The automatic/manual mapping is an interpretation. |
| [S3](poc/planner/out/plan_S3.json) | Avanza 1.5 G CVT → 1.3 E CVT | 3 | 15 | Review engine displacement, power and torque. |
| [S4](poc/planner/out/plan_S4.json) | Veloz Hybrid V → Q Modellista | 0 | 14 | Request missing evidence. Do not infer same-type status. |

The [single-change tests](poc/planner/tests/test_single_changes.py) recovered the intended clause on 29/29 controlled principal changes and distinguished 10/10 supporting changes. Eight tolerance fields have boundary cases. The [quote checker](poc/planner/verify_quotes.py) matched 84/84 curated rule quotations and 5/5 amendment quotations in the archived PDFs after normalisation. These checks test software behaviour and the source of the wording, not regulatory judgement.

### 5.2 Missing evidence and business impact

![Checklist simulation for four vehicle pairs, separating domestic rules from the combined Indonesian and UN scope](image/impact.png)

*Figure 3. Deck slide 9. Totals come from the `Kebutuhan` and `Ringkasan` sheets of the [workbook](submission/HomoloGuard_bukti_v5.xlsx). The same parameter in two different pairs remains two requests.*

Let $R_s$ be the list of missing parameter occurrences for pair $s$. Each occurrence belongs to a criterion or an additional test. The baseline lists them separately. The consolidated view groups by parameter **inside** each pair.

$$
\text{Row reduction}=1-\frac{\sum_s |\mathrm{unique}(R_s)|}{\sum_s |R_s|}.
$$

| Pair | Indonesian rows | Indonesian unique | Combined rows | Combined unique | Combined duplicates |
|---|---:|---:|---:|---:|---:|
| S1 | 27 | 26 | 44 | 33 | 11 |
| S2 | 22 | 22 | 37 | 29 | 8 |
| S3 | 22 | 22 | 38 | 29 | 9 |
| S4 | 25 | 24 | 46 | 33 | 13 |
| **Total** | **96** | **94** | **165** | **124** | **41** |

The domestic list shrinks by **2.1%**, and two pairs see no reduction. A domestic pilot should therefore measure whether the engineer spots the right clause earlier. Repeated data entry is a stronger hypothesis when several markets or rule groups need the same evidence. The **24.8%** combined result assumes all seven UN groups are reviewed. An engineer who already consolidates requests manually may see little additional benefit.

### 5.3 Form coverage and break-even

| S4 draft | Applicable cells | Populated | Still missing |
|---|---:|---:|---:|
| PM 33 main form | 110 | 37 | 73 |
| PM 44 battery sheet | 17 | 1 | 16 |
| **Total** | **127** | **38 (29.9%)** | **89** |

Of the 38 entries, **32** are source-derived, **one** is calculated and **five** are interpretations. The 32 source-derived entries contain 349 characters. At [Kieras's 0.28 seconds per keystroke](https://www.cs.umd.edu/~golbeck/INST631/KSM.pdf), typing every character once would take **97.72 seconds**. If checking and correcting the prefilled entries adds that much work, the typing benefit disappears. Copy and paste would reduce the manual baseline further.

An [earlier estimate](poc/planner/out/impact/impact.json) combined reading effort from S1 with form completion from S4. Its 19–32% range depends on assumed reading, lookup and typing rates. It is retained to explain the change in method, not as evidence of labour savings.

### 5.4 Extraction errors and photo checks

| Step-3.7-Flash task | Result | Scoring rule |
|---|---:|---|
| Reference clauses located | 55/59 | The returned clause ID matches a reference ID or its child. |
| Quotations found in the source | 86/90 | Normalised text occurs in the target PDF. |
| Hard rule versus judgement | 23/24 | First match agrees with the reference class where that class is defined. |
| Field mapping | 50/55 | At least one proposed field overlaps the reference. This is weaker than an exact match. |

The model grouped four subclauses into a single item. More importantly, one [Article 52 answer](poc/planner/out/extract/image/PM33-52.json) omitted *selain*. A fluent transcription can reverse a condition. The [saved prompts](poc/planner/out/extract/image/sent/) and [scoring code](poc/planner/extract_rules.py) let a reviewer trace the error. The curated rules used by Plan are a different artefact from the model answers.

The [photo experiment](poc/planner/out/photos/photo_slots.json) compared SigLIP and CLIP on the same 43 public images. SigLIP classified 39 correctly and CLIP 29. CLIP recognised only 1/13 side views. This experiment did not distinguish left from right, authenticate photos or identify a specific vehicle. It is separate from the planner.

### 5.5 Earlier crash-test experiments

The original **Verify** branch recomputed physical quantities from public crash tests and checked for inconsistent evidence. Each synthetic change was applied only where its input channels and metadata permitted it. The denominator therefore differs across error types.

| v2 cohort | Tests | Channels | Synthetic changes flagged | Role |
|---|---:|---:|---:|---|
| Toyota development | 37 | 11,763 | 413/420 | Used to develop checks |
| Toyota holdout 1 | 51 | 13,212 | 536/537 | Already inspected during v1 revision |
| Honda and Hyundai holdout 2 | 37 | 7,313 | 375/379 | New makes for v2 |
| **Total** | **125** | **32,288** | **1,324/1,336** | Not independent field incidents |

On the second holdout, the slower-impact check caught 18/22 injections. Barrier rebound can mask a difference between the recorded and physical impact speed. On the **unmodified** records, the rules flagged 9/37 tests. Project triage attributed all flags on one test to false alarms, with two further tests unresolved. These are review signals, not allegations about a manufacturer or a lab. [Detailed findings](poc/results/RESULTS.md) · [v1](poc/results/eval_final.json) · [v2](poc/results/eval_v2.json)

### 5.6 Pilot decision and budget

The workbook's `Mesin` sheet records 51 warm, in-memory repetitions of the S1–S4 batch. Median computation time was **4.6331 ms for all four pairs**. Reading documents, preparing inputs, reviewing exceptions and correcting drafts are outside that timer.

The `Pilot` sheet instead asks for annual case volume, observed manual and assisted minutes, the value of an engineering hour, implementation and operating costs, critical omissions and late findings. It leaves the decision blank without the required inputs. For annual volume $N$, manual and assisted minutes $m_0,m_1$, hourly value $w$ and first-year costs $C$, the capacity calculation is

$$
\text{First-year capacity value after costs}=N\frac{m_0-m_1}{60}w-C.
$$

Released capacity is not a cash saving. A critical omission, more late findings or a non-positive net value argues against expansion. No retest avoidance, production revenue or environmental benefit is monetised.

| Three-month demonstration budget | Basis | IDR |
|---|---|---:|
| Basic server | [USD 24/month](https://www.digitalocean.com/pricing/droplets) × 3 months × [IDR 18,423/USD](https://pusatdata.kontan.co.id/news/kurs-rupiah-kembali-melemah-ke-atas-rp-18400-per-dolar-as-jumat-1112) | 1,326,456 |
| Reserve | 20%, rounded to whole rupiah | 265,291 |
| **Proposed total** | **TDIC prototype cap IDR 15,000,000** | **1,591,747** |

This is a dated planning estimate, not an invoice or a production rollout quote. The offline demo does not need the server. The estimate excludes participant time and enterprise integration.

## 6. Research history

The [experiment registry](experiments/REGISTRY.md) links each study to its inputs, executable method, saved record and decision. The IDs index the archive rather than implying that all studies used the same metric.

| ID | Question | Evidence and outcome | Decision |
|---|---|---|---|
| [V01](poc/results/clean_findings.json) | Can a reported crash metric be checked against its signals? | A reported injury window on test 15682 disagreed with recomputation. | Inspect individual records. |
| [V02](poc/results/eval_dev.json) | Do the initial checks detect controlled changes? | 380/420 applicable injections. | Revise the checks. |
| [V03](poc/results/checks_v1_frozen.py) | Do the frozen rules transfer to older tests? | 537/537 first-holdout injections but false-only flags on 11/51 unmodified tests. | Revisit edition and sensor handling. |
| [V04](poc/results/eval_v2.json) | Do the revised checks transfer to other makes? | 375/379 injections on the new holdout. | Keep as separate research. |
| [P01–P02](poc/planner/rules/) | Can each comparison cite a value and a rule? | Source-linked specifications, 84 rule quotes and five amendment quotes. | Use in Plan. |
| [P03–P06](poc/planner/out/) | Do changes, missing fields and coverage gaps remain distinguishable? | Single-change tests, one control, four public pairs and two hypothetical cases. | Publish S0–S6. |
| [P07](submission/HomoloGuard_bukti_v5.xlsx) | Is comparison itself expensive? | Median 4.6331 ms per warm four-pair batch. | Keep separate from human time. |
| [F01](poc/planner/out/forms/) | How much of an application can be drafted? | S4 draft with cell provenance. | Use in Prepare. |
| [B01](poc/planner/out/extract/image/score.md) | Can model transcription replace source review? | Four missing references and four unmatched quotations. | Reject automatic acceptance. |
| [B02](poc/planner/out/photos/) | Can a model sort attachment views? | A three-class test only. | Exclude from the planning decision. |
| [I01](poc/planner/out/impact/impact.json) | Can reading rates substitute for a timing study? | The estimate mixes tasks from different cases. | Retire the percentage claim. |
| [I02–I04](submission/HomoloGuard_bukti_v5.xlsx) | What can the prototype actually measure? | List length, draft coverage, a conditional typing threshold and pilot criteria. | Use in v5. Await human evidence. |

## 7. Limitations and threats to validity

- **Selection.** Four purposively chosen comparisons share several vehicles. They are not a representative sample of Toyota engineering changes. S1 even compares two separately marketed models.
- **Incomplete inputs.** Public specifications are not approved engineering sheets. Missing values can inflate checklist length and depress form coverage. Internal data may change both results.
- **Regulatory scope.** The UN editions are dated snapshots. Matching a quote does not establish that its edition applies to the market, date or vehicle. A specialist must confirm current requirements.
- **Human reference.** The same project produced the rule tables and expected software behaviour. Regression results are not an independent estimate of legal accuracy. Protocols A and C remain open.
- **Measurement.** Comparing generated lists against a per-clause list is not a comparison against actual TMMIN practice. Cost and staffing inputs are intentionally blank. The earlier crash study cannot supply them.
- **Software boundary.** There is no live vehicle feed, production access control, regulatory filing integration or automated expert approval. The downloadable report is a saved run.

## 8. Reproducibility

### 8.1 Fresh clone without raw data

Run from the repository root with **Python 3.10** in a fresh virtual environment. After dependency installation the following checks run locally without API keys, Office, a GPU or network access.

```bash
python -m pip install -r requirements.txt
python -I -m pytest -q --tb=no poc/planner/tests
python -I experiments/check_results.py
```

The [checker](experiments/check_results.py) validates the four release hashes, regenerates the seven public plans and the S4 form, compares their structured output with the archive and checks the demo body. It reconciles the checklist, source-derived character count, pilot fields and expert rows with the workbook. It also scores archived model responses and counts the crash-test injections. The [GitHub Actions workflow](.github/workflows/evidence.yml) uses the same entry points.

Open `build/public/report.html` for the regenerated report. A run without PDFs reports zero local source pages. Its creation time, elapsed time and page count can differ from the release. The Word document is compared through its data record, not its binary timestamps. The slides and workbook are versioned deliverables, not generated by this command.

### 8.2 Original specifications and regulations

Use [the catalogue](sources/INDEX.md), [download URLs](sources/manifest.tsv) and [checksums relative to `sources/`](sources/inputs.sha256). Restore the six Toyota-Astra `specs.json` files and the twelve regulation PDFs to the listed paths. The photos are not required for this step. Online records may have changed since capture.

```bash
python -I experiments/check_results.py --sources sources
python -I poc/planner/verify_quotes.py poc/planner/rules sources
python -I poc/planner/verify_quotes.py poc/planner/law sources
```

The first command rebuilds the specifications, rescores the model quotations against the original PDFs and reruns the historical time model. The next two check the curated rule and amendment quotations separately. A changed input hash is grounds to investigate a new source version, not to silently overwrite the snapshot.

### 8.3 Optional experiments

- **New comparison.** Use the [planner instructions](poc/planner/README.md) and a separate output directory. Run the full ten-case report only after any blind manual work has finished.
- **Fresh model calls.** [Extraction and photo procedures](poc/planner/README.md#run) are opt-in. They send public material to external demos, whose availability and weights can change. Never send proprietary specifications, internal evidence or participant documents.
- **Raw NHTSA evaluation.** [Acquisition and rerun](poc/README.md#how-to-reproduce) use the recorded test IDs. The original channel files are large and are not bundled. The offline check reads the archived outcomes instead.
- **Human study.** Work on a private copy of the [workbook](submission/HomoloGuard_bukti_v5.xlsx) outside `submission/`. Keep timings and expert comments out of Git. The released file has blank inputs and a fixed checksum.

## 9. Repository layout

```text
submission/                   Public v5 deck, PDF, evidence workbook, offline demo and SHA256SUMS
web/                          Interactive review, FigCraft illustrations and static site builder
image/                        Browser capture and figures exported from the public slides
experiments/
  REGISTRY.md                 Study IDs, decisions and links to original evidence
  check_results.py            Public replay, archived scores and workbook checks
  fetch_crashes.py            Optional NHTSA cohort restoration
poc/
  planner/
    hp/                       Specification parsing, comparison, report and Word rendering
    rules/  law/  forms/      Regulatory criteria, amendments and mappings
    specs/                    Ten public trims and two hypothetical specifications
    protocol_a/               Manual procedure, unmarked spec sheets and worksheet tools
    tests/                    Engine, forms, rule provenance, model checks and tolerances
    out/                      S0–S6, S4 draft, recorded answers, scores and earlier model
  src/                        Earlier crash-test readers, signal processing and checks
  results/                    Development and holdout records, frozen checks and findings
sources/                      Source index, download log, input hashes and photo credits
.github/workflows/            Evidence replay for pushes and pull requests
build/                        Local generated output, ignored by Git
```

## 10. Offline review application

The [web review](https://eycoo.github.io/TDIC-Innovation/homologuard/) reads the same seven public comparisons as the offline demonstration. Start with [Avanza transmissions](https://eycoo.github.io/TDIC-Innovation/homologuard/#avanza-transmisi). Choose **Lihat dasar aturan** to trace a difference to a clause. Open the [Veloz draft](https://eycoo.github.io/TDIC-Innovation/homologuard/#veloz-hybrid/data) to filter missing fields, inspect the two tests that need one battery voltage value, or download the draft. Simulations are labelled separately. The vehicle cutaways are illustrations, not Toyota drawings.

Run `python -I web/build.py` and `python -m http.server 8000 --bind 127.0.0.1 --directory build/site`, then open `http://127.0.0.1:8000/`. [GitHub Pages](.github/workflows/pages.yml) publishes only the staged directory. No third-party services are needed to view the data. Inter is bundled under the [SIL Open Font License](web/assets/Inter-LICENSE.txt).

The [Indonesian HTML report](submission/HomoloGuard_demo.html) is self-contained. GitHub may show its source code. Download the file and open it locally in a desktop browser. No server is needed. [Offline preview](image/demo.png).

1. Start with **S2** in the matrix. Open its Indonesian type criteria, locate `52.7.c.1` and compare the transmission descriptions with their mapped categories.
2. Switch to **S4**. Inspect the missing principal criteria and find the battery voltage class in the additional test requirements. Compare the requested evidence with the [draft form](poc/planner/out/forms/form_veloz_hev_V__veloz_hev_Q_modellista.docx).
3. Open **S6** to see the distinction between an unassessed change and a change covered by a rule. S6 is a constructed example, not a Toyota product announcement.

The report expands supporting details but does not accept uploads, recalculate cases or submit an application. To change an input, rerun the Python planner.

## 11. Challenge, rights and citation

This repository accompanies an individual **TDIC 2026 Innovation Idea** in Enterprise DX, Office. The public copy omits the participant's student number, original committee briefings, private study responses and downloaded source archives. It is not an official Toyota tool, a regulatory opinion or a certificate of approval.

**Primary legal material.** [PM 33/2018](https://peraturan.go.id/files/bn547-2018.pdf) · [PM 30/2020](https://peraturan.go.id/files/bn517-2020.pdf) · [PM 23/2021](https://peraturan.go.id/files/bn646-2021.pdf) · [PM 44/2020](https://peraturan.go.id/files/bn653-2020.pdf) · [PM 86/2020](https://peraturan.bpk.go.id/Download/162316/Permenhub%20Nomor%2086%20Tahun%202020.pdf) · [UN Official Document System, R100 example](https://documents.un.org/api/symbol/access?s=E/ECE/TRANS/505/Rev.2/Add.99/Rev.3&l=en&t=pdf). The other UN symbols and Toyota-Astra API URLs are in the [manifest](sources/manifest.tsv).

**Rights.** No open-source licence has been granted for this repository. Contact the author before reusing the project. Regulations, quoted text, marks, committee materials and third-party data retain their respective terms. [Photo credits](sources/PHOTO01_commons_toyota_views/labels.csv) list authors, source pages and licences. The original photos, regulation PDFs and crash-test channel exports are not included.

**Citation.** Use the entry below for HomoloGuard v5. Cite the underlying regulations and datasets separately when using individual findings.

```bibtex
@software{farras_homologuard_2026,
  author  = {Farras, Ahmad Naufal},
  title   = {HomoloGuard: Tracing Vehicle Specification Changes to Type-Approval Requirements in Indonesia},
  version = {v5},
  year    = {2026},
  note    = {Toyota Indonesia Digital Innovation Challenge, Enterprise DX. Institut Teknologi Sepuluh Nopember}
}
```
