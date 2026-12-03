# V1.1 冻结方案执行账本

授权：2026-12-03用户正式执行任务。依据仓库根目录
`PVComm_长时联合仿真数据集建设方案_V1.1_冻结修订版.md`（完整434行），
审查基准`eac70bdadc4bbfe7578ae8c6132a3354983a08a7`，分支`feat/v04-scenarios`。
此授权取代旧分段累计168小时生产安排；保护所有V2.0、新失败及有效证据，WSL保持停止。

固定顺序：第8节12项代码改造→服务器来源占用、物理状态链及A/B机器清单冻结→
第9.2节真实18组合/边界/168h等效后处理门禁及第10节验收→A七个24h→A独立验收→B连续168h。
每套126计划事件不等于126实际阳性；不得根据结果换参数、补跑或改标签。每运行最多一次连续性损坏重试。

## 本轮实施位置及验证

1. config/lab、scenes、service、faults及schema：604800秒有效区间加启动收尾、有界清单、重复维护区间及事件唯一性。
2. isolated_runner/lab_worker：维护身份握手、故障逐事件生命周期、恢复前禁止叠加及旧入口兼容。
3. regional/link_fault/delay_fault：三站预建透明中转及每事件恢复/排空证据。
4. terminal_faults/c104_runtime/confirmation/commands：隔离待响应、回调、实际接受计时及命令归因。
5. clock/events/capture/parser/pcap：时钟偏移记录、跨分片状态、15-bit回绕、流式PDML及大文件哈希。
6. power/runtime/qc：有界IPC、连续跨日、分块核算，不改物理方程或已验收模型。
7. labels/dataset/features/QC：独立观测判据、局部无效区间、事件级统计及规则代理投影。
8. scripts/configs/docs：气象实际占用（含边界）、逐站候选区间/状态链、正常业务比例、完整冻结清单和来源哈希。

每个切片增加实际回归测试；执行Ruff、mypy、相关pytest及schema检查。
真实协议仅在授权服务器隔离网络进行；未运行或失败项目明确记录，不由普通测试代替。
完整工程门禁前禁止任何正式A/B运行；A未通过时禁止B。Git仅提交源码、配置、方案与轻量统计。

## 初始检查

本地Python3.11.15虚拟环境；系统Python3.13.5不用于项目。uv0.11.13、Git2.52.0、
gh2.102.0、Node24.14.0、pnpm11.5.1。Git已有正确origin，gh账号lxxkimwoaini。
初始唯一未跟踪文件是用户提供的冻结方案，未改动既有源码。
服务器历史SSH入口已找到；Windows缺少已验证known_hosts及历史专用密钥，
首次严格校验连接退出255（shell报告1），没有关闭校验或启动WSL；已向用户询问现有Windows配置路径。
服务器气象占用、资源检查及所有真实门禁此时均未执行，不能冻结A/B日期或声称通过。

## 已完成的开发与来源检查

阶段一新增关联切片涉及pipeline/longrun_layers、qc/longrun_layers、
longrun_services/longrun_events/observable共享读取及只读v11_layer_review入口。
按实际机制和事务关联，不移动业务标签；独立审核遗漏/伪造，保留非计划违约与unknown。
以生成fixture验证边界和因果读取，再在新干净源码复读595f2ee、f4666b0和A02 r1原件；
不重启协议、不替代完整时钟/窗口掩码/18组合门禁，A/B保持禁止启动。

后续协议QC有界切片涉及qc/v01与qc/protocol_index，原日志使用位置索引，
精确报文多重集、FIFO、P99和物理前置状态改磁盘查询；原QC判据与报告契约保持。
生成fixture验证重复/缺失/相同时间/资源释放及Python历史内存，再用干净源码
对照固定93daff3完整报告，只读复核午夜及V2训练A01原件；不启动新协议或正式生产。

物理QC后续有界切片仅处理精确误差累计、状态响应检索和完整诊断流式保存，
新增v11-power-stream-v1独立开发profile/schema，默认旧报告保持兼容。
以固定0a714e6旧实现比较短原件的完整数值/判据与外部诊断行，
不比较物理模型、不重跑协议；新增目录原子完成，失败派生证据保留。

后续时钟/掩码切片在domain/validity、qc/longrun_clock及pipeline/longrun_validity实现。
逐原文件检查时钟原顺序、括号不确定度及原点漂移；resources逐秒锚点须实际覆盖有效时段。
源时钟倒退或不能定位的缺失不局部放行；不改原UTC、不向无锚点区间外推。
现有按启动偏移的离线查询在超过既有100ms预算时先隔离，不冒称已切换分段重算。
半开区间、重叠掩码并集、初始不足历史及窗口结束网格按纳秒边界测试；
observable unknown不作为业务掩码输入。先完成可复用的机器契约和真实原件复核，
再接正式标签/特征流水线，不提前认证阴性或正式发布。

下一特征接通切片复用features的纯观测窗口生成与既有白名单，旧sample_windows作兼容包装。
在pipeline/longrun_features及独立只读脚本中，把多事件ServiceFinding与完整独立observable轴
在特征构造后关联，保存业务/输入掩码及尚未认证的发布状态，禁止调用旧EventLabel绑定规则。
一次观测遍历投影13/22/39/30列，四模式共用样本ID；按512行写Arrow，输出拒绝覆盖、失败留证。
冻结判据和全轴摘要须与原分层报告匹配，因果、同伴、持久上下文与边界按生成fixture检查，
再对真实原件复核兼容窗口及新多事件导出，不改来源/参数或训练算法。

下一独立socket审计切片在capture/socket_audit及qc/socket_audit中新增显式开发profile：
strace仅保留每次sendto的六字节前缀、完整长度/返回值/错误和TCP关闭证据；
仅完整六字节TESTFR可用于原A01特殊归因，较长载荷明确不完整，完整线载荷仍以P0/P1为准。
旧profile与原件保持可读，默认仍使用旧profile；新profile只允许开发清单显式选择。
先以旧真实A01原件逐调用投影比较、完整A01归因及损坏证据拒绝回归证明等价，
再运行最短必要真实c104开发检查新采集语法、四角色身份、PCAP及关闭证据。
逐文件哈希/尾部/完整库存检查不变，限制单行内存；不声称消除了ptrace开销，
不将短测当作168h或七路资源门禁，证明前不启用正式生产。

Windows原生SSH已恢复，主机密钥与历史成功连接指纹一致；凭据仅存储于仓库外专用SSH目录。
WSL未启动。服务器活动旧源码及Web服务保留，新验证使用独立冻结checkout。
只读资源检查：可用内存约55GiB，/home物理盘约215GiB可用；该值不代替七路长时实测。
已保留763条来源配置盘点，无扫描错误；退役及其他来源尚须核对，production_freeze_allowed=false。
6月23日已有占用，6月无法容纳所需独立连续七天；依授权补下载同地点2024年7月完整月，
保持变量、处理及模型。输入位于服务器inputs/nasa-power-huixian-202407-month，尚未冻结A/B日期。
数据下载与盘点日志在本地outputs/longrun保留，不提交外部原始输入。

首切片实现及未完成项见docs/v11-implementation-status.md。
普通测试606 passed/79 deselected/37.45s，mypy246源文件、Ruff代码与schema检查通过。
270秒真实午夜/重复维护开发回归脚本已编写，尚未运行；不属于正式18组合门禁或生产。
