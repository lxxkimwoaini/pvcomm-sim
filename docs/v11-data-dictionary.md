# V1.1新增开发契约

V2.0已发布字段及产物保持原件不变。本页只说明长时运行新增字段；正式A/B尚未发布。

联合QC的A01窄范围证明新增`actual_windows`（实际生效至实际恢复请求、目标站与事件ID），
每条`resolved`/缺口候选保留唯一`fault_event_id`。该字段只供Oracle审计，不进入业务判据或特征。
全轴同字节回调按单调时间及原顺序在磁盘FIFO消费；窗口外/非TESTFR/错站/歧义/重复使用syscall
不能被豁免。新路径还核对send、ENOTCONN及close的完整socket端点，防止FD复用混入其他连接。
`strict_normal_comparison`保留原严格失败，`incomplete_bytes_still_retained=true`只核算既有S帧缺口，
不补写任何完整APDU。其他健康端点回调不一致继续失败，站点与P1按配置顺序关联。
`v11_a01_window_review.py`仅允许≤3600s旧真实A01原件，对照固定fe857c2单事件窄判据，
不能把该等价复核当成真实多事件验收或168h预算证明。

`parquet-v02-power-v2`字段、顺序、单位及Oracle元数据不变；storage/power_parquet使用512行
写入和逐批完整值比对，核对全部来源库存与哈希，不再全历史加载。缺失派生manifest/表/来源
核验为false，不能当作QC通过；失败导出保留`.power-arrow-incomplete-*`及error.json。
`v11_power_arrow_review.py`仅对≤3600s短实测原件比较固定6cb5593旧实现，
派生源副本另存新目录，不写入原件。该等价脚本会全量读取旧短表，禁止用作168h压力路径。

`v11_joint_review.py --run-dir <原件> --rules <冻结判据> --output-dir <新目录>`新增
`v11-validity-review-v2`联合开发认证，v1时钟报告继续兼容。`protocol_coverage_status`与
`physical_quality_status`分别为passed/failed，保留旧正常业务回归结果，不把业务违约当协议损坏。
`quality_artifacts`记录quality.json、layers.json、clock-validity.json、power/report.json及
完整power/feeder_diagnostics.jsonl的相对路径与SHA256，特征导出前后核验并随输出保留。
原件来源哈希在联合检查结束前再次核验；输出拒覆盖，失败保留`.joint-qc-incomplete-*`及error.json。

`event_reviews`保存每个计划事件的实际审核结果、业务结果、finding引用、掩码引用与原因，
区分valid/invalid/not_executed/uncertain/censored。`negative_event_certified=true`要求独立业务及
关联审核通过、实际施加及恢复完整、协议/物理合格、证据范围无未知或歧义、无实际阳性；
A02/A05/A06还必须有匹配实际task_id的业务finding。缺少命令/恢复证据按事件范围隔离。
原阳性即使不可评价仍为true，未恢复阳性延伸至有效区间末尾，不能把后续同站事件认证为健康阴性。
已知原阳性持续区间保持原标签，不因事件审核保留区间结束而截短。其他健康站和区间仍保留。
`independent_event_audit`独立重建事件资格；observable unknown不参与业务否决。
联合结果仍为开发契约：formal_release_eligible/engineering_gate_complete均false，所有特征窗口
evaluation_eligible仍false，station_timeline可评价时长仍标provisional，不授权正式发布。

开发清单新增`socket_audit_profile`，默认`full_syscall_v1`兼容旧原件；
`testfr_prefix_v1`仅开发显式选择，正式配置暂时拒绝。新manifest.socket_audit.version为
`v11-socket-testfr-prefix-v1`，payload_limit_bytes=6；每次sendto保存前六字节、
实际请求长度、返回长度/错误及原时间/线程文件位置；shutdown/close证据不裁减。
读取时`payload_complete=false`的长报文`data_hex=null`，`payload_prefix_hex`只表示前缀，
绝不作为完整IEC104帧；只有完整六字节TESTFR才可参与既有A01特殊归因。
完整报文仍由P0/P1及端日志独立核验。哈希、角色/主线程库存及正常退出尾全部必须通过；
每行最大4096字节，逐行核验全部文件后才可接受选定事件窗口。
这是保留ptrace的有限载荷路径，不承诺CPU开销已降低或168h磁盘预算已通过。
旧有效配置哈希依据当时实际保存的JSON文档，不因新默认字段而重写；新增/修改字段仍使旧哈希失配。
离线投影比较目录明确为派生证据，不能冒充新采集或正式数据。

| 字段/文件 | 语义与观测权限 |
|---|---|
| manifest.captures[].path | 逻辑采集身份；启用轮转后不要求这个单一文件存在 |
| manifest.captures[].shards[] | 原采集顺序的物理成员path/SHA256；不得按文件名字典序重排或重置TCP状态；无shards时兼容旧单文件 |
| master/terminal/electrical事件.clock_uncertainty_ns | UTC读取前后单调采样半跨度；基础设施审计字段，非检测特征 |
| 事件.clock_offset_from_origin_ns | 原始UTC减初始锚点所映射UTC的差值；不改写available_at或原PCAP时间 |
| resources.clock_uncertainty_ns | 资源采样同样记录括号锚点的不确定度 |
| resources.utc_mapping_drift_ms | 该锚点相对初始映射的偏移，使用同一对UTC/mono采样 |
| qc.clock未知段 | 单调时间上的起止、偏移跳变/不确定度原因；相邻不可映射段合并，区间外不外推 |
| labels/v11-observable-v1/intervals.jsonl | 每站连续半开区间；true/false/unknown、各判据适用性/原因/事件引用、评估时刻、严格因果输入截止 |
| 同目录rules.json/report.json | 固定规则副本/哈希、输入哈希、产物哈希、三态站纳秒统计；当前formal_release_eligible=false |
| .observable-incomplete-* | 失败导出的保留暂存证据，不具有最终标签身份 |

原始UTC、单调时间与场景映射分别保存。clock审计的100ms门槛来自原有日志/PCAP对齐预算，
没有修改业务SLA。逐段插值仅在两个单调且偏移变化满足预算的锚点之间允许；
旧记录缺少括号不确定度时不能被新增审计追溯认证为高精度映射。
目前映射/局部未知段尚未接入正式标签和特征发布，不能据此宣称跨NTP变化完整通过。

`pvcomm observable --run-dir <开发原件> --rules configs/v11-observable-anomaly-rules.json`
仅生成辅助可观测状态，不替代`label`业务标签或任何QC。
完整主站时间轴执行，同样覆盖正常、退化和故障；故障身份仅供以后离线关联。

批量物理QC按最多512行调用与现有标量实现相同的pvlib方程，不修改运行中的模型。
临时SQLite索引按run源记录身份、站点、事件类型及单调时间查询；原始JSON内容不改。
索引与批量化的实际资源预算和完整短原件等价仍须验证，不能用代码结构推断168h资源门禁通过。

`scripts/v11_event_review.py --run-dir <原件> --output <新报告>`是只读离线机制诊断入口，
版本`v11-event-mechanism-v1`；输出文件存在即拒绝覆盖。它不会生成业务标签。
`events[].event_qc_status`为机制层的valid/invalid/not_executed，不能替代业务label_status。
`audited_window_utc_ns`记录实际审查半开区间，A02各阶段的时延窗口另行显式裁至此范围。
`command_inside_actual_activation`只表示发送时刻落在真实激活与恢复之间；
`command_association_passed`还要求独立命令事务证据及A06实际hold与接受记录相符。
`source_hashes`保留实际读取的日志/PCAP成员及逐事件准入和journal哈希。
四路完整PCAP先连续重组，再按事件窗口查询，不能在窗口开始处重新起TCP状态。
当前临时APDU索引仍保存派生JSON，尚未证明168h临时空间预算。
`protocol_quality_status/service_labels_status=not_evaluated`，
`formal_release_eligible/engineering_gate_complete=false`始终明确保存。

临时索引另存APDU身份/协议类型及`model_mono_ns`查询列；字段值来自不可变原件。
模型时间、求解完成时间及日志记录时间分别查询，不用较晚求解时刻替代原模型时刻。
命令标签与独立QC使用上述索引访问证据，保留原ServiceFinding及业务SLA契约。

`scripts/v11_service_review.py --run-dir <原件> --output <新报告>`生成
`v11-service-evidence-v1`离线业务证据账本；不覆盖报告或发布数据。
`findings`为按站分组的完整实际业务finding，ID使用`站点:旧局部ID`；
`finding_counts`统计的是finding，不等同计划注入数或独立异常事件数。
`observed_business_interval_utc_ns`保存实际业务开始/结束；
`requested_effective_interval_utc_ns`另存配置要求，不能用计划长度代替实际时长。
ServiceFinding中的`observable_at_utc_ns`仍仅表示既有业务期限的在线可判定时刻，
不是独立辅助`observable_anomaly`；后者由独立主站时间轴提供，当前尚未关联。
独立业务审核仅验证业务期限/证据，完整协议、时钟、事件关联及掩码仍须补齐，
报告显式保留各未评估状态及`formal_release_eligible=false`。

`scripts/v11_layer_review.py --run-dir <原件> --rules <冻结判据JSON> --output <新报告>`
为`v11-layer-association-v1`开发诊断；结构见`schemas/v11-layer-association.schema.json`。
与原业务账本和机制入口共享一次完整四路重组索引，不重复构建TCP状态。
`actual_phases`引用原journal的UTC、单调时间和事件身份；`actual_command`引用实际发送记录。
`actual_intervals_utc_ns.activation`由实际激活和恢复回读确定，
`communication_impact`由双端诊断或实际抑制/处理等待证据确定，缺失时保留null。
A02仅代表已测量的局部inner窗口；A05不将整个激活窗口当成实际处理等待。

`finding_associations`完整保留每条finding的associated/ambiguous/unassociated，
命令须有实际task事务和在线发送引用；测点须在已验证机制作用下出现对应IOA缺报起点。
后者是证据支持的时间关联，不声称排他因果；多个候选时不强行分配唯一事件。
`independent_association_audit`另行重建关联条件，检查遗漏、伪造和候选完整性。
`unassociated_positive_finding_ids`保留无唯一故障归因的业务违约，不能强改成正常。

`events[].positive_finding_ids`可以多条关联同一`fault_event_id`，独立事件只计一次。
`service_violation`在有实际阳性关联时为true，其余暂保留null；开发入口不认证阴性事件。
`pre_service_communication_degradation_interval_utc_ns`只保存实际通信影响到业务违约前
有正长度且没有其他已知业务违约覆盖的区间，否则null；不制造提前量。
业务恢复按全部关联阳性finding实际恢复，缺一项时保留截尾。

独立observable先执行完整主站轴，再离线查询关联区间；故障身份不输入判据计算。
`observable_timeline`保存全轴逐站三态时长、范围及规范化JSON行摘要；
`events[].observable_overlap`是实际机制/关联业务区间内的共现统计，不声称异常由该故障造成。
首次true保留原判定时刻、输入截止和规则引用，unknown不抹除独立业务阳性。
读取原日志顺序时检测UTC倒退，不能通过索引排序掩盖无法映射的校时。
该入口仍未认证完整协议/时钟/局部有效掩码，不能作为正式长时标签或生产准入。

协议QC仍输出`v01-evidence-v5`原契约。内部`ProtocolIndex`只保存原JSONL位置，
独立PCAP重组APDU、精确多重集、回调FIFO和时延顺序统计使用临时SQLite；
P99继续取`ceil(0.99*n)-1`的精确顺序统计，不使用近似桶或降采样。
重复回调/事件ID、缺报、双端字节差异、生命周期控制帧及原质量失败继续保留。
同模型时刻多个物理状态按原稳定排序最后一条查询，不用求解完成时刻代替模型时间。
`scripts/v11_protocol_equivalence.py`只读对照固定`93daff3`原完整QC报告；
短原件等价、临时空间及168h进程/子进程资源仍须分别实测。

`scripts/v11_power_stream_review.py --run-dir <原件> --output-dir <新目录>`使用
`v11-power-stream-v1`开发契约（schema同名），不覆盖旧版物理QC报告。
误差只累计精确最大值，IOA2001响应只保留每个合法设备操作的最早实际响应，原判据不变。
每条馈线诊断完整写入`feeder_diagnostics.jsonl`，不截断或丢弃失败记录；
`diagnostics_artifact`及`checks.feeder_power_balance.evidence.rows`引用同一相对文件、
SHA256、行数和Oracle范围。所有诊断继续参与原平衡/运行界限判据。
旧evaluate_power默认仍可返回内存明细用于兼容与短样本等价，长时入口显式使用流式profile。
失败保留`.power-incomplete-*`及`error.json`，成功原子更名，存在输出即拒绝覆盖。
报告始终`formal_release_eligible=false/engineering_gate_complete=false`；
该物理QC不替代时钟、标签、掩码或生产门禁。

`v11-validity-mask`记录不可评价半开区间：`mask_id`、实际受影响`station_ids`、
纳秒起止、invalid/uncertain/censored、原因、原始证据引用及冻结方案第8节处理依据。
原掩码保留各自原因，计算排除时长时先取区间并集，避免重复扣时。
时钟漂移的`raw_clock_envelope`包括相邻实际锚点、启动映射及两者不确定度；
不能定位的倒退/缺失/未括号锚点采用`requested_effective_interval`全运行隔离。
同机host时钟问题影响三站；局部业务finding不确定仅影响该站。

`scripts/v11_validity_review.py --run-dir <原件> --layers <既有分层报告> --output <新文件>`
重新核对manifest及分层报告原件哈希，输出`v11-validity-review-v1`，不改写原finding。
逐原文件检查时间顺序、括号不确定度及既有100ms对齐预算；有效时段要求资源锚点实际覆盖，
不跨未映射段外推，不声称已经给旧固定原点消费者应用分段修正。
inactive端点的空文件单独列出，必需主站/三RTU/物理/资源来源缺失不得作为空白正常时段。
新运行在业务完成后强制记录一次末尾资源锚点，历史文件不回填。

`station_timeline`只报告本切片的provisional可评价时长及排除时长；总时长始终保持请求值。
`window_masks`保存W10/W30/W60：对原掩码`[a,b)`，窗口结束整数时刻排除`[a+1,b+W)`，
并明确初始历史不足、网格锚点和步长。M2必须同时检查同伴站点掩码；超过窗口的合法业务
上下文依赖也须按实际来源区间核查，不能用固定W延伸替代状态链检查。
observable unknown不作为独立业务掩码；已知阳性但恢复截尾不自动抹去已观测阳性。
完整协议/物理及事件阴性认证仍未完成，formal_release及engineering_gate保持false。

`scripts/v11_longrun_features.py --run-dir <原件> --layers <分层报告> --validity <掩码报告>
--rules <冻结判据> --scale W10|W30|W60 --output-dir <新目录>`是单开发运行的导出入口，
不创建训练分区，不调用旧EventLabel或将业务可判定时刻当独立observable。
`observation_windows`只读取P0及主站观测，`sample_windows`作为旧单事件兼容包装保留。
多事件ServiceFinding、有效掩码和独立observable轴在特征构造后分别关联。
原主站时序、判据哈希及全轴摘要必须与分层报告一致；P0解析身份与抓包清单核对，
派生表完整协议验证仍单列not_certified，不能仅凭解析身份认定质量合格。

`v11-longrun-features-development-v1`按512行写Arrow并流式读回：
`M0.parquet/M1.parquet/M2.parquet/M2-without-rule-proxies.parquet`分别为13/22/39/30列加sample_id；
同批样本ID、精确列投影及`available_at < window_end`均读回检查。
`labels.parquet`保存独立业务状态、区间并集重叠率、finding_ids、业务掩码及三态observable；
`rules.parquet`的业务规则输出单独保存，不进入特征列。
`index.parquet`记录窗口、输入截止、M0/M1和M2输入掩码及evaluation_eligible=false。
M2还检查所有同伴及此前持续业务上下文，早于滑动窗口的未知区间可继续污染持久状态。
原业务finding不改；observable unknown不抹去有效业务阳性，输入掩码也不制造业务阴性。
完整原observable区间、冻结判据、分层/掩码报告、输入与输出哈希随导出保存。
该版本全部样本evaluation_eligible=false，等待完整协议、物理、连续性及发布认证；
不能通过旧数据集入口直接当正式训练样本。失败保留新不完整目录及error.json，原件不修改。
# 逐站静态调控状态链开发报告

`v11-station-planning-v1`仅用于离线计划审查，不是主站观测、执行日志或标签。
`control_state_chain`以唯一schedule_id记录每条命令前后状态；`accepted_target_kw`、
`expected_actual_kw`、`available_kw`、`ramp_remaining_kw/s`、设备可用状态和
`pending_command`沿整条运行时间轴继承。A05在预计接受时刻前保留旧目标，
`acceptance_forecast_confirmed`在该时刻按预计设备状态核实；A06仅抑制通信反馈，
不回滚已接受目标或功率。通信维护不隐含禁用逆变器。

`physical_assessment`使用同一出力/幅度/设备/未决条件检查正常和关联调控，记录原主站
期限公式及陈旧观测回退预算；A06两者均须不超过50000ms。正常解除限发或重复目标
仍推进状态链，但不足幅度的任务不计入`eligible_normal_control_count`。
`feasible_availability_intervals_s`是1秒网格上满足30%出力与设备可用性的半开区间；
不是任意命令可执行的保证。真实协议结果和运行时前置条件仍须独立审核。
报告保留输入与来源文件SHA256、源码身份、完整逐命令状态及采样信息，
`production_freeze_allowed=false`；本切片不证明完整配额、日期隔离、排程容量或正式门禁。


## 完整生产草案及静态核算

`1.1-plan-request.1`的`status`仅允许draft，明确8个成员A1–A7/B、
UTC有效日界、独立event_seed/cloud_seed、allocation_seed和来源盘点字节哈希。
A1–A4/train、A5/validation、A6–A7/test及B/supplementary_test角色固定。
生成器使用单独记录的60秒启动预热，所有实际读取源小时及UTC日期包含启动边界；
该启动设置不是已冻结生产参数。原1.1-longrun.1单运行schema与正式执行保护保持。

`v11-production-plan-audit-v1`输出144行逐组合/分区/档位核对、正常业务配比、
完整来源边界和每日任务容量。`qualifying_normal_control_ids`要求同一物理条件及
完整事务观察区间无全系统故障；合法解除限发或重复小幅目标可保留但不凑配额。
`predicted_legal_rejection_ids`单列，`control_task_ids`及命令前后状态保留完整清单。
`plan_canonical_sha256`将状态链报告绑定到准确计划语义，文件哈希另行保留。
全部报告明确static/offline语义，`production_freeze_allowed`和
`engineering_gate_complete`仍false；这些字段不表示实际执行、实际恢复或实际阳性。

## V1.1 正式运行准入与汇总发布（2026-12-06）

上述开发产物与历史硬锁描述仅适用于开发运行。`JointValidityReview` 现允许
`production_run_joint_quality_pending_dataset_acceptance`：仅对 `longrun_production`，
独立协议、物理、时钟及事件审计通过且无全轴隔离时，运行级
`formal_release_eligible` 可为 true；它不等于整套数据已经正式发布。
时钟单项报告和开发运行仍保持 false，`engineering_gate_complete` 不因内部重构改写。
正式特征报告按冻结计划记录 `frozen_production_<split>_pending_dataset_acceptance`，
`evaluation_eligible_rows` 为 M2 实际可评价行数；`evaluation_eligible_rows_by_mode`
分别统计四模式。有效业务标签与本地输入均无掩码时 M0/M1 可评价；M2 还须无同伴和
持久上下文掩码。observable unknown 独立保留，不制造业务阴性或抹除阳性。

`pvcomm publish-longrun --freeze <生产冻结文件> --postprocess-root <已完成队列根> --output <新发布目录>`
直接读取 3c58f5f 既有产物，禁止覆盖原件。默认在原始冻结文件旁读取 `draft-review.json`，
支持 `--planning-review`。校验原冻结记录、全部八成员计划/预测/时间线哈希与逐站静态核算，
然后复核采集版本、有效配置、原始捕获、协议/电力 Arrow、联合 QC、事件审计、正常业务、
三个尺度四模式的哈希/白名单/精确投影/因果性、完整独立运行窗口网格和分层业务标签关联。
不调用 PCAP 解析、物理模型、观测特征提取或重新仿真。

发布目录包括：

- `release.json`：发布版本、采集/发布源码身份、冻结计划哈希、负责人工程预算裁决及最终资格；
  A 为七个独立运行的有效秒数之和 604800，B 为一个连续运行 604800，均不含预热。
- `runs.json`：运行、分区、原件/后处理目录、有效区间、逐站时长、掩码、全部事件结果、资源和特征目录；
  无效/不确定/未执行/截尾事件不删除，计划注入与实际业务违约分别统计。
- `coverage.json`：站×故障×分区的覆盖/退化计划次数和实际有效业务违约事件数；
  A 共 54 格、B 共 18 格，每格至少一个有效且可评价的实际业务违约。
- `normal-business.json`：按站、分区、运行统计唯一实际正常调控、关联命令、正常维护、GI 和合法负确认，
  保留任务 ID、计划时刻、目标 kW 及独立实际事务明细；正常调控和维护各自满足冻结的 2 倍配比。
- `leakage.json`：在构造窗口前冻结的 A/B 全部来源组、配对组、气象日期/模板、事件种子、云实现种子隔离。
- `sources.json`：保留大文件的绝对路径、字节数、SHA256；不会复制或修改原始数据和特征向量。
- `indexes/<member>/<W10|W30|W60>.parquet`：`sample_id/run_id/split` 和
  `eligible_M0/eligible_M1/eligible_M2/eligible_M2-without-rule-proxies`，仅供离线分区/评价，禁止进入模型输入。
  与外部四模式特征、labels、rules 按 `sample_id` 关联；旧 index 的 false 及旧报告资格保持原样，
  新发布索引提供重新核验后的正式准入，不重新计算向量；M2 持久上下文掩码继续保留。
- `data-card.md`、`data-dictionary.md` 和 `SHA256SUMS`：说明来源与使用限制，列出所有发布文件哈希；
  大文件哈希通过 `sources.json` 保留。迁移数据时须保持或显式重映射这些来源路径并核对 SHA256。

任一缺项或失败返回非零状态；已开始装配的失败证据保留在 `.release-incomplete-*`，不创建正式输出目录。
按实际后处理资源报告核对 RSS ≤ 8 GiB、负责人批准的单任务临时预算 ≤ 15 GiB；不得使用自报通过替代实测值。
A 复用负责人批准的 18 组合实测结案及延期压测裁决；不会要求为发布重采或重提特征。
B 发布另需 `--prior-release <A/release.json>` 与 `--stress-report <168h验收报告>`，
核对 A 已正式验收、B 原冻结计划哈希未变及完整 168h 压测结果。
压测验收报告必须包含 `passed=true`、`equivalent_duration_s>=604800`、实测
`rss_peak_bytes`（≤8 GiB）及 `temporary_peak_bytes`（≤15 GiB）；原始压力样本不能当成正式数据。
发布入口只装配已有产物，不启动任何采集或压力任务。

`pvcomm refresh-longrun-features` 在新目录更新 QC 派生伴随文件；Parquet 字段与特征白名单不变。
同一文件系统内硬链接四模式数值表、rules 与 observable_intervals，不重算数值特征。
仅接受同一原始证据、有效区间、独立业务 findings、规则和可观测时间线；新版 QC 必须通过，
掩码只能移除，剩余掩码必须逐字段相同。旧索引内持久上下文的其余掩码原因完整保留。
报告新增 `refresh` 来源链：`source_directory/source_report_sha256/source_code_version`、
`removed_mask_ids/numeric_features_recomputed/numeric_tables_hardlinked`；原 QC 与导出目录不修改。
labels 根据同一业务 finding 重新连接；index 更新掩码与逐模式准入，报告更新伴随证据哈希。
所有原始业务违约、正常/故障关联维护的真实恢复时刻保持原样；不将 A08 关联维护的
业务恢复超时混入冻结清单中的正常维护配比与按期恢复验收。
