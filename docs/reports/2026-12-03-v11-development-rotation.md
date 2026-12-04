# V1.1真实重复故障及PCAP轮转开发回归

本项通过，不等于18组合、事件标签或168h后处理工程门禁；正式A/B未启动。
沿用已有2024-06-14开发气象，三站既有轻量模型及真实c104保持1倍速。

## 实际运行与证据

成功源码`595f2ee907644b6b64415d6174cec440107bb8a3`，clean。
902秒协议运行、900秒有效区间；PV01两次覆盖型A04，开始90/750秒，
每次12个2秒周期，分别保留90–150/750–810秒，间隔600秒；恢复GI在150/810秒。
这是针对重复准入缺陷的定向复测，不是新增正式样本或事后挑阳性。

运行：`/home/zy/pvcomm-data/runs/longrun/development/v11_rotation_595f2ee`。
计划/结果：`/home/zy/pvcomm-data/plans/longrun/development-rotation-595f2ee`。
日志：`/home/zy/pvcomm-tools/longrun/rotation-595f2ee.log`。
通过nohup持久启动，进程2064070，父进程随后由init收养的后台协调shell持有；SSH连接不是运行前提。

| 检查 | 实际结果 |
|---|---|
| 完成/清理 | completed，cleanup_errors为空 |
| 两次故障 | 各一次实际apply/restore、一次对应journal生命周期，事件身份分离 |
| P0轮转 | 1MB阈值，实际2片，共16854包 |
| P0重组 | 8460完整APDU，与独立字节核验逐签名一致，0不完整字节 |
| P1重组 | 三站4833/2407/1220完整APDU，0不完整字节 |
| 抓包 | 四路kernel drop均0，drain_complete均1 |

轻量机器结果`v11-development-rotation-20261203.json`与服务器原文一致，
SHA256=`6dff74e8e00ad1c94d9b4b6a1f9e6ed3e0ba577ba6c29ea92fda09ff31d61789`。
计划SHA256=`c079416624881e9ee1c29c593e86f0fa994b066759542ec04a507c12d55968a1`。
这里的轮转是存储边界，未重启连接、重设时钟或改写包时间。

## 原失败及最小修复

原f4666b0运行`v11_rotation_f4666b0`及全部原件保留。它正常完成，
P0分2片、8596完整APDU、四路drop0；第二次故障被准入控制跳过。
验收脚本又错误要求未准入事件存在events.jsonl，导致后处理异常退出。
595f2ee只读复核结果保存在原计划目录`review-595f2ee.json`，明确passed=false；
轮转/重组通过，重复故障失败，未把原件改为成功。

跳过时连接OPEN，周期1001年龄1.979361796秒；1006已在恢复总召唤真实收到，
但距当时598.982220914秒。1006是主动/GI反馈，未配置周期上送。
修复不对它套用周期新鲜度；仍要求故障结束后真实反馈、当前1001新鲜、连接OPEN、
无未决/歧义命令，断连及无效品质清除旧证据。合成回归覆盖上述准入分支。

## 其他新增能力及限制

命令QC索引在已通过的270秒午夜原件重读，与f4666b0实现全部输出逐值一致：
PV01一条accepted_complete，PV02/PV03无调控，原件及标签不改。
结果为`development-midnight-c2dfd00/command-equivalence-v2.json`。
可观测判据在同一正常原件全轴执行，三站总804站秒false、0 true、0 unknown；
产物在`labels/v11-observable-v1`，明确provisional且formal_release_eligible=false。
这不能代替退化/故障全轴判据、独立事件QC或时钟映射验收。

595f2ee push/PR CI 47042824023/47042828719整体failure；已核对push的五项后端作业
success，包括Ubuntu类型检查修复；历史前端ESLint仍失败。没有宣称整体CI通过。
后续新增批量pvlib/磁盘索引及分片QC兼容变更须另外验证，不能套用本次运行结果。
