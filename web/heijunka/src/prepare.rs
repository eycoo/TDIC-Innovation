use super::*;
use engine::{CYCLE, LIMIT, STATIONS, counts, letter};

impl Planner {
    pub(super) fn prepare(&self, ctx: &Context<Self>) -> Html {
        let link = ctx.link();
        let busy = self.busy.is_some();
        let select = link.callback(|_| Msg::SelectFile);
        let format = link.callback(|_| Msg::Show(Overlay::Format));
        let reset = link.callback(|_| Msg::Loaded(csv::parse(csv::EXAMPLE)));
        let order = match &self.input {
            Err(invalid) => return invalid_view(invalid, select, reset, format, busy),
            Ok(v) => v,
        };
        let total = counts(order);
        let types = total.iter().filter(|&&n| n > 0).count();
        let max = total.iter().max().copied().unwrap_or(1);
        let exercise = link.callback(|_| {
            Msg::Loaded(csv::parse(
                &csv::EXAMPLE.replace("4,C", "4,K").replace("11,B", "11,K"),
            ))
        });
        let name = link.callback(|e: InputEvent| {
            Msg::Name(e.target_unchecked_into::<HtmlInputElement>().value())
        });
        let rule = link.callback(|_| Msg::Show(Overlay::Rule));
        html! {
            <div class="setup enter">
                <section class="panel prep">
                    <div class="title-row"><h1>{"Daftar unit satu sif"}</h1>
                        {help("Tentang berkas","Daftar awal memakai berkas contoh. Impor mengganti seluruh urutan. Berkas hanya dibaca di peramban ini dan tidak disimpan setelah halaman ditutup.")}
                        <span class="chip ok push">{format!("{} unit valid ({types} model)",order.len())}</span>
                    </div>
                    <div class="imports">
                        <input type="text" aria-label="Nama rencana (opsional)" placeholder="Nama rencana" maxlength="70" value={self.name.clone()} oninput={name}/>
                        <button class="btn tinted" disabled={busy} onclick={select}>{"Impor CSV lokal"}</button>
                        <button class="btn" onclick={format}>{"Format CSV"}</button>
                        <button class="btn caution" disabled={busy} onclick={exercise}>{"Uji CSV bermasalah"}</button>
                    </div>
                    <section class="order-box">
                        <h3>{format!("Urutan dari berkas ({} unit)", order.len())}</h3>
                        <ol class="units" tabindex="0" aria-label="Urutan kendaraan">{for order.iter().enumerate().map(|(i,&model)|html!{
                            <li><span>{format!("#{}",i+1)}</span><b>{format!("Model {}",letter(model))}</b></li>
                        })}</ol>
                    </section>
                    <section class="mix"><h3>{"Jumlah tiap model"}</h3>
                        <div>{ for total.iter().enumerate().filter(|(_,n)|**n>0).map(|(m,n)|html!{
                            <div><b>{n}</b><span style={format!("height:{}%",52*n/max)}/><small><span>{"Model "}</span>{letter(m as u8)}</small></div>
                        }) }</div>
                    </section>
                    <div class="line-visual">{scene("line","Animasi 3D Alur Lini".into(),format!("{STATIONS} stasiun"),1,1,0)}</div>
                </section>
                <div class="setup-side">
                    <section class="panel profile">
                        <div class="title-row"><h2>{"Profil lini"}</h2>{help("Penjelasan","Setiap unit masuk berselang 90 satuan waktu, bukan detik. Batas kerja tiap stasiun adalah 150. Waktu kerja tiap model berbeda di setiap stasiun.")}</div>
                        <div class="block gauge">
                            <div><b class="blue">{format!("Siklus {CYCLE}")}</b><b class="red">{format!("Batas stasiun {LIMIT}")}</b></div>
                            <div class="bar-track" aria-hidden="true"><i style={format!("width:{}%",100*CYCLE as usize/LIMIT as usize)}/></div>
                            <div aria-hidden="true"><span>{"0"}</span><b class="blue">{CYCLE}</b><b class="red">{LIMIT}</b></div>
                        </div>
                        <div class="block"><div><b>{format!("{STATIONS} stasiun berurutan")}</b><strong class="blue">{if self.closed {"Wajib kembali"}else{"Selesai di posisi terakhir"}}</strong></div>
                            <div class="rail" aria-hidden="true">{for (0..STATIONS).map(|i| html!{<i style={format!("--i:{i}")}/>})}</div>
                        </div>
                        <div class="block"><b>{format!("10 model profil ({types} dipesan)")}</b><div class="models">{for total.iter().enumerate().map(|(m,n)|html!{
                            <span class={(*n>0).then_some("present")} title={format!("{n} unit")}>{letter(m as u8)}</span>
                        })}</div></div>
                        <button class="mini-rule" onclick={rule}>{"Aturan akhir"}<span class="chevron"/></button>
                    </section>
                    <section class="panel modes">
                        <div class="title-row"><h2>{"Pilih pemeriksaan sebelum sif"}</h2>{help("Bantuan","Susun usulan bila urutan masih boleh berubah. Pilih Periksa saja bila material atau komitmen pesanan sudah mengunci urutan kendaraan.")}</div>
                        {for [false,true].into_iter().map(|locked|html!{
                            <div class={classes!("block","mode",(!locked).then_some("free"))}>
                                <div><b>{if locked {"Urutan sudah tetap"} else {"Boleh disusun ulang"}}</b>
                                    <div class="mini-track" aria-hidden="true">
                                        {for order.iter().take(if locked {3}else{4}).map(|&m|html!{<span>{letter(m)}</span>})}
                                        if locked {<b>{"Kunci"}</b>} else if order.len()>1 {<i/>}
                                    </div>
                                </div>
                                <button class={classes!("btn",(!locked).then_some("primary"))} disabled={busy} onclick={link.callback(move |_|Msg::Compute(locked))}>{if locked {"Periksa saja"}else{"Susun usulan"}}</button>
                            </div>
                        })}
                    </section>
                </div>
            </div>
        }
    }
}

fn invalid_view(
    data: &csv::Invalid,
    select: Callback<MouseEvent>,
    reset: Callback<MouseEvent>,
    format: Callback<MouseEvent>,
    busy: bool,
) -> Html {
    let rejected = data.rows.iter().filter(|r| r.error.is_some());
    let unknown: std::collections::BTreeSet<_> = data
        .rows
        .iter()
        .filter(|r| r.unknown && !r.model.is_empty())
        .map(|r| r.model.as_str())
        .collect();
    let gate = unknown
        .first()
        .map_or_else(|| "Berkas ditahan".into(), |m| format!("Model {m} ditahan"));
    html! {<div class="setup validation enter">
        <section class="panel rejected">
            <div class="title-row"><h1 class="red" role="alert">{"Validasi berkas CSV gagal"}</h1>
               if !data.rows.is_empty(){<span class="chip danger">{&data.message}</span>}
               <button class="tip-btn push" onclick={format}><i>{"?"}</i>{"Cara perbaikan"}<span class="chevron"/></button>
            </div>
            <div class="gate-visual">{scene("gate","Animasi 3D Gerbang Validasi".into(),gate,1,1,0)}</div>
            if !data.rows.is_empty(){
                <h3>{"Status baris data"}</h3>
                <div class="records" tabindex="0">{for data.rows.iter().map(|r|html!{
                    <div class={classes!("record",r.error.is_some().then_some("bad"))}>
                        <span>{format!("Baris {}",r.number)}</span><b>{if r.model.is_empty(){"Tanpa kode".into()}else{format!("Model {}",r.model)}}</b>
                        if r.error.is_some(){<strong>{"Ditolak"}</strong>}else{<strong>{"Valid"}</strong>}
                    </div>
                })}</div>
            }else{<p role="alert" class="red">{&data.message}</p>}
            <div class="actions"><button class="btn primary" disabled={busy} onclick={reset}>{"Muat data contoh valid"}</button><button class="btn" disabled={busy} onclick={select}>{"Pilih berkas CSV lain"}</button></div>
        </section>
        <section class="panel invalid-side">
            <h2>{"Kecocokan kode model profil"}</h2>
            <div class="key"><span class="chip ok">{"Dikenali (A sampai J)"}</span>if !unknown.is_empty(){<span class="chip danger">{"Tidak terdaftar"}</span>}</div>
            <div class="codes">{for ('A'..='J').map(|m|html!{<b>{format!("Model {m}")}</b>})}{for unknown.iter().map(|m|html!{<b class="bad">{format!("{m} salah")}</b>})}</div>
            <div class="block issues"><h3 class="red">{"Proses ditunda"}</h3>
                if data.rows.is_empty(){<p>{"Pilih kembali berkas yang sudah diperbaiki."}</p>}
                {for rejected.map(|r|html!{<div><span class="chip danger">{format!("Baris {}",r.number)}</span><strong>{r.error.as_deref().unwrap_or_default()}</strong></div>})}
            </div>
            <button class="btn" disabled=true>{"Susun usulan (perbaiki CSV dulu)"}</button><button class="btn" disabled=true>{"Periksa saja (perbaiki CSV dulu)"}</button>
        </section>
    </div>}
}
