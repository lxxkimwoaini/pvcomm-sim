# V1.1有限载荷socket审计开发验证

源码`bfa0a90a7aff9ed486d5fc3a3e3b7e5e904419f8`，服务器独立clean checkout。
本项验证有限载荷审计、正常重复维护及新资源尾锚点，不构成18组合、168h或七路资源门禁。
正式A/B均未启动，旧完整审计仍为默认，正式配置暂拒绝新profile。

## 旧真实A01投影

只读复用V2.0训练来源2024-06-07的item_000原件；manifest哈希
`c4054c7623efed781259c6a029312b853c8fb757f8d9b3f3acec66c6f2c32d83`。
2,148条调用的六字节投影逐值一致；1,864条长报文明确丢弃后缀，不作为完整APDU。
原先一条未上接口的TESTFR仍须具备内核接受、ENOTCONN及实际close，归因完整一致。
源文件未改动。投影目录是派生比较产物，不能视为新采集。

完整trace 3,640,752B，投影3,543,960B，仅缩小2.66%；没有声称显著节省磁盘或CPU。
组合过程墙钟0.78s、最大RSS49,920KiB、退出0；不是单路径168h测量。
完整机器报告见`v11-socket-prefix-A01-20261203.json`。
服务器原报告/trace在`/home/zy/pvcomm-tools/longrun/prefix-A01-bfa0a90/`，time在同级。

## 新真实采集

通过独立user/network/mount隔离、真实c104 2.2.1、原三站轻量物理及开发气象2024-06-14运行。
协议292秒、有效290秒；15/80秒三站各两次调控，PV01在150/200秒各维护10秒，230秒三站GI。
清单为每个任务保留60秒观察范围和真实恢复观察，未缩放实时协议。

后台协调进程2172909、PPID=1，不依赖SSH；结束后进程已退出。
原件`/home/zy/pvcomm-data/runs/longrun/development-prefix-bfa0a90/runs/v11_prefix_bfa0a90`；
计划`/home/zy/pvcomm-data/plans/longrun/development-prefix-bfa0a90/plan.json`；
日志`/home/zy/pvcomm-tools/longrun/prefix-bfa0a90.log`。

| 检查 | 实际结果 |
|---|---|
| 正常结束及清理 | completed，cleanup_errors为空，四角色库存/哈希/正常尾部通过 |
| syscall | 2,775条；master/rtu1/rtu2/rtu3发送339/1417/634/355次 |
| 原生前缀语法 | 长载荷截断与完整六字节发送均实际出现；每个角色有TCP close |
| 独立字节核验 | 全部2,745次已接受发送长度及前缀与本端完整PCAP重组流一致 |
| P0/P1 APDU | 2745/1607/727/411，全部0不完整字节 |
| 四路抓包 | kernel drop均0，drain_complete均1 |
| 正常业务 | 完整schedule QC通过；六次调控、三站GI和同站两次维护证据通过 |
| 时钟 | 13份活动来源通过；292条真实资源锚点覆盖有效区间、无掩码 |
| 采样RSS | controller/worker/capture/tracer总峰值946,823,168B，约903MiB |

有界读取逐行最多4096B；全文件哈希、角色库存和尾部检查仍保留。
较长发送只用于长度/前缀核验，完整报文继续依赖P0/P1及端日志；不能从前缀重建载荷。
新运行没有A01注入；A01特殊归因由上面的真实历史证据等价另行验证。
完整机器结果`v11-socket-prefix-live-20261203.json`，与服务器result.json一致。
manifest哈希`7755c18b495d8085cbf35e8bfd6196c0afc71d4b269c53e09daa1be6b2d06da5`。

旧重复A04原件以新源码重读仍是两个valid机制，all_mechanisms_passed=true，退出0。
这验证新增配置默认值没有使旧配置哈希失效；未重跑故障，也未更改旧标签或时钟失败事实。
报告`/home/zy/pvcomm-tools/longrun/events-rotation-bfa0a90.json`。

## 预算与剩余工作

启动前/home空闲102,488,444,928B、可用内存59,310,755,840B，短测资源检查通过。
空闲磁盘已低于此前214GiB记录，不能沿用旧快照预算或宣称正式生产准入。
短测RSS仅覆盖声明的活跃协议进程，不包含后处理完整压力路径，也不能替代七路测量。
当前仍有ptrace与非TCP syscall日志开销；168h完整解析/QC/标签/特征、临时空间及七路门禁待完成。
正式生产的源码/清单/来源/种子/机器判据冻结与完整18组合仍是前置条件。
