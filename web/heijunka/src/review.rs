use super::*;
use engine::{Plan, STATIONS, counts, letter};
use std::cmp::Reverse;

#[derive(Properties, PartialEq)]
pub(super) struct MapProps {
    pub report: Rc<Review>,
    pub checked: [bool; 3],
    pub on_check: Callback<usize>,
    pub on_choose: Callback<bool>,
    pub on_back: Callback<MouseEvent>,
}

fn peak(plan: &Plan, unit: usize) -> usize {
    (0..STATIONS)
        .max_by_key(|&s| (plan.cells[unit][s], Reverse(s)))
        .unwrap()
}
fn band(n: u8) -> &'static str {
    match n {
        0 => "zero",
        1..=19 => "low",
        20..=49 => "mid",
        50..=74 => "high",
        _ => "top",
    }
}
fn change(a: u8, b: u8) -> String {
    if b == a {
        "Tetap".into()
    } else if a == 0 {
        "Titik baru".into()
    } else if b == 0 {
        "Hilang".into()
    } else if b > a {
        format!("Naik {}", b - a)
    } else {
        format!("Turun {}", a - b)
    }
}
const WINDOW: usize = 15;
#[function_component(Map)]
pub(super) fn map(props: &MapProps) -> Html {
    let initial = &*props.report.initial;
    let proposal = props.report.proposal.as_deref();
    let fixed = proposal.is_none();
    let alt = proposal.unwrap_or(initial);
    let n = initial.order.len();
    let original = use_state(|| fixed);
    let plan = if *original { initial } else { alt };
    let selection = use_state(|| {
        let i = (0..n)
            .max_by_key(|&i| plan.cells[i].iter().copied().map(u16::from).sum::<u16>())
            .unwrap();
        (i, peak(plan, i))
    });
    let (unit, station) = *selection;
    let first = unit / WINDOW * WINDOW;
    let last = (first + WINDOW).min(n);
    let selected = plan.cells[unit][station];
    let moved = initial
        .order
        .iter()
        .zip(&alt.order)
        .filter(|(a, b)| a != b)
        .count();
    let labels = counts(&initial.order).iter().filter(|&&x| x > 0).count();
    let delta = initial.mean() - alt.mean();
    let emphasis = initial.cells[unit].iter().filter(|&&f| f >= 50).count();
    let choose = |i: usize, s: usize| {
        let state = selection.clone();
        Callback::from(move |_: MouseEvent| state.set((i, s)))
    };
    let segment = |before: bool| {
        let tab = original.clone();
        let active = *tab == before;
        let focus = selection.clone();
        let s = peak(if before { initial } else { alt }, unit);
        html! { <button aria-pressed={active.to_string()} onclick={Callback::from(move |_|{tab.set(before);focus.set((unit,s));})}>{if before {"Urutan awal"}else{"Peta usulan"}}</button> }
    };
    let nav = {
        let state = selection.clone();
        Callback::from(move |e: KeyboardEvent| {
            let next = match e.key().as_str() {
                "ArrowLeft" => (unit.saturating_sub(1), station),
                "ArrowRight" => ((unit + 1).min(n - 1), station),
                "ArrowUp" => (unit, station.saturating_sub(1)),
                "ArrowDown" => (unit, (station + 1).min(STATIONS - 1)),
                "Home" => (0, station),
                "End" => (n - 1, station),
                _ => return,
            };
            e.prevent_default();
            state.set(next);
        })
    };
    use_effect_with((unit, station, *original), move |_| {
        if let Some(element) = web_sys::window()
            .unwrap()
            .document()
            .unwrap()
            .get_element_by_id("map-active")
            && let Some(container) = element.closest(".matrix-scroll").ok().flatten()
        {
            let x = element.get_bounding_client_rect().left()
                - container.get_bounding_client_rect().left();
            if x < 81. || x + element.client_width() as f64 > container.client_width() as f64 {
                container.set_scroll_left(
                    container.scroll_left() + x as i32 - container.client_width() / 2,
                );
            }
        }
    });
    let mut ranking: Vec<usize> = (0..STATIONS).collect();
    let a = &initial.cells[unit];
    let b = &alt.cells[unit];
    if *original {
        ranking.sort_by_key(|&s| Reverse(a[s]));
    } else {
        // Reserve room for decreases so new calls cannot hide where the load came from.
        ranking.sort_by_key(|&s| {
            (
                Reverse(b[s] > a[s]),
                Reverse(b[s] > a[s] && b[s] >= 20),
                Reverse(b[s].abs_diff(a[s])),
            )
        });
        let increases = ranking.partition_point(|&s| b[s] > a[s]);
        let decreases = ranking[increases..]
            .iter()
            .take_while(|&&s| b[s] < a[s])
            .count();
        if increases > 3 && decreases > 0 {
            ranking[3..increases + decreases.min(2)].rotate_right(decreases.min(2));
        }
    }
    ranking.retain(|&s| s == station || a[s] > 0 || b[s] > 0);
    let rows = if fixed {
        7
    } else if *original {
        6
    } else {
        5
    };
    ranking.retain(|&s| s != station);
    ranking.insert(0, station);
    let mut peaks = Vec::new();
    for (i, row) in plan.cells.iter().enumerate() {
        let st = peak(plan, i);
        if i != unit && row[st] > 0 {
            peaks.push((i, st, row[st]));
        }
    }
    peaks.sort_by_key(|p| Reverse(p.2));
    let side_title = if fixed {
        format!("Bantuan untuk unit {}", unit + 1)
    } else if *original {
        "Beban pada urutan awal".into()
    } else {
        format!("Beban berpindah · Unit {}", unit + 1)
    };
    let caption = if !*original && initial.order[unit] != alt.order[unit] {
        format!(
            "Model {} diganti {}",
            letter(initial.order[unit]),
            letter(alt.order[unit])
        )
    } else {
        format!("Unit {} · Model {}", unit + 1, letter(plan.order[unit]))
    };
    let title = if fixed {
        "Periksa titik bantuan urutan tetap"
    } else if *original {
        "Peta pembanding urutan awal"
    } else {
        "Tinjau usulan urutan"
    };
    let summary = if fixed {
        format!("Urutan dikunci ({n} unit)")
    } else if *original {
        format!("{emphasis} stasiun ≥ 50 di unit {}", unit + 1)
    } else if delta.abs() < 0.005 {
        "Bantuan tetap".into()
    } else {
        format!(
            "{} {} bantuan",
            if delta > 0. { "Turun" } else { "Naik" },
            num(delta.abs())
        )
    };
    html! {<div class="review enter">
        <section class="panel review-summary title-row">
            <h1>{title}</h1>
            if !*original {<div class="review-tags"><span class="chip">{format!("{n} unit")}</span><span class="chip ok">{format!("{labels} model tetap")}</span><span class="chip indigo">{format!("{moved} posisi berubah")}</span></div>}
            {help("Makna bantuan","Satu bantuan berarti petugas mengambil alih satu tugas pada satu stasiun. Nilai di atas peta adalah rata-rata per jadwal dalam 100 skenario. Bukan durasi lini berhenti.")}
            <div class="metrics" aria-live="polite"><div><b class={(*original && !fixed).then_some("red")}>{num(initial.mean())}</b><small>{if fixed {"Rerata bantuan"}else if *original {"Awal aktif"}else{"Awal"}}</small></div>
                if !fixed {<div><b class={(!*original).then_some("blue")}>{num(alt.mean())}</b><small>{"Usulan"}</small></div>}
                <span class={classes!("chip",if fixed || delta.abs()<0.005 {""}else if *original || delta<0. {"danger"}else{"ok"})}>{summary}</span>
            </div>
        </section>
        <section class="panel map-card">
            <div class="title-row map-title"><h2>{"Peta bantuan per stasiun dan posisi unit"}</h2>
                {help("Cara baca peta","Klik unit atau kotak untuk melihat frekuensi bantuan dari 100 skenario. Pakai tombol panah saat peta aktif. Posisi menunjukkan urutan masuk, bukan waktu fisik. Kotak kosong berarti nol.")}
                if fixed {<span class="chip push">{"Urutan dikunci"}</span>}else{<div class="segmented" data-before={original.to_string()}>{segment(false)}{segment(true)}</div>}
            </div>
            <div class="legend">{for ["0","1 sampai 19","20 sampai 49","50 sampai 74","75 sampai 100"].into_iter().zip([0,1,20,50,75]).map(|(text,f)|html!{<span><i class={band(f)}/>{text}</span>})}
               if !fixed {<span><i class="up"/>{"Tepi tebal = naik"}</span>}
            </div>
            if n>WINDOW { <div class="pages"><button disabled={first==0} onclick={choose(first.saturating_sub(WINDOW),station)}>{"Sebelumnya"}</button><span>{format!("{}–{last} dari {n}",first+1)}</span><button disabled={last==n} onclick={choose(last.min(n-1),station)}>{"Berikutnya"}</button></div> }
            <div class="matrix-scroll" role="group" tabindex="0" aria-label="Peta frekuensi bantuan, navigasi dengan tombol panah" onkeydown={nav}>
                <div class={classes!("matrix",fixed.then_some("fixed"))} style={format!("--cols:{};--selected:{}",last-first,unit-first)}>
                    <div class="marker"/>
                    <div class="column labels"><span>{"Posisi unit"}</span><b class={(!*original).then_some("blue")}>{if fixed {"Urutan tetap"}else if *original {"Urutan awal"}else{"Usulan"}}</b>
                        if !fixed {<span>{if *original {"Usulan"}else{"Awal"}}</span>}
                        {for (0..STATIONS).map(|s|html!{<span class={classes!((s==station || plan.cells[unit][s]>=50).then_some("strong"))}>{format!("Stasiun {}",s+1)}</span>})}
                    </div>
                    {for (first..last).map(|i|{
                        let model=letter(plan.order[i]);
                        let comparison=letter(if *original {alt.order[i]}else{initial.order[i]});
                        html!{<div key={i} class={classes!("column",(i==unit).then_some("chosen"))}>
                            <button tabindex="-1" class={classes!("unit-head",(model!=comparison).then_some("changed"))} onclick={choose(i,peak(plan,i))} aria-label={format!("Unit {} model {model}",i+1)}>
                                <span>{i+1}</span><b>{model}</b>if !fixed {<small>{comparison}</small>}
                            </button>
                            {for plan.cells[i].iter().enumerate().map(|(s,&f)|{
                                let up=alt.cells[i][s]>initial.cells[i][s];
                                let focus=unit==i && s==station;
                                let hint=format!("Unit {}, model {model}, stasiun {}, {f} dari 100{}",i+1,s+1, if up {", naik pada usulan"}else{""});
                                html!{<button tabindex="-1" id={focus.then_some("map-active")} class={classes!("cell",band(f),up.then_some("up"))} title={hint.clone()} aria-label={hint} aria-pressed={focus.to_string()} onclick={choose(i,s)}>{if f==0 {String::new()}else{f.to_string()}}</button>}
                            })}
                        </div>}
                    })}
                </div>
            </div>
        </section>
        <div class="map-side">
            <section class="panel compare">
                <div class="title-row"><h2>{side_title}</h2><span class="chip indigo push">{caption}</span></div>
                <div class="zone-visual" aria-live="polite">{scene("zone",format!("Animasi 3D Stasiun {}",station+1),format!("{selected}/100"),unit+1,station+1,selected)}</div>
                <div class="changes" aria-label="Frekuensi per 100 skenario">
                    {for ranking.into_iter().take(rows).map(|s|{
                        let x=a[s];let y=b[s];
                        let label=change(x,y);
                        let detail=if fixed {format!("{x}/100")}else{format!("{x} ke {y}")};
                        html!{<button class={classes!("compare-row",(s==station).then_some("highlight"))} aria-pressed={(s==station).to_string()} onclick={choose(unit,s)}>
                            <span><b>{format!("Stasiun {}",s+1)}</b>if !fixed {<small>{&detail}</small>}</span>
                            <span class="pair-bars" aria-hidden="true">
                                if !fixed {<span><i style={format!("width:{x}%")}/></span>}
                                <span><i class={if fixed {band(x)}else if y<x {"down"}else if y==x {"unchanged"}else{"top"}} style={format!("width:{}%",if fixed {x}else{y})}/></span>
                            </span>
                            if fixed {<b>{detail}</b>}else{<span class={classes!("chip",if y>x {"danger"}else if y<x {"ok"}else{""})}>{label}</span>}
                        </button>}
                    })}
                </div>
                if !peaks.is_empty() {<div class="hotspots" aria-label="Unit lain dengan bantuan terbanyak">{for peaks.iter().take(4).map(|&(i,s,f)|html!{
                    <button onclick={choose(i,s)}><span>{format!("Unit {}",i+1)}</span><b>{format!("St. {} · {f}",s+1)}</b><i class={band(f)} style={format!("width:{f}%")}/></button>
                })}</div>}
            </section>
            <section class="panel decision">
                <div class="title-row"><h2>{if fixed {"Lanjut tanpa ubah urutan"}else{"Keputusan sebelum sif"}}</h2>
                {help("Batasan","Periksa ketersediaan material, komitmen urutan dan tenggat secara manual. Centang yang sudah diperiksa. Hasil tetap berupa draf lokal, tanpa perintah ke lini.")}</div>
                <div class="checks">{for ["Cek material","Cek komitmen","Cek tenggat"].into_iter().enumerate().map(|(i,label)|{
                    let cb=props.on_check.clone();
                    html!{<label><input type="checkbox" checked={props.checked[i]} onchange={Callback::from(move |_|cb.emit(i))}/>{label}</label>}
                })}</div>
                if fixed {
                    <button class="btn primary" onclick={props.on_choose.reform(|_|false)}>{"Buat lembar pengarahan (urutan tetap)"}</button><button class="btn" onclick={props.on_back.clone()}>{"Kembali ke persiapan"}</button>
                }else{
                    <button class="btn primary" onclick={props.on_choose.reform(|_|true)}>{"Pakai usulan ke lembar pengarahan"}</button><button class="btn" onclick={props.on_choose.reform(|_|false)}>{"Pertahankan urutan awal"}</button>
                }
            </section>
        </div>
    </div>}
}
