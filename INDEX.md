```
Apifox agent/
├── index.md                       ← 本文件（知识库索引 / 历史判断入口）
├── agent_sop.md                   ← AI 测试 SOP（六步标准流程）
├── common/                        ← 公共执行层
│   ├── runner.py                  ← 请求封装（自动注入 token/requestId/channelId；biz_code 信封适配）
│   ├── asserts.py                 ← 四级断言（HTTP/业务码/字段/DB；biz. 前缀路径 + detail_exists/detail_field）
│   ├── concurrent.py              ← 并发执行器（barrier 齐发 / burst 突发 / 终态轮询）
│   ├── history.py                 ← history.json 追加写入（带锁）
│   ├── db_helper.py               ← QUERY_BY_CHANNEL_ID 配置读写 + ACC_NBR 探针（⚠ 模块头含"服务读 CRM.ACC_NBR"关键教训）
│   ├── cache_refresher.py         ← evictNode 缓存刷新封装（crm_auth authed_post 唯一通道）
│   └── data_builder.py            ← ⚠ 已过时标记：只写 CC 的 R1 遗留划拨器，勿直接复用（现行=三 schema 镜像划拨）
├── apis/                          ← 单接口测试（每接口一目录）
│   ├── setAutoReload/             ← 修改自动充值属性（任务单7193主角）
│   │   ├── config.json            ← Schema/枚举/陷阱（含 TRUNK 实测错误码目录）
│   │   ├── test_cases.json        ← 24 条用例（A~E 五组，含实测 verdict/measured_trunk）
│   │   └── history.json           ← 执行历史（时间戳/请求/响应/结论）
│   └── queryMsisdnList/           ← 号码列表查询（QUERY_BY_CHANNEL_ID 配置矩阵）
│       ├── test_scenarios.py      ← 9 场景数据驱动套件（R2 业务矩阵 6 核心 + 3 抓虫；三 schema 镜像划拨/释放 + V$SQL 归因）
│       ├── payloads/params_template.json  ← 场景入参 single source of truth（含 env_facts 事实基准）
│       ├── RETEST_REPORT_R2.md    ← R2 重测报告（误判根因链 + 3 缺陷 + 抓虫三问）
│       ├── Retest_Guide.md        ← 修复验收手册（DEF-1/2/3 逐步验收口径）
│       └── history.json           ← 执行历史（R1 8 条 + R2 矩阵 9 条）
├── scenarios/                     ← 业务场景（跨接口编排）
│   ├── SCN-7193-01_concurrent_setAutoReload.json   ← 1~2s 并发漏补充属性（R1/R4 已复现）
│   ├── SCN-7193-02_finalstate_check.json           ← 终态一致性巡检（实测口径）
│   └── run.py                                      ← 场景入口（TRUNK 地址/信封适配/settle 轮询）
└── kit/ / _tools/runbooks/ / shared_brain.md 等    ← 既有资产（见旧 INDEX.md）
```


| 接口 | 方法 | 状态 | 目录 | 用例数 | PASS/FAIL | 最近结论 |
|---|---|---|---|---|---|---|
| setAutoReload | POST | **已有历史**（含实测缺陷档案） | `apis/setAutoReload/` | 24 | 10/1（终态口径 R1/R4 缺陷复现） | 2026-12-08 TRUNK 实测完成，缺陷窗口=异步落库 0.3~2s |
| queryMsisdnList | GET | **[已测-存在严重缺陷]**（DEF-1/DEF-2 高，DEF-3 中） | `apis/queryMsisdnList/` | 9 | 8/1（+2 BLOCKED，R2 矩阵口径） | 2026-12-09 R2 重测：网点维度生效+优先级正确；渠道组织分支缺失(DEF-1)；配置开关未接线(DEF-2)；channelId 必传(DEF-3)。**R1"维度完全失效"结论已推翻（误判根因=划拨写错 schema）** |
| queryAutoPaymentStatus | GET | 关联接口（复核用） | 复用 setAutoReload 场景 | - | - | autoType 必须数字 1/2/3（传 RELOAD 报 1011） |
| queryReloadList | GET | 关联接口（边界值来源） | 复用 setAutoReload 场景 | - | - | D 组用例数据源（金额边界未实测） |

### ⚠⚠⚠ queryMsisdnList 缺陷索引（R2 重测实证, 详见 RETEST_REPORT_R2.md / Retest_Guide.md）⚠⚠⚠

> **误判纠正**：R1 曾判"渠道/网点维度完全失效"——**结论错误**。根因：服务端实际读取 **CRM.ACC_NBR**（762 万行实表，V$SQL PARSING_SCHEMA=CRM），R1 划拨只写 CC/CC2 故服务"看不见"。R7 铁证：三 schema 镜像划拨后网点维度精准出号（组织段优先+池补足）。此教训已固化至 `common/db_helper.py` 模块头。

- **DEF-1（高）渠道组织查询分支缺失**：config=Y 仅传 channelId 时实走 POOL_ONLY，渠道映射 org（ch4=YESS→41668）划拨库存 0/3 被消费；UNION_ORG_POOL 仅绑定单一 org（dealer 解析的 63656），channelId 未转换为 org 加入 UNION → `SCN-A1 FAIL`，独立复核（R8）一致
- **DEF-2（高）QUERY_BY_CHANNEL_ID 开关疑似未接线**：Y/N 下 SCN-A1↔B1、A2↔B2 的 SQL 归因/组织消费/返回结构完全一致；配置读取链路存在（V$SQL 1c6p60s7mj2pb）但不影响分支 → 研发排查 `if (Y)` 分支写反/遗漏
- **DEF-3（中）channelId 必传拦截**：不传 channelId（仅 dealerBranchCode）→ 1001 Insufficient parameters，业务矩阵 A3/B3 无法执行 → 待产品确认合理约束 or Bug
- **生效部分（非缺陷）**：dealerBranchCode 按叶节点 ORG_CODE 解析（A77820002MN→63656，bind capture 实证）；UNION_ORG_POOL(1m0f0qtpsz7xm)=组织段优先+池段补足（X1: n=100/org3 → 前3+后97）；commonPoolFlag=N + dealer → ORG_ONLY(ckw084pz96t5m) 不补池（X3: 返回3/5）
- **环境差异提示**：本环境 ch2=MBSC 无 org_code 映射组织（业务环境=Enterprise-OPS/CC2 org 113359）；渠道分支是否在现场同样缺失需按 Retest_Guide.md §5 现场复测

### setAutoReload（修改自动充值属性）— [任务单 7193]（2026-12-08 TRUNK 实测校准）

- **环境**：YTLC-TRUNK `http://10.26.128.14:9097/api/transferRest`；测试号 `011480007902` / `011480004222`（基线均为 Y + type2 金额10，day 28/29）
- **响应信封**：`{"res_code":"00000","result":{"resultCode",...}}`，HTTP 恒 200，业务码取 `body.result.resultCode`
- **请求特征**：`enableFlag`(Y/N) + `msisdn` + `autoReloadDetailDtoList`（type 1/2/3 + 金额/日/天数）
- **关键状态切换**：`N → Y` 为缺陷触发点；**写操作落库异步 0.3~2s+**，Success ≠ 立即可见
  - `enableFlag`: 仅 `Y`/`N`（小写 `y` 归入 1001 拒绝，大小写敏感）
  - `autoReloadType`: `1`(低余额，**lowBalanceThreshold 必填**，缺则 1001) / `2`(固定日期，reloadDayofMonth **1-28**，越界 1011；不同 day 可多条，同 day 1016) / `3`(到期前，范围未探明)
  - `Y` 时明细必传且字段齐全（缺参数 1001；非法 type 归 1001；type 混用同请求 1015；跨请求 type 切换冲突 1014）
  - `N` 关闭：**裸 N（无明细字段）= 9999 NPE**；**N + `[]` 空数组 = 合法整体关闭**；N+带明细选择性关闭需完整字段且易撞 1013/1014，实用价值低
- **TRUNK 错误码目录（实测）**：9999 NPE / 1012 已开启撞未落库旧态 / 1013 未开启撞未落库旧态 / 1014 type 切换冲突 / 1015 type 混用 / 1016 day 重复 / 2034 事件单冲突（同号串行化）/ 1001 参数不足 / 1011 日越界
- **复核接口**：`queryAutoPaymentStatus?autoType=1`（必须数字；`RELOAD` 报 1011）
- **待人工确认**：type3 reloadDaysofExpire 范围、金额边界（queryReloadList）、type2 跨请求追加语义（P3 2034 证据）
- **缺陷档案**：`scenarios/SCN-7193-01_*.json` R1~R4；执行入口 `python -m scenarios.run SCN-7193-01 --msisdn 011480007902`
- **历史记录**：执行轨迹已入 `apis/setAutoReload/history.json`（场景号.轮次号）

### queryMsisdnList（号码列表查询）— [QUERY_BY_CHANNEL_ID 配置矩阵]（2026-12-09 R2 重测校准）

- **环境**：BSS transferRest `http://10.26.128.7:9097`；配置表 `cc2.config_item_param`（PARAM_CODE=QUERY_BY_CHANNEL_ID, SP_ID=101）；缓存刷新走 CRM Portal `10.26.128.13:9110` evictNode（`common/cache_refresher.py` 封装，凭据走 CRM_* 环境变量）
- **响应信封**：`{"res_code":"00000","result":{"resultCode","resultMsg","msisdnDtoList"}}`，业务码取 `result.resultCode`（网关层 res_code 成功="00000"）
- **映射机制（R2 实证，替代 R1 错误结论）**：
  - `channelId` → `CONTACT_CHANNEL.contact_channel_code` → `BFM_ORG.org_code`（Root 第二层）：ch4=YESS→41668、ch24=USSP→41670、ch2=MBSC 本环境无对应组织
  - `dealerBranchCode` → `BFM_ORG.ORG_CODE` **叶节点**组织：A77820002MN→63656（V$SQL_BIND_CAPTURE 实证；R1 的 49099=法人层属误判）
- **⚠ 服务端读取侧 = CRM.ACC_NBR**（裸表 ACC_NBR 以 CRM 解析；CC/CC2 为镜像副本且同步不保证）→ 组织库存划拨必须 **CC+CC2+CRM 三 schema 镜像**，T 锁释放必须三 schema 轮询+按号码清单定点（CRM 存量 T≈580 万为业务状态，禁批量 UPDATE）。实现见 `test_scenarios.py: allocate_org_stock/release_t_state`
- **SQL 归因**：POOL_ONLY=`16gtg8h6s5wm1` / UNION_ORG_POOL=`1m0f0qtpsz7xm`（ORG prio1+池 prio2, ORDER BY priority,randomValue）/ ORG_ONLY=`ckw084pz96t5m`（dealer+poolFlag=N）
- **副作用**：返回号码被软锁 T（出现在 CC/CC2，CRM 侧未见）→ teardown 自动释放；**channelId 必传**（缺失 1001）；`dealerBranchCode` 传非叶节点码返回空列表
- **测试基建**：`apis/queryMsisdnList/test_scenarios.py`（9 场景，含期望值口径 `expect_org_hit`）+ `Retest_Guide.md`（修复验收手册）；执行 `pytest apis/queryMsisdnList/test_scenarios.py -v`
- **历史记录**：`apis/queryMsisdnList/history.json`（R1 8 条 + R2 矩阵 9 条）

### 全局黄金规则（继承自 shared_brain.md，R2 修订）

1. Authorization 用 `{{token}}` 环境变量值（OpenAPI 字面量全 401）。
2. ~~`dealerBranchCode` 一律省略~~ **【已废止】**：R2 实证 dealerBranchCode 按叶节点 ORG_CODE 解析且被 UNION 分支消费；传真实叶节点网点码（如 A77820002MN）是激活网点维度的必要入参。
3. `requestId` 唯一（`gen_request_id()`）。
4. DB 只读复核；异步订单轮询终态（settle 4~5s + 1s 退避轮询）。**例外**：queryMsisdnList 维度验证需要受控写库存（三 schema 镜像划拨），必须台账式还原。
5. 一次性资源（MSISDN/ICCID）执行前预检；**setAutoReload 用后必须恢复基线**（N+[] 全关 → settle → Y+基线明细）。
6. **【新增】判定"服务能否看到数据"以服务实际读取 schema 为准**（V$SQL PARSING_SCHEMA + 同义词链），勿凭连接账号直觉。


### queryMsisdnList — R6 轮（2026-12-14，128.13 基准环境全量矩阵）

> **环境 SOP 正式变更**：基准环境=**10.26.128.13:9097**（crmapi:9084 承载，SQL 落点 `/web/crmapi/r13/logs/crmapi/crmapiSql.log`，DB_USER=**CRM2**）。**128.6 旧包不用于验收**（纯 channelId 不触发渠道腿）。库存划拨必须**四 schema 镜像**（CC/CC2/CRM/**CRM2**）。配置刷新=cc2.config_item_param 改值 + `evictNode`(128.13:9110, authed_post) + 回读自证。

- **矩阵结果（9 场景）**：A1/A2/B1/B2/C1/C2 业务断言全 PASS；A3/B3 BLOCKED（1001 channelId 必传，DEF-3 维持）。机器判 FAIL 的 B1/C1/C2 经 SQL 复核全部改判 PASS（断言器口径错：POOL_ONLY/ORG_ONLY 是 `ROWNUM<=n` 另一形态、C1 的 "rn<=1" 是 `ROWNUM<=10000` 子串误命中）。
- **DEF-1 在 128.13 不成立**（仅 128.6 版本问题）：纯 channelId=4 完整渠道腿，IN('41668')，返回 5/5 org=41668。
- **DEF-2 在 128.13 不成立**：N 时 channelId 被忽略（POOL_ONLY 5/5 全 NULL）；N+dealer=IN('63656')（口径=N 关渠道腿保留 dealer 腿，**待产品书面裁定**，若裁定"N=全池"则 B2 改判 FAIL）。
- **无 rn<=1 写死**：UNION 路径 `rn<=n`、POOL_ONLY/ORG_ONLY 路径 `ROWNUM<=n`，均=请求 n。
- **C1**：n=100 → 组织段前缀 8 + 池 92；**C2**：poolFlag=N → ORG_ONLY 只带 dealer org（渠道 org 不参与），3/5 部分返回（语义记录）。
- **触碰残留三态**：T / C / IS_BINDING_FLAG='Y'，定点清扫三态一起扫。
- 证据：`Test_7036/QUERY_MSISDN_MATRIX_REPORT_12813.md` + `_tools/qms_matrix_*`（result/sql 窗口/台账/touched/cleanup）。零残留终验 PASS。
- history.json 已追加 R6-12813 轮 8 条（QMX-A1..C2）。

| 日期 | 变更 |
|---|---|
| 2026-XX-XX | 初始建设：目录结构 / SOP / setAutoReload 全套 / 7193 并发场景 |
| 2026-12-08 | TRUNK (10.26.128.14) 实测校准：信封结构 / 裸N 9999 NPE / N+[] 全关 / day 1-28 / type1 阈值必填 / 1012~1016+2034 错误码目录 / R1 复现漏补充属性机理（1012 吞掉 3 个 Y） / autoType 数字化 / 断言库 biz. 前缀与 detail_exists / run.py settle 终态轮询 / 24 条用例回填 verdict / 两测试号基线已恢复 |
| 2026-12-09 (R1) | queryMsisdnList 首轮落地（4 场景）：common/{db_helper,cache_refresher,data_builder}.py / ~~渠道网点维度失效结论~~ / channelId 必传发现 / T 软锁定副作用 |
| 2026-12-09 (R2) | **业务矩阵重测（9 场景 8/1+2 BLOCKED）：推翻 R1 误判**。误判根因=服务读 CRM.ACC_NBR 而划拨只写 CC/CC2；实证渠道映射 org_code 机制（ch4→41668）与 dealer 叶节点解析（A77820002MN→63656）；UNION ALL 补足铁证（n=100/org3→前3+后97）；**输出缺陷 DEF-1 渠道组织分支缺失 / DEF-2 配置开关未接线 / DEF-3 channelId 必传**；产出 RETEST_REPORT_R2.md + Retest_Guide.md + 9 场景套件；db_helper 固化关键教训 + data_builder 过时标记；黄金规则第 2 条废止、新增第 6 条 |
| 2026-12-09 (R3) | 研发期望规格验证（SPEC_VERIFY_R3.md）：9 项判定=3 PASS/2 FAIL/1 部分满足/1 环境阻塞/2 待澄清；新发现 **1007 The channel and dealer do not match**（渠道-网点归属校验，非缺陷）；S3 不足语义歧义待产品裁定 |
| 2026-12-09 (R4) | **对照开发自测报告[7036] V9m.2.28 终验（RETEST_REPORT_R4_FINAL.md）**：两项未满足期望维持 FAIL（渠道腿 0/3 稳定复现）；**金丝雀铁证：TRUNK 未见 00643（无二层映射渠道报错路径）→ TRUNK 未部署修复版本**（当前行为恰好=开发报告的 N 口径：网点腿常开/渠道腿缺席）；配置 N 语义两官方口径冲突待产品裁定；部署确认后先用 ch2 金丝雀 30s 快速验证再跑全套 |
| 2026-12-14 (R6) | **基准环境切换 128.13 + 全量业务矩阵终验（9 场景，Test_7036/QUERY_MSISDN_MATRIX_REPORT_12813.md）**：A 组全 PASS → **DEF-1/DEF-2 在 128.13 均不成立（128.6 旧包专属问题）**；B2 证实 N=关渠道腿保留 dealer 腿（待产品书面裁定）；B1/C1/C2 机器 FAIL 经 SQL 复核改判（POOL_ONLY/ORG_ONLY 为 ROWNUM<=n 形态、C1 rn<=1 为 ROWNUM<=10000 子串误命中）；无 rn<=1 写死；A3/B3 维持 1001 BLOCKED；四 schema 镜像+三态软锁清扫成 SOP；零残留终验 PASS |
```
