# 2026-12-01历史生成数据退役

按用户明确授权清理本项目历史仿真原始数据及派生训练表，不再保留V1.0完整实体。没有生成完整备份。
代码、Git、全部历史配置/manifest、QC和标签记录、气象来源、统计、曲线、报告及来源划分继续保留。
历史报告中的“原件保留/可复算”为当时状态，不能代表清理后的当前可用性；被删除PCAP/物理状态不能直接读取或独立复算。
完整保护轻量化V2.0半小时验收目录，未来新V2.0失败或有效证据不在本次清理授权范围。

## 实际清理

| 环境 | 精确目标项 | 旧运行清单数 | 逻辑删除B | 实际空闲空间增加B |
|---|---:|---:|---:|---:|
| 主服务器历史原件/训练表 | 10401 | 575 | 26634206180 | 26708316160 |
| 服务器旧解析副本及SQLite索引缓存 | 62 | 1（重复来源） | 393221030 | 393584640 |
| WSL历史原件/训练表 | 5539 | 248 | 4367059803 | 4406120448 |
| Windows旧原件/转运副本 | 692 | 30 | 1464329519 | 1466175488 |

主服务器磁盘总474830680064B。主清理前空闲240814944256B、之后267523260416B；缓存等补清理后实测267905048576B。
各次磁盘差受同时系统写入影响，不能用逻辑文件大小替代文件系统实际回收。WSL数字为ext4内部回收，
没有压缩虚拟磁盘，不声称C盘宿主立即回收同样空间。运行数包含转运/重复副本，不能相加当作独立实验总数。

服务器检查范围及实际payload所在目录：

- `/home/zy/pvcomm-data/runs/v10_server_parallel_20240614_s1`
- `/home/zy/pvcomm-data/runs/v10_server_week_s1`
- `/home/zy/pvcomm-data/runs/v10_server_normal_hour_s1`
- `/home/zy/pvcomm-data/runs/server_smoke_s1`
- `/home/zy/pvcomm-data/imports/wsl_valid_20261129_s1`
- `/home/zy/pvcomm-data/imports/wsl_valid_20261129_s2`
- `/home/zy/pvcomm-data/datasets/pvcomm_v1.0`
- `/home/zy/pvcomm-data/datasets/pvcomm_v1.0_initial_s1`
- `/home/zy/pvcomm-web/dual-scale-trial-20261130/runs`
- `/home/zy/pvcomm-web/v2-science-audit-20261201/runs`
- `/home/zy/pvcomm-data/reprocessing/server_smoke_s1_tshark464`
- `/home/zy/pvcomm-web/service-v10/tmp`中逐目录核验为SQLite的旧m2/oracle索引缓存。

上述根目录本身未递归删除。实际删除对象是已核实run的raw/parsed/observed/Parquet子树、truth根层动态JSONL，
以及旧发布的Parquet；配置、weather、源码、QC、标签、报告和来源/划分索引仍在原位置。
解析目录中的小型manifest/report/summary先留档。每份旧运行写retirement.json，旧服务器数据集写RETIRED.md。
具体每个被删除目录/文件、字节和执行记录以机器清单为准，不能从这些检查根目录推断整根被删除。

WSL同样只处理`/var/lib/pvcomm/runs`和`datasets`中经运行manifest/旧release识别的生成payload；
`sources`、`venvs`、部署工具及配置完整保留，原用户/mount/net隔离无活动任务或打开文件引用。
Windows只处理`E:/project/pv/outputs`下经manifest确认的旧运行，先逐个验证绝对路径和保护目录，再用
原生PowerShell `Remove-Item -LiteralPath`执行；没有跨shell拼接删除命令。

## 保护及依赖核验

`/home/zy/pvcomm-web/v2-lite-30m-20261201`758份文件及NASA缓存6份文件在清理前后SHA全部相同。
轻量源码的数据符号链接实际指向`/home/zy/pvcomm-sim/data/nasa-power-huixian-202406-month`，不依赖删除对象。
原始PCAP、物理、标签、特征兼容性、曲线与验收均完整。保留了源码、依赖venv、TShark工具和user/mount/net包装器。
没有清理系统、共享项目、其他用户目录，没有强制终止未知进程。

旧工作台PID11631按cmdline/cwd明确识别并正常SIGTERM关闭，防止读取退役数据；重新配置只读取新生产根和保留轻量试验。
正式V2.0尚无release时取消旧dataset环境变量，不伪造release；首轮尝试直接挂未发布目录导致启动失败的日志保留。
为读取生产多层目录最小补充run发现，并同步已有轻量能力说明，不重构页面或地图。

未清理：`E:/project/pv/outputs/v10-workbench`包含实际前端、图表、截图、录屏等混合运行资产，按保留要求完整保留；
Windows的`v2-science-audit-20261201`为分析表/曲线，非服务器旧原始运行，也保留。无法确认应删的小型混合归档不强删。

## 真实失败与账本

第一次系统Python3.10运行盘点因file_digest不可用退出，无删除；改为已部署Python3.11后通过。
WSL日期只读盘点曾把归档中同名目录当文件，修正is_file检查后才执行。缓存盘点首次按扩展名判断失败，
核验实际SQLite文件头后才清理。所有失败未放宽路径/引用/保护检查，没有删新V2证据。

服务器精确清单及报告：`/home/zy/pvcomm-data/plans/v20_production/preflight/`
中的`server-removal-manifest.json`、`server-cleanup/{deleted.jsonl,report.json}`、
`extra-removal-manifest.json`、`extra-cleanup/`和`protected-before/after-sha256.json`。
WSL账本：`/var/lib/pvcomm/retirement-20261201/`；Windows账本：`outputs/v20-production/windows-cleanup/`。
这些清单保留精确目标，而不提交被删除的原始数据或额外完整备份。
