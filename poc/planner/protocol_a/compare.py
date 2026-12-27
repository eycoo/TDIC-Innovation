"""Compare a filled Protocol A worksheet with the planner output.

usage (from poc/planner):
    python -I protocol_a/compare.py protocol_a/lembar_kerja_protokol_a.xlsx out protocol_a/hasil_protokol_a.md

Reads only what the participant typed (yellow cells) and the planner's plan_S*.json
and meta.json. A disagreement is not scored as a mistake by either side: neither the
participant nor the planner is the ground truth. Each one is listed for discussion,
because it is either a reading error or a rule the planner gets wrong.
"""
import json
import os
import sys

from openpyxl import load_workbook

SCENARIOS = ["S7", "S8", "S9"]
CHANGED = "BERUBAH (uji/approval baru)"
REG_MAP = {"NEW_TYPE": CHANGED, "NEW_TESTS": CHANGED, "NEW_APPROVAL": CHANGED, "TYPE_CHANGE": CHANGED,
           "VARIANT": "VARIAN SAJA", "SAME": "TIDAK BERUBAH", "NO_CHANGE_FOUND": "TIDAK BERUBAH",
           "NOT_APPLICABLE": "TIDAK BERLAKU", "UNKNOWN": "DATA KURANG", "EXPERT_REVIEW": "TINJAU AHLI"}
ITEM_MAP = {"DIFF": "BEDA", "SUPPORT_DIFF": "BEDA (TINGKAT VARIAN)", "SAME": "SAMA", "UNKNOWN": "TAK ADA DATA",
            "NA": "TIDAK BERLAKU"}
TEST_MAP = {"REQUIRED": "PERLU", "DATA_NEEDED": "BERGANTUNG DATA/SYARAT", "CHECK_CONDITION": "BERGANTUNG DATA/SYARAT",
            "EXPERT_REVIEW": "TINJAU AHLI"}
UNSURE = {"DATA KURANG", "TINJAU AHLI", "TAK ADA DATA", "BERGANTUNG DATA/SYARAT"}
FLAGGED = {"BEDA", "BEDA (TINGKAT VARIAN)"}


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def number(v):
    if v is None or v == "":
        return None
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return None


def read_sheet(ws):
    """{key: {'status', 'basis', 'confidence'}} for every row whose column A holds a key."""
    out = {}
    for row in ws.iter_rows(min_row=1, values_only=True):
        key = row[0] if row else None
        if isinstance(key, str) and key.split(":")[0] in ("REG", "PM33", "PM44"):
            status = (row[3] or "").strip() if len(row) > 3 and isinstance(row[3], str) else None
            out[key] = {"status": status or None, "basis": row[4] if len(row) > 4 else None,
                        "confidence": row[5] if len(row) > 5 else None}
    return out


def read_times(ws):
    out = {}
    for row in ws.iter_rows(min_row=5, values_only=True):
        if row and isinstance(row[0], str) and row[0].split(" ")[0] in SCENARIOS:
            out[row[0].split(" ")[0]] = {"order": row[1], "date": row[2], "manual": number(row[3]),
                                         "review": number(row[4]), "note": row[5]}
    return out


def tool_answers(plan):
    ans = {}
    for r in plan["results"]:
        ans[f"REG:{r['id']}"] = REG_MAP[r["status"]]
        for it in r.get("items", []) if r["id"] == "ID-PM33" else []:
            ans[f"PM33:{it['id']}"] = ITEM_MAP[it["status"]]
        for t in r.get("tests", []):
            ans[f"PM44:{t['id']}"] = TEST_MAP[t["result"]]
    return ans


def kind(manual, tool):
    if manual == tool:
        return "sama"
    if manual in UNSURE and tool in UNSURE:
        return "keduanya belum pasti"
    if manual in UNSURE or tool in UNSURE:
        return "beda kepastian"
    return "beda keputusan"


def pct(x):
    return "-" if x is None else f"{x * 100:.0f}%".replace(".", ",")


def fmt(x, nd=1):
    return "-" if x is None else f"{x:.{nd}f}".replace(".", ",")


def main(xlsx, plans_dir, out_md):
    wb = load_workbook(xlsx)
    meta = load(os.path.join(plans_dir, "meta.json"))
    runtime_per_scenario = meta["runtime_s"] / max(meta["n_scenarios"], 1)
    times = read_times(wb["Waktu"])
    lines = ["# Hasil Protokol A", "",
             f"Dibuat dari `{os.path.basename(xlsx)}` dan keluaran planner (`{plans_dir}`, dibuat {meta['generated']}). "
             "Angka di bawah adalah pengukuran sendiri [H].", ""]
    time_rows, totals, disagreements = [], {"m": [], "t": []}, []
    agree = {"REG": [0, 0], "PM33": [0, 0], "PM44": [0, 0]}
    flags = {"tool": 0, "both": 0, "manual": 0}
    for sid in SCENARIOS:
        if sid not in wb.sheetnames:
            continue
        manual = read_sheet(wb[sid])
        filled = {k: v for k, v in manual.items() if v["status"]}
        if not filled:
            continue
        tool = tool_answers(load(os.path.join(plans_dir, f"plan_{sid}.json")))
        for k, v in filled.items():
            group = k.split(":")[0]
            t = tool.get(k)
            if t is None:
                continue
            agree[group][1] += 1
            if v["status"] == t:
                agree[group][0] += 1
            else:
                disagreements.append((sid, k, v["status"], t, kind(v["status"], t), v["basis"] or ""))
        for k, t in tool.items():
            if not k.startswith("PM33:"):
                continue
            m = (manual.get(k) or {}).get("status")
            if m is None:  # only items the participant actually judged
                continue
            if t in FLAGGED:
                flags["tool"] += 1
                if m in FLAGGED:
                    flags["both"] += 1
            if m in FLAGGED:
                flags["manual"] += 1
        tm = times.get(sid, {})
        if tm.get("manual"):
            tool_min = (tm.get("review") or 0) + runtime_per_scenario / 60
            saved = 1 - tool_min / tm["manual"] if tm.get("review") is not None else None
            time_rows.append((sid, tm.get("order"), tm["manual"], tm.get("review"), tool_min, saved))
            if saved is not None:
                totals["m"].append(tm["manual"])
                totals["t"].append(tool_min)

    if not time_rows and not any(a[1] for a in agree.values()):
        lines.append("Lembar belum diisi. Kerjakan PETUNJUK_PROTOKOL_A.md lebih dulu.")
        open(out_md, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        print("worksheet is still empty")
        return

    lines += ["## 1. Waktu", "", "| Skenario | Urutan | Menit manual | Menit review alat | Total menit dengan alat | Lebih cepat |",
              "|---|---|---|---|---|---|"]
    for sid, order, m, rv, tmin, saved in time_rows:
        lines.append(f"| {sid} | {order or '-'} | {fmt(m)} | {fmt(rv)} | {fmt(tmin, 2)} | {pct(saved)} |")
    avg_saved = None
    if totals["m"]:
        m_avg = sum(totals["m"]) / len(totals["m"])
        t_avg = sum(totals["t"]) / len(totals["t"])
        avg_saved = 1 - t_avg / m_avg
        lines.append(f"| **Rata-rata** | | **{fmt(m_avg)}** | | **{fmt(t_avg, 2)}** | **{pct(avg_saved)}** |")
    lines += ["", f"Waktu proses alat: {meta['runtime_s']} detik untuk {meta['n_scenarios']} skenario "
              f"({fmt(runtime_per_scenario, 3)} detik per skenario).", ""]

    lines += ["## 2. Kesepakatan dengan planner", "", "| Bagian | Diisi | Sama | Persentase sama |", "|---|---|---|---|"]
    names = {"REG": "Status per regulasi", "PM33": "Butir PM 33", "PM44": "Uji PM 44"}
    for g, (same, n) in agree.items():
        if n:
            lines.append(f"| {names[g]} | {n} | {same} | {pct(same / n)} |")
    if flags["tool"]:
        lines += ["", f"Butir PM 33 yang ditandai berbeda oleh planner: {flags['tool']}; yang juga Anda tandai berbeda: "
                  f"{flags['both']} ({pct(flags['both'] / flags['tool'])}). Butir yang Anda tandai berbeda: {flags['manual']}."]
    lines.append("")

    lines += ["## 3. Perbedaan untuk dibahas", "",
              "Bukan nilai benar atau salah. Periksa pasalnya: bila Anda benar, aturan planner perlu diperbaiki "
              "(catat di sini dan beri tahu saat review); bila planner benar, itu contoh butir yang mudah terlewat.", ""]
    if disagreements:
        lines += ["| Skenario | Kunci | Anda | Planner | Jenis | Dasar Anda |", "|---|---|---|---|---|---|"]
        order = {"beda keputusan": 0, "beda kepastian": 1, "keduanya belum pasti": 2}
        for d in sorted(disagreements, key=lambda x: (order.get(x[4], 9), x[0], x[1])):
            lines.append(f"| {d[0]} | {d[1]} | {d[2]} | {d[3]} | {d[4]} | {str(d[5]).replace('|', '/')} |")
    else:
        lines.append("Tidak ada perbedaan.")
    lines.append("")

    n_reg = agree["REG"]
    lines += ["## 4. Kalimat untuk slide E (sesuaikan dengan kata-kata Anda)", ""]
    if avg_saved is not None:
        lines.append(f"> Pada {len(totals['m'])} pasangan kendaraan nyata buatan TMMIN (data spesifikasi publik), saya "
                     f"menyusun daftar regulasi yang terpicu secara manual rata-rata "
                     f"{fmt(sum(totals['m']) / len(totals['m']))} menit. Dengan HomoloGuard, "
                     f"waktunya {fmt(sum(totals['t']) / len(totals['t']), 1)} menit (proses di bawah 0,1 detik, "
                     f"sisanya meninjau hasil), atau {pct(avg_saved)} lebih cepat."
                     + (f" Status per regulasi sama pada {n_reg[0]} dari {n_reg[1]} keputusan." if n_reg[1] else ""))
    lines += ["", "Wajib disebut bersama angka itu:",
              "- Pengukur adalah mahasiswa, bukan engineer homologasi. Engineer berpengalaman kemungkinan lebih cepat "
              "secara manual, jadi persentase ini tidak boleh dibaca sebagai penghematan di TMMIN.",
              "- Daftar butir PM 33 dan uji PM 44 sudah disediakan di lembar kerja. Kerja manual dari nol akan lebih lama, "
              "jadi waktu manual di sini cenderung lebih pendek dari kenyataan.",
              "- Review keluaran alat dilakukan setelah analisis manual skenario yang sama, sehingga waktu review "
              "cenderung lebih pendek dari review pertama kali.",
              "- Data publik tidak memuat berat, baterai dan banyak butir lain. Kedua pihak sama-sama berhenti di "
              "\"data kurang\" untuk butir itu.", ""]
    open(out_md, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("wrote", out_md)
    if avg_saved is not None:
        print(f"average manual {fmt(sum(totals['m']) / len(totals['m']))} min, with tool "
              f"{fmt(sum(totals['t']) / len(totals['t']), 2)} min, faster by {pct(avg_saved)}")
    for g, (same, n) in agree.items():
        if n:
            print(f"{names[g]}: {same}/{n} the same")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3])
