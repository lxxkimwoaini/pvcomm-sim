# V1.1逐事件机制诊断真实原件复核

处理源码`2d587c7d9de4466425d0471c9db0b4136d89970f`，服务器独立checkout且clean。
仅复读已保留开发原件，没有重跑协议、覆盖原报告或改变原始日志/PCAP。
本项不是完整协议质量、独立业务标签或18组合工程门禁；正式A/B仍未启动。

| 原件 | 逐事件结果 | 墙钟 | 最大RSS | 退出 |
|---|---|---:|---:|---:|
| v11_rotation_595f2ee | 两次PV01 A04均valid | 2.31s | 61684KiB | 0 |
| v11_rotation_f4666b0 | 第一次valid；第二次not_executed，previous_business_not_recovered | 2.20s | 60492KiB | 1 |
| v11_a02_61fa4ac_r1 | PV02 A02 valid，实际激活命令关联及物理前置条件通过 | 1.92s | 62268KiB | 0 |

旧失败运行的第二事件没有journal，新入口保留未执行原因及第一事件结果；
没有将整段运行抹为正常或删除它。A02原整体clocks失败报告保持不变，
此次局部机制审查通过不修复丢失的资源采样，也不认证原运行整体合格。

四路capture先完整连续重组写入临时磁盘索引，随后按事件窗口查询。
A02基线和恢复时延只报告实际读取的局部区间，三站双向指标均通过。
真实原件、逐事件准入/journal、配置与capture成员哈希随机器报告保留。

对应轻量机器报告：

- `v11-event-rotation-595f2ee-20261203.json`
- `v11-event-rotation-f4666b0-20261203.json`
- `v11-event-a02-61fa4ac-r1-20261203.json`

服务器报告分别保存在原development计划目录的`event-review-2d587c7.json`。
time -v原文保留于`/home/zy/pvcomm-tools/longrun/event-*-2d587c7.time`。
这些短样本资源值不能证明168h RSS≤8GiB、临时空间≤5GiB或七路并行生产能力。
