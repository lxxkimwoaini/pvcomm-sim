# V2.0服务器生产、读取及恢复

2026-12-03最终状态：正式导出与独立验收已于2026-12-02 16:52完成，W10/W30/W60全部通过，
release.json已生成，79个成员哈希再次核验通过。无需恢复、重跑或重复启动导出器。
最终报告见`docs/reports/2026-12-03-v20-final-delivery.md`；下文保留当时中间状态和未来故障恢复说明。

2026-12-02 13:55:16，`queue-s4`已完成420/420成员，主正常604800秒，短对照1513秒另计。
不需要再次启动仿真协调器或补跑已完成成员。当前只做正式导出及独立验收；发布前不要训练或使用test选方法。
处理冻结为`/home/zy/pvcomm-tools/v20-production/processing-s5`，SHA为
`0a62646ef3563fd2eb33b5a5b2fd80fbe1869530`，导出PID1253861/start_ticks16718866，
身份与日志为生产计划根的`finalizer-s5-launch.json`、`finalizer-s5.log`。
资源采样在`processing-resources-s5/`，13:58:26才启动，不能当作从开始等待以来的全程采样。
以下恢复命令仅用于未来确认协调器异常退出且存在未完成成员的情况；不适用于当前已完成队列。

2026-12-02末段纠错：当前活动计划为`queue-s4`，运行冻结为`ab85064fe5b0b3bc09c2a1643e2e8394472283bb`，
源码目录`source-s4`。原`queue-s2`保留419合格及末段两次启动前失败，不重置其状态或尝试数。
新计划原419成员继续使用1f71源码及原证据，仅item_419用精确相同配置在独立s4运行根纠错补跑。
`queue-s4/recovery.json`及protocol记录原件哈希、逐文件差异、成员级源码与新ID，不能靠提高重试上限恢复原队列。
不要在运行中pull或修改源码/配置。后处理可以使用另一个已核验clean冻结，不改活动仿真源。
本地SSH入口使用既有实验室授权密钥及known_hosts；不在文档或Git保存凭据。
以下命令均在授权服务器执行。恢复仅用于协调器确实退出的情况，不能为了查询进度重复启动。

查询：

```bash
/home/zy/pvcomm-sim/.venv/bin/python - <<'PY'
import json
from pathlib import Path
p = Path('/home/zy/pvcomm-data/plans/v20_production/queue-s4')
x = json.loads((p / 'parallel-index.json').read_text())
print({k: v for k, v in x.items() if k != 'workers'})
print(json.loads((p / 'coordinator-identity.json').read_text()))
PY
```

进度文件原子写入，`core_normal_seconds`是336个主正常成员已通过QC的有效秒数，
`valid_normal_seconds`另外包含短配对正常对照。两者均不乘3。
completed并不单独保证正式发布；必须有全量独立QC和有效`release.json`。

恢复前检查：

```bash
/home/zy/pvcomm-sim/.venv/bin/python - <<'PY'
import json
from pathlib import Path
p = Path('/home/zy/pvcomm-data/plans/v20_production/queue-s4')
r = json.loads((p / 'coordinator-identity.json').read_text())
f = Path(f"/proc/{r['pid']}/stat")
if f.exists():
    actual = f.read_text().rsplit(')', 1)[1].split()[19]
    print('same coordinator:', actual == r['start_ticks'])
    print(Path(f"/proc/{r['pid']}/cmdline").read_bytes().replace(b'\0', b' '))
else:
    print('coordinator exited; inspect worker identities and logs before resume')
PY
```

健康协调器仍在时停止恢复操作；若PID被其他进程复用，不得终止它。
协调器确已退出后，在服务器持久会话之外启动以下恢复命令：

```bash
cd /home/zy/pvcomm-tools/v20-production/source-s4
export PYTHONPATH="$PWD/src"
export PATH="/home/zy/pvcomm-tools/bin:$PATH"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export PVCOMM_ALLOW_LAB=1
nohup .venv/bin/python -u scripts/server_v20.py control \
  --plan /home/zy/pvcomm-data/plans/v20_production/queue-s4 --resume \
  >> /home/zy/pvcomm-data/plans/v20_production/coordinator-s4-resume.log 2>&1 < /dev/null &
```

命令由现有协调器锁、Worker锁、/proc身份及SQLite保护；已完成不重跑，仍健康的Worker继续，
只恢复未完成且未耗尽原两次尝试的任务。不要删除锁、修改状态或增加重试次数。
不要直接运行旧resume_server_parallel.py：新协调器自身已安装兼容资源采样。
只有明确本轮资源可清理且Worker实际退出才可针对所属资源处理，禁止清理其他项目网络。

正式导出在单独clean处理源码冻结中等待，日志/身份见生产根的`finalizer-*-launch.json`及`finalizer-*.log`。
仿真源保持成员级冻结（原419为1f71、纠错1个为ab85064）；处理源SHA独立记录。
不要同时启动两个导出器，也不要删除已有不完整导出目录来掩盖失败。
若导出失败，保留日志、部分产物及根因，由最小修复后的独立处理冻结生成新候选目录，验收通过再决定正式路径。

最终`/home/zy/pvcomm-data/datasets/pvcomm_v2.0`中应有DATA_CARD.md、data_dictionary.md、runs.jsonl、
raw_structured_index.json、split/、W10/W30/W60各features-M0/M1/M2及独立QC、statistics.json、
production_cost.json、storage_statistics.json、sha256.json、release.json。
未出现release前不作为正式数据使用；出现后仍应核验其SHA和原始证据根可用性。
不能把静态组件布局当逐组件电气结果，P1/物理/云场/故障真值不得补主站特征。

仅读取显式白名单特征，例如正式发布后在服务器Python中：

```python
import json
from pathlib import Path
import pyarrow.parquet as pq

root = Path("/home/zy/pvcomm-data/datasets/pvcomm_v2.0")
assert json.loads((root / "release.json").read_text())["version"] == "2.0"
folder = root / "W30/features-M2"
columns = json.loads((folder / "whitelist.json").read_text())["features"]
for batch in pq.ParquetFile(folder / "features.parquet").iter_batches(columns=columns):
    print(batch.num_rows, batch.num_columns)
```

这是分批读表示例，不开展训练。研究前按index中的冻结partition选train/validation，test维持封存。
sample_id、run_id、partition、异常类型和标签不作为X。原始实际收发1001/1005/1006/1008仍在运行根，
不因当前39列未使用而删除。相关业务规则与M2同源，不能把规则复现当成算法创新。
