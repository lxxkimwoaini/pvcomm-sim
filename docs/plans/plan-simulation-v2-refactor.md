# PVComm 联合仿真 V2 分期重构与验收计划

状态：Phase 1 已授权。设计依据为 [ADR-0034](../decisions/ADR-0034-simulation-v2-aligned-with-thesis.md)。执行以 ADR 第 4 节为准。以下三期依次单独授权；阶段内合并交付，先验证最小机制。Phase 2/3 的 CLI、配置与测试为计划入口。旧版 parse/qc 参数以现有 CLI 为准。

## Phase 1 · 物理输入、逐点基准、主站记录与在途探针

**前置依赖。** 研究口径按 ADR-0034 §4 冻结。先用确定性 fixture 开发，候选源不可用时将实测适配验收记为待完成。

**改动范围。** `src/pvcomm/power/{oahu,trajectory}.py`、`protocol/{reporting,confirmation,c104_runtime}.py`、`capture/loopback.py`、`scenario/loopback_probe.py`、`qc/pcap.py`、`pipeline/master_records.py`、`cli.py`，以及 V2 配置、公共 schema、[数据字典](../data-dictionary-simulation-v2.md) 和测试。新输入和记录接口独立于 V1.1 发布器。保留旧版天气与调度入口。Phase 1 使用真实 P0 和主站日志，Phase 2 承接多站、双端与网络损伤验收。

**验收命令。** 使用项目已按锁安装协议、power、data 与 dev 组的环境。以下示例为 Bash，Windows 将 python 替换为项目虚拟环境解释器并采用 PowerShell 环境变量语法。回环探针仅适用于安装 Npcap 的本地 Windows 环境。每次指定新的输出目录，FROZEN_RUN 指向有 P0 和主站日志的已完成旧运行。

```bash
python -m ruff check .
python -m ruff format --check .
python -m mypy
python scripts/generate_schemas.py --check
python -m pytest -q -m "not lab"
python -m pvcomm.cli build-physical-trajectory --config configs/v2/physical-fixture.yaml --output-root "$V2_OUTPUT/fixture"
python -m pvcomm.cli build-physical-trajectory --config configs/v2/physical-oahu.yaml --output-root "$V2_OUTPUT/oahu"
python -m pvcomm.cli probe-c104-overlap --config configs/v2/loopback.yaml --output-root "$V2_OUTPUT/probe"
python -m pvcomm.cli export-master-records --run-dir "$V2_OUTPUT/probe" --output-root "$V2_OUTPUT/probe-records"
python -m pvcomm.cli export-master-records --run-dir "$FROZEN_RUN" --output-root "$V2_OUTPUT/legacy"
```

**门禁。**

- 逐点独立基准、严格大于阈值、发送失败、分离 COT、周期与 GI 消融开关、同刻先预测后更新和基准失步回归均须通过。回环探针记录发送尝试、真实上线路径和各自回报。成功完成探针与栈支持在途分开判断。两条命令均上 P0 且第二条早于首条确认、时差 1–3 s，两个目标均完成回报并与应用一致，方可认定支持。已观察到原生拒绝，执行补充套件裁决。
- 按 HST 自然日的 05:00:00–20:00:00 共 54,001 个采集秒点验收。每传感器原始完整率 ≥99%，连续缺口 ≤5 s 且可双侧插值，夜间记未观测。
- 至少 3 路 fixture 同一秒网格，单位、UTC、0/缺测/坏质量和故意错位检测全过。公开路线用至少 3 路同步传感器验证一个晴天、一个碎云及一个低光窗口，每类至少 10 min，源时标零人为偏移，样本覆盖及缺口逐站记录。选定的跨站云影事件要能按预注册方法从原始数据核验非零时差及测量分辨率；采样不足、站间时差或许可无法核实则继续标待验。完整源哈希与派生规则全登记。
- 相同外生输入、参数和接受时间线两次构建输出逻辑内容哈希一致。有效物理行 100% 满足功率、爬坡和 P/Q 约束，潮流有效行 100% 收敛，物理失败及遮罩可定位。单步爬坡用既有解析夹具对照，稳态五点分离量为 0/0/4/10/20 kW。
- 记录主键重复、外键错误、空/零混淆、已可证必填字段缺失均为 0。验证一个 TCP 包含多 APDU、跨 TCP 段及跨分片、多个对象、序号回绕/连接重建、重传、无信息对象及各支持类型质量位。歧义和未知必须有独立计数及证据映射。
- `test_no_oracle_columns`、`test_online_visibility_causality` 在记录接口零失败；至少覆盖严格时间边界、未来消息扰动与待检值及派生项依赖。旧运行已校验的源文件哈希及出入边界前后相同。

## Phase 2 · 终端报告语义与真实通信闭环

**前置依赖。** Phase 1 验收通过并获得单独实施授权。正式闭环使用获授权、与历史隔离拓扑相容的 Linux 服务器；WSL 依据当前冻结执行纪律保持停止。可只用 Phase 1 合格 fixture 验证协议，公开源验收单独记账。

**改动范围。** `src/pvcomm/protocol/c104_runtime.py`、`confirmation.py`、点级状态核心，`business/schedule.py`、`business/planning.py` 的 V2 入口，现有 `scenario/isolated_runner.py` / `lab_worker.py` 接线、专用 V2 配置及 `qc/` 的证据核对。保持旧运行调度。依据 Phase 1 探针裁决同站并发准入。新需求仅在自有隔离资源中验证。

**验收命令。** 以下门禁配置、测试文件和 V2 QC profile 在本阶段新增。测试文件含纯状态核心用例和调用现有解析/QC 的受控 lab 用例。真实冒烟只启动一份，联合编排登记每一步退出状态。

```bash
uv run pytest -q tests/unit/test_command_correlation.py tests/unit/test_v2_terminal_state.py
uv run pytest -q tests/contract/test_master_records.py
uv run pvcomm run --isolated --config configs/v2/lab-smoke-10m.yaml --output-root "$V2_OUTPUT/smoke"
uv run pvcomm parse --parquet --run-dir "$V2_SMOKE_RUN"
uv run pvcomm qc --profile simulation-v2 --run-dir "$V2_SMOKE_RUN"
```

**门禁。**

- 纯核心重复执行两次，逐点机会、意图、候选状态和排序一致。 `test_baseline_drift_on_packet_loss`、`test_gi_not_filling_periodic_round`、`test_consecutive_cmd_overlap` 零失败；包括 100→108→110、阈值等号、本地发送失败、GI、跨轮迟到、60/70 kW 及同设定值重叠、正常 1006 先到、合法拒控、1001 连续更新而阶段等待持续。小夹具用全枚举核对每条响应容量为一。
- 10 min 实际有效采集，3 站各覆盖周期、主动、GI、正向调控和可追溯的关闭。真实对照至少有 1 次同会话正常 1006 先到（用 P0 顺序证明）、1 次合法否定确认、1 次真实断链后完整 STARTDT→OPEN→GI→调控。同站在途能力若通过，至少见到 1 组第二条真实发送先于第一条确认，且回报均有可核验证据；不支持时标明实际通过的子项，重叠机制正式准入保持阻塞，按 ADR 裁决后再进入相应正式实验。
- 保持 V1.3 及旧冻结更严格条件：独立确认的完整 APDU 解析率 ≥99.5%，原型抓包工具报告丢失 0，关键时间对齐 P99 ≤100 ms。另报最大值和分会话尾部，未解释的关键时间逆转或歧义关联不能进入有效证据。关键场景回报 100% 可定位到合法线证据和需要的应用日志。技术无效、TCP 重传、ASDU 迟到及终端未生成各自计数。
- 真实调控仅在终端接受后改变已接受限值。核对所有固定冒烟用例期望的 P0/P1、日志、物理和 COT 归属；故障场景按证据区分缺失及迟到，正式业务条件和既有旧版回归均通过。

## Phase 3 · 科研场景、因果评测与独立验收

**前置依赖。** Phase 2 明确真实已验范围；签字冻结八类机制的真实/补充准入、场景组与来源分配、容差及目标强度、最低独立重复数。阶段收尾必须分别列出每类机制的状态；未获真实机制证据的场景只能进入补充套件。统一采用同权限的规则、或简单单流/单事务基线进行对照。模型拟合及任何新的长时生产另行授权。

**改动范围。** `src/pvcomm/config/` 的 V2 场景与配对、`scenario/pairs.py` 的 V2 入口、`pipeline/master_records.py` 与记录级补充变换、`pipeline/observable.py` 的新因果读取，`experiments/` 的确定性匹配与评分参考件，`qc/` 的泄漏和边界核验。新增 V2 配置、上述 schema/字典的正式版本及相关测试。补充记录不能改写干净父本、不能覆盖冻结快照。

**验收命令。** 先跑确定性矩阵与短夹具，然后用约 2 h 真实验收确认资源与跨日/恢复等工程能力。决定是否将有效样本纳入发布时读取独立 QC 及来源资格，不能用单一长跑代替独立配对组。

```bash
uv run pytest -q tests/contract/test_master_records.py tests/unit/test_v2_terminal_state.py tests/unit/test_v2_identifiability.py tests/integration/test_v2_scenarios.py
uv run pvcomm evaluate-simulation-v2 --config configs/v2/scenario-matrix.yaml --output-root "$V2_OUTPUT/matrix"
uv run pvcomm run --isolated --config configs/v2/lab-acceptance-2h.yaml --output-root "$V2_OUTPUT/acceptance"
uv run pvcomm parse --parquet --run-dir "$V2_ACCEPTANCE_RUN"
uv run pvcomm qc --profile simulation-v2 --run-dir "$V2_ACCEPTANCE_RUN"
```

**门禁。**

- 覆盖 4 个同外生物理条件的通信分支（正常、失步、时延、积压）与 3 个同通信设置的光照分支；涉及固定实际 P/Q 的配对对比实际轨迹哈希，命令接受变动的对比外生哈希及分叉接受证据。各控制变量有内容哈希及条件清单。
- 八类精细异常、五类困难负例和五点边界的机制夹具全部覆盖，每类至少 1 组带明确证据的正/负对照或合法行为，全部保留时间、范围、已知/未知及机制判据。此为可执行的最小机制覆盖门槛；论文统计的独立组规模另行冻结。单点/整站历史片段不与目标区间重叠、不跨分区；整站保持预期共变关系。局部失真与正常包络核对，区间内仍保留干净对照。连续发令核验等待时钟、联合归属及可辨性，5 个正常负例逐个验收真值及协议解释。
- 六项 ADR 必需门禁零失败。在线 Oracle 列、未来依赖、待检组合泄漏、无效响应重复归属及跨分区来源/历史模板/配对交叉各为 0。精确枚举对比的小样本报告路径交/并集，Top-K 的敏感性、无端点、截尾、不可判定及低照度归属歧义单报。
- 2 h 真实采集使用三站和独立输出，按真实时钟跨选定的 UTC 午夜，至少验证一次计划维护恢复与一次链路恢复。延续 Phase 2 解析/捕获/时间对齐底线，关键有效事件证据全可追溯。拟沿用同等后处理槽的工程上限 RSS ≤8 GiB、临时盘峰值 ≤15 GiB，实际记录 GB/h、P99 与尾部和协议指标，避免推广为 168 h 科学验证结论。停采后正常排空，无残留本次资源。
- 评估输出按正式/补充来源、独立运行组、工况、机制与强度分层；报告误报、延迟、可评价覆盖、歧义率、已知/可能定位及基线差异。低强度退化与未违约样本保留；不以 F1 达到或压低到某值作为准入，不按被测算法结果筛选样本。未知/技术失败分别留档。

## 执行与停线

阶段命令成套授权。真实任务超过 5 min 时，按仓库约定在服务器用独立 `setsid` 或 `nohup` 作业；启动前只读核查挂载、可用内存 ≥16 GiB、预期批次实测预算 +20 GiB 余量，使用授权自有路径。10–30 秒确认进程存活、日志正常后回报 PID、输出、日志、耗时和查看命令，结束该轮，按后续用户指令读取结果。保持 WSL 停止，禁止复用既有运行根或覆盖可信历史证据。

同一阻塞两次处理无实质进展即报告根因和备选路径。优先沿工作入口检查 diff、直接相关测试、退出状态和证据；阶段摘要只在获准实施后按仓库约定记录。本轮不执行任何阶段命令。
