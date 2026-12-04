# V1.1 逐站预计调控状态链开发核查

源码`1a930e5f19f9b94614ab1df1ba674d5fab150ae2`已推送，服务器独立clean目录
`/home/zy/pvcomm-tools/longrun/source-1a930e5`只读核算正在执行的962秒开发计划。
不改原计划、协议运行或物理模型，不分配A/B日期，不认证正式配额。

命令：`PYTHONPATH=src /home/zy/pvcomm-sim/.venv/bin/python scripts/v11_plan_state_review.py
--plan-file /home/zy/pvcomm-data/plans/longrun/development-a01-3ef19da/plan.json
--output /home/zy/pvcomm-data/plans/longrun/development-a01-3ef19da/state-forecast-1a930e5.json`。

实际退出0，墙钟0.84秒、time-v最大RSS186860KiB。三站分别核算962时刻、2条命令，
满足30%可用出力及设备可用的1秒网格时长分别为535/803/962秒。
原调控使用固定目标，六条命令的预计实际功率变化均低于容量20%，
因此三站`eligible_normal_control_count`均为0，合法拒控预测也为0。
保留全部不足条件，不把命令被合法接受等同于满足正式正常对照配额。
本计划只有A01，没有故障关联调控；`associated_controls_passed=true`为空集合结果，
不能据此宣称A02/A05/A06静态可行或正式调控门禁通过。

完整轻量报告为`v11-plan-state-development-20261203.json`，SHA256
`3437c4cf4f33f3fa10042386edf279feff6f7556f8c08a33f829f0b554e646b9`。
包含原计划/天气/来源及全部来源附件哈希、逐命令前后状态和预测结果。
输入哈希前后复核一致；开发预测不冒充实际接受、功率或反馈证据。

本地21项相关检查通过，含原NASA输入跨整点/512行批次边界与标量模型数值等价；
普通871 passed/105 deselected/51.17s，Ruff/461文件格式、双平台mypy319及schema通过。
一项初版测试使用了原契约禁止的A05延迟否定确认，配置实际拒绝；
回归改为验证该禁止保持，设备状态动态变化另用纯状态链合成测试，不绕过配置。

这不是168小时资源证明、完整日期/配额/任务容量审查、真实18组合或正式生产准入。
计划审查与所有特征发布资格继续明确为false，阶段一尚未结束。
