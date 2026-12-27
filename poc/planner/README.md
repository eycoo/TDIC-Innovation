# HomoloGuard Planner: change-impact map for a new variant (prototype)

The Plan and Prepare steps of HomoloGuard, plus the test of the AI reading step and the photo check.

**Plan.** You give it a vehicle that already holds approvals (the reference) and a planned variant (the candidate). For each regulation it reports whether the change makes a new type, a variant, a type change that needs the authority, or a question for an engineer. Every result shows the clause and the exact quote it rests on.

**Prepare.** `prepare.py` fills the official specification form and the battery data sheet from the same spec records.

Design rule: **AI reads, code checks, people decide.** The decisions here are made by plain Python. The same inputs always give the same output. No model is called when a variant is planned or a form is filled. Two test scripts, `extract_rules.py` and `photo_slots.py`, send public pages and public photos to free demos of open models. Nothing here needs an account, a key or a paid API.

> **Protocol A is blind.** Use only the [participant kit](protocol_a/PETUNJUK_PROTOKOL_A.md) and the specified regulations for the manual pass. Do not inspect the test fixtures, scenario descriptions or full planner output first. The [public report](../../submission/HomoloGuard_demo.html) and the default [replay](../../experiments/check_results.py) cover S0–S6 only.

## What is in this folder

| Path | What it is |
|---|---|
| `build_specs.py`, `hp/specs.py` | Turns Toyota-Astra's public spec records (`sources/TOY12` to `sources/TOY17`) into one normalised spec file per variant. Each field keeps its source label, raw label and raw value. `quality_notes()` flags values that look misplaced or contradictory. |
| `specs/*.json` | Ten real variants (Avanza, Veloz Hybrid, Kijang Innova Zenix, Yaris Cross) and two **hypothetical** ones, marked `"hypothetical": true`. |
| `rules/id_pm33_type_variant.json` | Indonesian type vs variant: PM 33/2018 as amended by PM 30/2020 and PM 23/2021. Covers Pasal 52(7) main specs with the tolerances in ayat (8)–(14), and Pasal 55(3) supporting specs. |
| `rules/id_pm44_electrified_tests.json` | Extra tests for vehicles with an electric motor: PM 44/2020 as amended by PM 86/2020. |
| `rules/unr_vehicle_type.json` | "Vehicle type" definitions of UN R100, R94, R51, R83, R101, R10 and R13-H, from UN ODS documents. |
| `hp/engine.py` | The comparator. |
| `hp/report.py` | Writes the HTML and Markdown reports. |
| `verify_quotes.py` | Checks that every quote in the rules appears word for word in the archived PDF. |
| `law/amendments.json` | Articles that later regulations deleted or moved, each with its quote. A test rejects any rule or form that still cites one. |
| `prepare.py`, `hp/form_docx.py` | Fill the official forms from two spec records and write them as a Word file, plus a JSON file with the source of every cell. |
| `forms/*.json` | The layout of the two forms, transcribed from the annexes: PM 33/2018 Lampiran I Contoh 3, and PM 44/2020 Lampiran I as amended by PM 86/2020. |
| `extract_rules.py` | The "AI reads" step as a test: an open vision-language model reads page images and returns the type criteria. Code scores them against the reference rules and checks every quote. Results below. |
| `photo_slots.py` | Photo check: SigLIP says whether a photo shows the front, rear or side, and code compares that with the photo's slot. |
| `impact_estimate.py` | Time estimate from counted inputs and published rates. A calculation, not a measurement. |
| `scenarios.json` | Ten scenarios: one control (S0), four real pairs (S1–S4), two hypothetical (S5, S6) and three real pairs for Protocol A (S7–S9). |
| `tests/` | Automated tests (pytest), 85 cases in five files: the engine, the forms, the AI checks, dead citations, and one spec change at a time. |
| `out/` | Archived S0–S6 JSON, form, model answers, prompts, photo scores and historical time model. Do not overwrite these when replaying. Full reports and S7–S9 output are local only. |
| `protocol_a/` | Kit for Protocol A, the manual-versus-tool test on S7–S9: spec sheets, the worksheet, `make_kit.py` and `compare.py`. Instructions in Indonesian: `PETUNJUK_PROTOKOL_A.md`. |

## Run

From the **repository root**, install [requirements.txt](../../requirements.txt). The first two commands need no downloaded regulations, photos, network calls or API keys.

```bash
python -I experiments/check_results.py
python -I -m pytest -q --tb=no poc/planner/tests
```

With the [original source files](../../sources/INDEX.md) restored to `sources/`, also run `python -I experiments/check_results.py --sources sources`. The verifier converts the regulations locally and can take a few minutes.

For a new model run, the following commands are **optional**. The first only prepares page images. The other two send public images to third-party demos. Never use confidential files. The photo demo also needs `gradio_client` installed separately. The availability and versions of both remote demos may change.

```bash
python -I poc/planner/extract_rules.py --sources sources --rules poc/planner/rules --specs poc/planner/specs --out build/extract --dry-run
python -I poc/planner/extract_rules.py --sources sources --rules poc/planner/rules --specs poc/planner/specs --out build/extract
python -I poc/planner/photo_slots.py --photos sources/PHOTO01_commons_toyota_views --out build/photos
```

## Results (18 and 19 Dec 2026)

- **Quotes:** 84 of 84 appear word for word in the archived regulation PDFs. So do the 5 quotes in `law/amendments.json`.
- **Tests:** all 85 cases pass.
- **One change at a time** (`tests/test_single_changes.py`). The expected results were typed from Pasal 52 and 55, not read from the rule file:
  - 29 of 29 main-spec changes give NEW_TYPE and name the right clause;
  - all 8 tolerances hold just inside and just outside both limits;
  - 10 supporting-spec changes give VARIANT.

  This shows that the planner follows the text. It says nothing about agreement with real Kemenhub decisions. The test record uses marked test values for fields that are not public.
- **Rules loaded:** 68 criteria and tests, taken from 12 regulation PDFs with 1,057 pages in total (counted with pypdf).
- **Run time:** 0.066 s for all ten scenarios on a laptop.

The table shows S0–S6. S7–S9 are left out on purpose: they are the Protocol A pairs (see below).

| Scenario | ID-PM33 | ID-PM44 | R100 | R94 | R51 | R83 | R101 | R10 | R13H |
|---|---|---|---|---|---|---|---|---|---|
| S0 control: Veloz Hybrid V vs itself | UNKNOWN | EXPERT_REVIEW | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| S1 Avanza 1.5 G CVT → Veloz Hybrid V | NEW_TYPE | NEW_TESTS | NEW_APPROVAL | EXPERT_REVIEW | TYPE_CHANGE | TYPE_CHANGE | TYPE_CHANGE | EXPERT_REVIEW | TYPE_CHANGE |
| S2 Avanza 1.5 G CVT → 1.5 G M/T | NEW_TYPE | NOT_APPLICABLE | NOT_APPLICABLE | UNKNOWN | UNKNOWN | TYPE_CHANGE | TYPE_CHANGE | UNKNOWN | TYPE_CHANGE |
| S3 Avanza 1.5 G CVT → 1.3 E CVT | NEW_TYPE | NOT_APPLICABLE | NOT_APPLICABLE | UNKNOWN | TYPE_CHANGE | TYPE_CHANGE | TYPE_CHANGE | UNKNOWN | TYPE_CHANGE |
| S4 Veloz Hybrid V → Q Modellista | UNKNOWN | EXPERT_REVIEW | UNKNOWN | EXPERT_REVIEW | UNKNOWN | UNKNOWN | EXPERT_REVIEW | UNKNOWN | UNKNOWN |
| S5 **hypothetical**: Avanza body with the Veloz Hybrid power train | NEW_TYPE | NEW_TESTS | NEW_APPROVAL | EXPERT_REVIEW | TYPE_CHANGE | TYPE_CHANGE | TYPE_CHANGE | EXPERT_REVIEW | EXPERT_REVIEW |
| S6 **hypothetical**: Veloz Hybrid V in left-hand drive | UNKNOWN | EXPERT_REVIEW | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

How to read the results:

- **S0** finds no difference, as a control should. It still says UNKNOWN, not SAME, because the public data lack mass, frame, axle and battery fields. The planner will not say "same type" when main-spec data are missing.
- **S1** compares two vehicles that are sold as separate models. Under Pasal 52(7) the planner finds these main-spec differences:
  - power train (petrol vs hybrid);
  - the electric motor has no reference power value on the petrol vehicle;
  - engine power: 106 → 91 PS, which is −14.2% against a tolerance of −5% / +10%;
  - engine torque: 137.3 → 121 Nm, which is −11.9%;
  - brake type;
  - parking-brake operation.

  The tread changes together with the tyre size, so it is treated as Pasal 55(3)(i), which is variant level. An engineer must confirm that.

  S1 also lists 26 items in the two public records that differ but that no loaded clause reads, for example turning radius, steering column, bore × stroke and fuel-tank capacity. Many appear in only one of the two records. They change no status; they are listed so an engineer can judge them.
- **S2:** CVT vs manual is a main spec under Pasal 52(7)(c)(1) ("jenis pengoperasian"). How Kemenhub files these two variants in practice is not public.
- **S5** asks the question behind TMMIN's stated bottleneck: what would an Avanza Hybrid trigger? The power-train change alone makes a new Indonesian type. It also needs the PM 44 additional tests and a new R100 approval, because the Avanza has no electric power train to extend from. This spec is **hypothetical**: Avanza fields with the Veloz Hybrid power-train fields copied in. It is not a Toyota product.
- **S6** shows a **coverage gap**. Steering position changes, but no loaded clause covers it, so the planner reports it rather than staying silent.

## What the report shows for each scenario

- **Ringkasan:** a plain-language summary in Indonesian. It gives the Indonesian status with the main specs that differ and their deviation, the PM 44 tests (required, dependent on missing data, or for expert review), the UN R statuses, and how many data items are still needed. `summary.md` repeats these summaries.
- **Results per regulation:** the status, the clause, the exact quote and the fields compared.
- **Data requests:** what an engineer must supply before a status can be final; 33 for S1 and 32 for S5.
- **Coverage gaps:** differences that no loaded clause covers, such as the steering position in S6.
- **Unmapped raw differences:** items in the public records that differ but that no normalised field reads. They change no status. The hypothetical specs have no raw record, so the report shows "n/a" for S5 and S6.
- **Data-quality flags:** values in a public record that look misplaced or that contradict another cell. The planner does not use a flagged value, and the report prints the flag next to the vehicle.

## Protocol A: manual versus tool (blind)

No participant measurements are reported in v5. From `poc/planner/`, generate a blank worksheet with `python -I protocol_a/make_kit.py` only if you have none. Follow [the blind procedure](protocol_a/PETUNJUK_PROTOKOL_A.md). Finish the manual pass for every selected pair before generating the ten-case report, since its summary reveals all three outcomes. Time your review, then run the comparison.

```bash
python -I run_planner.py --specs specs --rules rules --scenarios scenarios.json --out ../../build/private
# Open ../../build/private/report.html only after the manual pass, then record review times.
python -I protocol_a/compare.py protocol_a/lembar_kerja_protokol_a.xlsx ../../build/private ../../build/private/hasil_protokol_a.md
```

`compare.py` reads only the yellow input cells and the planner's `plan_S*.json`. It writes the timing, the agreement and every disagreement to `hasil_protokol_a.md`. A disagreement is not scored against either side, because neither is ground truth: each one is either a reading error or a rule the planner gets wrong, and both are worth finding.

Rules:

- Do the manual pass without AI help and without opening `out/`.
- Never change a manual answer after seeing the tool. Add a note that starts with `SETELAH ALAT:` instead.
- `make_kit.py` rebuilds the worksheet and overwrites a filled one. Do not run it once you have started.
- Report the result with the four caveats in `PETUNJUK_PROTOKOL_A.md`. The measurer is a student, not a homologation engineer, and the worksheet already lists the items to check. It is not a saving measured at TMMIN.

## Prepare: the filled forms

Output for Veloz Hybrid V (standard) and Q Modellista (variant), public data only: `out/forms/form_veloz_hev_V__veloz_hev_Q_modellista.docx`.

- **Filled:** 38 of 127 cells: 37 of 110 in the PM 33 form and 1 of 17 in the battery sheet.
- **Empty cells** are marked "belum ada data". The script never guesses.
- **One cell for all variants:** where the form has a single cell and the two vehicles differ, the script marks a conflict, because that item is a main spec and the "variant" may be a new type. This pair has none.

## AI reading test (19 Dec 2026)

The rule files were drafted with an AI assistant from the converted PDFs, and `verify_quotes.py` then checked every quote word for word. Which spec field each criterion maps to is an interpretation; a homologation engineer has not reviewed it yet. `extract_rules.py` tests whether an open model can do the reading step on its own:

1. Code cuts the "vehicle type" definition of each regulation out of the PDF as page images (9 parts).
2. Step-3.7-Flash (open weights, Apache-2.0), through its free public demo, returns the criteria as JSON, each with a quote.
3. Code compares them with the reference rules and checks every quote against the PDF text.

| Measure | Result |
|---|---|
| Reference clauses found | 55 of 59 |
| Quotes found word for word | 86 of 90 |
| Same "hard" or "judgement" label (UN regulations) | 23 of 24 |
| At least one spec field in common with the reference | 50 of 55 |

[The score table](out/extract/image/score.md) has the figures per regulation. `out/extract/image/sent/` contains the text prompts. The dry run recreates the associated crops locally from the source PDFs.

- **Missed clauses:** Pasal 52(7) huruf i angka 1, 2, 4 and 7. The model read them but returned huruf i as one item.
- **Rejected quotes:** one reversed the meaning ("motor penggerak listrik" for "motor penggerak selain listrik", Pasal 52(7)(b)(5)), one had a wrong letter, and two differed in a comma or a footnote mark.
- **Second run:** on the first run, neither answer for Pasal 52 held complete JSON, so code rejected both. The pages were then split over two requests with the same prompt.
- **Limit:** the score is agreement with an AI-drafted reference, not with an engineer.

## Photo check (19 Dec 2026)

43 free-licence photos of Toyota cars from Wikimedia Commons (`sources/PHOTO01`), labelled front, rear or side from their titles. The prompts were written once, before the first run.

| Model | Right | Front | Rear | Side |
|---|---|---|---|---|
| SigLIP | 39 of 43 | 12 of 15 | 15 of 15 | 12 of 13 |
| CLIP | 29 of 43 | 14 of 15 | 14 of 15 | 1 of 13 |

The official form has separate slots for the left and right side. Left against right has not been tested. Photos of unreleased cars are confidential, so in real use SigLIP has to run inside the company network.

## Time estimate

[This historical estimate](out/impact/impact.json) combines S1 reading effort with an S4 form. It is **not** a paired timing study. Its assumed reading and entry rates are not homologation measurements. The [v5 deck](../../submission/HomoloGuard_v5.pdf) instead estimates only the keystrokes for the 32 source-derived entries, with an explicit break-even condition.

## Statuses

| Status | Meaning |
|---|---|
| NEW_TYPE | A Pasal 52(7) main spec differs (outside its tolerance), so it is a new type and needs a new uji tipe (Pasal 54(2)). |
| VARIANT | Only Pasal 55(3) supporting specs differ, so it needs a variant check (Pasal 55(4)). |
| UNKNOWN | No difference found, but data needed for a conclusion are missing. The `data_requests` list says which. |
| EXPERT_REVIEW | A difference that the clause qualifies by its effect, for example "in so far as they have a negative effect", or that no clause classifies. |
| NEW_TESTS / NEW_APPROVAL | Additional tests (PM 44), or a new UN R approval because there is nothing to extend. |
| TYPE_CHANGE | A UN R "vehicle type" criterion differs. Notify the authority, who decides between an extension and a new test or approval. |
| NOT_APPLICABLE / NO_CHANGE_FOUND / SAME | Self-explanatory. |

## Limits (read before quoting a result)

1. **This is a planning aid for homologation engineers, not a legal opinion.** Ditjen Hubdat and the foreign authorities decide.
2. **Rules cover the "type" definitions only.** They do not cover the test procedures, and they do not cover every regulation a vehicle needs. The Indonesian criteria come from the 2018 text and its two amendments. No later amendment was found in a desktop search, but none was ruled out.
3. **UN Regulation texts are UN ODS consolidated versions dated 2013–2022.** Later series exist; for example, the EU published R100 05 series and R94 05 series in 2026 (search result only). The definitions must be re-checked against the series each export market applies.
4. **Indonesia is not a party to the 1958 Agreement** (UN Treaty Collection, archived as REG11). The UN R columns matter for export markets that apply those regulations. Indonesia had signed the ASEAN MRA by 2023 but had not ratified it then (GIIAS 2023 decks); its status in 2026 was not found.
5. **Public data are thin.** These fields are missing for every vehicle:
   - curb mass, GVW, axle data;
   - battery capacity and chemistry;
   - frame type.

   The Avanza records also have no engine code. Several fields are inferred from labels, marked `I` in the spec files: transmission operation, brake type and parking-brake operation. Inside Toyota these would come from engineering data, which is the point of the tool.
6. **The free demos are for this prototype only.** They are shared and can change or close. Both models have open Apache-2.0 weights, but Step-3.7-Flash has 198B parameters, so hosting it needs a GPU server.
7. **Text comparison is literal after normalising case, spaces and hyphens.** "Torsion-Beam" and "Torsion Beam" match. Synonyms such as "Disc" and "cakram" are not mapped across languages.

## Labels in the spec files

- `V`: copied from the official record.
- `H`: calculated, for example torque from kgm to Nm, or tyre diameter from the tyre size.
- `I`: inferred from a label.

A hypothetical spec has `"hypothetical": true`, and each field copied into it has a note that starts with `HYPOTHETICAL:`.
