# V1.1 PV02 A02开发复测与资源历史缺陷

源码61fa4acd883c9ccd21f2a6c0db267da4a1954a0b，真实442秒协议运行，
run_id=v11_a02_61fa4ac_r1，非正式18组合门禁。
原件：/home/zy/pvcomm-data/runs/longrun/development/v11_a02_61fa4ac_r1。
完整结果见v11-a02-development-20261203.json；原报告passed=false保留。

协议、物理及网络八项检查通过：三站预建段，目标PV02 RTU→主站，
基线中位44.897ms、实际附加时延期间3045.876ms、恢复44.9885ms；
其余站和方向保持各自基线，所有qdisc恢复/排空通过。
唯一关联命令在实际激活区间发送，确认超时且独立事务证据成立；
四条正常命令accepted_complete。实际可用/当前功率50.466236686462125kW，
目标20kW，计划执行期限14047ms，达到冻结物理前置条件。
运行completed、cleanup_errors=[]；四路抓包drop0、drain_complete=1，
完整APDU无不完整字节。采集源码及原件未更改。

唯一失败项clocks：resources.jsonl仅保留末条采样，不能证明区间时钟映射。
其余十份主站、终端、电气日志的括号锚点/原点及分段对齐均通过。
根因是IPC最新快照函数在Linux改为原子覆盖后，两个资源历史调用者仍复用它。
实际丢失的资源历史不回填、不称为零缺失，旧报告保持失败。
修复仅分离追加历史与最新IPC写入；资源/存储历史和采样节流新增回归。
不再次自动运行A02。新资源采样先以真实/proc独立探针验证，后续必要协议门禁
继续验证完整采样链；该探针不替代18组合或168h实测。

3e66399afd913ae03977d128bde11490b13c320e干净源码真实Linux /proc探针已通过：
4条原始采样完整保留，3段时钟映射全部通过，最大原点偏移含不确定度401ns。
机器结果v11-resource-history-20261203.json，原始resources.jsonl SHA256=
1bb761a72004dfa9dc02970d549c6cf6f31861e502e8308feaf8e96daaf6fbd6。
探针目录/home/zy/pvcomm-data/plans/longrun/resource-history-3e66399，
没有启动协议、覆盖旧原件或改变旧失败结论。

首个同源码启动v11_a02_61fa4ac因开发脚本天气目录写错，在准备阶段失败，
captures=[]且未启动协议。原失败目录保留，仅一次路径纠错重试得到本次原件。
既有六月14日开发输入与预定科研参数未改变；正式A/B均未启动。
