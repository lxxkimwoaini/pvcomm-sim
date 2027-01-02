# ADR-0034 联合仿真 V2 与开题机制对齐

状态：Accepted。论文《基于信息物理耦合建模的分布式光伏通信异常检测研究》以自主联合仿真为实验基础。Phase 0 的代码与历史数据审计截至 efdfafc。研究负责人批准以下口径并授权 Phase 1 实施。Phase 2、3 分别审批。

## 1. 现状与证据范围

本节记录 Phase 0 只读审计，源码行号以 efdfafc 为准。检查范围包括 Git、配置、业务与采集代码、普通与实验室测试、本地留存的发布/QC JSON 和历史记录。`AGENTS.md` 与 `docs/progress.md` 在审计开始前已有工作区修改。A 的本地 [发布快照](../../outputs/research-feasibility/input/release.json#L1) 标为可正式发布，有效时长 604,800 s，七个成员。A1 [QC](../../outputs/research-feasibility/input/A1/quality.json#L54) 显示 P0 采集 1,510,395 包，四路内核捕获丢失均为 0，完整 APDU 785,764/785,764。`strict_normal_comparison` 单项保留 3 个额外回调，其上层检查包含套接字尝试核销。旧 QC 的正常业务回归仍保留失败记录。另存的层关联报告中，独立关联审计通过，其范围仅为 finding 关联。A 的发布资格引用正式发布快照。同一旧 QC 的回调—抓包对齐 P99 为 3.715 ms，最大值约 5.94 h，尾部来源需用原件分会话核对，P99 不能给单条记录提供误差上界。[原正常业务回归](../../outputs/research-feasibility/input/A1/quality.json#L1132) · [关联审计](../../outputs/research-feasibility/input/A1/layers.json#L9847) · [A1 对齐字段](../../outputs/research-feasibility/input/A1/quality.json#L251)

截至 2026-12-19 的 [留存盘点](../../outputs/research-feasibility/audit.json#L553)，B 采集完成，联合 QC 为 pending，解析、标签及特征目录未形成；A/B 共 145 个原始 PCAP 分片哈希通过属于该轮历史核验。本轮未重算 PCAP 哈希、重连服务器或运行仿真。W60 共同 M2 准入 330,960 个端点，测试 94,932 个，业务规则 F1=1.0000，完整 M2 RF 均值 0.9596，去九项规则代理后 0.5879。测试有 35 个合格违约事件，其中 28 个有 W60 可评价端点。A02/A05 共 18 次已核验未违约退化，其中测试 6 次。证据支持“既有业务违约基准受规则和覆盖强度主导”，尚不足以断定每类都容易、或跨站特征稳定增益。七个运行组共用地理来源、设备模板和仿真器，测试只有两个来源组。[科研报告 §2、§5、§6](../reports/PVComm_科研可行性重新评估报告.md#L37)

### 1.1 物理与气象

- `WeatherProvider.sample` 与 `station_weather` 提供扩展边界；`HistoricalInput` 只接受 `nasa_power_hourly_v1`，实现校验完整小时序列并按小时保持。冻结的 `frozen_correlated_optical_depth_v2` 可生成空间传播，站点九点加权透射乘到 GHI/DNI/DHI。秒级起伏及跨站时差来自合成云场；缺原生高频多传感器读入、实测时差校准，统一透射也简化了散射组分。没有 Oahu 可直接运行的适配器。[配置](../../src/pvcomm/config/weather.py#L12) · [气象选择和采样](../../src/pvcomm/weather.py#L98) · [空间聚合](../../src/pvcomm/power/spatial_station.py#L52)
- `SolarModel` 以 pvlib 的 POA、温度和 PVWatts 计算可用交流功率并裁剪容量；`Inverter.advance` 已有 `min(P_avail,P_set)` 稳态目标、独立升降速率及容量/并网约束，光照骤降或解列触发可达上限即时截断。该聚合/限速模型支持式（2）的稳态模板，尚缺现场标定的执行死时、过渡误差模型与式（15）受控扫描。现有测试覆盖爬坡、可用功率下降及离线拒控。[PVWatts](../../src/pvcomm/power/solar.py#L24) · [逆变器](../../src/pvcomm/power/device.py#L23) · [物理测试](../../tests/unit/test_power_models.py#L20)
- `PhysicalStationState` 由运行时钟推进并调用逆变器，命令接受和物理采样在同一状态链；`FeederRuntime` 读取各 RTU 快照并拒绝陈旧注入，`RadialFeeder` 用 pandapower 静态快照潮流。命令改变 P/Q 时电压也随之变，整条结果轨迹无法跨所有通信反事实直接复用。当前结构不含电压约束回馈下的动态控制或电磁暂态模型。[物理推进及接受](../../src/pvcomm/power/runtime.py#L195) · [快照潮流](../../src/pvcomm/power/runtime.py#L292) · [求解](../../src/pvcomm/power/feeder.py#L60)

### 1.2 IEC 104 与终端状态机

- 已有站点级 2/5/10 s；联合模式关闭 c104 默认 `report_ms` 后自行调度。一条有功及运行状态基准触发全组上送，周期优先、越阈用 `>=`，晚 tick 跨过的轮次由循环推进相位而未逐轮登记。GI 使用真实 stack，P0 解析可读 COT；未建立同点的周期、主动、GI 独立机会与轮次匹配契约。[点表周期](../../configs/v0.3-03.yaml#L29) · [禁用自动周期、调度与基准](../../src/pvcomm/protocol/c104_runtime.py#L172) · [上送选择](../../src/pvcomm/protocol/c104_runtime.py#L249) · [总召唤](../../src/pvcomm/protocol/c104_runtime.py#L669) · [P0 COT](../../src/pvcomm/pipeline/iec104_parser.py#L126)
- `_last_sent_power` 在进入上送分支后无条件更新，未用各点 `transmit()` 返回值，也会在点被掩码时更新；GI 独立，未见 GI 刷新该基准。因缺 $B_{n^-}$、逐点产生和送栈结果，不能用现有数据定量复验基准失步。旧 `terminal_telemetry_report` 有站点、原因和逻辑时间，raw 回调保留 APDU；文件写入/回调时间、物理采样时刻和真实产生 $g_k$ 不能互代。[上送与记录](../../src/pvcomm/protocol/c104_runtime.py#L271) · [raw 回调](../../src/pvcomm/protocol/c104_runtime.py#L429) · [记录时钟](../../src/pvcomm/storage/events.py#L45)
- 同站 `send_setpoint` 锁持有到确认结束，`ConfirmationTracker.pending` 每站一个，超时隔离会话或有限核销迟到确认。冻结业务规划也拒绝未决命令重叠。现有跨站并行无法产生同站两命令待决；但终端成功回调内已主动发 `1006` 才返回 SUCCESS，因此在机制上可先于 3001 ACT_CON，缺独立的乱序负例采样与验收。A05 延迟的是应用和确认，且 pinned c104 公共 API 无延迟负确认接口，单一 command point 改值会触发保护。[同站发送](../../src/pvcomm/protocol/c104_runtime.py#L824) · [跟踪](../../src/pvcomm/protocol/confirmation.py#L74) · [规划](../../src/pvcomm/business/planning.py#L146) · [回调及 A05](../../src/pvcomm/protocol/c104_runtime.py#L326)

### 1.3 网络、采集、时钟与资源

- WSL 旧证据记录过 DrvFs 并发写入风险，原生 spool 后 20 站样本 0 抓包丢失而日志对齐 P99 164.24 ms；因果归因未定。当前隔离入口要求 Linux，使用 Linux 原生 spool、分片哈希和缓冲排空，tcpdump 抓包丢失与网络损伤分账。WSL 停止生产，V2 正式运行使用授权 Linux 服务器上的同类隔离 NetEm 链路。[历史 WSL 实测](0008-v03-capture-persistence.md#L5) · [隔离校验](../../src/pvcomm/scenario/isolated_runner.py#L47) · [采集排空](../../src/pvcomm/capture/tcpdump.py#L190)
- A02 原生 egress 队列只增加配置延迟，恢复及排空独立记录；A01 历史有断链后的 I/U 帧发送尝试、TCP 通但缺 STARTDT，GI 等 OPEN 超时。当前代码在调用线程显式等 OPEN、有限 STARTDT/GI 重试，旧会话确认隔离；已有 18/18 门禁及恢复链通过记录。不得由单帧缺失推断丢包，TCP 重传、队列迟到、终端未生成和抓包失败需分证据核销。[NetEm 修改](../../src/pvcomm/network/regional.py#L337) · [重连代码](../../src/pvcomm/protocol/c104_runtime.py#L724) · [逐帧核销](../../src/pvcomm/qc/longrun_a01.py#L292) · [历史失败与结案](../progress.md#L1649)
- 旧平铺解析的多 APDU/多对象和时间精度问题已由 PDML 层级解析替换；现版显式指定端口和 TCP 重组，依据最后必要片段时间计算可用下界，流式读分片与 XML，使用 SQLite 索引支持独立对账。风险余留在工具版本/字段兼容、分片边界、同值重复和跨会话关联，以及 TShark 进程和索引盘占用。时钟区分 UTC/monotonic/场景与抓包，连续性 QC 已有；历史合成压测时间倒退归因于拼接脚本，采集路径以锁内取时，不能将合成故障认作真实采集失败。历史工程裁决：RSS 6.08 GiB、临时盘 10.794 GiB，满足 8/15 GiB；合成科学流水线仍保留失败记录。真实运行复现输入、计划和判据，实际时间差随 OS 调度变化。[解析](../../src/pvcomm/pipeline/iec104_parser.py#L54) · [TShark 进程](../../src/pvcomm/pipeline/iec104_parser.py#L210) · [独立索引](../../src/pvcomm/qc/protocol_index.py#L19) · [时钟](../../src/pvcomm/qc/longrun_clock.py#L18) · [压测记录](../progress.md#L1720)

### 1.4 主站记录契约

已有 P0 packet/APDU/object 三表和主站 `master_observed_point` 日志。前者含包索引、TCP flow、APDU/重组引用、COT/type/IOA、`available_at`、数值状态，现仅投影对象 QDS 原值；后者有 COT、值和质量有效位，缺逐条稳定的包/APDU/对象关联及通用品质位。流 ID、协议序号和主站应用连接轮次需要显式区分。当前输出主线仍是 W10/30/60 站点窗口和分离的标签、规则、索引。旧契约具备因果读取和独立 QC 的基础，缺统一 $e_k$、有版本的 $G_0$、按可见时刻构造的 $U(t)$ 入口及逐点轮次真值。历史记录只读投影时将可追溯部分映射，缺失或关联歧义保留，尤其不得反推终端生成/轮次真值。[对象与品质投影](../../src/pvcomm/pipeline/iec104_parser.py#L98) · [主站回调](../../src/pvcomm/protocol/c104_runtime.py#L634) · [观测写入](../../src/pvcomm/protocol/c104_runtime.py#L945) · [窗口导出](../../src/pvcomm/pipeline/longrun_features.py#L337) · [可见性检查](../../src/pvcomm/pipeline/observable.py#L287)

### 1.5 场景覆盖

“已有”指直接有机制及配置或留存依据。“有缺陷”指有可复用部分但缺目标机制或对照。“缺失”仅针对当前代码、配置及留存材料中未找到的指定场景。

| 组别 | 目标 | 旧版状态与证据 |
|---|---|---|
| 研究一 | 同物理条件 × 正常、丢失致基准失步、时延、积压 | 有缺陷。旧 `run_pair` 提供配对，A02 有真实延时与排空，A01 有链路中断。无独立基准失步真值及可控积压配对。[配对](../../src/pvcomm/scenario/pairs.py#L23) · [损伤枚举](../../src/pvcomm/config/faults.py#L33) |
| 研究一 | 同通信条件 × 晴天、碎云快变、低光照 | 有缺陷。晴/云/云影配置和太阳模型可复用，冻结 A 共用小时来源与模拟云场，缺真实跨传感器的三工况受控配对。[晴天](../../configs/v0.2-clear.yaml) · [云影](../../configs/v0.2-cloud_shadow.yaml) · [来源限制](../reports/PVComm_科研可行性重新评估报告.md#L173) |
| 异常 1 | GI/主动上报掩盖单点周期停报 | 有缺陷。A04 屏蔽一组测点的多种上送，不能证明同一 IOA 周期缺失时其他 COT 仍有效。[A04](../../src/pvcomm/protocol/terminal_faults.py#L93) |
| 异常 2 | 跨轮迟到与轮次歧义 | 有缺陷。A02 有附加时延，缺轮次真值及流内多候选对照。[延时配置](../../src/pvcomm/config/faults.py#L48) · [旧遥测调度](../../src/pvcomm/protocol/c104_runtime.py#L259) |
| 异常 3 | 单点平滑历史片段重放 | 缺失。冻结注入仅六类；回放界面读取既有证据。[故障枚举](../../src/pvcomm/config/faults.py#L65) · [回放模块](../../src/pvcomm/web/pair_replay.py) |
| 异常 4 | 整站同步片段重放 | 缺失。缺共享历史源窗、各点相位保持及配对标签。[故障枚举](../../src/pvcomm/config/faults.py#L65) |
| 异常 5 | 正常范围内局部隐蔽 FDIA | 缺失。六类无内容偏差机制和正常包络对照。[冻结故障表](../../PVComm_长时联合仿真数据集建设方案_V1.1_冻结修订版.md#L86) |
| 异常 6 | 60/70 kW 连续发令归属歧义与缺报 | 缺失。发送锁与规划均禁止同站待确认重叠，旧超时隔离不是联合归属。[发送锁](../../src/pvcomm/protocol/c104_runtime.py#L824) · [规划](../../src/pvcomm/business/planning.py#L146) |
| 异常 7 | 1001 持续更新而特定指令反馈缺失/迟滞 | 有缺陷。A05 支持 ACT_CON 迟滞且遥测可持续，有 A6 f007 证据；A06 同时抑制 1001/1006，缺 ACT_CON 到达、仅 1006 缺失且周期 1001 持续的受控对照。[案例](../reports/PVComm_科研可行性重新评估报告.md#L181) · [A06](../../src/pvcomm/protocol/terminal_faults.py#L108) |
| 异常 8 | 通信及 1006 正常、实际功率未跟踪 | 缺失。运行设备模型按已接受限值及可用功率推进，通信故障集合无独立执行偏差机制；拒控和可用功率不足属于正常对照。[功率推进](../../src/pvcomm/power/device.py#L23) |
| 负例 1 | 云影过境、跨站时差、密集主动上报 | 有缺陷。合成空间传播与死区触发已有，无公开实测跨站时差及逐点突发对照。[云场](../../src/pvcomm/weather.py#L59) · [主动上送](../../src/pvcomm/protocol/c104_runtime.py#L271) |
| 负例 2 | 合法单站限发 | 已有。冻结正常控制及验收含合法单站任务。[计划](../../src/pvcomm/pipeline/longrun_schedule.py#L238) · [汇总](../progress.md#L1700) |
| 负例 3 | 授权维护与恢复宽限期 | 已有。冻结计划与独立恢复验收区分普通维护与 A08，存在真实实验室回归。[恢复测试](../../tests/lab/test_maintenance_runtime.py#L27) · [长时记录](../progress.md#L1700) |
| 负例 4 | 合法 ACT_CON 否定确认 | 已有。正常计划包含拒控样本，回调失败分支、QC 与超时区分。[计划](../../src/pvcomm/pipeline/longrun_schedule.py#L238) · [回调](../../src/pvcomm/protocol/c104_runtime.py#L345) · [事务测试](../../tests/unit/test_command_correlation.py#L153) |
| 负例 5 | 正常 1006 先于 3001 ACT_CON 到达 | 有缺陷。实现允许在 SUCCESS 前发 1006，欠实际 P0 到达顺序对账、交错条件和独立统计。[回调](../../src/pvcomm/protocol/c104_runtime.py#L345) |
| 边界扫描 | 同一 80→60 kW，P_avail=40/60/64/70/90 kW | 缺失。已有可达功率 Oracle 审核、低功率分层，缺同一切换的五点反事实和定位集合判据。[可达功率测试](../../tests/unit/test_command_correlation.py#L198) · [既有分层限制](../reports/PVComm_科研可行性重新评估报告.md#L159) |

### 1.6 开发效率与保留边界

真实 c104 管理 TCP 与 APCI、START/STOPDT/TESTFR、序号、重传、COT 及命令接收；真实运行保留 NetEm、P0/P1、时钟、独立 QC 和接受后推进功率。在记录层重复试验可复用确定性气象、终端状态机、主站匹配、时间查询、评分及故障/正常对照，免去每组重复跑实时协议和解析。历史 QC 的 SQLite/Arrow、功率独立复算、分区发布继续使用；长时流程的独立入口保持版本化。当前瓶颈主要是 RTU 融合物理、调度与传输，及科研评测直接依赖整次采集，而非 CLI/UI 数量不足。[真实编排](../../src/pvcomm/scenario/lab_worker.py#L180) · [解析与索引](../../src/pvcomm/pipeline/longrun_evidence.py#L27) · [历史流式处理](0026-v04-streamed-evidence-processing.md)

## 2. 三层设计

### Layer 1 · 可复用物理真值

V2 独立读取 MIDC 的 Oahu 1 s GHI ZIP。按 HST 自然日分组，05:00:00–20:00:00 两端均含，共 54,001 个采集秒点。仅在该固定网格计算 ≥99% 和连续缺口 ≤5 s，夜间未观测。17 路水平辐照剔除两列倾斜通道后按原始时间轴对齐。2010 年 6 月 510 个传感器日完整率并列 100%，在满足空间与跨站时差要求的候选中选取 AP_7、AP_3、DHHL_9。原始数据及任何子集禁止公开再分发，发表时须注明 National Laboratory of the Rockies 并引用 Sengupta 与 Andreas，DOI 10.5439/1052451。[MIDC 条款](https://midcdmz.nlr.gov/apps/go2url.pl?site=OAHUGRID) · [字段](https://midcdmz.nlr.gov/apps/html.pl?site=oahugrid;page=raw_ghi) · [坐标](https://midcdmz.nlr.gov/apps/html.pl?site=oahugrid;page=instruments)

冻结两类资产。第一类是外生气象、可用功率、负荷、初态和器件参数，配对以内容哈希锁定。第二类是由同一响应核、实际接受事件和电网求解产生的条件轨迹，按外生输入、参数、接受时间线哈希缓存。固定 **实际** 物理轨迹的配对白名单仅含监测侧改动或接受时间线相同的运行；通信变化改变了命令接受时刻时，共享外生轨迹并允许实际出力分叉，作为独立反事实类别。真实入口在终端接受后推进状态，复用可用功率和静态输入；馈线结果跟随实际 P/Q。沿用容量、并网、可用功率硬约束和升降速率。另提议仅在有验证目标时引入独立死时/跟踪偏差，显式保留限值接受、爬坡中、稳定、保护、执行偏差，电网不收敛记无效。真实及模拟响应均属仿真，气象实测来源不等于有实测光伏功率。

式（2/15）先在恒定外生条件下验边界，`80→60 kW` 在 40/60/64/70/90 kW 的稳态分离量分别为 0/0/4/10/20 kW。仅稳定后、观测有效且隔离误差区间时给确定定位；区间重叠返回相容原因集合。建议分离准则使用两个稳态不确定区间严格不相交，等号归歧义。例如两侧各 ±2 kW 的**测试夹具**应在 64 kW 仍歧义，70/90 kW 具备区间分离；是否能进一步定位取决于 ACT_CON、1006、1001 等联合证据。正式半宽由研究一验证集分位数区间动态校准，严禁使用 1008 同链路观测默认充当独立真值。

### Layer 2 · 状态机与真实通信

以可注入时钟的纯 Python 核管理每点周期相位、死区、GI、会话切换、命令接受与响应意图。周期、主动、GI 各有来源；COT 1、3、GI 20（组召唤 21–36 保留独立语义），总召 ACT/ACT_CON/ACT_TERM 保留独立协议事件，周期应到义务只由合法同流周期记录核销。点级 $B_{n^-}$ 按“生成并交付发送端接受”的终端事件更新，更新独立于主站接收；抑制生成或本地入队失败不更新，GI 默认不改基准，仅越死区主动成功送栈更新。同一步周期与主动都发，分别记录真实 COT。未确认送栈结果与传输失败分别记载。夹具用严格 $>\delta$，例 100→108→110 kW、$\delta=5$ kW、108 已交付发送端但主站期限内未收到，则 110 对终端基准差 2、对主站上次可见差 10。日志真实 $B_{n^-}$、候选 $X_n$、前/后基准、决策逻辑时刻、生成 $g_k$、机制、入队及传输状态分列。TCP 级丢包经重传可能表现为迟到或无业务影响；必须用实际应用送达证据确认缺失，不能以网络参数命名样本结局。

同站 3001 多待决设计采用截止独立的发送/确认/接受目标回报/功率证据阶段，支持先见 1006 后见 ACT_CON。先保留现有同步发送，Phase 1 验证固定 c104 版本能否通过受支持的栈接口实现同点有限在途命令、真实确认和值隔离；待决事件必须捕获不可变命令值，防止共享 point 被覆盖。若公有 API 仍串行/无法保证正确关联，将真实场景标为阻塞或仅验已支持子集，同站重叠记录保持补充资格。需要升级协议栈或改接口时另报证据、影响和回归，禁止伪造报文或绕过协议栈取得“通过”。`task_id` 是本地标识，始终不写入线协议或把它假设为响应已知归属。

| 执行路径 | 合格用途 | 证据 |
|---|---|---|
| 实时 c104/lib60870 + 授权隔离 Linux NetEm（与历史 WSL 拓扑等价） | 正式闭环及核心科学结论使用的机制样本 | 原始 P0/P1、RTU/主站日志、设备接受和物理真值、版本与 QC；真实协议以单倍实际时间运行 |
| 确定性记录变换与状态机运行 | 单测、补充异常消融、匹配和统计研究 | 新目录、独立来源分类与父输入哈希、变换版本和种子、保留干净父本。记录变换不导出虚构 PCAP，不与正式闭环汇总分母混用 |

### Layer 3 · 主站单端记录及离线隔离

下列为版本化 Parquet 契约。$e_k=(a_k,i_k,j_k,c_k,v_k,m_k)$ 遵循下文第 4 节决议。无报文的周期机会由公开点表和在线时间轴生成独立查询对象，不能在到达表伪造接收行。

| 产物 | 粒度及关键字段 |
|---|---|
| `master_records.parquet` | 每行一个主站侧 ASDU 信息对象。$a_k$ 为 `available_at`，$i_k,j_k$ 为 `station_id,ioa`，$c_k$ 为 `type_id,cot`，$v_k$ 为 `value`，$m_k$ 含品质与字段状态、时标存在标记、方向、否定确认、测试位及包和会话引用。无可证应用时刻则保持空并禁入在线查询。会话和维护由主站日志另行投影。[字段字典](../data-dictionary-simulation-v2.md) |
| `control_transactions.parquet` | 一项主站已知命令/事务的一条创建记录及版本化阶段更新，键为本地 `transaction_id` 与版本。有目标、站点、IOA、会话、发送事件、独立阶段时限、候选有效回报引用、状态/删失原因和每次 `available_at`；匹配候选保留歧义。周期 1001 只更新功率一致性证据，绝不推进确认阶段或重置因指令产生的等待。 |
| `G_0` / `U(t)` | $G_0$ 为决策前可获得的拓扑、点表、上报节律、业务关系和允许公开的配置，有版本、有效区间和来源；禁用事后状态及注入标识。$U(t)$ 为截至 $t$ 已知的调控发令、授权维护及会话通断日志，按合法信息到达构图，支持等时确定排序。 |
| `ground_truth/terminal_baseline_truth.parquet` | 逐点机会、终端基准前后值、$g_k$、产生/尝试/入栈结果、真实轮次和事后输运关联，含未生成和缺失状态。 |
| `ground_truth/physical_truth.parquet` | 物理时间、真实可用功率、已接受限值、爬坡与实际 P/Q、电压、潮流质量及原因。 |
| `ground_truth/anomaly_labels.parquet` | 注入、输运影响、业务违约、可观测异常、工况、范围、标签状态分别记载；关联真实轮次、执行及反馈归属，保持恢复/截尾/不可辨识状态、证据索引和首次合法判定时刻。 |

原始 wire 可用时刻计算只依赖 P0 最后必要片段。需应用可用的值或确认采用 P0 重组完成与对应主站应用发布的较晚时刻，时钟分开记录；关联有歧义或应用不可证时置未知，并排除于要求应用可见的入口。保留 TCP 重传统计，记录层按可证实的已交付 APDU 去重。在线预测严格取 `available_at < u` 的 $\mathcal H_{u^-}$。已到量测核验可到达后触发，但构图前移除待检值及整个屏蔽分组的派生特征，覆盖节点、归一化、缓存、边构造和模型输入；发布时间相同的一批只能按显式决策语义确定可见性。拒用未来 ACK/1006/1001、P1、真值、注入/文件名、父本 ID 和评价标签作模型输入。分组先于样本构建；来源、重复历史片段及配对的传递闭包不跨分区；适配/归一化/校准参数只用对应训练或授权验证数据。Oracle 通过独立导出目录及读取权限隔离。

### 式（1）—（15）与验收职责

| 公式 | 支撑及验证责任 |
|---|---|
| 1、3 | 单端可见的记录、任务、工况和关系定义；逐符号确认定稿，维持点级时间与来源映射。 |
| 2、15 | 受限稳态、真实接受后的爬坡，五点反事实及容差敏感性；区间重叠返回相容集合。 |
| 4–5 | 三层异构图，构图前分组屏蔽，固定输入扰动试验验证潜在泄漏；此阶段定义接口与测试，不训练模型。 |
| 6–8 | 逐轮次到达输出；主动到达分解为 $P(\text{生成}\mid\mathcal H)\,P(\text{送达}\mid\text{生成},\mathcal H)$，两个机制用隔离真值评价；输出分组正常分位数区间 $[L^{\boldsymbol\rho},U^{\boldsymbol\rho}]$ 及区分阶段结局与截尾的离散竞争风险。 |
| 9–10 | 周期概率加权缺报、单调流内跨轮迟到匹配；分位数标准化偏离与严格非重叠历史片段对比，参考片段在查询前可用。 |
| 11 | 独立阶段等待和时限，1001 反向排除不相容归属；回报容量约束为一，保留拒绝、缺报、迟报及乱序相容路径。 |
| 12–14 | 滑窗累计代价截断 $\tau$，固定顺序的 Top-K 剪枝和可诊断的剪枝敏感性，输出相容路径异常交集（必然）／并集（可能）；当剪枝可能改变集合时标不确定。小夹具以全枚举核对。 |

六项必需门禁：

| 测试 | 必须断言 |
|---|---|
| `test_no_oracle_columns` | 在线 API、导出、图输入使用同一白名单，拒绝真值、P1、私有 provenance、潜在标签代理；依赖闭包也过检。 |
| `test_online_visibility_causality` | 未到预测严格小于决策时刻；时间并列、跨分片重组、时间戳倒序、未来回报、跨午夜及未到期限；替换/扰动待检组与未来值，合法输入/相关输出不变。 |
| `test_baseline_drift_on_packet_loss` | 100→108→110、阈值边界、发送失败、掩码、重传最终到达及 GI；主站可见值不等于终端基准。 |
| `test_gi_not_filling_periodic_round` | 同一 IOA 收到 COT 3/20，COT 1 的轮次仍缺；跨轮迟到的记录不能同时归属两轮。 |
| `test_consecutive_cmd_overlap` | 含不同和相同命令值、同会话重叠、1006 先到、负确认、跨会话排除、候选归属一对一、遗漏与 1001 不重置等待。 |
| `test_identifiability_boundary` | 五个可用功率点、容差等号、低质量/无独立观测、爬坡未稳及多候选；集合输出与小规模全路径枚举一致。 |

## 3. 相对 V1.3 的口径变更与兼容

以下为批准的版本差异。V1.1 正式 A/B 和历史 V2.0 继续按原证据、版本与标签解释。

| V1.3 章节 | 原因和变更 | 影响、兼容、验证 |
|---|---|---|
| §1、§4、§15 | 合作方资料取消；公开气象驱动仿真，按秒级多传感器替代新实验的小时保持，物理核明确稳态、限速与条件轨迹 | 新 adapter/config、物理、电气 QC、数据卡；小时路线保留。做单位/时标、跨站时差、限值响应和配对哈希验收。外部有效性限于模拟假设。 |
| §5、§11.2 | 站点上送改为点级独立机会、严格死区及可审计基准，GI/主动与周期轮次分开 | 新状态机、点表与数据字典；原站点周期和旧阈值按版本走旧模式。验证 COT、边界和失步。 |
| §5、§10、§11.2 | V0.1 同站防歧义限制改为 V2 有限并发候选归属，允许 1006 先到，独立阶段时限 | 新调度及主站投影，旧安全串行入口保留。实测 API、乱序和恢复；不得将本地 ID 当线协议字段。 |
| §6、§8–9、§13 | 原六类扩展为本论文八个精细机制、五类负例、两类配对与边界表；区分正式真实运行和补充记录级注入。采集不启用 WSL，无新增长时规模承诺 | 新场景组与用途版本，旧六类和 18 组合不改；按真实可得证据分别入账，原验收不与新覆盖等价。 |
| §10–12、§16 | 单端记录、阶段事务和因果图为核心输入，窗口保留为基线；离线真值权限独立 | schema/字典、导入导出及回放；旧 Arrow/Parquet 可读映射，未记录字段可空，禁止补造。不扩 UI。 |
| §12、§14–15 | 逐点轮次、候选归属与可辨识集合成为新增评价，原 `service_violation` 仍按分层保留。独立组和覆盖证据为分母，强规则继续作同信息基线 | 新事件级指标及泄漏门禁，旧评分不会与新精细异常合并。保留困难、不可辨识和未知样本，报告误报、延迟、覆盖、歧义、无端点和截尾；禁止以 F1 升降作为数据门禁。 |

| 处理 | 现有模块 |
|---|---|
| 保留复用 | `power/solar.py`、`power/device.py`、`power/feeder.py` 的模型约束，`capture/`、`network/`、`clock.py` 和 `qc/protocol_index.py` 证据链，`scenario/isolated_runner.py` 真实运行入口，`storage/hashing.py`、`pipeline/longrun_release.py` 冻结发布器，`experiments/baselines.py` 旧基线。 |
| 定点修复/扩充 | `weather.py`、`config/weather.py` 加新输入适配；`pipeline/iec104_parser.py`、`storage/parquet.py` 加新版本对象关联和支持类型品质位；`qc/feedback.py` 保留物理采样关联供离线核验；按新门禁查明会话时钟尾部再改证据投影。 |
| 版本化重构 | 将 `protocol/c104_runtime.py` 的报告/命令策略抽为纯核心，运行适配保留，`protocol/confirmation.py`、`business/schedule.py`、`business/planning.py` 仅 V2 支持多待决；`power/runtime.py` 复用外生轨迹；`pipeline/observable.py` 扩展到记录义务及独立事务，旧规则入口保留。 |
| 从 V2 主路径退役 | 整站单基准且忽略发送结果的上送策略、单 pending 的唯一归属假定、依赖后验唯一标签的训练构图、站点窗口作为核心产品的路径。冻结版本仍可运行并对照。 |

## 4. 已批准的研究口径

1. 公开输入首选 NREL Oahu Solar Measurement Grid 1 s，缓存于 Git 忽略的 `data/raw/oahu/`，附来源、许可及 SHA-256。按夏威夷自然日的 54,001 个采集秒点逐传感器要求原始有效率 ≥99%，最大连续缺口 ≤5 s，短缺口仅在物理层线性插值并标记。用 pvlib erbs 分解 GHI，冻结温度和阵列参数。17 选 3，按约 300–800 m 间距、空间排列、实测云影滞后和完整率冻结映射，余站留作外推。合成数据仅用于独立测试。
2. 式（1）依次为主站解析可用时刻、站点、IOA、(type_id,cot)、可空值、品质与可用性元数据。以单调时间映射 UTC，严格早于决策时刻的记录才能用于预测，同刻先预测再整批更新。核验前屏蔽待检值及其派生依赖。G0 包含设备、RTU、测点、控制对象、容量、周期、死区、馈线、空间关系和共用终端。每点首个采样初始化独立基准，仅严格越死区且 sent_attempt 才更新，local_failed 保留旧基准。baseline_update_on_periodic 与 baseline_update_on_gi 均默认 false。基准、采样、生成时刻、真实轮次、发送状态和可用功率仅写 ground_truth。
3. Phase 1 以 c104 2.2.1 真实回环探测同站 3001 间隔 1–3 s 的在途能力，以 P0 核验各自 1006、ACT_CON 及顺序。正式异构周期、主动与失步、GI 干扰、积压跨轮、正常及异常单指令、交错到达均需 c104 + NetEm + P0/P1。仅通过在途验证后才纳入连续命令主证据。Phase 1 实测该版本在同点首笔待确认时拒绝第二笔。维持原版本，极短间隔重叠归属歧义转入独立补充表；单笔 1006 早到已获主动延迟肯定确认条件下的回环 P0 证据，尚待正式双端验证。
4. 依自然日及配对组分割 train/val/test，各分区均覆盖晴天、碎云快变、阴天低光。P1 固定物理，对照正常、3%–8% 丢包、2–6 s 突发积压。P2 固定通信，对照三种光照。八项机制按 §1.5 顺序冻结为 1001 停 2/3/5 个周期且保留 GI 或主动、跨轮延迟 1.2–2.5T、同点同方式 3–10 min 非重叠波动历史平滑重放、整站同步历史重放、包络内慢变 0.5–1.5%/min 或缩放 ±12%–25% 或偏置 ±10%–20% 额定、间隔 1–3 s 连续命令与单条反馈歧义、1001 正常而特定反馈迟滞或缺失、1006 正常的设备执行偏差对照。五类困难负例各报 FPR。
5. 式（15）按执行延迟和爬坡率确定过渡期。80→60 kW 切换后 p≤60 为不可辨，60<p≤60+两侧半宽和为临界重叠，稳态预测区间严格分离方可区分。固定 ±2 kW 仅作测试。式（14）输出 (detected, F_common, F_possible, status)，状态为 normal_compatible、localized_unique、localized_common_set、detected_unlocalized、undetermined_pruned、empty_compatible_check_model。剪枝可能漏解或证据不可辨时禁止唯一定位。
