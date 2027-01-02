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
