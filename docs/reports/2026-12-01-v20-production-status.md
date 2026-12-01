# PVComm V2.0正式生产实录（进行中）

本页为2026-12-01北京时间14:49服务器实测快照，不是完整数据集验收报告。
后续以`queue-s2/parallel-index.json`和最终独立QC为准。正常目标168小时尚未完成，正式release不存在。
用户已授权任务独立持续运行，SSH断开或本地电脑关闭不影响生产。

14:58补记：44/420完成、12运行、364待执行，实际失败0；主正常仍4小时、对照1513秒，
已完成实际APDU总数212,507、尝试留存1,097,203,030B。磁盘266.44GB、可用内存54.79GB，资源准入正常。
同期12路监测127样本CPU全主机均值29.06%、最低可用内存53.78GB，尚未得到完整正常12路吞吐。
机器快照见`v20-production-checkpoint-20261201.json`；这不是最终统计，不将短异常吞吐外推正常片段。

## 冻结与路径

仓库：https://github.com/lxxkimwoaini/pvcomm-sim；所有者lxxkimwoaini，PUBLIC，默认main；生产开发分支feat/v04-scenarios。
实际仿真冻结`1f71fe3e5b516f9ad34dbc1a44d40132608da580`，源码目录
`/home/zy/pvcomm-tools/v20-production/source-s2`保持clean，禁止生产期间pull或修改。

- 冻结计划：`/home/zy/pvcomm-data/plans/v20_production/queue-s2`
- 实际新运行：`/home/zy/pvcomm-data/runs/v20_production/s2`
- 最终目标：`/home/zy/pvcomm-data/datasets/pvcomm_v2.0`（当前不存在）
- 协调器：PID54445，start_ticks=8289171；`queue-s2/coordinator-identity.json`
- 资源监测：PID56677；`host-resources-s2.jsonl`及`queue-s2/coordinator-resources-*`
- 日志：`coordinator-s2.log`、`queue-s2/item_*.log`、每项`phase-ledger.jsonl`
- 原后处理等待器PID54446，仅等待全队列；后处理增补采用独立源码冻结，不修改上述仿真源码。

14:56已完成处理冻结部署和等待器交接：处理源`9fd925c6594a0e80751b5191601e8f9ab82f65db`，
目录`/home/zy/pvcomm-tools/v20-production/processing-s3`，clean；57个物理/协议/场景/标签/特征/QC源文件
与1f71仿真源逐字节一致。服务器16项专项测试通过/2.06s，原queue-s2冻结验证通过。
旧等待器核对完整cmdline、PID/start_ticks、未开始导出及目标不存在后正常SIGTERM退出，
新等待器PID71988/start_ticks8591393，独立SID71988；仿真协调器PID/SID54445保持不变。
证据`processing-s3-freeze.json`、`finalizer-s3-launch.json`，日志`finalizer-s3.log`。
新等待器仍等待全量生产，没有提前生成数据集或release。

420个任务及840个最多两次尝试的run_id预先固定。336个正常主成员，各1802秒、预热2秒；
另外6个短正常对照、72个预期阳性和6个预期阴性退化运行，实际标签决定最终覆盖。
正常train日期6月7/8/14/16/17，validation为6月19，test正常6月30；test异常6月21/22/30。
日期/配对/云种子及传递连通组不跨角色，test不用于模型、阈值或物理参数选择。
全部配置Pydantic验证，旧条带关闭，三站坐标、容量、九点采样和正式特征/标签均不改变。
详细参数与任务数量见`docs/plans/2026-12-01-v20-production.md`及服务器protocol/tasks/task-metadata。

## 历史清理

服务器主清理实际释放26,708,316,160B，旧副本/缓存另393,584,640B；WSL ext4释放4,406,120,448B，
Windows释放1,466,175,488B。精确payload清单、保护SHA、保留与未清理范围见
`2026-12-01-legacy-retirement.md`。不是整根递归删除，不额外保留完整V1备份。
保护轻量半小时目录758文件、NASA6文件哈希全部不变。旧原始数据现在不能直接读取/独立复算，历史报告已标注。

## 六类真实门禁及窗口

六类故障、六个同条件正常对照共12个真实运行完成且全部QC通过；6阳性、6阴性。
27,898个完整APDU独立解析匹配率100%，48份抓包drop0，PCAP哈希通过，
无invalid/uncertain、无清理错误，轻量物理来源识别及独立物理复算通过。
运行、事件、窗口数量不能互换。

`gate-window-audit/report.json`实际复用原Observations/sample_windows、白名单、独立P0证据重组检查及Arrow读写。
12运行×3尺度=36检查通过，各尺度每种模式行数如下；仅验证既有train门禁成员，未伪造正式三分区。

| 尺度 | 每模式行数 | label_at_end阳性 | label_any阳性 |
|---|---:|---:|---:|
| W10 | 8754 | 188 | 266 |
| W30 | 8034 | 188 | 386 |
| W60 | 1398 | 36 | 112 |

| 故障类型 | W10末端阳性 | W30末端阳性 | W60末端阳性 |
|---|---:|---:|---:|
| A01 | 58 | 58 | 11 |
| A02 | 9 | 9 | 1 |
| A04 | 21 | 21 | 4 |
| A05 | 12 | 12 | 2 |
| A06 | 56 | 56 | 11 |
| A08 | 32 | 32 | 7 |

六个对照均0阳性。A02有7个原始违约事件，W10/W30均可评估；W60只有1个有末端采样，
另外6个为no_sample_endpoint，真实保留。未修改5秒网格、标签期限或通信时间戳凑覆盖。
各模式13/22/39列、available_at严格小于end、无Oracle补值；各运行SHA与独立证据结果见机器报告。

## 8路验收及12路实测启动

首批8个真实半小时主成员于14:15:57开始，14:47:24全部验收通过后协调器自动升12路。
user/mount/net namespace独立性检查通过，各实例独立配置、锁、SQLite、临时目录；解析最多4路。
新增12个Worker也核验了不同namespace；没有启动16/24路候选试验。

8个运行累计正常有效14,400秒（4小时），130,747个APDU，32份抓包drop0，所有物理/业务/标签QC和哈希通过。
8项均无业务违约。单项尝试实测1865.86～1879.87秒，整个并发批次wall span1886.69秒，
实际联合仿真吞吐约7.63小时/墙钟小时，包含后处理，不是三站再乘3。
这8项留存588,528,220B，约147.13MB/有效联合小时；仅本批实测，不代替全量含异常/失败/特征成本。

14:49快照：20/420完成，12运行中，388待执行；主正常4/168小时，短正常对照1513秒另计。
当前活跃队列失败0，但此前12项启动前环境拒绝仍须计入基础设施失败记录，不能隐去。
12路尚未完成首批完整时长，不能承诺已经得到稳定12路全程吞吐。

8路监测377个5秒样本：全主机CPU均值5.82%、峰值87.80%，最少可用内存55,905,349,632B，
最少可用磁盘264,869,109,760B。监测从其启动开始，包含非项目主机负载，不能冒称纯仿真CPU。
12路开始105秒内21个样本：CPU均值60.07%、峰值84.53%，最少可用内存53,789,089,792B。
全协调进程树采样RSS峰值11,158,806,528B，为采样下界，RSS求和也可能重复统计共享页，不是精确物理内存。
255个进程资源样本的I/O可读性均完整，实际后续峰值应继续以日志更新。
14:49磁盘空闲约266.98GB、剩余留存双尝试预算83.77GB，加临时8GiB及安全20GiB共113.84GB，允许继续新增。

仅按8路已实测吞吐及预定剩余时长，生产为十几小时量级；12路最终吞吐、失败重试和全量三尺度导出尚未测完，
不提供精确完成时刻。资源压力则暂停新增/降低并发，健康Worker继续，不删除新证据。

## 失败、最小兼容修复及发布

首次源码3824748启动12个包装进程时未传PVCOMM_ALLOW_LAB，原安全检查在任何实际仿真前拒绝。
当时没有12个失败仿真实验；旧queue、日志及空目录完整保留。另修正提前mkdir输出与原batch所有权冲突。
1f71fe3在启动前验证授权；新queue-s2与旧tasks科学内容完全相同，未改气象/物理/标签/QC。
首次venv符号链接在gitignore目录规则下被认为untracked，记录后用clone本地info/exclude精确排除/.venv。

旧工作台读取退役数据改为新运行根和保护轻量试验。尚无正式release时不挂dataset根；
过早挂未发布目录的失败日志保留。仅补新版配置/物理source常量、诚实轻量能力及多层batch运行发现，未改地图/UI布局。
实测health、运行索引、snapshot、cloud overview和components接口200；轻量components返回静态布局72项、实际samples为空。

正式导出仍复用inspect_run、split_records、build_features及qc_dataset，拒绝未完成队列、旧物理、重复PCAP、
来源跨区、168小时或独立阳性不足。三尺度M2独立QC后M0/M1逐批精确投影核对；特征和标签/规则/来源分表。
正式数据字典、存储分类、实测8/12路成本、缺测和事件覆盖在发布SHA前生成；任何失败不得写release。
后处理源码与仿真源码分别冻结和记录，正式特征/标签/物理实现没有变化。

实际验证：此前普通559 passed/79 deselected，1f71授权/批运行专项16 passed；服务器14项物理/Arrow预检通过。
本次相关14 tests passed/2.41s，Ruff检查/格式检查通过，mypy116源文件通过。
随后全量回归发现默认outputs含旧退役重复run名导致索引409（1 failed/564 passed），
修复跳过原始抓包全清理的运行、剪枝依赖目录及嵌套trial显式隔离；新增两测试后
567 passed/79 deselected/38.77s，相关19 passed/2.61s，schema实际generate_schemas.py --check通过。
14:54快照32完成/12运行/376待执行，12路首批短故障全部阳性、全部QC通过，0实际失败；主正常仍4小时。
1f71 CI push46587788099、PR46587797108中5个后端/物理/Arrow/因果检查成功；Frontend/browser因已有33个ESLint错误失败。
按用户要求不以此前端错误阻塞后端生产，不扩展UI修复；新处理提交的CI须另外核验，不继承旧结果。

9fd925c已推送并核验远程SHA。实际push46594181472及PR46594193222中物理/Arrow/因果三项通过，
两平台Python任务因新增操作文档Python代码块未按Ruff格式失败；Frontend仍为原33错误/31警告。
已修正文档代码块，实际完整`uv run python scripts/dev.py lint`通过（355文件），
`uv run python scripts/dev.py typecheck`通过235文件，不改测试/检查标准。后续文档提交不修改两份冻结源码。
因此不得把本次最初CI描述为全部后端已绿。最终文档提交的CI单独记录。

后续f02460b已推送；实际push46594736285及PR46594745320完成，Windows/Ubuntu Python、物理、Arrow、
因果数据共5项成功，Frontend/browser仍因既有ESLint失败。15:00核验协调器和新等待器身份/SID、
两份源码clean及无release，生产44完成/12运行/364排队、0实际失败。仅文档补记不替换已冻结处理源。

## 安全续跑

完整操作见`docs/v20-production-operations.md`。恢复前先核对PID及/proc start_ticks、cmdline与锁，
原协调器健康则不重复启动；已完成不重跑，耗尽重试不重置。
使用原仿真冻结source-s2的server_v20.py control --resume，不能直接套旧resume_server_parallel.py。
原始数据及本轮失败均留服务器，Git只提交代码/配置/轻量报告。最终全量完成后仍需检查
168小时、分区阳性、九套特征、事件/缺测/因果/Oracle/完整哈希及release，当前这些全量结果尚不存在。
