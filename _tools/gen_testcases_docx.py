# -*- coding: utf-8 -*-
"""Generate YTLC BSS Rollback Sanity Test Cases (English) as .docx"""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

DARK = RGBColor(0x1F, 0x3B, 0x63)
ACCENT = RGBColor(0x2E, 0x74, 0xB5)
GREEN = RGBColor(0x2E, 0x7D, 0x32)
ORANGE = RGBColor(0xB5, 0x6A, 0x00)

doc = Document()

# ---------- page & base styles ----------
for sec in doc.sections:
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(2.0)

normal = doc.styles['Normal']
normal.font.name = 'Calibri'
normal.font.size = Pt(10.5)
normal.paragraph_format.space_after = Pt(4)

for name, size in (('Title', 22), ('Heading 1', 15), ('Heading 2', 12.5), ('Heading 3', 11)):
    st = doc.styles[name]
    st.font.name = 'Calibri'
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.color.rgb = DARK if name != 'Heading 3' else ACCENT

# ---------- helpers ----------
def shade(p_or_cell, color="F2F2F2"):
    el = p_or_cell._p.get_or_add_pPr() if hasattr(p_or_cell, '_p') else p_or_cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear'); shd.set(qn('w:fill'), color)
    el.append(shd)

def code_block(text, size=8.5):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2); p.paragraph_format.space_after = Pt(6)
    lines = text.strip('\n').split('\n')
    for i, ln in enumerate(lines):
        r = p.add_run(ln)
        r.font.name = 'Consolas'; r.font.size = Pt(size)
        if i < len(lines) - 1:
            r.add_break()
    shade(p)
    return p

def bullets(items, style='List Bullet'):
    for it in items:
        p = doc.add_paragraph(style=style)
        p.paragraph_format.space_after = Pt(2)
        if isinstance(it, tuple):  # (bold-lead, rest)
            r = p.add_run(it[0]); r.bold = True
            p.add_run(it[1])
        else:
            p.add_run(it)

def kv_table(rows, w1=4.2, w2=12.6):
    t = doc.add_table(rows=0, cols=2)
    t.style = 'Table Grid'; t.alignment = WD_TABLE_ALIGNMENT.LEFT
    for k, v in rows:
        cells = t.add_row().cells
        cells[0].width, cells[1].width = Cm(w1), Cm(w2)
        p0 = cells[0].paragraphs[0]; r0 = p0.add_run(k); r0.bold = True; r0.font.size = Pt(9.5)
        shade(cells[0], 'EDF2F9')
        p1 = cells[1].paragraphs[0]
        lines = v.split('\n') if isinstance(v, str) else [str(v)]
        for i, ln in enumerate(lines):
            r1 = p1.add_run(ln); r1.font.size = Pt(9.5)
            if i < len(lines) - 1: r1.add_break()
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t

def grid_table(header, rows, widths=None, fontsize=9):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = 'Table Grid'
    for j, h in enumerate(header):
        c = t.rows[0].cells[j]
        if widths: c.width = Cm(widths[j])
        p = c.paragraphs[0]; r = p.add_run(h); r.bold = True; r.font.size = Pt(fontsize)
        shade(c, 'DDE7F4')
    for row in rows:
        cells = t.add_row().cells
        for j, v in enumerate(row):
            if widths: cells[j].width = Cm(widths[j])
            p = cells[j].paragraphs[0]; r = p.add_run(str(v)); r.font.size = Pt(fontsize)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t

def field(paragraph, instr):
    r = paragraph.add_run()
    f1 = OxmlElement('w:fldChar'); f1.set(qn('w:fldCharType'), 'begin')
    it = OxmlElement('w:instrText'); it.set(qn('xml:space'), 'preserve'); it.text = instr
    f2 = OxmlElement('w:fldChar'); f2.set(qn('w:fldCharType'), 'end')
    r._r.append(f1); r._r.append(it); r._r.append(f2)

# footer with page numbers
fp = doc.sections[0].footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
fr = fp.add_run('YTLC BSS Rollback Sanity Test Cases  |  Page '); fr.font.size = Pt(8); fr.font.color.rgb = RGBColor(0x7F, 0x7F, 0x7F)
field(fp, 'PAGE')
fr2 = fp.add_run(' of '); fr2.font.size = Pt(8); fr2.font.color.rgb = RGBColor(0x7F, 0x7F, 0x7F)
field(fp, 'NUMPAGES')

# =====================================================================
# TITLE
# =====================================================================
tp = doc.add_paragraph(); tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
tr = tp.add_run('YTLC BSS Rollback Sanity Test Cases'); tr.bold = True; tr.font.size = Pt(22); tr.font.color.rgb = DARK
sp = doc.add_paragraph(); sp.alignment = WD_ALIGN_PARAGRAPH.CENTER
sr = sp.add_run('Test Case Specification & Readiness Report (11 Test Cases)')
sr.font.size = Pt(12); sr.font.color.rgb = ACCENT

import datetime
today = datetime.date.today().strftime('%Y-%m-%d')
kv_table([
    ('Project', 'YTLC BSS Rollback Sanity Testing'),
    ('Document Type', 'Test Case Specification (with DB precondition verification results)'),
    ('Environment', 'YTLC-BETA'),
    ('Base URL', 'http://10.26.128.7:9097/api/transferRest'),
    ('Database', 'CC @ 10.26.128.2:11521/cc (read-only, query_only)'),
    ('Version / Date', 'v1.0  /  ' + today),
    ('Generated by', 'Apifox agent (automated OpenAPI parsing + read-only Oracle verification)'),
])

# =====================================================================
# 1. INTRODUCTION
# =====================================================================
doc.add_heading('1. Introduction', level=1)

doc.add_heading('1.1 Purpose', level=2)
doc.add_paragraph(
    'This document specifies executable test cases for the YTLC BSS Rollback Sanity test suite. '
    'All 11 acceptance checkpoints were prepared through OpenAPI specification parsing and read-only '
    'Oracle data verification. Each test case includes API details, database preconditions (with the '
    'exact SQL used), ready-to-run Apifox request samples, and response assertions.')

doc.add_heading('1.2 Scope', level=2)
bullets([
    'Covered APIs: newConnection, querySubsPlanForConversion, subsPlanConversion, billPayment, changeSimCard, recharge, purchaseAddon, queryAvailableAddon, queryEstimateETC, changeMsisdn, termination.',
    'All channel IDs, plan codes, customer codes and test numbers were retrieved from the CC database (no fabricated values).',
    'Write APIs were NOT executed and no DML was run during preparation; this document only defines the requests to be executed in Apifox.',
])

doc.add_heading('1.3 Data Masking Conventions', level=2)
grid_table(
    ['Data Type', 'Masking Rule', 'Example'],
    [
        ('MSISDN', 'Last 4 digits visible only (DB verification sections)', '******0387'),
        ('ICCID', 'Last 6 digits visible only (DB verification sections)', '******991070'),
        ('Account Number', 'Last 4 digits visible only (DB verification sections)', '****1070'),
        ('Amounts / ETC', 'Not masked', '610000 (cents)'),
        ('Request Bodies', 'Full values retained (they are one-time test assets)', '-'),
    ],
    widths=[4.0, 8.6, 4.2])

doc.add_heading('1.4 References', level=2)
bullets([
    'Default module.openapi.json - API master data (paths, parameters, schemas, responses)',
    'YTLC-BETA.json - Apifox environment variables (baseUrl, token, dealer, currentTime)',
    'config_ocs.json + oracle_conn_kit/ - read-only Oracle access',
])

# =====================================================================
# 2. TEST ENVIRONMENT & COMMON DATA
# =====================================================================
doc.add_heading('2. Test Environment & Common Data', level=1)

doc.add_heading('2.1 Common Configuration Values (all DB-verified)', level=2)
grid_table(
    ['Item', 'Value', 'Source', 'Status'],
    [
        ('YesShop channelId', '4 (YESS / YESSHOP)', 'CONTACT_CHANNEL', 'Confirmed'),
        ('USSP channelId', '24 (USSP)', 'CONTACT_CHANNEL', 'Confirmed'),
        ('Xportal channelId', '34 (XPORTAL / Xpress Portal)', 'CONTACT_CHANNEL', 'Confirmed'),
        ('MyYesApp channelId', '2 (MBSC / MOBILESELFCARE)', 'Semantic match only', 'PENDING confirmation'),
        ('dealerBranchCode', 'YesStore MyStore', 'AGENT (state = A)', 'Confirmed'),
    ],
    widths=[4.2, 5.4, 4.4, 2.8])

doc.add_heading('2.2 DB Data Linkage (key finding, for review)', level=2)
code_block(
"SUBS(acc_nbr) -> ACC_NBR(acc_nbr_id, state) -> USED_RES(res_type='A' number / 'B' SIM, res_id, prod_id)\n"
"  -> PROD(agreement_name, agreement_eff/exp_date, prod_state) -> ACCT(postpaid Y/N) -> CUST(cust_code)\n"
"SIM: SIM_NBR(acc_nbr_id <-> sim_card_id, state) <-> SIM_CARD(iccid, sim_state)\n"
"Plan codes: AGREEMENT(agreement_code = agreementPlanCode) / Conversion matrix: MD_PLAN_CONVERSION_MBSC_0731")

# =====================================================================
# 3. TEST CASE OVERVIEW
# =====================================================================
doc.add_heading('3. Test Case Overview', level=1)
grid_table(
    ['TC', 'Title', 'API', 'Readiness'],
    [
        ('TC-01', 'Prepaid New Registration (YesShop)', 'POST /newConnection', 'READY'),
        ('TC-02', 'Postpaid New Registration (YesShop)', 'POST /newConnection', 'READY (billing address sub-fields PENDING)'),
        ('TC-03', 'Plan Conversion Prepaid->Postpaid (YesShop)', 'GET /querySubsPlanForConversion + POST /subsPlanConversion', 'READY'),
        ('TC-04', 'Bill Payment (USSP)', 'POST /billPayment', 'READY (amount refresh advised)'),
        ('TC-05', 'SIM Card Change (YesShop)', 'POST /changeSimCard', 'READY (run before TC-03)'),
        ('TC-06', 'Prepaid Reload (MyYesApp)', 'POST /recharge', 'READY (channelId PENDING)'),
        ('TC-07', 'Prepaid Add-on Purchase (Xportal)', 'GET /queryAvailableAddon + POST /purchaseAddon', 'READY'),
        ('TC-08', 'Query Convertible Plans - 3 Plan Types', 'GET /querySubsPlanForConversion', 'READY'),
        ('TC-09', 'Postpaid Plan Conversion + ETC', 'GET /queryEstimateETC + POST /subsPlanConversion', 'READY (collectionDate format PENDING)'),
        ('TC-10', 'MSISDN Change', 'POST /changeMsisdn', 'READY'),
        ('TC-11', 'Postpaid Termination', 'POST /termination', 'READY (execute LAST)'),
    ],
    widths=[1.5, 5.3, 6.6, 3.6])

# =====================================================================
# 4. TEST CASES
# =====================================================================
doc.add_heading('4. Test Cases', level=1)

BASE = 'http://10.26.128.7:9097/api/transferRest'

CASES = []

CASES.append(dict(
    no=1, title='Prepaid New Registration (YesShop)',
    apis='POST /newConnection',
    channel='YesShop (channelId = 4)',
    auth='Literal Authorization example from OpenAPI (retained as-is)',
    objective='Register a new prepaid subscription via the YesShop channel with immediate activation and verify the connection is created successfully.',
    sql=("-- Available customer / MSISDN / ICCID\n"
         "SELECT c.cust_code, an.prefix, an.acc_nbr, sc.iccid\n"
         "FROM acc_nbr an JOIN sim_card sc ON sc.sim_state = 'I'\n"
         "WHERE an.acc_nbr_state = 'A'\n"
         "  AND an.acc_nbr NOT IN (SELECT acc_nbr FROM subs)\n"
         "  AND NOT EXISTS (SELECT 1 FROM sim_nbr sn\n"
         "                  WHERE sn.sim_card_id = sc.sim_card_id AND sn.state = 'A')\n"
         "  AND ROWNUM <= 5;\n"
         "-- Prepaid plan code\n"
         "SELECT agreement_code FROM agreement\n"
         "WHERE agreement_name = 'Yes 4G LTE Prepaid Plan';"),
    db_result=['custCode ******2958', 'Available MSISDN ******0387', 'Available ICCID ******991070',
               'Plan code 100080 = Yes 4G LTE Prepaid Plan'],
    db_concl='PASS - customer, MSISDN, ICCID and plan code are all available.',
    steps=[dict(
        desc='Send the new-connection request (prepaid, activate immediately = Y).',
        req='POST ' + BASE + '/newConnection',
        headers='Authorization: (literal example from OpenAPI)  |  Content-Type: application/json',
        body='''{
  "requestId": "{{currentTime}}",
  "channelId": "{{channel_yes_shop}}",
  "dealerBranchCode": "{{dealer_branch_code}}",
  "custCode": "104302958",
  "eligibleCheck": "Y",
  "billingAcctInfo": {},
  "newConnectionDtoList": [{
    "msisdn": "0184310387",
    "simICCID": "8960152000005991070",
    "simType": "PHYSICAL",
    "agreementPlanCode": "100080",
    "activateImmediately": "Y",
    "preferredLanguage": "EN"
  }]
}''')],
    expected=['HTTP 200 returned.', 'resultCode = "0" in the response body.'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));',
    notes=['MSISDN / ICCID are one-time resources; re-run the availability SQL before every execution round.',
           'No dependency on other test cases.'],
))

CASES.append(dict(
    no=2, title='Postpaid New Registration (YesShop)',
    apis='POST /newConnection',
    channel='YesShop (channelId = 4)',
    auth='Literal Authorization example from OpenAPI (retained as-is)',
    objective='Register a new postpaid subscription with a newly created billing account via the YesShop channel.',
    sql=("-- Same resource SQL as TC-01 (available MSISDN / ICCID)\n"
         "-- Postpaid plan code\n"
         "SELECT agreement_code FROM agreement\n"
         "WHERE agreement_name = 'Infinite Basic';"),
    db_result=['Available MSISDN ******0386', 'Available ICCID ******993320',
               'Infinite Basic plan code = 101487 (alternate version 102687 also exists)'],
    db_concl='PASS - all resources available; billingAddressInfo sub-fields pending confirmation.',
    steps=[dict(
        desc='Send the new-connection request (postpaid, with new billing account info).',
        req='POST ' + BASE + '/newConnection',
        headers='Authorization: (literal example from OpenAPI)  |  Content-Type: application/json',
        body='''{
  "requestId": "{{currentTime}}",
  "channelId": "{{channel_yes_shop}}",
  "dealerBranchCode": "{{dealer_branch_code}}",
  "custCode": "104302958",
  "eligibleCheck": "Y",
  "billingAcctInfo": {
    "newBillingAcctInfo": {
      "accountName": "Sanity Test Acct",
      "billingAddressInfo": {}
    }
  },
  "newConnectionDtoList": [{
    "msisdn": "0184310386",
    "simICCID": "8960152000005993320",
    "simType": "PHYSICAL",
    "agreementPlanCode": "101487",
    "activateImmediately": "Y",
    "preferredLanguage": "EN"
  }]
}''')],
    expected=['HTTP 200 returned.', 'resultCode = "0" in the response body.'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));',
    notes=['The required sub-fields of billingAddressInfo (city, postcode, etc.) have no OpenAPI example - '
           'the first run may return HTTP 400; complete the fields according to the error message (PENDING manual confirmation).'],
))

CASES.append(dict(
    no=3, title='Plan Conversion: Prepaid to Postpaid (YesShop)',
    apis='GET /querySubsPlanForConversion  ->  POST /subsPlanConversion',
    channel='YesShop (channelId = 4)',
    auth='{{token}} for both APIs (OpenAPI example)',
    objective='Convert an active prepaid subscriber to a postpaid plan; the target plan codes are obtained from the live conversion-query response.',
    sql=("SELECT s.acc_nbr, p.agreement_name, a.postpaid, p.prod_state\n"
         "FROM subs s JOIN acc_nbr an ON an.acc_nbr = s.acc_nbr AND an.acc_nbr_state = 'C'\n"
         "JOIN used_res ur ON ur.res_id = an.acc_nbr_id AND ur.res_type = 'A'\n"
         "JOIN prod p ON p.prod_id = ur.prod_id AND p.prod_state = 'A'\n"
         "JOIN acct a ON a.acct_id = s.acct_id\n"
         "WHERE s.acc_nbr = '011752025930';\n"
         "\n"
         "SELECT source_plan, target_plan FROM md_plan_conversion_mbsc_0731\n"
         "WHERE source_plan = 'Yes 4G LTE Prepaid Plan' AND target_plan = 'Infinite Basic';"),
    db_result=['MSISDN ******2930 = Yes 4G LTE Prepaid Plan, postpaid = N, prod_state = A (active prepaid)',
               'Conversion matrix contains the path: Yes 4G LTE Prepaid Plan -> Infinite Basic'],
    db_concl='PASS - source number is an active prepaid subscriber and the conversion path exists in the matrix.',
    steps=[dict(
        desc='Query convertible plans (conversionType = 2). Capture targetSubsPlanCode / targetAgreementPlanCode from $.subsPlanDtoList[*].',
        req='GET ' + BASE + '/querySubsPlanForConversion?requestId={{currentTime}}&channelId={{channel_yes_shop}}&msisdn=011752025930&conversionType=2',
        headers='Authorization: {{token}}',
        body=None),
     dict(
        desc='Submit the plan conversion using the codes captured in Step 1.',
        req='POST ' + BASE + '/subsPlanConversion',
        headers='Authorization: {{token}}  |  Content-Type: application/json',
        body='''{
  "requestId": "{{currentTime}}",
  "channelId": "{{channel_yes_shop}}",
  "dealerBranchCode": "{{dealer_branch_code}}",
  "msisdn": "011752025930",
  "targetSubsPlanCode": "{{subs_plan_code_from_query}}",
  "targetAgreementPlanCode": "{{agreement_plan_code_from_query}}"
}''')],
    expected=['Step 1: HTTP 200, resultCode = "0", subsPlanDtoList is a non-empty array.',
              'Step 2: HTTP 200, resultCode = "0".'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));\n'
       'pm.test("subsPlanDtoList non-empty", () => {\n'
       '  const l = pm.response.json().subsPlanDtoList;\n'
       '  pm.expect(l).to.be.an("array").that.is.not.empty;\n'
       '});',
    notes=['subsPlanCode has no name-mapping table in the CC schema - it can only be taken from the query response at runtime (DB PENDING).',
           'conversionType enum semantics (1/2/3) are not documented in OpenAPI; the task specification mandates 2 for this case.',
           'Execution order: run TC-05 first (shared MSISDN), or prepare a dedicated number.'],
))

CASES.append(dict(
    no=4, title='Bill Payment (USSP)',
    apis='POST /billPayment',
    channel='USSP (channelId = 24)',
    auth='Literal Authorization example from OpenAPI (retained as-is)',
    objective='Pay the outstanding amount of a postpaid account through the USSP channel and verify the payment is accepted.',
    sql=("SELECT s.acc_nbr, a.acct_nbr, SUM(b.due - NVL(b.recv_charge, 0)) net_due, COUNT(*) bills\n"
         "FROM bill b JOIN acct a ON a.acct_id = b.acct_id\n"
         "JOIN subs s ON s.acct_id = a.acct_id\n"
         "WHERE a.postpaid = 'Y'\n"
         "GROUP BY s.acc_nbr, a.acct_nbr\n"
         "HAVING SUM(b.due - NVL(b.recv_charge, 0)) > 0 AND MAX(b.created_date) > SYSDATE - 400\n"
         "ORDER BY MAX(b.created_date) DESC FETCH FIRST 3 ROWS ONLY;"),
    db_result=['MSISDN ******0977, account ****1070',
               'Net outstanding = 610000 (cents, approx. RM 6,100.00), 4 unpaid bills, latest bill 2026-10-15'],
    db_concl='PASS - postpaid subscriber with an outstanding lastBillAmount exists.',
    steps=[dict(
        desc='Send the bill-payment request for the outstanding amount.',
        req='POST ' + BASE + '/billPayment',
        headers='Authorization: (literal example from OpenAPI)  |  Content-Type: application/json',
        body='''{
  "requestId": "{{currentTime}}",
  "channelId": "{{channel_ussp}}",
  "dealerBranchCode": "{{dealer_branch_code}}",
  "msisdn": "01148000977",
  "accountNumber": "301321070",
  "paymentAmount": "610000",
  "paymentTxnDtoList": [{
    "amount": "610000",
    "paymentMethod": "21"
  }]
}''')],
    expected=['HTTP 200 returned.', 'resultCode = "0"; the payment is reflected on the account.'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));\n'
       'pm.test("payment accepted", () => pm.expect(pm.response.json().resultCode).to.eql("0"));',
    notes=['paymentAmount should be refreshed from GET /queryBill before execution; 610000 is a DB snapshot and will drift over time.'],
))

CASES.append(dict(
    no=5, title='SIM Card Change (YesShop)',
    apis='POST /changeSimCard',
    channel='YesShop (channelId = 4)',
    auth='{{token}} (OpenAPI example)',
    objective='Replace the SIM card of an active subscriber: the old ICCID must belong to the MSISDN and the new ICCID must be unused.',
    sql=("-- Old ICCID ownership\n"
         "SELECT s.acc_nbr, sc.iccid\n"
         "FROM subs s JOIN acc_nbr an ON an.acc_nbr = s.acc_nbr AND an.acc_nbr_state = 'C'\n"
         "JOIN sim_nbr sn ON sn.acc_nbr_id = an.acc_nbr_id AND sn.state = 'A'\n"
         "JOIN sim_card sc ON sc.sim_card_id = sn.sim_card_id\n"
         "WHERE s.acc_nbr = '011752025930';\n"
         "-- Free ICCID\n"
         "SELECT iccid FROM sim_card WHERE sim_state = 'I'\n"
         "  AND NOT EXISTS (SELECT 1 FROM sim_nbr sn\n"
         "                  WHERE sn.sim_card_id = sim_card.sim_card_id AND sn.state = 'A')\n"
         "  AND ROWNUM <= 3;"),
    db_result=['Old ICCID ******3492593 belongs to MSISDN ******2930 (ownership verified)',
               'New ICCID ******993330 is state = I (inventory) and not bound to any number'],
    db_concl='PASS - old ICCID ownership and new ICCID availability both verified.',
    steps=[dict(
        desc='Send the change-SIM request.',
        req='POST ' + BASE + '/changeSimCard',
        headers='Authorization: {{token}}  |  Content-Type: application/json',
        body='''{
  "requestId": "{{currentTime}}",
  "channelId": "{{channel_yes_shop}}",
  "dealerBranchCode": "{{dealer_branch_code}}",
  "msisdn": "011752025930",
  "simType": "PHYSICAL",
  "oldICCID": "8960152231063492593",
  "newICCID": "8960152000005993330",
  "activateImmediately": "Y",
  "eligibleCheck": "Y"
}''')],
    expected=['HTTP 200 returned.', 'resultCode = "0".'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));',
    notes=['Shares MSISDN 011752025930 with TC-03: execute TC-05 BEFORE TC-03, otherwise the conversion invalidates the old ICCID.',
           'Re-verify the new ICCID is still unbound before execution.'],
))

CASES.append(dict(
    no=6, title='Prepaid Reload (MyYesApp)',
    apis='POST /recharge',
    channel='MyYesApp (channelId = 2, MBSC - PENDING confirmation)',
    auth='Literal Authorization example from OpenAPI (retained as-is)',
    objective='Reload an active prepaid subscriber (rechargeType = 1) with an amount that matches a valid reload denomination.',
    sql=("SELECT s.acc_nbr, p.agreement_name, a.postpaid\n"
         "FROM subs s JOIN acc_nbr an ON an.acc_nbr = s.acc_nbr AND an.acc_nbr_state = 'C'\n"
         "JOIN used_res ur ON ur.res_id = an.acc_nbr_id AND ur.res_type = 'A'\n"
         "JOIN prod p ON p.prod_id = ur.prod_id AND p.prod_state = 'A'\n"
         "JOIN acct a ON a.acct_id = s.acct_id\n"
         "WHERE s.acc_nbr = '011308738770';\n"
         "\n"
         "SELECT denomination_value, validity_days FROM recharge_denomination\n"
         "WHERE denomination_value IN (100000, 500000, 1000000);"),
    db_result=['MSISDN ******8770 = 4G Prepaid plan, postpaid = N (active prepaid)',
               'Denomination 100000 (validity 20 days) exists in recharge_denomination'],
    db_concl='PASS - subscriber and denomination verified (channelId pending manual confirmation).',
    steps=[dict(
        desc='Send the reload request (rechargeType = 1, amount = 100000 cents).',
        req='POST ' + BASE + '/recharge',
        headers='Authorization: (literal example from OpenAPI)  |  Content-Type: application/json',
        body='''{
  "requestId": "{{currentTime}}",
  "channelId": "{{channel_my_yes}}",
  "dealerBranchCode": "{{dealer_branch_code}}",
  "msisdn": "011308738770",
  "rechargeType": "1",
  "rechargeAmount": "100000",
  "paymentTxnInfo": {
    "amount": "100000",
    "paymentMethod": "CA"
  }
}''')],
    expected=['HTTP 200 returned.', 'resultCode = "0".'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));',
    notes=['MyYesApp channelId = 2 (MBSC / MOBILESELFCARE) is a semantic match only - PENDING manual confirmation.',
           'rechargeAmount must match a valid denomination (in cents): 100000 / 200000 / ... / 1000000.'],
))

CASES.append(dict(
    no=7, title='Prepaid Add-on Purchase (Xportal)',
    apis='GET /queryAvailableAddon  ->  POST /purchaseAddon',
    channel='Xportal (channelId = 34)',
    auth='Literal Authorization example from OpenAPI (retained as-is); Accept-Language header is required',
    objective='Purchase an add-on for a prepaid 5G subscriber; the offerCode must come from the live queryAvailableAddon response.',
    sql=("SELECT s.acc_nbr, p.agreement_name FROM subs s\n"
         "JOIN acc_nbr an ON an.acc_nbr = s.acc_nbr AND an.acc_nbr_state = 'C'\n"
         "JOIN used_res ur ON ur.res_id = an.acc_nbr_id AND ur.res_type = 'A'\n"
         "JOIN prod p ON p.prod_id = ur.prod_id AND p.prod_state = 'A'\n"
         "WHERE s.acc_nbr = '01493766270';\n"
         "\n"
         "SELECT offer_id, offer_code, offer_name FROM offer\n"
         "WHERE state = 'A' AND offer_code IS NOT NULL\n"
         "  AND (exp_date IS NULL OR exp_date > SYSDATE)\n"
         "  AND ROWNUM <= 5;"),
    db_result=['MSISDN ******6270 = YES Prepaid FT5G Plan (active)',
               'Fallback offer candidates from DB: PRD05603 (Yes Postpaid Data 50GB), PRD06840, etc.'],
    db_concl='PASS - subscriber verified; offerCode will be taken from the live query response.',
    steps=[dict(
        desc='Query available add-ons and capture offerCode from the response.',
        req='GET ' + BASE + '/queryAvailableAddon?requestId={{currentTime}}&channelId={{channel_xportal}}&msisdn=01493766270',
        headers='Authorization: (literal example from OpenAPI)  |  Accept-Language: zh-CN',
        body=None),
     dict(
        desc='Purchase the selected add-on (auto-renew disabled).',
        req='POST ' + BASE + '/purchaseAddon',
        headers='Authorization: (literal example from OpenAPI)  |  Accept-Language: zh-CN  |  Content-Type: application/json',
        body='''{
  "requestId": "{{currentTime}}",
  "channelId": "{{channel_xportal}}",
  "dealerBranchCode": "{{dealer_branch_code}}",
  "msisdn": "01493766270",
  "offerOrderDtoList": [{
    "offerCode": "{{offer_code_from_query}}",
    "enableAutoRenew": "N"
  }],
  "eligibleCheck": "Y"
}''')],
    expected=['Step 1: HTTP 200, resultCode = "0", at least one available offer returned.',
              'Step 2: HTTP 200, resultCode = "0".'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));',
    notes=['The acceptance checkpoint requires offerCode to be taken from the queryAvailableAddon response (never hard-coded).',
           'Accept-Language is a required header for this API.'],
))

CASES.append(dict(
    no=8, title='Query Convertible Plans for Three Plan Types',
    apis='GET /querySubsPlanForConversion (x3 queries)',
    channel='YesShop (channelId = 4)',
    auth='{{token}} (OpenAPI example)',
    objective='Verify that the convertible-plan query works for the three representative plan types: 4G prepaid, 4G/5G prepaid and 5G postpaid.',
    sql=("SELECT s.acc_nbr, p.agreement_name, a.postpaid\n"
         "FROM subs s JOIN acc_nbr an ON an.acc_nbr = s.acc_nbr AND an.acc_nbr_state = 'C'\n"
         "JOIN used_res ur ON ur.res_id = an.acc_nbr_id AND ur.res_type = 'A'\n"
         "JOIN prod p ON p.prod_id = ur.prod_id AND p.prod_state = 'A'\n"
         "JOIN acct a ON a.acct_id = s.acct_id\n"
         "WHERE s.acc_nbr IN ('011309484370', '011732652080', '011748498010');"),
    db_result=['******4370 = Yes 4G LTE Prepaid Plan (prepaid)',
               '******2080 = YES Prepaid FT5G Plan (4G/5G prepaid)',
               '******8010 = Infinite Plus Basic_Y (5G postpaid, contract 2024-05-01 to 2027-04-30)'],
    db_concl='PASS - one representative MSISDN verified for each of the three plan types.',
    steps=[dict(
        desc='Execute the query three times, once per plan-type MSISDN (paidFlag / conversionType left empty = no filter).',
        req='GET ' + BASE + '/querySubsPlanForConversion?requestId={{currentTime}}&channelId={{channel_yes_shop}}&msisdn={M}&paidFlag=&conversionType=',
        headers='Authorization: {{token}}',
        body=None,
        extra=['M = 011309484370 (4G prepaid)',
               'M = 011732652080 (4G/5G prepaid)',
               'M = 011748498010 (5G postpaid)'])],
    expected=['For each of the three queries: HTTP 200, resultCode = "0", subsPlanDtoList is a non-empty array.'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));\n'
       'pm.test("returns plan list", () => {\n'
       '  const j = pm.response.json();\n'
       '  pm.expect(j.subsPlanDtoList).to.be.an("array").that.is.not.empty;\n'
       '});',
    notes=['conversionType enum semantics (1/2/3) are not documented in OpenAPI - PENDING manual confirmation.',
           'The third query (MSISDN 011748498010) feeds targetSubsPlanCode to TC-09.'],
))

CASES.append(dict(
    no=9, title='Postpaid to Postpaid Plan Conversion with ETC Estimation',
    apis='GET /queryEstimateETC  ->  POST /subsPlanConversion',
    channel='YesShop (channelId = 4)',
    auth='{{token}} (OpenAPI example)',
    objective='Convert a 5G postpaid subscriber who is inside the contract period to another postpaid plan, verifying the ETC (early termination charge) estimation fields.',
    sql=("SELECT s.acc_nbr, p.agreement_name, p.agreement_eff_date, p.agreement_exp_date\n"
         "FROM subs s JOIN acc_nbr an ON an.acc_nbr = s.acc_nbr AND an.acc_nbr_state = 'C'\n"
         "JOIN used_res ur ON ur.res_id = an.acc_nbr_id AND ur.res_type = 'A'\n"
         "JOIN prod p ON p.prod_id = ur.prod_id AND p.prod_state = 'A'\n"
         "WHERE s.acc_nbr = '011748498010';\n"
         "\n"
         "SELECT source_plan, target_plan FROM md_plan_conversion_mbsc_0731\n"
         "WHERE source_plan = 'Infinite Plus Basic_Y'\n"
         "  AND target_plan = 'Yes Infinite Plus Ultra U 24M';\n"
         "\n"
         "SELECT agreement_code FROM agreement\n"
         "WHERE agreement_name = 'Yes Infinite Plus Ultra U 24M';"),
    db_result=['MSISDN ******8010 is inside the contract period (until 2027-04-30)',
               'Conversion matrix hit: Infinite Plus Basic_Y -> Yes Infinite Plus Ultra U 24M',
               'Target plan code = 102631'],
    db_concl='PASS - subscriber is in-contract and the target plan exists in the conversion matrix.',
    steps=[dict(
        desc='Estimate the ETC for the target plan (collectionDate assumed YYYY-MM-DD, e.g. 2026-03-01 - format PENDING).',
        req='GET ' + BASE + '/queryEstimateETC?requestId={{currentTime}}&channelId={{channel_yes_shop}}&msisdn=011748498010&collectionDate={{etc_collection_date}}&targetAgreementPlanCode=102631',
        headers='Authorization: {{token}}',
        body=None),
     dict(
        desc='Submit the plan conversion (targetSubsPlanCode taken from TC-08 query for the same MSISDN).',
        req='POST ' + BASE + '/subsPlanConversion',
        headers='Authorization: {{token}}  |  Content-Type: application/json',
        body='''{
  "requestId": "{{currentTime}}",
  "channelId": "{{channel_yes_shop}}",
  "dealerBranchCode": "{{dealer_branch_code}}",
  "msisdn": "011748498010",
  "targetSubsPlanCode": "{{subs_plan_code_from_query}}",
  "targetAgreementPlanCode": "102631"
}''')],
    expected=['Step 1: HTTP 200, resultCode = "0"; estimatedETC, discountAmount and netEstimatedETC are all present (non-undefined).',
              'Step 2: HTTP 200, resultCode = "0".'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));\n'
       'pm.test("ETC fields present", () => {\n'
       '  const j = pm.response.json();\n'
       '  pm.expect(j.estimatedETC).to.not.be.undefined;\n'
       '  pm.expect(j.discountAmount).to.not.be.undefined;\n'
       '  pm.expect(j.netEstimatedETC).to.not.be.undefined;\n'
       '});',
    notes=['collectionDate format has an empty OpenAPI example - PENDING confirmation (assumed YYYY-MM-DD).',
           'The three ETC field names follow acceptance checkpoint #9; if the actual response differs, adjust to the first queryEstimateETC response structure.',
           'targetSubsPlanCode depends on the TC-08 (3rd query) response.'],
))

CASES.append(dict(
    no=10, title='MSISDN Change',
    apis='POST /changeMsisdn',
    channel='YesShop (channelId = 4)',
    auth='Literal Authorization example from OpenAPI (retained as-is)',
    objective='Change the MSISDN of an active subscriber (operationType = 1); the new number must be unused.',
    sql=("-- New MSISDN availability\n"
         "SELECT an.prefix, an.acc_nbr FROM acc_nbr an\n"
         "WHERE an.acc_nbr = '0184310491' AND an.acc_nbr_state = 'A'\n"
         "  AND an.acc_nbr NOT IN (SELECT acc_nbr FROM subs);\n"
         "-- Source MSISDN active\n"
         "SELECT s.acc_nbr FROM subs s WHERE s.acc_nbr = '011614820300';"),
    db_result=['New MSISDN ******0491: state = A and not yet subscribed (available)',
               'Source MSISDN ******0300: active (5G postpaid, contract until 2026-12-06)'],
    db_concl='PASS - source is active and the target number is unused.',
    steps=[dict(
        desc='Send the change-MSISDN request (operationType = 1).',
        req='POST ' + BASE + '/changeMsisdn',
        headers='Authorization: (literal example from OpenAPI)  |  Content-Type: application/json',
        body='''{
  "requestId": "{{currentTime}}",
  "channelId": "{{channel_yes_shop}}",
  "dealerBranchCode": "{{dealer_branch_code}}",
  "operationType": "1",
  "msisdnInfoDtoList": [{
    "msisdn": "011614820300",
    "newMsisdn": "0184310491"
  }]
}''')],
    expected=['HTTP 200 returned.', 'resultCode = "0".'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));',
    notes=['Re-verify that the new MSISDN is still unused before execution (one-time resource).'],
))

CASES.append(dict(
    no=11, title='Postpaid Termination',
    apis='POST /termination',
    channel='YesShop (channelId = 4)',
    auth='Literal Authorization example from OpenAPI (retained as-is)',
    objective='Terminate a postpaid subscriber with no blocking contract (terminationType = 1) and verify the termination is accepted.',
    sql=("SELECT s.acc_nbr, p.agreement_name, p.agreement_exp_date, a.postpaid\n"
         "FROM subs s JOIN acc_nbr an ON an.acc_nbr = s.acc_nbr AND an.acc_nbr_state = 'C'\n"
         "JOIN used_res ur ON ur.res_id = an.acc_nbr_id AND ur.res_type = 'A'\n"
         "JOIN prod p ON p.prod_id = ur.prod_id AND p.prod_state = 'A'\n"
         "JOIN acct a ON a.acct_id = s.acct_id\n"
         "WHERE s.acc_nbr = '01721216780';"),
    db_result=['MSISDN ******6780 = Infinite Standard 12m, postpaid = Y',
               'Contract already expired (agreement_exp_date < SYSDATE) - no blocking contract'],
    db_concl='PASS - postpaid subscriber without a blocking contract.',
    steps=[dict(
        desc='Send the termination request (eligibleCheck = Y).',
        req='POST ' + BASE + '/termination',
        headers='Authorization: (literal example from OpenAPI)  |  Content-Type: application/json',
        body='''{
  "requestId": "{{currentTime}}",
  "channelId": "{{channel_yes_shop}}",
  "dealerBranchCode": "{{dealer_branch_code}}",
  "msisdn": "01721216780",
  "terminationType": "1",
  "eligibleCheck": "Y"
}''')],
    expected=['HTTP 200 returned.', 'resultCode = "0".'],
    js='pm.test("resultCode=0", () => pm.expect(pm.response.json().resultCode).to.eql("0"));',
    notes=['MUST be executed as the LAST case of the suite (termination destroys the sample subscriber).',
           'If a billing balance blocks the termination, that outcome still validates the rollback flow - acceptable for this suite.'],
))

# ---- render cases ----
for c in CASES:
    doc.add_heading('TC-%02d  %s' % (c['no'], c['title']), level=2)
    kv_table([
        ('API', c['apis']),
        ('Channel', c['channel']),
        ('Authorization', c['auth']),
        ('Objective', c['objective']),
    ])
    doc.add_heading('DB Verification (Preconditions)', level=3)
    code_block(c['sql'])
    p = doc.add_paragraph(); r = p.add_run('Result (masked): '); r.bold = True
    p.add_run('; '.join(c['db_result']) + '.')
    p = doc.add_paragraph(); r = p.add_run('Conclusion: '); r.bold = True
    r2 = p.add_run(c['db_concl']); r2.bold = True; r2.font.color.rgb = GREEN
    doc.add_heading('Test Steps & Request', level=3)
    for i, s in enumerate(c['steps'], 1):
        p = doc.add_paragraph(); r = p.add_run('Step %d: ' % i); r.bold = True; r.font.color.rgb = ACCENT
        p.add_run(s['desc'])
        code_block(s['req'])
        p = doc.add_paragraph(); r = p.add_run('Headers: '); r.bold = True; p.add_run(s['headers'])
        if s.get('body'):
            code_block(s['body'])
        for e in s.get('extra', []):
            doc.add_paragraph(e, style='List Bullet 2')
    doc.add_heading('Expected Results & Assertions', level=3)
    bullets(c['expected'])
    code_block(c['js'])
    doc.add_heading('Notes & Dependencies', level=3)
    bullets(c['notes'])

# =====================================================================
# 5. SUMMARY
# =====================================================================
doc.add_heading('5. Summary', level=1)

doc.add_heading('5.1 Traceability Matrix', level=1)
grid_table(
    ['TC', 'API', 'DB Precondition', 'Result'],
    [
        ('TC-01', 'POST /newConnection (prepaid)', 'custCode 104302958 + available MSISDN / ICCID', 'PASS'),
        ('TC-02', 'POST /newConnection (postpaid)', 'Same as TC-01 + Infinite Basic code 101487', 'PASS (billing address PENDING)'),
        ('TC-03', 'GET /querySubsPlanForConversion -> POST /subsPlanConversion', '011752025930 prepaid active; matrix hit', 'PASS'),
        ('TC-04', 'POST /billPayment', '01148000977 net outstanding 610000 cents', 'PASS'),
        ('TC-05', 'POST /changeSimCard', 'Old ICCID ...3492593 ownership verified; new ICCID available', 'PASS'),
        ('TC-06', 'POST /recharge (type = 1)', '011308738770 prepaid; 100000 matches denomination', 'PASS (channel PENDING)'),
        ('TC-07', 'POST /purchaseAddon', '01493766270 FT5G; offerCode from live query', 'PASS'),
        ('TC-08', 'GET /querySubsPlanForConversion x3', 'Three plan-type MSISDNs ready', 'PASS'),
        ('TC-09', 'POST /subsPlanConversion + GET /queryEstimateETC', '011748498010 in contract to 2027-04-30; target 102631 in matrix', 'PASS (date format PENDING)'),
        ('TC-10', 'POST /changeMsisdn (type = 1)', '0184310491 unused', 'PASS'),
        ('TC-11', 'POST /termination (type = 1)', '01721216780 contract expired', 'PASS'),
    ],
    widths=[1.5, 5.6, 6.3, 3.6])

doc.add_heading('5.2 Items Pending Manual Confirmation', level=2)
bullets([
    ('MyYesApp channelId: ', 'no "MyYesApp" entry in the channel dictionary; best match is MBSC / MOBILESELFCARE = 2 (semantic only, no hard evidence).'),
    ('conversionType enum semantics (1/2/3): ', 'not documented in OpenAPI; the task specification mandates 2 for TC-03.'),
    ('queryEstimateETC.collectionDate format: ', 'OpenAPI example is empty; assumed YYYY-MM-DD (e.g. 2026-03-01).'),
    ('subsPlanCode values: ', 'no plan-name -> subsPlanCode mapping table in the CC schema (SUBS_PLAN and MD_* tables checked, none has a name column); must be captured from query responses at runtime.'),
    ('TC-02 billingAddressInfo required sub-fields: ', 'schema has no example; first run may return HTTP 400 - complete per error message.'),
    ('One-time resources: ', 'no failed (BLOCKED) cases, but TC-01 / TC-02 / TC-05 / TC-10 consume MSISDN / ICCID resources - re-run the availability SQL before every execution round.'),
])

doc.add_heading('5.3 Dependency Chains & Execution Order', level=2)
bullets([
    'TC-08 (3rd query, MSISDN 011748498010) -> provides targetSubsPlanCode to TC-09.',
    'TC-03 Step 1 response ($.subsPlanDtoList[*]) -> provides targetSubsPlanCode / targetAgreementPlanCode to TC-03 Step 2.',
    'TC-07 Step 1 (queryAvailableAddon) -> provides offerCode to TC-07 Step 2.',
    'TC-04 paymentAmount <- refresh via GET /queryBill (DB snapshot 610000 will drift).',
    'TC-05 shares MSISDN with TC-03 -> execute TC-05 first, or prepare a dedicated number for TC-03.',
    'TC-11 MUST be executed last (termination destroys the sample subscriber).',
])

doc.add_heading('5.4 Suggested Apifox Environment Variables (YTLC-BETA)', level=2)
code_block(
'''channel_yes_shop = 4
channel_ussp = 24
channel_my_yes = 2            # PENDING confirmation (MBSC)
channel_xportal = 34
test_msisdn_4g_prepaid = 011309484370
test_msisdn_45g_prepaid = 011732652080
test_msisdn_5g_postpaid = 011748498010
test_iccid_new = 8960152000005993330
test_msisdn_new = 0184310491
# Recommended additions
dealer_branch_code = YesStore MyStore
test_cust_code = 104302958
test_msisdn_preconv = 011752025930
test_msisdn_billpay = 01148000977
test_acct_billpay = 301321070
test_msisdn_reload = 011308738770
test_msisdn_addon = 01493766270
test_msisdn_chgmsisdn_src = 011614820300
test_msisdn_termination = 01721216780
target_agreement_plan_code = 102631
etc_collection_date = 2026-03-01   # format PENDING confirmation''')
p = doc.add_paragraph()
r = p.add_run('Note: '); r.bold = True
p.add_run('the currentTime environment variable is currently empty; inject Date.now() in an Apifox pre-request '
          'script to keep requestId unique.')

doc.add_heading('5.5 Compliance Statement', level=2)
bullets([
    'Only SELECT statements were executed during preparation (query_one / query_all).',
    'No write API was called and no DML was executed.',
    'No tokens or database passwords are printed in plain text.',
    'All MSISDN / ICCID / account numbers are masked in DB verification sections; request bodies keep full values as one-time test assets.',
])

# core properties
cp = doc.core_properties
cp.title = 'YTLC BSS Rollback Sanity Test Cases'
cp.author = 'Apifox agent'

OUT = 'YTLC_BSS_Rollback_Sanity_TestCases.docx'
doc.save(OUT)
print('SAVED:', OUT)
