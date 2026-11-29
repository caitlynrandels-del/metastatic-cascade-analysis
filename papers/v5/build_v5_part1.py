# Build the v5 manuscript (full report of the v4 multi-database rerun). python-docx -> DOCX, LibreOffice -> PDF.
# Every number in the text is taken from the F dict (analysis_v5.py) which reads the study data files.
import os, subprocess
import numpy as np, pandas as pd
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import analysis_v5 as A
from analysis_v5 import F, TYPES, TLAB, PN, pretty_cond, wilson, wil_p

OUT = A.OUT; FIG = A.FIG
TITLE = 'A stochastic cascade model of metastatic dissemination calibrated to multiple public databases: effects of an absorptive buffer and optional domain layers at equal precision, and reproducibility'
NAME = 'Caitlyn Randels'

def pc(x, d=1): return f'{100 * x:.{d}f}%'
def p3(x): return f'{x:.3f}'
def p4(x): return f'{x:.4f}'
def cir(lo, hi, d=1): return f'{100 * lo:.{d}f}–{100 * hi:.{d}f}%'
def ci4(lo, hi): return f'{lo:.4f}–{hi:.4f}'
def num(x, d=3): return f'{x:.{d}f}'
def cnt(x): return f'{int(x):,}'
def g(x): return f'{x:g}'

REFS = {
 'seer': 'National Cancer Institute. SEER Cancer Stat Facts: Prostate Cancer; Female Breast Cancer; Lung and Bronchus Cancer; Melanoma of the Skin; Colorectal Cancer. SEER 21 registries (excluding IL), 2016–2022. https://seer.cancer.gov/statfacts/ (pages prost, breast, lungb, melan, colorect). Accessed 26 November 2026.',
 'nguyen': 'Nguyen B, Fong C, Luthra A, Smith SA, DiNatale RG, Nandakumar S, et al. Genomic characterization of metastatic patterns from prospective clinical sequencing of 25,000 patients. Cell. 2022;185(3):563–575.e11. doi:10.1016/j.cell.2022.01.003. PMID 35120664. Data: cBioPortal study msk_met_2021; Zenodo record 5801902.',
 'rii18': 'Riihimäki M, Thomsen H, Sundquist K, Sundquist J, Hemminki K. Clinical landscape of cancer metastases. Cancer Med. 2018;7(11):5534–5542. doi:10.1002/cam4.1697. PMID 30328287.',
 'rii16': 'Riihimäki M, Hemminki A, Sundquist J, Hemminki K. Patterns of metastasis in colon and rectal cancer. Sci Rep. 2016;6:29765. doi:10.1038/srep29765. PMID 27416752.',
 'stensland': 'Stensland KD, Caram MEV, Herr DJ, Burns JA, Baker L, Kim HM, et al. National long-term survival estimates after radical prostatectomy for prostate cancer. Urology. 2024;184:135–141. doi:10.1016/j.urology.2023.10.018. PMID 37951360.',
 'pan': 'Pan H, Gray R, Braybrooke J, Davies C, Taylor C, McGale P, et al. 20-year risks of breast-cancer recurrence after stopping endocrine therapy at 5 years. N Engl J Med. 2017;377(19):1836–1846. doi:10.1056/NEJMoa1701830. PMID 29117498.',
 'potter': 'Potter AL, Costantino CL, Suliman RA, Haridas CS, Senthil P, Kumar A, et al. Recurrence after complete resection for non-small cell lung cancer in the National Lung Screening Trial. Ann Thorac Surg. 2023;116(4):684–692. doi:10.1016/j.athoracsur.2023.06.004. PMID 37356517.',
 'nors': 'Nors J, Iversen LH, Erichsen R, Gotschalck KA, Andersen CL. Incidence of recurrence and time to recurrence in stage I to III colorectal cancer: a nationwide Danish cohort study. JAMA Oncol. 2024;10(1):54–62. doi:10.1001/jamaoncol.2023.5098. PMID 37971197.',
 'meng': 'Meng S, Tripathy D, Frenkel EP, Shete S, Naftalis EZ, Huth JF, et al. Circulating tumor cells in patients with breast cancer dormancy. Clin Cancer Res. 2004;10(24):8152–8162. doi:10.1158/1078-0432.CCR-04-1110. PMID 15623589.',
 'allard': 'Allard WJ, Matera J, Miller MC, Repollet M, Connelly MC, Rao C, et al. Tumor cells circulate in the peripheral blood of all major carcinomas but not in healthy subjects or patients with nonmalignant diseases. Clin Cancer Res. 2004;10(20):6897–6904. doi:10.1158/1078-0432.CCR-04-0378. PMID 15501967.',
 'cristo': 'Cristofanilli M, Budd GT, Ellis MJ, Stopeck A, Matera J, Miller MC, et al. Circulating tumor cells, disease progression, and survival in metastatic breast cancer. N Engl J Med. 2004;351(8):781–791. doi:10.1056/NEJMoa040766. PMID 15317891.',
 'luzzi': 'Luzzi KJ, MacDonald IC, Schmidt EE, Kerkvliet N, Morris VL, Chambers AF, et al. Multistep nature of metastatic inefficiency: dormancy of solitary cells after successful extravasation and limited survival of early micrometastases. Am J Pathol. 1998;153(3):865–873. doi:10.1016/S0002-9440(10)65628-3. PMID 9736035.',
 'braun': 'Braun S, Vogl FD, Naume B, Janni W, Osborne MP, Coombes RC, et al. A pooled analysis of bone marrow micrometastasis in breast cancer. N Engl J Med. 2005;353(8):793–802. doi:10.1056/NEJMoa050434. PMID 16120859.',
 'chambers': 'Chambers AF, Groom AC, MacDonald IC. Dissemination and growth of cancer cells in metastatic sites. Nat Rev Cancer. 2002;2(8):563–572. doi:10.1038/nrc865. PMID 12154349.',
 'massague': 'Massagué J, Obenauf AC. Metastatic colonization by circulating tumour cells. Nature. 2016;529(7586):298–306. doi:10.1038/nature17038. PMID 26791720.',
 'aguirre': 'Aguirre-Ghiso JA. Models, mechanisms and clinical evidence for cancer dormancy. Nat Rev Cancer. 2007;7(11):834–846. doi:10.1038/nrc2256. PMID 17957189.',
 'lambert': 'Lambert AW, Pattabiraman DR, Weinberg RA. Emerging biological principles of metastasis. Cell. 2017;168(4):670–691. doi:10.1016/j.cell.2016.11.037. PMID 28187288.',
 'altrock': 'Altrock PM, Liu LL, Michor F. The mathematics of cancer: integrating quantitative models. Nat Rev Cancer. 2015;15(12):730–745. doi:10.1038/nrc4029. PMID 26597528.',
 'cerami': 'Cerami E, Gao J, Dogrusoz U, Gross BE, Sumer SO, Aksoy BA, et al. The cBio cancer genomics portal: an open platform for exploring multidimensional cancer genomics data. Cancer Discov. 2012;2(5):401–404. doi:10.1158/2159-8290.CD-12-0095. PMID 22588877.',
 'gao': 'Gao J, Aksoy BA, Dogrusoz U, Dresdner G, Gross B, Sumer SO, et al. Integrative analysis of complex cancer genomics and clinical profiles using the cBioPortal. Sci Signal. 2013;6(269):pl1. doi:10.1126/scisignal.2004088. PMID 23550210.',
 'liu': 'Liu J, Lichtenberg T, Hoadley KA, Poisson LM, Lazar AJ, Cherniack AD, et al. An integrated TCGA pan-cancer clinical data resource to drive high-quality survival outcome analytics. Cell. 2018;173(2):400–416.e11. doi:10.1016/j.cell.2018.02.052. PMID 29625055.',
 'jin': 'Jin X, Demere Z, Nair K, Ali A, Ferraro GB, Natoli T, et al. A metastasis map of human cancer cell lines. Nature. 2020;588(7837):331–336. doi:10.1038/s41586-020-2969-2. PMID 33299191.',
 'wu': 'Wu S, Zhang J, Wang Y, Qin X, Zhang Z, Lu Z, et al. metsDB: a knowledgebase of cancer metastasis at bulk, single-cell and spatial levels. Nucleic Acids Res. 2025;53(D1):D1427–D1434. doi:10.1093/nar/gkae916. PMID 39436035.',
 'giulietti': 'Giulietti M, Bastianoni M, Cecati M, Ruzzo A, Bracci M, Malavolta M, et al. MetaTropismDB: a database of organ-specific metastasis induced by human cancer cell lines in mouse models. Database (Oxford). 2020:baaa100. doi:10.1093/database/baaa100. PMID 33238004.',
 'berkel': 'Berkel C, Cacan E. Metastases from metastases: comparative metastatic potential of human cancer cell lines originated from primary tumors or metastases in various tissues. J Cell Commun Signal. 2021;15(3):461–464. doi:10.1007/s12079-021-00617-3. PMID 33861422.',
}
ORDER = []
def C(*keys):
    for k in keys:
        if k not in ORDER: ORDER.append(k)
    ns = sorted(ORDER.index(k) + 1 for k in keys); out = []; i = 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1: j += 1
        out.append(f'{ns[i]}–{ns[j]}' if j - i >= 2 else ','.join(str(v) for v in ns[i:j + 1])); i = j + 1
    return '[' + ','.join(out) + ']'

d = Document()
st = d.styles['Normal']; st.font.name = 'Times New Roman'; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
for s in d.sections:
    s.left_margin = s.right_margin = Inches(1); s.top_margin = s.bottom_margin = Inches(0.9)
for hs, sz in [('Heading 1', 13), ('Heading 2', 11), ('Heading 3', 10.5)]:
    h = d.styles[hs]; h.font.name = 'Times New Roman'; h.font.size = Pt(sz); h.font.bold = True; h.font.color.rgb = RGBColor(0, 0, 0)
    for a in ('w:eastAsia', 'w:ascii', 'w:hAnsi'): h.element.rPr.rFonts.set(qn(a), 'Times New Roman')
    h.paragraph_format.space_before = Pt(10 if hs == 'Heading 1' else 7); h.paragraph_format.space_after = Pt(3); h.paragraph_format.keep_with_next = True

def footer_page_numbers():
    p = d.sections[0].footer.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(); r.font.size = Pt(9)
    for tag, txt in [('begin', None), (None, 'PAGE'), ('end', None)]:
        if tag:
            e = OxmlElement('w:fldChar'); e.set(qn('w:fldCharType'), tag); r._r.append(e)
        else:
            e = OxmlElement('w:instrText'); e.set(qn('xml:space'), 'preserve'); e.text = txt; r._r.append(e)
footer_page_numbers()

SECTION = {'name': ''}
LOG = []   # every paragraph text, tagged by section (for the style-rule audit)
import re as _rem
def mf(t): return _rem.sub(r'(?<![\w.])-(?=\d)', '\u2212', t) if isinstance(t, str) else t
def P(text, bold=False, italic=False, size=None, align=None, space=6, justify=True, keep=False):
    text = mf(text); LOG.append((SECTION['name'], text))
    p = d.add_paragraph(); r = p.add_run(text); r.bold = bold; r.italic = italic
    if size: r.font.size = Pt(size)
    if align is not None: p.alignment = align
    elif justify: p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(space)
    if keep: p.paragraph_format.keep_with_next = True
    return p
def RP(parts, space=6):
    LOG.append((SECTION['name'], ' '.join(t for t, _ in parts)))
    p = d.add_paragraph()
    for t, bb in parts:
        r = p.add_run(mf(t)); r.bold = bb
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY; p.paragraph_format.space_after = Pt(space); return p
def H(text, lvl=1):
    if lvl == 1: SECTION['name'] = text
    LOG.append((SECTION['name'], text)); return d.add_heading(text, level=lvl)
def B(text):
    text = mf(text); LOG.append((SECTION['name'], text))
    p = d.add_paragraph(style='List Bullet'); p.add_run(text); p.paragraph_format.space_after = Pt(2); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), color); tcPr.append(sh)
def T(header, rows, caption, note=None, widths=None, fs=8):
    LOG.append((SECTION['name'], caption + ' ' + (note or '') + ' ' + ' '.join(str(x) for r in rows for x in r)))
    P(caption, bold=True, size=9, space=2, justify=False, keep=True)
    t = d.add_table(rows=1, cols=len(header)); t.style = 'Table Grid'; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ''; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(fs); shade(c, 'E8E8E8')
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ''; r = cells[i].paragraphs[0].add_run(mf(str(v))); r.font.size = Pt(fs)
    for ri, row in enumerate(t.rows):
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(0); p.paragraph_format.space_before = Pt(0)
                if ri < 2: p.paragraph_format.keep_with_next = True
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
    if widths:
        t.autofit = False; tw = sum(widths); sc = min(1.0, 6.9 / tw)
        for i, w in enumerate(widths): t.columns[i].width = Inches(w * sc)
        for row in t.rows:
            for i, w in enumerate(widths): row.cells[i].width = Inches(w * sc)
    if note: P(note, size=8.5, space=8, justify=False)
    else: d.add_paragraph().paragraph_format.space_after = Pt(2)
def FIGURE(fn, caption, w=6.5):
    d.add_picture(os.path.join(FIG, fn), width=Inches(w)); p = d.paragraphs[-1]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next = True; p.paragraph_format.space_after = Pt(2)
    P(caption, size=9, space=10, justify=True)
