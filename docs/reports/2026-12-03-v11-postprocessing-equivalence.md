# V1.1短原件后处理等价记录

阶段一开发证据，不构成18组合或168h资源门禁。正式A/B均未启动。

冻结处理源码76f8bacdebe910964c33aadb59066b50e0b3d348，服务器独立checkout且clean。
复用午夜/重复维护原件v11_midnight_c2dfd00；未重跑协议、未更改V2.0或原始记录。
manifest SHA256=85e16f9473032e0d2b625247258c340eb1eebc8162985d09272fb0d83d936866。

## 业务特征

`scripts/v11_feature_equivalence.py`按完整1秒轴及业务事件到达边界（t、t+1ns）
比较70964d6原函数与索引路径，855站点游标逐值一致，原M2契约未改。
旧路径累计0.171905秒，新路径0.191530秒；短样本没有加速，不外推长时收益。
整个组合进程墙钟0.63秒、最大RSS46664KiB、退出0。
完整机器结果见`v11-feature-equivalence-20261203.json`。

## 物理QC

同一evaluate_power保留的标量/内存路径与512行批量/磁盘索引路径完整输出在1e-6容差内一致，
pvlib重算最大绝对误差0。采用既有require_normal_business=False及classify_quality实验质量口径，
两条实验质量均passed=true。

两条原始物理报告的passed仍为false：独立协议检查保存了旧正常业务固定次数失败，
午夜样本仅PV01有一条显式合法命令。既有实验分类区分数据质量与该正常回归口径，
没有删除原失败、放宽质量阈值或修改标签。机器结果保留完整失败项，
见`v11-power-equivalence-20261203.json`。组合进程墙钟10.36秒、最大RSS311320KiB、退出0。

首次70964d6等价脚本误用默认require_normal_business=True；
其passed仅表示输出等价，不能解释为原件QC通过。该首次结果与进一步诊断保留于服务器：
`plans/longrun/development-midnight-c2dfd00/power-equivalence-70964d6.json`及
`power-diagnostic-70964d6.json`。此次显式采用已有实验口径，没有修改该原件或历史报告。

## Socket审计原件等价

307ab2ba2503b0f3e1ae22c5db36f4dbc877adf6独立clean源码，复用V2.0开发/训练天气的
item_000（2024-06-07、A01）原件，只读，不动正式发布或测试分区。
2148条系统调用完整排序输出逐值一致，事件半开区间选择一致；
一条真实未上接口的TESTFR调用仍由内核接受、ENOTCONN及close证据严格解释，
完整A01 socket审核dict与原实现相同。机器结果`v11-socket-equivalence-20261203.json`。
组合墙钟1.31秒、最大RSS50476KiB、退出0；未关闭strace，也未证明168h预算。

## 遥测新鲜度完整标签等价

39ff0fa57caf5ecf44150dd81fa9b61e0a7f57da独立clean源码复读同一午夜原件，
完整3站标签（含1条finding）及独立QC全部逐值一致且QC passed=true。
旧全历史排序0.099210秒、逐点读取0.061500秒；组合墙钟0.76秒、最大RSS51900KiB。
没有写回标签、重跑协议或认证长时标签；机器结果v11-label-equivalence-20261203.json。

## 资源与未完成项

## 原件位置索引复核

2486d764b8b18ccbd8090382acfeb8f7599f3da5干净源码，分别复读同一午夜原件和上述
V2.0训练日期A01原件。独立内存输入与原件位置索引的全部四组输入行、完整标签及独立QC
逐值一致，两个QC均passed=true；未写回标签或修改原件。午夜3站1条finding，
A01为3站6条finding。临时索引分别1605632B、1425408B；组合进程墙钟0.96s/0.89s，
最大RSS64756KiB/61900KiB。标签内存参考0.037264s/0.052939s、位置路径0.121300s/0.141747s，
短样本位置读取更慢，不声称加速。机器结果v11-label-offset-equivalence-20261203.json及
v11-label-A01-offset-equivalence-20261203.json。

同一午夜物理QC完整输出仍在1e-6内一致，pvlib误差0；两条既有实验质量口径均通过，
原始报告旧固定业务次数失败仍保留。标量5.808766s、位置/批量4.392940s，
组合墙钟10.39s、RSS318920KiB；机器结果v11-power-offset-equivalence-20261203.json。

## 仍未完成

## 命令原件窗口复核

1e6a524eaa08b92fbeb7c4d8ded32ccbbe6845ae独立clean源码复读既有A02 r1原件。
PV02五条命令及两健康站零命令的完整命令审核输出与f4666b0内存参考逐值一致：
正常、正常、confirmation_timeout、正常、正常。真实超时没有改写。
组合墙钟0.36s、最大RSS73776KiB，退出0；未重跑协议或更改原件。
机器结果v11-command-offset-equivalence-20261203.json。

## 长时预算边界

## 命令标签和独立标签QC窗口复核

f7c8e7f2f4203101e2145473a6f41dfa559a7c30干净源码复读上述午夜和A01训练日期原件。
同时从固定61fa4ac加载旧标签生成器及旧独立QC，四组输入行、完整三站标签和
完整独立QC逐值一致，两个QC均passed=true。finding数仍为1和6。
午夜组合墙钟0.67s、RSS65340KiB、临时索引2183168B；
A01组合墙钟0.62s、RSS62136KiB、临时索引2035712B；均退出0。
新索引列增加临时磁盘开销；短样本标签生成仍慢于旧内存路径，不声称普遍加速。
机器结果v11-label-window-midnight-20261203.json及v11-label-window-A01-20261203.json。
没有写回标签、更改原件或重跑协议，也未认证168h预算。

## 后续资源门禁

资源数字为短原件新旧路径合并进程的time -v实测，不能证明168h预算或生产并发。
其他QC仍存在全历史列表；多事件标签、局部无效掩码、时钟接入和正式清单仍未完成。
