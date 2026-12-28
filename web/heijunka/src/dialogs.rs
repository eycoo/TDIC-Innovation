use super::*;
use engine::{CYCLE, LIMIT, STATIONS, counts, letter};

impl Planner {
    pub(super) fn dialog(&self, ctx: &Context<Self>) -> Html {
        let Some(which) = self.overlay else {
            return Html::default();
        };
        let link = ctx.link();
        let close = link.callback(|_| Msg::Close);
        let export = link.callback(|_| Msg::Export);
        let (title, body, actions) = match which {
            Overlay::Rule => (
                "Pengaturan aturan lini",
                html! {<>
                    <fieldset><legend class="sr">{"Aturan akhir sif"}</legend>{for [true,false].into_iter().map(|closed|{
                        let active=self.tentative==closed;
                        html!{<label class={classes!("block","rule",active.then_some("selected"))}>
                            <input type="radio" class="sr" name="rule" checked={active} onchange={link.callback(move |_|Msg::Rule(closed))}/>
                            <b>{if closed {"Wajib kembali ke awal stasiun"} else {"Selesai di posisi terakhir"}}</b>
                            if active {<span class="chip">{"Aktif"}</span>}
                            <p>{if closed {"Operator kembali ke batas awal stasiun setelah unit penutup selesai."} else {"Operator berhenti di posisi terakhir saat unit penutup selesai."}}</p>
                        </label>}
                    })}</fieldset>
                    <div class="rule-tags"><b>{format!("{STATIONS} stasiun")}</b><b>{format!("Siklus {CYCLE}")}</b><b>{format!("Batas {LIMIT}")}</b></div>
                    if self.page!=Page::Prepare && self.closed!=self.tentative {<p class="amber" role="status">{"Mengubah aturan akan menghapus hasil dan mengembalikan daftar ke persiapan."}</p>}
                </>},
                html! {<button class="btn primary" onclick={link.callback(|_|Msg::Apply)}>{"Simpan aturan"}</button>},
            ),
            Overlay::Info => (
                "Penjelasan peta, bantuan, dan batasan",
                html! {<>
                    <div class="info-scene">{scene("zone","Ilustrasi 3D Bantuan".into(),format!("Batas {LIMIT}"),1,1,0)}</div>
                    <article class="block"><b>{"Makna satu bantuan"}</b><p>{"Petugas mengambil alih satu tugas di satu stasiun. Batas kerja 150, atau 90 pada unit penutup bila wajib kembali. Angka ini bukan durasi lini berhenti atau jumlah orang."}</p></article>
                    <article class="block"><b>{"Posisi unit dan siklus"}</b><p>{"Posisi adalah nomor urut masuk, bukan waktu fisik. Setiap unit melewati 15 stasiun dengan siklus 90 satuan waktu, bukan detik."}</p></article>
                    <article class="block limits"><b>{"Tinjauan manusia sebelum pengarahan"}</b><p>{"Periksa material, komitmen urutan, dan tenggat. Ini draf simulasi lokal dengan profil riset, bukan data atau instruksi pabrik."}</p></article>
                    <article class="block"><b>{"Acuan riset dan bukti"}</b><p><a href="https://doi.org/10.1007/s00291-021-00652-x" target="_blank" rel="noopener noreferrer">{"Brammer, Lutz, dan Neumann (2022)"}</a>{" menyediakan dasar model. Pada 720 pesanan uji, rata-rata bantuan turun 7,51% dibanding metode hibrida sebelumnya saat wajib kembali. Keunggulan itu hilang saat aturan tersebut dilepas."}</p></article>
                    <details><summary>{"Sumber profil dan cara hitung"}</summary><p>{"Setiap pasangan urutan memakai 100 skenario waktu kerja yang sama. Waktu mengikuti sebaran normal dengan simpangan baku 10, dibatasi antara 0 dan 150. Beban yang tersisa memengaruhi unit berikutnya di stasiun yang sama."}</p>
                       <p>{"Draf menandai frekuensi per 100 skenario. Rendah di bawah 10, ringan 10–19, perhatian 20–74, dan utama mulai 75. Ini panduan baca, bukan ambang keselamatan."}</p>
                       <p><a href="https://github.com/InformationSystemsFreiburg/stochastic_mms_dataset/tree/3561435eb646b1eaab0f6a18ba6a7c726be0b2e0" target="_blank" rel="noopener noreferrer">{"Profil Freiburg, instance306"}</a>{" · "}<a href="./evidence.json" target="_blank">{"Ringkasan uji"}</a>{" · "}<a href="./assets/NUMPY-LICENSE.txt" target="_blank">{"Lisensi NumPy"}</a></p>
                    </details>
                </>},
                Html::default(),
            ),
            Overlay::Format => (
                "Format berkas CSV lokal",
                html! {<>
                    <article class="block"><b>{"2 kolom wajib (posisi,model)"}</b><pre>{csv::EXAMPLE}</pre><p class="green">{"Berkas hanya diproses di peramban ini."}</p></article>
                    <article class="block repair"><b>{"Jika muncul baris ditolak"}</b><p>{"Gunakan huruf kapital A sampai J dan satu posisi unik per unit. Isi posisi berurutan mulai 1, maksimal 400 unit. Nomor baris data tidak menghitung judul kolom."}</p></article>
                </>},
                html! {<button class="btn primary" onclick={export}>{"Unduh contoh format CSV"}</button>},
            ),
            Overlay::Export => {
                let Some(plan) = self.chosen() else {
                    return Html::default();
                };
                let totals = counts(&plan.order);
                let mode = if self.proposed { "usulan" } else { "awal" };
                (
                    "Unduh CSV dan cetak draf lokal",
                    html! {<article class="block preview">
                        <b>{format!("Draf urutan {mode} ({} unit)",plan.order.len())}</b>
                        <p class="blue">{plan.order.iter().map(|&m| letter(m).to_string()).collect::<Vec<_>>().join(", ")}</p>
                        <div class="totals">{for totals.iter().enumerate().filter(|(_,n)|**n>0).map(|(i,n)|html!{<b class="green">{format!("{} {n}",letter(i as u8))}</b>})}</div>
                        <p class="amber">{"Draf lokal. Tidak dikirim ke pabrik."}</p>
                    </article>},
                    html! {<><button class="btn primary" onclick={export}>{"Unduh CSV lokal"}</button><button class="btn" onclick={link.callback(|_|Msg::Print)}>{"Cetak draf"}</button></>},
                )
            }
        };
        let backdrop = link.batch_callback(|e: MouseEvent| {
            e.target()
                .is_some_and(|t| t.is_instance_of::<HtmlDialogElement>())
                .then_some(Msg::Close)
        });
        html! {<dialog ref={self.modal.clone()} aria-labelledby="title-modal" oncancel={link.callback(|_|Msg::Close)} onclick={backdrop} class={if which==Overlay::Info {"info-modal"} else {""}}>
            <div class="modal-inner"><h2 id="title-modal">{title}</h2>{body}<div class="actions">{actions}<button class="btn" onclick={close}>{"Tutup"}</button></div></div>
        </dialog>}
    }
}
