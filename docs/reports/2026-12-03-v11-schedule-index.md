# V1.1 正常业务与维护QC原件索引等价

源码`45f6f6b9569c6e2d2affc7d95bd2c758824cbe0d`已推送，独立clean目录
`/home/zy/pvcomm-tools/longrun/source-45f6f6b`执行`scripts/v11_schedule_equivalence.py`。
固定参考`8542d0b4417f43e37ee698fd0f584f2bafbc0873`的原全量schedule及maintenance算法，
仅在不足一小时的保留原件比较，禁止给参考路径传入长时数据。
实际协议、解析、标签、原QC报告及PCAP均未重跑或改写。

| 原件 | 完整调控/维护/遥测子报告 | 原schedule整体 | time-v墙钟/最大RSS |
|---|---|---|---|
| 962秒v11_a01_3ef19da | 与固定参考及原保存报告全部相等，来源哈希前后一致 | false保持 | 0.72秒 /119268KiB |
| 292秒v11_prefix_bfa0a90 | 与固定参考及原保存报告全部相等，来源哈希前后一致 | true保持 | 0.32秒 /66704KiB |

上述RSS包含旧版短原件全量参考，不作为长时新路径的资源证明。
新路径有SQLite索引建立成本；报告如实保留0.4101/0.1439秒核验耗时，
不将有界内存改造宣称为短样本加速。完整判据、证据ID、排序、缺失与失败值逐字段相等。

改造保留原正常QC版本：四组JSONL按原文件顺序建立位置/行摘要索引；
任务与协议类型、分配前观测和维护恢复使用实际区间查询。
前序物理状态维持原稳定排序的同时间末条规则；物理UTC查询坐标来自原ts_event_utc_ns，
decode仍返回原始哈希行，不更改available_at。维护的下一窗口边界、恢复期限、
合法拒控及全部证据引用列表保持，不能借优化隐藏异常或删除重复证据。

57项相关回归通过：缺失协议、重复生命周期、迟到恢复、半开边界、并列时间、
源变更/读取失败清理及2万行合成历史的按类型读取/有界Python内存检查。
普通879 passed/105 deselected/61.17s；Ruff/466文件格式、双平台mypy322文件、schema/diff通过。
合成历史仅为代码测试，不进入数据集，不替代真实协议、168h等效压力或七路资源验收。

完整轻量机器报告`v11-schedule-equivalence-20261203.json` SHA256为
`9d5bcebf096b7eb8ab19bc11041c6980717cc4f56c7d7b19f552a3829fab8aec`。
服务器完整结果及time-v位于`/home/zy/pvcomm-tools/longrun/schedule-{A01,normal}-45f6f6b.*`。
阶段一继续，A/B及完整工程门禁尚未完成。

交付字节更正：汇总JSON统一为LF，以上哈希按Git实际保存字节计算。此前文档引用了
Windows本地CRLF哈希；JSON内容、服务器原件、来源哈希及全部失败结论均未改变。
