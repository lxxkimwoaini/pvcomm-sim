# V1.1新增开发契约

V2.0已发布字段及产物保持原件不变。本页只说明长时运行新增字段；正式A/B尚未发布。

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
