# -*- coding: utf-8 -*-
"""Convert v26_postrollback/*.md test reports into one styled .docx.

Usage:  python _tools/gen_postrollback_docx.py
Output: v26_postrollback_测试报告.docx  (workspace root)
"""
import io
import re
import sys
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'v26_postrollback'
OUT = ROOT / 'v26_postrollback_测试报告.docx'

DARK = RGBColor(0x1F, 0x3B, 0x63)
ACCENT = RGBColor(0x2E, 0x74, 0xB5)
GREEN = RGBColor(0x1E, 0x7D, 0x32)
RED = RGBColor(0xC0, 0x39, 0x2B)
EA_FONT = '微软雅黑'
ASCII_FONT = 'Calibri'
CODE_FONT = 'Consolas'

INLINE_RE = re.compile(r'(\*\*.+?\*\*|`[^`]+`)')
NUM_RE = re.compile(r'^\d+\.\s')

# ---------------------------------------------------------------- doc setup
doc = Document()
for sec in doc.sections:
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(2.0)


def set_style_font(style, size, bold=False, color=None, ascii_font=ASCII_FONT):
    style.font.name = ascii_font
    style.font.size = Pt(size)
    style.font.bold = bold
    if color is not None:
        style.font.color.rgb = color
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.append(rfonts)
    rfonts.set(qn('w:eastAsia'), EA_FONT)


set_style_font(doc.styles['Normal'], 10.5)
doc.styles['Normal'].paragraph_format.space_after = Pt(4)
set_style_font(doc.styles['Title'], 22, bold=True, color=DARK)
set_style_font(doc.styles['Heading 1'], 15, bold=True, color=DARK)
set_style_font(doc.styles['Heading 2'], 12.5, bold=True, color=DARK)
set_style_font(doc.styles['Heading 3'], 11, bold=True, color=ACCENT)
for sname in ('List Bullet', 'List Bullet 2', 'List Paragraph'):
    try:
        set_style_font(doc.styles[sname], 10.5)
    except KeyError:
        pass


def shade(el_pr, color='F2F2F2'):
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:fill'), color)
    el_pr.append(shd)


def add_runs(p, text, base_bold=False, size=None):
    """Render **bold** and `code` inline markup into runs."""
    for tok in INLINE_RE.split(text):
        if not tok:
            continue
        if tok.startswith('**') and tok.endswith('**') and len(tok) > 4:
            r = p.add_run(tok[2:-2])
            r.bold = True
        elif tok.startswith('`') and tok.endswith('`') and len(tok) > 2:
            r = p.add_run(tok[1:-1])
            r.font.name = CODE_FONT
            r.font.size = Pt(9)
            rpr = r._element.get_or_add_rPr()
            rf = rpr.find(qn('w:rFonts'))
            if rf is None:
                rf = OxmlElement('w:rFonts')
                rpr.append(rf)
            rf.set(qn('w:eastAsia'), EA_FONT)
            shade(rpr)
        else:
            r = p.add_run(tok)
        if base_bold:
            r.bold = True
        if size is not None and r.font.size is None:
            r.font.size = Pt(size)
    return p


def code_block(text, size=8.5):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(6)
    lines = text.rstrip('\n').split('\n')
    for i, ln in enumerate(lines):
        r = p.add_run(ln if ln else ' ')
        r.font.name = CODE_FONT
        r.font.size = Pt(size)
        if i < len(lines) - 1:
            r.add_break()
    shade(p._p.get_or_add_pPr(), 'F5F5F5')
    return p


def fixed_layout(t):
    t.autofit = False
    layout = OxmlElement('w:tblLayout')
    layout.set(qn('w:type'), 'fixed')
    t._tbl.tblPr.append(layout)


def grid_table(header, rows):
    n = len(header)
    t = doc.add_table(rows=1, cols=n)
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    fixed_layout(t)
    if n == 2:
        widths = [Cm(4.6), Cm(12.4)]
    else:
        widths = [Cm(17.0 / n)] * n
    for j, h in enumerate(header):
        c = t.rows[0].cells[j]
        c.width = widths[j]
        p = c.paragraphs[0]
        r = p.add_run(h.strip())
        r.bold = True
        r.font.size = Pt(9)
        shade(c._tc.get_or_add_tcPr(), 'EDF2F9')
    for row in rows:
        cells = t.add_row().cells
        for j in range(n):
            val = row[j].strip() if j < len(row) else ''
            c = cells[j]
            c.width = widths[j]
            p = c.paragraphs[0]
            add_runs(p, val, size=9)
            if val.strip('✅❌⛔✅⚠ ').startswith('PASS'):
                pass
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t


def add_page_number_footer():
    sec = doc.sections[0]
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fld = OxmlElement('w:fldSimple')
    fld.set(qn('w:instr'), ' PAGE ')
    r = OxmlElement('w:r')
    t = OxmlElement('w:t')
    t.text = '1'
    r.append(t)
    fld.append(r)
    p._p.append(fld)


# ---------------------------------------------------------------- md parser
def parse_md(md_text, first_heading_pagebreak=True):
    lines = md_text.replace('\r\n', '\n').replace('﻿', '').split('\n')
    i, n = 0, len(lines)
    last_para = None
    while i < n:
        raw = lines[i]
        s = raw.strip()
        if not s:
            last_para = None
            i += 1
            continue
        if s.startswith('```'):
            buf = []
            i += 1
            while i < n and not lines[i].strip().startswith('```'):
                buf.append(lines[i])
                i += 1
            i += 1
            code_block('\n'.join(buf))
            last_para = None
            continue
        indented = raw.startswith('  ') or raw.startswith('\t')
        if indented and s.startswith('- '):
            p = doc.add_paragraph(style='List Bullet 2')
            p.paragraph_format.space_after = Pt(2)
            add_runs(p, s[2:])
            last_para = None
            i += 1
            continue
        if indented and last_para is not None:
            add_runs(last_para, '')
            r = last_para.add_run(' ' + s)
            last_para = None
            i += 1
            continue
        if s.startswith('#'):
            level = len(s) - len(s.lstrip('#'))
            text = s.lstrip('#').strip()
            lvl = 1 if level == 1 else (2 if level == 2 else 3)
            h = doc.add_heading('', level=lvl)
            if level == 1 and first_heading_pagebreak:
                h.paragraph_format.page_break_before = True
            add_runs(h, text, base_bold=True)
            last_para = None
            i += 1
            continue
        if s.startswith('|'):
            tbl_lines = []
            while i < n and lines[i].strip().startswith('|'):
                tbl_lines.append(lines[i].strip())
                i += 1
            parsed = []
            for tl in tbl_lines:
                cells = [c.strip() for c in tl.strip('|').split('|')]
                parsed.append(cells)
            rows = [r for r in parsed if not all(
                re.fullmatch(r':?-{2,}:?', c or '---') for c in r)]
            if rows:
                header, body = rows[0], rows[1:]
                grid_table(header, body)
            last_para = None
            continue
        if s == '---':
            i += 1
            continue
        if s.startswith('- '):
            p = doc.add_paragraph(style='List Bullet')
            p.paragraph_format.space_after = Pt(2)
            add_runs(p, s[2:])
            last_para = p
            i += 1
            continue
        if NUM_RE.match(s):
            p = doc.add_paragraph(style='List Paragraph')
            p.paragraph_format.space_after = Pt(2)
            add_runs(p, s)
            last_para = p
            i += 1
            continue
        p = doc.add_paragraph()
        add_runs(p, s)
        last_para = p
        i += 1


# ---------------------------------------------------------------- cover page
props = doc.core_properties
props.title = 'YTLC BSS Rollback Sanity — 回滚后回归测试报告（v26_postrollback）'
props.author = 'YTLC QA Agents'

tp = doc.add_paragraph('YTLC BSS Rollback Sanity', style='Title')
tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
st = doc.add_paragraph('回滚后回归测试报告汇编（v26_postrollback · TC-01 ~ TC-11）')
st.alignment = WD_ALIGN_PARAGRAPH.CENTER
for r in st.runs:
    r.font.size = Pt(14)
    r.font.color.rgb = ACCENT
    r.bold = True
doc.add_paragraph()

info = doc.add_table(rows=0, cols=2)
info.style = 'Table Grid'
fixed_layout(info)
meta = [
    ('项目', 'YTLC BSS Rollback Sanity 回归测试（11 验收场景，API + DB 双重复核）'),
    ('环境', 'YTLC-BETA — http://10.26.128.7:9097/api/transferRest'),
    ('鉴权', '环境变量 {{token}}（OpenAPI 字面量 token 已全量失效）'),
    ('执行日期', '2026-10-26（post-rollback 回归轮）'),
    ('报告来源', 'v26_postrollback/TC-01 ~ TC-11 共 11 份 Markdown 报告'),
    ('本轮汇总', 'PASS 4（TC-01/02/04/06）｜ BLOCKED 7（TC-03/05/07/08/09/10/11）'),
]
for k, v in meta:
    cells = info.add_row().cells
    cells[0].width, cells[1].width = Cm(3.2), Cm(13.8)
    r0 = cells[0].paragraphs[0].add_run(k)
    r0.bold = True
    r0.font.size = Pt(9.5)
    shade(cells[0]._tc.get_or_add_tcPr(), 'EDF2F9')
    r1 = cells[1].paragraphs[0].add_run(v)
    r1.font.size = Pt(9.5)
doc.add_paragraph()

doc.add_heading('本轮结果总览', level=1)
summary = [
    ('TC-01', 'Prepaid 新开户（newConnection, ch=4）', 'PASS', 'custOrderNo=1221005，plan 100044/49.00，DB 闭环'),
    ('TC-02', 'Postpaid 新开户（newConnection, ch=4）', 'PASS', 'custOrderNo=1221006，plan 101442/50.90，一次通过'),
    ('TC-03', '套餐转换 Prepaid→Postpaid', 'BLOCKED', 'querySubsPlanForConversion 全形态 9999 / S-DAT-00020'),
    ('TC-04', '账单支付（billPayment, ch=24）', 'PASS', 'paymentId=1182257765，payment/bill 落账闭环'),
    ('TC-05', '换卡（changeSimCard）', 'BLOCKED', 'S-DAT-00020 叠加存量 ICCID/价格计划环境缺陷'),
    ('TC-06', '预付费充值（recharge, ch=2）', 'PASS', '+RM2.00（8.00→10.00），expDate 不变'),
    ('TC-07', '增值业务订购（purchaseAddon, ch=34）', 'BLOCKED', 'Y-probe/N 提交均 9999 / S-DAT-00020，零落单'),
    ('TC-08', '套餐转换列表查询（conversionType 1-5）', 'BLOCKED', '7 过滤器组合全部 9999 / S-DAT-00020'),
    ('TC-09', 'ETC 预估（queryEstimateETC）', 'BLOCKED', '同故障面，历史成功目标码直打仍 9999'),
    ('TC-10', '号码变更（changeMsisdn, ch=4）', 'BLOCKED', '前置两步健康，提交挂 9999；预约号已全部回收'),
    ('TC-11', '销户（termination, ch=4）', 'BLOCKED', 'Y/N 均挂 9999；零订单、零环境副作用'),
]
t = doc.add_table(rows=1, cols=4)
t.style = 'Table Grid'
fixed_layout(t)
widths = [Cm(1.8), Cm(6.2), Cm(2.2), Cm(6.8)]
for j, h in enumerate(('用例', '场景', '结果', '关键凭证 / 阻塞点')):
    c = t.rows[0].cells[j]
    c.width = widths[j]
    r = c.paragraphs[0].add_run(h)
    r.bold = True
    r.font.size = Pt(9)
    shade(c._tc.get_or_add_tcPr(), '1F3B63')
    r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
for tc, scene, res, note in summary:
    cells = t.add_row().cells
    for j, val in enumerate((tc, scene, res, note)):
        cells[j].width = widths[j]
        p = cells[j].paragraphs[0]
        r = p.add_run(val)
        r.font.size = Pt(8.5)
        if j == 2:
            r.bold = True
            r.font.color.rgb = GREEN if res == 'PASS' else RED
        if j == 0:
            r.bold = True
doc.add_paragraph()

concl = doc.add_paragraph()
r = concl.add_run('总体结论：')
r.bold = True
concl.add_run(
    '本轮 4 个用例通过（TC-01/02/04/06，API + DB 双向闭环）；7 个用例被同一波服务端数据层故障阻塞'
    '（resultCode=9999 / errorCode=S-DAT-00020，ZSmart SqlInstance.executeQuery），'
    '对照组接口（queryOrderHis / queryReloadList / queryMsisdnList / reserveMsisdn 等）均 rc=0，'
    '证实传输层、鉴权、网关健康，属后端订阅数据访问层事故，非请求形态回归、非回滚退化。'
    'TC-05 另存在存量环境缺陷（无 virgin ICCID / reserveSimCard 未部署 / 换卡价格计划缺失）。'
    '各阻塞用例恢复后可直接重放对应 runbook，无需改脚本。'
)

add_page_number_footer()

# ---------------------------------------------------------------- reports
files = sorted(SRC.glob('TC-*.md'))
if not files:
    print('no report files found under', SRC)
    sys.exit(1)

for f in files:
    print('converting', f.name)
    parse_md(f.read_text(encoding='utf-8').replace('﻿', ''))

doc.save(OUT)
print('saved ->', OUT, '(%.1f KB)' % (OUT.stat().st_size / 1024))
