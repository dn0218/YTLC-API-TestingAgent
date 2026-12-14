---
id: playbook.querymsisdnlist-defects
domain: playbook
access_mode: read
source_files:
  - INDEX.md#queryMsisdnList缺陷索引
  - apis/queryMsisdnList/RETEST_REPORT_R2.md
  - apis/queryMsisdnList/Retest_Guide.md
  - apis/queryMsisdnList/history.json
keywords: [queryMsisdnList, DEF-1, DEF-2, DEF-3, 渠道组织, UNION_ORG_POOL, 镜像划拨, 定点释放, 1007, 1001]
freshness: stable (随修复部署更新，验收口径 Retest_Guide §5)
updated: 2026-12-11
---

# 处方：queryMsisdnList 号码列表查询 + 缺陷档案（7193-R2 矩阵）

## 接口速查

- GET；信封 `{"res_code":"00000","result":{"resultCode","resultMsg","msisdnDtoList"}}`。
- **channelId 必传**（缺→1001 Insufficient parameters，DEF-3）。
- `dealerBranchCode`：叶节点 ORG_CODE 才生效（A77820002MN→63656）；非叶节点→空列表。
- 常用渠道映射：ch4=YESS→org 41668；ch24=USSP→41670；ch2=MBSC 本环境无映射组织。
- SQL 归因：POOL_ONLY=`16gtg8h6s5wm1`；UNION_ORG_POOL=`1m0f0qtpsz7xm`（组织段优先+池补足）；ORG_ONLY=`ckw084pz96t5m`（dealer+commonPoolFlag=N）。
- **副作用**：返回号码被软锁 T（出现在 CC/CC2，CRM 侧未见）→ teardown 必须按号码清单定点释放。

## 缺陷档案（R2 重测实证）

### DEF-1（高）渠道组织查询分支缺失
config=Y 仅传 channelId 时实走 POOL_ONLY：渠道映射 org（41668）划拨库存 0/3 被消费（渠道腿缺席）；UNION_ORG_POOL 仅绑定 dealer 解析的单一 org（63656），channelId 未转换为 org 加入 UNION → SCN-A1 FAIL（R8 独立复核一致）。

### DEF-2（高）QUERY_BY_CHANNEL_ID 开关疑似未接线
Y/N 下 SCN-A1↔B1、A2↔B2 的 SQL 归因/组织消费/返回结构完全一致；配置读取链路存在（V$SQL 1c6p60s7mj2pb）但**不影响分支** → 研发排查 `if (Y)` 分支写反/遗漏。

### DEF-3（中）channelId 必传拦截
仅 dealerBranchCode 不传 channelId → 1001；业务矩阵 A3/B3 无法执行 → 待产品确认合理约束 or Bug。

### 误判纠正（R1 → R2）
R1"渠道/网点维度完全失效"**结论错误**。根因：服务端实读 **CRM.ACC_NBR**（762 万行），R1 划拨只写 CC/CC2 → 服务"看不见"。R7 铁证：三 schema 镜像划拨后网点维度精准出号（组织段优先+池补足）。教训固化在 common/db_helper.py 模块头 + kb/schema/README 铁律。

### 非缺陷但易踩

- `1007 The channel and dealer do not match`：渠道-网点归属校验（R3 新发现，非缺陷）。
- 不足语义：commonPoolFlag=N + dealer → ORG_ONLY 不补池（X3：池 5 缺时返回 3/5）——S3"不足语义"歧义待产品裁定。

## 验收流程（修复部署后）

1. ch2 金丝雀 30s（无二层映射渠道应报错/分流，验证 00643 路径已部署）。
2. 按 `apis/queryMsisdnList/Retest_Guide.md` §5 跑全套 9 场景（pytest）。
3. 判定口径：SCN-A1 渠道腿 3/3 出号 & config 开关 Y/N 行为分化 → DEF-1/2 关闭。
