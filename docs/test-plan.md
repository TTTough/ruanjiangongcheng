# 测试计划与执行结果

> 版本：V1.0
> 编写：杨子涵
> 状态：已执行（main 分支，2026-12-24）

## 1 测试范围

| 范围内 | 说明 |
| --- | --- |
| 四个模块的单元测试 | M1 知识库、M2 检索、M3 问答、M4 治理 |
| 核心业务规则 | 无命中拒答、低置信提示、知识库启用条件、权限校验、参数范围校验、日志记录 |
| 状态流转 | 资料解析/索引状态、问答生成/拒答状态 |

| 范围外 | 说明 |
| --- | --- |
| 浏览器端到端测试 | 页面走查需手工完成，本次未验证 |
| 并发与性能压测 | 对应 NFR-01、NFR-02，留给后续阶段 |
| 统一身份认证对接 | 本期不做（O-02） |

## 2 测试环境与运行方式

- 运行时：Python 3.13.14，已安装 PyMuPDF 1.28.2，PDF 用例参与本次执行
- 数据库：SQLite 内存库（`:memory:`），需要数据库的用例各自建立独立连接
- 运行命令：

```bash
python -m unittest discover -s tests
```

## 3 测试用例清单（共 27 个）

### M1 知识库（10 个）`tests/test_m1_kb.py`

| 编号 | 用例 | 验证内容 |
| --- | --- | --- |
| T-M1-01 | `test_txt_parse` | txt 文件解析为 1 页文本 |
| T-M1-02 | `test_unsupported_type_raises` | 不支持的扩展名抛 `ParseError` |
| T-M1-03 | `test_docx_parse` | docx 解析出正文文本 |
| T-M1-04 | `test_pdf_parse` | PDF 按页解析（无 pymupdf 时自动跳过） |
| T-M1-05 | `test_short_text_single_chunk` | 短文本切为 1 个块 |
| T-M1-06 | `test_long_text_splits` | 长文本切为多块，每块不超过 max_len，页码正确 |
| T-M1-07 | `test_create_course_and_duplicate` | 建课程；重复课程编号被拒绝 |
| T-M1-08 | `test_upload_material_indexes_chunks` | 上传 → 已索引，生成 chunk 与 chunk_terms |
| T-M1-09 | `test_duplicate_filename_rejected` | 同课程同名资料被拒绝（BR-05） |
| T-M1-10 | `test_enable_kb_requires_indexed_material` | 空知识库不能启用（BR-03） |

### M2 检索（5 个）`tests/test_m2_retrieval.py`

| 编号 | 用例 | 验证内容 |
| --- | --- | --- |
| T-M2-01 | `test_relevant_chunk_ranked_first` | 相关块排在首位且得分 > 0 |
| T-M2-02 | `test_unrelated_query_returns_empty` | 无关提问返回空结果 |
| T-M2-03 | `test_top_k_limit` | 返回条数受 top_k 限制 |
| T-M2-04 | `test_matched_terms_included` | 结果带命中词 `matched_terms` |
| T-M2-05 | `test_min_score_filters_results` | `min_score` 过滤生效 |

### M3 问答（7 个）`tests/test_m3_qa.py`

| 编号 | 用例 | 验证内容 |
| --- | --- | --- |
| T-M3-01 | `test_answer_with_citations` | 生成答案并携带引用（资料名、页码） |
| T-M3-02 | `test_refusal_when_no_hit` | 无结果时拒答，不返回引用 |
| T-M3-03 | `test_low_confidence_marks_excerpt` | 低置信时答案带提示前缀 |
| T-M3-04 | `test_non_member_rejected` | 非课程成员提问被拒绝（BR-01） |
| T-M3-05 | `test_kb_disabled_rejected` | 知识库停用时拒绝提问 |
| T-M3-06 | `test_clip_stops_at_sentence_boundary` | 答案按句子边界截断 |
| T-M3-07 | `test_refusal_reports_no_hit` | 拒答时 `reason = no_hit` |

### M4 治理（5 个）`tests/test_m4_governance.py`

| 编号 | 用例 | 验证内容 |
| --- | --- | --- |
| T-M4-01 | `test_create_and_authenticate` | 创建用户并校验密码 |
| T-M4-02 | `test_duplicate_username_rejected` | 重名用户被拒绝 |
| T-M4-03 | `test_param_range_validation_and_audit` | 参数越界被拒绝；修改写审计日志（前后值） |
| T-M4-04 | `test_feedback_and_stats` | 未命中统计；反馈提交与汇总；「引用有误」必须带 citation_id |
| T-M4-05 | `test_daily_counts` | 默认 7 天窗口内，同日两条记录计为 2 次提问、1 次拒答 |

## 4 需求—测试追踪矩阵

以下按 [需求规格说明书](requirements.md) 对照测试断言。表中用例均已通过，未验证的场景仍需单独验收。

| 需求 | 关联用例 | 本次已验证 | 尚未验证的场景 |
| --- | --- | --- | --- |
| FR-01 账号与权限 | T-M4-01、T-M4-02、T-M3-04 | 账号创建、重名拒绝、密码校验及非成员提问限制 | AC-01-01 至 AC-01-03 的工作台权限、越权上传和登录锁定 |
| FR-02 课程与知识库 | T-M1-07、T-M1-10 | AC-02-01、AC-02-03 的建课及空库启用限制 | 课程属性完整性、错误提示及 AC-02-02 跨课程管理权限 |
| FR-03 资料上传与解析 | T-M1-01 至 T-M1-04、T-M1-09 | AC-03-01 的 PDF 文本解析、AC-03-03 的同名拒绝 | PDF 状态流转、AC-03-02 扫描件失败处理及重名后的记录数 |
| FR-04 切分与索引 | T-M1-05、T-M1-06、T-M1-08、T-M2-01 | AC-04-01、AC-04-02 的分块、页码、索引状态与检索命中 | 逐块核对资料编号与原文位置 |
| FR-05 检索 | T-M2-01 至 T-M2-05、T-M3-04、T-M3-05 | AC-05-01、AC-05-03 的相关首条结果和得分，另验证命中词和过滤 | AC-05-02 跨课程隔离、全部结果的分值与排序 |
| FR-06 问答与溯源 | T-M3-01、T-M3-06 | AC-06-01 的生成状态与引用，另验证资料名、页码和截断位置 | AC-06-02 至 AC-06-04 的引用展开、记录完整性和答案依据 |
| FR-07 拒答与低置信 | T-M3-02、T-M3-03、T-M3-07、T-M4-04 | AC-07-01 至 AC-07-03 的拒答状态、原因、低置信提示及清单查询 | 完整提示文案、片段一致性、拒答到清单的完整流程与最高相关度 |
| FR-08 历史与反馈 | T-M4-04 | AC-08-03 缺少引用标识时拒绝提交“引用有误”反馈 | AC-08-01、AC-08-02 历史查询与访问隔离，以及错误提示文案 |
| FR-09 未命中分析 | T-M4-04、T-M4-05 | AC-09-01 的拒答问题筛选与原文，另验证同日计数 | 时间、最高相关度、身份脱敏、AC-09-02 处理说明及跨日统计边界 |
| FR-10 参数与日志 | T-M4-03 | AC-10-02、AC-10-03 的越界拒绝与参数变更日志前后值 | AC-10-01 参数对检索的影响、越界后原值、上传日志、完整日志字段及 AC-10-04 日志防篡改 |

## 5 测试执行结果

```
Ran 27 tests in 0.173s

OK
```

- 通过 27 个，失败 0 个，跳过 0 个（安装 pymupdf 后 PDF 用例正常执行）
- 本次测试基于 `main` 提交 `6f69822`，运行耗时随环境变化
- 四组测试均可单独运行。M2 使用 M1 的知识库服务准备检索数据。

```bash
python -m unittest tests.test_m1_kb -v
python -m unittest tests.test_m2_retrieval -v
python -m unittest tests.test_m3_qa -v
python -m unittest tests.test_m4_governance -v
```

## 6 未覆盖项与说明

| 未覆盖项 | 原因 | 后续处理 |
| --- | --- | --- |
| 页面交互（浏览器端） | 无前端自动化测试框架 | 手工走查（见应用演示） |
| 检索与生成性能 | 未进行并发负载测试 | 按 NFR-01、NFR-02 分别测量检索与生成耗时 |
| 真实统一身份认证 | 本期 O-02 范围外 | 预留扩展点 |
