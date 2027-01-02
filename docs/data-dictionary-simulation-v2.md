# 联合仿真 V2 · Phase 1 数据字典

## 公开输入与离线物理表

来源为 Sengupta, M. & Andreas, A. (2010), *Oahu Solar Measurement Grid*, NREL DA-5500-56506，DOI 10.5439/1052451。MIDC 要求在发表时显著注明 National Laboratory of the Rockies 并引用数据，禁止公开再分发原始数据及其子集。本地缓存置于 `data/raw/oahu/`，包括 `201006.zip`、`SOURCE.md` 和 `SHA256SUMS`。从项目根运行 `Get-FileHash data/raw/oahu/201006.zip -Algorithm SHA256`，与配置的 `archive_sha256` 核对。加载器直接读取 ZIP 并验摘要。[站点及条款](https://midcdmz.nlr.gov/apps/go2url.pl?site=OAHUGRID) · [月档](https://midcdmz.nlr.gov/oahu_archive/rawdata/Oahu_GHI/201006.zip) · [字段定义](https://midcdmz.nlr.gov/apps/html.pl?site=oahugrid;page=raw_ghi) · [传感器](https://midcdmz.nlr.gov/apps/html.pl?site=oahugrid;page=instruments)

| 仿真站 | MIDC 传感器 | 原始字段序号，从 1 计 | 纬度、经度 |
|---|---|---:|---|
| PV01 | AP_7 | 20 | 21.31478, −158.07785 |
| PV02 | AP_3 | 17 | 21.31281, −158.08163 |
| PV03 | DHHL_9 | 10 | 21.31268, −158.08688 |

自然日以 HST（UTC−10）分组。原始字段为秒、年、年积日、HST 时分和 19 路测量。排除两路倾斜辐照。固定采集网格从 05:00:00 到 20:00:00 含两端，54,001 秒，夜间未观测。缺行、非有限值、−99999 计缺测，逐传感器原始完整率至少 99%，只对双侧有观测且 ≤5 s 的缺口做线性插值，其余整日拒绝。保留原档中的传感器负偏，物理计算下限为零。窗口均为左闭右开，禁止按云影时差移位。

`configs/v2/physical-oahu.yaml` 记录 2010-06-07 09:40 HST 起 600 秒碎云窗口。其余两项工程验收可由同配置将 `day` 和 `start_hst` 分别设为 2010-06-27、2010-06-28 的 12:00:00 重现。三站同期 GHI 均值与总体标准差分别约为 711±259、1023±15、204±36 W/m²，分别作为碎云、平稳高光、低光示例。碎云窗口以第一条序列中间 420 秒为参照，将相邻序列在 ±90 s 内以 1 s 步长求 Pearson 相关峰，依次为 +68 s、+66 s。窗口分类仅用于开发验收。

- `ground_truth/external_drivers.parquet` 的主键是 `station_id, source_time_utc`。列为 `ghi_w_m2`、erbs 推导的 `dni_w_m2, dhi_w_m2`、阵列面 `poa_w_m2`、`cell_temp_c`、`p_avail_kw` 和布尔 `interpolated`。温度 25 °C、风速 1 m/s、器件与馈线参数均为模拟假设。pvlib 使用 SAPM 开架双玻与 PVWatts。合成 fixture 配置拒绝实测映射，`read_frozen_drivers` 复用前检查完整配置、哈希和时标。
- `ground_truth/physical_truth.parquet` 同键增加初始限值下的 `p_actual_kw, q_actual_kvar` 和每 5 s 求解的 `voltage_pu, voltage_kv, current_a`。非潮流步留空。按初始稳态开始，随后每秒推进，受资源硬上限、并网和爬坡限制。Phase 1 参考轨迹没有命令输入。运行清单 `manifest.json` 记录源模式、有效配置、表摘要和求解步数。
- `ground_truth/terminal_baseline_truth.parquet` 逐站逐点记 `ioa, cot, baseline_before, baseline_after, sample, p_avail_kw, true_round_id, g_k_mono_ns, send_status`。首个采样为初始基准。周期、主动与 GI 的 COT 为 1、3、20。周期有真实轮次，GI 和主动轮次为空。主动及周期的生成时刻取提交发送前的单调 ns，自动 GI 取可核对的终端读回调，无法核对置空。状态为 sent_attempt、local_failed、suppressed、not_triggered。送栈成功与网络送达分开核验。探针的终端电气日志独立于 observed。

## 主站单端记录

`export-master-records` 只读已完成短运行的 P0 与主站日志，可读 Phase 1 的回环输出。按已安装点表解码 M_SP_NA_1、M_ME_NC_1、C_SE_NC_1、总召与对时对象。TCP 重组复用独立 QC 读取器，支持经典 PCAP，包括 Windows DLT_NULL。输出目录必须独立于源目录。当前为短运行内存投影，长时正式装配仍用原流水线。[机器契约](../schemas/v2-records.contract.json)

| 式（1） | `master_records.parquet` 字段及语义 |
|---|---|
| a | `available_at`，UTC ns，取 P0 完整交付下界 `wire_at` 与主站对应发布时刻较晚者，日志保留单调/UTC 取时。应用未关联则为空并设 `application_observed=false`，禁止作为在线输入。 |
| i, j | `station_id, ca, ioa`。1001 实功，1002/1003 同站量测，1006 接受目标，2001 运行状态，3001 限值指令。总召和对时 IOA 0。排除内部可用功率 1008。 |
| c | `type_id, cot, negative_confirm, test, direction`。方向相对主站为 send/receive。COT 7 与否定标志共同解释确认。 |
| v | `value` 为可空浮点或离散状态 0/1，`value_status` 区分 present、absent、non_finite。真实零保持 0。 |
| m | `quality_raw` 取 QDS 原位或 SIQ 高四位，IV/NT/SB/BL 分别为 128/64/32/16，QDS 的 OV 为 1。无品质字段留空。`quality_valid` 为可空布尔，`has_source_time` 标记源时标存在。 |
| 溯源 | `record_id` 为表内唯一键，`session_id` 为站内连接轮次。全局帧序号 `packet_id`、所有必要片段 `packet_refs`、`apdu_id, object_index` 只供核验。 |

预测通过 `online_batches(records, before)` 读取严格早于 before 的整批观测。已到核验显式传入待屏蔽的 `masked` 记录 ID 集合，先投影白名单并遮值，再派生特征。同刻先预测、整批更新。主站已知上下文由 `known_context` 取已发布维护计划、连接通断和已核实上线路径的发令。事务创建与阶段更新字段见 ADR-0034，候选联合匹配属于后续阶段。

`probe.json` 的 `supported` 表示栈在该配置下同时满足同点短间隔重叠、双回报和主站应用验收。退出 0 表示探针完成，支持性按该布尔值判断。此回环使用 Npcap 限定 localhost 指定端口。延迟肯定确认由终端接受并发出 1006 后通过 c104 原生接口完成。正式网络机制另外需要授权 Linux 隔离链路的 P0/P1 证据。


## Phase 2 验证集与证据轨

仅在本机授权的隔离 Linux 环境执行采集。以下为仓库根目录复现入口，每次选择全新输出目录。采集需要 c104 2.2.1、iproute2、NetEm、tcpdump 和已冻结的 Phase 1 三段驱动，解析需要 TShark。不得将采集输出或 MIDC 子集提交 Git。

```bash
pvcomm freeze-oahu --output-root outputs/check-days
pvcomm phase2-acquire --source outputs/phase1 --output-root /var/lib/pvcomm/review/raw
pvcomm phase2-extract --source /var/lib/pvcomm/review/raw --output-root /var/lib/pvcomm/review/records
pvcomm phase2-evaluate --source /var/lib/pvcomm/review/records --output-root /var/lib/pvcomm/review/supplements
PVCOMM_PHASE2=/var/lib/pvcomm/review python -m pytest -q tests/test_phase2.py -m lab
```

[分组清单](../configs/v2/oahu-groups.json)按 HST 日保留全部变体。三站 09:00–15:00 平均 GHI 除以 AP_3 位置 pvlib 分钟晴空 GHI 均值，≤0.50 为低光，≥0.75 且逐站 1 s 差分合并 RMS ≤30 W/m² 为晴稳，余为碎云。工程分型不代表人工云量观测。按类以带固定前缀的日期哈希排序，验证和测试各约两成，已查看的三个开发日优先给验证。仅气象信息参与分组。

[计划](../configs/v2/phase2.json)和[契约](../schemas/v2-lab.schema.json)的网络参数依次为时延 ms、抖动 ms、丢包百分数，损伤段另以前两列标记起止秒，实际变更时刻见 netem.json。每组独立三站，协议实钟 1×，每秒驱动，5 s 潮流结果自下一采样起保持。调控以终端接受为界，下一秒开始爬坡。外生轨迹由 source.json 的哈希定位。场景 180–205 s 安排 PV03 授权维护，预告先于开始，恢复宽限 3T。

- 主站 control_transactions.parquet 追加发送和阶段事件，transaction_id 取本地发送记录键，version 递增。ACK 和执行期限为各自 UTC ns 绝对时刻，按该验证点表与爬坡率推算。仅同会话更早的发送可作为候选。唯一候选才登记归属，歧义或无匹配时键和版本为空，candidate_ids 为备选集合。1006 只认主动回报，1001 不推进确认。ID、期限派生信息及轨别均不在式（1）特征白名单中。
- real_closed_loop 的 ground_truth/ 保存 physical_truth、terminal_baseline_truth、wire_links 和指令 anomaly_labels。wire_links 通过双方端口、TCP 字节序号、APDU 原文定位。first_lost 要求 P1 重发先于对应 P0 首次见字节，并有短时到达证据。drift 还要求新基准下静默样本在送达前且相对主站前值越限。跨轮按 P1→P0 完整交付超过 T 统计。超时标签以确认超过 3 s 为界。
- record_supplement 每分支独立复制主站表，保留未动记录，新增模拟记录无真实包引用。改动来源见 ground_truth/record_changes.parquet，含原记录、历史来源、原轮次与事务。原包引用仅指父记录。anomaly_labels 保留机制、适用范围和不确定状态。补充场景无 TCP 因果结论。boundary.parquet 为成对解析夹具，±2 kW 和独立可靠可用功率仅用于验证式（15），未校准实际模型。
- diagnostic.json 和 rates.json 分轨按案例报告。困难负例取真实正常记录，允许同一笔限发兼作早回报对照，不合并为独立重复。复用 business_features，必到点按 V2 限于 1001/1002/1003/2001，另检验 0–100 kW。每秒只看严格早于当前时刻的记录。按事件中是否出现一次告警计数，晚到、歧义和设备偏差不统一强贴通信违约标签。

## Phase 3 正式扩展

[正式配置](../configs/v2/formal.json)及[契约](../schemas/v2-formal.schema.json)按 600 秒块给定相对秒、站号、目标 kW。时段左闭右开。分区、读取示例和证据清单见[数据卡](v2-dataset-card.md)。

- 正式两张主站表及派生真值表强制追加字符串 evidence_track，取 real_closed_loop 或 record_supplement。旧短验证表不回填。轨别仅供来源核验。g0.json 描述站点、馈线、点表、周期与死区，context.json 记录主站已发布的连接与维护信息，命令上下文按实际可见发令记录重建。
- terminal_baseline_truth 的 driver_second 从 0 起计，-1 表示启动前。rtu_buffer_discard 表示主动报告在应用队列提交后丢弃，g_k_mono_ns 为提交时刻。persistent_drift 记录缺失事件、新旧基准、主站前后记录及后续独立静默秒，禁止当作真实 TCP 丢失。
- B 轨 event_id 在分区内唯一。parent_key、parent_sha256、block 和 source_ids 定位来源，rounds 和 transactions 记录事件范围相关轮次及命令，实际改变对象逐条见 record_changes。边界 basis 分 analytic 与 nearest_actual，source_second 仅后者有值。zone 与四元组均为条件性解析结果。
