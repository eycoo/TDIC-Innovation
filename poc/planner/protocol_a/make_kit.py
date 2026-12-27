"""Build the Protocol A kit: side-by-side spec sheets and the worksheet to fill in.

usage (from poc/planner): python -I protocol_a/make_kit.py

Writes protocol_a/lembar_spek_<S>.md and protocol_a/lembar_kerja_protokol_a.xlsx.
The worksheet holds inputs only. compare.py computes every result, so nothing in
the workbook needs recalculating.
"""
import json
import os
import re
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from hp.report import CRIT_NAME  # noqa: E402

SCENARIOS = ["S7", "S8", "S9"]
OPTIONAL = {"S9"}

DOCS = {
    "REG02": "sources/REG02_pm33_2018_uji_tipe/bn547-2018.pdf",
    "REG19": "sources/REG19_pm30_2020_perubahan_pm33/bn517-2020.pdf",
    "REG03": "sources/REG03_pm23_2021_perubahan_kedua_pm33/bn646-2021.pdf",
    "REG15": "sources/REG15_pm44_2020_bn653/bn653-2020.pdf",
    "REG18": "sources/REG18_pm86_2020_perubahan_pm44/Permenhub_86_2020.pdf",
    "UNR100": "sources/UNR100_ods/E_ECE_TRANS_505_Rev.2_Add.99_Rev.3.pdf",
    "UNR094": "sources/UNR094_ods/E_ECE_TRANS_505_Rev.1_Add.93_Rev.4.pdf",
    "UNR051": "sources/UNR051_ods/E_ECE_TRANS_505_Rev.1_Add.50_Rev.3.pdf",
    "UNR083": "sources/UNR083_ods/E_ECE_TRANS_505_Rev.1_Add.82_Rev.5.pdf",
    "UNR101": "sources/UNR101_ods/E_ECE_TRANS_505_Rev.2_Add.100_Rev.3.pdf",
    "UNR010": "sources/UNR010_ods/E_ECE_TRANS_505_Add.9_Rev.6.pdf",
    "UNR013H": "sources/UNR013H_ods/E_ECE_TRANS_505_Rev.2_Add.12H_Rev.4.pdf",
}
REGS = [  # key, name shown to the analyst, documents
    ("ID-PM33", "PM 33/2018 jo. PM 30/2020 jo. PM 23/2021: tipe atau varian (uji tipe)", ["REG02", "REG19", "REG03"]),
    ("ID-PM44", "PM 44/2020 jo. PM 86/2020: uji tambahan kendaraan bermotor listrik", ["REG15", "REG18"]),
    ("R100", "UN R100: keselamatan powertrain listrik (definisi tipe para. 2.51)", ["UNR100"]),
    ("R94", "UN R94: perlindungan penghuni pada tabrakan depan (para. 2.6)", ["UNR094"]),
    ("R51", "UN R51: kebisingan kendaraan (para. 2.2)", ["UNR051"]),
    ("R83", "UN R83: emisi gas buang kendaraan ringan (para. 2.1)", ["UNR083"]),
    ("R101", "UN R101: CO2 dan konsumsi bahan bakar atau energi (para. 2.2)", ["UNR101"]),
    ("R10", "UN R10: kompatibilitas elektromagnetik (para. 2.9)", ["UNR010"]),
    ("R13H", "UN R13-H: pengereman mobil penumpang (para. 2.2)", ["UNR013H"]),
]
REG_STATUS = ["BERUBAH (uji/approval baru)", "VARIAN SAJA", "TIDAK BERUBAH", "TIDAK BERLAKU", "DATA KURANG", "TINJAU AHLI"]
ITEM_STATUS = ["BEDA", "BEDA (TINGKAT VARIAN)", "SAMA", "TAK ADA DATA", "TIDAK BERLAKU"]
TEST_STATUS = ["PERLU", "BERGANTUNG DATA/SYARAT", "TINJAU AHLI", "TIDAK PERLU", "TIDAK BERLAKU"]
CONFIDENCE = ["Yakin", "Ragu"]
GROUPS = [("dimensions", "Dimensi"), ("engines", "Mesin dan penggerak"), ("chassis", "Sasis"), ("safeties", "Keselamatan")]

FONT = Font(name="Arial", size=10)
BOLD = Font(name="Arial", size=10, bold=True)
TITLE = Font(name="Arial", size=13, bold=True)
NOTE = Font(name="Arial", size=9, italic=True, color="555555")
INPUT = PatternFill("solid", fgColor="FFF2CC")
HEAD = PatternFill("solid", fgColor="D9D9D9")
EXAMPLE = PatternFill("solid", fgColor="EDEDED")
_SIDE = Side(style="thin", color="BFBFBF")
THIN = Border(left=_SIDE, right=_SIDE, top=_SIDE, bottom=_SIDE)
WRAP = Alignment(wrap_text=True, vertical="top")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def norm_title(t):
    return re.sub(r"\s+", " ", t.strip().lower())


def spec_sheet(sc, ref, cand):
    lines = [f"# Lembar spesifikasi {sc['id']} (Protokol A)", "",
             f"- **Referensi** (sudah punya persetujuan): {ref['title']}. Sumber `{ref['source']['id']}`, "
             f"catatan API id {ref['source']['api_record_id']}.",
             f"- **Kandidat** (varian yang direncanakan): {cand['title']}. Sumber `{cand['source']['id']}`, "
             f"catatan API id {cand['source']['api_record_id']}.", "",
             "Nilai disalin apa adanya dari catatan spesifikasi resmi publik Toyota-Astra (diakses 18 Des 2026), "
             "termasuk bila ada nilai yang tampak keliru. Perbedaan sengaja tidak ditandai: menemukannya adalah "
             "bagian dari tugas. Data yang tidak ada di catatan publik (misalnya berat, baterai) memang tidak tersedia.", ""]
    for g, label in GROUPS:
        a = [i for i in ref["raw"] if i["group"] == g]
        b = {norm_title(i["title"]): i for i in cand["raw"] if i["group"] == g}
        seen = set()
        lines += [f"## {label}", "", "| Item | Referensi | Kandidat |", "|---|---|---|"]
        for i in a:
            k = norm_title(i["title"])
            seen.add(k)
            other = b.get(k)
            lines.append(f"| {i['title']} | {i['value'] or '(kosong)'} | {(other['value'] or '(kosong)') if other else '(tidak ada item ini)'} |")
        for k, i in b.items():
            if k not in seen:
                lines.append(f"| {i['title']} | (tidak ada item ini) | {i['value'] or '(kosong)'} |")
        lines.append("")
    return "\n".join(lines)


def style_row(ws, row, ncol, font=FONT, fill=None):
    for c in range(1, ncol + 1):
        cell = ws.cell(row=row, column=c)
        cell.font, cell.border, cell.alignment = font, THIN, WRAP
        if fill:
            cell.fill = fill


def add_list(ws, values, cells):
    dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True,
                        showErrorMessage=True, errorTitle="Pilih dari daftar", error="Gunakan salah satu pilihan di daftar.")
    ws.add_data_validation(dv)
    for c in cells:
        dv.add(c)


def petunjuk(wb):
    ws = wb.active
    ws.title = "Petunjuk"
    rows = [
        ("Lembar kerja Protokol A: HomoloGuard", TITLE),
        ("Isi hanya sel berlatar kuning. Jangan mengubah kolom A (kunci): compare.py membacanya.", FONT),
        ("Kerjakan sesuai PETUNJUK_PROTOKOL_A.md. Jangan membuka out/report.html, out/summary.md atau "
         "out/plan_S7.json, out/plan_S8.json, out/plan_S9.json sebelum bagian manual skenario itu selesai.", FONT),
        ("S7 wajib, S8 disarankan, S9 pilihan.", FONT),
        ("", FONT),
        ("Arti status per regulasi", BOLD),
        ("BERUBAH (uji/approval baru): perubahan memicu uji tipe baru, uji tambahan, atau approval/perluasan approval.", FONT),
        ("VARIAN SAJA: hanya spesifikasi pendukung yang berubah; cukup pemeriksaan varian.", FONT),
        ("TIDAK BERUBAH: tidak ada perbedaan pada kriteria regulasi itu.", FONT),
        ("TIDAK BERLAKU: regulasi itu tidak berlaku untuk kandidat.", FONT),
        ("DATA KURANG: data publik tidak cukup untuk memutuskan.", FONT),
        ("TINJAU AHLI: ada perbedaan, tetapi teks regulasi menyerahkan penilaiannya kepada engineer/otoritas.", FONT),
        ("", FONT),
        ("Arti status butir PM 33 dan uji PM 44", BOLD),
        ("BEDA: nilai berbeda di luar toleransi pasal. BEDA (TINGKAT VARIAN): berbeda, tetapi pasal menggolongkannya "
         "spesifikasi pendukung. SAMA: sama atau di dalam toleransi. TAK ADA DATA: data publik tidak memuatnya.", FONT),
        ("PERLU: uji itu wajib untuk kandidat. BERGANTUNG DATA/SYARAT: wajib hanya bila syarat tertentu terpenuhi. "
         "TINJAU AHLI: teks tidak memastikan. TIDAK PERLU / TIDAK BERLAKU: tidak dipicu.", FONT),
        ("", FONT),
        ("Contoh format pengisian (bukan data, jangan disalin):", BOLD),
    ]
    for r, (text, font) in enumerate(rows, start=1):
        ws.cell(row=r, column=1, value=text).font = font
        ws.cell(row=r, column=1).alignment = Alignment(wrap_text=True, vertical="top")
    r = len(rows) + 1
    ex = [("Kunci", "Regulasi", "Dokumen", "Status manual", "Dasar singkat (pasal, alasan)", "Keyakinan"),
          ("REG:R51", "UN R51: kebisingan", "UNR051", "TIDAK BERUBAH", "para. 2.2.1.x: mesin dan peredam sama", "Ragu"),
          ("Waktu", "Skenario S7", "Urutan 1", "Menit manual: 45", "Menit review: 6", "Catatan: 1 kali jeda 5 menit")]
    for i, vals in enumerate(ex):
        for c, v in enumerate(vals, start=1):
            ws.cell(row=r + i, column=c, value=v)
        style_row(ws, r + i, 6, BOLD if i == 0 else FONT, HEAD if i == 0 else EXAMPLE)
    ws.column_dimensions["A"].width = 100
    for col in "BCDEF":
        ws.column_dimensions[col].width = 22


def waktu(wb):
    ws = wb.create_sheet("Waktu")
    ws["A1"], ws["A1"].font = "Waktu (isi dengan stopwatch, dalam menit)", TITLE
    ws["A2"] = ("Menit manual: dari mulai membaca lembar spesifikasi sampai status terakhir terisi. "
                "Menit review: membaca keluaran alat untuk skenario itu dan menyetujui atau menolak tiap status. "
                "Waktu proses alat diambil otomatis dari out/meta.json oleh compare.py.")
    ws["A2"].font, ws["A2"].alignment = NOTE, WRAP
    ws.merge_cells("A2:F2")
    ws.row_dimensions[2].height = 42
    head = ("Skenario", "Urutan dikerjakan (1, 2, 3)", "Tanggal", "Menit manual", "Menit review keluaran alat", "Catatan")
    for c, v in enumerate(head, start=1):
        ws.cell(row=4, column=c, value=v)
    style_row(ws, 4, 6, BOLD, HEAD)
    for i, s in enumerate(SCENARIOS):
        r = 5 + i
        ws.cell(row=r, column=1, value=s + (" (pilihan)" if s in OPTIONAL else ""))
        style_row(ws, r, 6)
        for c in range(2, 7):
            ws.cell(row=r, column=c).fill = INPUT
    for col, w in zip("ABCDEF", (16, 22, 14, 14, 24, 50)):
        ws.column_dimensions[col].width = w


def scenario_sheet(wb, sc, ref, cand, pm33, pm44):
    ws = wb.create_sheet(sc["id"])
    ws["A1"], ws["A1"].font = f"{sc['id']}: {ref['title']} \u2192 {cand['title']}", TITLE
    ws["A2"] = (f"Lembar spesifikasi: protocol_a/lembar_spek_{sc['id']}.md. Isi bagian A sampai C dengan membaca "
                "lembar itu dan PDF regulasi, lalu catat menitnya di sheet Waktu. Baru setelah itu buka keluaran alat.")
    ws["A2"].font, ws["A2"].alignment = NOTE, WRAP
    ws.merge_cells("A2:F2")
    ws.row_dimensions[2].height = 30
    r = 4
    ws.cell(row=r, column=1, value="A. Status per regulasi").font = BOLD
    r += 1
    for c, v in enumerate(("Kunci", "Regulasi", "Dokumen", "Status manual", "Dasar singkat (pasal, alasan)", "Keyakinan"), 1):
        ws.cell(row=r, column=c, value=v)
    style_row(ws, r, 6, BOLD, HEAD)
    reg_rows = []
    for key, name, docs in REGS:
        r += 1
        for c, v in enumerate((f"REG:{key}", name, "; ".join(DOCS[d] for d in docs)), 1):
            ws.cell(row=r, column=c, value=v)
        style_row(ws, r, 6)
        for c in (4, 5, 6):
            ws.cell(row=r, column=c).fill = INPUT
        reg_rows.append(r)
    add_list(ws, REG_STATUS, [f"D{x}" for x in reg_rows])
    add_list(ws, CONFIDENCE, [f"F{x}" for x in reg_rows])

    r += 2
    ws.cell(row=r, column=1, value="B. Butir spesifikasi PM 33/2018 (Pasal 52 ayat (7) utama; Pasal 55 ayat (3) pendukung)").font = BOLD
    r += 1
    for c, v in enumerate(("Kunci", "Butir", "Pasal", "Status manual", "Catatan (nilai, toleransi yang dipakai)"), 1):
        ws.cell(row=r, column=c, value=v)
    style_row(ws, r, 5, BOLD, HEAD)
    item_rows = []
    for crit in pm33["criteria"]:
        r += 1
        kelas = "utama" if crit["class"] == "main" else "pendukung"
        vals = (f"PM33:{crit['id']}", f"{CRIT_NAME.get(crit['id'], crit['id'])} ({kelas})", crit.get("clause") or "")
        for c, v in enumerate(vals, 1):
            ws.cell(row=r, column=c, value=v)
        style_row(ws, r, 5)
        for c in (4, 5):
            ws.cell(row=r, column=c).fill = INPUT
        item_rows.append(r)
    add_list(ws, ITEM_STATUS, [f"D{x}" for x in item_rows])

    r += 2
    ws.cell(row=r, column=1, value="C. Uji tambahan PM 44/2020 jo. PM 86/2020").font = BOLD
    r += 1
    for c, v in enumerate(("Kunci", "Uji", "Pasal", "Status manual", "Catatan"), 1):
        ws.cell(row=r, column=c, value=v)
    style_row(ws, r, 5, BOLD, HEAD)
    test_rows = []
    for t in pm44["tests"]:
        r += 1
        for c, v in enumerate((f"PM44:{t['id']}", t["name"], t.get("clause") or ""), 1):
            ws.cell(row=r, column=c, value=v)
        style_row(ws, r, 5)
        for c in (4, 5):
            ws.cell(row=r, column=c).fill = INPUT
        test_rows.append(r)
    add_list(ws, TEST_STATUS, [f"D{x}" for x in test_rows])
    for col, w in zip("ABCDEF", (16, 46, 44, 26, 44, 12)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "B4"


def main():
    scenarios = {s["id"]: s for s in load(os.path.join(ROOT, "scenarios.json"))}
    specs_dir = os.path.join(ROOT, "specs")
    rules = {r["id"]: r for r in (load(os.path.join(ROOT, "rules", f)) for f in os.listdir(os.path.join(ROOT, "rules")))}
    pm33, pm44 = rules["ID-PM33"], rules["ID-PM44"]
    wb = Workbook()
    petunjuk(wb)
    waktu(wb)
    for sid in SCENARIOS:
        sc = scenarios[sid]
        ref = load(os.path.join(specs_dir, sc["ref"] + ".json"))
        cand = load(os.path.join(specs_dir, sc["cand"] + ".json"))
        with open(os.path.join(HERE, f"lembar_spek_{sid}.md"), "w", encoding="utf-8") as f:
            f.write(spec_sheet(sc, ref, cand))
        scenario_sheet(wb, sc, ref, cand, pm33, pm44)
    out = os.path.join(HERE, "lembar_kerja_protokol_a.xlsx")
    wb.save(out)
    print("wrote", out, "and", ", ".join(f"lembar_spek_{s}.md" for s in SCENARIOS))


if __name__ == "__main__":
    main()
