# -*- coding: utf-8 -*-
"""Generate TA-template-format docx report for [7193] Part-2 concurrency retest.

Template: TA_template.docx (cover + Document Control + per-test 12-row tables).
Data: v27_retest_7193/evidence_scn.json + evidence_sweep.json
Output: [任务单7193]并发场景复测报告.docx
"""
import json
import os
from copy import deepcopy

from docx import Document
from docx.shared import Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'TA_template.docx')
OUT = os.path.join(ROOT, '[任务单7193]并发场景复测报告.docx')
EV_DIR = os.path.join(ROOT, 'v27_retest_7193')

scn = json.load(open(os.path.join(EV_DIR, 'evidence_scn.json'), encoding='utf-8'))
sweep = json.load(open(os.path.join(EV_DIR, 'evidence_sweep.json'), encoding='utf-8'))

DATE = '2026-12-08'
EA = '微软雅黑'
CODE = 'Consolas'


# ------------------------------------------------------------ cell helpers
def _clear_cell(cell):
    for p in cell.paragraphs[1:]:
        p._p.getparent().remove(p._p)
    p0 = cell.paragraphs[0]
    for r in list(p0.runs):
        r._r.getparent().remove(r._r)
    return p0


def _add_line(cell, text, kind, first=False):
    p = cell.paragraphs[0] if first else cell.add_paragraph()
    r = p.add_run(text if text else ' ')
    if kind == 'c':
        r.font.name = CODE
        r.font.size = Pt(7.5)
    elif kind == 'b':
        r.bold = True
        r.font.size = Pt(9)
    else:
        r.font.size = Pt(9)
    r.font.name = r.font.name or 'Calibri'
    return p


def set_cell(cell, lines):
    """lines: list of (text, kind)  kind in t/b/c"""
    p0 = _clear_cell(cell)
    for i, (txt, kind) in enumerate(lines):
        _add_line(cell, txt, kind, first=(i == 0))


def strip_stack(resp):
    """Keep full response minus the huge java stack; note where full text lives."""
    r = json.loads(json.dumps(resp))  # deep copy
    res = r.get('result') or {}
    if 'errorMsg' in res:
        first = str(res['errorMsg']).split('\n')[0]
        res['errorMsg'] = first + '   ...(full stack: evidence_scn.json)'
    return r


def fmt_req(rq, idx):
    out = []
    disp = rq.get('dispatch_ms')
    gap = rq.get('gap_ms')
    tag = 'req%d' % idx
    if disp is not None:
        tag += ' @t=%sms (gap %sms)' % (disp, gap)
    out.append(('%s:' % tag, 'b'))
    out.append(('payload: ' + json.dumps(rq.get('payload'), ensure_ascii=False), 'c'))
    return out


def fmt_resp(rq, idx):
    res = ((rq.get('response') or {}).get('result') or {})
    code = res.get('resultCode')
    body = strip_stack(rq.get('response') or {})
    return [('resp%d: http=%s elapsed=%sms' % (idx, rq.get('http_status'), rq.get('elapsed_ms')), 'b'),
            ('response: ' + json.dumps(body, ensure_ascii=False), 'c')]


def fill_table(t, meta, pre, expect, steps, result, comments):
    # r0: project name | YTLC | modification time | date
    t.rows[0].cells[3].paragraphs[0].runs and None
    c = t.rows[0].cells[3]
    _clear_cell(c)
    _add_line(c, DATE, 't', first=True)
    # r1: Tester | ... | Task Number | 7193
    c = t.rows[1].cells[3]
    _clear_cell(c)
    _add_line(c, '7193', 't', first=True)
    set_cell(t.rows[3].cells[0], pre)
    set_cell(t.rows[5].cells[0], expect)
    set_cell(t.rows[7].cells[0], steps)
    set_cell(t.rows[9].cells[0], result)
    set_cell(t.rows[11].cells[0], comments)


doc = Document(SRC)
tables = doc.tables  # T0 change hist, T1 reviewers, T2 approvers, T3/T4/T5 test tables

# ---- Document Control: change history append
t0 = tables[0]
t0.rows[1].cells[1].paragraphs[0].runs and None
c = t0.rows[1].cells[1]
_clear_cell(c)
_add_line(c, DATE, 't', first=True)
row = t0.add_row()
vals = ['2.0', DATE, '[7193] setAutoReload concurrency retest (SCN-7193-01 R1~R4) + dispatch-interval '
        'sweep 100~2000ms; full request/response evidence in v27_retest_7193/', 'Danny Hii Lu Hui']
for i, v in enumerate(vals):
    cc = row.cells[i]
    _clear_cell(cc)
    _add_line(cc, v, 't', first=True)

# ---- headings rename for 2.1~2.3
head_texts = {
    '2.1': '2.1 [SCN-7193-01 R1] N->Y->Y->Y burst @500ms - enable intent lost (DEFECT reproduced)',
    '2.2': '2.2 [SCN-7193-01 R2] Y/Y/Y 3-thread barrier - modify while enabled',
    '2.3': '2.3 [SCN-7193-01 R3] N and Y simultaneous barrier - response/effect inversion',
}
for p in doc.paragraphs:
    if p.style.name.startswith('Heading 1'):
        key = p.text.strip().split(' ')[0]
        if key in head_texts:
            for r in list(p.runs):
                r._r.getparent().remove(r._r)
            p.add_run(head_texts[key])

# ---- clone two more heading+table pairs for 2.4 / 2.5
h_template = None
tbl_template = tables[5]._tbl
for p in doc.paragraphs:
    if p.text.strip().startswith('2.3'):
        h_template = p
        break
h24 = doc.add_heading('', level=1)
h24.add_run('2.4 [SCN-7193-01 R4] N->Y(d1)->N->Y(d15) burst @400ms - acknowledged Success lost')
tbl24 = deepcopy(tbl_template)
h24._p.addnext(tbl24)
h25 = doc.add_heading('', level=1)
h25.add_run('2.5 Interval sweep 100ms~2000ms - max reproducible interval measurement')
tbl25 = deepcopy(tbl_template)
h25._p.addnext(tbl25)

tables = doc.tables  # refresh: [T0..T5, tbl24, tbl25]
T = {'2.1': tables[3], '2.2': tables[4], '2.3': tables[5], '2.4': tables[6], '2.5': tables[7]}

BASE_PRE = [
    ('1. Test environment: YTLC-TRUNK http://10.26.128.14:9097/api/transferRest (runs normally)', 't'),
    ('2. Test MSISDN: 011480007902, baseline: autoReload enabled=Y, type2 fix-date day=28 amount=10', 't'),
    ('3. Baseline verified via GET queryAutoPaymentStatus (requestId, channelId=4, msisdn, autoType=1)', 't'),
    ('4. channelId=4 (YesShop); Authorization: environment {{token}}; each request has unique requestId', 't'),
]

# ============================================================ 2.1 R1
r1 = scn['rounds'][0]
steps = [('Dispatch 4 sequential POST /setAutoReload requests, absolute-schedule burst, target interval 500ms '
          '(actual dispatch gaps in result). Purpose: reproduce the defect from self-test report - user taps '
          'enable multiple times within 1~2s.', 't')]
for i, rq in enumerate(r1['requests'], 1):
    steps += fmt_req(rq, i)
result = []
for i, rq in enumerate(r1['requests'], 1):
    result += fmt_resp(rq, i)
result += [
    ('', 't'),
    ('Final state query (settle 5s, poll until stable):', 'b'),
    ('final: ' + json.dumps(r1['final_info'], ensure_ascii=False), 'c'),
    ('VERDICT: %s  - final enabled=N with empty details; the user enable intent (Y, amount 30) was LOST.' % r1['verdict'], 'b'),
]
comments = [
    ('Root cause analysis (TRUNK measured): the first request N (disable) returns Success but commits to DB '
     'asynchronously after ~2~3s. All 3 follow-up Y requests within that window validate against the STALE '
     'state (still enabled) and are rejected with resultCode=1012 "Auto-recharge is already in an enabled '
     'state." (errorCode POST-API-CUSTOMERCARE-00056).', 't'),
    ('This is the modern reproduction of the task-7193 "1~2s multi-modify loses attribute" defect: the LAST '
     'user action never takes effect; final state = N (the first request only).', 't'),
    ('Full raw responses incl. java stacks: v27_retest_7193/evidence_scn.json', 't'),
]
fill_table(T['2.1'], None, BASE_PRE,
           [('Final state must equal the LAST accepted request: autoReloadEnabled=Y, type1 reloadAmount=30.', 't'),
            ('No user action may be silently lost.', 't')],
           steps, result, comments)

# ============================================================ 2.2 R2
r2 = scn['rounds'][1]
steps = [('Precondition normalize: state was restored to enabled=Y (baseline type2 day28 amt10) before the round.', 't'),
         ('Dispatch 3 POST /setAutoReload Y-requests (amount 10/20/30, type1) simultaneously via 3-thread barrier.', 't')]
for i, rq in enumerate(r2['requests'], 1):
    steps += fmt_req(rq, i)
result = []
for i, rq in enumerate(r2['requests'], 1):
    result += fmt_resp(rq, i)
result += [
    ('', 't'),
    ('final: ' + json.dumps(r2['final_info'], ensure_ascii=False), 'c'),
    ('VERDICT: %s - state unchanged (baseline type2); all 3 Y-modify requests rejected 1012.' % r2['verdict'], 'b'),
]
comments = [
    ('Finding: while auto-reload is ENABLED, any further Y request (even to change amount/details) is rejected '
     'with 1012 "Auto-recharge is already in an enabled state." Modification of attributes while enabled is '
     'IMPOSSIBLE via this API - the only supported path is N (disable) -> wait for commit -> Y (new details).', 't'),
    ('Barrier wall-clock 178ms confirms true simultaneity; no intermediate state leaked (final state intact).', 't'),
]
fill_table(T['2.2'], None, BASE_PRE,
           [('Either exactly one Y wins with its details (last-accepted-wins), or all rejected - no partial state.', 't')],
           steps, result, comments)

# ============================================================ 2.3 R3
r3 = scn['rounds'][2]
steps = [('Dispatch 2 POST /setAutoReload simultaneously via 2-thread barrier: req1 = N+[] (disable all), '
          'req2 = Y type1 amount=10 (enable). Order of arrival at server is not predictable.', 't')]
for i, rq in enumerate(r3['requests'], 1):
    steps += fmt_req(rq, i)
result = []
for i, rq in enumerate(r3['requests'], 1):
    result += fmt_resp(rq, i)
result += [
    ('', 't'),
    ('final: ' + json.dumps(r3['final_info'], ensure_ascii=False), 'c'),
    ('VERDICT: %s - final enabled=N consistent with SOME serial order, no intermediate state leaked.' % r3['verdict'], 'b'),
]
comments = [
    ('ANOMALY 1 (response/effect inversion): the request that returned 1012 (rejected) determined the final '
     'state (N), while the request that returned code=0 (Success) had no effect.', 't'),
    ('ANOMALY 2 (suspected response cross-over): req1 payload requestId=...024 received a response echoing '
     'requestId=...025, and req2 (...025) received the response echoing ...024 - response bodies appear '
     'SWAPPED between the two concurrent connections. Needs development confirmation (gateway correlation '
     'under same-subscriber concurrency).', 't'),
    ('Full raw responses: v27_retest_7193/evidence_scn.json', 't'),
]
fill_table(T['2.3'], None, BASE_PRE,
           [('Final state must equal one of the two requests intents (N, or Y+type1 details); no intermediate '
             '(Y with empty details).', 't')],
           steps, result, comments)

# ============================================================ 2.4 R4
r4 = scn['rounds'][3]
steps = [('Dispatch 4 sequential requests @400ms target interval: N+[] -> Y type2 day=1 -> N+[] -> Y type2 day=15 '
          '(simulates a user toggling back and forth within ~1.2s).', 't')]
for i, rq in enumerate(r4['requests'], 1):
    steps += fmt_req(rq, i)
result = []
for i, rq in enumerate(r4['requests'], 1):
    result += fmt_resp(rq, i)
result += [
    ('', 't'),
    ('final: ' + json.dumps(r4['final_info'], ensure_ascii=False), 'c'),
    ('VERDICT: %s - final enabled=N with EMPTY details although TWO requests returned Success (N and Y day1).' % r4['verdict'], 'b'),
]
comments = [
    ('Most severe finding: even ACKNOWLEDGED SUCCESS (resultCode=0) can be LOST. req1 (N) and req2 (Y day1) '
     'both returned Success, yet the final state is N - the async commit of the later Y did not survive / the '
     'commit order reversed (last-write lost, first-write won).', 't'),
    ('req3/req4 hit 2034 "same subscription event order not completed" (event-order window opened by the '
     'in-flight commits).', 't'),
    ('The users last successful action (Y day=15 attempted; day=1 acknowledged) is not reflected in the final '
     'state - attribute-supplement-loss in its purest form.', 't'),
]
fill_table(T['2.4'], None, BASE_PRE,
           [('Final state must equal the LAST acknowledged request (Y type2 day=1): enabled=Y with day=1 detail.', 't')],
           steps, result, comments)

# ============================================================ 2.5 sweep
def classify(t_):
    fin = t_['final_info'] or {}
    en = fin.get('autoReloadEnabled')
    lst = fin.get('autoReloadDetailDtoList') or []
    amt = (lst or [{}])[0].get('reloadAmount')
    if en == 'N':
        return en, amt, 'FAIL(DEFECT: enable intent lost)'
    if en == 'Y' and amt == '30':
        return en, amt, 'PASS (last request succeeded and took effect)'
    return en, amt, 'PARTIAL (last request rejected 2034; final = last ACCEPTED request)'


steps = [
    ('Design: N+[] -> Y type1(10) -> Y type1(20) -> Y type1(30) with fixed dispatch interval; '
     'repeat for interval = 100 / 300 / 500 / 700 / 1000 / 1200 / 1500 / 2000 ms (8 rounds).', 't'),
    ('Before each round the MSISDN is normalized back to enabled baseline (N+[] -> settle -> Y type2 day28).', 't'),
    ('Acceptance per user criterion: "still succeeds at 1s interval" -> interval=1000ms (and 1200ms) must reach '
     'final enabled=Y amount=30 (ALL 4 requests honored, last one accepted).', 't'),
    ('DEFECT reproducible = final enabled=N (intent lost). Measurement target: the LONGEST interval that still '
     'reproduces the defect.', 't'),
    ('', 't'),
    ('Per-interval results (codes in dispatch order, actual gaps):', 'b'),
]
for t_ in sweep['trials']:
    en, amt, cls = classify(t_)
    steps.append(('interval=%5dms gaps=%s codes=%s final=%s/%s -> %s' % (
        t_['interval_ms'], t_['gaps'], t_['codes'], en, amt, cls), 'c'))

result = []
for iv_pick, label in ((700, 'REPRESENTATIVE DEFECT TRACE @700ms'), (1000, 'REPRESENTATIVE PASS TRACE @1000ms')):
    t_ = next(x for x in sweep['trials'] if x['interval_ms'] == iv_pick)
    result.append((label, 'b'))
    for i, rq in enumerate(t_['requests'], 1):
        result += fmt_req(rq, i)
        result += fmt_resp(rq, i)
    result.append(('final: ' + json.dumps(t_['final_info'], ensure_ascii=False), 'c'))
    result.append(('', 't'))

comments = [
    ('CONCLUSION 1 (user criterion): at interval=1000ms the sequence SUCCEEDS - codes 0/1012/1012/0 and final '
     'state = Y amount=30 (the users last action took effect). interval=1200ms repeats the PASS. '
     '=> "1s interval still succeeds": YES.', 't'),
    ('CONCLUSION 2 (max reproducible interval): the enable-intent-lost defect reproduces at 100/300/500/700ms; '
     '=> LONGEST defect-reproducible interval = 700ms. At those intervals all three Y requests are rejected '
     '1012 (stale-state validation before N commits) and the final state stays N.', 't'),
    ('CONCLUSION 3 (1.5~2s gray zone): at 1500/2000ms the N->Y switch itself succeeds (code 0) but the FOLLOW-UP '
     'amount-change request is rejected 2034 (event-order window opened by the successful switch). Final state '
     'falls back to the last ACCEPTED request (amount=20). This matches the self-test report symptom "multiple '
     'modifications within 1~2s do not take the last value".', 't'),
    ('CONCLUSION 4 (mechanism): N (and every successful write) commits asynchronously ~2~3s later; during that '
     'window reads/cas-writes see the stale state (1012/1013) and concurrent writes open an event-order window '
     '(2034). Safe operation interval between state-changing calls >= 3s.', 't'),
    ('Evidence archive: v27_retest_7193/evidence_sweep.json (127KB, every request/response raw), '
     'evidence_scn.json (63KB), summary.json. Both MSISDN baselines restored and verified after the test.', 't'),
]
fill_table(T['2.5'], None, BASE_PRE,
           [('Per user criterion: PASS requires final enabled=Y amount=30 with the last request accepted '
             '(code=0). Measurement: find the longest interval where the defect (intent lost / last action '
             'not applied) still reproduces.', 't')],
           steps, result, comments)

doc.save(OUT)
print('saved ->', OUT)
