"""Render planner output as a single static HTML page and a Markdown summary."""
import html

LABEL = {  # status -> (Indonesian badge text, css class)
    "NEW_TYPE": ("TIPE BARU", "red"), "TYPE_CHANGE": ("UBAH TIPE", "red"),
    "NEW_APPROVAL": ("APPROVAL BARU", "red"), "NEW_TESTS": ("UJI TAMBAHAN", "red"),
    "VARIANT": ("VARIAN", "amber"), "EXPERT_REVIEW": ("TINJAU AHLI", "violet"),
    "UNKNOWN": ("DATA KURANG", "grey"), "SAME": ("SAMA", "green"),
    "NO_CHANGE_FOUND": ("TAK BERUBAH", "green"), "NOT_APPLICABLE": ("TIDAK BERLAKU", "na"),
}
ITEM = {"DIFF": ("beda", "red"), "SUPPORT_DIFF": ("beda (varian)", "amber"), "SAME": ("sama", "green"),
        "UNKNOWN": ("tak ada data", "grey"), "NA": ("n/a", "na"), "REQUIRED": ("wajib", "red"),
        "DATA_NEEDED": ("perlu data", "grey"), "CHECK_CONDITION": ("cek syarat", "violet"),
        "EXPERT_REVIEW": ("tinjau ahli", "violet")}

CSS = """
:root{--ink:#1d2330;--mute:#5b6475;--line:#dfe3ea;--bg:#ffffff;--soft:#f6f7f9}
*{box-sizing:border-box}body{font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg);margin:0}
main{max-width:1180px;margin:0 auto;padding:28px 24px 60px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 6px}h3{font-size:15px;margin:18px 0 6px}
p.lead{color:var(--mute);margin:0 0 14px;max-width:900px}
.note{background:var(--soft);border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin:12px 0;color:var(--mute)}
table{border-collapse:collapse;width:100%;margin:8px 0 4px}th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{font-weight:600;color:var(--mute);font-size:12px;text-transform:uppercase;letter-spacing:.03em}
.matrix td,.matrix th{text-align:center}.matrix td:first-child,.matrix th:first-child{text-align:left;min-width:290px}
.b{display:inline-block;border-radius:5px;padding:1px 7px;font-size:11.5px;font-weight:650;letter-spacing:.02em;white-space:nowrap}
.red{background:#fde8e7;color:#a8231a}.amber{background:#fdf1dc;color:#8a5300}.violet{background:#efe9fd;color:#5b34b5}
.grey{background:#eef0f3;color:#4c5565}.green{background:#e3f4ea;color:#1f6b3a}.na{background:#f6f7f9;color:#9aa2b1}
.hyp{background:#fff4d6;color:#7a5200;border-radius:5px;padding:1px 6px;font-size:11px;font-weight:700}
blockquote{margin:4px 0 4px 0;padding:4px 10px;border-left:3px solid var(--line);color:#3b4352;font-size:13px}
details{border:1px solid var(--line);border-radius:8px;padding:6px 12px;margin:8px 0}summary{cursor:pointer;font-weight:600}
code{font-size:12.5px;background:var(--soft);padding:0 4px;border-radius:4px}.small{font-size:12px;color:var(--mute)}
.summary{background:#f3f7ff;border:1px solid #d9e4fb;border-radius:8px;padding:8px 16px;margin:10px 0}.summary ul{margin:4px 0;padding-left:18px}
.dq{background:#fff8ec;border:1px solid #f1dfbd;border-radius:8px;padding:8px 14px;margin:10px 0;font-size:12.5px}
"""

# Short Indonesian names for the criteria, taken from the wording of the quoted clauses.
CRIT_NAME = {
    "52.7.a": "rangka landasan", "52.7.b.1": "tipe/model motor", "52.7.b.2": "konstruksi dasar motor",
    "52.7.b.3": "jenis bahan bakar/sumber daya penggerak", "52.7.b.4": "volume silinder",
    "52.7.b.4-EV": "kapasitas motor listrik", "52.7.b.5": "jumlah dan susunan silinder",
    "52.7.b.6": "daya motor maksimum", "52.7.b.7": "momen puntir (torsi) motor", "52.7.b.8": "letak motor",
    "52.7.b.9": "kapasitas baterai", "52.7.c.1": "jenis pengoperasian transmisi", "52.7.c.2": "jenis penerus daya",
    "52.7.d": "sistem suspensi", "52.7.e.1": "jenis rem", "52.7.e.2": "pengendalian rem",
    "52.7.e.3": "pengoperasian rem parkir", "52.7.e.4": "peralatan bantu rem", "52.7.e.5": "cara kerja sistem rem",
    "52.7.f": "jarak sumbu", "52.7.g": "lebar jejak", "52.7.h": "berat kendaraan", "52.7.i.1": "konfigurasi sumbu",
    "52.7.i.2-3": "konfigurasi dan letak roda penggerak", "52.7.i.4": "jumlah sumbu kemudi",
    "52.7.i.5": "diameter ban", "52.7.i.6": "kapasitas sumbu", "52.7.i.7": "roda tetap/tidak tetap",
    "52.7.j": "JBB dan JBKB", "55.3.a": "jumlah kecepatan transmisi", "55.3.b": "stabilizer",
    "55.3.d": "desain lampu utama", "55.3.e": "tipe speedometer", "55.3.f-h": "penghapus kaca, pintu dan tempat duduk",
    "55.3.j": "klakson", "55.3.k": "perbandingan gigi akhir",
}
FIELD_NAME = {
    "frame_type": "jenis rangka", "engine_position": "letak motor", "power_transfer": "penerus daya",
    "brake_control": "pengendalian rem", "brake_auxiliary": "peralatan bantu rem", "brake_axles": "kerja rem per sumbu",
    "axle_config": "konfigurasi sumbu", "steering_axles": "sumbu kemudi", "axle_capacity_kg": "kapasitas sumbu",
    "curb_mass_kg": "berat kosong", "gvw_kg": "JBB/JBKB", "battery_capacity_kwh": "kapasitas baterai",
    "battery_electrolyte": "jenis elektrolit baterai", "reess_location": "letak baterai traksi",
    "hv_installation": "instalasi tegangan tinggi", "electrical_architecture": "arsitektur kelistrikan",
    "engine_compartment": "tata letak ruang mesin", "body_material": "material bodi", "silencer": "peredam suara",
    "final_drive_ratio": "gigi akhir", "max_design_speed_kmh": "kecepatan maksimum rancangan",
    "headlamp_design": "desain lampu utama", "speedometer_type": "speedometer", "wiper_layout": "penghapus kaca",
    "door_layout": "pintu", "seat_layout": "tempat duduk", "horn": "klakson", "tyre_load_index": "indeks beban ban",
    "rear_wheel_steering": "roda belakang tetap/tidak tetap", "engine_torque_nm": "torsi mesin",
    "mass_distribution": "distribusi massa", "optional_fittings": "perlengkapan opsional", "gear_count": "jumlah percepatan",
    "stabilizer": "stabilizer", "engine_model": "kode mesin", "system_power_ps": "daya sistem hybrid",
    "steering_side": "posisi kemudi", "battery_voltage_class": "kelas tegangan baterai",
    "drive": "roda penggerak", "transmission_operation": "pengoperasian transmisi",
    "suspension_front": "suspensi depan", "suspension_rear": "suspensi belakang",
    "tyre_size": "ukuran ban", "tyre_diameter_mm": "diameter ban", "motor_power_ps": "daya motor listrik",
    "motor_torque_nm": "torsi motor listrik", "engine_power_ps": "daya mesin", "engine_power_rpm": "putaran daya maksimum",
    "displacement_cc": "volume silinder", "engine_construction": "konstruksi mesin", "powertrain": "sumber tenaga",
    "brake_type": "jenis rem", "parking_brake_operation": "rem parkir", "wheelbase_mm": "jarak sumbu",
    "tread_front_mm": "lebar jejak depan", "tread_rear_mm": "lebar jejak belakang", "length_mm": "panjang",
    "width_mm": "lebar", "height_mm": "tinggi", "category": "kategori kendaraan",
    "airbag_config": "konfigurasi airbag",
}


def name_of(table, key):
    """Indonesian label for a criterion or field id; the id itself when no label exists."""
    return str(table.get(key) or key)


def pct(x):
    """-12.64 -> '-12,6%' (Indonesian decimal comma)."""
    return f"{x:+.1f}".replace(".", ",").replace("-", "\u2212") + "%"


def plain_summary(p):
    """Plain-language lines for a reader who is not a homologation engineer."""
    out = []
    by = {r["id"]: r for r in p["results"]}
    r = by.get("ID-PM33")
    if r:
        diffs = []
        for it in r["items"]:
            if it["status"] != "DIFF":
                continue
            dev = [f["deviation_pct"] for f in it["fields"] if "deviation_pct" in f]
            diffs.append(name_of(CRIT_NAME, it["id"]) + (f" ({pct(dev[0])})" if dev else ""))
        if r["status"] == "NEW_TYPE":
            out.append("Indonesia (PM 33/2018): <b>tipe baru</b>, wajib uji tipe baru (Pasal 54 ayat (2)). "
                       f"Butir utama yang berbeda: {html.escape(', '.join(diffs))}.")
        elif r["status"] == "VARIANT":
            out.append("Indonesia (PM 33/2018): hanya spesifikasi pendukung yang berbeda, jadi cukup "
                       "<b>pemeriksaan varian</b> (Pasal 55 ayat (4)).")
        elif r["status"] == "UNKNOWN":
            n = sum(1 for it in r["items"] if it["class"] == "main" and it["status"] == "UNKNOWN")
            sup = [name_of(CRIT_NAME, i) for i in r.get("support_diffs", [])]
            out.append(f"Indonesia (PM 33/2018): tidak ditemukan beda pada butir utama, tetapi {n} butir utama belum "
                       "ada datanya, jadi \u201csama tipe\u201d <b>belum bisa dipastikan</b>."
                       + (f" Beda tingkat varian: {html.escape(', '.join(sup))}." if sup else ""))
        elif r["status"] == "EXPERT_REVIEW":
            out.append("Indonesia (PM 33/2018): ada beda yang tidak diatur butir mana pun untuk M1: <b>tinjau ahli</b>.")
        else:
            out.append("Indonesia (PM 33/2018): tidak ada beda pada butir yang dimuat.")
    r = by.get("ID-PM44")
    if r and r["status"] != "NOT_APPLICABLE":
        if r["status"] == "NEW_TESTS":
            kinds = [("REQUIRED", "wajib"), ("DATA_NEEDED", "bergantung data yang belum ada"),
                     ("CHECK_CONDITION", "perlu cek syarat"), ("EXPERT_REVIEW", "perlu tinjau ahli")]
            parts = []
            for k, w in kinds:
                names = [t["name"].lower() for t in r["tests"] if t["result"] == k]
                if names:
                    parts.append(f"{len(names)} {w} ({', '.join(names)})")
            out.append("Uji tambahan hybrid/listrik (PM 44/2020): " + html.escape("; ".join(parts)) + ".")
        else:
            out.append("Uji tambahan hybrid/listrik (PM 44/2020): penggerak listrik tidak berbeda pada data yang ada; "
                       "<b>tinjau ahli</b> apakah hasil uji lama bisa dipakai.")
    groups = {}
    for res in p["results"]:
        if res.get("doc"):  # UN Regulation results carry their document symbol
            groups.setdefault(res["status"], []).append(res["id"].replace("R13H", "R13-H"))
    words = [("NEW_APPROVAL", "approval baru"), ("TYPE_CHANGE", "ubah tipe"), ("EXPERT_REVIEW", "tinjau ahli"),
             ("UNKNOWN", "data kurang"), ("NO_CHANGE_FOUND", "tidak berubah")]
    parts = [f"{w}: {', '.join(groups[k])}" for k, w in words if groups.get(k)]
    if parts:
        out.append("Ekspor (UN Regulation): " + html.escape("; ".join(parts)) + ".")
    if p["data_requests"]:
        shown = [name_of(FIELD_NAME, x) for x in p["data_requests"][:6]]
        out.append(f"Masih perlu <b>{len(p['data_requests'])} data</b> sebelum kesimpulan final, misalnya "
                   f"{html.escape(', '.join(shown))}.")
    if p["coverage_gaps"]:
        out.append("Ada perbedaan yang tidak diatur klausul mana pun yang dimuat: "
                   + html.escape(", ".join(name_of(FIELD_NAME, g["field"]) for g in p["coverage_gaps"]))
                   + ". Alat menandainya, bukan menebak.")
    um = p.get("unmapped")
    if um:
        vals = [x for x in um if x["kind"] == "value"]
        if vals:
            names = ", ".join(x["title"].split(" / ")[-1] for x in vals[:4])
            out.append(f"{len(vals)} perbedaan lain di data mentah belum dibaca aturan mana pun (misalnya "
                       f"{html.escape(names)}). Alat menampilkannya agar engineer menilai; statusnya tidak berubah.")
    n_dq = len(p["ref"].get("data_quality", [])) + len(p["cand"].get("data_quality", []))
    if n_dq:
        out.append(f"Catatan data sumber: {n_dq} nilai di catatan spesifikasi publik tampak salah tempat atau "
                   "bertentangan. Nilai itu tidak dipakai (rincian di bawah).")
    return out


def badge(status, table=LABEL):
    text, cls = table.get(status, (status, "grey"))
    return f'<span class="b {cls}">{html.escape(text)}</span>'


def fmt(v):
    if isinstance(v, dict):
        return ", ".join(f"{k}={x}" for k, x in v.items())
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return "-" if v is None else str(v)


def e(x):
    return html.escape(fmt(x))


def render_item(it):
    rows = "".join(
        f"<tr><td><code>{e(p['field'])}</code></td><td>{e(p['ref'])}</td><td>{e(p['cand'])}</td>"
        f"<td>{badge(p.get('status', ''), ITEM) if p.get('status') else ''}"
        f"{' ' + e(p['deviation_pct']) + '% (tol ' + e(p['tolerance']) + ')' if 'deviation_pct' in p else ''}</td></tr>"
        for p in it["fields"])
    note = f"<div class='small'>{html.escape(it['note'])}</div>" if it.get("note") else ""
    rnote = f"<div class='small'>Catatan aturan: {html.escape(it['rule_note'])}</div>" if it.get("rule_note") else ""
    return (f"<tr><td>{badge(it['status'], ITEM)}</td><td><b>{e(it['id'])}</b> <span class='small'>{e(it.get('clause') or '')}"
            f" [{e(it['class'])}]</span><blockquote>{html.escape(it.get('quote') or '')}</blockquote>{note}{rnote}"
            f"<table><tr><th>field</th><th>ref</th><th>kandidat</th><th>hasil</th></tr>{rows}</table></td></tr>")


def render_result(r):
    head = f"<h3>{badge(r['status'])} {html.escape(r['title'])}</h3><p>{html.escape(r['summary'])}</p>"
    body = ""
    if r.get("doc"):
        body += f"<p class='small'>Dokumen: {e(r['doc'])} | sumber {e(r.get('source'))} | definisi {e(r.get('definition_clause'))}</p>"
    if r.get("note"):
        body += f"<p class='small'>Catatan cakupan: {html.escape(r['note'])}</p>"
    if r.get("consequence"):
        c = r["consequence"]
        body += f"<p class='small'>Konsekuensi hukum ({e(c['clause'])}, {e(c['source'])}):</p><blockquote>{html.escape(c['quote'])}</blockquote>"
    if r.get("extension"):
        x = r["extension"]
        body += f"<p class='small'>Klausul modifikasi/perluasan ({e(x['clause'])}):</p><blockquote>{html.escape(x['quote'])}</blockquote>"
    if r.get("scope_quotes"):
        body += "".join(f"<p class='small'>Dasar cakupan ({e(q['clause'])}, {e(q['source'])}):</p><blockquote>{html.escape(q['quote'])}</blockquote>"
                        for q in r["scope_quotes"])
    if r.get("tests"):
        body += "<table><tr><th>hasil</th><th>uji tambahan</th><th>dasar</th></tr>" + "".join(
            f"<tr><td>{badge(t['result'], ITEM)}</td><td><b>{e(t['name'])}</b><div class='small'>{e(t['evidence_note'])}</div></td>"
            f"<td><span class='small'>{e(t['clause'])}</span><blockquote>{html.escape(t['quote'])}</blockquote></td></tr>"
            for t in r["tests"]) + "</table>"
    if r.get("unclassified"):
        body += (f"<p class='small'>Perbedaan yang tidak diklasifikasikan untuk M1 ({e(r['unclassified_clause'])}): "
                 f"{', '.join(e(p['field']) + ' ' + e(p['ref']) + '&rarr;' + e(p['cand']) for p in r['unclassified'])}</p>"
                 f"<blockquote>{html.escape(r['unclassified_quote'])}</blockquote>")
    items = r.get("items", [])
    order = {"DIFF": 0, "SUPPORT_DIFF": 1, "UNKNOWN": 2, "SAME": 3, "NA": 4}
    items = sorted(items, key=lambda i: order.get(i["status"], 9))
    if items:
        body += (f"<details><summary>Rincian {len(items)} kriteria</summary><table>"
                 + "".join(render_item(i) for i in items) + "</table></details>")
    return head + body


def scenario_title(p):
    sc = p["scenario"]
    hyp = p["ref"]["hypothetical"] or p["cand"]["hypothetical"]
    return (f"{e(sc['id'])} &middot; {e(sc['title'])}" + (" <span class='hyp'>HIPOTETIS</span>" if hyp else ""))


def render_html(plans, meta):
    cols = [r["id"] for r in plans[0]["results"]]
    names = {r["id"]: r["title"] for r in plans[0]["results"]}
    matrix = "<table class='matrix'><tr><th>Skenario</th>" + "".join(
        f"<th title='{html.escape(names[c])}'>{html.escape(c)}</th>" for c in cols) + "</tr>"
    for p in plans:
        by = {r["id"]: r["status"] for r in p["results"]}
        hyp = " <span class='hyp'>HIPOTETIS</span>" if (p["ref"]["hypothetical"] or p["cand"]["hypothetical"]) else ""
        matrix += f"<tr><td><b>{e(p['scenario']['id'])}</b> {e(p['scenario'].get('short') or p['scenario']['title'])}{hyp}</td>" + "".join(f"<td>{badge(by[c])}</td>" for c in cols) + "</tr>"
    matrix += "</table>"
    pages = meta.get("pages") or {}
    total_pages = sum(v for v in pages.values() if isinstance(v, int))
    legend = " ".join(badge(k) for k in LABEL)
    sections = ""
    for p in plans:
        sc = p["scenario"]
        diffs = "".join(f"<tr><td><code>{e(d['field'])}</code></td><td>{e(d['ref'])}</td><td>{e(d['cand'])}</td></tr>"
                        for d in p["differences"]) or "<tr><td colspan=3>tidak ada</td></tr>"
        gaps = ", ".join(f"<code>{e(g['field'])}</code>" for g in p["coverage_gaps"]) or "tidak ada"
        reqs = ", ".join(f"<code>{e(x)}</code>" for x in p["data_requests"]) or "tidak ada"
        summary = "".join(f"<li>{x}</li>" for x in plain_summary(p))
        dq = "".join(f"<li><b>{e(v['title'])}</b>: {html.escape(n)}</li>"
                     for v in (p["ref"], p["cand"]) for n in v.get("data_quality", []))
        um = p.get("unmapped")
        if um is None:
            um_html = "<p class='small'><b>Perbedaan data mentah</b>: tidak dihitung untuk spesifikasi hipotetis.</p>"
        else:
            rows_um = "".join(f"<tr><td>{e(x['group'])}</td><td>{e(x['title'])}</td><td>{e(x['ref'])}</td>"
                              f"<td>{e(x['cand'])}</td><td>{'nilai beda' if x['kind'] == 'value' else 'hanya di satu catatan'}</td></tr>"
                              for x in um) or "<tr><td colspan=5>tidak ada</td></tr>"
            um_html = (f"<details><summary>{len(um)} perbedaan data mentah yang belum dibaca aturan mana pun</summary>"
                       f"<table><tr><th>kelompok</th><th>item</th><th>ref</th><th>kandidat</th><th>jenis</th></tr>{rows_um}</table></details>")
        dq_html = (f"<div class='dq'><b>Catatan kualitas data sumber</b> (ditandai, tidak dipakai, "
                   f"perlu dikonfirmasi engineer)<ul>{dq}</ul></div>") if dq else ""
        sections += (f"<h2 id='{e(sc['id'])}'>{scenario_title(p)}</h2><p class='lead'>{e(sc['purpose'])}</p>"
                     f"<p class='small'>Referensi: {e(p['ref']['title'])} &nbsp;&rarr;&nbsp; Kandidat: {e(p['cand']['title'])}</p>"
                     f"<div class='summary'><b>Ringkasan</b><ul>{summary}</ul></div>{dq_html}"
                     f"<details><summary>{len(p['differences'])} field berbeda (data publik)</summary><table><tr><th>field</th><th>ref</th><th>kandidat</th></tr>{diffs}</table></details>{um_html}"
                     f"<p class='small'><b>Celah cakupan</b> (beda, tapi tidak ada klausul termuat): {gaps}</p>"
                     f"<p class='small'><b>Permintaan data</b> (menghambat kesimpulan): {reqs}</p>"
                     + "".join(render_result(r) for r in p["results"]))
    return f"""<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HomoloGuard Planner - peta dampak perubahan (prototipe)</title><style>{CSS}</style></head><body><main>
<h1>HomoloGuard Planner &mdash; peta dampak perubahan varian (prototipe)</h1>
<p class="lead">Untuk setiap pasangan kendaraan (referensi yang sudah punya persetujuan &rarr; kandidat varian), mesin deterministik membandingkan spesifikasi dengan kriteria tipe di regulasi dan menunjuk pasal yang memicu uji baru. Tidak ada model AI yang mengambil keputusan di halaman ini.</p>
<div class="note">Data kendaraan: catatan spesifikasi resmi publik Toyota-Astra (sumber TOY12&ndash;TOY17; diakses 18 Des 2026). Aturan: kutipan kata per kata dari PM 33/2018 jo. PM 30/2020 jo. PM 23/2021, PM 44/2020 jo. PM 86/2020, dan 7 UN Regulation (dokumen UN ODS). Skenario berlabel HIPOTETIS bukan produk Toyota. Ini alat bantu perencanaan untuk engineer homologasi, bukan pendapat hukum.</div>
<p class="small">{meta['n_scenarios']} skenario &middot; {meta['n_criteria']} kriteria/uji termuat &middot; {total_pages} halaman PDF regulasi yang dikutip &middot; waktu proses {meta['runtime_s']} s &middot; dibuat {e(meta['generated'])}</p>
<p class="small">Legenda: {legend}</p>
{matrix}
{sections}
</main></body></html>"""


def render_md(plans, meta):
    cols = [r["id"] for r in plans[0]["results"]]
    lines = ["| Scenario | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for p in plans:
        by = {r["id"]: r["status"] for r in p["results"]}
        hyp = " (HYPOTHETICAL)" if (p["ref"]["hypothetical"] or p["cand"]["hypothetical"]) else ""
        lines.append(f"| {p['scenario']['id']} {p['scenario']['title']}{hyp} | " + " | ".join(by[c] for c in cols) + " |")
    pages = meta.get("pages") or {}
    lines += ["", f"Criteria/tests loaded: {meta['n_criteria']}. Regulation PDF pages quoted: "
              f"{sum(v for v in pages.values() if isinstance(v, int))} ({pages}). Runtime: {meta['runtime_s']} s.", ""]
    for p in plans:
        lines.append(f"- {p['scenario']['id']}: {len(p['differences'])} differing fields; coverage gaps: "
                     f"{[g['field'] for g in p['coverage_gaps']] or 'none'}; data requests: {len(p['data_requests'])}; "
                     f"source data-quality flags: {len(p['ref'].get('data_quality', [])) + len(p['cand'].get('data_quality', []))}; "
                     f"unmapped raw differences: {'n/a' if p.get('unmapped') is None else len(p['unmapped'])}")
    lines += ["", "## Ringkasan per skenario (bahasa awam)", ""]
    for p in plans:
        lines.append(f"### {p['scenario']['id']} {p['scenario'].get('short') or p['scenario']['title']}")
        lines += [f"- {html.unescape(x.replace('<b>', '**').replace('</b>', '**'))}" for x in plain_summary(p)]
        lines.append("")
    return "\n".join(lines) + "\n"
