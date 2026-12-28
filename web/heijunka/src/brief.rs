use std::{cmp::Reverse, rc::Rc};

use engine::{Plan, counts, letter};
use yew::prelude::*;

use crate::{help, num, scene};

#[derive(Properties, PartialEq)]
pub struct BriefProps {
    pub initial: Rc<Plan>,
    pub chosen: Rc<Plan>,
    pub proposed: bool,
    pub fixed: bool,
    pub closed: bool,
    pub name: String,
    pub on_revise: Callback<MouseEvent>,
    pub on_export: Callback<MouseEvent>,
    pub on_print: Callback<MouseEvent>,
    pub on_info: Callback<MouseEvent>,
}

#[derive(Properties, PartialEq)]
struct Plans {
    initial: Rc<Plan>,
    chosen: Rc<Plan>,
}

const STATIONS: usize = 15;
const PAGE: usize = 15;

fn priority(value: u8) -> &'static str {
    match value {
        0..=9 => "Rendah",
        10..=19 => "Ringan",
        20..=74 => "Perhatian",
        _ => "Utama",
    }
}

fn peak(row: &[u8; STATIONS]) -> (usize, u8) {
    let mut best = 0;
    for s in 1..STATIONS {
        if row[s] > row[best] {
            best = s;
        }
    }
    (best, row[best])
}

fn frequency(prefix: &'static str, index: usize, before: u8, value: u8) -> Html {
    html! {
        <span class="brief-frequency" data-level={priority(value)}>
            {prefix}{index + 1}{" "}<b>{value}</b>
            if value > before {
                <span aria-label={format!("naik dari {before}")} title={format!("Naik dari {before}")}>{"↑"}</span>
            }
        </span>
    }
}

fn station_chips(initial: &Plan, chosen: &Plan, i: usize, all: bool) -> Html {
    let row = &chosen.cells[i];
    let mut stations: [usize; STATIONS] = std::array::from_fn(|s| s);
    if !all {
        stations.sort_unstable_by_key(|&s| (Reverse(row[s]), s));
    }
    let highest = stations[0];
    html! {
        <span class="brief-chips">
            {for stations.into_iter().filter(|&s| all || row[s] >= 10 || s == highest).map(|s| {
                frequency("St.", s, initial.cells[i][s], row[s])
            })}
        </span>
    }
}

#[derive(Properties, PartialEq)]
struct PositionProps {
    initial: Rc<Plan>,
    chosen: Rc<Plan>,
    index: usize,
}

#[function_component(Position)]
fn position(props: &PositionProps) -> Html {
    let expanded = use_state_eq(|| false);
    let toggle = {
        let expanded = expanded.clone();
        Callback::from(move |_| expanded.set(!*expanded))
    };
    let PositionProps {
        initial,
        chosen,
        index: i,
    } = props;
    let i = *i;
    let model = chosen.order[i];
    let from = initial.order[i];
    let level = priority(peak(&chosen.cells[i]).1);
    html! {
        <tr data-level={level} class={(model != from).then_some("brief-changed")}>
            <th scope="row"><span class="brief-screen">{"Unit "}</span>{i+1}</th>
            <td><span class="brief-screen">{"Model "}</span>{letter(model).to_string()}</td>
            <td>
                <span class="brief-screen">
                    if model == from { {"Tetap"} } else { {format!("Dari {}", letter(from))} }
                </span>
                <span class="brief-paper">{letter(from).to_string()}</span>
            </td>
            <td class="brief-screen">
                <button class="brief-disclose" type="button" onclick={toggle}
                    aria-expanded={(*expanded).to_string()}
                    title={format!("Semua stasiun untuk unit {}", i + 1)}>
                    {station_chips(initial, chosen, i, *expanded)}
                </button>
            </td>
            <td class="brief-screen"><span class="brief-level">{level}</span></td>
            {for chosen.cells[i].iter().enumerate().map(|(s, &v)| html! {
                <td class="brief-paper">{v}if v > initial.cells[i][s] { {"↑"} }</td>
            })}
        </tr>
    }
}

#[function_component(Schedule)]
fn schedule(props: &Plans) -> Html {
    html! {
        <section class="panel brief-schedule" aria-labelledby="brief-schedule-title">
            <div class="brief-heading brief-screen">
                <h2 id="brief-schedule-title">{"Urutan bernomor dan titik stasiun"}</h2>
                {help("Angka stasiun", "Angka menunjukkan berapa kali bantuan diperlukan dalam 100 skenario. Panah naik berarti lebih sering daripada urutan awal. Buka baris untuk melihat 15 stasiun.")}
            </div>
            <div class="brief-table-wrap" role="region" aria-label="Urutan unit" tabindex="0">
                <table>
                    <thead>
                        <tr>
                            <th scope="col">{"Posisi"}</th>
                            <th scope="col">{"Model"}</th>
                            <th scope="col">{"Awal"}</th>
                            <th scope="col" class="brief-screen">{"Stasiun per 100 skenario"}</th>
                            <th scope="col" class="brief-screen">{"Prioritas"}</th>
                            {for (1..=STATIONS).map(|s| html! { <th class="brief-paper" scope="col">{"S"}{s}</th> })}
                        </tr>
                    </thead>
                    <tbody>
                        {for (0..props.chosen.order.len()).map(|i| html! {
                            <Position key={i} initial={props.initial.clone()} chosen={props.chosen.clone()} index={i} />
                        })}
                    </tbody>
                </table>
            </div>
        </section>
    }
}

#[function_component(Stations)]
fn stations(props: &Plans) -> Html {
    let expanded = use_state_eq(|| None::<usize>);
    let ranking = use_memo(props.chosen.clone(), |plan| {
        let mut stations: [(usize, Vec<usize>); STATIONS] = std::array::from_fn(|s| {
            let mut units: Vec<_> = (0..plan.order.len()).collect();
            units.sort_unstable_by_key(|&i| (Reverse(plan.cells[i][s]), i));
            (s, units)
        });
        stations.sort_unstable_by_key(|(s, units)| (Reverse(plan.cells[units[0]][*s]), *s));
        stations
    });
    html! {
        <section class="panel brief-stations" aria-label="Titik perhatian stasiun">
            <div class="brief-heading brief-wide">
                <h2>{"Stasiun prioritas pengarahan"}</h2>
                {help("Prioritas stasiun", "Stasiun diurutkan menurut angka tertinggi pada satu unit. Pilih stasiun untuk melihat semua unit. Panah naik berarti lebih sering daripada urutan awal.")}
            </div>
            <div class="brief-station-list">
                {for ranking.iter().map(|(s, units)| {
                    let s = *s;
                    let value = props.chosen.cells[units[0]][s];
                    let open = *expanded == Some(s);
                    let toggle = {
                        let expanded = expanded.clone();
                        Callback::from(move |_| expanded.set((!open).then_some(s)))
                    };
                    let chip = |&i: &usize| frequency("U", i, props.initial.cells[i][s], props.chosen.cells[i][s]);
                    html! {
                        <div key={s} class="brief-station" data-level={priority(value)}>
                            <button class="brief-station-row" type="button" onclick={toggle} aria-expanded={open.to_string()}>
                                <strong>{"Stasiun "}{s + 1}</strong>
                                <span class="brief-level brief-narrow">{priority(value)}</span>
                                <span class="brief-track"><span style={format!("width:{value}%")}></span></span>
                                <b>{value}<span class="brief-narrow">{"/100"}</span></b>
                                <span class="brief-chips">
                                    {for units.iter().take(3).take_while(|&&i| props.chosen.cells[i][s] > 0).map(chip)}
                                    if value == 0 { {"Tidak ada bantuan"} }
                                </span>
                            </button>
                            if open {
                                <div class="brief-station-detail" tabindex="0" role="region"
                                    aria-label={format!("Semua unit di stasiun {}", s+1)}>
                                    <strong>{"Semua unit per 100 skenario"}</strong>
                                    <div class="brief-chips">{for units.iter().map(chip)}</div>
                                </div>
                            }
                        </div>
                    }
                })}
            </div>
        </section>
    }
}

fn most_frequent(plan: &Plan, start: usize, end: usize) -> usize {
    (start..end)
        .min_by_key(|&i| Reverse(peak(&plan.cells[i]).1))
        .unwrap()
}

#[function_component(PocketOrder)]
fn pocket_order(props: &Plans) -> Html {
    let Plans { initial, chosen } = props;
    let n = chosen.order.len();
    let selected = use_state_eq(|| most_frequent(chosen, 0, PAGE.min(n)));
    let start = *selected / PAGE * PAGE;
    let end = (start + PAGE).min(n);
    let (station, value) = peak(&chosen.cells[*selected]);
    let change_page = |offset: usize| {
        let selected = selected.clone();
        let chosen = chosen.clone();
        Callback::from(move |_| {
            selected.set(most_frequent(&chosen, offset, (offset + PAGE).min(n)))
        })
    };
    let mut attention: Vec<_> = (start..end)
        .filter(|&i| i == *selected || peak(&chosen.cells[i]).1 >= 10)
        .collect();
    attention.sort_unstable_by_key(|&i| (i != *selected, Reverse(peak(&chosen.cells[i]).1), i));
    html! {
        <div class="brief-order brief-narrow">
            <div class="brief-zone">
                {scene("zone", format!("Animasi 3D Unit {}", *selected + 1), format!("St.{} {value}/100", station + 1), *selected + 1, station + 1, value)}
            </div>
            <section class="panel brief-picker">
                <div class="brief-heading">
                    <h2>{format!("Urutan {} sampai {end}", start+1)}</h2>
                    <span>{format!("Rerata {}", num(chosen.mean()))}</span>
                </div>
                <div class="brief-unit-grid">
                    {for (start..end).map(|i| {
                        let active = *selected == i;
                        let selected = selected.clone();
                        let model = letter(chosen.order[i]);
                        let level = priority(peak(&chosen.cells[i]).1);
                        html! {
                            <button type="button" aria-pressed={active.to_string()} data-level={level}
                                aria-label={format!("Unit {}, model {model}, {level}", i+1)} onclick={Callback::from(move |_| selected.set(i))}>
                                <span>{"#"}{i + 1}</span>
                                <strong>{"Mdl "}{model.to_string()}</strong>
                            </button>
                        }
                    })}
                </div>
                if n > PAGE {
                    <div class="brief-pages">
                        <button class="btn" type="button" disabled={start == 0} onclick={change_page(start.saturating_sub(PAGE))}>{"Sebelumnya"}</button>
                        <span>{format!("{} / {}", start / PAGE + 1, n.div_ceil(PAGE))}</span>
                        <button class="btn" type="button" disabled={end == n} onclick={change_page(end)}>{"Berikutnya"}</button>
                    </div>
                }
            </section>
            <section class="panel brief-attention">
                <h2>{if attention.len() > 1 { "Unit pilihan dan titik perhatian" } else { "Unit pilihan" }}</h2>
                <div>
                    {for attention.into_iter().map(|i| {
                        let level = priority(peak(&chosen.cells[i]).1);
                        let active = i == *selected;
                        html! {
                            <div key={i} class="brief-unit" data-level={level}>
                                <div class="brief-unit-name" aria-live={if active { "polite" } else { "off" }}>
                                    <strong>{format!("Unit {} · Model {}", i+1, letter(chosen.order[i]))}
                                        if chosen.order[i] != initial.order[i] { {format!(" (dari {})", letter(initial.order[i]))} }
                                    </strong>
                                    if active { <span class="brief-level">{level}</span> }
                                </div>
                                {station_chips(initial, chosen, i, false)}
                                if active {
                                    <details>
                                        <summary>{"Semua stasiun per 100 skenario"}</summary>
                                        {station_chips(initial, chosen, i, true)}
                                    </details>
                                }
                            </div>
                        }
                    })}
                </div>
            </section>
        </div>
    }
}

#[derive(Clone, Copy, PartialEq)]
enum View {
    Order,
    Stations,
    Summary,
}

fn navigation(active: &UseStateHandle<View>) -> Html {
    let items = [
        (View::Order, "Urutan", "M3 4h18M3 12h13M3 20h8"),
        (
            View::Stations,
            "Stasiun",
            "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
        ),
        (View::Summary, "Ringkas", "M4 3h11l5 5v13H4zM8 11h8M8 16h6"),
    ];
    html! {
        <nav class="brief-nav brief-narrow" aria-label="Lembar pengarahan sif">
            {for items.into_iter().map(|(view, label, path)| {
                let active = active.clone();
                let current = view == *active;
                let switch = Callback::from(move |e: MouseEvent| {
                    active.set(view);
                    if let Some(window) = e.view() { window.scroll_to_with_x_and_y(0.0, 0.0); }
                });
                html! {
                    <button type="button" onclick={switch} aria-pressed={current.to_string()}>
                        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d={path} /></svg>
                        {label}
                    </button>
                }
            })}
        </nav>
    }
}

#[function_component(Brief)]
pub fn brief(props: &BriefProps) -> Html {
    let view = use_state_eq(|| View::Order);
    let (page, title) = match *view {
        View::Order => ("order", "HEIJUNKA+"),
        View::Stations => ("stations", "Titik perhatian stasiun"),
        View::Summary => ("summary", "Ringkasan dan cetak"),
    };
    let initial = &props.initial;
    let chosen = &props.chosen;
    let n = chosen.order.len();
    let models = counts(&chosen.order);
    let matching = models == counts(&initial.order);
    let model_total = models.iter().filter(|&&v| v != 0).count();
    let changes = chosen
        .order
        .iter()
        .zip(&initial.order)
        .filter(|(a, b)| a != b)
        .count();
    let original = initial.mean();
    let mean = chosen.mean();
    let delta = original - mean;
    let decision = if props.fixed {
        "Periksa saja, urutan tetap"
    } else if props.proposed {
        "Pakai urutan usulan"
    } else {
        "Pertahankan urutan awal"
    };
    let ending = if props.closed {
        "Wajib kembali ke awal stasiun"
    } else {
        "Selesai di posisi terakhir"
    };
    let unit = most_frequent(chosen, 0, n);
    let (station, value) = peak(&chosen.cells[unit]);
    let revise = html! { <button type="button" class="btn" onclick={props.on_revise.clone()}>{"Kembali revisi"}</button> };
    let print = html! { <button type="button" class="btn" onclick={props.on_print.clone()}>{"Cetak lembar"}</button> };
    let export = html! { <button type="button" class="btn primary" onclick={props.on_export.clone()}>{"Unduh CSV lokal"}</button> };
    html! {
        <div class="brief" data-view={page}>
            <header class="brief-mobile-head brief-narrow">
                <h1>{title}</h1>
                if *view == View::Order { <span class="chip blue">{"Draf lokal"}</span> }
                <button class="btn" type="button" onclick={props.on_info.clone()}>{"? Info"}</button>
            </header>
            <header class="panel brief-tools brief-wide">
                <h1>{"Draf lembar pengarahan sif"}</h1>
                <span class="brief-note">{"Draf lokal, belum ke pabrik"}</span>
                {help("Batas draf", "Posisi unit bukan waktu pengerjaan. Periksa material, komitmen, dan tenggat sebelum menggunakan urutan ini. Aplikasi tidak mengirim draf ke pabrik.")}
                <div class="brief-actions">{revise.clone()}{print.clone()}{export.clone()}</div>
            </header>
            <PocketOrder initial={initial.clone()} chosen={chosen.clone()} />
            <section class="brief-cover brief-paper">
                <h1>{"HEIJUNKA+ · Draf lembar pengarahan sif"}</h1>
                <h2>{&props.name}</h2>
                <p>{format!("{decision} · {n} unit · {changes} posisi berubah")}</p>
                <p>{format!("15 stasiun · Siklus 90 satuan waktu · Batas tiap stasiun 150 · {ending}")}</p>
                <p>{format!("Rerata bantuan {} · Urutan awal {}", num(mean), num(original))}</p>
                <p class="brief-print-counts">{"Jumlah per model"}
                    {for models.iter().enumerate().map(|(m, count)| html! { <span>{format!("{} {count}", letter(m as u8))}</span> })}
                </p>
                <p>{"S1 sampai S15 menunjukkan frekuensi bantuan per 100 skenario. ↑ berarti naik dari urutan awal."}</p>
                <p>{"Posisi bukan waktu pengerjaan. Cek material, komitmen, dan tenggat. Draf ini belum dikirim ke pabrik."}</p>
            </section>
            <Schedule initial={initial.clone()} chosen={chosen.clone()} />
            <section class="panel brief-totals" aria-label="Ringkasan draf">
                <div class="brief-metrics">
                    <div>
                        <strong>{n}{" unit"}</strong>
                        if matching { <span class="green">{model_total}{" model cocok"}</span> }
                        else { <span class="red">{"Jumlah berbeda"}</span> }
                    </div>
                    <div><strong class="blue">{num(mean)}</strong><span>{"Rerata bantuan"}</span></div>
                    <div>
                        if delta > 0.0 { <strong class="green">{"Turun "}{num(delta)}</strong> }
                        else if delta < 0.0 { <strong class="red">{"Naik "}{num(-delta)}</strong> }
                        else { <strong>{"Tetap"}</strong> }
                        <span>{"Dari awal "}{num(original)}</span>
                    </div>
                </div>
                <div class="brief-counts">
                    {for models.iter().enumerate().filter(|(_, count)| **count > 0).map(|(m, count)| html! {
                        <span>{format!("{} {count}", letter(m as u8))}</span>
                    })}
                </div>
                <div class="brief-decision">
                    <strong>{decision}</strong><span>{changes}{" posisi berubah"}</span>
                    <span>{&props.name}</span>
                </div>
            </section>
            <Stations initial={initial.clone()} chosen={chosen.clone()} />
            <section class="panel brief-line" aria-label="Alur lini">
                <div class="brief-line-scene">
                    {scene("line", "Animasi 3D Alur Lini".into(), "15 stasiun".into(), unit + 1, station + 1, value)}
                </div>
                <div class="brief-reminders">
                    <span class="brief-note">{"Cek material"}</span>
                    <span class="brief-note">{"Cek komitmen"}</span>
                    <span class="chip blue">{"Draf lokal"}</span>
                </div>
            </section>
            <section class="panel brief-export brief-narrow">
                <h2>{"Ekspor lokal tanpa server"}</h2>
                {export}
                {print}
                <button type="button" class="btn" onclick={props.on_info.clone()}>{"Penjelasan peta dan batasan"}</button>
                {revise}
            </section>
            {navigation(&view)}
        </div>
    }
}
