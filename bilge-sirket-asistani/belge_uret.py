"""09_sirket_asistani: kurgusal şirketin belgelerini üretir (11 Aralık 2026).

Videoda "şirket içi belgelerle internetsiz yapay zekâ asistanı" (RAG) gösterilecek. Gerçek bir şirketin belgesi
kullanılamayacağı için "Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş." adında kurgusal bir şirket var; her belgenin
altında "kurgusal örnek belge" notu durur. Alan adı .example (RFC 2606), telefonlar yalnız dahili numara.

Kaynaklar kaynak/*.md içinde (sade bir Markdown alt kümesi: # başlık, > künye, ##/### bölüm, - madde, | tablo |,
**kalın**). Çıktılar "Şirket Belgeleri" klasörüne:
  PDF  : HTML'den, HyperFrames'in Chrome'u ile (--print-to-pdf)
  DOCX : elle yazılmış küçük bir OOXML üretici (python-docx kurulu değil, indirme yapılmadı)
  XLSX : elle yazılmış küçük bir SpreadsheetML üretici (openpyxl kurulu değil)
Kullanım: python -X utf8 belge_uret.py
"""
import html
import re
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
SRC = HERE / "kaynak"
OUT = HERE / "Şirket Belgeleri"
CHROME = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"

SIRKET = "Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş."
DIPNOT = f"{SIRKET} Bu belge kurgusal bir örnektir, eğitim amaçlı hazırlanmıştır."


# ---------------------------------------------------------------- Markdown alt kümesi
def parse_md(text):
    """Bloklar: ("title", s) ("meta", s) ("h2", s) ("h3", s) ("p", s) ("ul", [s]) ("table", [[s]])"""
    blocks, para, items, rows = [], [], [], []

    def flush():
        nonlocal para, items, rows
        if para:
            blocks.append(("p", " ".join(para)))
        if items:
            blocks.append(("ul", items))
        if rows:
            blocks.append(("table", rows))
        para, items, rows = [], [], []

    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            flush()
            continue
        if line.startswith("# "):
            flush(); blocks.append(("title", line[2:].strip()))
        elif line.startswith("> "):
            flush(); blocks.append(("meta", line[2:].strip()))
        elif line.startswith("### "):
            flush(); blocks.append(("h3", line[4:].strip()))
        elif line.startswith("## "):
            flush(); blocks.append(("h2", line[3:].strip()))
        elif line.startswith("- "):
            if para:
                flush()
            items.append(line[2:].strip())
        elif line.startswith("|"):
            if para or items:
                flush()
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                continue
            rows.append(cells)
        else:
            para.append(line.strip())
    flush()
    return blocks


def inline_html(s):
    s = html.escape(s, quote=False)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)


# ---------------------------------------------------------------- PDF (HTML + Chrome)
CSS = """
@page { size: A4; margin: 20mm 17mm 22mm 17mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 10.4pt; line-height: 1.45; color: #1f2430; margin: 0; }
.ust { display: flex; align-items: center; gap: 12px; border-bottom: 3px solid #1d4f91; padding-bottom: 10px; margin-bottom: 18px; }
.logo { width: 46px; height: 46px; border-radius: 9px; background: #1d4f91; color: #fff; display: flex; align-items: center;
        justify-content: center; font: 800 17px "Segoe UI", Arial, sans-serif; letter-spacing: 0.5px; }
.sirket { font-weight: 700; font-size: 11.5pt; color: #1d4f91; }
.alt { font-size: 8.6pt; color: #5b6475; }
h1 { font-size: 20pt; margin: 6px 0 8px; color: #10233f; }
.kunye { font-size: 8.8pt; color: #39424f; background: #eef2f8; border: 1px solid #cfd8e6; border-radius: 6px;
         padding: 7px 10px; margin-bottom: 14px; }
h2 { font-size: 13pt; color: #1d4f91; border-bottom: 1px solid #cfd8e6; padding-bottom: 3px; margin: 18px 0 8px;
     page-break-after: avoid; }
h3 { font-size: 11pt; color: #23324a; margin: 12px 0 5px; page-break-after: avoid; }
p { margin: 0 0 7px; text-align: justify; }
ul { margin: 2px 0 9px 0; padding-left: 20px; }
li { margin-bottom: 3px; }
table { border-collapse: collapse; width: 100%; margin: 4px 0 12px; font-size: 9.6pt; page-break-inside: avoid; }
th { background: #dfe7f3; color: #10233f; text-align: left; }
th, td { border: 1px solid #a9b6ca; padding: 5px 7px; vertical-align: top; }
.dip { position: fixed; bottom: -14mm; left: 0; right: 0; font-size: 7.8pt; color: #7a8292; border-top: 1px solid #d5dbe5;
       padding-top: 4px; }
"""


def to_html(blocks):
    title = next(s for k, s in blocks if k == "title")
    parts = [f'<div class="ust"><div class="logo">BÇM</div><div><div class="sirket">{html.escape(SIRKET)}</div>'
             f'<div class="alt">Kurum içi belge</div></div></div>']
    for kind, val in blocks:
        if kind == "title":
            parts.append(f"<h1>{inline_html(val)}</h1>")
        elif kind == "meta":
            parts.append(f'<div class="kunye">{inline_html(val)}</div>')
        elif kind in ("h2", "h3"):
            parts.append(f"<{kind}>{inline_html(val)}</{kind}>")
        elif kind == "p":
            parts.append(f"<p>{inline_html(val)}</p>")
        elif kind == "ul":
            parts.append("<ul>" + "".join(f"<li>{inline_html(i)}</li>" for i in val) + "</ul>")
        elif kind == "table":
            head, *body = val

            def td(c):  # "E-12" gibi kodlar satır sonunda bölünmesin
                nw = ' style="white-space:nowrap"' if re.fullmatch(r"[A-ZÇĞİÖŞÜ]{1,4}-[\w-]+", c) else ""
                return f"<td{nw}>{inline_html(c)}</td>"

            parts.append("<table><tr>" + "".join(f"<th>{inline_html(c)}</th>" for c in head) + "</tr>"
                         + "".join("<tr>" + "".join(td(c) for c in r) + "</tr>" for r in body)
                         + "</table>")
    parts.append(f'<div class="dip">{html.escape(DIPNOT)}</div>')
    return (f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f"<style>{CSS}</style></head><body>{''.join(parts)}</body></html>")


def make_pdf(md_name, out_name):
    blocks = parse_md((SRC / md_name).read_text(encoding="utf-8"))
    tmp = SRC / (Path(md_name).stem + ".html")
    tmp.write_text(to_html(blocks), encoding="utf-8")
    out = OUT / out_name
    r = subprocess.run([str(CHROME), "--headless", "--disable-gpu", "--no-pdf-header-footer", "--no-first-run",
                        f"--print-to-pdf={out}", tmp.resolve().as_uri()], capture_output=True, timeout=120)
    assert out.exists() and out.stat().st_size > 5000, r.stderr.decode("utf-8", "replace")[-800:]
    print(f"PDF  {out.name} ({out.stat().st_size // 1024} KB)")


# ---------------------------------------------------------------- DOCX
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" ' \
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def runs(s, size=None, color=None, bold=False):
    out = []
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", s)):
        if not part:
            continue
        rpr = ""
        if bold or i % 2 == 1:
            rpr += "<w:b/>"
        if color:
            rpr += f'<w:color w:val="{color}"/>'
        if size:
            rpr += f'<w:sz w:val="{size}"/>'
        out.append(f'<w:r>{"<w:rPr>" + rpr + "</w:rPr>" if rpr else ""}<w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
    return "".join(out)


def para(text, style=None, extra_ppr="", **kw):
    ppr = (f'<w:pStyle w:val="{style}"/>' if style else "") + extra_ppr
    return f'<w:p>{"<w:pPr>" + ppr + "</w:pPr>" if ppr else ""}{runs(text, **kw)}</w:p>'


def table_xml(rows):
    ncol = len(rows[0])
    width = 9638 // ncol
    grid = "".join(f'<w:gridCol w:w="{width}"/>' for _ in range(ncol))
    trs = []
    sik = '<w:spacing w:before="40" w:after="40"/>'
    for ri, r in enumerate(rows):
        tcs = []
        for c in r:
            shade = '<w:shd w:val="clear" w:color="auto" w:fill="DFE7F3"/>' if ri == 0 else ""
            hucre = para(c, extra_ppr=sik, bold=(ri == 0))
            tcs.append(f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shade}</w:tcPr>{hucre}</w:tc>')
        hdr = "<w:trPr><w:tblHeader/></w:trPr>" if ri == 0 else ""
        trs.append(f"<w:tr>{hdr}{''.join(tcs)}</w:tr>")
    borders = "".join(f'<w:{b} w:val="single" w:sz="6" w:space="0" w:color="A9B6CA"/>'
                      for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
    return (f'<w:tbl><w:tblPr><w:tblW w:w="9638" w:type="dxa"/><w:tblBorders>{borders}</w:tblBorders>'
            f'<w:tblCellMar><w:left w:w="100" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr>'
            f'<w:tblGrid>{grid}</w:tblGrid>{"".join(trs)}</w:tbl>' + para(""))


STYLES = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles {W}>
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/>
<w:lang w:val="tr-TR"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/>
</w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:after="120"/></w:pPr>
<w:rPr><w:b/><w:color w:val="10233F"/><w:sz w:val="40"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
<w:pPr><w:keepNext/><w:spacing w:before="280" w:after="100"/><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="2" w:color="CFD8E6"/></w:pBdr>
<w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:color w:val="1D4F91"/><w:sz w:val="28"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
<w:pPr><w:keepNext/><w:spacing w:before="180" w:after="60"/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:color w:val="23324A"/>
<w:sz w:val="24"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Kunye"><w:name w:val="Künye"/><w:basedOn w:val="Normal"/><w:pPr><w:shd w:val="clear" w:color="auto"
w:fill="EEF2F8"/><w:spacing w:after="200"/></w:pPr><w:rPr><w:color w:val="39424F"/><w:sz w:val="18"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Madde"><w:name w:val="Madde"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:after="60"/>
<w:ind w:left="567" w:hanging="283"/></w:pPr></w:style>
</w:styles>"""


def make_docx(md_name, out_name):
    blocks = parse_md((SRC / md_name).read_text(encoding="utf-8"))
    title = next(s for k, s in blocks if k == "title")
    body = [para(SIRKET, bold=True, color="1D4F91", size=24),
            para("Kurum içi belge", color="5B6475", size=18)]
    for kind, val in blocks:
        if kind == "title":
            body.append(para(val, "Title"))
        elif kind == "meta":
            body.append(para(val, "Kunye"))
        elif kind == "h2":
            body.append(para(val, "Heading1"))
        elif kind == "h3":
            body.append(para(val, "Heading2"))
        elif kind == "p":
            body.append(para(val, extra_ppr='<w:jc w:val="both"/>'))
        elif kind == "ul":
            body.extend(para("•\t" + i, "Madde") for i in val)
        elif kind == "table":
            body.append(table_xml(val))
    sect = ('<w:sectPr><w:footerReference w:type="default" r:id="rId2"/><w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/>'
            "</w:sectPr>")
    document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {W}><w:body>{"".join(body)}{sect}'
                "</w:body></w:document>")
    footer = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {W}>'
              f'{para(DIPNOT, color="7A8292", size=16)}</w:ftr>')
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f"<dc:title>{escape(title)}</dc:title><dc:creator>Bilgi İşlem</dc:creator>"
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created></cp:coreProperties>')
    ctypes = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/>'
              '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
              '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
              '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
              '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
              "</Types>")
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            "</Relationships>")
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
                "</Relationships>")
    out = OUT / out_name
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", document)
        z.writestr("word/styles.xml", STYLES)
        z.writestr("word/footer1.xml", footer)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
        z.writestr("docProps/core.xml", core)
    print(f"DOCX {out.name} ({out.stat().st_size // 1024} KB)")


# ---------------------------------------------------------------- XLSX
def col(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


XLSX_STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0"/></numFmts>
<fonts count="3"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FF10233F"/><name val="Calibri"/></font>
<font><b/><sz val="14"/><color rgb="FF1D4F91"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFDFE7F3"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>
<border><left style="thin"><color rgb="FFA9B6CA"/></left><right style="thin"><color rgb="FFA9B6CA"/></right>
<top style="thin"><color rgb="FFA9B6CA"/></top><bottom style="thin"><color rgb="FFA9B6CA"/></bottom><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="5">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1"/>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1"/>
<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


def make_xlsx(out_name, sheet_name, baslik, header, rows, widths):
    def cell(ref, v, style):
        if isinstance(v, (int, float)):
            return f'<c r="{ref}" s="{style if style != 2 else 3}"><v>{v}</v></c>'
        return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{escape(str(v))}</t></is></c>'

    xml_rows = [f'<row r="1">{cell("A1", baslik, 4)}</row>',
                f'<row r="2">{cell("A2", "Kurgusal örnek belgedir, eğitim amaçlı hazırlanmıştır.", 0)}</row>',
                '<row r="4">' + "".join(cell(f"{col(i)}4", h, 1) for i, h in enumerate(header)) + "</row>"]
    for ri, r in enumerate(rows, start=5):
        xml_rows.append(f'<row r="{ri}">' + "".join(cell(f"{col(i)}{ri}", v, 2) for i, v in enumerate(r)) + "</row>")
    last = f"{col(len(header) - 1)}{4 + len(rows)}"
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths))
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
             'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
             '<sheetViews><sheetView workbookViewId="0"><pane ySplit="4" topLeftCell="A5" activePane="bottomLeft" state="frozen"/>'
             f'</sheetView></sheetViews><cols>{cols}</cols><sheetData>{"".join(xml_rows)}</sheetData>'
             f'<autoFilter ref="A4:{last}"/></worksheet>')
    workbook = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                f'<sheets><sheet name="{escape(sheet_name)}" sheetId="1" r:id="rId1"/></sheets>'
                f'<definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">'
                f"'{escape(sheet_name)}'!$A$4:${col(len(header) - 1)}${4 + len(rows)}</definedName></definedNames></workbook>")
    wb_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
               '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
               '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
               "</Relationships>")
    ctypes = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/>'
              '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
              '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
              '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
              "</Types>")
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>")
    out = OUT / out_name
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        z.writestr("xl/worksheets/sheet1.xml", sheet)
        z.writestr("xl/styles.xml", XLSX_STYLES)
    print(f"XLSX {out.name} ({out.stat().st_size // 1024} KB, {len(rows)} satır)")


ALAN = "bicalistir-makine.example"
REHBER = [  # ad, birim, görev, dahili, yedek (izindeyken yerine bakan)
    ("Deniz Yıldız", "İdari İşler", "Resepsiyon", 1000, "Gizem Kurt (2101)"),
    ("Zeynep Arslan", "İnsan Kaynakları", "İK Uzmanı", 2100, "Gizem Kurt (2101)"),
    ("Gizem Kurt", "İnsan Kaynakları", "Bordro Sorumlusu", 2101, "Zeynep Arslan (2100)"),
    ("Selin Aydın", "Muhasebe", "Muhasebe Müdürü", 2200, "Kerem Er (2201)"),
    ("Kerem Er", "Muhasebe", "Muhasebe Uzmanı", 2201, "Selin Aydın (2200)"),
    ("Ayşe Koç", "Satın Alma", "Satın Alma Sorumlusu", 2300, "Tolga Şen (2301)"),
    ("Tolga Şen", "Satın Alma", "Lojistik Uzmanı", 2301, "Ayşe Koç (2300)"),
    ("Mehmet Demir", "Bilgi İşlem", "BT Sorumlusu, Yardım Masası", 2400, "Berk Tan (2401)"),
    ("Berk Tan", "Bilgi İşlem", "Sistem Yöneticisi", 2401, "Mehmet Demir (2400)"),
    ("Ahmet Yılmaz", "Satış", "Satış Müdürü", 3100, "Elif Kaya (3101)"),
    ("Elif Kaya", "Satış", "Satış Uzmanı", 3101, "Ahmet Yılmaz (3100)"),
    ("Murat Aksoy", "Satış", "Bölge Satış Temsilcisi, Ankara", 3102, "Elif Kaya (3101)"),
    ("Can Öztürk", "Teknik Servis", "Servis Şefi", 3300, "Okan Polat (3301)"),
    ("Okan Polat", "Teknik Servis", "Servis Teknisyeni", 3301, "Can Öztürk (3300)"),
    ("Burak Çelik", "Üretim", "Üretim Şefi", 4100, "Emre Şahin (4200)"),
    ("Emre Şahin", "Kalite", "Kalite Müdürü", 4200, "Burak Çelik (4100)"),
    ("Nihan Yurt", "İş Güvenliği", "İş Güvenliği Uzmanı", 4300, "Burak Çelik (4100)"),
]
TR_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")

FIYAT = [  # kod, ad, makine, birim, fiyat (TL, KDV hariç), stok, teslim
    ("YP-HY-32-20", "Hidrolik yağ ISO VG 32, 20 litre bidon", "Tüm seriler", "Bidon", 2850, "Var", "1 iş günü"),
    ("YP-HF-500", "Hidrolik filtre", "BÇ-500", "Adet", 1240, "Var", "1 iş günü"),
    ("YP-KY-500", "Ana mil kayışı", "BÇ-500", "Adet", 980, "Var", "2 iş günü"),
    ("YP-KZ-68-5", "Kızak yağı ISO VG 68, 5 litre bidon", "Tüm seriler", "Bidon", 760, "Var", "1 iş günü"),
    ("YP-SF-500", "Soğutma sıvısı filtresi", "BÇ-500", "Adet", 540, "Var", "1 iş günü"),
    ("YP-AC-500-3", "Ayna çene seti, 3'lü sert çene", "BÇ-500", "Set", 4900, "Az", "3 iş günü"),
    ("YP-FN-500", "İş mili soğutma fanı", "BÇ-500", "Adet", 3650, "Yok", "10 iş günü"),
    ("YP-KK-500", "Kapı emniyet kilidi", "BÇ-500", "Adet", 2300, "Var", "2 iş günü"),
    ("YP-KU-SET", "Kesici uç seti, 10'lu", "Tüm seriler", "Set", 1850, "Var", "1 iş günü"),
    ("YP-RF-01", "Refraktometre", "Tüm seriler", "Adet", 2100, "Var", "1 iş günü"),
    ("YP-PM-800", "Soğutma pompası", "BÇ-800", "Adet", 11400, "Sipariş üzerine", "15 iş günü"),
    ("YP-EK-500", "Ana kontrol kartı", "BÇ-500", "Adet", 38500, "Sipariş üzerine", "20 iş günü"),
]


def main():
    OUT.mkdir(exist_ok=True)
    assert CHROME.exists(), CHROME
    make_pdf("personel_el_kitabi.md", "Personel El Kitabı 2026.pdf")
    make_pdf("iade_garanti.md", "İade ve Garanti Politikası.pdf")
    make_pdf("bc500_bakim.md", "BÇ-500 Bakım Talimatı.pdf")
    make_docx("bilgi_islem.md", "Bilgi İşlem Prosedürleri.docx")
    rehber_rows = [(a, b, g, d, f"{a.lower().translate(TR_ASCII).replace(' ', '.')}@{ALAN}", y) for a, b, g, d, y in REHBER]
    make_xlsx("Dahili Telefon Rehberi.xlsx", "Rehber", f"{SIRKET} Dahili Telefon Rehberi (Aralık 2026)",
              ["Ad Soyad", "Birim", "Görev", "Dahili", "E-posta", "İzindeyken Yerine Bakan"], rehber_rows,
              [18, 18, 30, 9, 36, 24])
    make_xlsx("Yedek Parça Fiyat Listesi 2026.xlsx", "Fiyat Listesi", f"{SIRKET} Yedek Parça Fiyat Listesi 2026",
              ["Parça Kodu", "Parça Adı", "Uyumlu Makine", "Birim", "Fiyat (TL, KDV hariç)", "Stok Durumu", "Teslim Süresi"],
              FIYAT, [14, 38, 14, 9, 20, 16, 14])


if __name__ == "__main__":
    main()
