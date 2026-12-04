# V1.1开发回归：UTC午夜与同站重复维护

本报告仅证明本次开发切片，不是第9.2节完整工程门禁。正式A/B均未启动。

冻结源码`c2dfd00c886ef788cf8aecdff7410056af349767`，服务器独立checkout且clean。
运行`v11_midnight_c2dfd00`，证据目录
`/home/zy/pvcomm-data/runs/longrun/development/v11_midnight_c2dfd00`；
计划及结果位于`/home/zy/pvcomm-data/plans/longrun/development-midnight-c2dfd00`。
使用既有开发气象2024-06-14 23:58 UTC开始映射，真实1倍速270秒，跨过UTC午夜及整点。
三站物理/协议进程持续，PV01在90/140秒各进行一次15秒合法维护及真实恢复。
不是连续168小时，也没有把独立运行拼接为连续数据。

结果：运行completed、cleanup_errors为空；正常业务QC及独立标签QC passed=true。
独立完整APDU解析2388/2388，四路抓包内核drop均0、drain_complete均1；
主站回调对应2388/2388，日志对齐P99为3.792411ms，最大3.979009ms。
物理QC通过，已有模型离线复算最大误差0；该复算由既有QC执行，未比较新模型。
两次维护身份握手、生命周期、各自恢复GI及维护期物理连续均通过，
没有借用下次维护之后的恢复证据。3个有效正常站点标签，0 invalid/uncertain，0业务违约。
普通原始证据约11MiB为该短样本时点分配量，不外推为七路长时资源验收。

结果JSON SHA256：`af237c422c92204074a0a9c223d45607f0dd389bb988d27364c8904f9ae900a3`。
V2.0 release.json独立读取SHA256仍为
`894f1631eb93f701d7f621c0ab0c593d93e8ad3e36f07c6918fc429bd596e7f1`。

执行命令通过Windows原生SSH部署Git bundle，服务器调用
`nohup sh /home/zy/pvcomm-tools/run_userns_lab.sh .../python scripts/v11_development_smoke.py`
并指定独立plan/output/weather/run-id；进程不依赖SSH，WSL未启动。
首次启动wrapper缺少执行权限，仅保留nohup错误；改用sh调用已有wrapper。
首版927481e脚本在配置校验时发现旧release_after_s超出270秒，网络/采集均未开始。
修正运行脚本后在新冻结和新目录执行；全部旧错误日志及目录保留，没有更改阈值或标签。

927481e已推送，push CI47036654560、PR CI47036660530均为整体failure：
五项后端/物理/Arrow/数据/跨平台Python作业success，Frontend and browser失败。
前端错误是已有遗留项，未将整体CI报告为通过。
c2dfd00亦已推送；其CI结果须独立核验，不能沿用前一个提交结果。

尚未验收：多事件真实注入、18组合、PCAP轮转及跨分片重组、回绕/NTP专项、
168h等效解析/QC/标签/特征资源、七路可行性、完整A/B来源/状态链/机器判据冻结。
