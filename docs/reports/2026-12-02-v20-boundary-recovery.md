# V2.0末段边界纠错及最终验收

当前阶段：真实纠错补跑及420成员单次QC全部完成，正式三尺度导出进行中；尚未发布正式数据集。

原419/420成员已通过单次运行QC；核心正常603000秒，短正常对照1513秒另列。
原队列于2026-12-02 05:40北京时间结束，末段item_419的两个attempt均在准备阶段失败，
错误为weather interval does not cover simulation time，耗时0.167/0.173秒，未启动通信仿真。
完整原件在queue-s2及runs/v20_production/s2，未覆盖或删除。

末段场景区间为[2024-06-30T23:29:58Z, 2024-07-01T00:00:00Z)，历史小时数据覆盖该完整半开区间。
原prepare_weather额外校验duration+120秒，误要求下一天气象。修复后检查起点及区间内最后微秒；
RTU在区间结束后的协议关闭阶段保留最后有效电气状态，不外推气象，不在有效区间外执行物理计算。
区间内pvlib/云场/九点采样/pandapower/IEC104/业务/标签/特征计算方程不变。

运行源码ab85064fe5b0b3bc09c2a1643e2e8394472283bb，原419成员仍为1f71。
相对原冻结，科研src只有runtime.py生命周期修正；既有web/runs.py差异按先前验收哈希精确核对。
其余src逐字节一致。服务器21专项通过，实际NASA边界通过并确认排他终点仍拒绝。
本地普通579 passed/79 deselected，Ruff359文件及mypy238文件通过，schema无变化。
实际CI后端、物理、Arrow、因果5项通过；已有前端ESLint失败独立保留，不阻塞本轮后端数据。

纠错计划/home/zy/pvcomm-data/plans/v20_production/queue-s4，recovery.json记录原计划、原索引、
失败manifest及逐文件哈希；原科学配置和test来源不改。只有item_419分配两个新的有界纠错ID，
不是重置原两次尝试，也不是增加独立样本或选择有利天气。

实际补跑于2026-12-02 13:24:23北京时间持久启动，run_6638130f77f648dcb7f7637b3f67fbcf，
13:55:16全部单次QC通过。有效1800秒，attempt耗时1846.738444秒，保留74,333,086字节。
16,228完整APDU，解析100%，incomplete_bytes=0；四路PCAP均drop=0、drain_complete=1、退出0；
电力、正常业务、独立标签QC及SHA通过，业务违约/invalid/uncertain均0，cleanup_errors为空。
实际维护1200秒及1220秒恢复、恢复总召唤通过。三站最后物理采样为1801.103～1801.106秒，
来源时间仍为2024-06-30 23:59:59.xxx UTC，未越过1802秒边界、没有下一天气象外推。
boundary-config-equivalence.json确认新旧输入仅simulation.protocol.run_id不同。

queue-s4最终completed、420/420合格，主正常604800秒（168小时），短配对正常对照1513秒另列。
原419成员及纠错成员合计5,706,380完整APDU，100%解析，invalid/uncertain均0。
来源划分285 train / 68 validation / 67 test，日期、云实现及配对传递连通组先冻结再生成窗口。
master-fields-420.json核验420成员全部通过：1001=506174、1005=506434、1006=3026、1008=506434条，
保留实际接收UTC、available_at、COT、品质和30/100/300kW容量，坏品质记录0。
该字段审计不扩展正式39项M2，不以Oracle填补主站值。

原导出等待器1245263已在尚未导出时正常退役，记录finalizer-s4-retired.json。
当前处理冻结processing-s5为0a62646ef3563fd2eb33b5a5b2fd80fbe1869530，clean，科研src与source-s4相同。
finalizer-s5于13:31:18启动等待、13:55生产完成后进入实际导出，PID1253861/start_ticks16718866。
截至14:03，W10特征持续增长，未生成release.json；不能将420成员完成等同于正式发布。
资源监测processing-resources-s5于13:58:26才开始，非全程采样；采样峰值为下界，另记录内核VmHWM。

本地最新完整普通测试实际585 passed / 79 deselected / 34.80秒。
f2243e5的push46818272557和PR46818279377实际后端两平台、物理、Arrow、因果5项success；
Frontend/browser仍为既有ESLint失败，未越界修改UI。Windows CI为575 passed/10 skipped，未把跳过算通过。

最终导出将核对420个成员的精确版本/路径/ID与来源，单独核算主正常至少604800秒及六类阳性覆盖，
继续运行W10/W30/W60、M0/M1/M2、因果/Oracle/标签/来源/哈希门禁。成本分别统计原8/12路及串行纠错，
不将中间等待计为12路执行，不漏掉原s2运行和失败留存。全部通过前不写release。
