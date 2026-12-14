# -*- coding: utf-8 -*-
"""Agent-3: append TC-04/TC-06 findings to shared_brain.md + task_progress.md."""
import os, sys
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.brain import append_brain, update_progress

append_brain(
    "[TC-04] ✅ 复跑 PASS paymentId=1182257765 + ❌ S-DAT-00021 避坑：bill 污染行撑爆 auto 金额 (Agent-3)",
    r"""
- **结果**: TC-04 复跑 PASS。Run 1 (amount=auto) FAIL 9999/S-DAT-00021 Update error；
  Run 2 重发即 SUCCESS paymentId=1182257765，payment 表落库 + bill.recv_charge 落账双闭环。
- **根因（新知, S-DAT-00021 ≠ 服务端全面故障）**: acct 301321070 的 bill 表存在污染行
  bill_id=1175451352, recv_charge=-61012200000000（天文数字负值），runbook auto 模式
  SUM(due-recv_charge) 被撑爆成 61012200610000，服务端对该量级写账直接 Update error。
- **处方**: 遇 S-DAT-00021 先别定性环境故障，用 kit.db 逐行查 bill：
  `SELECT b.bill_id,b.due,b.recv_charge FROM bill b JOIN acct a ON a.acct_id=b.acct_id
  WHERE a.acct_nbr=:1 ORDER BY b.bill_id`，取健康行 outstanding 作 paymentAmount 重发。
- **环境遗留**: 污染行仍在（本轮付款后 recv_charge 增至 -61012300000000，且落账挂在
  污染行而非健康行，服务端账务分配行为）。该账号后续轮次勿再用 amount=auto。
- **DB schema 备忘**: bill 无 state 列(ORA-00904)；有 payment 表（含 msisdn/时间戳）；
  payment_his/recv_payment/payment_log 不存在(ORA-00942)。
- **探针存档**: _tools/tc04_retry_probe.py（查行+重发一体）、tc04_verify_db.py、tc04_verify_payment.py。
- **报告**: v26_postrollback/TC-04_report.md
""")

append_brain(
    "[TC-06] ✅ 复跑 PASS：011308738770 余额 8.00→10.00 (+RM2.00) (Agent-3)",
    r"""
- **结果**: TC06_recharge.py 原版一次通过。Step1 queryReloadList rc=0 共 12 档面额；
  Step2 recharge rc=0，balanceBefore=8.00 / balanceAfter=10.00 / rechargeAmount=2.00，
  expDate 前后一致（30-10-2026，充值不重置有效期）。
- **结论**: 支付/充值域（billPayment/recharge/queryReloadList）本轮健康，未受
  S-DAT-00020/00021 订阅数据层故障波及。
- **副作用交接**: 011308738770 现余额 10.00（每轮 +2.00 累加），下一轮断言基线注意。
- **报告**: v26_postrollback/TC-06_report.md
""")

update_progress("TC-04", "PASS",
                "paymentId=1182257765; Run1 auto 被 bill 污染行(1175451352, recv=-6.1e13)撑爆致 S-DAT-00021, 取健康行 10000 重发通关; 勿再对该账号用 auto")
update_progress("TC-06", "PASS",
                "011308738770 balanceAfter=10.00 (8.00+2.00), expDate 不变; 一次通过; 号码余额基线已+2")

print("brain updated OK")
