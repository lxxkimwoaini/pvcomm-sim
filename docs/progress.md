# PVComm 开发进度

## 2026-12-03：物理流式诊断真实短原件等价

a25fce4已推送并在服务器独立clean源码复读午夜及V2训练A01原件，
与固定0a714e6完整旧物理报告在既有1e-6容差内等价，差异0；
165/159条外部诊断读回完整相同，流式报告通过schema。原正常脚本passed=false保持。
旧/新耗时5.744/5.104s及5.372/4.726s；time-v包含两实现及读回，
RSS293752/290708KiB不是流式单路径峰值，不能替代168h资源预算。
机器报告/哈希及完整路径见reports/2026-12-03-v11-power-stream-equivalence.md。
a25fce4两项CI运行47064676347/47064669339逐job核对，五项后端success、前端failure，整体failure。
阶段一继续处理时钟覆盖及局部有效区间，不启动正式A/B。

## 2026-12-03：物理QC完整诊断流式保存切片

qc/power误差数组改精确最大值累计，IOA2001状态响应流式保留每项合法操作的最早响应；
完整馈线诊断写独立JSONL，每行仍参与原平衡与运行界限判断，默认旧内存报告兼容。
新增v11-power-stream-v1/schema、只读review和固定0a714e6短原件等价脚本。
输出拒绝覆盖，成功原子完成，失败保留不完整派生证据与error.json；不修改原件或物理方程。

普通768 passed/86 deselected/52.35s，双平台mypy292文件通过（前一执行上下文）；
本次续接实际复核4项专项0.24s、Ruff/428文件格式/schema及diff检查通过。
服务器严格SSH连接成功，独立source-7a36cd3工作区干净；/home可用214GiB，
available内存56636MiB，该瞬时值不是七路生产资源门禁。
提交后用独立clean源码复核午夜和V2训练A01原件；等价比较同时执行旧新路径，
不作流式单路径RSS或168h门禁。完整门禁及正式A/B仍未启动。

## 2026-12-03：协议QC磁盘路径真实短原件逐字段等价

7a36cd3已推送，服务器独立clean源码对午夜及V2训练A01原件完整复读，
与固定93daff3原QC报告逐字段一致，差异项均0；两份原正常脚本passed=false原样保留。
索引耗时2.770/2.418s，旧路径2.389/2.245s；短样本更慢，没有宣称加速。
time -v覆盖同进程两条路径，不作为索引单独RSS或168h预算证据。
源manifest、原报告/time哈希及真实统计见reports/2026-12-03-v11-protocol-qc-equivalence.md。
未重跑协议，未改原QC结论。完整门禁及正式A/B仍未启动。

## 2026-12-03：协议QC全历史内存改磁盘证据

qc/v01入口改为ProtocolIndex原日志位置及四路完整重组索引；
完整APDU签名、双端字节与回调多重集、主站精确FIFO、时延P99及事件ID计数改临时SQLite。
不再复制整段观测、物理状态、原回调和全部APDU至Python列表；
物理前置状态按原模型时刻及同刻最后原记录查询，维护恢复只取首个实际点。
原QC判据、v01-evidence-v5契约、失败统计和生命周期控制帧证据保持，未近似P99或降采样。
新增固定93daff3完整旧QC只读等价脚本，干净源码后验证午夜及V2训练A01原件。

生成fixture相关45项通过，普通764 passed/86 deselected/61.13s；
Ruff/424文件格式、双平台mypy289文件、schema通过。单独只检查测试文件的mypy命令
曾因未包含源码根而报import-untyped，随后按项目完整双平台检查通过，未屏蔽类型。
20000条唯一键/FIFO/P99的Python历史内存回归通过，不代表SQLite/子进程RSS或临时空间门禁。
168h完整流水线与其他物理结果路径仍待实测。阶段一继续，完整门禁和A/B均未启动。
16d2ec7 push47061278542及93daff3 push47061568511五项后端CI通过，前端failure。

## 2026-12-03：三份真实原件分层关联复核

16d2ec7已推送并在服务器独立clean源码复读595f2ee、f4666b0和A02 r1，未重跑协议。
schema、独立业务和关联审核均通过；611dec1原业务账本除处理源码身份外逐字段一致。
两次A04各五条finding关联同一ID；旧失败只保留首次、第二次not_executed；
A02仅关联实际超时命令，其他四正常命令保留。三份未关联阳性数均0。
独立observable完整主站轴分别900/900/440s，目标站true分别36/18/2s，健康站0；
输入覆盖仍provisional，不能把无unknown短原件外推正式长时。
实际A04可观测判据晚于业务违约，A02早于业务超时，没有强制同步起点。
墙钟2.06–2.54s、最大RSS60376–62412KiB。完整账本/原time及哈希保留，
详见reports/2026-12-03-v11-layer-association.md。原失败与全部生产门禁结论不变。

## 2026-12-03：实际机制、业务finding及独立可观测轴离线关联

新增v11_layer_review开发诊断及结构schema，共享一次完整四路TCP重组索引。
机制报告增加原journal实际阶段/命令引用；实际事务或已验证IOA抑制起点关联finding，
独立审核另行重建条件并检查遗漏/伪造/歧义，未关联阳性完整保留，不声称排他因果。
observable沿完整原主站日志执行再离线关联，原记录倒退报错，不由索引排序隐藏。
保留unknown与业务阳性的独立性；前置退化仅保留有证据的正长度区间，
既有其他业务违约覆盖时不制造提前量。当前不认证阴性事件、完整时钟/协议或窗口掩码。

相关76项回归通过；普通755 passed/86 deselected/57.81s，最终关联18项专项通过。
Ruff/420文件格式、双平台mypy286文件、schema通过。新增实际发送字段使旧六个A06
隔离fixture缺task_id/sent_utc_ns而失败，补全真实格式字段后通过，未放宽实际校验。
干净源码后复读原件，不重跑协议。完整门禁与正式A/B保持未启动。
611dec1 push47058894753、f7c8e7f push47057912310及4a0b6e7 push47059639402
五项后端CI均success，Frontend and browser为failure；未宣称整体CI通过。

## 2026-12-03：业务账本三份真实原件复核归档

611dec1干净源码只读复核三份原件，独立业务审核七项均通过。
595f2ee两次A04共10条测点finding；f4666b0旧失败只保留首次五条，第二事件未执行事实不变；
A02五命令一条实际确认超时、四条正常完成。finding数量不作为独立故障次数。
墙钟1.99–2.47s、最大RSS52284–54192KiB；完整账本及time原文保留，轻量报告含哈希。
详见reports/2026-12-03-v11-service-evidence.md。没有新启动协议任务。
上述通过仅限业务审核，协议/时钟/关联/有效掩码及168h资源仍未认证；正式A/B均未启动。

## 2026-12-03：完整时间轴业务证据账本

新增v11_service_review，只从实际主站/终端/物理/解析证据重建三站完整业务finding，
不按注入时刻截取或直接赋阳性。复用原ServiceFinding/SLA，长时finding身份加站点命名空间；
独立audit_service_findings重建命令/新鲜度期限、引用/因果及恢复，不调用账本生成函数。
保留未知、截尾和正常命令；finding数不作为故障事件数。
该入口仍明确protocol/clock/事件归因/有效掩码未认证，formal_release_eligible=false；
独立可观测异常保持分离，不使用旧EventLabel的observable=service绑定。

12项新账本及伪造/遗漏/移动期限/计划无关测试通过；普通736 passed/86 deselected/66.95s，
随后新增计划无关回归在12项专项通过。双平台mypy282文件，Ruff/415文件格式/schema通过。
新增源码干净提交后复读既有长时原件，不启动新协议任务。
f7c8e7f两份真实原件完整标签与固定旧生成器/旧独立QC逐值一致且均通过，报告已归档。
完整工程门禁与正式A/B仍未启动，阶段一继续。

## 2026-12-03：命令标签及独立QC改为原件窗口

命令标签按APDU索引读取实际请求/确认对象；只读取任务窗口与首个合法反馈，
不为最后一条命令复制后续整段遥测。独立标签QC保持独立重建业务判定，
仅将证据访问替换为索引/流式读取；新鲜度独立扫描去重有序可用时刻，不保留全点历史。
总召唤恢复只读取真实请求/结果区间内报文；原内存路径继续作为等价参考。
内部索引明确区分model_mono_ns与求解/记录单调时刻，最近物理状态按模型时间查询；
长时parsed对象索引补上CA与双端地址核实的站点归属，避免把全部报文当全局context。

新增迟到肯定/否定确认、双响应歧义、晚反馈、同模型时刻顺序、
求解时间晚于模型时间和20000条尾部/重复时刻内存回归。
相关107项通过；最终普通725 passed/86 deselected/64.73s，
双平台mypy278文件、Ruff/411文件格式/schema检查通过。
等价脚本同时加载固定61fa4ac的标签生成器和独立QC参考，待新干净提交实读。
仍有qc/v01、物理结果/诊断及其他全历史路径，168h资源预算未通过。
2d587c7 push五项后端CI均success，前端failure；阶段一继续，正式A/B未启动。

## 2026-12-03：逐事件机制诊断及局部失败保留

2d587c7已推送。干净源码只读复核三份真实原件完成：595f2ee两次A04均valid；
f4666b0第一次valid、第二次not_executed且整体诊断退出1；A02 r1机制及命令关联valid。
没有重跑协议或覆盖原报告，A02原clocks失败保持。三进程RSS60492–62268KiB，
详见reports/2026-12-03-v11-event-mechanisms.md及三份机器结果，不代表168h门禁。

新增LongRunEvidence：四路PCAP先完整连续重组写临时索引，再查询事件局部窗口；
原日志仅索引不可变原件位置，配置/来源/执行表、四路capture及run_id逐项校验。
新增v11_event_review只读入口，逐事件保存机制valid/invalid/not_executed；
检查准入和execution一致、journal身份/单调顺序/原UTC映射、重复故障隔离、
真实命令激活窗口、物理前置条件、A06实际hold和接受关联及A08合法维护身份。
A02时延窗口显式限定实际审查范围，不将局部基线描述为整段运行基线。
报告始终保留业务标签/完整协议质量未评估、正式发布及工程门禁未完成。
APDU临时索引仍保存派生JSON，未证明168h临时空间预算，尚未生成局部窗口掩码。

28项新生成证据专项通过，全部普通715 passed/86 deselected/51.00s；
Linux/Windows mypy278文件、Ruff及410文件格式/schema检查通过。
首次合成PCAP缺SYN握手和A06 fixture未展开默认字段的失败已修正；未放宽解析校验。
干净提交后复读既有真实A04成功/失败及A02原件，暂不重跑任何协议。

1e6a524的真实A02命令窗口完整输出与f4666b0参考逐值一致；五条命令真实超时保持。
机器结果已归档到reports/v11-command-offset-equivalence-20261203.json。
该提交push/PR CI 47053384914/47053391175均五项后端success，历史前端failure使整体failure。
阶段一继续，完整工程门禁及正式A/B未启动。

## 2026-12-03：命令QC使用原件时间窗口

audit_commands兼容磁盘EvidenceRows，只保留调控任务列表和当前实际命令期限内的观测，
不再复制全部站点历史；稳定时间排序、独立run_id、同目标证据唯一性及半开边界不变。
新增五组缺失/重复命令内存对照和20000条站点历史内存回归，相关44项通过。
最终普通687 passed/86 deselected/46.54s，双平台mypy274文件、Ruff及406文件格式通过。
开发中测试类型推断及不定长参数类型错误已修正，没有屏蔽检查。
新版只读命令对照脚本以原f466内存参考验证原件位置窗口，待干净提交复读。
原qc/v01及其他调用者仍有全历史列表，不能据此声称完整QC有界。

2486d76在午夜及训练日期A01原件的完整输入/标签/独立QC均逐值一致；
物理完整报告1e-6内一致，pvlib误差0。短样本标签位置路径更慢，未外推长时收益；
详见短原件后处理等价报告及三份机器结果。阶段一继续，正式A/B均未启动。

## 2026-12-03：证据索引改为原件字节位置

标签和物理QC临时索引不再复制完整JSON，改为原JSONL字节位置、长度、逐行SHA256及必要查询列；
最多16个无缓冲原件句柄、8MiB单行边界，读回校验原件身份/大小/修改时间和原始行摘要。
支持CRLF、Unicode、空行及稳定顺序，inline路径仅保留给既有合成fixture。
文件替换、截断、同长度同mtime篡改、跨来源位置及超长行均拒绝，原件不改写。
75项标签/物理/索引专项通过；普通680 passed/86 deselected/44.68s，
随后新增来源/超长行回归，索引专项13 passed；双平台mypy274文件、Ruff及406文件格式通过。
完整标签等价脚本改为独立内存原件参考与位置索引比较，真实短原件复读待干净提交。
没有据结构推断168h临时≤5GiB，后续仍须实际测量完整流水线。

资源写入修复3e66399真实/proc四条采样及3段时钟映射通过，完整结果已归档；
旧A02资源历史缺失结论保持，未重跑协议。39ff0fa push五项后端CI成功，历史前端失败使整体failure。
阶段一继续，完整18组合及正式A/B均未启动。

## 2026-12-03：A02协议项通过，资源历史失败保留并修复

61fa4ac的442秒A02开发复测结束：网络/命令/物理/抓包八项通过，
整体passed=false，唯一失败clocks来自resources.jsonl仅有末条采样。
实际原因是资源历史共用Linux原子覆盖IPC函数，改为独立追加JSONL，
保留旧失败原件与报告，不回填丢失记录、不第三次启动A02。
完整报告及机器结果见reports/2026-12-03-v11-a02-development.md。
资源与批次存储历史新增回归、IPC原子快照回归通过；真实/proc探针待干净源码执行。
普通回归首次671 passed/1 failed源于Windows同tick测试时钟，改用确定性fixture后专项通过；
未改采样周期、时钟阈值或真实结果，最终检查随后记录。

最终普通672 passed/86 deselected/42.02s，双平台mypy274文件、Ruff及405文件格式检查通过。

39ff0fa已推送，真实午夜原件3站完整标签及独立QC与旧实现逐值一致，
QC passed=true，墙钟0.76秒、最大RSS51900KiB。正式A/B均未启动。

## 2026-12-03：遥测新鲜度逐点扫描切片

标签输入索引新增主站可用UTC时间和有效点查询，按站/IOA逐点读取，
保持品质严格true、零值有效、available_at稳定排序及半开结束边界；
新鲜度判定只保留前后两个样本，不再逐IOA复制并排序全部历史。
旧内存参考路径保留，维护豁免、期限和证据语义不变。
20000点迭代内存回归及相关专项60 passed；最终普通671 passed/86 deselected/40.21s，
Linux/Windows mypy均273文件通过，Ruff及404文件格式检查通过，退出0。
新增只读完整标签/独立QC等价脚本，待干净提交部署复读真实开发原件。
临时索引仍保存完整JSON副本，未证明5GiB临时预算；多事件标签仍未完成。
PV02 A02开发复测仍在原持久进程运行，未重复启动。阶段一继续，正式A/B均未启动。

## 2026-12-03：A01流式审计原件等价通过，修复A02三站拓扑核验

307ab2b已推送，在服务器独立clean源码复读V2.0 item_000训练/开发日期原件：
2148系统调用、事件区间及完整TESTFR归因dict与旧实现逐值一致，退出0；
墙钟1.31秒、最大RSS50476KiB。原V2.0发布及原件未改、测试分区未用于此复读。
报告与完整轻量机器结果已归档，不作为168h资源证据或关闭strace的依据。

A02旧验收器假设所有中转段都是当前目标；三站预建时会拒绝另外两站，
新增longrun_contract分支要求全部三站映射/唯一namespace/内部双向接口完整，
仅针对当前故障选择修改口，同时仍核查所有qdisc恢复及零丢包。
三站双方向6项新增回归通过，缺失/重复/伪造身份/宿主端口/非目标基线损坏均拒绝。
与既有延迟及长时配置合计30项专项通过，双平台mypy272源文件通过。

新增PV02 A02真实开发脚本：442秒，150秒激活前正常运行、157秒命令、
225秒GI及4次正常调控，保持60秒既有任务观察区间。首次配置因任务观察重叠在本地被拒绝，
未创建服务器运行；调整开发排程后完整校验通过。计划覆盖实际物理前置条件、迟到确认归因、
三站基线/恢复时延及新括号锚点。未运行前不计通过，仍非正式18组合门禁。
正式A/B均未启动。

本切片普通669 passed/86 deselected/41.23s，Ruff、格式403文件及schema检查通过；
307ab2b push五项后端CI均success，历史前端失败使整体failure。

## 2026-12-03：短原件特征/物理等价通过，socket审计流式改造

76f8bac已推送并在服务器独立clean checkout复读午夜原件：855站点游标业务特征逐值一致，
原函数0.171905秒、索引0.191530秒；短样本无加速，组合进程墙钟0.63秒、最大RSS46664KiB。
物理QC两路径完整输出在1e-6内一致，pvlib重算误差0；采用原有实验质量口径两条均通过，
原始物理报告保留旧固定正常业务次数失败，不删失败项。组合墙钟10.36秒、RSS311320KiB。
完整机器结果与限制见reports/2026-12-03-v11-postprocessing-equivalence.md。

socket审计新增有界逐行读取与事件区间调用选择，仍验证所有文件哈希、退出尾部及所有者；
不忽略事件外损坏。原strace继续保留；完整callback队列和PCAP列表尚未有界化，
不能称轻量替代已通过。新增半开边界、事件外坏尾及超长行3项回归，22项专项通过；
双平台mypy271源文件通过，完整普通与真实A01原件等价待执行。
阶段一继续，正式A/B均未启动。

socket切片最终普通663 passed/86 deselected/37.12s，Ruff、格式及双平台mypy271源文件通过。

## 2026-12-03：命令上下文索引与真实原件等价检查继续

70964d6物理QC新旧完整输出逐值一致（1e-6容差），pvlib重算误差0，
标量5.744秒、索引批量4.393秒，组合进程最大RSS311648KiB，退出0。
两条原始evaluate_power输出均为false：该脚本误用旧固定正常业务次数口径，
不适用于显式调度午夜样本；诊断保留，不能称整体物理QC通过。
更新等价脚本显式采用已有require_normal_business=False及classify_quality实验口径，待冻结复读。

特征提取改为索引获取最新命令、唯一迟到响应及当前维护区间，保持原M2字段、
严格available_at<t、epoch/任务身份和同目标歧义规则。新增合成任意游标对照及15000条历史
查询成本回归；首次成本测试发现SQLite选错索引，增加实际统计后定向通过。
完整短原件对照脚本已新增，尚未运行。该优化不等于168h后处理预算已达标。
70964d6 push五项后端CI全部success，历史前端失败导致整体failure。
阶段一仍未完成，正式A/B均未启动。

本切片最终普通660 passed/86 deselected/35.60s，双平台mypy270源文件、
Ruff、格式400文件及schema检查通过。真实原件复读使用随后冻结的干净提交。

## 2026-12-03：重复A04/真实轮转定向复测通过，继续后处理改造

595f2ee干净源码真实902秒定向复测通过；两个A04各独立施加/恢复一次，P0两片、
8460完整APDU与独立核验一致，四路drop0、全部drain_complete=1、cleanup_errors=[]。
机器结果SHA256=6dff74e8e00ad1c94d9b4b6a1f9e6ed3e0ba577ba6c29ea92fda09ff31d61789，
报告docs/reports/2026-12-03-v11-development-rotation.md；原f466失败原件与新失败报告完整保留。
336cb8e修正只读对照脚本的场景配置加载；午夜原件全部命令QC输出与旧f466逐值一致。
同一正常原件新增独立主站判据全轴导出804站秒false、0 true/unknown，仍为provisional。
595f2ee两个CI整体failure；push五个后端作业success，Ubuntu类型缺陷已消除，前端历史失败保留。

新增括号UTC/mono锚点、偏移/未知段审计，9项合成步进/漂移测试通过；旧记录不伪装具备精度证据。
新增512行离线pvlib批量计算，与原方程7项数值回归在1e-6内一致，不修改运行物理模型。
物理QC采用磁盘证据索引与逐时潮流分组；尚未完成真实原件的整体QC等价和168h资源压测。
所有机制QC入口及标签证据哈希改读manifest有序分片，独立TCP核验用磁盘后备，保留旧单文件兼容。
原常驻strace仍保留，只将完成检查/哈希改为有界读取，未未经证明关闭审计。
辅助可观测导出新增CLI、跨run拒绝与原子完成，失败暂存不删除；仍不能作为正式多事件业务标签。

当前普通658 passed/86 deselected/44.07s；新增物理批量与既有空间回归10 passed/1.32s；
Ruff、双平台mypy268源文件及schema检查通过；最后格式折行已修正待复核。
正式A/B清单、完整多事件标签/局部掩码、有界特征/QC、18组合及168h等效门禁仍未完成。
正式A/B均未启动，不据开发回归宣称完整门禁通过。新源码冻结后继续真实短原件等价重读。

## 2026-12-03：轮转原件完成，重复事件准入缺陷定位修复中

f4666b0真实902秒开发运行completed、cleanup_errors=[]；P0实际分为2个文件，
17093包、8596完整APDU、0不完整APDU，四路drop0且drain_complete=1。
首个A04实际施加与恢复；第二个被previous_business_not_recovered跳过，不能算重复故障通过。
原验收脚本错误地要求被跳过事件仍存在events.jsonl，退出1；采集/解析原件不覆盖。
实际跳过时PV01 OPEN，1001年龄1.979361796s；1006是恢复GI的已接受目标，
年龄598.982220914s。1006未配置周期上送，给它套周期新鲜度是工程缺陷。
修复保留1001新鲜度、1006撤销后实际收到、断连/无效品质清除及未决/歧义命令拦截。
验收脚本改为明确输出跳过/缺失日志失败项，不能异常退出后遗漏报告；待冻结重读原件和定向复测。

独立主站可观测判据实现与16项因果/身份/正常爬坡/维护/unknown回归已完成，
规则配置SHA256=66765ea6a2b27bc744682d4298b1fa7c138bdc8840208b8d3c94b402c9856327。
导出始终标记formal_release_eligible=false，事件级QC/时钟映射尚未完成，不能发布正式标签。
命令QC增加按run/时间的一次索引和二分区间查询，保留逐命令独立证据与半开窗口；
不同run重用单调时段不再相互截断。旧短原件逐值等价重读待冻结后执行。
Linux控制器联合类型修复15833f2已普通推送；此前f4666b0两个CI整体failure，
Ubuntu类型检查及历史前端作业失败，不能称CI通过。修正后CI待核验。

此前普通638 passed/79 deselected/44.61s；后续新恢复/索引变更的最终检查另记。
完整阶段一、正式A/B冻结清单、18组合及168h等效门禁仍未完成，正式A/B均未启动。

本切片最终普通645 passed/79 deselected/39.62s，Ruff与格式389文件、双平台mypy261源文件、
schema检查通过。62f70a5为独立可观测判据，1b67256为命令索引；服务器原件等价重读及恢复准入
定向复测将在干净的新提交执行。短原件对照不代替168h压力验证。

## 2026-12-03：轮转与跨分片解析切片

d2142ac已推送并部署独立服务器checkout；7月744小时、字段范围、来源快照哈希实际校验通过。
输入weather SHA256=2e8f34cd99ed77bc44050ddc756d2e78bccb509fc7a07f87be976a9a66b8aef5；
日期隔离、物理可行性及状态链尚未完成，所以production_freeze_allowed=false。
新磁盘PCAP核验器重读真实短样本四路，与c2dfd00参考实现逐值完全一致：
P1分别1412/646/330 APDU，P0为2388 APDU；这不是168h资源压测。

本切片新增物理盘spool、按大小无覆盖轮转、周期丢包统计日志、原子目录归档及分片哈希。
同一采集的分片通过有界管道进入同一个TShark，保留跨分片TCP状态与全局帧编号/分片范围；
不修改原始包或时间戳。配置冻结轮转大小及统计间隔，首尾正常观测至少60秒，
事件之间600秒间隔仍保留。旧单文件入口不改。
实际Ruff/format、mypy258、schema通过；普通622 passed/79 deselected/37.29s。
900秒真实重复A04/1MB轮转开发回归脚本已配置验证，尚待冻结启动及实际结果。
完整阶段一、多事件标签、可观测判据、A/B清单及正式工程门禁仍未完成。

## 2026-12-03：首项真实开发回归通过，多事件与有界证据继续实施

927481e及c2dfd00均已推送。c2dfd00独立服务器checkout真实270秒午夜/重复维护运行完成，
正常业务与独立标签QC通过，2388/2388完整APDU、四路drop0、3 valid正常标签、cleanup_errors为空。
报告docs/reports/2026-12-03-v11-development-midnight.md记录首版配置错误及保留证据；
该回归不等于完整边界/18组合/资源工程门禁。V2.0 release哈希再次一致。
927481e的push/PR CI五项后端相关作业success，前端作业失败，整体CI仍failure。

新增开发入口复用六类机制的逐事件控制/回读目录，三站A02透明中转预建，
近期业务反馈恢复后才准入下一事件，未恢复记录跳过，不移动时间。
正式生产入口仍阻止准入，旧单故障标签入口拒绝多事件证据，等待事件级标签/QC完成。
新增完整M2到30项去代理特征的流式精确投影、全部读回及标签/索引原样校验；未训练。
独立PCAP重组增加磁盘历史字节、乱序溢出后备、连续跨文件状态及流式输出接口。
此时普通测试616 passed/79 deselected/39.16s；mypy255源文件通过，Ruff最终复核后提交。
168h等效资源实测、正式A/B完整冻结、机器判据及生产仍未完成。

## 2026-12-03：V1.1冻结方案正式执行，阶段一首切片

基准eac70bd，分支feat/v04-scenarios，origin及账号沿用lxxkimwoaini/pvcomm-sim。
冻结方案原文保留入库；新增执行账本及逐条实现状态，不改变三站、六类、A/B规模或模型。
长时有界配置、重复维护身份/QC、回调恢复、迟到确认归因、流式PDML/哈希及Linux有界IPC已实现。
真实普通测试606 passed/79 deselected/37.45s，专项21 passed/0.58s；Ruff代码检查、mypy246、schema通过。
格式检查三处折行已修正，交付前复核。尚无真实协议门禁或正式A/B启动。
Windows原生SSH连接恢复，WSL保持停止；服务器55GiB可用内存、/home约215GiB可用为只读时点值。
完整保护V2.0及半小时验收原件；新代码使用独立checkout，不修改活动Web源码。
服务器763条来源配置盘点发现6月23日占用，已按唯一邻月授权补下载7月NASA输入，
尚待历史边界核对、物理可行性及逐站调控状态链，A/B日期未冻结。
后续先执行270秒开发午夜/重复维护回归，再继续未完成工程项；该短回归不替代18组合或168h压测。
本切片提交、推送和CI待实际执行后另记。

## 2026-12-03 09:35：V2.0三尺度正式发布及独立验收完成

服务器release已于2026-12-02 16:52生成，独立核验16:52:27完成、passed=true，14项检查全部通过。
2026-12-03只读取回发布/统计/成本/存储/验收原文，再计算全部79个发布成员SHA，全部一致；
release SHA256为894f1631eb93f701d7f621c0ab0c593d93e8ad3e36f07c6918fc429bd596e7f1。
420合格成员、核心正常604800秒（168小时），短正常对照1513秒另计；非连续七天、不乘三站。
W10/W30/W60分别1,866,786 / 1,841,586 / 361,614窗口，三尺度各13项独立QC全部通过；
M0/M1精确投影通过，M2原39项白名单不变，来源分区285/68/67，无Oracle列或跨区来源。
test六类各3个独立阳性；W60仍保留短事件no_sample_endpoint，不改标签凑覆盖。
79个发布成员哈希、1680份PCAP原件审计引用、主站字段、758个保护验收文件及6 NASA文件核验通过。
导出及核验进程均已结束。正式路径/home/zy/pvcomm-data/datasets/pvcomm_v2.0，test继续封存、未训练。
生产含失败目录逻辑26.268GB；导出发布清单前逻辑2.498GB、硬链接去重分配1.482GB，另有源码/计划/环境开销。
详见docs/reports/2026-12-03-v20-final-delivery.md及v20-final-delivery-20261203.json。
本轮收尾仅文档/统计，未重跑仿真或改特征；既有585 passed/79 deselected及后端CI结果保持历史记录，
前端既有ESLint失败仍未修复。交付文档执行git diff --check及统计/哈希断言，结果见本轮提交。

## 2026-12-02 14:57：W10正式导出及独立QC通过，W30开始

处理冻结0a62646、PID1253861/start16718866保持不变。W10完成1,866,786窗口、末端阳性2,262；
全量窗口的因果、标签及来源检查通过，固定4,256样本独立数值复算通过，5,706,380个P0 APDU重组可用时间核验通过。
M0/M1为13/22列逐批精确投影核对，M2为39列；未增加特征或改变标签。finalizer-s5.log记录W10 complete 3724.129s。
W30正在构建，W60及最终release尚未完成，不把单尺度通过称为正式交付。

14:54左右WSL直连SSH观测中断；Windows原生路径能够握手，WSL原SSH客户端经本机固定目标TCP转发后恢复。
原主机密钥校验及私钥权限均保留，未复制密钥、关闭安全校验、改服务器网络或重启导出。
只读最终核验1308121仍等待release，远程5秒资源监测未受观测SSH中断影响。

## 2026-12-02 14:03：末段纠错及全420成员QC完成，正式导出进行中

run_6638130f77f648dcb7f7637b3f67fbcf于13:55:16通过全部单次QC，真实有效1800秒，
16,228完整APDU/100%解析，四路PCAP drop0、drain_complete1，业务违约/invalid/uncertain为0，资源清理成功。
末次三站物理采样仍在23:59:59.xxx UTC；原输入仅run_id改变，原两次准备阶段失败证据及原419成员保留。
queue-s4完成420/420，核心正常604800秒及短对照1513秒分开统计，总完整APDU5,706,380。
全420主站1001/1005/1006/1008字段审计通过，保护的758半小时验收文件和6 NASA文件SHA不变。

processing-s5冻结0a62646且clean，处理PID1253861/start16718866，finalizer-s5.log持久记录；
实际导出在13:55生产完成后开始，W10仍构建中，无release，尚未宣称正式交付。
资源监测13:58:26才启动，采样峰为下界，不能虚报全程资源；旧等待器安全退役且未重复导出。
实际最新本地585 passed/79 deselected/34.80s；f224 push/PR五后端相关CI全部success，前端既有ESLint失败保留。

## 2026-12-02 13:24：末段真实纠错补跑已启动

ae38805395e4f210802d6436d4bf951025cbf3ca及ab85064fe5b0b3bc09c2a1643e2e8394472283bb已推送核验。
服务器source-s4冻结ab85064且clean；21专项passed/1.29s，真实NASA边界1801.999999秒可采样，1802秒仍拒绝，
source-s2/原NASA字节/queue-s2/原419合格成员及两次失败不变。原源码/队列进程退出及资源门禁已核验。
首次恢复预检因先前web只读差异拒绝，未创建补跑；新增该已验收文件精确哈希例外后通过，其他科学源码不变。

queue-s4已冻结419复用成员与1纠错成员；纠错最多两次新ID，不改原attempt预算、不增加独立样本。
协调器PID1245260/start16677324、独立SID1245260；导出等待器PID1245263/start16677324、独立SID1245263。
Worker1245274/start16677354，真实1倍速1802秒，run_6638130f77f648dcb7f7637b3f67fbcf，
输出/home/zy/pvcomm-data/runs/v20_production/s4/item_419。13:27记录仍running、三站物理/通信输出增长。
当前419合格/1运行、无纠错失败、核心167.5小时；尚未完成补跑或生成release。

ab85064实际CI push46816782329及PR46816789467均已完成，后端Windows/Linux、物理、Arrow、因果5项success，
前端仍是既有ESLint失败，未越界修改UI。单文件mypy调用因未同时指定src而误按已安装无py.typed包分析失败，
按实际项目入口完整mypy238文件通过，不屏蔽检查。

为最终成本核算补独立纠错cohort，原12路统计不包含中间人工恢复等待；同时读取原队列及纠错资源/存储，
保留原失败开销，防止仅统计新s4小目录。相关16专项通过；只调整后处理统计，不修改正在运行的冻结源码。

## 2026-12-02：V2.0末段气象边界纠错准备

服务器实际419/420合格、主正常603000秒（167.5小时），短对照1513秒另列；
原协调器及导出器均退出，原queue-s2以completed_with_failures终止，未发布。
item_419原两次attempt均在prepare_weather的duration+120预检失败，各不足0.18秒，真实通信未启动。
失败及原清单不覆盖，独立queue-s4/source-s4将只纠错补跑这一成员，原419成员保持原冻结源码及证据。

修复实际左闭右开物理区间检查及RTU协议收尾阶段越界采样，NASA文件/哈希、云场、物理方程、
场景/种子/角色/标签/特征契约不变。恢复清单逐成员冻结源码版本，保留原失败哈希和新增纠错ID；
科研运行时只允许runtime.py生命周期修复，导出核验混合版本及成员身份，不泛化接受任意源码。
首次服务器恢复预检正确拒绝了相对1f71已有的web/runs.py读取修复差异，尚未创建补跑或启动仿真；
将该先前已验收b8d40bf文件的精确SHA256列入非仿真例外，其余src逐文件一致，不放宽科学来源检查。

实际回归579 passed/79 deselected/40.82s；边界/纠错专项已纳入。Ruff359文件、mypy238文件及schema检查通过。
尚未启动纠错真实运行或生成正式release；下一步提交冻结、服务器边界核验、1802秒真实补跑及最终导出。

最终复核：f02460b5278fbce00d8e3672477e92a9e72aab5a已推送并核对远程；实际push46594736285及PR46594745320均完成，
Windows/Ubuntu Python、Physical models、Arrow contracts、Causal dataset共5项全部成功，Frontend/browser因既有ESLint失败。
15:00服务器仍44完成/12运行/364待执行、失败0，协调器54445和后处理等待器71988身份存活、各自独立SID，
仿真1f71/处理9fd两源码均clean，最终release不存在。此后仅记录CI的文档提交不改变生产冻结或重启任务。

## 2026-12-01 14:58：独立后处理冻结上线与持久生产检查点

代码/报告9fd925c6594a0e80751b5191601e8f9ab82f65db已推送并ls-remote核验。
服务器处理clone processing-s3保持clean，57份科学/协议/标签/特征/QC Python与仿真1f71逐字节一致，
专项16 passed/2.06s，原计划verify通过；仿真source-s2没有修改。
旧导出等待器PID54446在核验身份及尚未导出后SIGTERM退出，新独立等待器PID71988/start8591393，
协调器PID54445未变，独立SID核验成功。记录processing-s3-freeze.json、finalizer-s3-launch.json及finalizer-s3.log。

14:58服务器44完成/12运行/364排队、失败0，主正常4h+短对照1513s，完成APDU212507、尝试留存1097203030B。
可用磁盘266.44GB、内存54.79GB、动态准入允许。checkpoint-1459.zip（实际采集14:58）741749B/26成员已取回
outputs/v20-production并testzip完整性通过；包含门禁、计划、资源、清理/保护及进程身份，不包含原始PCAP。
轻量快照提交docs/reports/v20-production-checkpoint-20261201.json。完整生产仍在继续，尚未发布。

9fd CI push46594181472/PR46594193222实际物理/Arrow/因果3项通过，两平台Python因本次新增文档代码块格式失败，
已用Ruff修正文档，完整dev.py lint通过355文件、完整typecheck通过235文件；原前端33错误/31警告仍记录不越界修复。
下次文档提交不替换任一冻结源码，不重复启动仿真，不重跑已验收数据。

## 2026-12-01 14:49：V2.0六类及8路验收通过，12路真实生产进行中

仿真实际冻结1f71fe3e5b516f9ad34dbc1a44d40132608da580，服务器source-s2保持clean，协调器PID54445/start_ticks8289171。
六类真实故障及六个正常对照全部QC通过（6阳性、6阴性），27,898完整APDU解析100%，48份抓包drop0、SHA通过。
原Observations/sample_windows及独立P0检查实际验证12运行×3尺度36项，M0/M1/M2为13/22/39列；
W10/W30/W60每模式8754/8034/1398行、末端阳性188/188/36；A02七事件中W60六个无网格终点，保留真实状态。

8个真实1802秒正式成员14:47:24全部通过且namespace独立，130,747 APDU解析100%、32抓包drop0，新增正常有效4小时。
协调器自动升12路，14:49快照20完成/12运行/388待执行，主正常4/168h、短对照1513秒另计，当前队列失败0。
最初3824748的12包装进程缺PVCOMM_ALLOW_LAB在任何仿真前被拒绝，旧队列/日志保留；与真实运行失败分列。
修复启动前授权检查及mkdir输出所有权，不改科学配置，旧新tasks相同。

8路wall span1886.69s、吞吐7.63联合小时/墙钟小时，588528220B；8路377样本CPU全主机均值5.82%、峰值87.80%，
MemAvailable最少55.91GB；12路最初21样本CPU均值60.07%、可用内存最少53.79GB，尚无12路完整批次吞吐。
14:49空闲磁盘约266.98GB，动态剩余双尝试+临时+安全预算113.84GB，资源准入允许。
完整事实、失败、旧数据退役及边界见docs/reports/2026-12-01-v20-production-status.md，安全续跑见docs/v20-production-operations.md。
本轮新V2证据与轻量验收原件均保留，V1原件按用户授权清理，36份相关历史报告及旧数据指南补退役说明。

仅补多层run发现及已有轻量能力以恢复工作台读取，实际health/index/snapshot/cloud/components接口200；组件samples为空，不冒称电气真值。
正式导出补干净处理源码校验、正式数据字典、缺测、8/12路实际成本/资源及硬链接感知存储统计，原特征/标签算法不变。
新增硬链接分配/阶段成本回归，相关14 passed/2.41s，Ruff全src/scripts/tests通过，mypy116文件通过。
处理源将独立冻结部署，禁止修改活跃仿真源；最终168h及全量独立QC尚未完成，不写release，不称数据集已交付。

随后全量普通回归发现退役目录残留重复run名导致默认运行列表409（1 failed/564 passed），
最小修复跳过retirement或抓包全部已删除的运行、裁剪依赖目录、保持嵌套trial仅显式include_trials可见。
补两项回归后实际567 passed/79 deselected/38.77s，相关19 passed/2.61s，generate_schemas.py --check通过。
曾误用不存在的check_schemas.py，实际未执行；已改用上述真实入口。默认Git代理7890失联，单命令改用既有7897后fetch成功，
未修改全局代理。14:54真实快照32完成/12运行/376排队、活跃队列0失败，新增12项故障均真实阳性并全部QC通过。

仿真1f71实际CI：push46587788099、PR46587797108中5个后端/物理/Arrow/因果检查成功；Frontend/browser因原33个ESLint错误失败。
按用户授权不以该前端错误阻塞后端生产。新处理提交及部署/推送结果随后追加，不套用此前CI。

## 2026-12-01：V2.0正式生产准备及历史原件退役（进行中）

最新用户附件明确授权轻量化V2.0正式生产及旧版原件清理，取代此前不得删旧数据/不得生产168h的历史限制。
基准b9d588a、初始工作区clean，fetch核对同分支。服务器实测24逻辑CPU、MemAvailable约61.17GB、磁盘空闲240.84GB，
无生产/解析Worker，宿主netns为空；原只读服务PID11631已核验归属并正常SIGTERM关闭，未影响其他项目。

主服务器精确清单10401项、575份旧运行：删除raw/parsed/observed/动态truth JSONL和旧数据集Parquet，逻辑26,634,206,180B，
实际磁盘释放26,708,316,160B，空闲267,523,260,416B。配置、manifest、原QC/标签、代码、日期来源/划分、报告/曲线及天气全部保留，
原件侧retirement.json及旧数据集RETIRED.md明确不再可读取/独立复算。完整保护轻量验收目录758文件和NASA缓存6文件，删除前后SHA无变化。
清单与账本在/home/zy/pvcomm-data/plans/v20_production/preflight。系统Python3.10缺file_digest的盘点失败未删除任何数据，改用已部署3.11后执行；原失败留痕。

WSL按5539精确目标/248旧运行清理，逻辑4,367,059,803B、ext4实际释放4,406,120,448B；源码/venv/来源保留，未启动WSL生产。
Windows按692精确目标/30旧运行用原生PowerShell Remove-Item -LiteralPath清理，先验证全部绝对路径位于E:/project/pv/outputs且不在保护目录，
逻辑1,464,329,519B、卷可用空间增加1,466,175,488B；不声称WSL稀疏虚拟盘同步回收了相同宿主空间。
outputs/v10-workbench含运行时前端/分析/截图等混合保留；两端新轻量/科研统计和曲线均保留。旧科研报告结论保留，
与退役范围相关的原始PCAP/物理数据现已不可直接复算，不能继续引用旧“原件完整保留”为当前状态。

已实现420任务冻结生成器、分阶段持久协调器及正式V2导出器，复用原run_batch串行/SQLite/隔离/锁/有限重试，
只给execute_job增加可选预冻结run_id（默认旧行为不变）。先六类及同条件对照→8路→通过后12路；
正常336片配置有效168h，预期阳性72、退化阴性6、短正常对照6；实际标签决定覆盖。测试日期06-21/22/30在服务器/WSL/Windows旧运行均未使用。
静态物理/二维云场结构不改，旧条带叠加关闭；云参数规则、来源角色和实际run_id在运行前冻结。细节见2026-12-01-v20-production计划。

实际普通回归559 passed/79 deselected/41.46s；追加冻结run_id贯通到runner边界的合成测试后专项5 passed/1.81s；相关29项旧协调/新计划测试通过。
Ruff check/format350文件、mypy src+四新脚本+两测试118文件、schema检查通过。初次指定不存在test_batch_queue路径未执行测试，已改为实际入口；
静态类型及旧目录中power_config.json为目录的只读盘点问题已修正。真实六类/8路/12路尚未验收，当前不得称正式数据集完成或提前写release。

## 2026-12-01：轻量化V2.0真实1800秒验收通过

执行前fetch核对实际本地/远程基准6fb4a88。按用户批准实现显式station_spatial_pv：固定3×3场站占地中点采样、原SolarModel/pvlib聚合DC/AC、原云场/温度/爬坡/调控/pandapower/IEC104；组件模式保留。模型source识别统一更新物理、业务、六类既有故障和独立标签QC，不修改正式特征/标签契约。轻量模式不记录组件时序/云栅格，静态重构元数据单独留存；只读接口及两处说明明确没有真实组件电气记录，未扩展UI。

运行源码冻结0be193c852b20f265c4b22421e895fbb20f10248 clean，初版验收脚本冻结6e8c8d1cd34d544e05c1f21b6852395793dfcc9a。服务器独立根/home/zy/pvcomm-web/v2-lite-30m-20261201，run=trial_v2_lite_30m_01。2026-12-01上海12:26启动，真实1×1800秒完成，外层1805.683秒；四路PCAP完整APDU18868/18868，drop0，协议/电力/正常业务QC/正式标签及独立标签QC全部passed，3 valid、0 uncertain/invalid、0违约。每站1809物理记录、0组件时序文件，原V1/组件/新运行22/25/23份审计输入SHA全部不变；结束后本次worker、原user/mount/net引用和临时trial目录均0、宿主netns为空。

固定原云种子20261135/8m/s/25°、NASA背景、三站位置与30/100/300kW及600秒10kW/900秒恢复；同场景秒全程比较通过1% MAE/3% P95/2%能量门槛。实际AC归一化MAE 0.06787/0.07652/0.08776%，P95 0.35462/0.35471/0.40361%，能量偏差+0.09879/+0.12514/+0.13532%。周期报告900/360/180、主动3/67/159与组件版一致，ASDU/COT分布一致，APDU只因S帧多6条。PV01主动仍全邻近调控，不夸大为独立云影触发证据。

原比较因天气相对/绝对目录字符串不同退出1，原log和finalizer失败结果保留；六份留存气象文件SHA完全相同，修正为内容核验后允许路径别名，其他参数仍严格相同，新增不同天气字节/物理参数拒绝测试。外置compare_lite_trial_recheck.py SHA256=8acc33a220d193b7575d99a8113c6202f6e0827756acf1403a762d38f3bd4ac0，analysis/comparison-recheck独立复核退出0，没有重跑物理或放宽阈值。旧兼容预检item/element元数据失败同样保留。仅指定脚本mypy首次import-untyped，纳入实际src解析后通过，未加忽略项。

W10/W30/W60正式原函数兼容导出每模式5367/5307/1044行，原13/22/39列与Arrow元数据往返通过；每窗口future检查0，独立首中末/调控边界45/45/36样本及全部18868 APDU重组时间核验通过。无Oracle填充、无伪造划分、不注册V1.0，不训练。完整单运行82.47982MB，比组件版213.542092MB下降61.375%，时长归一化比真实V1参照高12.292%；168h线性27.713GB，外置特征/临时缓存/失败/安全余量另计。运行RSS峰948.285MB未降低，CPU单核均值5.632%；成功后处理110.713秒。未测新版并发/全程临时磁盘峰值，不沿用12路吞吐假设。

实际测试：服务器科学/Arrow预检8 passed；Windows全普通552 passed/79 deselected（36.16s），比较新增后专项3 passed（0.38s）；Ruff check/format342文件、mypy src+四验收脚本+专项测试117文件、schema --check、diff --check通过。前端改动文件ESLint0 errors/24既有warnings，26 Vitest、vue-tsc/Vite build通过，既有大包警告保留。未新增异常运行、未覆盖旧证据、未启动168小时生产。报告及精简统计在docs/reports/2026-12-01-v2-lite-*，本地outputs/v2-lite-30m-20261201/plots四套PNG/SVG已逐幅查看，并同步服务器plots。

建议采用轻量化V2.0生产路线，完整生产仍由用户审查后决定。仓库https://github.com/lxxkimwoaini/pvcomm-sim，所有者lxxkimwoaini、PUBLIC、默认main；当前交付目标feat/v04-scenarios。本次提交、实际推送及CI以随后交付记录为准，不套用此前CI；已知原前端浏览器脚本ESLint失败未在本轮越界修复。

实际交付代码/结果提交be41db974422c1bfa78c6a39dd8e56a7b40371d5已push，远端SHA一致。该提交push CI46580328028、PR CI46580335283均completed/failure：Ubuntu/Windows Python、Physical models、Arrow contracts、Causal dataset五项success，Frontend and browser在ESLint失败（原verify-cloud-replay.mjs/verify-dual-scale.mjs的33 errors、31 warnings），后续CI前端build/browser未执行。已下载本次失败日志核验，不宣称整体CI绿色，不越界修复UI脚本。文档补记提交的最终SHA和其新CI快照记录于outputs/v2-lite-30m-20261201/delivery.json及服务器同名文件，源码运行冻结仍为0be193c clean。

## 2026-12-01：新版三站仿真科研适用性审计完成

本轮停止UI/物理模型扩展，审计trial_correlated_cloud_20261130_02和既有开发N03；独立服务器真实1×正常/A02/A04/A06各1800秒。运行源码冻结bf2cdecb4615adccd9c2557d35b24f3f04c16806；证据根/home/zy/pvcomm-web/v2-science-audit-20261201，四份run均completed、cleanup_errors=[]，独立背景去run_id后完全一致。没有修改V1.0、封存test、气象/组件模型或正式M0/M1/M2契约，没有训练或启动168小时重建。

四份run/parse/机制或正常业务QC退出0，完整APDU分别18803/18839/18809/19002，共75453/75453，16路捕获drop0，日志对应P99最大3.846147ms；四份组件复算均passed，最大误差5.030642569181509e-12。A02实际反向基线/作用/恢复中位时延11.2815/1011.4835/11.316ms但无业务违约；A04实际抑制10.040937s、A06反馈保持30.031536s，仅两者PV01主标签true。原/新正常及三个故障共2682个独立诊断采样窗口复用原13/22/39列函数，不把诊断采样当正式数据导出。

真实失败保留：首轮非交互PATH缺已有TShark，四次预检退出1、未创建运行目录；logs/及driver-results.json保留。补已有工具PATH后在logs-attempt2/实跑。三处机制QC的旧记录源过滤已兼容组件记录。首次四份标签QC均因command_deadlines_and_evidence失败，标签生成/独立核验也只识别旧聚合模型source；修复冻结087e222c99c1e3b41776141e0a3421ac5f2f6a76，没有改期限/误差/标签定义，旧目录不覆盖。analysis/<成员>/label-recheck外置派生全部通过，12 valid、0 uncertain/invalid；前三成员标签JSONL SHA完全不变，A06补有旁证的执行恢复，主标签/状态均不变。原始输入SHA复核全部不变。最终本次真实lab_worker残留0、宿主命名namespace为空；独立user/mount/net证据保留。

结论：不建议立即全量重建V2.0。新版具空间响应、失配和调控背景，但原正常主动报告仅3/67/159次，对照旧120秒N03为14/21/23次，时长/业务/布局不同，非严格因果比较；PV01三个主动事件都落在命令后30秒内。原新版213542092B/30min，168h线性约71.75GB；新共同正常约71.59GB，故障同类型约75.04～77.24GB，额外临时空间/安全余量另计，约为旧146.5MB/h预算2.92倍。四路只为本次有限试验，未测8/12/16路吞吐。资源范围、部分进程树覆盖及循环论证风险详见报告。

交付：[科研适用性报告](reports/2026-12-01-v2-scientific-validity.md)、[机读汇总](reports/2026-12-01-v2-science-summary.json)、两份汇总CSV。outputs/v2-science-audit-20261201/analysis为6成员字段/时序/特征诊断，plots含3套PNG/SVG，已实际逐幅核看。原始PCAP/完整运行/失败仍在服务器，不提交Git。新增审计、绘图、配置生成及外置标签复核脚本，未改工作台。

实际检查：配置均经Pydantic/CLI校验；初始相关QC70 passed；标签兼容及反例52 passed/7.32s；最终Windows普通命令“.venv/Scripts/python.exe -m pytest -m 'not lab and not power and not data' -q”544 passed、77 deselected/30.04s（退出0），选择排除的特权/科学/Arrow pytest不能冒称通过，真实服务器run/parse/QC/组件/Arrow往返结果单独列出。Ruff check/format通过，mypy src+本轮脚本/测试116文件通过；git diff --check通过。没有改前端，未重复前端验收。开发中审计非物理快照KeyError、浮点精确字符串断言、缺可选matplotlib静态导入及格式/类型问题均已修正，未放宽科研门槛。

远程仓库实际核验https://github.com/lxxkimwoaini/pvcomm-sim，所有者lxxkimwoaini、PUBLIC、默认main；目标feat/v04-scenarios。源码/标签冻结提交见上，最终报告提交、实际推送及CI单独在本地outputs/v2-science-audit-20261201/delivery.json和交付回复核验，不套用旧CI。

交付提交8b624c966fe196795f5408e53b0c71cb1c79165e已实际推送且ls-remote一致。该SHA的CI46571261671/46571270469：Python Ubuntu、Physical models、Arrow contracts、Causal dataset已实际success；Frontend and browser在web-test的ESLint阶段失败（verify-cloud-replay.mjs/verify-dual-scale.mjs共33 errors，另31 warnings），后续前端build/browser被跳过，不能报告CI整体通过。本轮相对4d05a6d没有frontend、.github或scripts/dev.py改动；不为本轮科研审计修改已有可视化或禁用检查。Windows job及最终文档交付SHA的CI状态以delivery.json实际查询为准。


## 2026-11-30：OpenLayers双图交互与GPU渲染（实际验收通过）

按最新用户授权引入OpenLayers 10.11.0，保留左右布局。两独立局部米制Map/View，鼠标锚点连续缩放/动画、惯性平移、双击站点定位、单击切换并适配右图、独立复位及动态ScaleLine。原冻结高斯结点RGBA32F纹理初始化一次，GPU按同一B样条/归一化/透射率和传播公式采样；组件静态实例化缓冲、仅物理采样变更更新标量。普通对象rAF时钟与约10 Hz Vue数值解耦；复用Intl及有界时间标签缓存。仅前端，未改气象/光伏模型、数据/协议/API，没有新仿真。

先实际采CPU profile：CPU原型当次9.57 FPS、未通过18 FPS断言；六秒profile中visibleFieldGrid自耗约1.834秒，保留失败。改为GPU后最终不录屏1/5/10倍率分别54.70/53.32/53.05 FPS，P95帧间隔33.3 ms，长任务0/1/1（75/70 ms）；两图CPU提交P95约0.2 ms。环境为1800×1500/DPR1 Chromium SwiftShader软件后端，不能声称真GPU已测或稳定60 FPS；GPU timer扩展不可用。最终66.4秒录屏同版分别48.04/47.21/46.70 FPS、P9533.4 ms，已解码核看20/40/60秒。

640个五时刻两图GPU像素对原公式最大8位通道误差0；PV03组件MPP/组串DC/逆变器AC及查询值与原记录一致。锚点测试初次忽略边框和小数CSS比例失败，改用OL实际事件坐标后原误差门槛通过。三倍率持续缩放/拖拽/三站切换/悬停：无buffering，地图/Canvas/页面与ECharts实例不变，保持双图中心和分辨率，高度/滚动差0，pageErrors=[]，无在线底图请求。31次实际API请求均为有限窗口/快照，不逐帧加载。

最终JS堆67.35→55.33 MiB、GC后40.98 MiB；两图显式纹理/缓冲/绘制缓冲有效负载4.593 MiB、2上下文，每图纹理上传一直2次、几何初始化3次后不增长。驱动/合成器/进程总显存不可测，不冒充GPU总量。实际前端同步至ns-frontend，保留App/NsScrollbar和Dataset方法。证据、启动、文件与边界见[完整报告](reports/2026-11-30-openlayers-performance.md)。

本轮实际：两目录各26个Vitest passed；vue-tsc/Vite build退出0；改动ESLint0错误20模板格式warning，Vite保留大包提示；真实工作台E2E4 passed/7.6s，12项宽窄屏/四页布局及NS滚轮/拖块通过。git diff --check通过（既有CRLF规范化提示保留），未运行后端/仿真（未改实现），未提交/推送。

交付前19:27（上海）独立复查：前端/关键模块HTTP 200、仓库与运行时五个核心地图文件SHA一致，但组件API500，Vite代理到8000端口ECONNREFUSED。既有workbench.ps1 start实际退出1：远端SSH端口拒绝连接；独立TCP探测失败。当前在线数据读取受远端入口阻塞，未伪报恢复。上述已完成测试及66.4秒录屏文件保留，可离线查看；远端恢复后复用原启动器，不替换数据或重跑仿真。

## 2026-11-30：双尺度组件物理及低频云团修正（最终验收通过）

最终：新`trial_correlated_cloud_20261130_02`真实1800秒1×运行completed、cleanup_errors=[]；parse及协议/电力QC退出0，组件完整性passed。每站1809条组件记录，末时刻1800.012/1800.032/1800.097秒，最大间隔1.020秒；所有组件场采样、辐照度及DC/AC汇总最大绝对误差5.030642569181509e-12，最大站内组件透射率差0.161728。197份保护文件、110份冻结试验源码及80份新运行产物逐份重算SHA全部不变。默认正式列表仍451，显式含试验453；正式统计168小时、划分310/72/69保持不变。源审计首次误假设RunList有total字段，改用实际runs长度后通过，未修改API或数据。

新浏览器`node scripts/verify-dual-scale.mjs`实际通过5时刻60/260/690/1530/1790秒、三站点击切换、720块组件模式、M2/Oracle切换、曲线拖动及快速乱序拖动。逐组件透射率与Python/TS同场公式11位小数一致；实际区域画布颜色探针五时刻最大8位通道误差均1。连续播放336帧/27.35 fps、p95帧间隔58.5 ms；Canvas/局部图/面板/ECharts实例相同，滚动及面板高度差均0，8个API请求、pageErrors=[]；390px无横向溢出。生成五幅完整截图、五幅区域图、移动端图及17.6秒真实连续视频，另解码查看视频3/9/16秒画面；已人工查看主云团边界和平移，无密集交叉纹理。证据均位于`outputs/v10-workbench/correlated-cloud-evidence`，不覆盖旧v1证据。

第一次新浏览器入口500实际为Vite代理ECONNREFUSED（本机SSH转发断开），服务器只读后端11631及真实试验均正常；用既有`workbench.ps1 start`恢复转发后原验收脚本通过，未放宽断言/重跑试验。可访问页面`http://127.0.0.1:5173/?run=b8e652885b99757f&cloud=1&at_s=262`，对应PV01约260秒；启动命令和修改文件见`docs/cloud-replay.md`。

真实电气原件：PV01约259秒GHI368.65 W/m²、可用/实际9.691 kW；PV02约689秒GHI312.43、可用27.230 kW、实际10 kW（600～900秒协议目标为10 kW，不能把限发全部归于云影）；PV03约1529秒GHI241.70、可用/实际62.403 kW，1790秒恢复约242.549 kW。区域色值采用精确当前模型秒，组件和M2数值保持实际采样/到达时间，不插值伪造遥测。主高斯场权重协方差诊断的1/e轴向集合相关长度约1.90 km，符合公里尺度；这不是实测天气相关长度。下面保留实施过程中的真实中间状态。

最新用户要求优先于此前“仅展示、不新增模型”的历史范围，本轮只做独立三站30分钟双尺度试验与回放。先前`trial_dual_scale_20261130_01`使用多正弦光学厚度场，真实1×协议/电力QC通过；每站1809组件记录，最大复算误差5.1159e-13，8份保护文件及109源文件不变。其浏览器24.05 fps、DOM/图表及滚动稳定，但区域云场出现高频干涉纹，不满足用户最新视觉验收。旧源码、试验和截图/视频全部保留，不能充作新模型通过证据。

新增显式`frozen_correlated_optical_depth_v2`：非周期冻结高斯结点经三次B样条相关插值，主尺度1600 m、次级350 m/8%，阈值0.15、边宽1.0、光学厚度上限2.8。晴空与强阴影连续映射，同一`weather.field_transmittance`参与实际组件计算；前端相同公式及25 m冻结全足迹栅格仅裁剪平移。种子20261135按三站先后遮挡及2～5主要阴影区的几何条件选择，不按模型检测性能挑选。100 m诊断网格五时刻主区3/5/4/4/3（T<0.45、四邻接面积≥0.4 km²），晴空T>0.95为63.8%～79.5%，小于500 m的Hann窗谱能量0.0317%～0.0810%；这些为模型诊断，非真实气象观测或运行QC。

新配置`configs/trials/correlated-cloud-30m.json`，run=`trial_correlated_cloud_20261130_02`。2026-11-30 09:01:55 UTC（17:01:55上海）实际启动1800秒1×，runner11082、finalizer11083。源码单独冻结在`/home/zy/pvcomm-web/correlated-cloud-trial-20261130`，输出进入已有独立试验runs根的新目录；197份正式/旧试验保护文件和110份新源码SHA冻结。17:18仍running、无failures/cleanup_errors，尚未完成时不记QC通过，不提供虚构30分钟结果。正式V1.0、旧运行及生产源码不修改，未训练或扩展异常类型。

只读Web增量部署仅更新独立`/home/zy/pvcomm-web/v10`的weather.py/spatial.py，备份`/home/zy/pvcomm-web/backups/correlated-web-20261130T091130Z`，PID11631；197保护文件、110试验源文件及2个Dataset专用app/runs文件SHA均不变。运行时ns-frontend仅同步云场公式、类型及验收脚本，保留App/style/NsScrollbar和Dataset方法；类型从live OpenAPI生成。GZipMiddleware使用现有依赖，minimum_size1024/compresslevel3，缓解大JSON冷加载；此前普通E2E一次3通过/1次配对加载超时的失败保留，gzip后复测4 passed/8.3s。滚动验收12项、NS滑块拖动/滚轮通过。

实际本轮检查：云场/组件/只读接口相关29 passed/4.32s，旧电力/多站/Parquet相关35 passed/2.91s；修正测试依赖后新云场4 passed/1.53s。最初Ruff发现测试import顺序、mypy发现scipy无stub；已用四邻接遍历移除scipy依赖，将科学检查按power标记并使用可选numpy，未改测试门槛。最终Ruff check通过，mypy114源文件通过，schema --check通过。仓库与实际ns运行时各20前端tests通过，vue-tsc/build退出0，types:check/Prettier通过。ESLint零错误31条Vue模板格式warning，Vite仍有既有大包warning。新模型真实运行完成及新浏览器五截图/视频/帧率结果待追加，旧v1证据不替代。

## 2026-11-30：动态云影与三站点响应回放

仅增强已有结果展示：新增SVG云影/等米坐标、三站M2遥测卡片及tooltip、辐照度/实际/可用功率三行ECharts；接入共用游标、播放暂停、1/5/10倍浏览、时间轴和曲线点击跳转。场景秒来自manifest时钟，避免将启动日志偏移误当场景起点。复用weather.py原方向/横风光学厚度/半宽公式投影，电气记录不由前端公式生成。页面默认折叠的Oracle诊断明确NASA POWER小时背景、模型扰动及实际仿真输出，M2缺测不补真值。

后端新cloud_replay.py及app/runs独立GET诊断接口，OpenAPI和TS类型按既有脚本生成；前端新增CloudReplayPanel.vue/cloudGeometry.ts及RunWorkbench/client接入，同时同步至当前outputs/v10-workbench/ns-frontend，保留ns-ui 0.29.1外壳和NsScrollbar。README、API、数据字典和docs/cloud-replay.md记录启动/参数/来源。未新增依赖、模拟任务、数据库，不修改协议/标签/特征或正式数据集。示例为开发来源N03 run_25f6c678d358408ea8ab467b48887bc9，run_key=d7e1c9351466020f，2024-06-23小时背景；未用封存test。

后端实际：`uv run pytest tests/unit/test_cloud_replay.py tests/contract/test_run_observations.py tests/contract/test_schemas_api.py tests/unit/test_web_reduction.py -q`为17 passed/2.54s；Ruff check/format通过；`uv run mypy src tests/unit/test_cloud_replay.py`108源文件通过；`uv run python scripts/generate_schemas.py --check`通过。新增合成fixture回归覆盖游标未来截断、白名单/零与缺测/过期、不完整运行、极值/缺口降采样、路径越界和跨运行缓存隔离。

前端仓库及当前运行时`pnpm run build`退出0、Vitest各4文件10 tests通过；最终运行时vue-tsc及仓库types:check/Prettier通过。ESLint改动文件零错误16条Vue模板缩进/换行warning；Vite保留大包提示，未引入分包重构。实际真实服务E2E `node node_modules/@playwright/test/cli.js test --config playwright.remote.config.ts`4 passed/13.2s，451运行、数据集和配对入口保持可用。`node scripts/verify-scroll-layout.mjs`12项宽窄屏/四页检查、NsScrollbar滚轮及滑块拖动通过。

真实云影浏览器脚本`node scripts/verify-cloud-replay.mjs`通过：20/45/54/63/90秒云影移动、坐标(0,0)/(100,0)/(200,0)、三站辐照依次低谷、功率恢复、同一游标、播放暂停、拖动、曲线点击跳转、Oracle切换及390px无根页面横溢出，pageerror为空。终端原件显示PV01在45秒GHI302.019/P8.012kW、PV02在54秒GHI302.249/P26.409kW、PV03在63秒GHI304.222/P78.314kW，90秒均恢复。截图及JSON保存在outputs/v10-workbench/cloud-evidence。首次浏览器脚本等待游标及点击隐藏radio的定位问题已修正为等待准确游标/点击可见标签，不放宽断言。

服务器只更新独立`/home/zy/pvcomm-web/v10`，保留远端dataset专用接口和索引，未覆盖生产冻结源码。首次备份`/home/zy/pvcomm-web/backups/cloud-20261130T060843Z`；最终模块缓存哈希隔离修复备份cloud-update-20261130T061655Z，模块SHA256=6bec3aa59d570c6f82ec7988e1fd347f87b48fb212fc42390a584aa82641585c。只读后端优雅重启PID2325722，SSH转发/前端5173可访问。启动后首次立即探测遇连接尚未就绪，随后独立只读审计成功：5时刻×3站×6字段共90项与原电气JSONL一致，release/manifest/config/电气原件8文件部署前后SHA不变；证据source-audit.json位于最终备份。未运行仿真、训练、正式数据派生或压力测试。本轮未推送/合并，工作区保留可审查修改。

## 2026-11-30：工作台铺满可用宽度并接入NsScrollbar

按用户追加截图，移除运行时 `outputs/v10-workbench/ns-frontend/src/style.css` 中main的1580px上限和居中外边距。`src/App.vue`从已安装ns-ui 0.29.1导入真实NsScrollbar，统一包裹四页main，滚动视口独立于main，隐藏原生轨道并使用6px自定义滑块；切页重建滚动容器回到顶部。保留内容内边距及顶栏/导航固定，未改后端和数据。改动仍在Git忽略的既有运行时目录。

实际验证命令均在该ns-frontend目录：`node scripts/verify-scroll-layout.mjs` 在2560×1400、1440×1000及390×844下共12项页面检查通过，根页面无横纵溢出，内容左右边缘匹配工作区且无宽度上限，NsScrollbar自定义轨道实际存在；滚轮及指针拖动滑块均通过。vue-tsc退出0，ESLint零错误（7条模板缩进warning），Prettier已格式化改动文件，Vite build退出0（保留大包提示）。`node node_modules/@playwright/test/cli.js test --config playwright.remote.config.ts` 真实数据E2E全部4 passed/11.1s；未运行模型或启动仿真。

## 2026-11-30：当前工作台仅主内容区滚动

按用户截图修复正在运行的 `outputs/v10-workbench/ns-frontend/src/style.css`：html/body/#app固定视口高度，workbench以顶栏和剩余空间两行布局；workspace限制高度，main独立纵向滚动，桌面侧栏固定。760px以下导航置顶后仍只让main滚动。启动器继续指向既有ns-frontend；本次未迁移或覆盖仓库旧frontend。该运行时目录受Git忽略，样式改动保存在本机运行目录。

实际执行 `node scripts/verify-scroll-layout.mjs`，在1440×1000和390×844下逐项验证运行、数据集、Oracle、配置四页：真实数据加载后根页面无横纵溢出、scrollTop始终0，长内容main可滚动，顶栏和导航位置不变，共8项通过。该命令目录为上述ns-frontend。`prettier --check src/style.css`、vue-tsc及Vite build退出0；构建保留既有大包提示。首次真实E2E因本地127.0.0.1:8000连接拒绝失败；以既有 `outputs/v10-workbench/workbench.ps1 start` 恢复SSH转发后，`node node_modules/@playwright/test/cli.js test --config playwright.remote.config.ts` 实际4 passed/7.3s，读取真实451次运行和数据集、标签证据及配对回放。未重启服务器已有后端、未启动仿真或模型训练。桌面截图保存在运行目录scroll-layout-desktop.png。

日期：2026-11-29（Asia/Shanghai）。当前阶段：**两端盘点合格三站172次，正常110次累计28.783333小时；服务器旧48段24小时已验收，不重跑。新6日期279项于12:48:58实际启动8路，尚待首批真实门禁后12路，不能标记并行验证完成。6月18日validation、20日正常test、27～29日异常test预先封存。旧WSL122次三站原件已无损转运服务器，19941份文件SHA全部通过。168小时及统一训练快照导出尚未完成。WSL生产保持停止，仅服务器生产。** 推荐训练快照仍pvcomm_v1.0_s2，后续新增原件不可冒称已增量入库。按[最新生产计划](plans/2026-11-29-server-week.md)执行；不训练、不重跑异常、不扩站或平台。旧规模目标取消、V1.3和历史证据保留。

## 2026-11-29：多日期正常生产清单与8→12路准入

实际读取两端全部有效、失败、归档和排队配置：WSL4281份JSON、服务器799份，errors=[]；三站eligible分别122/50次，其中正常60/50次，合计103620秒。服务器启动前无仿真进程，MemAvailable59189522432B、/home空闲269527609344B，应用5f4cf2d干净。新日期07/08/16/17/18/20日未占用，基本GHI及散射比见计划，不做复杂天气筛选。旧十站及WSL取消片段不计生产，服务器同run_id重解析副本只计一次。

新增外层server_week.py复用原run_batch和严格独立QC，单任务独立BatchConfig/namespace/锁/TMPDIR；8项实际生产全通过才12路，资源不足停止新准入，失败有限重试/降并发，四槽限制并发解析。三站实测146.5MB/h替代旧30站预算；所有剩余尝试、临时和20GiB安全空间全局检查。原应用和已完成旧批字节不改。特征/标签不变，build_v10_dataset.fixed_assignments仅增加冻结date_roles以支持新完整validation/test日期，跨角色来源拒绝。

相关配置/预算/旧并行回归实际26 passed（1.68s），Ruff检查通过，mypy src及新脚本/导出/测试109源文件通过；初次命令引用了不存在的恢复测试文件，未执行测试且未算通过，已改为实际存在入口。配置构造279项共501180有效秒通过。真实8/12路尚未验收，单元结果不替代生产。旧24小时资源诊断缺口保留，不补测、不伪报完整峰值。后续冻结SHA、PID、真实验收、推送及CI续记。

12:48:58服务器冻结应用仍5f4cf2d干净；外置生产driver SHA9358d14b7a3c0cbf55afba2d25ec9838e037e2b0ef73b685cbf28bfeede13dc0，任务清单SHA97eae662e247db2b162827af4ad0a183daa96c0823453e55060e0f0c28983afb。全局剩余允许尝试留存预算61253847593B、四槽解析8589934592B、安全21474836480B、合计91318618665B；空闲269518368768B、MemAvailable59164368896B。协调PID2086533，八Worker PID2086536/2086540/2086544/2086549/2086558/2086565/2086576/2086585。12:56仍8项真实running、无失败、无已完成；不把已启动算验收。dfe5259普通推送成功，Actions46226454350/46226450388均实际success；未合并PR。

接收旧WSL原件到`/home/zy/pvcomm-data/imports/wsl_valid_20261129_s2`，122次三站、19941文件，逐文件SHA/大小及来源manifest SHA核验通过，包含原106版数据集/划分及原生产协议。原WSL证据保留。首次因父目录缺失失败，随后转运s1被人工误判为慢校验而中断，s1是不完整接收证据，不纳入数据；未触及服务器仿真进程。s2从同一不可覆盖279579885B归档重发并核验成功。修正压缩归档校验按物理成员顺序，避免反向seek重复解压；不改变任何数据。新增转运/路径重定位及一次性完成后导出入口，不改核心模拟器、特征、标签；同一物理原件避免重复索引、不同路径同ID拒绝、新正常validation/test角色保持冻结。相关36项回归通过、mypy115源文件通过，最终提交/服务器处理入口和数据导出待后续核验。

## 2026-11-28：服务器24小时累计正常数据验收完成

真实状态completed，trial_a/trial_b各1项，worker_1～4分别12/12/11/11项，48个run_id互异、全部一次成功。两路真实验证之后，四路阶段约6小时9分32秒完成。11月28日只读核验冻结应用5f4cf2d仍clean、原清单/driver/配置SHA未变，逐文件重算4104份产物哈希且全部QC通过。无存活的本批Worker/协调PID，宿主ip netns list为空，六个TMPDIR仅空目录，未删除任何历史证据。前置服务器一小时及本地半小时不计入本批24小时。

生产产物清单3,499,530,518B，PCAP308,324,952B、Parquet112,517,532B，生产目录du实际3,515,953,152B。服务器最终报告final-acceptance-20261128T100941Z.json及SHA记录在原计划目录，原始/结构化/标签/QC均留服务器。四路CPU单核口径采样最大494.644%、RSS采样最大5,280,710,656B；资源流存在约106分钟缺口，各Worker辅助资源完整性false，不能冒称精确全程峰值或总写入。数据质量验收与资源诊断限制分别说明，详见[完整报告](reports/2026-11-28-server-parallel-normal.md)。

恢复代码6b1b73df8df17ea0e3b67351ae6e671938f3432c的Actions push45985445645、PR45985458206实际均success。当前仓库lxxkimwoaini/pvcomm-sim、PUBLIC、默认main，开发分支feat/v04-scenarios，未合并PR。此轮仅做真实完成核验及报告，无核心代码变化、不训练、不新启实验；完整Ruff check/format301文件及git diff --check实际退出0，不重复机制单元或真实验收。W10/W30/W60尚未增量纳入本批，不能将24小时原件完成冒称新版训练快照已交付；旧快照不覆盖，168小时未完成。后续代码/文档SHA、推送及CI另行核验。

## 2026-11-27：服务器独立串行Worker的两路/四路正常数据生产

18:43实际检查发现parallel-index停在17:01:58，原协调PID1759658已退出，日志保留PermissionError:/proc/1769013/io。直接读取四个Worker原summary确认各已完成4项、正执行第5项，PID仍1767815/1767819/1767823/1767827，未中断或重启。加两路试验累计18/48次有效9小时，0失败/重试。18:48直接读取独立正常/标签QC：295926/295926完整APDU，所有抓包drop0、invalid/uncertain/违约0、cleanup_errors=[]；复核1539份原始和派生产物SHA一致，留存1,326,183,111B。阶段审计production-progress-audit-20261127T104857Z.json标记partial_batch=true，未宣称整个批次完成。

最小修复新增scripts/resume_server_parallel.py，仅在新外层协调进程中替换资源采样方法，仍调用原冻结driver的verify/control(resume=True)。按原PID及/proc start_ticks重新纳入已归属PID1的存活Worker及后代；/proc stat/io权限错误或退出竞态逐字段记录，缺失IO总量为null，不伪报0，不改业务门禁。冻结应用5f4cf2d、原437ca3 driver、所有配置/任务SHA、活跃Worker均保持原字节和身份；不更新应用checkout。外置恢复脚本SHA deaaa9c5deac8297366abbeb765e6d98e9559d0416eab259306e76cb4dab048a，18:47:53启动新协调PID1818444。18:48索引及资源采样持续更新，记录四个原Worker，恢复日志无错。宿主资源流17:01:53至18:47:53存在约106分钟缺口，不能宣称全程峰值完整；原异常日志、旧索引快照和恢复记录均保留。

18:48资源准入仍通过：磁盘剩余309,320,372,224B，全局剩余尝试/解析/20GiB安全空间合计要求128,890,597,306B，MemAvailable55,303,139,328B。当前合计RSS采样约5.05GB。恢复负测试覆盖IO拒绝、stat拒绝、进程消失、已转父Worker及PID复用排除；Windows原生相关24 passed（0.68s），Ruff两文件及format通过，mypy src+恢复脚本/测试108源文件Windows/Linux目标均通过。首次局部mypy入口未包含src、模块动态替换类型及格式问题已实际修正后验证，不禁用检查。未重跑真实机制或重启任何仿真；未训练模型。恢复及后续安全续跑命令见[操作指南](server-parallel.md)。

最新实际观察16:35：trial_a/run_fffa29bbcf444da4bc3acc4b11591d59及trial_b/run_286953a040a343aebf81d0479871003c均完成，完整APDU分别16369/16369、16309/16309，四路工具drop均0，正常业务及独立标签QC通过、invalid/uncertain/违约站点均0、cleanup_errors=[]，各88份产物哈希全部核验，均仅一次尝试。全流程分别1846.647715516s/1846.277424106s，留存73,541,474B/71,818,225B。私有user/mount/net均互异且不同于宿主，宿主ip netns list为空。两次独立初始化累计有效1小时，不含前置服务器小时。

16:31:51四路全局预算实际通过：剩余尝试留存95,550,312,154B，四路解析余量45,100,339,856B，安全21,474,836,480B，总要求162,125,488,490B；当时空闲310,863,347,712B、MemAvailable60,488,855,552B。worker_1～4的PID为1767815/1767819/1767823/1767827，分别12/12/11/11项，各自并发1。16:35四路均running、尚无完成项，namespace隔离检查通过，资源准入继续通过；未把已启动任务算完成。应用仍5f4cf2d干净冻结，未pull或更新活动脚本/配置。

资源证据如实保留：两路Worker的BatchResources线程启动期遇到短命子进程/proc/<pid>/io PermissionError，各只保留2个样本，不能据此宣称完整Worker峰值。宿主协调器持续采样且覆盖两路运行，实际筛选368点、最大间隔5.03094777s，协调器及全部后代合计单核CPU峰值下界297.1686%、RSS峰值下界1,968,861,184B，活跃进程写入计数峰值1,342,509,056B不等同整阶段总写入。原报告不覆盖，补充two-worker-acceptance-s2.json明确data_qc_passed=true、worker_resource_sampling_complete=false。生产worker_3也存在辅助采样缺口；宿主主采样及内存/磁盘准入持续有效，不为诊断缺测停止健康仿真或重复试验。

16:36再次只读核对WSL：无本地仿真进程，ip netns list为空，停止证据do_not_resume_without_new_user_request=true。WSL仅用作SSH客户端，不重新启动本地生产。此切片只新增实际状态和服务器派生审计记录，未改协议、物理模型、科研参数或标签门槛；Git和CI状态以下续记录为准。

实际盘点WSL及服务器的历史、失败、归档和排队配置，889/20份含来源JSON均可解析、无审计错误；6月14日未占用。12日原WSL队列和13日服务器小时片段保持原样，27/28/29日test不使用。服务器15:38可用内存60,305,424,384B、/home空闲311,118,725,120B，冻结源码仍5f4cf2d9648d51f956f8aba73d7fb6262cc00d8c且clean，实际工具Python3.11.15、TShark4.6.4、tc6.15.0。

新增`scripts/server_parallel.py`仅为应用仓库外的薄协调/驱动脚本：独立进程调用原run_batch，每Worker的BatchConfig.maximum_concurrency=1；原应用源码及串行循环不修改。execute_job边界增加本进程资源等待和更严格的100%完整APDU门禁，实际运行仍委托原函数；业务/标签QC及哈希清单不省略。全局剩余尝试预算、并发解析余量、20GiB安全空间及MemAvailable至少16GiB在启动Worker和每次尝试前检查。临时抓包/解析使用/home下独立TMPDIR，不挤占根分区，不删除任何旧证据。各Worker独立user/mount/net namespace、清单、SQLite锁、输出和日志。

15:49:52冻结48项：1802秒含2秒预热、种子5000000～5000047，同组weather_72a8d6275ef8_20240614、train；48次独立初始化累计24小时，不是连续记录。首轮选02:30Z/14:30Z两个不同时间的N10任务；其余46项按12/12/11/11分配。任务文件SHA d421549fbcfaf56699144d480ba93dad8a3fcc367379192d2b5bce33656a23a9，驱动SHA 437ca31cddbee2aab1f663747080a509d60df0ca1ae512f2d0f8770142421dc0。服务器计划`$HOME/pvcomm-data/plans/v10_server_parallel_20240614_s1`，输出同名runs目录。后台协调PID1759658，15:50状态waiting_prerequisite、尚无新运行，未更新活动checkout。此时两路全局要求143,729,679,960B、实际空闲311,105,687,552B；四路预算仅在两路通过后重新判断。

新增配置、重试预算、全局磁盘/内存拒绝、冻结哈希、严格QC负测试及续跑记录测试。相关`pytest tests/unit/test_server_parallel.py tests/unit/test_v10_production_plan.py tests/unit/test_batch_resources.py -q`实际23 passed（2.04s），Ruff check通过，mypy Linux平台src及新增脚本/测试108源文件通过。首次格式/类型问题在部署前修正，未改测试门槛。真实两路/四路验收和有效小时尚待运行，不把这些单元测试冒充实验结果。操作和续跑见[服务器并行指南](server-parallel.md)。

用户随后明确要求停止本地WSL生产、仅在服务器运行。对已核对命令身份的PID1151发送SIGINT，原运行器正常保存取消及清理证据：进程退出、仿真/抓包进程为0、ip netns list为空，当前run_3158cc1a360a4207a33dca9f0252827c为cancelled、cleanup_errors=[]、4份PCAP保留；先前run_9b0a310f85af4cfab0ef38d1cbf7b13f已completed，累计0.5小时不作废。WSL批summary=cancelled，不把部分片段算正常数据；计划目录user-stop-20261127.json记录前后状态及不经新用户要求不得续跑。服务器小时和新并行计划均未停止。

4f6a8f8已普通推送成功。扩展兼容回归40 passed（4.36s）、完整Ruff check/format298文件和Linux mypy197源文件通过。该SHA的Actions push45961428189/PR45961437589实际failure，仅Windows mypy缺少Linux flock/WNOHANG属性；Linux平台成功。最小修复为Linux专用入口增加明确平台守卫，不跳过检查、不修改服务器已冻结脚本；后续提交/CI另行核验。

Windows守卫首提交52482ad遗漏sys导入，后续静态检查实际发现并补齐；服务器使用的既有437ca3脚本未被替换、不受此本地问题影响。新增Windows入口负测试后18项脚本单元测试通过（1.33s），Windows目标mypy197源文件实际通过，Ruff check/format及diff检查通过。源码与冻结脚本哈希不同是此平台兼容守卫修订造成，服务器仍以已记录原SHA运行，不静默修改冻结计划。

1ad942a的Actions继续发现Windows单元夹具使用字符串比较/proc路径，反斜杠导致未命中假定内存输入（496 passed/1 failed）；改为Path等值比较，断言不改。Windows原生`.venv/Scripts/python.exe -m pytest tests/unit/test_server_parallel.py -q`实际18 passed（1.24s）。此修正只涉及夹具，未部署或改动任何服务器活动配置。

服务器原小时run_3589a8b148e8463888c08bed1fa198c3实际3684.317573391s完成，单次有效1小时；独立门禁核验32605/32605完整APDU、四路drop0、0 invalid/uncertain/违约、cleanup_errors=[]、88份产物SHA一致，留存145,775,601B。16:01:04两路driver PID1761546/1761547启动，真实sim正在运行；私有user/mount/net命名空间三类均不同，且均不同于宿主，宿主ip netns list为空，输出及矩阵指纹互异。两路尚未完成时不能称为并行验收通过。caf4b232d5aecd6ff1fb40cbadbe2e6b8e96065c已普通推送，Actions push45962421910及PR45962432105实际均success；未合并PR，服务器冻结应用和脚本保持原字节。

## 2026-11-27：实验室服务器部署及真实三站验证

用户授权服务器实际运行。环境Ubuntu22.04.5、Linux6.8.0-90-generic、24逻辑CPU/约64GB，/home启动生产前可用311,159,259,136B；源码5f4cf2d干净冻结至服务器用户目录。uv0.13.10、Python3.11.15，原uv.lock离线frozen同步protocol/data/power/experiments实际退出0。PyPI文件CDN超时原日志保留，转运原Linux下载缓存解决，不改依赖或复制venv。历史weather/raw/source三个SHA与本地一致。

服务器sudo需要密码，但系统允许user namespace。新增薄脚本`scripts/run_userns_lab.sh`保留当前UID及namespace能力、私有/run和mount/network，不改宿主权限、安全机制或网络。tc5.15不支持seed，用户目录构建6.15后内核种子读回成功。映射root导致tcpdump setgroups失败，改用系统原生map-current-user，未修改tcpdump安全行为。原始抓包、业务和物理功能实际运行成功。

部署N06 run_a290f9daeac7455f84855df12b87160b真实180秒，全流程191.078706697s；首轮tshark3.6.2仅145/1746独立APDU匹配，原队列QC失败完整保留。移入原环境已验证tshark4.6.4独立运行时，49个二进制/库SHA核验；只在新副本重处理，64个输入文件SHA相同，5.438956954s退出0，1746/1746完整APDU、四路工具drop0、P99=3.784621ms、业务及标签QC通过，3 valid/0 invalid/0 uncertain、无违约、cleanup_errors=[]。相同run_id不是第二次独立实验，不覆盖原失败清单。未重复六类机制验收，未改门槛。完整路径和命令见[部署报告](reports/2026-11-27-lab-server.md)、[操作指南](lab-server.md)及[部署计划](plans/2026-11-27-lab-server.md)。

服务器正式正常小时于14:59:36启动PID1755669，源码5f4cf2d，计划`$HOME/pvcomm-data/plans/v10_server_normal_hour_s1`、输出`$HOME/pvcomm-data/runs/v10_server_normal_hour_s1`。新来源2024-06-13T04:00:00Z，train在启动前冻结，三站、3602秒含预热2秒，继承N10/总召唤/限发解除/计划维护，最多两次；不与本地12日24小时队列或27/28/29日test重复。仍在运行，0/1完成、0失败，不能算一小时验收或已入库。原生产驱动1151未停止，15:02正式独立测试21/21完成、0失败，六类各3次有效机制运行及3次正常业务，正常24小时第00片段已启动、0/48完成；业务阳性须另按标签统计，不用故障次数替代。

相关普通回归`pytest tests/unit/test_batch.py tests/unit/test_batch_audit.py tests/unit/test_batch_resources.py tests/unit/test_capture_statistics.py tests/unit/test_v10_production_plan.py -q`实际24 passed（4.59s）；Ruff check/format294文件、shell语法检查和git diff --check退出0。实际服务器生产使用与本地新脚本相同字节的包装器，SHA352b557c365c70a8e56d64bb0aacf1833300cffd019df67900956fa871a3cf10。没有Python公共接口改动，未重复前端/全量机制测试。仓库lxxkimwoaini/pvcomm-sim、PUBLIC、默认main、开发分支feat/v04-scenarios；PR1→2→3→4→5仍OPEN、3～5 Draft，未合并。数据、PCAP、SSH密钥及服务器连接配置不进入Git。

实现及部署记录2c4fd67101022fe108abefe9f19a2003b47af40d已普通推送，远程分支SHA实际一致。首次旧本机代理不可达失败；检查7897确实监听后，仅本次Git进程使用该代理推送成功，不改持久配置。Actions push45956099067及PR45956105116实际均success；该CI结论对应2c4fd67。本段仅补记录的后续文档提交另行推送，不能冒称继承该SHA的CI。15:07服务器正式run_3589a8b148e8463888c08bed1fa198c3仍running，后台PID存活、宿主netns为空；状态和薄driver SHA已留服务器计划目录，未提前计为通过。

## 2026-11-27：V1.0首批实际数据交付

**当前推荐目录`/var/lib/pvcomm/datasets/pvcomm_v1.0_s2`**，处理仍冻结d0c5ab254e78078db41996667af2275da00bd532、code_dirty=false；完整371.259701秒、实际退出0。107次三站=100旧+6新异常+1新正常维护，六次旧十站仅索引；train/validation/test=76/24/7次、来源组7/1/1。三尺度各13项QC及44文件SHA逐项核验全通过，派生数据36,032,636字节；M0/M1/M2白名单13/22/39维。实际三尺度M2训练读取43287×39、38727×39、6423×39，正常/阳性42053/1234、37551/1176、6270/153。没有模型拟合或测试集评估。

六类各1次新独立阳性，12段合并站点违约，恢复/运行末端截尾均0；A02一次运行产生7段，不作7次独立实验。W10/W30测试4884/4464窗、均189阳性、12段可评估；W60为771窗/35阳性、5段可评估，A02短事件未命中5秒格点，保留no_sample_endpoint=7，不改标签/格点/档位重跑。纯正常预热后累计3.135小时，24小时任务仍排队，168小时还差164.865小时；正式test目前只有27日，28/29日继续生产。完整运行表、QC、缺口和安全续跑见[交付报告](reports/2026-11-27-v10-first-delivery.md)及[读取指南](v10-dataset.md)。

较早快照`/var/lib/pvcomm/datasets/pvcomm_v1.0`保留不覆盖，完整276.824006秒、101次三站（100旧+1新A01）、76/24/1次分区，三尺度13项QC及44文件SHA通过；其3.085556小时和仅A01测试覆盖是当时事实，已由上方s2增量替代。旧V0.5.1 release哈希由冻结协议校验，未改写原件。

正式独立测试六类均通过，PV01有实际业务违约且无不确定标签；P0完整APDU为2366/2627/2528/2728/2692/2525，各自100%匹配，四路工具drop均0、cleanup_errors=[]，日志对齐P99范围12.073615～21.008365ms。N10正常维护/恢复run_cb9d15dc823344c58fc6bcf6a76bd808通过，全流程195.260565秒、完整APDU1600、无违约。后续片段不倒填快照，以新目录增量导出。正式test未用于模型训练、调参或评估。d0c5ab2及首份文档66adbf2已普通推送，后者Actions push45947950784、PR45947957992均实际success。交付文档lint291文件及git diff --check通过；后续文档提交及CI以最终核验为准。本地大数据未上传，未合并PR。

## 2026-11-27：V1.0正式生产启动

固定三站，不改核心仿真、标签、特征，不运行新模型。实际盘点全部历史运行日期（含失败），2024-06-27/28/29均未使用；旧106次运行保持开发用途，旧validation保留、旧train/test归train，六次十站只保留补充索引。新日期始终test，正常新日2024-06-12归train。全部实际分区须通过既有来源隔离和固定角色核验，不看测试模型效果。

冻结58aa8e503469820141b6307d0748a2d484273689，正式源`/var/lib/pvcomm/sources/v10_production_s2`，任务`/var/lib/pvcomm/runs/v10_production_s2_plan`，输出`/var/lib/pvcomm/runs/v10_production_s2`，2026-11-27 13:28:17 Asia/Shanghai启动持久进程1151。21项独立测试为18故障（每日期每类一次）加3正常业务，随后48个1802秒正常片段（每段预热2秒），预热后目标24小时。各故障整体后移80秒，最短预热后正常历史98秒；A08首次维护前也超过60秒。所有任务最多两次尝试，既有run_batch负责真实协议、物理模型、P0/P1、解析、标签及独立QC，未重新建设运行器。实际运行状态见各批summary.json，不以启动视作通过。

首次s1数据根符号链接被Git识别为`?? data`，计划code_dirty=true，干净源码检查在生成仿真前拒绝。该计划、源和production.log保留。s2真实data目录内仅链接历史输入缓存，Git clean，原门禁未改。启动前可用969,877,082,112字节，24小时保守保留/重试预算约99.6GB，另留临时11.3GB和10GiB空间，生产串行。

create_v10_plan.py和run_v10_production.py仅冻结既有配置及顺序消费。build_v10_dataset.py复用现有多尺度特征和13项QC，输出不可覆盖的新快照和PCAP/结构化/标签原件索引，不执行benchmark。继承契约的development用途字符串在正式协议中说明兼容性，不冒充新的模型或划分算法。复现与安全续跑见[v10-dataset.md](v10-dataset.md)。

配置负测试最初将Pydantic日期误作字符串，修正为date().isoformat()后通过；测试断言含最短真实历史、三站、独立日期/种子、分段24小时预算及跨冻结日期拒绝。实际相关13 passed（10.91秒），Ruff check/format290文件、strict mypy Linux平台195源文件通过。正式新数据结果须以下续真实验收为准，168小时和24小时目前尚未完成。

**历史V0.5.1开发数据目录**：WSL `/var/lib/pvcomm/datasets/v051_prerelease_s1`。处理源码35a0c17091b1b33119ed4e1ef88b26368e2406c8干净冻结，106有效运行（100三站/6十站）、8来源组，三尺度共享分区64/24/18运行。完整处理379.12038489秒、退出0，未新增仿真。见[验收报告](reports/2026-11-27-v051-quality.md)、[数据字典](data-dictionary-v051.md)、[训练读取及复现](v051-dataset.md)。

**历史V0.5发布目录**：WSL `/var/lib/pvcomm/datasets/v05_prerelease_s3`，处理源码7d0673e干净冻结；106有效运行（100三站/6十站）、8来源组、9036窗口/165违约末端、三模式实际基线及八项独立QC通过，完整重建71.884021s退出0。见[验收报告](reports/2026-11-27-v05-prerelease.md)、[数据字典](data-dictionary-v05.md)、[复现及训练读取](v05-dataset.md)。旧s1缺陷结果与s2完整结果均保留，不覆盖。

## 2026-11-27：V0.5.1交付终态

255份原件清单中复用106有效运行，其余重复/失败/不确定记录保留排除原因。来源日期/source/pair/run连通组统一分层，目标、排序、种子和消融在拟合前冻结。W10/W30/W60窗口总数62,820/55,620/9,036，主三站53,580/47,580/7,776。主三站原始70个合并站点事件来自38次独立违约运行；三尺度分别可评估67/55/27个事件，未命中及历史不足不从原始事件统计删除。三站train/validation/test的可评估站点事件为43/20/4、38/13/4、24/2/1，对应独立运行24/10/4、21/8/4、14/2/1。W10阳性窗口1139/211/95，W30为1086/170/90，W60为147/12/6，所有主分区双类。旧版83事件包含十站13事件，统计人群差异不冒称事件删除。

三个尺度各13项独立QC全部通过；固定抽样1387/1267/1176条、每条39项特征独立重算，各尺度核验230,330个P0 APDU可用时间（166,384个多源帧引用，重复核验不算三倍独立样本）。原件/表SHA、同组隔离、实际端点、标签映射、白名单、事务及跨站同游标均有对应核验。冻结源码618d4a32ffeb672938e24d6a24bc552093af2a77实际执行附录打包退出0，publication/manifest.json的code_dirty=false；旧版21项发布文件哈希未变，9036个W60窗口按run/站/端点比较特征、标签和规则精确一致，sample_id及分区为有意版本差异。含附录数据139,273,038字节，原PCAP未复制。

已运行三尺度M0/M1/M2及两组消融共15组报告，IF/RF固定7/17/27种子。RF M2平均F1为0.9843/0.9908/0.9030，去9项规则代理后为0.4666/0.7173/0.5571，去3项跨站特征为0.9860/0.9889/0.8586。高分强烈依赖规则代理，跨站效果方向不一致；保留Business Rule参考，不宣称模型创新、提前预警或稳定跨站增益。全部真实分区使用双类验证F1阈值；单类并列分数回退仅经负测试验证。十站六次共享2024-06-23天气来源和部分站点身份，不参与拟合或校准，只作诊断。W10/W30测试仅4个可评估独立事件，W60仅1个；A01/A02/A04阳性不在当前测试集。正式论文测试需未参与开发的新日期，不能用开发结果反调分区或窗口。本轮不补仿真、不启动24/168小时。

普通测试492 passed、68 lab/power deselected（26.00秒）；完整lint283文件、strict mypy Linux平台191源文件及schema检查通过，训练指南实读W10的X_train=(25311,39)，正常/阳性24172/1139。未运行的机制/物理用例不算通过。首次冻结bfb1afb漏提交配置、构建在创建数据目录前失败，保留`v051_build_attempt_s1.json`及冻结s1；35a0c17补交配置后在新冻结s2成功。bfb1afb的CI失败保留，35a0c17的Actions push45941950097、PR45941955639实际success。交付附录及最终文档随后提交推送，其最终CI另行核验。

最终文档检查Ruff check/format共284文件、git diff --check退出0。实际原件配置确认三/十站均共享2024-06-23T04:00:00Z和PV01/PV02/PV03身份，十站诊断的限制有直接来源证据。

交付文档6701c42df4b704d043a42436c52da6cdba9e2420已普通推送，Actions push45944004097、PR45944009968均实际success。最后核对发现CI数据集专项未显式包含test_v051_dataset.py，普通环境可能因缺可选依赖跳过；已将其加入同一个data/experiments任务，未新增运行器。对应完整命令实际51 passed（17.99秒），包含新版10项回归。此工作流入口修正随后提交推送，最终SHA及其CI以交付时远程核验为准。

仓库`https://github.com/lxxkimwoaini/pvcomm-sim`、所有者lxxkimwoaini、PUBLIC、默认main，分支feat/v04-scenarios。PR堆叠main←#1←#2←#3←#4←#5均OPEN，#3～#5为Draft，未合并。数据、PCAP、模型产物留本地。下一科研工作是预留独立来源及明确论文评估协议，不因旧规模目标或相似匹配追加实验。

## 2026-11-27：V0.5.1质量修正实施历史

以下“待执行”为当时状态，已由上方交付终态替代。

已重读AGENTS、用户任务、范围调整、V1.3相关契约及ADR0032，预登记见[计划](plans/2026-11-27-v051-quality.md)和ADR0033。实际重新盘点255清单、106有效运行、8来源组。开发剖面与W10真实离线处理位于/var/lib/pvcomm/datasets/v051_development_profile_s1，62,820窗口、1,484阳性，抽样39特征独立重算、标签及格点QC通过；code_dirty=true，仅为开发验证，不作冻结发布。三站W10/W30/W60实际可评估事件67/55/27。分层目标不读取模型效果，共用分区64/24/18运行；十站六次仅保留补充诊断，不参与拟合。三尺度均能形成正常/阳性验证，W60测试仍仅1可评估事件，本轮不新增仿真。

新增多尺度契约、来源事件剖面、穷举确定性分层、严格实际端点评价、离散分数阈值、9项规则代理和3项跨站消融、独立固定抽样及重组核验。首次普通测试489 passed/1 failed/68 deselected，定位features在输入不存在时提前mkdir，已修复；针对CLI及新版23 passed（9.82s），mypy Linux平台190源文件通过。曾有新增QC代码插入位置语法错误，修正后8项新版测试通过，断言及门槛未改。最终普通492 passed、68 lab/power deselected（26.00s）；完整lint282文件、Linux平台mypy190源文件及schema检查通过。版本更新后的OpenAPI曾未同步，已重新生成，完整测试通过。正式冻结构建及新基线尚待执行。PR1→2→3→4→5关系已实际核验，全部OPEN，3～5为Draft，未合并。

## 2026-11-27：V0.5第一阶段交付终态

唯一新增三站3600秒正常运行run_2fdb2d192c4f48c480a2281b963266a4，采集源码ec65135、code_dirty=false；运行/解析/Arrow/物理回算/标签/独立QC共3722.384454s、退出0。P0完整APDU32653/32653、四路工具drop0、日志对齐P99=3.789599ms、8条调控命令闭环通过；3 valid/0 invalid/0 uncertain、无业务违约、cleanup_errors=[]；实际ip netns list为空。全证据根`/var/lib/pvcomm/runs/v05_normal_hour_s1`、驱动及阶段报告同级`v05_normal_hour_s1_plan`。

本运行完整留存144853585B，PCAP12624384B、Parquet5000842B；3544个采集资源样本RSS峰值下界934346752B、单核CPU均值6.8423%、最大绝对映射漂移0.176981ms。另890个后段及解析/QC采样无错，临时解析峰值下界1167153169B、PDML1101663557B。单样本×时长×1.5估计24小时留存5.215GB、168小时36.503GB，备份/临时空间另计，不宣称长时稳定性已验收；未启动24小时/一周。

最终分区train2868（6违约）、validation216（0违约）、test5952（159违约）。测试合并业务事件80段，其中31段与有效端点范围相交，规则检出26段。验证集单类，按预定99分位回退，不修改种子/比较符来提高结果。实际M2规则F1=1，M2 RF均值F1=0.1355、AP=0.9643、正常FPR=0.7088；M0 RF F1=0.4586，M2 EWMA=0.4702。没有证明学习器超越规则或M2稳定增益。下一数据优先补少量独立日期、完整窗口之后的业务违约，改善验证事件及训练背景，不扩站、不刷相似匹配；A04四次如实保留，5～10为建议。

最终普通482 passed、68 lab/power deselected（24.48s）；针对性41 passed；Ruff/mypy/schema通过。e15a917 CI因新增文档Python代码块格式失败，已修正；完整仓库lint272文件通过，cca1082 push45930758876、PR45930766525实际success。最终仅文档/发布记录提交的SHA及推送CI以随后交付核验为准。仓库`https://github.com/lxxkimwoaini/pvcomm-sim`、所有者lxxkimwoaini、PUBLIC、默认main，开发分支feat/v04-scenarios；PR1～5均未合并。数据、PCAP、运行证据不提交Git。

以下为实施过程记录，运行中或旧数据版本状态已由本节终态替代。

## 2026-11-27：正式范围调整与V0.5启动

复用已有正常、六类P0、三/十站、A08维护、配对/标签QC、流水线和工作台，完成[小规模收尾](reports/2026-11-27-v04-small-closeout.md)。固定12组9组业务对照、0统计匹配结果接受，不追加筛选实验。ec65135交付push45924255360、PR45924260034实际success。

初步盘点254份运行清单（含重复、失败及历史大规模，并非254份有效训练运行）。实现索引、标签/QC哈希门禁、天气日期/source/pair传递分组、60秒/5秒窗口、M0/M1/M2白名单、Parquet分表及规则/IF/RF/EWMA。首轮针对性30 passed（13.52s）；测试类型推断问题已修正，最终结果以真实产物验收为准。

处理代码冻结前验证：针对性35 passed（7.04s），完整普通476 passed、68 lab/power deselected（22.85s）；Ruff check/format184文件、strict mypy Linux平台184源文件及schema检查退出0。已修正1008可用功率/1006目标反馈映射，独立保留业务违约和在线可辨识标签，半开日期终点及训练入口的独立QC哈希守卫均有负测试。开发预检105独立有效运行，A01/A02/A04/A05/A06/A08分别8/7/4/10/7/14次；旧环境缺新版标签的离线补充61项中50项通过、11项保留排除。开发预检6912窗口仅用于调试，不作正式数据发布或算法结论；正式结果须由干净冻结代码重新生成。

唯一新增3站3600秒正常运行run_2fdb2d192c4f48c480a2281b963266a4在ec65135干净冻结源启动，历史气象2024-06-26、四组限发/解除限发，根`/var/lib/pvcomm/runs/v05_normal_hour_s1`，启动前可用970,369,765,376B。仍在运行时不记通过；未启动其他仿真，不直接启动24小时/168小时。

首个正式离线处理冻结1ff73da，输出`/var/lib/pvcomm/datasets/v05_prerelease_s1`，49.071331s退出0，105次/7来源组、6912窗/165个违约末端，独立QC八项通过；六类在测试运行均存在，但测试端点仅12个阳性、两段可评估事件，不能推断六类检测能力。实际完成三模式规则/IF/RF/EWMA。检查真实N03误报发现迟到确认未恢复等待的处理缺陷，原数据/指标全部保留，不作为推荐版本。最小修复增加单命令唯一迟到确认恢复，重复同值/跨epoch/未来确认负测试，最新39 passed（7.67s）；未改变标签、划分种子、模型参数或阈值选择。随后新冻结版本用于推荐发布。

1ff73da已普通推送成功。直连和旧固定地址低速失败，检查实际已有本机7897代理后，仅单次Git进程使用该代理退出0；未修改持久代理或TLS。PR1→2→3→4→5保持OPEN，5仍Draft，未合并。该SHA的CI需另核验，不以本地测试代替。

迟到确认修复39c51ab及文案lint修正7d0673e已推送，后者CI已通过。新增诊断P1/跨运行输入拒绝负测试首次因合成夹具把JSONL写成多行JSON而失败，改为正确单行夹具后41 passed（7.09s），未改断言/实际门禁。最终普通482 passed、68 lab/power deselected（24.48s），Ruff check/format184文件、strict mypy Linux平台184源文件和schema退出0。实际M2训练读取为960×39、954正常/6违约，未做窗口重划分。s2测试仅12个违约端点、2段可评估事件，M2规则/RF均F1=1不构成算法超越规则或六类泛化结论；原早期短事件完整保留。

## 2026-11-27：执行范围收敛及针对性回归

依据用户明确要求及ADR0030，当前默认3站、最多10站，不重新生成研究候选方案。实际检查WSL无PVComm运行进程、无实验namespace。旧30站同配置复验只有run_92b0284e2bfc493d96bacbea5fafe8da完成采集但未完成队列QC，不计有效；A04/A05未启动。不改旧manifest/PCAP，另写`v04d_scale30_same_config_s1_plan/interruption-20261127.json`记录无活跃资源、原summary哈希及不自动续跑，剩余228项未启动。

新增受控任务范围保护：catalog仅提供3/10，新30站提交在创建目录前返回422；消费者将历史超范围请求标为deferred_scope并继续后续小任务，原请求/矩阵/队列和证据保留。实际矩阵站点数须与请求一致。历史ExperimentRequest、V0.1～V0.3及原30站配置结构不变，schema/OpenAPI和生成TS同步。

本切片实际相关31 passed（2.81s），包含超范围拒绝、历史读取、续跑跳过、后续小任务和矩阵不一致负测试；Ruff/format253文件、strict mypy174源文件（Linux平台）、schema/TS检查通过。首次mypy发现不同长度tuple推断错误，改为同类配置列表后通过，断言不变。前端7项单测、lint/format/typecheck/build通过，仅保留旧RunWorkbench两条warning和旧chunk提示；真实浏览器范围及M2隔离1 passed（3.2s），输出outputs/v04_small_scope_web_s1。

eb2c68cc4a43a5b289f3bcc561757866494ca8f3已冻结到`/var/lib/pvcomm/sources/v04_small_scope_s1`，唯一三站真实端到端回归实际**1 passed（151.29s），退出0**。N09实验experiment_d973c8ef2211407788df4a9198af5d4b、运行run_cc6f483787ce48918ac68537d4a121ba通过API提交→授权消费者→真实c104/电力闭环→解析/Arrow→标签→独立QC；完整APDU1188/1188，四路P0/P1工具丢包0，日志对齐P99为3.647101ms；正常业务QC和独立标签QC通过，3 valid、0 invalid、0 uncertain，无正常业务违约，code_dirty=false、cleanup_errors=[]。30站请求拒绝、完成任务不重复消费及M2隔离同时通过。原件位于`/var/lib/pvcomm/runs/v04_small_scope_s1`，驱动/日志位于同级`v04_small_scope_s1_plan`；复现命令及边界见[小规模交付验收记录](reports/2026-11-27-small-scope-acceptance.md)。不重跑已验收机制，不追加规模实验。

此前a32bfa4冻结的正常有限并发驱动已实际退出0，`v04d_startup_profile_s1/report.json`的evaluation_valid=true，SHA256=434048b89de86c2c4fd2db768f0343974849a40ac1432a9517641f0cb6f0a942。四个不同run_id：run_6d0036b313e347d4947a3d2b8c1ccf48、run_ab6e813d16484378bbb9335562ed3465、run_7b02edef73c844e7a90d3484f699ac57、run_e37b62d51a2f4685876da6cf2a7bfa70；全部正常和独立标签QC通过，120 valid正常标签、完整APDU55,557/55,557、124路工具drop0、清理无错、留存哈希核验通过。串行366.580734s、双实例192.632093s，比值1.903010；日志P99最大3.756836ms。每次30站均有真实startup_periodic记录。两设置同时RSS峰值下界分别6,565,306,368/13,073,604,608B、临时解析587,390,834/1,006,893,840B，无采样错误。只支持两种短时正常模板，不作为持续异常吞吐或720小时承诺；生产并发仍1，本轮不追加资源测试。

6b8c3c5首轮规模报告与eb2c68c范围保护代码已普通推送至`https://github.com/lxxkimwoaini/pvcomm-sim`，所有者lxxkimwoaini、PUBLIC、默认main，开发分支feat/v04-scenarios。eb2c68c对应Actions push45923625862、PR45923631032均实际success；该CI结论仅对应此SHA。早先代理/直连超时通过单次Git进程空代理、HTTP/1.1及已验证GitHub地址解决，未改持久网络配置。PR堆叠关系不变，未合并。

## 冻结复验接续及三十站独立终态核验

a32bfa4冻结正常吞吐复验已启动，源码`/var/lib/pvcomm/sources/v04d_startup_s1`、驱动`v04d_startup_profile_s1_plan/driver.json`、输出`v04d_startup_profile_s1`。串行30站N01 run_6d0036b313e347d4947a3d2b8c1ccf48、N03 run_ab6e813d16484378bbb9335562ed3465实际通过，首个attempt耗时180.343739s，串行设置耗时366.580734s。双实例比较尚在执行，不能提前报告资源门禁通过。冻结WSL普通452 passed、1 skipped（Windows长路径）、66 deselected，23.14s。测量期间没有启动其他实验或重型测试。

68a3381 Actions push45848926722、PR45848936080及a32bfa4 push45848993163、PR45849004271均已实际success，远程SHA为a32bfa4。三十站原队列只读审计退出0，完整留存哈希核验通过，但机制结果仍三通过三失败；详见[三十站首轮终态报告](reports/2026-11-26-v04-scale30-first-pass.md)。A01的PV10关闭比restore_requested晚128.672648ms，原严格规则拒绝；A04/A05确有接收回调积压，具体根因未证实，旧失败均保留。

## 配对回放真实验收及规模终态

68a3381配对回放切片已提交并普通推送。首次推送因本机7890代理不可达失败，直接连接又被重置；仅本次Git进程使用空代理及HTTP/1.1后退出0，未修改持久代理配置。对应CI随后已查实success，见上方接续记录。

启动新鲜度最小修复已实现：等场景释放时保持真实单调时钟周期上送、气象/电力仍t=0；释放后原场景相位不变，停用/报告掩码和V0.1自动路径保留。依据ADR0029，不改标签或时间门槛。明确合成端点测试与故障控制相关41 passed（0.59s）；完整普通453 passed、66 deselected（23.81s），Ruff/format251文件、strict mypy174源文件及Linux平台通过。新增长记录回放测试首次mypy因循环变量复用报7个类型错误，改局部变量名后两平台通过；没有改变测试断言。冻结后的真实正常基线复验仍待执行。

新增显式Oracle配对分页/回放API及Vue曲线/游标、目标站/全局流量标量和直方图，复用可清理索引；严格available_at<成员自己的场景游标，不读truth填补缺失；固定窗口走完后才显示原统计报告并复核来源SHA。真实12组原件可发现，P06 trial_06浏览器1 passed（7.5s，整体10.6s），390px截图已查看；详见[配对回放报告](reports/2026-11-26-v04-pair-replay.md)。首两轮组合框点击超时保留，trace确认占位层拦截，改标准键盘交互后默认30秒内通过；未增加sleep或force点击。先前目录假设实际排除，扫描规则未变。

实际Ruff/format、strict mypy173源文件及Linux平台、schema/TS检查通过；完整普通448 passed、66 deselected（22.04s），前端7项单测及lint/format/typecheck/build通过，只有旧RunWorkbench两个warning及旧构建chunk提示。后补10001条有界读取/严格相等边界回归，与证据接口合计19 passed（2.93s）；Ruff/format249文件通过。首次完整check因新增E2E格式退出1，格式修正后web-test及build实际退出0。

三十站冻结1806ff5队列`v04d_scale_s2_30`为completed_with_failures、驱动退出1：A01 run_a92a1bb148fd45b6800b323b8b95a24a缺一条严格区间内TESTFR socket证据；A04 run_58424c607c5445309ced84dc8c0c61e0日志对齐P99=180.909324ms；A05 run_e040a058e3a8446ab260e8f3d9210d8d为272.419759ms，超过100ms。A02 run_d515e2dfd6d1422099ff90abb56148ad、A06 run_7ce35830993041bb945e68010aef874f、A08 run_2c0f8dd339944efa9002011fab9fad0c机制及独立标签通过。失败原件保留，不放宽门禁。

独立有限并发驱动冻结d99bd0a，输出`v04d_concurrency_s1`、退出1、evaluation_valid=false；串行设置耗时376.126458s，仅完成N01/N03两个尝试，run_2981cc21389a4ea89d1120d2949d2f85及run_c4687627ed4a4dd4903c2b0a4468ac77。原正常schedule QC与独立标签QC均通过，但PV01/PV04/PV07/PV10/PV16业务起点附近新鲜度违约，不能计正常基线；未启动并发2、measured_speedup=null。资源采样完整，临时解析峰值下界568978821B、单队列PDML539010440B，不能外推并发吞吐。下一切片依据原件定位启动衔接和回调时延，不改历史标签或质量门槛。

b55f57e远程推送及Actions push45844043230、PR45844054558实际success。当前分支feat/v04-scenarios，origin=https://github.com/lxxkimwoaini/pvcomm-sim、所有者lxxkimwoaini、PUBLIC、默认main；PR1→2→3→4→5堆叠全部OPEN，#5仍Draft，未合并。当前回放切片随后提交推送，CI结果另记。

## 十站门禁通过及有限并发入口

1806ff5已普通推送，远程SHA一致，Actions push45839662287、PR45839677993实际success。clean冻结WSL普通424 passed、1 skipped（Windows专用长路径）、66 deselected，22.80s。冻结只读复核退出0：十站控制缺口可解释，旧配对trial01/02仍因应用证据缺失失败，三个原件完整inventory/SHA前后不变，输出`/var/lib/pvcomm/runs/v04d_control_gap_recheck_s1`。

原十站六类队列退出1（5通过、A01失败）；同配置新A01真实复验退出0，run_3cdd2b372a08436eaaf60e2b5456a4f3。六个有效独立运行共66路工具drop0、完整APDU42,658/42,658、逐运行对齐P99最大24.323302ms，60个站点标签invalid/uncertain均0、清理无错；A02/A05本次无业务违约，保留真实正常边界。原失败及失效标签不改。详细原件、资源采样和结论见[十站报告](reports/2026-11-26-v04-scale10.md)。驱动50972在22:38:05启动`v04d_scale_s2_30`，源码固定1806ff5；未重复启动旧队列或剩余228项。

新增有限并发测量入口，固定两个30站正常模板，串行1→并发2，共四次真实独立运行，复用原串行队列及QC，不修改生产maximum_concurrency。新增源/矩阵/产物SHA核验、非空采样、磁盘预算、活动实验阻断、不同run_id和失败停止；保留同时RSS/解析/PDML/索引峰值下界。实现及测试不等于吞吐通过，真实测量须等待规模队列退出清理。首轮合成单测发现零耗时除法已修正，mypy发现测试猴补丁引用非公开导入已修正。当前相关17 passed（0.59s），完整Windows普通439 passed、66 deselected（21.79s），Ruff lint/format245文件、strict mypy171源文件通过。计划见`docs/plans/2026-11-26-v04-concurrency-measurement.md`。

三十站首项A01实际qc_failed：run_a92a1bb148fd45b6800b323b8b95a24a，主站10条额外TESTFR回调中9条有严格区间内socket证据，PV10 `_master-master_raw-000006521`未满足现有核验条件，质量不通过；原件保留，标签不计有效。其余五类队列继续独立验证，当前A02运行。未放宽该核验或提前启动剩余覆盖。

d99bd0a已推送且冻结WSL普通438 passed、1 skipped、66 deselected（22.29s）。Actions45842109133/45842121744实际failure：Linux mypy对有限并发报告列表推断为异构联合类型；Windows因平台分支不可达未发现。已为报告列表补显式类型，增加本机Linux平台静态复核，不改实验语义。冻结d99bd0a的独立资源驱动82469已登记并等待规模队列退出；规模结果失败不等于不能测量独立正常吞吐，失败规模不会因此被提升或启动228项。配对工作台接续实现中，未提交代码不标为验收通过。

## 十站实际回归问题定位

十站队列已实际通过A02/A04/A05，A06运行、A08排队；A01 v4质量失败，三十站未开放。已定位PV03目标链路真实S帧传输缺口：P0帧1529在核验阻断期发出，P1缺失6字节，后续P1帧80保留6字节pending，工具drop0。新增A01 v5精确证据分类及负测试，严格正常、应用回调、解析/抓包/时标门槛保留。相关36 passed（0.41s）、完整Windows普通425 passed/66 deselected（19.55s）、Ruff及mypy168源文件通过。clean冻结复核和相同配置真实重跑仍待执行，旧失败未改写；见ADR0028。

dd7f7b9已推送，Actions push45838334991及PR45838345550实际success；先前暂未推送的dacf9ae/c1e4c68已一并同步。未合并PR。

## 证据工作台切片

新增Oracle只读原记录/PCAP帧定位、分层时间轴及终态原件分页导出，标签查询使用可清理SQLite偏移索引，不反复全量扫描。正常合法拒绝为正常结果点，未知/截尾不等于异常；M2接口不改。实际Windows普通413 passed、66 deselected（19.59s），完整check退出0（默认依赖405 passed、74 deselected，16.96s；mypy166源文件、Ruff/schema/TS、Vitest5/build通过）；补充跨运行缓存拒绝后相关30 passed（1.15s）。真实N09原件浏览器2 passed（8.5s），包含原P0帧512、PCAP magic/SHA、manifest下载及390px无溢出。先前移动端溢出和263字符UNC读取失败证据均保留，已修复并加回归。详见[证据工作台报告](reports/2026-11-26-v04-workbench-evidence.md)，配对曲线及统计交互仍待完成。

## 固定配对复验终态（2026-11-26 22:15）

固定12组队列completed_with_failures、退出1：P03有效1/3、P04有效2/3、P06有效3/3、维护恢复失败有效3/3，9组业务对照成立、统计匹配0。独立终态审计53a2f58退出0（1.32s），核验矩阵/manifest/产物SHA；有效成员共20次（正常11/改变9），不与18次成对有效运行混淆。60 valid站点标签、80路工具drop0、完整APDU37,671/37,671，逐运行日志P99最大17.141474ms。三个失败保持无效；没有调阈值、重试挑选或删除未匹配样本。详见[固定配对复验报告](reports/2026-11-26-v04-pair-repeats.md)。十站六类队列已启动，规模及资源结果尚待结束。

## 当前接续验证记录

53a2f58已普通推送且远程SHA一致，push45833857703、PR45833869476实际success；冻结源WSL普通回归403 passed、66 deselected（21.98s）。固定配对复验仍在执行：截至2026-11-26 22:03（Asia/Shanghai），7组有效且业务对照成立、统计匹配0；3组失败保留，trial_10运行中、trial_11排队。规模驱动及终态独立审计等待该队列结束，未重复启动。

资源采样改为优先读取原子compact summary，旧冻结队列保留manifest回退；避免每秒解码随产物数量增长的完整哈希清单。明确合成单测用无效完整manifest证明未被轮询读取。实际相关测试3 passed（0.39s），Ruff lint/format通过，既有strict mypy164源文件通过；不改正在运行的冻结源、测量口径及实验门禁。

## 分组维护通过与队列测试环境修正

36b8e72普通推送已恢复并核对远程SHA相同，先前761568f/87f50ed也已同步；push45832152566、PR45832162862实际success。WSL冻结普通396 passed、66 deselected（25.15s）；真实API→授权消费者→c104→解析/标签/QC为1 passed（139.96s），运行run_120a668b863d4f1da4193150df79b12a，3个valid正常标签、四路丢包0、清理无错。启用态浏览器2 passed（4.0s），原件与唯一截图保留。首个pytest setup因basetemp父目录不存在退出1，未启动网络，换新s2根执行，日志不删除。详见工作台首切片报告；图形时间轴、配对图、PCAP定位和导出仍未完成。

新增终态队列只读审计入口，独立核验产物哈希并单列失败配对内有效成员，不将其混入有效配对/任务覆盖；invalid/uncertain/null不作正常负例。相关7项普通测试通过（0.50s），含单边有效/单边失败的配对、哈希篡改及未结束队列拒绝。完整固定复验队列尚未结束，未生成其最终报告。

该审计切片完整Windows普通回归403 passed、66 lab deselected（18.61s），Ruff及strict mypy164源文件通过。随后仅补充审计代码/来源指纹，相关7项复核通过（0.30s）。源/标签和历史QC不变，等待队列终态后从新冻结源码运行只读汇总。

工作台新增测试最终Windows普通回归396 passed、66 lab deselected（20.21s），strict mypy161源文件及schema检查通过。此前同一普通回归1 failed、395 passed：仅标签HTTP合成夹具缺manifest，不符合新运行发现条件；补齐明确标注的fixture后通过，没有修改真实门禁。工作台ESLint无新增warning，旧RunWorkbench两条缩进warning保留。

配对trial_05的P04正常成员实际finalization失败：`worker 15708 required kill`，整对失败，原件保留，不计有效运行；其余队列继续，未延长关闭等待或放宽清理门禁。

87f50ed冻结目录WSL普通回归375 passed、65 deselected（24.28s）。完整N09小运行归档退出0：源5,677,670B、gzip载荷619,332B、逐文件解压SHA核验且原件全部保留；内部0.169291s、全命令0.53s、maxRSS34,820KiB。见无损归档报告；不推断30站或并发性能。首个路径写错命令退出1，其资源错误记录保留，未写归档或修改原件。

十/三十站顺序驱动已启动，当前等待固定配对队列结束；源固定87f50ed，依次执行scale-10六类且仅全通过后执行scale-30，采用独立新输出及1秒只读资源采样。尚未开始实际规模运行，不记为通过。驱动状态`/var/lib/pvcomm/runs/v04d_scale_s1-driver.json`，配对主进程会话36423，规模驱动会话55870。

科研工作台首切片开发：受限既有模板提交、原子请求和矩阵哈希、单独授权Linux消费者、紧凑队列状态投影、独立Oracle质量/标签查询和Vue管理页。M2为默认页面，未启用管理根时禁用提交；pair需要服务端冻结校准输入。已执行完整check退出0：387 passed、74 deselected（17.47s），Ruff/mypy161源文件、schema/TS、Vitest3项及构建通过；此为后续新增成对输入测试前的结果。独立新浏览器输出v04_web_disabled_s1：1 passed、1 skipped（3.6s），跳过项需实际执行的Web请求原件。真实API→执行器→c104和启用态浏览器尚待验证，未将实现标为已验收。

761568f冻结的WSL普通测试373 passed、65 deselected（22.46s）。在已保留混合恢复运行上，列表/索引两路径实际复核退出0，完整标签/证据相等、独立QC及旧Arrow六表QC均通过。Python分配峰值15,693,891→4,126,284B，标签耗时0.729→1.358s，临时索引3,608,576B并清理；单次测量有其他实验负载，不声称吞吐提升或30站性能通过。见证据处理报告。该提交普通推送遇连接重置/代理端口不可达，已确认远程仍为eac6a1d，尚无该SHA的远程CI结果；本地源码及证据已保留。

固定12组配对复验继续执行，前三组P03中1组有效且业务对照成立、流量未匹配；2组changed成员被独立数据QC拒绝，证据在trial_01、trial_02的独立attempt目录保留。前者含恢复边界外未解析的TESTFR发送尝试，二者均有终端发送回调与P1未对账的应用帧；不扩大现有例外、不放宽门禁、不删除失败。完整12组结果仍未取得，不用尝试数代替有效数。

761568f冻结生成十/三十站各6项及剩余228项矩阵，文件位于`/var/lib/pvcomm/runs/v04d_scale_s1_plan`。原字节SHA256依次449f457a976f71c08c55040bbda4de51665d0d5f5be659db0ec4cf69a9119fe5、d3fc16966240aa30f848dd3dab17113fc9fe6f585c350d1bddf0f0a13471e542、3088ef9e445af0a4b0f21d08d75be17c2bd781750b07a5dee173976eb75158da。实际运行尚未开始。新增可选队列资源测量（只读本队列及子进程，1秒采样，下界）与完整小运行无损归档测量入口；普通375 passed、65 deselected（19.24s），Ruff/mypy155源文件通过；真实测量待执行。

eac6a1d已推送，Actions 45825347010、45825336016实际success。证据处理新增4096行分批Arrow导出/逐行QC、块哈希和标签临时SQLite索引（8MiB缓存），按站点查询且保留全局生命周期证据；成功/异常仅清理本次索引。Windows实际373 passed、65 deselected（18.03s），含10,003行末批篡改负测试、四类业务完整标签/证据与旧列表路径等值、输入重复/跨运行拒绝及异常清理；Ruff/format217文件、mypy152源文件、schema检查通过。真实原件复核与内存实测待执行，不能据此声称全流程常量内存或规模门禁通过。详见ADR0026。

8519edb已推送，Actions 45824019354、45824008181实际success。新冻结WSL普通测试361 passed、65 deselected（19.49s）；真实串行队列1 passed（350.84s），正常N09及区域A08两次运行全部通过自动采集/解析/Arrow/标签及独立QC，完成后resume未重复运行，8路工具丢包0。详见队列验证报告。固定12组独立配对复验已在同一冻结源启动，持久根`/var/lib/pvcomm/runs/v04d_pair_repeats_s1`，尚无完整结论。

新增可执行六类覆盖矩阵生成入口，预登记40次/类、唯一种子和任务，scale-10→scale-30→coverage三份合计240次；普通配置测试不计为实验通过。站点扩展复用V0.3生成器，保留原三站72组配置的聚合规范哈希。Windows实际365 passed、65 deselected（17.05s），Ruff/format214文件、mypy150源文件/schema检查通过。十/三十站真实异常尚未执行，待配对复验及规模门禁依次推进。

bade029冻结三项真实复验退出0：3 passed（642.53s），9个valid标签、invalid/uncertain均0、12份捕获工具丢包均0；区域全部失败、同区域部分失败、跨区域站点组的逐站业务结果及独立QC均通过。完整原件及首轮失败保留，报告见`docs/reports/2026-11-26-v04-grouped-maintenance.md`。

de1f849已推送，Actions 45822841513、45822831211实际success。其WSL普通测试实际5 failed、356 passed、65 deselected（22.14s）：队列记账单测使用/tmp的12,455,596,032字节tmpfs，低于真实生产存储预留要求。因此守卫未启动后续真实队列，不能记为队列实验失败或通过。仅对合成执行器单测固定足量磁盘fixture，显式低空间负测试仍覆盖真实门禁；不降低生产空间要求。Windows及WSL相关10项回归分别10 passed（0.89s/1.19s）。后续用新冻结目录继续验证队列。

## 独立校准完成及回顾性匹配

3ef4f83冻结实验完整退出0，六组12次运行通过原正常门禁及独立标签QC；阈值SHA256为276c634a7c9664208e0a9228a5778f87c8d1a78482021f85623b97b31c15e96d。按预冻结规则检查旧四组：有效4/4、业务对照4/4、统计匹配0/4，不改原件、不改阈值、不删除未匹配样本。详细报告见`docs/reports/2026-11-26-v04-similarity-calibration.md`。

7666306已推送并核验Actions 45816183448、45816175204为success；冻结至`/var/lib/pvcomm/sources/v04d_maintenance_s1`，WSL普通测试350 passed、64 deselected（19.46s）。三项分组维护真实实验执行中，持久目录`/var/lib/pvcomm/runs/v04d_maintenance_s1/experiments`，尚无最终通过结论。

### 分组维护首轮失败及修复（后续实际记录）

首轮pytest实际3 failed（650.32s）。区域全部失败及跨区域站点组的机制/数据/独立标签QC均通过，但末尾测试误要求没有故障的控制站也有故障恢复记录；已按原字段不适用契约修正测试，不放宽受影响站的恢复门禁。混合恢复则是实际机制失败：PV01连接OPEN迟到约66秒、没有相应恢复GI/完整遥测，PV02正常恢复，实验数据QC仍通过；不能把这次混合运行计为机制验收通过。

bade029修正启动顺序：实际RTU恢复启动后发布实验进程就绪标记，再由主站连接；依然受原15秒预算约束，不读取电气真值或未来反馈。旧原件保留，新冻结源及实验目录分别为`/var/lib/pvcomm/sources/v04d_maintenance_s2`、`/var/lib/pvcomm/runs/v04d_maintenance_s2`，三项真实复验执行中。7b85cfc验收聚合中的临时机制门禁遗漏已在bade029恢复，未使用其发布任何通过报告。bade029 Actions 45821147355、45821134130实际success。

队列代码及固定12组配对矩阵已建立，普通测试包含有限重试、取消/续跑、路径/哈希、并发锁、容量前置阻断和未匹配样本保留；真实队列、覆盖、吞吐仍未验收，不用CI代替真实运行。

冻结队列验证前复核：Windows普通测试361 passed、65 deselected（13.63s），Ruff/format208文件、mypy146源文件及schema检查退出0；后新增真实队列测试由lab标记隔离。全矩阵（含有限重试）留存预估及单次临时PDML下限均纳入存储前置检查，复用既有保留策略，不把下限冒充峰值。CLI在completed_with_failures时退出1。当前PR #1→#2→#3→#4→#5依次堆叠，均OPEN，#3～#5为Draft；未合并任何PR。

## 接续切片：分组维护代码冻结准备

- 统计规则冻结提交3ef4f83已推送；Actions 45812668204、45812656897实际success。冻结源码`/var/lib/pvcomm/sources/v04d_similarity_s1`，WSL普通测试332 passed、61 deselected（22.18s）。六组独立正常重复校准在`/var/lib/pvcomm/runs/v04d_similarity_s1/calibration`执行中，阈值尚未完成，不宣称统计相似性通过。
- 新增场景.2分组维护、逐站合法授权/STOPDT握手/信号及恢复；A08目标可为维护组子集。新增独立维护QC，连接、协议和业务恢复分别记录；旧场景.1哈希及v2核验路径保持兼容。ADR0023记录边界。没有重建运行器。
- Windows实际普通测试350 passed、64 deselected（14.48s），包含18项新维护用例及相关74项回归。首次静态检查发现测试闭包绑定和报告字典类型问题，已修正，Ruff/mypy139源文件/schema检查重跑退出0。三项真实分组维护实验尚未运行，待校准结束后串行执行，避免其他实验负载影响校准。此段为代码冻结准备，不算A08多站验收通过。

## 已执行

- 完整阅读 AGENTS.md、V1.3 1323 行；保留用户原始两份方案。
- 工具检查：Windows 11 10.0.26200 x64，PowerShell 7.6.9，uv 0.11.13，Node 24.14.0，pnpm 11.5.1，Git 2.52.0.windows.1，gh 2.102.0。系统 Python 3.13.5，uv 原有 3.10.20；`uv python install 3.11` 成功安装 3.11.15。
- gh 已登录 lxxkimwoaini，用户明确确认使用该账号创建私有 pvcomm-sim；同名仓库查询未发现目标。Git 提交身份已有配置，不重写身份。
- `uv pip install --python .venv/Scripts/python.exe c104 pvlib pandapower` 成功。Python 3.11.15 导入成功，c104=2.2.1、pvlib=0.16.1、pandapower=3.5.6。构造 c104.Client；地外辐照探针 1321.6235925714136 W/m²；单母线潮流 converged=True、vm_pu=[1.0]。这是兼容性探针，不是科研结果或 IEC 104 通信验证。
- WSL Ubuntu 26.04、内核 6.6.87.2、默认 root、Python 3.14.4、Docker client/server 29.5.2、ip/tc/make 可用；tcpdump/TShark/dumpcap/uv 未发现。未修改网络、安装 WSL 系统包或创建实验资源。
- `uv lock`、`uv sync --frozen --group protocol --group power` 退出 0，锁定 59 包。前端首次安装发现 esbuild 构建脚本需显式许可；限定允许 esbuild，继续验证。

## 本地验收（实际执行，退出 0）

| 命令 | 结果 |
|---|---|
| `uv lock --check` / `uv sync --frozen` | 锁文件有效；最终 60 个解析包，默认组 37 包，不依赖 c104/电力库 |
| `uv run --frozen python scripts/dev.py bootstrap` | uv/Node/pnpm 显示正确，Python 与 pnpm frozen 安装成功 |
| `uv run --frozen python scripts/dev.py check` | 总入口退出 0；含以下所有普通检查 |
| `uv run --frozen ruff check .` / `ruff format --check .` | 通过 |
| `uv run --frozen mypy` | 18 个源文件通过 strict 检查 |
| `uv run --frozen pytest -m "not lab"` | 49 passed，无 warning/skipped；不是实验网络验收 |
| Python schema 检查 / `pnpm --dir frontend types:check` | JSON schema/OpenAPI/TS 生成契约一致 |
| `pnpm --dir frontend lint` / `format:check` / `typecheck` | ESLint/Prettier/vue-tsc 通过 |
| `pnpm --dir frontend test` | 1 文件、3 项 Vitest 测试通过；合成 HTTP fixture 仅用于单元测试 |
| `pnpm --dir frontend build` | Vite 7.3.8 构建通过；JS 160.50 kB，CSS 366.03 kB（未压缩） |
| `pnpm --dir frontend exec playwright install chromium` | 本机 Chromium 159.0.8154.6 安装成功 |
| `pnpm --dir frontend test:e2e` | 1 项真实后端浏览器流程通过；覆盖合法/非法配置、结果失效、桌面与 390px 移动视口；未 mock 后端 |
| `uv run --frozen pvcomm validate-config --config configs/foundation.yaml` | valid=true；SHA256 `15e441b1026a506b8856d27f6fa8e022304deabf6c80752d56638a3c81e1089e`；不产生运行 |

CLI 的 7 个预留命令均由子进程测试实际返回 3，没有生成输出目录。`git check-ignore` 确认 data、outputs、PCAP、.env、pem、权重、node_modules、dist 被排除。Playwright 结束后检查 8000/5173 监听为空，服务已退出。

首轮检查发现并修复：mypy 不支持浮点 Literal（改等值范围校验）；ESLint JS 工具缺少 Node 全局导入；pnpm esbuild 脚本未授权（限定 allowBuilds）；Starlette 弃用 httpx（改用其支持的 httpx2）；移动端 420px 溢出（改 grid 最小宽度和错误文本断行）。错误展示改为字段级摘要，保留原始异常链且不回显完整用户输入。没有删除失败测试、屏蔽 warning 或降低断言。最终浏览器截图人工核查桌面与移动端，错误字段可读。

提交前补充并通过 Unicode/别名回归：无效 Unicode 的 CLI 输入和 JSON API 请求均返回校验错误；修复框架默认错误响应回显无效 Unicode 导致的 500。YAML 在构造阶段拒绝别名，避免合并展开绕过节点预算。Playwright 仅提示外部 NO_COLOR/FORCE_COLOR 环境冲突，不影响测试，未禁用检查。

`git diff --cached --check` 只报告两份用户原始方案前言的 6 处 Markdown 双空格硬换行；不改写用户资料。排除这两份原文后的新增工程 diff 检查退出 0。暂存文件最大 111644 字节；凭据/私钥模式扫描无匹配；无数据、捕获、构建或依赖目录入库。

## 当前实际交付

Python src 基础包、严格不可变配置与哈希、结构化 JSON 日志、UTC/单调时钟映射、CLI；FastAPI health/配置校验；Vue/Element Plus 工作台及真实校验交互；生成 schema/TS 类型；uv/pnpm 锁；跨平台开发命令、Makefile、非特权 CI。架构、数据字典、API、开发说明、ADR 与各阶段验收计划已写入 docs。

## 阶段验收与下一任务

V0.0 本地检查、暂存审查、私有仓库创建/推送/SHA 核验与远程 CI 全部通过。没有依赖用户补做的 GitHub 授权步骤。初始化提交在 main；后续功能进入独立分支，不自动合并未审核 PR。

下一任务为 V0.1 30 分钟正常运行门禁：在同一授权 WSL 回环实验环境执行 `configs/v0.1-lab-30m.yaml`，核对双端 PCAP、TShark 解析率、事件关联和资源清理。当前未创建 namespace/veth、未修改 tc、未连接外部地址；无需修改科研范围、参数、标签或划分规则。

本次用户授权安装已完成：WSL Ubuntu 安装 tcpdump 4.99.6、TShark/Dumpcap 4.6.4、libpcap 开发包、build-essential、pkg-config；uv 0.13.10；uv 管理 CPython 3.11.15。项目环境目标为 `.venv-wsl/`，尚未把 IEC 104 进程接入网络，也未创建 namespace/veth、修改 tc 或执行抓包实验。

安装后复核（2026-11-25，WSL Ubuntu）：`tcpdump -D` 列出 13 个接口，`dumpcap -D` 列出同一组接口；`tshark -G protocols` 识别 `iec60870_104`，字段查询可见 IEC 60870 解析器；`ip`/`tc`/`make` 可用。`.venv-wsl/bin/python` 成功导入 c104、pvlib 0.16.1、pandapower 3.5.6 和 pydantic 2.14.4。`.venv-wsl/bin/python -m pytest -q -m "not lab"`：49 passed in 5.78s；`.venv-wsl/bin/python -m pvcomm.cli validate-config --config configs/foundation.yaml`：`valid=true`，配置 SHA256 为 `15e441b1026a506b8856d27f6fa8e022304deabf6c80752d56638a3c81e1089e`。上述仅证明工具和 Python 依赖可用，不构成 V0.1 协议闭环验收。

远程核验：提交 `bec54cfec8618f06246d239a40cd6f5a5d41d02d` 已推送到 `origin/main`；GitHub Actions CI run `45544659528` 对该 SHA 实际 conclusion=success。

## V0.1 冒烟实际结果（2026-11-25）

- 新增 `src/pvcomm/protocol/c104_runtime.py`：使用 c104 2.2.1 建立 1 主站 + 3 RTU 的真实 TCP/IEC 104 回环通信；点表包含有功遥测 IOA 1001、已接受设定值 IOA 1006、运行状态 IOA 2001 和有功命令 IOA 3001。
- 新增 `src/pvcomm/scenario/v01_runner.py`、V0.1 严格配置、运行清单和 tcpdump 生命周期；端口 25041/25042/25043，公共地址 1/2/3。
- 冒烟命令：`wsl.exe bash -lc 'cd /mnt/e/project/pv && .venv-wsl/bin/python -m pytest -q -m lab'`，实际 `1 passed, 47 deselected in 22.79s`。
- 真实运行 `v01_smoke_001`：manifest `status=completed`；3 次总召唤，6 次主站命令（每站限发/解除各一次），6 次终端接受；双端原始 APDU 250 条；PCAP 约 20 KB，tcpdump 返回码 0。
- `tshark` 通过端口解码识别 `iec60870_104` 128 帧、`iec60870_asdu` 110 帧；`pvcomm parse --run-dir outputs/v01_smoke_001` 实际生成 `packets.jsonl` 127 行、`iec104_apdu.jsonl` 127 行、`iec104_objects.jsonl` 115 行（每次实际调度可能有 1 帧差异）。解析字段包含帧时间、方向、TCP 长度、APDU I/S/U 控制字段、类型、COT、CA、OA、IOA。
- 运行目录和 PCAP 在 `outputs/` 下，已被 Git 忽略；没有把原始 PCAP 或运行产物提交到仓库。

## 尚未实现/测量

独立 P0/P1 30 min 完整验收、断联/维护对照、正式 Parquet、独立 QC 和报文—日志精确关联、只读运行 Web 尚未完成。未以最近回调匹配估计替代正式 P99 指标。气象/潮流、标签/划分/特征属于后续阶段；本切片未执行故障注入或 NetEm。

## V0.1 证据完整性修正（2026-11-25，最新记录）

复核发现并修正：两份同一 lo 捕获被错误描述为双端证据；旧解析包/APDU 一对一、丢纳秒精度；终端真值进入 observed；记录器未同步；斜率把到达前时间计入新指令；tcpdump 无 readiness 和丢包统计。旧版 30 分钟记录仅保留为开发稳定性证据，不用于正式研究特征或阶段验收。

- 新增 `network/isolated.py` 与 `scenario/isolated_runner.py`：4 个本次拥有的 namespace、3 对内部 veth、主站和 3 RTU 独立进程；无默认路由，不修改宿主网络或 NAT；P0 位于主站，3 份 P1 各位于终端。
- 新增同步 `storage/events.py`：主站事件/原始回调进 observed，终端事件/原始回调及设备状态进 truth；统一 UTC/单调/逻辑时间映射和主站 available_at；命令发送、确认、反馈分别记录。
- 配置移至 `config/lab.py`，复用有限大小、重复键/别名防护；生成 `schemas/v01-lab.schema.json`。Q=0 kvar、U=0.4 kV 为显式协议测试默认值，不是电力模型结果。
- TShark PDML v2 保留全部包、独立 APDU、多对象和值/品质/重组引用，Decimal 精确转换纳秒。新输出在 `parsed/tshark-pdml-v2/` 原子提交，同版拒绝覆盖；旧文件保留。尚非正式 Parquet schema。
- tcpdump 以 listening 事件判定 readiness，持续读取 stderr，采用 immediate mode；清单保留捕获/过滤接收/内核丢包计数。进程失败、取消、清理错误不能标记 completed；QC 仍独立 pending。

实际验证：

| 命令/证据 | 结果 |
|---|---|
| `uv run --frozen pytest -q -m "not lab"` | 55 passed，3 deselected；含并发、观测隔离、斜率、重复键、多 APDU、多对象、时间精度回归 |
| `uv run --frozen mypy` | 37 个源文件通过 |
| Ruff lint/format | 检查通过；最终完整总入口结果见下方补记 |
| `uv run --frozen python scripts/generate_schemas.py --check` / `pnpm --dir frontend types:check` | 通过 |
| `PVCOMM_ALLOW_LAB=1 .venv-wsl/bin/python -m pytest -q -m lab`（WSL） | 3 passed，55 deselected，50.37s；回环、独立端点及取消清理 |
| namespace lab 路由/资源断言 | 宿主路由前后一致，本次 namespace 全部清理 |

保留的实际运行：

- `outputs/v01_normal_30m_001`（代码 3bb3a71）：单回环捕获约 1.1 MB，12,136 包；3 次显式总召唤、6 次命令及终端接受，真实计时约 1800 s。不是 P0/P1 验收。
- `outputs/v01_normal_30m_002`（代码 d6526c8）：两个 tcpdump 均在 lo，自然完成；PDML v2 读取 primary 得到 **11,772 包、6,118 APDU、5,446 对象、0 个缺 ASDU 的 I APDU**；primary SHA256 `195977d0771a8671ca2242987b1ecf0dfce896b19231fe1a7a16db63f1c75687`。此计数不等于 QC 解析率。
- `outputs/isolated_integrity_001/v01_smoke_001`：独立端点修正版开发冒烟；4 份真实 PCAP，内核丢包统计均为 0；primary **203 包、123 APDU、180 对象**；manifest 诚实记录 code_dirty=true。随后 3 项 lab 回归进一步核验 immediate mode 和取消路径。

开发纪律修正：初轮功能曾直接推送 main，且曾删除并重跑同名开发冒烟目录；不回写或隐藏该历史。本切片转至 `fix/v01-evidence-integrity`，后续拒绝覆盖运行目录、使用新输出根，提交 PR 审核，不自动合并。PCAP、日志、输出及依赖环境始终不入 Git。下一步先完成本切片 PR，再在审核后的冻结版本上执行独立端点 30 min、对照与 QC/只读 Web。

### 最终本地复核补记

- 复验原零丢包断言实际失败：`1 failed, 2 passed, 55 deselected in 50.93s`。P0 为 224 captured/231 received/7 dropped，三份 P1 均为 0 dropped。该次运行只说明进程完成，QC 不通过。失败输出及统计在此保留；pytest 的 `/tmp` 临时原始目录随后不可用，尝试复制失败，未伪造归档。后续实验测试显式使用全新的持久输出根。
- tcpdump 显式设置 16384 KiB 缓冲并记录 `buffer_size_kib`；保留零丢包断言。修复多进程日志 ID 缺端点角色造成的跨 RTU 重复，并增加普通回归。真实 TShark PDML 抽查确认 SQ/negative/test 字段实际使用 True/False。
- WSL 最终命令：`PVCOMM_ALLOW_LAB=1 .venv-wsl/bin/python -m pytest -q -m lab --basetemp=outputs/lab_integrity_buffer_001`，退出 0，**3 passed, 56 deselected in 50.60s**。该输出根为首次使用，后续不得重复作为 basetemp（pytest 会清空指定 basetemp）。独立端点 P0 捕获 232 包，三份 P1 分别为 76/77/79 包；四路 dropped=0、返回码 0；P0 SHA256 `c663f623b464c2039daf53be66574b0ae7c12136409ef01fc22a04b1d01e8e9d`。完整原始记录保留于该输出根，Git 忽略。
- `uv run --frozen python scripts/dev.py check` 最终退出 0：Ruff lint/format（50 文件）、strict mypy（37 源文件）、**56 passed / 3 lab deselected**、schema/OpenAPI/TS 一致性、ESLint/Prettier/vue-tsc、Vitest 3 项及 Vite 生产构建通过。此总入口不包含 Playwright；本轮浏览器验收由后续实际远程 CI 单独记录。
- 当前 V0.1 仍未验收：独立端点 30 min、计划维护/中断对照、日志—报文精确对齐及独立 QC、正式 Parquet、只读运行 Web 待实现/验证。本次没有正式异常标签、检测算法结果或电力模型验收。

### 修复分支与远程验证

- 代码提交 `5269d1e92cae7fdf2261cf6ab90b92ba003d25b0`，`fix: preserve independent IEC 104 evidence and causal records`；已推送 `origin/fix/v01-evidence-integrity`，`git ls-remote` 与本地 SHA 一致。
- 已创建 PR #1：https://github.com/lxxkimwoaini/pvcomm-sim/pull/1 ，base=main，head=fix/v01-evidence-integrity，状态 OPEN，未合并。仓库核验仍为 lxxkimwoaini/pvcomm-sim、PRIVATE、默认 main。
- 该代码 SHA 的 push CI `45564634514` 与 pull_request CI `45564679157` 均实际 conclusion=success。两次均含 Ubuntu/Windows Python 和 Frontend and browser 三个成功 job，真实后端 Playwright 流程通过；CI 不执行特权 lab。
- 本段是上述已完成运行的事后记录；随后仅文档提交的 SHA 不与代码测试 SHA 混称。暂存区检查与密钥模式扫描无匹配，无 outputs/data/PCAP/依赖环境入库，实验结束无本次 namespace 或 worker 残留。

## GitHub

V0.1 验收补齐启动：在 `feat/v01-acceptance` 上实施 `docs/plans/2026-11-25-v01-acceptance.md`。增加独立端点 2404 配置、实际协议参数记录和单站受控停止/恢复。普通回归 58 passed、3 lab deselected；Ruff/mypy（38 文件）通过。90 s 维护预检 `outputs/v01_pair_preflight_001/v01_case_001` 实际 completed，已观测停止、重连和恢复总召唤；该预检 code_dirty=true，不计入冻结版本正式验收。数据导出依赖 pyarrow 23.0.1 已由 uv 正常解析写入锁文件，后续单独验证。

仓库：https://github.com/lxxkimwoaini/pvcomm-sim 。所有者 lxxkimwoaini，visibility=PRIVATE，defaultBranchRef=main，viewerPermission=ADMIN。`gh repo create pvcomm-sim --private --source=. --remote=origin --push` 实际退出 0。

- 首次提交：`25bf8c4848d110f771af14cff20090fbefb377ea`，`chore: initialize PVComm research foundation`。
- `git remote -v`：fetch/push 均为 `https://github.com/lxxkimwoaini/pvcomm-sim.git`。
- `git ls-remote --heads origin main` 与首次本地 HEAD 均为上述 SHA；推送后 `git status -sb` 为 `main...origin/main`，工作区干净。
- GitHub CI run `45539355121`：https://github.com/lxxkimwoaini/pvcomm-sim/actions/runs/45539355121 ，实际 conclusion=success；Python (ubuntu-latest)、Python (windows-latest)、Frontend and browser 三个 job 全部 success。CI 检查的代码 SHA 为上述首次提交；本验收记录随后以仅文档提交入库，避免自引用尚未产生的本提交 SHA。
- `uv run --frozen python scripts/dev.py test-lab` 实际退出 3，提示实验 harness 尚未实现；不是通过或已执行特权测试。

## V0.1 验收补齐：独立 QC、Arrow 与 M2 Web（2026-11-25）

- 冻结运行提交 `0847def76bab3082f20e7535cb1b9f01c5589f42`。正常独立端点 1800s 运行在 15:10 启动，当前仍在进行，尚不标记整阶段通过。
- 新增独立 classic-PCAP/TCP 重组、完整 APDU 与 TShark 比对、双端与回调逐字节对应、P99、6条命令确认期限及功率反馈核验。新增可选 Arrow 六表、源/产物哈希与严格 schema 核验，CLI parse --parquet 和 qc，普通 CI 新增数据契约 job。
- 新增实际 M2 运行 API/Vue 工作台，因果纳秒游标、3站拓扑/曲线/事件/P0列表；服务端拒绝 Oracle、真值和任意路径。ADR0003记录证据边界、测试模型参数及关闭尾帧。
- Windows `scripts/dev.py check` 实际退出0：64 passed、6 deselected；Ruff、mypy46文件、schema/TS、ESLint/Prettier/vue-tsc、Vitest3项和构建通过。`data-test` 最终3 passed；首次新增测试发现列表子字段 item/element 的严格 schema 不一致，修复显式 element 后通过。
- 真实根 Playwright 最终2 passed/1 skipped：真实配置和保留 c104 数据流程通过，空态因真实模式跳过；含选择运行、原始数据比对、回放、390px、离线与恢复。首次点击隐藏 combobox 被可见标签遮挡，改为真实选择框外壳；移动图表 ResizeObserver 尚未完成时曾瞬时溢出，图表容器约束与等待可测尺寸后通过，未延长超时或强制点击。
- 维护 `v01_case_001` 与中断 `v01_case_002` completed，90s；P0分别620/611包、351/349完整APDU、578/574对象，解析率100%，4路内核丢包0。日志映射P99=6.045663/3.987475ms；每运行6条命令期限内确认与实际反馈，恢复核验通过。报告实际写入各自 qc/v01-evidence-v1，重复写拒绝。
- 维护首次全回调对应失败，经原始字节定位2条I和2条S是业务结束后的关闭尾部。ADR0003公开覆盖边界；全部帧仍留在解析分母和双端核验中，未声称全时段主站回调覆盖。
- 原两对照 manifest code_dirty=true，未改写；source-provenance旁证核对91个快照文件与Git blob完全一致，3份运行源配置与快照一致；archive SHA256=0daf969a550c75c511ee86a310fce2ec9a3b85b7515e20de1dc7bcfb761425d7。配对共享条件一致，保留group和source组审计；均仅开发证据，不创建正式划分。
- Vite实际构建JS约808kB，保留>500kB构建提示；尚无30站资源测试，属于V0.3范围。剩余：正常1800s解析/QC、Linux lab回归、远程CI和逐门禁总报告。

## V0.1 最终门禁（2026-11-25 15:40后）

- 真实独立端点1800s配置运行completed、code_dirty=false、cleanup_errors=[]，实际业务区间1799.997721735s；P0=11831包/6123完整APDU/10848对象，完整解析率100%，四路内核丢包0；三站各2041 APDU与P1/终端回调逐字节对账。
- 正常运行parse --parquet与qc均实际退出0；P99=4.325865ms、max=208.659407ms（极端点保留）；6命令确认期限/设定值与实际反馈通过；6表类型、行数、源/产物哈希通过。机器汇总保留在outputs/v01_frozen_acceptance_001/acceptance-v01.json，原始manifest不改写。
- WSL真协议lab回归3 passed/67 deselected，51.51s，输出outputs/v01_lab_acceptance_002；包括取消与清理。最终ip netns list为空、无worker残留；真实正常运行M2 API、最新功率及纳秒因果游标再次实测通过。
- 协议/对照冻结SHA0847def；QC/API/UI代码SHA60cdbae2c9ef533166952547f16ca950a47f2d76，已推送origin/feat/v01-acceptance。PR #2为OPEN、base=fix/v01-evidence-integrity，依赖PR #1，未合并。仓库仍PRIVATE、默认main。
- 60cdbae的push CI45569491739与PR CI45569549685实际success，均4个job全部success；普通CI64项、Arrow3项、Vitest3项、浏览器2 passed/1 skipped，真实证据用例只在本地授权数据模式运行。
- 逐门禁实测、指令和证据路径见docs/reports/2026-11-25-v01-acceptance.md。V0.1只完成协议开发验收，不代表正式物理模型、数据集或V0.4标签管线。下一任务：V0.2气象输入、物理参数与潮流模型设计和验证。此后仅文档提交单独记录，不混用代码测试SHA。

## 仓库可见性变更（2026-11-25）

用户明确要求改为公开仓库。核实当前账号 lxxkimwoaini 对目标仓库具有 ADMIN 权限后，`gh repo edit lxxkimwoaini/pvcomm-sim --visibility public --accept-visibility-change-consequences` 实际退出0；随后 `gh repo view` 核验 visibility=PUBLIC，地址 https://github.com/lxxkimwoaini/pvcomm-sim 。此前 PRIVATE 记录是历史状态。本次仅更新仓库设置和进度记录，diff检查通过，不涉及代码测试；未将既往CI结果算作本次文档提交的CI结果。

## V0.2 前置审查与关联修复（2026-11-25）

分支 feat/v02-power-cosimulation 从9b2de32堆叠，PR #1→#2均OPEN且未合并。计划 docs/plans/2026-11-25-v02.md、审查报告 docs/reports/2026-11-25-pr01-pr02-review.md、ADR0004。修复重复action任务ID、同值接受/反馈复用、跨任务/会话及时间边界；独立QC版本v01-evidence-v2，旧产物未改。

实际 Ruff退出0、mypy48文件通过；pytest -m "not lab and not data" 80 passed/6 deselected，专项22 passed。WSL对保留正常1800s/维护/中断执行新版qc_run，三份报告passed=true。新代码真实重复命令实验尚未执行，V0.2物理模块尚未实现；不重报V0.1长运行或本分支CI通过。

## V0.2物理实现及预检（2026-11-25）

已实施独立power模块：NASA POWER历史输入SHA/单位/缺测校验、pvlib POA/SAPM/PVWatts、设备P/Q/容量/斜率/运行状态、pandapower三站径向潮流；RTU经c104接受命令后才更新目标。真实端点、原六表Arrow、P0/P1和M2白名单保留。新增0.2配置、独立Oracle电气/潮流Arrow、重算QC和实际遥测曲线，包0.2.0.dev0明确开发版；Web不提交特权运行。

最初历史三天预检扩展为独立整月目录（data/nasa-power-huixian-202406-month），没有覆盖原输入。NASA POWER Hourly v2.10.5，MERRA2/SYN1DEG，规范化SHA72a8d6275ef89029b6b34e73d0cc68708ee749eef69dcf59abe65d0fe13346bd。非辉县现场实测，使用依据及版本见ADR0005；Oahu下载403/TLS失败，不宣称秒级云影验收。

预检001实际失败：drvfs替换IPC文件瞬时ENOENT，manifest=failed，解析拒绝未完成运行；原目录保留。改为单写者追加完整JSONL并回归部分尾行；完整坏行仍失败。预检002实际90s completed，新增电气425行、潮流57行，真实PCAP+六表+业务独立QC通过，code_dirty=true诚实保留，不作为冻结最终验收。Arrow初次导出发现pa.bool名称错误，修复为bool_并新增读回/源哈希/拒绝覆盖测试通过；已生成六表未重建。

实际普通测试91 passed/9 deselected，mypy60文件、Ruff通过；Arrow4 passed，科学2 passed（PVWatts独立公式、潮流符号/电压）；WSL真实V0.1回归3 passed/97 deselected，51.03s，持久outputs/v02_protocol_regression_001。总check最终前端结果及冻结三场景/重复同值命令/物理QC/UI还待记录。当前未宣布V0.2验收通过，不进入V0.3。

## V0.2 历史三场景冻结验证及模型扰动准备（2026-11-25）

- 代码 a4b7039ef2b9b657b67d7e408e6b8713ce045474，三份90s实时运行位于 outputs/v02_frozen_001，全部 completed、code_dirty=false、cleanup_errors=[]。晴朗/多云/小时边界 P0分别725/754/718包、363/378/363完整APDU、各987对象；解析率100%，四路捕获 dropped=0；日志映射P99分别50.007106/50.608219/45.546582ms。每运行9条不同task_id命令（各站限发、同值重复、解除），接受/确认/反馈与wire证据一对一通过。
- v02-power-v1逐份独立QC通过；物理各431行，潮流60/60/57行（20/20/19次三站求解），pvlib与pandapower全量重算通过。原六表Arrow及新增Oracle表读回/哈希通过。冻结源码archive SHA256=38e8ae14db516cea3d8d2b5e1af7731f73bea7754d6b9e2010a80306e180b2d7，本地source.tar不入库。旧报告/契约不覆写。
- c5c9464的CI45574379306实际success。b463e68的CI45577492912实际failure：遗漏提交三个配置，配置测试失败；补齐配置提交a4b7039后CI45577551377实际success，Ubuntu/Windows、Arrow、Physical models、Frontend/browser五job全部成功。没有把失败记录算作通过。
- 本地最新check退出0：普通93 passed/9 deselected、mypy60文件、Ruff、schema/TS、ESLint/Prettier/vue-tsc、Vitest3与build通过；data4 passed/98 deselected、power2 passed/100 deselected。Vite约810kB的构建提示保留。真实V0.2 API主站测点与原始接收日志对账通过，Playwright2 passed/1 skipped（真实模式跳过空态），截图保留 outputs/v02_frozen_001/web-evidence。
- 浏览器首次环境未同时设置PVCOMM_RUN_ROOT导致404，第二次点击隐藏的指标输入被组件外壳拦截；按trace修正为真实可见wrapper后通过，没有force或延长超时。未隐藏失败。
- Oahu新NLR入口可下载，但原站禁止再分发与OEDI许可标记冲突，未接入/再分发；ADR0005追加实情。增加明确的灰色光学层平流模型，测试Beer–Lambert衰减和边界；它是历史小时背景上的物理简化扰动，不是实测秒级云影。当前新增source_ghi/透过率的Oracle契约0.2-power-evidence.2及QC v02-power-v3，与旧证据分目录。新模型真实运行尚待执行，暂不声明V0.2总验收通过。

### 快速扰动核验的时间精度修正

云影001（7410fe7）与002（44adf12）均真实90s completed、协议QC通过，但独立物理QC v2/v3失败：ISO source_weather_ts微秒化后重算秒级光学层，GHI/POA出现约3.2e-5数值偏差。临时v4将模型/天气容差改为1e-4，003（76e73ad）通过；该放宽不作为最终验收依据。最终v5改用已保留model_mono_ns与clock_origin精确映射重算，源ISO时间仅检查1µs映射误差，物理/天气原1e-6容差恢复。原始证据和各版失败报告全部保留，最终v5结果另记。新增纳秒回放回归。此修正不改变运行物理轨迹、协议参数或标签。

## V0.2 最终三站开发门禁（2026-11-25）

最终代码/QC da7b5262c24e0ae5c991692b5cc0f8f23fd69f21；cloud_frozen_003运行代码76e73ad、code_dirty=false、completed、cleanup_errors=[]。独立v5在原1e-6天气/物理门槛下passed=true，pvlib及pandapower重算误差0，单调纳秒映射回归通过；此前临时放宽的v4不作为验收依据。P0=726包/363APDU/987对象，四路dropped=0，P99=61.827776ms，9条真实不同任务逐项闭环通过；电气431行、20次三站潮流全部收敛。历史晴朗/多云/小时边界三份v1报告及冻结代码保留。详细复现、SHA与失败记录见docs/reports/2026-11-25-v02-acceptance.md。

最终check退出0（94 passed/9 deselected、Ruff/mypy60/schema/前端质量/Vitest3/build）；data4 passed/99 deselected，power2 passed/101 deselected。云影真实浏览器2 passed/1 skipped（空态），逐值对账与移动回放通过。独立负测试副本故意越界后物理/QC源哈希拒绝，原始证据不改。ip netns list为空，没有实际worker残留。

远程仍为 https://github.com/lxxkimwoaini/pvcomm-sim 、lxxkimwoaini所有、PUBLIC、默认main。功能分支已推送；da7b526的CI45582627395实际success，Ubuntu/Windows Python、Arrow、Physical models、Frontend/browser五job全部success。76e73ad的CI45581377368因长行Ruff失败，最终已按原标准修复；不隐瞒失败。PR #1/#2保持OPEN且未合并。本阶段通过开发门禁，不代表正式研究参数冻结、现场校准、秒级实测云影或正式数据集发布。下一步按堆叠顺序审核PR，并确定后续校准/阶段范围；不自动进入30站或训练。

### V0.2 审核交付与远程核验

验收文档提交bfab4859ab2ede3975547d389e28bd2f79d07c7b已推送；其push CI45583409443及PR CI45583485587均实际success，各五job全部成功。草稿PR #3：https://github.com/lxxkimwoaini/pvcomm-sim/pull/3 ，OPEN、isDraft=true，base=feat/v01-acceptance、head=feat/v02-power-cosimulation；依赖#2、#2依赖#1，均未合并或代用户批准。git ls-remote与本地bfab485一致，工作区干净。全分支55文件路径/凭据模式检查及本地文档链接检查通过，无data/outputs/PCAP/Parquet/外部输入入库。此补记仅文档，不把上述代码/CI SHA混称为补记本身SHA。

## V0.3 启动与前置切片（2026-11-25）

读取AGENTS、V1.3、V0.2报告/进度及ADR0001–0005；基线e4e14b9，当前feat/v03-multisite。核查PR #1→#2→#3仍OPEN（#3 draft），不合并；远程PUBLIC和main不变。环境Git2.52、gh2.102、uv0.11.13、Python3.11.15、Node24.14、pnpm11.5，WSL抓包/命名空间与科学依赖可用。计划docs/plans/2026-11-25-v03.md，ADR0006记录场景屏障及增量读取。

新增严格0.3配置、配置驱动区域聚合/站点接入资源、通用馈线适配；尚未做规模验收。0.1/0.2原配置不改。修正IPC为最多128KiB尾读；M2投影采用只读observed的临时SQLite增量索引，每次只摄入完整新增行，Windows退出连接回归通过。新增宿主映射与场景起点分离，0.3初始化时气象逻辑固定0，主站/RTU准备后屏障启动1×。新增物理电压/热限/功率平衡/反向潮流/Q斜率/快照时序QC；电气越限不推断通信标签。事务保留严格成功标准，另报告拒绝/超时/缺反馈，不将失败当成功。

实际本地普通pytest106 passed/10 deselected，mypy69文件通过；Ruff检查/格式化执行后须最终检查；schema已生成0.3。初次新增SQLite测试揭示Windows退出句柄问题已修复；并站fixture的CA引用错误已修正，不调整验收门槛。真实断联120s回归已编写但此记录时尚未执行，V0.3未验收。下一步冻结代码后运行tests/lab/test_v03_prerequisites.py，持久化outputs，检查物理连续、恢复最新遥测、真实双端PCAP及独立QC；通过后方可扩大站点规模。

首轮冻结834a7c0真实120s断联实验：outputs/v03_prerequisite_001/test_physics_continues_without0/v03_03_disconnect_001，completed且code_dirty=false，物理持续/恢复最新值断言通过，独立QC失败于PV01终端回调少一个停止期间S帧；P0/P1报文一致且无工具丢包。失败报告prerequisite-qc.json保留，不计通过。增加rtu_stopping精确边界，QC v3单列停止调用内的入站控制帧；边界外/I帧仍拒绝的回归通过，详ADR0006。普通107 passed/10 deselected、Ruff/mypy69通过；WSL power2 passed/114 deselected。834a7c0 push CI45604695138五job实际success。下一轮独立冻结重验不覆盖001。

第二轮a15824f冻结三站断联：outputs/v03_prerequisite_002/test_physics_continues_without0/v03_03_disconnect_001，真实test1 passed，143.21s；completed/code_dirty=false/cleanup=[]，物理继续、云影变化、恢复最新遥测、独立协议/物理/Arrow全部通过。第一轮失败保留。下一切片增加空间平流、每站历史背景覆盖、独立馈线诊断、周期/死区上送、分站并行命令及区域分批容量/主站可观测资源分配，新增0.3规模配置/资源采样；普通113 passed/10 deselected、mypy73、Ruff通过，真实新功能尚待逐级验证。详ADR0007。

新增独立tick/空间模型/死区报告后的第三轮f9afe25真实三站断联test1 passed/146.28s，outputs/v03_prerequisite_003；仍为冻结code_dirty=false。三区独立聚合通信和物理QC通过。后续revision2增加通过真实通信进入M2的线路/变压器负载及入线功率点，保持revision1复现；普通113 passed、Ruff/mypy73通过。将基于独立冻结checkout进行3/10/20/30逐级测试，开发UI不得修改运行中的冻结源码。

e27c44b冻结checkout outputs/v03_source_s1，3站120s真实运行outputs/v03_scale_s1/v03_03_normal_001，completed/clean、全QC通过（2344完整APDU、2785包、2137对象）；10站120s completed且物理/调控闭环通过，但P0工具丢包54，独立协议QC失败，目录保留，不进入20站。规模脚本首尝试被PowerShell展开Bash变量，未产生运行证据；后续显式参数调用。新增ADR0008抓包原生Linux spool/核对哈希后归档，关闭V0.3 immediate模式，门槛不改；待冻结重验10站。普通113 passed/10 deselected，Ruff/mypy73通过。


### V0.3 工作台、正常设备操作及规模门禁跟踪

a2187a6十站第二轮120s全QC通过（outputs/v03_scale_s2/v03_10_normal_001），6830完整APDU、8009包、6250对象，11路dropped=0。二十站同冻结代码120s completed/clean/cleanup=[]且21路dropped=0，但日志对齐P99=164.241582ms（max310.274496ms）失败；outputs/v03_scale_s2/v03_20_normal_001保留，不进入30站。对照目录改用WSL持久Linux文件系统/var/lib/pvcomm/runs/v03_scale_s3，仅验证存储开销影响，结果待核验。a2187a6 push CI45610679904实际success。

工作台新增配置双拓扑、区域覆盖率/聚合、空间遥测、调控确认状态、原始回调统计、基础设施资源独立端点、100条联合游标分页及最多120点极值/首尾/缺口保留。M2不读truth补齐；新契约回归验证时间因果/并列事件分页/资源隔离/重复证据409及曲线峰值。新增显式正常本地enable操作，不改已接受设定值及connected/faulted；30站候选310s停机、330s恢复，由真实遥信上送，独立QC v03-power-v2保留旧报告。此功能真实验收尚待30站短运行。

普通检查已实际116 passed/10 deselected（新增设备操作单测后待最终总检）、mypy74文件、Ruff/schema、前端类型/Vitest3/build通过；Vite约817kB提示保留。发现并修复测试类型注解及package.json格式失败，没有降低检查。包更新0.3.0.dev0，README/CLI明确V0.3开发状态与未验收，不重标旧版本证据。PR #1/#2/#3仍OPEN、#3 draft，未合并。


二十站Linux持久目录对照a2187a6，/var/lib/pvcomm/runs/v03_scale_s3/v03_20_normal_001，120s completed/clean、全部QC通过：12849完整APDU=100%、21路dropped=0、日志P99=14.146801ms/max38.434775ms，cleanup=[]。后续规模验收使用同一Linux存储环境。普通最终117 passed/10 deselected、mypy77、Ruff通过。工作台首次10站浏览器失败定位为1s轮询频繁disabled关闭选择菜单；修正前台选择与后台轮询隔离、generation保护过期响应，重验结果另记。

真实10站浏览器复验2 passed/1 skipped（空态），逐值对账、物理指标切换、因果游标、桌面/移动与离线恢复通过。保留最初菜单关闭及忙时回放丢失失败记录，修复实际UI竞态。


工作台/正常操作提交55a2d1b已推送，CI45613146105实际success。冻结checkout=/var/lib/pvcomm/sources/v03-s4，30站360秒预检=/var/lib/pvcomm/runs/v03_scale_s4/v03_30_normal_001运行中。独立Web测量预检outputs/v03_web_preflight_002已实际完成off/live/replay 30秒负载流程（仅测量脚本预检，不替代1h门禁）：WSL localhost真实API、Windows Chromium/Vite，保留请求端到端时间/服务时间/字节、Linux API及Windows进程树CPU/内存、浏览器CDP指标和截图，无fatal错误。脚本尚需与最终冻结SHA一起正式运行。

新增正常设备状态变化触发潮流补算（不等待5秒周期），调度回归通过。普通119 passed/10 deselected、mypy79/Ruff/格式通过；WSL科学及Arrow6 passed/121 deselected；旧V0.1真实协议/隔离/取消清理回归3 passed/47.66s，持久目录/var/lib/pvcomm/runs/v03_legacy_regression_001。没有重报旧30分钟/90秒实验。当前仍未通过V0.3门禁。


30站360s预检55a2d1b全QC通过：/var/lib/pvcomm/runs/v03_scale_s4/v03_30_normal_001，41138完整APDU=100%、31路dropped=0、P99=3.335434ms/max56.908908ms，90命令正确认/接受/反馈独占证据通过，2次本地状态变化真实收到（8.683161/58.346122ms）。正常资源不足2044.4795kW明确保留；completed/clean/cleanup=[]。真实30站Web2 passed/1 skipped（空态），18.4秒真实M2/指标/回放/移动验证通过。

方案6.1正常链路补齐：新增每区域/站点可选双向NetEm，开发配置合计名义10/40/100ms、抖动3/8/20ms、显式分方向seed，0额外丢包；全部仿真假设，非现场参数。独立probe实际确认内核支持seed，自动清理。ADR0009记录版本/参数及按规模重验要求；QC升v03-power-v3单独目录。0.1/0.2不受影响。当前120普通passed、mypy79/Ruff/schema及前端检查实际通过，新增NetEm真实规模结果待记录，仍未通过1h门禁。


NetEm首轮三站4cea408运行completed，独立QC v3失败于重组归属帧（matched1090/2344），自动停止规模脚本；路径v03_scale_s5原始PCAP/解析/失败报告保留。定位独立TCP核验器未把补齐前序缺口的帧计入后序完整PDU的依赖时间，修复后续TCP在线因果边界，协议字段和packet_index严格对账不改。新增完整APDU乱序回归；版本v01-evidence-v4/v03-power-v4，待原证据重验。普通122 passed/10 deselected，mypy80、Ruff通过。新增NetEm读回错误seed拒绝回归，tc预检查移到创建运行目录前。V0.2原三站90秒新代码回归4cea408已真实completed，parse/Arrow/QC退出0，目录/var/lib/pvcomm/runs/v03_v02_regression_001/v02_clear_001，保留V0.2复现能力。

### NetEm逐级实测与生命周期修正

6e42aa9的CI45616151461实际success。新冻结源码`/var/lib/pvcomm/sources/v03-s6`对S5三站原始PCAP执行v4 QC，全部通过：2344完整APDU严格对账，0工具丢失，P99=3.970862ms/max426.785181ms；旧v3失败不覆盖。运行代码4cea408和核验代码6e42aa9分别记录。十站S6（120s）全部QC通过：6772完整APDU=100%、11路0drop、P99=73.565552ms/max1251.581420ms。二十站S6（120s）completed、物理及解析通过，但日志P99=860.012185ms/max2128.690613ms、PV15少一个入站S回调，独立QC失败；自动停止，不进入30站。

逐帧及c104 v2.2.1源码核对后，修正V0.3初始化/停止生命周期，详ADR0010；保留原V0.1/V0.2默认。新源码待实际逐级重验。测量脚本增加真实DOM游标/功率时间、近似绘制时间和干净代码要求，实时与回放年龄分开。预检003因重复辅助输出目录失败，记录保留；独立测量编号修正后004完成30秒真实off/live/replay，无fatal，不能作为一小时验收。Windows总check实际122普通测试、mypy80、Ruff/schema/前端质量/Vitest3/build通过；随后新增测量汇总4项单元测试通过，生命周期回归及最终总检另记。当前V0.3仍未通过。

生命周期修正后的Windows完整check退出0：129 passed/10 deselected、mypy81、Ruff/format/schema、前端ESLint（仍2条缩进warning）/Prettier/vue-tsc/Vitest3/build通过，Vite817kB提示保留。首次类型检查发现单元替身lambda依赖append返回值，改为显式返回bool后通过，未删测试。该普通check不计真实协议验收。

76a3d2c冻结源码`/var/lib/pvcomm/sources/v03-s7`逐级重验启动。三站120s全QC通过，P99=23.281709ms/max601.993079ms；正在十站。真实30站浏览器初轮等待选项超时，保留outputs/v03-prehour-e2e.log及失败上下文；改为先等待首次真实快照已显示、跟随按钮可用，再操作下拉框（不延长测试期限、不force点击），复验2 passed/1 skipped、22.2s。测量harness采用同一就绪边界。预检005真实30秒三时段完成、无errors，实际请求live9/replay2、API资源每阶段10样本，汇总明确acceptance=false（standalone且不足1h、无新实时功率），不冒充正式验收。

### 最终逐级与一小时实测、交付一致性修正

S7的3/10/20/30站全部QC通过，完整APDU分别2267/6654/12736/40855，解析率均100%；日志P99分别23.281709/3.845138/3.867107/3.788537ms，工具丢失均0、cleanup=[]。30站短运行含30秒Web预检006，不能把整个360s当无Web对照。76a3d2c的CI45618961711、29aa7e0的CI45619736287实际success，各五job成功。

最终冻结29aa7e0b17c094e13692166f2ddd7fcc62d01cb0，源码/var/lib/pvcomm/sources/v03-hour-s8。最终真实回归/var/lib/pvcomm/runs/v03_final_regression_s8：断联1 passed/138.17s；V0.1协议及清理3 passed/45.05s；V0.2 90s run/parse/Arrow/QC均退出0；科学与Arrow6 passed/133 deselected/9.21s。上述实验未并行运行命名空间任务。

一小时证据/var/lib/pvcomm/runs/v03_hour_s8/v03_30_normal_001，业务起点北京时间2026-11-25 21:22:08.701296625，实际3599.999549616s、completed/clean/cleanup=[]。run墙钟3637.690s（含初始化/停止），parse235.614s、独立QC223.299s、性能汇总0.632s，均退出0。333021完整APDU全部匹配；31路捕获及66个NetEm qdisc丢失0；P99=3.747593ms/max476.711026ms；90命令全部accepted_complete，物理108664样本、740次三馈线潮流/22200站点行全量重算误差0。Web三阶段真实完成，1197实时请求、238回放请求均200；9550新功率显示样本P95=1469ms/P99=1555ms/max2601ms，performance-report.web_measurement.passed=true。

备份outputs/v03_hour_s8_backup共394文件、1390074210字节，复制文件逐一与原件SHA256一致，原件保留；备份清单与冻结源码tar同目录。冻结源码tar SHA256=a24c40860d717bc242e13b8924367a25eda69ff4cb5034ac2dc88315594ad7e5。正式数据集尚未发布，不将不同输出根的同名开发run_id混合。

交付检查发现Health.stage及API/架构文档仍为V0.2，修正为V0.3-development并重新生成OpenAPI/TS、同步契约和UI测试；冻结运行源码未改。完整check退出0：129 passed/10 deselected，mypy81、Ruff/format/schema/前端质量/Vitest3/build通过，保留2条HTML缩进warning和817kB构建提示。最终一小时历史UI初两次综合测试触及默认30s总限：日志outputs/v03-final-real-e2e.log及-002.log，失败上下文分别复制outputs/v03-final-ui-failure-001/002。测试改为一次站点/IOA索引和每曲线聚合不匹配点断言，仍核对全部显示点，不改30s或断言语义；003实际2 passed/1 skipped、26.3s，其中真实数据操作23.4s、27183点核对。最后web-test再次退出0。该测试修正不改生产业务。最终详细报告与远程交付核验随后补齐，不进入V0.4。

### V0.3开发验收结论与资源估算

V0.3开发门禁通过，详见docs/reports/2026-11-25-v03-acceptance.md；README、计划、API/架构/数据字典及开发指南已同步。交付一致性修正提交f157172334b3962b79982984429d6b32beb7b5e6已推送，其CI45636936098实际success、五job成功；一小时运行/QC/性能仍明确归属29aa7e0，不冒称f157172实跑。PR #1→#2→#3仍OPEN、#3 draft，未合并。

三时段仿真单核CPU均值47.787/43.997/43.398%，RSS最大6.115/6.197/6.275GiB；Linux API CPU均值实时40.605/回放7.479%、RSS最大122.527/124.953MiB，Windows测量子树CPU均值32.533/10.215%、WorkingSet最大1.248/1.279GiB，共享页会重复计。三时段为顺序工程诊断，不能作随机因果结论。电气间隔各站P99最大1005.623ms、最长1027.296ms；求解周期P95=61.138ms/max113.787ms。母线0.999745–1.008135pu、线路17.596%/变压器33.961%最大；P/Q平衡误差最大1.221214e-5kW/1.178254e-5kvar，快照跨度1004.846ms/龄期1105.074ms最大，无无效或电气越限，反送作为工况保留。

保留数据1383250188B/h，其中PCAP129133060B、Parquet50170860B；按720×1.5约1.494TB（备份另计）。解析临时PDML观测为11275084964B，成功后既有流程清理，峰值空间另预留；没有将该单文件值冒充全流程磁盘峰值。720个同负载一小时单元串行连同实测初始化/解析/QC线性约819.45h；8实例90h未测，不承诺。现有C/E空闲不足正式数据与备份需求；现场校准、并发验证、正式参数冻结、720h批量、V0.4/训练均未开展。

### V0.3远程审核交付核验

验收文档提交8bc6489b6060ed1576710feb61702088a846bfc6已推送，git ls-remote与本地SHA一致；push CI45638703911及pull_request CI45638866871均实际success，Ubuntu/Windows Python、Arrow、Physical models、Frontend/browser五job全部成功。草稿PR #4：https://github.com/lxxkimwoaini/pvcomm-sim/pull/4 ，OPEN/isDraft=true，base=feat/v02-power-cosimulation，head=feat/v03-multisite。22:55北京时间复核#1→#2→#3→#4仍全OPEN，#3/#4 draft，未自动合并或改写历史；远程仍为lxxkimwoaini/pvcomm-sim、PUBLIC、默认main。

交付检查：29份Markdown的22个本地文件链接无断链，CLI实际版本0.3.0.dev0、30站配置校验退出0，diff检查通过，变更路径无data/outputs/PCAP/Parquet，非忽略项目文件未发现高风险凭据模式。本机8000/5173无监听；WSL实验namespace列表为空，宿主两个Docker网桥veth不属于本次资源，已保留。所有复制证据原件仍在，最终成功UI证据另存outputs/v03-final-ui-passed-003。此补记仅文档，不把8bc6489的CI结果混称为补记本身CI；最终分支CI以远程实际状态及交付回复为准。


## V0.4a 前置修复（2026-11-26，验证中）

基线5c406666e31e6edb3268e2be041ec9aa881ed26d，当前feat/v04-scenarios。已阅读AGENTS、V1.3、V0.3报告和ADR，新增分阶段计划2026-11-26-v04及ADR0011/0012。gh账号lxxkimwoaini，PUBLIC、main保留既有授权；PR #1 main←fix/v01-evidence-integrity，#2 ←feat/v01-acceptance，#3 ←feat/v02-power-cosimulation，#4 ←feat/v03-multisite，均OPEN，#3/#4 draft，未合并。

实现候选：实验完整性/质量与默认正常QC分离；真实ACT_CON与transmit结果分离、超时会话隔离；缺测/过期/品质无效按站排除且后续任务继续；旧气象契约冻结，新离线来源描述符校验日期/位置/产品/许可快照/哈希；逐值Arrow读回与原JSONL比对；保留原件的无损gzip及只读预算；M2品质与真实结果显示。包/Health/生成契约同步0.4开发状态，不声称完成场景库或标签。

初次普通总检148 passed/12 deselected，Ruff/mypy88/schema通过，前端Prettier失败，已修正当前Vue文件。WSL科学/数据全量155 passed/5 deselected、26.89s。新增来源完整性、全缺测、无效品质等回归后首次156项检查出现4失败：两项新fixture误读空调度、schema未重新生成、旧timeout fixture实际仍有有效线上ACK。已修正fixture并新增“有ACK但缺回调为证据不完整”负测试，未放宽业务门槛。最终静态/普通/Web检查及真实冻结实验结果将在后文追加。

新三站210s真实配置v0.4a-prerequisite.yaml将验证PV01维护缺测排除、PV02正常停机后合法拒绝、PV03和后续任务继续；独立协议fixture将实测不回复、超时隔离及其他站成功。当前均未执行，未标记通过。六类P0正式异常、故障核验、自动标签、配对/覆盖报告、场景表单队列仍未完成。原始历史输入与既有运行证据未删除，未生成720h或训练模型。

冻结候选前最终检查：完整`uv run --frozen python scripts/dev.py check`退出0，158 passed/13 deselected，mypy88文件，Ruff/format/schema/TS/ESLint/Prettier/vue-tsc/Vitest3/build通过；保留既有2条HTML缩进warning及817.61kB构建提示。WSL `pytest -q -m "not lab"`为165 passed/6 deselected、14.90s，含科学/Arrow。真实本机API的Playwright为2 passed/1 skipped、4.4s，跳过需实际运行数据的回放项，不能算实验验收。准备以本次候选提交创建原生Linux干净源码worktree，使用新持久输出执行lab；未与其他namespace运行并行。

冻结候选2f152d9已普通push，CI待实际查询。首轮v04a_s1的顶层data符号链接被git报告为未跟踪，manifest正确记录dirty；该运行完整保留但不用于验收。下轮改为实体data目录内的忽略输入链接，不修改原始输入或运行中的源码。等待期间独立复核修复：非有限遥测写null且quality_valid=false，防止allow_nan=False日志失败；被后续命令截短的执行窗不生成反馈缺失标签。对应45项回归及mypy88/Ruff通过。旧反馈缺失fixture含5s后续命令，应拆为完整10s无取代事务；新测试保留取代情况下的incomplete_or_ambiguous，不放宽期限。真实NASA新接口验证valid=true，原hash不变；V0.3备份只读storage-audit退出0，结果在outputs/v04a-v03-storage-audit.json。

首轮真实v04a_s1结束：2 failed/230.42s，三站运行completed但dirty不能验收；协议fixture发现c104浮点点值拒绝Python int(10)。应用接口现将有限非负目标规范为float，真实确认逻辑未改；回归断言原生float并保留真实故障测试。首轮原始PCAP/事件/失败日志保留，namespace已清理。实体data目录的干净4b23363源码已启动v04a_s2三站复验；不会把s1或尚未运行的类型修复算通过。2f152d9的push CI45741394907实际success、五job通过，不等同于后续提交CI。

v04a_s2实际2 failed/237.34s。三站clean/completed，真实缺测排除、1次否定确认及4次成功事务均满足，物理/解析/工具丢包/时间对齐通过；独立端点QC因PV01缺一个S回调失败。定位P1到达时间在server.stop结束后14.889ms，不能扩大QC尾部豁免。新增ADR0013：仅已授权V0.3计划维护先由主站真实STOPDT→OPEN_MUTED→disconnect→CLOSED，然后控制器才暂停RTU；物理持续，非计划故障不走该握手，0.1/0.2不变。161项普通测试、mypy88和Ruff通过，待新冻结实跑。第二项旧整数fixture失败仍由72e56a0修复，其独立v04a_s3/silent已实际1 passed/1 deselected/3.97s，确认超时3.000302849s、同会话隔离、其他站成功且clean，属于真实协议fixture而非正式A05标签验收。72e56a0 push CI45741724275五job成功。

当前代码真实浏览器回放既有30站小时证据：2 passed/1 skipped、25.6s，核对27183显示点，结果保存在outputs/v04a-real-ui-s1；无mock。资源日志原件2332442B，无损gzip149953B，解压和源SHA256均37d131a09865f69fda29b33e25450790be9acffbb3bf3174627a397990624f69，源复查相同且保留；归档只在outputs/v04a-verified-resource-archive。

v04a_s4冻结32f93f1前置真实2 passed/238.41s：三站clean/completed/cleanup=[]；PV01缺测排除、PV02实际否定确认、PV03及后续任务继续；实验完整性/数据质量通过、正常业务回归按预期false。2480/2480完整APDU、P99=3.722319ms/max5.012098ms、工具和12路qdisc丢失0；656物理样本通过。独立silent确认超时3.000395088s、同会话隔离、其他站成功。WSL科学/Arrow全量168 passed/6 deselected/32.48s。32f93f1 push CI45742721693五job实际success。

同冻结旧版回归实际1 failed/3 passed/193.29s：V0.1回环、独立端点及取消清理通过，V0.3断联物理连续和恢复最新状态通过，但严格独立端点QC失败。PV02/PV03的P1原始PCAP缺最终3条控制帧；P0和终端raw均有。tcpdump分别captured866/received875、captured783/received792，kernel drop0。失败目录/var/lib/pvcomm/runs/v04a_s4/legacy完整保留，未放宽门槛。ADR0014新增端点结束后有界统计确认的buffer排空，最终统计使用末组；旧即时抓包路径不变。真实ICMP缓冲尾包预检1 passed/3.56s（三次往返），目录/var/lib/pvcomm/runs/v04a_capture_preflight_001；该fixture不是正式IEC104实验。新冻结旧配置及V0.4a重验尚待执行，不能宣布V0.4a整体通过。

缓冲排空候选完整check退出0：162 passed/14 deselected、mypy90、Ruff/format/schema/TS、前端ESLint/Prettier/vue-tsc/Vitest3/build均通过；保留既有2条缩进warning与817.61kB包提示。该结果不替代新的真实兼容验收。

67ee2ef冻结v04a_s5旧回归实际1 failed/4 passed、67.67s。V0.3启动时暴露原有master.ready存在性与write_text内容发布竞态，读取空串报ValueError，未进入完整业务实验；manifest如实failed、保留证据。四路捕获排空均complete、captured=received、kernel drop0；真实尾包fixture及旧协议三项通过。改为同目录临时文件关闭后原子rename发布业务起点，新增阻塞半写入的并发回归（1 passed），不能用重试sleep吞掉无效值。67ee2ef push CI45744263481五job实际success。新冻结完整真实兼容重验仍待执行。

### V0.4a最终前置验收通过（限定范围）

冻结097a616bc19ad7204c34aaa4ff25f9cc011ae485，原生源码/var/lib/pvcomm/sources/v04a_s6，新持久证据/var/lib/pvcomm/runs/v04a_s6；全部manifest clean、completed、cleanup=[]。旧真实回归5 passed/188.19s：V0.3断联2109/2109完整APDU、P99=1.868130ms/max2.793382ms、9个accepted_complete；独立端点/回调对应、物理连续/恢复新状态、Arrow/潮流及四路缓冲排空全部通过。旧V0.1真实回环、独立端点、取消清理及ICMP尾包fixture也通过。未重跑1h/30min正式门禁，不把短兼容回归冒称整套旧版本重新验收。

同冻结V0.4a前置2 passed/237.40s：2528/2528完整APDU、100%、不完整0、P99=3.748478ms/max4.084588ms；P0/3份P1捕获和12路qdisc丢失0，独立回调/字节一致。4个accepted_complete+1 rejected，PV01 stale被排除，PV02真实否定确认，PV03及后续任务继续；657物理样本、来源/重算/Arrow/快照/平衡通过。run_integrity/data_quality=true，normal_regression=false保留真实正常回归结果。silent协议fixture确认超时3.000455484s、同会话隔离、另一站成功；fixture不当作正式A05或双端故障验收。

同冻结旧V0.2晴天90s CLI run→parse --parquet→默认严格QC均退出0；462/462完整APDU、工具丢失0、P99=11.492783ms/max12.092638ms、9次事务完整。WSL科学/Arrow全量170 passed/7 deselected/12.56s；Windows最新普通163 passed/14 deselected及Ruff/format/mypy91通过。完整前端/schema检查和真实小时M2回放结果见此前记录，本轮抓包/IPC修复未改前端。097a616 push CI45744568239五job实际success。最终namespace为空，旧失败PCAP与运行目录均保留。

README旧“V0.4尚未开展”及开发指南过期QC版本已修正，新增完整V0.4a报告docs/reports/2026-11-26-v04a-acceptance.md，并细化V0.4b正常场景计划。当前仅前置修复/兼容门禁通过：故障施加和标签质量仍not_evaluated，N01–N10、六类P0、配对/正式标签/UI任务队列及最终四报告未完成。下一任务按V0.4b计划实现配置驱动业务时序，先验证无调控正常背景，再逐类三站真实覆盖，不直接展开正式720h或训练。仓库仍https://github.com/lxxkimwoaini/pvcomm-sim、lxxkimwoaini、PUBLIC、默认main；PR #1–#4堆叠OPEN不合并。最新交付提交/推送及CI以实际远程核验为准。

### V0.4a远程交付核验

验收文档提交ac4ed18c852ad581637c6f569fe8a348f2cc2f0f已push，git ls-remote与本地一致；push CI45745825098及pull_request CI45745834313实际success，五job均成功。草稿PR #5：https://github.com/lxxkimwoaini/pvcomm-sim/pull/5 ，OPEN/isDraft=true，base=feat/v03-multisite，head=feat/v04-scenarios。PR #1→#2→#3→#4→#5正确堆叠，均未合并。源代码冻结和真实验收仍归属097a616，不将文档提交冒称实跑。交付检查25个本地Markdown链接无断链、无data/outputs/PCAP/Parquet/密钥路径进入提交，CLI实际0.4.0.dev0，工作区只有本次文档补记；最终分支CI以远程实际结果和交付回复为准。新增仅文档补记不会修改冻结实验或旧证据。


## V0.4b显式调度候选（2026-11-26）

继续feat/v04-scenarios，基线1599f928，工作区初始干净；AGENTS、V1.3相关契约、进度、V0.4a最终报告及ADR0011/0012已核对。PR #1→#2→#3→#4→#5仍OPEN，#3–#5 draft，未合并。工具Git2.52.0、gh2.102.0、uv0.11.13、Python3.11.15（Windows/WSL）、Node24.14.0、pnpm11.5.1可用，gh实际账号lxxkimwoaini；WSL以root运行授权隔离实验，namespace初始为空，Linux卷可用约907GiB（动态磁盘数值不是宿主真实空闲承诺）。

新增ADR0015和0.4-scenario.1组合契约，显式空调度、确定性时序、单站/子集分配/总召唤、新CLI入口和诊断侧完整计划；保留旧run、配置和QC门槛。正常维护的恢复召唤在独立维护任务内及时执行，避免被后续业务计划阻塞；旧路径不变。新增场景独立QC和N01–N10小规模开发模板，尚未把模板声明为真实覆盖或正式标签。

当前16项新增调度/因果/证据负测试通过，普通全量先前176 passed/14 deselected（随后新增3项单元及21项lab待最终总检），mypy98文件与Ruff通过。已实际以归档输入/pvlib核对日出日落候选：2024-06-23日出21:12:31 UTC，2024-06-24日落11:42:03 UTC，取120秒场景跨越该模型几何边界；小时背景不冒称秒级实测。下一步冻结clean候选、三站逐类两变体真实运行、原始证据保留、解析/Arrow/独立QC；任何失败停止后续批次。V0.4b当前未验收，六类异常/正式标签/配对/UI队列未开展，本次不生成720h或训练。

候选最终普通总检 `uv run --frozen python scripts/dev.py check` 实际退出0：179 passed/35 deselected，mypy98文件，Ruff/format/schema/前端生成类型、ESLint/Prettier/vue-tsc/Vitest3/build通过。保留既有2条HTML缩进warning和817.61kB包提示。真实21项正常场景尚未运行，普通通过不替代实际验收。

首轮冻结dfa09aa已push，push CI45748744637实际success；WSL科学/Arrow186 passed/28 deselected、11.62s。原生源码/var/lib/pvcomm/sources/v04b_s1，证据/var/lib/pvcomm/runs/v04b_s1。代码复核发现缓存先于available_at记录发布的并发因果窗口，故主动SIGINT终止首轮真实批次；pytest退出2、130.82s、no tests ran（没有完整通过用例），原始部分运行保留，不当作验收。修正为同一观测锁内先记录再发布缓存，写入失败不暴露未记录值；新增并发及I/O失败负测试，39项相关测试通过、mypy98通过。下一轮将冻结新提交完整重跑。

新冻结4ab3fc5在/var/lib/pvcomm/sources/v04b_s2顺序运行21项真实正常场景，证据/var/lib/pvcomm/runs/v04b_s2；截至本次记录N01两变体、N02夜间/日出及首个N03共5项已通过，后续仍在运行，不预报最终结论。4ab3fc5 push CI45749164612和PR CI45749169821均实际success。普通最终181 passed/35 deselected，Ruff/format/mypy98通过。

独立审查修正开发模板来源组：V1.3 §14.1要求同一原始气象日期跨场景共同分组，不能将模板N代码或种子当分区边界。新模板按NASA来源哈希+UTC日期产生source_group_id，18项相关回归通过；当前4ab3fc5冻结物理/协议实验不修改，原始模板ID保留，覆盖报告将另给共同来源映射。本阶段没有生成任何训练/验证/测试划分。此元数据修正不改变调度、随机种子、气象、电气或通信行为。

正常调度QC复核补齐严格P0/P1字节对应门禁：实验质量profile允许故障的跨端差异作为通信影响，但正常profile不得继承这一放行条件。新v04-normal-schedule-v2保留v1文件并记录运行代码和核验代码SHA/dirty；新增负测试证明“有效异常实验”不能自动通过正常通信核验。19项相关测试和mypy98通过；原始实验仍冻结4ab3fc5，完成后用新冻结QC重验，不篡改旧报告或PCAP。

真实UUID场景回放检查修正：浏览器测试按实际收到的1008遥测判定电力曲线能力，不再按run_id的v02_/v03_前缀跳过。使用N03-1已完成原件的逐文件SHA256一致副本（80文件、7,699,260B，原件保留），Playwright实际2 passed/1 skipped、5.5s，核对1380个显示点并执行辐照度/并网点电压、因果游标、移动布局和离线恢复；仅空态用例按真实数据模式跳过。证据outputs/v04b-real-ui-passed，复制清单outputs/v04b-ui-evidence/copy-hashes.json。单文件ESLint/Prettier/vue-tsc退出0。此前最终f48d114完整check实际182 passed/35 deselected、mypy98、前端Vitest3/build通过，保留既有警告。正常场景批次仍在运行，不能据此宣布V0.4b通过。

浏览器能力判定复核补充：API为未接入的测量也保留空series，故1008必须有非空实际接收点才启用物理曲线断言。修正后旧V0.1真实副本（50文件、530388B，逐文件哈希一致）Playwright 2 passed/1 skipped、4.5s，111点；UUID N03再验2 passed/1 skipped、5.3s，1380点并实际进入电气曲线分支。证据outputs/v04b-real-ui-v01-passed和v04b-real-ui-uuid-final；空态skip不计实测通过。e8ec399的push CI45752509472及PR CI45752519663实际success，不等同于本次补充提交的CI。

V0.4b第二轮18/21项真实用例已完成（N01–N09各两个变体），尚待N10及额外日落和最终v2重验；不预报最终验收。新增下一切片设计docs/plans/2026-11-26-v04c-single-faults.md，明确六类P0的候选强度、资源作用位置、读回/撤销、故障与数据质量分离及逐项真实门禁，尚未实施六类故障。修正数据字典将旧QC版本明确标为历史，当前版本不变。1465267的push CI45752877763及PR CI45752883505实际success。当前正常覆盖报告仍在整理，不作为已完成交付。

V0.4b真实批次已实际结束：21 passed/2907.66s、退出0；N01–N10各两个变体，另含N02日落。全部原始manifest clean/completed/cleanup=[]、v1 QC通过。开始使用独立f48d114源码对原件生成v2严格QC并顺序执行兼容回归；该重验尚在进行，不提前宣布V0.4b通过。

真实截图复核修正两项生产UI一致性：页眉阶段由后端health.stage提供，跟随最新时滑块及秒数同步实际快照游标；不改API、观测数据或仿真逻辑。新增浏览器断言验证页眉与游标，真实UUID回放2 passed/1 skipped、5.3s、1380点；旧V0.1回放2 passed/1 skipped、4.5s、111点，证据outputs/v04b-ui-stage-cursor-uuid和-v01。web-test与web-build均退出0、Vitest3通过；仅保留既有2条缩进warning及新构建817.73kB提示。首轮新增Tag换行warning已修正，最终无新增warning。

最新UI修正另对原30站/1小时真实证据备份执行回归：Playwright 2 passed/1 skipped、25.0s，核对27183个显示点，页眉/实际游标及电气曲线断言通过；证据outputs/v04b-ui-stage-cursor-30site。该结果是只读历史回放兼容性，不冒称重新运行30站1小时。251c881的push CI45754356008及PR CI45754360861实际success。

### V0.4b三站正常场景开发验收通过

真实批次21 passed/2907.66s，运行4ab3fc58485bb010acd0887c53a1c7270ec890ea clean，证据/var/lib/pvcomm/runs/v04b_s2。最终f48d114048d48650533e8aac7d40646144be724d源码逐项生成v04-normal-schedule-v2，21份全部通过：26132/26132完整APDU、解析100%、工具drop0、日志P99最大3.840095ms；14事务=12 accepted_complete+2 rejected，任务起点最大迟到1ms，8306物理样本通过。全部manifest completed/clean/cleanup=[]；旧normal_regression=false保留。21份保留127517958B、PCAP10479522B、Parquet4899784B，失败首轮和副本另计；4个原始日期共同来源组映射已写覆盖报告，没有执行数据集划分。

同f48d114最终真实回归顺序完成：旧协议/断联/取消/尾包5 passed/185.35s（V0.3 2131/2131 APDU、P99=2.720530ms）；V0.4a降级2 passed/235.15s（2527/2527、P99=3.813604ms），silent超时3.000418187s、同会话隔离、另一站accepted。旧V0.2 90s CLI run/parse/Arrow/默认QC均退出0，453/453、P99=5.696731ms。新CLI validate-scenario/run-scenario/parse/Arrow/schedule-QC均退出0，额外run_936bfe63db414081bfb028905b55b4be、1117/1117、P99=3.662255ms；默认唯一ID、新共同来源组、空调度无命令均验证。根/var/lib/pvcomm/runs/v04b_final包含全部日志/命令/耗时/证据，最终namespace实际为空；没有并行namespace实验。WSL科学/Arrow189 passed/28 deselected、11.79s，Windows完整182 passed/35 deselected及相关前端检查、三类真实UI回放通过（具体冻结归属见报告）。

报告docs/reports/2026-11-26-v04b-normal-coverage.md已补齐21个run_id、原/共同来源映射、SHA、CLI复现、旧版兼容、失败保留、存储及未完成项；README和阶段计划同步。V0.4b仅三站正常开发门禁通过；六类P0、配对/正式标签、场景表单/队列/标签页面、多站与30站复验仍待V0.4c–f；未进入720h或训练、未做现场高频校准。当前远程仍为https://github.com/lxxkimwoaini/pvcomm-sim，lxxkimwoaini、PUBLIC、默认main；PR #1→#2→#3→#4→#5均OPEN，#3–#5 draft，不合并。最后已验证的源代码交付为251c881，push CI45754356008及PR CI45754360861 success；本次验收文档的提交/推送/CI以随后实际远程核验为准，不把前一提交CI当作后一提交结果。

### V0.4b交付收尾核验

验收文档提交00914b1c8bc82008f5a43892a4118048fd1a8347已实际push，git ls-remote与本地一致。pull_request CI45756164645五job均success；push CI45756156864在本次补记时四job success、前端安装浏览器依赖仍in_progress，不冒称全部通过，最终状态另以实际查询为准。草稿PR #5已更新标题和正文为V0.4a/b实际实现及验收范围，仍OPEN/isDraft=true，base=feat/v03-multisite、head=feat/v04-scenarios；PR #1→#2→#3→#4→#5堆叠关系核对正确，全部未合并。仓库lxxkimwoaini/pvcomm-sim仍PUBLIC、默认main。

修正覆盖报告末尾多余空行，git diff --check退出0。只读文档核验实际退出0：21个run_id均在覆盖报告，指标文件SHA256=700d7d5ec36dcb0c14b72f498be2ff223a378f9d856a1ecf16e0d6196e11f45b匹配，22个本地Markdown链接有效；未重跑或修改真实运行。本次仅文档收尾，先前运行/核验/UI冻结归属不变。下一任务仍为V0.4c真实单故障机制，正式标签、配对及后续多站验收尚未完成。本次补记提交的push/CI最终结果在交付时独立核验。


## V0.4c A01候选实施（2026-11-26）

从feat/v04-scenarios的231671237c2978e7934b26b48a373962ec795f9d继续，初始工作区干净；该基线实际push CI45756607836和PR CI45756612798五job均success，最终核验记录outputs/v04b-delivery-2316712.json。重新核对AGENTS、V1.3故障/观测/标签/QC契约、进度、V0.4b报告及ADR0011/0015。PR #1→#2→#3→#4→#5仍正确堆叠且OPEN，#3–#5 draft，未合并。gh账号lxxkimwoaini、Git2.52.0、gh2.102.0、uv0.11.13、Windows/WSL Python3.11.15可用；隔离namespace初始为空，原生Linux可用约907GiB（不当作宿主空闲保证）。

新增ADR0016及A01首片计划；0.4-fault.1组合既有背景，显式站点/子集/区域/全局范围，保持5/20/60s候选。源/有效配置与逐操作事件仅在truth/fault，主站无故障计划。受限桥端口状态关闭转发，不停止RTU/物理；修改前后读回、部分施加失败与finally撤销保留。实际内核探针发现ip link bridge_slave命令成功但读回不变，bridge link命令才实际disabled；两份探针日志outputs/v04c-bridge-probe*.jsonl保留，均清理本次namespace，不冒称真实协议故障验收。

新增validate-fault-scenario/run-fault、独立A01机制QC及模板生成脚本，同步schema/数据字典/README。QC分别保留实验质量、施加事实、双端影响和恢复观测；正式label_quality仍not_evaluated，不放宽旧正常门禁。相关单元37 passed/0.57s；Windows完整check退出0、199 passed/40 deselected、mypy104及Ruff/schema/前端质量/Vitest3/build通过；随后新增生成脚本的全仓Ruff/format/mypy105退出0，生成配置与validate-fault-scenario实际退出0。保留既有两条HTML缩进warning和817.73kB构建提示。

当前A01尚未通过真实验收；下一步冻结clean代码，在/var/lib/pvcomm下新持久目录顺序执行三站低/中/高持续时间和站点/子集/区域/全局范围，首次失败停止批次并保留证据，再核验旧正常兼容。A02/A04/A05/A06/A08、配对、正式标签及完整V0.4c–f尚未完成；不生成720h或训练。

### A01首轮失败及背压证据修正

候选5c21fe48a6fd11679ebff75f93ec7f4f50284e97已push，CI45758875823及PR CI45758882136实际success。冻结源码/var/lib/pvcomm/sources/v04c_a01_s1，科学/Arrow206 passed/33 deselected、12.59s。首项真实single-low在/var/lib/pvcomm/runs/v04c_a01_s1/lab/test_real_a01_single_low_0/run_ed094257f9434adeb15b6e4705f7f815，1 failed/177.13s；失败即停，其余四项及兼容未执行。completed、clean、cleanup=[]，原独立质量和施加核验通过，但delivery_gap_observed断言失败，不能计A01通过。原PCAP/日志及qc/v04-a01-mechanism-v1报告保留。

实际disabled约20.031s至25.069s，P0作用期间无PV01测量，P1在初始1秒发送6条测量后背压停止；内区间要求P1持续发送导致漏判。v2改为经核验阻断期内真实P1/P0独占匹配并留帧索引，仍保留内区间无交付及旧质量门槛。新增真实SIGTERM恢复测试尚未执行；单元18 passed/0.30s、Ruff和mypy105实际退出0。下一步普通总检、新冻结六项A01及旧正常兼容；当前仍未验收。

修正后Windows完整check退出0：200 passed/41 deselected、4.11s；Ruff/format、mypy105、schema/生成类型、前端lint/typecheck/Vitest3/build通过，既有两条缩进warning及817.73kB构建提示保留，日志outputs/v04c-s2-check.log。随后为single-low真实用例接入validate→run-fault→parse --parquet→qc --profile fault全CLI链路，逐命令保存结果；六项lab收集、Ruff/format/mypy105实际通过，尚待冻结执行。

### A01第二轮及长中断质量失败

修正提交4bf0c7a2fd56738cbf1b1fa27346ea50023a70fb已push，push CI45760032224、PR CI45760041019实际success。新冻结/var/lib/pvcomm/sources/v04c_a01_s2；科学/Arrow207 passed/34 deselected、12.12s。真实批次/var/lib/pvcomm/runs/v04c_a01_s2：1 passed、1 failed/354.70s；失败后停止，子集/区域/全局/取消及兼容尚未执行。

single-low的run_4c42bb06e82c4195823854befcef2201实际通过完整CLI及机制断言：1867/1867完整APDU、四路0drop、P99=3.835006ms，disabled期间6条P1测量未及时交付，物理最大间隔1.004976s，未选站调控继续。恢复后首次遥测约2.444791s，可能为TCP排队的旧报文，不将其单独当作最新状态或完整业务恢复标签。

single-medium的run_a0cf52da16704be79783a0f1a10256fc真实completed/clean/cleanup=[]，独立质量失败于主站原始回调比P0多一条TESTFR_ACT（680443000000），逻辑38.642s，随后39.273s进入CLOSED_AWAIT_RECONNECT；不能计有效通过。原报告及所有证据保留，当前QC门槛未修改。实际核对c104 v2.2.1固定submodule m-unkel/lib60870@97c5f856e0cf78c938f549f8f9f83f6aba8a3cd5，writeToSocket在Socket_write之前调用rawMessageHandler；需要额外内核证据区分发送尝试与实际接口发送，不能仅凭该源码豁免失败。源码快照outputs/lib60870-97c5-{cs104_connection,socket_linux}.c及诊断脚本保留。

在已授权WSL隔离实验范围安装strace6.19及libunwind8（apt-get退出0，无既有包升级/删除）；同一冻结4bf0c7a启动独立诊断/var/lib/pvcomm/runs/v04c_a01_sendprobe_s3，记录真实sendto/sendmsg/connect/close/shutdown调用，只用于定位，不预先计验收。namespace实验顺序执行，S2结束后列表为空。下一步依据实际系统调用结果修复或明确保留限制；A01及V0.4c均未验收。

S3诊断退出1、194.041s，依旧只失败于原主站多余TESTFR回调；实际sendto6字节已被内核接受，随后同socket ENOTCONN及close，P0没有该报文。新增ADR0017，A01端点增加固定strace Oracle证据；v3独立核验哈希/清单/退出及窄范围TESTFR尝试核算，原正常结果和其他质量要求保留。-D PID/tracee探针实际一致，退出0。新单元36 passed/0.38s、Ruff及mypy108通过；最初测试揭示独立模块truth父目录创建问题及长行格式问题，已修正，未删除测试。新机制尚待普通总检和新冻结真实取消/各范围验收。

内核证据候选Windows完整check退出0：218 passed/41 deselected、4.54s，Ruff/format/mypy108/schema/生成类型和前端lint/typecheck/Vitest3/build通过；日志outputs/v04c-s4-check.log。既有两条HTML缩进warning和817.73kB提示保留。当前普通测试验证证据缺失、错误方向/类型/站点/时间、部分写入、复用证据、清单/哈希不符以及其他质量失败均拒绝；真实跟踪取消和各强度尚待冻结执行。

881dfa871bd946fe631caefc2d8158d7d28a1c49已push并冻结/var/lib/pvcomm/sources/v04c_a01_s4。科学/Arrow225 passed/34 deselected、13.68s。取消预检失败1项/41.16s，原件/var/lib/pvcomm/runs/v04c_a01_s4/cancel/test_a01_sigterm_restores_befo0/run_8a0f170280614687ac270848a593c4b8；五种A01及兼容均未执行。桥端口已恢复、namespace为空，但现有主站按InterruptedError取消退出1，跟踪已完整结束；采集器错误地把“跟踪完成”要求为所有worker退出0，导致cleanup_errors记录socket audit incomplete。修正为完整退出与退出码分别保存（trace_exit_code），取消不伪装0；正常完成QC继续要求0。新增回归，相关37 passed/0.37s、Ruff/mypy108通过，待新冻结取消重验。

取消修正后的普通回归实际219 passed/41 deselected、4.51s，Ruff/format/mypy108及diff检查退出0。此小改未变前端或schema入口，未重复声称真实协议通过；新冻结仍先取消预检，失败即停。

### A01 S5继续验收及核验代码追溯修复

当前运行冻结b240eac960699204468a479018da196650464c34，源码/var/lib/pvcomm/sources/v04c_a01_s5，证据/var/lib/pvcomm/runs/v04c_a01_s5。科学/Arrow226 passed/34 deselected、13.54s；取消预检1 passed/41.95s，CLI130、cancelled、cleanup=[]、先恢复再停止主站、工具drop0及namespace/路由恢复均实际通过。五项A01中single-low和single-medium已通过，其余仍在执行，不能提前计完整切片通过。该提交push CI45762889410及PR CI45762895826实际success。

发现fault QC从调用目录查询Git可能记录错误核验版本，修正v4为实际加载模块所在仓库，并拒绝dirty核验；原始run SHA不改，v3原报告保留。新增仓库外调用回归，相关38 passed/0.53s、Ruff/格式通过。A01 lab另增加既有audit_schedule对恢复后完整GI及未受影响站点业务的核验，不把首条恢复遥测视为最新状态。此改不修改正在运行的S5冻结树，最终须另行冻结核验并保存独立版本归属。

追溯修复Windows完整check实际退出0：220 passed/41 deselected、4.69s，Ruff/format、mypy109文件、schema/生成类型、前端lint/typecheck/Vitest3/build通过；日志outputs/v04c-s6-check.log。既有两条HTML缩进warning和817.73kB包提示保留；本次未修改前端。真实运行及兼容结果仍以S5批次结束后的记录为准。

### V0.4c A01三站单故障开发验收通过

S5冻结b240eac960699204468a479018da196650464c34的批次实际全部结束：五项A01 5 passed/887.92s、取消1 passed/41.95s、旧真实兼容5 passed/186.72s、正常N01/N09 2 passed/19 deselected/272.54s；六步命令退出0，精确参数/外层耗时在/var/lib/pvcomm/runs/v04c_a01_s5/commands.jsonl。再次核对namespace为空、无剩余lab_worker/端点strace，final-evidence.json保存各manifest/QC哈希与最终状态；取消不算completed样本。

五份原始运行completed/clean/cleanup=[]，支持单站5s/20s、双站5s、R1区域20s和全两区60s。P0共8190/8190完整APDU、解析100%、20路P0/P1工具drop0、日志P99最大21.352394ms；2436条物理样本通过适用pvlib/潮流/Arrow核验，作用期间最大更新间隔1.010740123s。共68条真实P1测量APDU未在撤销前交付，四个非全局用例的未选PV03调控均accepted_complete；无Oracle补齐M2。

最终核验冻结40f329901b5e320327859c586b92e4c714aee3fd，源码/var/lib/pvcomm/sources/v04c_a01_eval_s6；从运行证据目录调用，五份v04-a01-mechanism-v4和恢复后背景总召唤均通过，原运行SHA及v3报告不变。1140个非QC原文件哈希逐项前后一致，a01-metrics-v4.json SHA256=3c63a47e59b39423929ab00530d38c7b4a5411e39bafbcaa30efff854021a044。六条TESTFR写入尝试按ADR0017独立内核证据核算，strict_normal_comparison、其他质量门槛及全部旧失败保留，不将尝试当作已上线。九个恢复GI具有新请求、确认/数据/结束证据；首次撤销后观测仍可能为排队旧值，不直接生成恢复标签。

正常N01 run_a5845edc4ba54f3fac7d128bdbbfbd21与N09 run_7ed18692251546bb8d0e0e3d5739d0d6的v2严格QC均通过，分别1118/1118与1165/1165完整APDU、P99=3.777648/3.903548ms；N09保留真实合法拒绝及旧逐事务passed=false，没有强判为通信异常。五个A01成功run及QC保留54,476,283B（PCAP3,243,300B、Parquet1,506,454B、系统调用15,248,618B包含于其他项），失败/取消/兼容及源码另计。三站短运行不替代V0.3资源预算或正式并发测量。

完整证据、失败清单、限制和复现已写docs/reports/2026-11-26-v04c-a01-acceptance.md，README、总计划及单故障计划同步；新增下一切片docs/plans/2026-11-26-v04c-a02-delay.md，仅设计尚未实现。当前仅A01开发门禁通过：A02/A04/A05/A06/A08、配对/正式标签、工作台、多站与30站复验、40次/类正式覆盖仍未完成，label_quality=not_evaluated。没有生成720小时或训练模型。

40f3299已实际push，push CI45764024273及PR CI45764029573均completed/success。远程https://github.com/lxxkimwoaini/pvcomm-sim、lxxkimwoaini、PUBLIC、默认main不变；PR #1→#2→#3→#4→#5正确堆叠且OPEN，#3–#5 draft，未合并。后续验收文档交付SHA/push/CI另以实际远程查询和outputs/v04c-delivery.json为准，不借用前一提交CI。

## V0.4c A02开发启动

A01已验收，本轮仅兼容回归，不再重新设计。直接实施既有A02设计：LinkDelay/0.4-fault.2、真实单向qdisc change、完整内核读回、逐出口撤销/异步排空及独立P0/P1时延QC。未修改旧正常门禁、3秒业务确认期限或正式标签；M2不取得故障计划。ADR0018记录实施细节。

开发探针001在调度配置校验拒绝（未创建网络）；002实际读回不符失败；003在WSL内核6.6.87.2、iproute2-6.19.0上1 passed/2.54s，60条UDP全部交付、排队中撤销、0 qdisc drops及基线恢复一致。证据/var/lib/pvcomm/runs/v04c_a02_probe_003；不作为IEC104实验。Windows普通总检outputs/v04c-a02-check-001.log退出0：232 passed/49 deselected，Ruff/format、mypy113、schema/TS及前端检查通过。后续小增补将另作相关检查后冻结，顺序运行内核探针/取消/单站低档，再扩展强度和范围；当前A02尚未验收。

### A02 S1真实结果与采集边界修复

冻结bd02154f6722345d453c87f6ab10ec70e622c711已推送，push CI45769769747、PR CI45769779093均实际success。/var/lib/pvcomm/sources/v04c_a02_s1与/var/lib/pvcomm/runs/v04c_a02_s1保留源码/输入/命令/证据。科学/Arrow240 passed/14.41s、内核探针1 passed、取消1 passed/40.11s、单站低档1 passed/约185s（外层187.155s）。低档run_7da03d418c4b40ff98e433fa4bf6cb0a，1927/1927完整APDU、P99=18.182133ms，PV01正向基线/作用/恢复中位数7.292/207.047/7.461ms，目标及未选PV03事务均accepted_complete，未生成正式业务异常标签。

扩展首项反向1秒run_01d1138ea05f4dfe80e81eab3b1f21d7未通过v1机制QC，1 failed/188.31s后停止，其余四档及兼容未执行。原件保留：内核时延已生效、确认耗时1031.331686ms，但P1→P0基线/作用中位数3.193/3.2545ms，源端AF_PACKET时间位于自身出口qdisc之后，不能据该双端区间测得源端排队。未放宽门槛或回填计划值。

最小修复仅对A02选中链路插入无IP透明内部桥段，将该链路原双向NormalLink基线移至内部出口，P0/P1采集点及旧默认网络不变。新v2独立QC核验内部桥读回、配置端点映射和采集边界，旧v1报告保留。开发探针004两个方向2 passed/5.00s，60条/方向均交付、排队中撤销及恢复一致；不是IEC104验收。CLI生成器增量支持A02参数并拒绝混用/覆盖，相关集成12 passed；相关机制/旧A01配置单元33 passed，Ruff/mypy113通过。待新冻结重验取消、反向失败用例及六档位/范围；A02仍未验收。

### A02 S2三站开发验收通过

运行与v2独立核验共同冻结0b56d98201f43a2ad8d653344dd87624f1599740，源码/var/lib/pvcomm/sources/v04c_a02_s2，证据/var/lib/pvcomm/runs/v04c_a02_s2。科学/Arrow246 passed/17.00s；双向内核探针2 passed/4.41s；取消1 passed/39.28s；六项真实用例分别1 passed，实际外层耗时依次186.926/187.234/186.962/186.440/186.349/186.655s；旧V0.1独立端点真实兼容1 passed/22.58s。10条命令全部退出0，账本commands.jsonl保留精确参数及冻结SHA，未重复执行A01长时验收。

六份run均completed/clean/cleanup=[]，单站低/中/高、子集低、区域中、全局高及两个方向/历史日期实际通过。P0共10996/10996完整APDU、100%解析、24路P0/P1工具drop0、所有qdisc drops0、日志P99最大27.229112ms；物理持续更新最大间隔1.034928661s，pvlib/潮流/Arrow门槛通过。10个新恢复GI有完整请求/确认/数据/结束证据。高档单站1次、全局3次confirmation_timeout均有独立事务证据，其余11条accepted_complete；五个非全局未选PV03业务均正常，未延长期限或从Oracle补齐主站观测。label_quality仍not_evaluated，超时事实不冒充正式分层标签。

最终namespace列表为空、无lab_worker残留，各次宿主路由保持。机器汇总a02-acceptance-evidence.json的SHA256为de0452161bc542f85e2e71b3fdd96304f8939f314eed3374d1100b66b0b81eb3，含原件索引/哈希、命令、指标及存储统计，PCAP哈希复核一致。六份成功run及QC共73,242,671B，其中PCAP4,345,706B、Parquet1,851,802B、系统调用18,803,934B；旧失败、取消、探针及源码另计，不外推720小时资源预算。

完整报告docs/reports/2026-11-26-v04c-a02-acceptance.md，README和进度顶部同步。0b56d98已push；push CI45771257650、PR CI45771266265均completed/success且5 jobs全部通过。PR #1→#2→#3→#4→#5仍OPEN且未合并。后续仅文档提交的最终SHA/push/CI由独立交付记录核验，不套用0b56d98结果。下一切片直接A04，再A05/A06/A08及V0.4d；完整V0.4c/V0.4、正式40次/类覆盖、多站/30站复验仍未通过，未生成720小时或训练算法。

## A04/A05/A06/A08统一终端切片开始

基于69bb869继续，复用现有运行器、Oracle日志、独立PCAP及QC。已编写0.4-fault.3、终端状态控制/注册读回/取消撤销、周期及GI抑制、接受后1001/1006抑制、真实命令处理等待和维护恢复缺测机制，CLI生成器及schema同步。A08首片仅既有单站计划维护，其区域维护尚未实现。实施依据docs/plans/2026-11-26-v04c-terminal-execution.md、ADR0019，未重做A01/A02。

实际Windows检查退出0：新增17项单元通过；Ruff/format165文件、mypy118、普通pytest256 passed/62 deselected/7.05s，schema已实际生成。新增12项真实矩阵尚未执行，四类异常尚未验收；准备冻结后先逐类低档实跑，失败保留并停止依赖批次。标签及配对尚未实现，不将代码或CI视为真实验收。

S1冻结7972e24（/var/lib/pvcomm/sources/v04c_terminal_s1；证据/var/lib/pvcomm/runs/v04c_terminal_s1）科学/Arrow263 passed/55 deselected/17.05s。A04低档及A05低档原v1 QC命令退出0，外层196.384/196.656s；A06/A08低档仍在执行，尚不计四类完成。A04注册读回发现1004/1009/1010/1011等扩展日常测点未被抑制；原证据/v1报告保留，但该A04结果不满足完整语义，不计最终验收。修正从实际注册点集合推导A04/A08抑制范围，v2独立QC按完整恢复点表核对集合；A04另加入作用内真实GI以验证不能绕过。

同时修复部分注册失败的逐点撤销跟踪、A06撤销后下一电气周期真实1001/1006恢复反馈、实际读回后保持时长及取消截尾标记。新增部分失败和非法强度回归；Windows普通265 passed/62 deselected/7.13s，相关26 passed/0.32s、Ruff/mypy118均通过。新增真实取消门禁尚未执行。运行中的S1冻结保持不变，后续修正在新冻结进行真实矩阵验收。

冻结修正前追加实际检查：独立QC增加完整抑制集合、恢复、取消、跨事件及泄漏负测试，32项相关单元通过；普通pytest271 passed/63 deselected/6.83s，Ruff/format、mypy118、schema检查通过。A05低档及A06低档原v1真实QC退出0；A08仍在执行。下一冻结先真实取消，再顺序执行四类各三档，不套用S1结果为最终门禁。


## 终端S2实测与V0.4d并行开发

4d4fbf965fb8faa1576bb97c338b96d178711d0d已推送，push CI45781018930、PR CI45781025674均success。冻结/var/lib/pvcomm/sources/v04c_terminal_s2，持久证据/var/lib/pvcomm/runs/v04c_terminal_s2。科学/Arrow278 passed/56 deselected/16.19s（外层18.478s），真实A06取消通过44.934s；A04三档外层194.953/195.419/255.353s全部退出0，实际完整点表抑制及作用内GI通过；A05低/中档196.387/197.446s通过。S1四类低档原v1命令最终均退出0，但A04旧点表不足仍不计验收。

A05高档run_183fbabf9e39414e8359132f4af6613c失败，203.439s后矩阵停止，A06/A08三档及末尾兼容未执行。真实15秒处理等待、P0/P1字节一致、恢复GI及物理连续通过；PV03在40.074s重连，随后12条I帧未进入主站原始回调，business_callback_correspondence失败。未放宽门槛，原PCAP/回调/报告保留。最小修复改用c104公开延后正确认，释放协议读线程，物理与T1/3秒期限不改；补充有界待处理、取消及失败路径测试，见ADR0019增补。新冻结先复验该失败用例再继续剩余矩阵。

V0.4d独立代码已实际编写：配对严格共享条件、原运行器复用、正式分层标签schema/JSONL/Arrow、独立标签QC、CLI及22项合成单元负测试。实际只读探针核验已完成的S2原件，A04各档/A05低中标签与独立核验一致，A05低档故障实际施加而无业务违约，保留false；失败高档为invalid，不当正常负例。尚未写入正式冻结标签或执行真实配对。Windows普通293 passed/67 deselected/7.92s，Ruff/format176文件、mypy127和schema均通过；后续A05修正另测，不套用此结果为新代码最终检查。


92335bfb1cc97377d0ffab0246840218d3c05298已push，CI45785260313/45785269459均success。新冻结/var/lib/pvcomm/sources/v04c_terminal_s3科学测试退出0（外层20.231s），首项A05高档在实际确认路径遇到`ValueError: Information is read-only!`，64.204s退出1，run_a6b00973fe6f4bcf9dfd2660e82028fc及stderr/PCAP/失败manifest完整保留。原因是收到命令后c104信息对象只读，延后确认前重复给point.value赋相同值仍被库拒绝。最小修复保留原接收值，仅校验未被其他事务改变后调用协议栈延后确认；新增只读接收点单元fixture、实际拒绝/发送失败不伪造成功及故障无违约负标签回归。后续任务均未执行，不将科学测试或CI成功当真实验收。


### A04三站开发验收及首批冻结标签核验

A04三档共5699/5699完整APDU、12路drop0、日志P99最大13.578058ms、电气更新最大间隔1.015286366s，作用内GI/完整注册表/恢复GI及原实验质量均通过。完整报告docs/reports/2026-11-26-v04c-a04-acceptance.md，机器证据a04-acceptance-evidence.json SHA256=73abc8ce17dca87e5465384d35aa7a12e9bfe8c08ce6d1deb59a2b53703979a0。三次不代替40次/类或30站覆盖。

新冻结acde7d24bdb598d90e881efa9e9fc0e1275040b1，源码/var/lib/pvcomm/sources/v04c_terminal_s4，实际普通/科学测试退出0（外层20.058s），先复验A05高档，随后取消、低中档、A06/A08三档及兼容，再真实配对。该SHA push CI45786116178、PR CI45786128503均success。Windows294→298项普通回归通过（最终7.62s），Ruff/format176、mypy127和schema通过；28502c8曾有单元fixture只读属性继承的mypy失败，acde7d2已修正，未屏蔽检查。

另用S4冻结实际对S2三份A04和低/中/失败高档A05生成标签及独立标签QC，六份全部核验通过。共15 valid站点标签，失败高档3 invalid，不作为正常负例；A05低档的已施加故障没有业务违约，主标签false。全部来源哈希及Arrow逐值读回、外键/期限/在线因果通过，证据账本S4/retrospective-labels.jsonl。标签正确不改变失败高档的实验质量失败结论。

## 2026-11-26 终端矩阵及标签v2接续

S4冻结acde7d24bdb598d90e881efa9e9fc0e1275040b1，证据位于/var/lib/pvcomm/runs/v04c_terminal_s4。A05三档、A06三档、A08三档均实际退出0，A05待处理取消与旧独立端点兼容也退出0。每项运行均执行原解析、Arrow及独立终端机制QC。science日志为305 passed、61 deselected，17.81秒。详细度量和逐类报告随后从原件汇总。

P03真实配对已退出0，外层376.437813490秒。P04正常成员completed且QC/标签QC通过，改变成员受执行环境中断，清单仍为running，原件保留且不计成功。继续运行使用全新持久目录。协调进程随环境中断消失时，先检查进程、namespace与已有清单，避免重复启动活动实验。

标签v2新增通信影响诊断区间与完整恢复时间，A06实际作用起点引用feedback_hold，A05实际等待区间引用delay_started/finished。A01传输影响基于已有双端withheld证据。完整恢复由撤销后新GI的请求、确认、结束及1001/1002/1003/1006/1008/2001对象确认。v1产物及QC保留，v2另写目录。独立QC另行扫描原始事件及协议对象核验这些字段。

本地普通检查实际通过Ruff、mypy127文件、schema及308 passed、61 deselected（11.32秒）。新增标签专项26 passed（2.33秒）。开发中曾因地址变量插入错误导致16项单元失败，已修正并重新通过，未删改测试。当前v2尚待冻结源码对真实原件生成及独立核验。

S4终端汇总已生成terminal-acceptance-evidence.json，SHA256为8d016113aa07d81731482c69c653caec6f4eb019f12db9c5f13c077a49813959。A05/A06/A08逐类报告已写入docs/reports，三类完整APDU分别5735/5573/5413，36路工具drop均为0。6594465已推送，CI 45798743809及45798734520实际success。

6594465冻结源码已对27份原运行生成标签v2并通过独立QC v2，包括1份原失败A05高档，其标签维持invalid。为补齐删除整组证据的负测试，QC v3另增加主站发送、协议对象、有效接收和独立QC报告的必要引用覆盖，原QC v2报告保留。当前Ruff、mypy127源文件、schema通过，普通测试310 passed、61 deselected（11.26秒），标签专项28 passed（2.77秒）。QC v3待下一冻结只读核验原件。

## 2026-11-26 六类P0三站机制及V0.4d首批验收完成

A04/A05/A06/A08各三档共12次正常完成机制实验，完整APDU 22,420/22,420，48路抓包内核drop为0。A05、A06、A08验收报告已提交ea3a27c。该提交已普通推送，push/PR CI 45799607171、45799595971均实际success。当前分支feat/v04-scenarios，远程https://github.com/lxxkimwoaini/pvcomm-sim，所有者lxxkimwoaini，PUBLIC，默认main。PR #1→#2→#3→#4→#5堆叠均OPEN，#5维持draft且base为feat/v03-multisite。

四组配对真实退出0。P03冻结acde7d2，376.437813490秒。P04/P06/维护恢复失败冻结6594465，分别377.733384509、377.178959754、428.442750786秒，证据根/var/lib/pvcomm/runs/v04d_pairs_s1。八成员共15,021/15,021完整APDU，32路工具drop为0，日志P99最大19.663110ms。共享配置、来源组、唯一身份、业务逻辑起点及原正常/异常质量核验通过。正常成员均无业务违约，改变成员均为PV01业务违约。批次结束ip netns list为空，原测试核对宿主路由一致及cleanup_errors为空。

标签v2/QC v3完成34份去重运行核验，99 valid、0 uncertain、3 invalid，全部标签QC通过。包含原失败A05高档，其3站仍invalid且业务标签为空。中断P04正常成员只计独立标签核验，不计成功配对。冻结ea3a27c独立QC核验27份保留运行及新配对成员，CLI另在S2 A05低档实际label/qc退出0，重复输出均退出1。

最终机器证据/var/lib/pvcomm/runs/v04d_pairs_s1/paired-label-acceptance-evidence.json，SHA256 0231994175a81cff60a892a928bfa5254143e4222e3d8bc0d1a40e3c90f1243b。CLI证据SHA256 d3771ab6abb357e9ab0a2dfdb5be21ed633351f8a7e6a101f7ab4b39835ea556。详细报告为docs/reports/2026-11-26-v04d-paired-experiments.md及2026-11-26-v04d-label-quality.md，正常N01–N10覆盖继续引用既有v04b-normal-coverage报告。

当前小规模切片完成，剩余门禁包括A08区域/多站维护恢复、正式重复次数及30站复验、预冻结统计相似匹配、场景/任务/标签证据与配对回放工作台。A05延后拒绝仍受固定协议栈公共API限制，运行遇到该组合明确失败。数据保留、临时解析峰值与并发吞吐仍须在正式720小时生成前完成验证。没有开展720小时批量生成或算法训练。最终代码检查为Ruff/format182文件、mypy127、schema及310项普通测试通过，真实结果不由CI替代。


## V0.4接续：配对门禁与必要标签修正开发

依据用户附件执行docs/plans/2026-11-26-v04-completion.md。实际检查分支feat/v04-scenarios，基线7415d33；PR1→2→3→4→5仍OPEN且未合并。WSL Python3.11.15、tcpdump/TShark可用，namespace为空，数据盘剩余约906GiB。当前完整720小时1.5余量预算约1.494TB仍超出该空闲容量，不启动正式生成。

配对QC v2逐目标/非目标站核验并纳入passed；标签v3/QC v4区分迟到确认、反馈交付、执行旁证与任务覆盖；A05已知延后拒绝组合在配置阶段排除。新增负测试实际通过，专项77 passed/4.79s；全普通323 passed、61 deselected/14.28s，mypy127源文件通过。开发中一次新增测试块插入位置错误导致8项NameError，修正位置后通过；首次mypy变量名复用及Ruff长行/导入已修正，不屏蔽检查。当前原件重验尚未执行，源码提交冻结后执行。


5cff30b冻结原件复核退出0，四组配对、八成员、24站点新标签全部通过；账本SHA256=e1b085a6bdb5cf67cd9604dafccf494af476815124b4beb54d65dcc279a2bf9b，报告docs/reports/2026-11-26-v04-pair-label-review.md。5cff30b已push，CI45810953828/45810943785均success。当前进入独立正常重复运行的相似性校准；不使用这四组结果拟合阈值。


## 统计相似性实现与独立校准冻结准备

已实现config/similarity.py、pipeline/traffic.py、qc/similarity.py和原运行器上的六组正常重复校准入口。ADR0022及configs/v0.4-similarity-policy.json固定所有特征、窗口、距离、local/global分别校准和全特征门禁；新配对测试尚未开始，阈值尚未生成。已有配对QC改为单次逐行扫描包记录，只保留分析窗口；新统计使用8MiB缓存的临时磁盘排序及固定桶，不全量加载长运行包表。

专项9 passed/0.76s，含局部差异不能被全局稀释、校准/测试身份隔离、窗口边界、空流量、错误来源和固定裕量。首次Windows实际测试发现SQLite with事务块不关闭连接，7项临时文件清理失败；增加显式closing后通过，不放宽资源清理要求。普通测试/最终类型检查结果随后追加，校准需在下一冻结clean源码执行。

冻结前最终实际检查：Ruff通过、普通332 passed/61 deselected/14.74s、mypy135源文件通过、schema一致。当前代码将进行独立校准，尚不报告阈值、匹配率或新配对通过。
