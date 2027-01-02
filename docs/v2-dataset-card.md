# PVComm V2 正式数据卡

本页为方案 A 的数据契约。只有服务器 `outputs/v2_formal/status.json` 为 `complete`，且摘要、封存和哈希复核通过后，文末的实测摘要才构成验收记录。缺少该节表示待验收，不能将计划值作为实测值。生产入口、样本分配与空间预算见[生产计划](plans/phase3-v2-formal-production.md)。

## 来源与可复现性

NREL MIDC Oahu Solar Measurement Grid 的公开秒级 GHI，按 HST 自然日 05:00:00 至 20:00:00 共 54,001 点核验。完整率至少 99%，最长缺口不超过 5 秒，夜间未观测。PV01、PV02、PV03 依次映射 AP_7、AP_3、DHHL_9。原始下载和引用沿用 [Phase 2 记录](phase2-acceptance.md)，不随代码再分发。三站为仿真站，非合作方现场数据。

| 原件 | SHA-256 |
|---|---|
| 201006.zip | `45902d6f92c3aa523d6eff7144398d431f63956a69eca581a03ace520df552d6` |
| 201012.zip | `81799f608889cc69b7d046582619583bc1f2d3ec3656f8929595bb87e22ccc82` |
| configs/v2/oahu-groups.json（LF） | `0903e69cde9d33229fe2fba6d3422e937b137b3575d2780514e460fcbc6b87ea` |

三站各 100 kW，固定气温、风速、设备参数及合成馈线均属仿真假设。pvlib 逐秒计算可用功率，真实命令抵达且接受后改变限值，10 kW/s 爬坡受可用功率约束，pandapower 每 5 秒求解。来源时间与采集 UTC 时间分开。按自然日分组后选窗，分区间禁止共享历史模板、父本与配对。工程压测、两小时门禁不入模。历史样例的 68/66 秒时差不能外推为每次云影的固定时差。

`freeze.json` 私有登记代码版本、分区、任务以及 phase2.json、formal.json、physical-oahu.yaml、oahu-groups.json、uv.lock 的实际哈希。作业级 `SHA256SUMS` 覆盖记录、原始证据、驱动副本及 QC，`checksums.json` 登记各清单摘要。最终 `qc-summary.json` 绑定清单和冻结快照，`status.json` 登记 QC 和数据卡摘要。每个作业真实时钟 1×，不承诺调度和 PCAP 逐字节重现。

## 证据与统计口径

- A 轨 `track_a_real/<split>/<job>/` 保留真实 c104、NetEm、P0/P1 与 TShark 证据。随机丢包的暂时失步要求 P1 重传、P0 延后、沉默与旧值越限。持续失步按 RTU 应用发送队列丢弃、基准已更新、无对应线记录及后续三独立驱动秒静默核验。永久缺失指该次主动报告，后续周期仍可纠正主站认知。
- B 轨 `track_b_supplement/<split>/<event>/` 仅派生同分区合格正常父本。每种干预从干净的 600 秒区段独立派生。父记录、轮次、事务、操作及历史来源在 `records/ground_truth/`。事件可共享正常背景，不将同日变体视为独立日。边界表 `ground_truth/boundary.parquet` 分列解析点和最近真实可用功率，记录三档限值的执行与保持反事实、分离量及四元组。两侧各 2 kW 仅为解析夹具，未标定现场误差。
- A 轨统计总主站对象数，COT 分母为 1001/1002/1003/1006/2001 量测，1/3/20 分别为周期、主动、总召唤。正常事务按正常分支中正向、按时确认且有回报的命令计，事件数含发令、确认、1006。提前反馈按 P0 上 1006 先于确认计。Val 的真实硬超时告警和 B 轨分机制告警分开，困难负例分项报告事件 FPR。告警率不等同于 F1，未确定违约样例单列真值状态。
- Test 在服务器完成 QC、哈希与只读封存，只回传状态。禁止基线运行、试读、调参或选择模型。只读权限属于操作约束，不能替代独立归档和权限管理。

## 研究接口

`records/master_records.parquet` 为式（1）单端对象记录，`control_transactions.parquet` 为追加式指令阶段，字段见[记录契约](../schemas/v2-records.contract.json)。正式表额外强制 `evidence_track` 为 `real_closed_loop` 或 `record_supplement`。缺测、无效品质、零值与屏蔽值各自保留语义。以下函数仅接收已发布成员，调用方提供决策 UTC 纳秒与待屏蔽记录集合。

```python
from pathlib import Path
from pvcomm.pipeline.formal import A, B, research_view, evaluation_labels


def training_sample(before_ns: int, masked_ids: frozenset[str]):
    return research_view(
        Path("outputs/v2_formal"),
        "train",
        "train_clear_0_normal",
        before_ns,
        track=A,
        masked=masked_ids,
    )


def validation_truth(event_key: str):
    return evaluation_labels(Path("outputs/v2_formal"), B, event_key)
```

返回 `master_records` 的同时刻批次、`control_transactions`、静态 `G0` 与已发布上下文 `U`。仅使用 available_at 严格早于决策点的记录。核验前按组屏蔽，排除关联上下文且不输出派生事务表。路径、记录 ID、轨别、未来信息及真值禁止进入模型。评测器单独读取 Val 标签。生产主机保留原始抓包和完整真值。

轻量同步按已验清单白名单仅取 A 轨 Train/Val、B 轨 Val 的两张记录表、g0.json、context.json 与对应 SHA256SUMS。接收端在隔离暂存目录逐文件对照服务器清单和摘要，验证后同盘改名并只读挂载。训练账号不挂载 ground_truth、capture、drivers、Test 或私有任务清单。评测器在服务器独立执行，不做整目录镜像。
