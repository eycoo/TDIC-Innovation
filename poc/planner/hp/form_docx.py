"""Write the filled specification form as a Word document in the layout of the official annex."""
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = "Bookman Old Style"
WIDTHS = (1.1, 5.7, 3.1, 3.1, 2.3, 1.7)  # No, SUBJECT, STANDAR, VARIAN 1, VARIAN 2, KET. = 17 cm
SINGLE = (1.6, 6.4, 9.0)  # annexes with one answer column
MISSING, CONFLICT, HEAD = "FFF2CC", "F8D7DA", "E7E6E6"
GREY = RGBColor(0x6B, 0x6B, 0x6B)


def shade(c, fill):
    el = OxmlElement("w:shd")
    for k, v in (("val", "clear"), ("color", "auto"), ("fill", fill)):
        el.set(qn("w:" + k), v)
    c._tc.get_or_add_tcPr().append(el)


def put(c, text, size=9, bold=False, italic=False, color=None, fill=None, align=None):
    p = c.paragraphs[0]
    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(1.5)
    if align:
        p.alignment = align
    r = p.add_run(text)
    r.font.size, r.bold, r.italic = Pt(size), bold, italic
    if color is not None:
        r.font.color.rgb = color
    if fill:
        shade(c, fill)


def table(doc, widths, header):
    t = doc.add_table(rows=1, cols=len(widths))
    t.style, t.alignment, t.autofit = "Table Grid", WD_TABLE_ALIGNMENT.CENTER, False
    for c, w, h in zip(t.rows[0].cells, widths, header):
        c.width = Cm(w)
        put(c, h, bold=True, fill=HEAD, align=WD_ALIGN_PARAGRAPH.CENTER)
    mark(t.rows[0], "w:tblHeader")
    return t


def mark(row, tag):
    row._tr.get_or_add_trPr().append(OxmlElement(tag))


def add_row(t, widths):
    row = t.add_row()
    mark(row, "w:cantSplit")
    for c, w in zip(row.cells, widths):
        c.width = Cm(w)
    return row.cells


def put_cell(c, value, status):
    if status == "missing":
        put(c, "belum ada data", italic=True, color=GREY, fill=MISSING)
    elif status == "na":
        put(c, value["text"], italic=True, color=GREY)
    else:
        put(c, value["text"])


def heading(doc, text, size=12, before=10):
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after, p.paragraph_format.keep_with_next = Pt(before), Pt(4), True
    r = p.add_run(text)
    r.bold, r.font.size = True, Pt(size)
    return p


def para(doc, text, size=9, italic=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.font.size, r.italic = Pt(size), italic


def form_table(doc, form, rows):
    heading(doc, form["title"], 12).alignment = WD_ALIGN_PARAGRAPH.CENTER
    para(doc, f"Format: {form['official_name']} ({form['clause']}).", 8.5, italic=True)
    variants = any(r.get("cols") == 3 for r in rows)
    widths = WIDTHS if variants else SINGLE
    t = table(doc, widths, ("NO", "SUBJECT", "STANDAR", "VARIAN 1", "VARIAN 2", "KET.") if variants else ("NO", "URAIAN", "ISIAN"))
    section = None
    for r in rows:
        if r["section"] != section:
            section = r["section"]
            cs = add_row(t, widths)
            put(cs[0].merge(cs[-1]), section, bold=True)
            cs[0].paragraphs[0].paragraph_format.keep_with_next = True
        cs = add_row(t, widths)
        put(cs[0], r["no"], align=WD_ALIGN_PARAGRAPH.CENTER)
        put(cs[1], r["label"])
        if r.get("cols") == 3:
            for c, value, status in zip(cs[2:], r["cells"], r["status"]):
                put_cell(c, value, status)
        else:
            m = cs[2].merge(cs[-1])
            if r["status"] == ["conflict"]:
                put(m, f"{r['cells'][0]['text']}  |  varian: {', '.join(r['differs'])}", fill=CONFLICT)
            else:
                put_cell(m, r["cells"][0], r["status"][0])


def write_docx(path, specs, filled, diffs):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Cm(2)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = FONT, Pt(9)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    hp = sec.header.paragraphs[0]
    r = hp.add_run("DRAF OTOMATIS prototipe HomoloGuard. Bukan dokumen resmi: harus diperiksa dan ditandatangani pemohon."
                   + (" Kendaraan hipotetis." if any(s["hypothetical"] for s in specs) else ""))
    r.font.size, r.italic, r.font.color.rgb = Pt(8), True, GREY

    heading(doc, "Kendaraan", 11, 0)
    for role, s in zip(("STANDAR", "VARIAN 1"), specs):
        para(doc, f"{role}: {s['title']}  (sumber {s['source']['id']}: {s['source']['record']})")
    for i, (form, rows) in enumerate(filled):
        if i:
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        form_table(doc, form, rows)
        if not i and diffs:
            heading(doc, "PENJELASAN BILA MEMILIKI VARIAN", 10)
            w = (1.1, 6.3, 4.8, 4.8)
            t = table(doc, w, ("NO", "SPESIFIKASI TEKNIK KEND. BERMOTOR", "STD", "VARIAN 1"))
            for n, row in enumerate(diffs, 1):
                for c, v in zip(add_row(t, w), (str(n), *row)):
                    put(c, v)

    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    heading(doc, "Lampiran kerja 1: asal setiap isian", 11, 0)
    para(doc, "V = tertulis di sumber. H = dihitung dari sumber. I = disimpulkan dari sumber; perlu dicek engineer.", 8.5)
    w = (4.5, 4.0, 1.9, 5.6, 1.0)
    t = table(doc, w, ("Baris formulir", "Isian", "Sumber", "Teks di sumber", ""))
    for _, rows in filled:
        for r in rows:
            for c, s in zip(r["cells"], r["status"]):
                if s in ("filled", "conflict"):
                    for cell, v in zip(add_row(t, w), (r["label"], c["text"], c["src"], c["raw"] or c["note"] or "-", c["label"])):
                        put(cell, v, 8)
    heading(doc, "Lampiran kerja 2: data yang masih diminta", 11)
    w = (5.2, 11.8)
    t = table(doc, w, ("Bagian", "Baris tanpa data"))
    for _, rows in filled:
        for sec_title in dict.fromkeys(r["section"] for r in rows):
            need = [r["label"] for r in rows if r["section"] == sec_title and "missing" in r["status"]]
            if need:
                cs = add_row(t, w)
                put(cs[0], sec_title, 8)
                put(cs[1], "; ".join(need), 8)
    doc.save(path)
