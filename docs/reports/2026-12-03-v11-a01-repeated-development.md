# V1.1 重复A01真实协议开发回归

冻结源码`3ef19da438e95c8bd99054c33902db662a713a9f`，服务器独立目录
`/home/zy/pvcomm-tools/longrun/source-3ef19da`。2026-12-03T10:16:07Z以nohup/setsid持久启动，
执行`scripts/v11_a01_development.py run`；没有重试。962秒配置、960秒有效区间，
原配置真实持续961.999343034秒；运行、解析、两类Arrow、正常任务/维护QC、联合QC及W30导出
总墙钟1015.95秒，最终退出0。不是正式18组合或A/B生产。

原件目录：`/home/zy/pvcomm-data/runs/longrun/development-a01-3ef19da/v11_a01_3ef19da`。
计划、冻结与后处理目录：`/home/zy/pvcomm-data/plans/longrun/development-a01-3ef19da`。
持久日志、time-v及退出状态：`/home/zy/pvcomm-tools/longrun/a01-live-3ef19da`。
manifest SHA256=`6e67dc4b75574f080a9069dbc2485a231bfa86079fc2735b3dc1a009b29bb9bf`；
计划SHA256=`a81ccfbb129c1eaddaa64224248be04eb542b21b7828594eb0133c7d0bf15e8b`。

| 实际检查 | 结果 |
|---|---|
| 两次PV01 A01 | 两次admitted、生效、撤销、机制valid、实际业务违约true；按独立实际窗口归因 |
| 健康PV02/PV03 | 没有业务违约；不因目标站故障隔离其他站 |
| 正常调控 | 6计划/6实际/6线上命令，全部accepted_complete |
| 重复正常维护 | 两个独立maintenance_id生命周期、协议和业务恢复通过；物理连续最大间隔1.003135秒 |
| 协议解析 | P0完整APDU 8627/8627，incomplete_bytes=0；原回调另有2条未上线TESTFR尝试 |
| TESTFR证明 | 完整8691条系统调用核验；两条尝试各归属自己的实际A01窗口、socket端点、ENOTCONN与close |
| S控制帧缺口 | 本原件没有实际缺口；该分支仍没有真实阳性证明 |
| PCAP轮转 | P0实际两片、P1各一片；四路工具drop0、drain_complete=1 |
| 日志对齐 | 8627样本，P99 3.726808ms、最大20.260656ms |
| 联合质量 | 协议、物理及13来源时钟检查通过；三站各960秒provisional可评价、无质量掩码 |
| W30四模式 | 同一2793行索引，13/22/39/30列，完整投影及因果索引读回通过；116条provisional阳性窗口结束点 |

原严格回调比较仍为false（extra_callbacks=2），原正常回归及qc_schedule整体false均保留。
只将两条有独立内核/关闭证据的TESTFR发送尝试按既定窄判据核算，没有补报文或改业务finding。
开发脚本检查的是独立正常任务与维护子项、完整协议/物理/时钟及事件结果，
不把原严格正常报告改成通过。联合事件级资格true不等于正式发布资格；
全部导出样本`evaluation_eligible_rows=0`，`formal_release_eligible=false`和
`engineering_gate_complete=false`保持。

resources.jsonl共954条，所声明controller/workers/capture范围采样合计RSS峰值955600896B；
time-v最大单进程RSS395084KiB，不能与进程树并发合计混用，也不是后处理树峰值证明。
原运行目录du为44916693B，计划及派生目录2508271B；结束/home可用102351900672B。
结束后没有lab_worker残留，manifest cleanup_errors=[]。此短测没有测量168小时等效
后处理临时盘峰值或七路总资源，不外推正式生产预算。

完整轻量机器证据`v11-a01-repeated-development-20261203.json`的SHA256为
`b41bf7d988b4243b30ffaea7fc9d23866c13b598bd453d86b5854e379afb4e8e`，
包含四路分片哈希、原严格失败、维护/调控证据、报告哈希和资源统计；原PCAP/JSONL/Arrow仍在服务器。
另由1a930e5静态状态链审查发现本短测六条固定目标命令均不足容量20%变化，
因此不计入正式正常对照配额，详见同日plan-state-development报告；未事后修改此清单。

阶段一继续。完整调控状态链/正式排程、其余真实组合、跨日连续窗口、168小时等效处理及
七路资源门禁尚未全部完成；A/B清单未冻结，正式生产没有启动。

交付字节更正：汇总JSON统一为LF，以上哈希按Git实际保存字节计算。此前文档引用了
Windows本地CRLF哈希；JSON内容、服务器原件、来源哈希及全部失败结论均未改变。
