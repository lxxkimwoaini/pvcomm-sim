**南京信息工程大学**

**研究生学位论文（实践成果）开题报告及实施计划**

学号　［待填写］

<table>
  <tr><th>所在院（所）</th><td>计算机学院、软件学院</td></tr>
  <tr><th>学科专业</th><td>计算机技术</td></tr>
  <tr><th>研究生姓名</th><td>［待填写］</td></tr>
  <tr><th>学位类别</th><td>专业学位硕士</td></tr>
  <tr><th>导师姓名</th><td>［待填写］</td></tr>
  <tr><th>开题报告日期</th><td>2026.12.16</td></tr>
  <tr><th>入学年月</th><td>2025.9</td></tr>
</table>

南京信息工程大学研究生院

二〇二六 年 十二 月 十六 日

---

# 一、学位论文（实践成果）开题报告

<table>
  <tr><th>论文题目</th><td colspan="5"><strong>面向遥测与调控业务约束下的分布式光伏通信异常检测</strong></td></tr>
  <tr><th>研究方向</th><td colspan="5">异常检测</td></tr>
  <tr>
    <th>题目来源<br>（请在相应类型内打√）</th>
    <td colspan="4">□ 04 国家社科规划、基金项目<br>□ 05 教育部人文、社会科学研究项目<br>□ 06 国家自然科学基金项目<br>□ 09 省（自治区、直辖市）项目<br>□ 14 企事业单位委托横向项目<br>□ 16 学校自选项目<br>□ 99 其他</td>
    <td>备注</td>
  </tr>
  <tr><th rowspan="2">题目类型</th><td>工程技术</td><td>应用研究</td><td>理论研究</td><td>交叉学科研究</td><td rowspan="2">其它题目类型</td></tr>
  <tr><td>□</td><td>√</td><td>□</td><td>□</td></tr>
</table>

**开题报告内容**

## 课题摘要

随着分布式光伏接入配电网规模不断扩大，配电主站依托 IEC 60870-5-104（IEC 104）协议开展遥测采集与有功调控。通信异常不仅表现为报文缺失、传输迟滞和链路中断，也可能由数据重放、虚假数据注入以及调控指令或反馈信息被篡改等攻击引起。部分异常发生时，报文仍能正常到达，单一超时阈值难以发现；与此同时，气象变化、设备状态和调控行为也会改变光伏测量值，容易与异常通信造成的观测变化混淆。因此，有必要结合通信报文特征、测点间关系和遥测与调控业务过程开展异常检测。

本课题以分布式光伏遥测与调控通信为研究对象，围绕两个方面开展研究。

**一是复杂运行条件下分布式光伏遥测通信行为的表征与异常检测。** 面向周期上报、主动上报和总召唤响应交织，以及不同测点异步更新的特点，综合利用报文到达时间、测点标识、传送原因、数据品质和测量内容，结合主站可获得的运行信息，学习正常遥测通信行为，检测报文缺失、迟到、陈旧或重放、测量信息异常等问题。

**二是调控业务约束下分布式光伏通信交互过程的异常检测。** 围绕指令下发、命令确认、执行反馈和关联遥测等交互环节，利用事务关系、报文顺序、内容对应关系及业务时限描述正常调控通信过程，并结合遥测通信检测结果，识别指令传递、确认和反馈过程中的缺失、延迟、顺序异常及内容不一致等问题。

本课题依托已有的分布式光伏电力—通信联合仿真平台，在现有通信故障场景基础上，拟补充具有代表性的数据重放、虚假数据注入及调控信息完整性异常场景，形成包含通信记录、运行信息和业务过程标注的数据基础。研究重点是检测通信行为及交互过程中的异常，不将一般光伏出力波动或缺乏通信证据的设备执行故障直接判定为通信异常。


---

## 一 研究背景、目的和意义

在“双碳”目标和新型电力系统建设背景下，分布式光伏持续接入中低压配电网，配电网运行逐渐呈现电源分布广、运行状态变化快和调控交互增多等特点。配电主站通常依托 IEC 60870-5-104 工业远动协议采集光伏站点的有功功率、电压及设备状态，并下发有功功率调节指令。通信系统承担运行信息上送和调控指令传递，其可靠性关系到主站能否及时、准确地掌握站点状态并完成调控业务 [1, 2, 3]。

分布式光伏遥测通信具有多种上报方式并存的特点。周期上报形成基本更新节律，测量值变化超过设定条件时可能触发主动上报，主站总召唤也会引起多个测点集中响应。不同测点的采集周期和上报时刻并不完全一致，报文到达时间、传送原因和测量内容共同反映通信行为。以有功功率为例，云影经过、设备状态变化或调控指令都可能引起正常功率波动；通信中断、测点停报或数据重放也可能使主站看到长时间不变的读数。若只根据测量值是否变化或报文是否超过固定等待时间进行判断，容易将正常运行变化误判为异常，也可能漏掉报文按时到达但内容已经失真的情况。

除通信故障外，网络攻击也可能影响遥测信息和调控交互过程。虚假数据注入可能改变遥测值而不明显改变报文到达节律；重放攻击可能将历史上真实的测量值再次作为当前数据发送；调控指令或反馈信息遭到篡改，则可能破坏主站指令、终端确认和后续反馈之间的对应关系。这些异常不一定造成链路中断或明显时延，单纯依靠超时阈值和流量统计难以全面发现。另一方面，光伏运行工况本身具有变化性，异常检测还需要区分正常物理变化与通信信息异常，避免把一般设备故障或正常出力变化直接归类为通信异常 [22, 23, 28, 32, 33]。

调控通信与一般遥测上送也存在区别。遥测侧关注测点数据是否按预期更新、报文内容是否可信；调控侧则涉及指令下发、命令确认、执行反馈及相关遥测更新等多个环节。各环节具有明确的先后关系、事务对应关系和业务时限。某条确认报文到达，并不必然说明后续反馈完整；某次功率变化与指令设定值不一致，也可能由气象扰动或设备运行约束造成。因此，需要在理解调控业务约束的基础上，分析报文之间的交互关系，检测单一报文统计或超时规则难以发现的通信交互异常。

基于上述问题，本课题从遥测通信和调控通信两个层面开展研究。首先，研究复杂运行条件下遥测通信行为的表征方法，综合利用报文时序、协议语义、测量内容及测点间关联，检测通信时效性和信息完整性异常；其次，面向调控业务过程，研究指令、确认和反馈等报文之间的正常交互关系，结合遥测通信异常信息识别调控交互过程中的异常。两部分研究分别面向遥测数据上送和调控业务交互，研究对象均为通信异常，且后者进一步利用前者形成的遥测通信信息。

本课题的研究有助于拓展分布式光伏通信异常检测的范围，使检测对象由报文缺失、迟到和链路中断等显性异常，延伸至报文内容及业务交互关系异常；同时，可为配电主站识别遥测信息异常、核查调控通信过程和定位受影响业务环节提供方法参考。


---

## 二 国内外研究现状及存在的问题

本课题围绕分布式光伏遥测与调控通信异常检测，重点梳理工业控制系统通信异常检测与 IEC 104 协议分析、多变量时序表征与遥测异常检测，以及电力调控业务交互与信息物理安全三个方面的国内外研究进展。

### 2.1 工业控制系统通信异常检测与 IEC 104 协议分析

工业控制系统通信异常检测早期较多依赖网络流量统计、连接状态和报文到达周期等特征。Lin 和 Nadjm-Tehrani 分析了 SCADA 网络中自发事件的时序模式及流量相关性，并进一步研究了服务端主动报文的通信规律 [4, 5]。这类研究说明，工业通信异常不仅体现在报文内容，也可能表现为通信节律和不同数据流之间的关系变化。IPAL 将不同工业协议的报文映射为统一的消息与过程信息表示，为跨协议分析提供了基础 [6]。国内相关研究则利用电力工控流量的应用层字段、会话特征和无监督学习方法识别异常报文及流量模式 [7, 8]。

针对 IEC 104 协议的安全研究逐渐从网络层流量识别扩展到应用层报文和过程行为分析。相关综述对 IEC 104 入侵检测方法、数据来源及评价条件进行了梳理，指出实验环境、协议真实性和评价场景会影响检测结果的可信度 [9]。已有 IEC 104 数据集覆盖端口扫描、洪泛等网络攻击，也有研究面向电力系统控制中心和变电站通信提出无监督攻击检测方法 [47, 48, 51]。这类工作为识别网络连接异常和协议流量异常提供了基础，但部分数据集主要以网络攻击类别为标签，未充分描述遥测测点更新、调控事务完成及业务影响之间的对应关系。

近年来，面向电力系统运行过程的数据集开始同时提供通信流量、设备日志、物理运行信息和攻击标签。Sherlock 数据集以电网运行过程为背景，提供 IEC 104 通信记录、多位置抓包、设备日志及物理过程真值；Data4Cyber 则面向含分布式能源的配电管理场景，组织通信记录、过程数据和代表性运行技术攻击标注 [49, 50]。这类工作推动了从单纯网络流量检测向过程感知检测的发展。不过，针对分布式光伏遥测和有功调控业务，仍需要进一步考虑测点采集周期不同、主动上报与总召唤响应交织，以及调控指令、确认和反馈之间的业务约束。

### 2.2 多变量时序表征与遥测通信异常检测

分布式光伏遥测数据具有多变量、异步采样和运行状态变化等特点。不同测点的有功功率、电压和设备状态既存在各自的时间变化规律，也受到共同气象条件及调控行为影响。光伏功率预测研究已利用邻站云信息、站群空间互补性和多站时空关联提高预测效果 [18, 19, 20, 21]。配电量测研究也关注异步采样、量测可用性及缺失数据处理 [10, 11, 12, 13]。这些工作表明，单个测点的变化需要结合观测时间和其他测点的信息理解，但预测任务与通信异常检测的目标并不相同：前者主要估计未来数值，后者还需要判断报文是否按预期到达、当前信息是否新鲜以及测量内容是否可信。

针对不规则时间序列，GRU-D 将缺失标记和观测间隔纳入模型，刻画数据缺失与时间变化之间的关系 [15]；ASTGI 将变量和时间组织为观测点，通过邻域搜索和图信息传播处理不规则多变量序列 [16]。在多变量异常检测方面，OracleAD 同时利用变量历史变化和变量间关系识别异常，并尝试定位异常变量 [29]；SPAGD 关注变量关联随时间变化以及异常样本稀少的问题 [30]。TSB-AD 对时间序列异常检测数据集和评价方法进行系统比较，指出数据质量、评价口径和基线选择都会影响模型结论，复杂模型并不必然优于简单方法 [31]。这些研究为多变量遥测表征和异常检测提供了方法参考，但其数据和任务通常并非 IEC 104 遥测通信，尚需结合协议上报机制和电力业务信息进行适配。

在工业控制系统中，正常运行状态会影响传感器、控制变量及设备参数之间的关系。SAIN 研究了不同控制状态下的变量约束，指出若不区分运行状态，统一的检测边界可能过宽，从而难以发现隐蔽攻击 [28]。电力系统虚假数据注入检测研究进一步利用多变量测量之间的关系识别被篡改的数据 [33]；针对测量重放攻击的研究则指出，历史数据即使数值合理、局部变化平滑，也可能与当前运行过程不一致 [32]。这类研究提示，遥测通信异常检测不能只依赖数值范围或报文到达时间，还需要结合运行状态、观测新鲜度和测点间关系判断信息是否异常。

总体来看，已有研究分别在不规则时序建模、多变量关联异常检测、工业控制状态约束及电力测量攻击检测方面取得进展，但通信协议语义、测点上报行为和光伏运行条件尚未在同一检测任务中得到充分结合。对于分布式光伏主站而言，既要识别报文缺失、迟到等时效性异常，也要关注报文正常到达但测量信息陈旧、重放或被篡改的情况，这构成了本课题第一个研究内容的切入点。

### 2.3 调控业务交互异常检测与电力信息物理安全

分布式光伏有功调控涉及主站发令、终端确认、设备执行和遥测反馈等环节。通信时延、数据丢失和数据篡改会影响主动配电网控制效果，相关研究已从闭环控制、在线电压控制和分布式能源管理等方面分析通信问题对控制性能的影响 [22, 23, 24, 25, 26, 27]。这些工作说明，通信异常的影响不仅取决于链路是否可用，还与异常发生在哪个业务环节、持续多久以及后续反馈是否完整有关。

在调控报文行为建模方面，已有研究利用马尔可夫链描述 IEC 104 遥控报文的转移规律 [34]，隐半马尔可夫模型可用于刻画状态序列及其持续时间 [35]，连续时间事件模型则能够表达不规则事件到达及事件间隔中的状态变化 [36]。这些方法为分析指令、确认和反馈之间的时序关系提供了工具。但在分布式光伏调控场景中，报文交互还受到事务归属、业务时限、授权维护和设备运行条件约束。仅根据报文类型或固定转移概率判断异常，可能将正常的业务分支、维护过程或设备响应差异误判为通信异常。

电力信息物理安全研究进一步关注通信数据与物理过程之间的一致性。相关联合仿真工作将电网模型、通信网络和控制过程结合，用于分析攻击或通信异常对电力运行的影响 [43, 44, 45, 46]。配电信息物理协同恢复和通信故障检修研究则将通信恢复与受影响业务的恢复条件联系起来 [37, 38, 39]。在异常告警和评价方面，已有研究讨论了电力系统告警归并、变阈值告警以及时间序列异常区间评价问题 [40, 41, 42]。这些工作为调控通信异常的过程分析、恢复判断和结果评价提供了参考。

现有研究仍存在进一步细化的空间：一方面，网络层入侵检测通常侧重连接或流量特征，难以直接说明某项调控事务中的指令、确认和反馈是否匹配；另一方面，物理量不一致并不必然意味着通信异常，也可能由正常气象扰动或设备执行问题引起。因此，调控通信异常检测需要以 IEC 104 报文和业务事务为主要对象，将交互顺序、事务对应关系和业务时限纳入分析，并把遥测通信异常结果作为判断反馈信息可信程度的参考。对于缺少独立证据的情况，应保留不确定判断，避免将设备执行故障直接归因于通信异常。


### 参考文献

[1] 曾琦, 刘友波, 李梓玮, 等. 支持新型电力系统的5G/6G高可靠低时延电力物联网通信设计与分析[J]. 中国电机工程学报, 2024, 44(21): 8435-8443. DOI: 10.13334/j.0258-8013.pcsee.230647.

[2] 樊强, 刘东, 王宇飞, 等. 电力信息物理系统形态演进关键技术及其进展[J]. 中国电机工程学报, 2024, 44(21): 8341-8352. DOI: 10.13334/j.0258-8013.pcsee.230658.

[3] 刘文霞, 张书宁, 张艺伟, 等. 计及系统运行状态转换的含风电电力通信耦合网络连锁故障建模[J]. 中国电机工程学报, 2025, 45(3): 960-973. DOI: 10.13334/j.0258-8013.pcsee.231209.

[4] Lin C Y, Nadjm-Tehrani S. Timing patterns and correlations in spontaneous SCADA traffic for anomaly detection[C]//22nd International Symposium on Research in Attacks, Intrusions and Defenses. USENIX Association, 2019: 73-88.

[5] Lin C Y, Nadjm-Tehrani S. Protocol study and anomaly detection for server-driven traffic in SCADA networks[J]. International Journal of Critical Infrastructure Protection, 2023, 42: 100612. DOI: 10.1016/j.ijcip.2023.100612.

[6] Wolsing K, Wagner E, Saillard A, et al. IPAL: Breaking up silos of protocol-dependent and domain-specific industrial intrusion detection systems[C]//25th International Symposium on Research in Attacks, Intrusions and Defenses. ACM, 2022: 510-525. DOI: 10.1145/3545948.3545968.

[7] 王文博, 刘绚, 林海, 等. 基于深度学习的电力工控流量应用层报文异常检测[J]. 电力系统自动化, 2023, 47(11): 69-76. DOI: 10.7500/AEPS20220817001.

[8] 马力, 王丹, 计士禹, 等. 基于无监督自适应机制的电力工控流量异常检测方法[J]. 山东电力技术, 2025, 52(6): 52-61. DOI: 10.20097/j.cnki.issn1007-9904.2025.06.006.

[9] Skrodelis H K, Romanovs A, Senevirathna T. IEC 60870-5-104 intrusion detection systems: A systematic survey, realism taxonomy, and evaluation framework[C]//Proceedings of the 13th IEEE Workshop on Advances in Information, Electronic and Electrical Engineering. Riga: IEEE, 2026. DOI: 10.1109/AIEEE71113.2026.11577057.

[10] 黄蔓云, 徐启颖, 孙国强, 等. 事件触发机制下配电网三相动态状态估计[J]. 电力系统自动化, 2024, 48(13): 100-108. DOI: 10.7500/AEPS20231106005.

[11] 郭凌旭, 王天昊, 黄盼, 等. 基于MLSTM-CI的配电系统多时刻量测缺失数据修复[J]. 山东电力技术, 2025, 52(8): 56-66. DOI: 10.20097/j.cnki.issn1007-9904.2025.08.006.

[12] Li S, Ding L, Wu X, et al. Continuous-time alignment and availability-gated fusion of asynchronous multi-rate power system measurements[J]. Electronics, 2026, 15(19): 4401. DOI: 10.3390/electronics15194401.

[13] Yang M, Li Y, Zhao K, et al. Observation-age-aware short-term frequency prediction in PV-integrated power systems under measurement loss[J]. Energies, 2026, 19(23): 5878. DOI: 10.3390/en19235878.

[14] Yates R D, Sun Y, Brown D R, et al. Age of information: An introduction and survey[J]. IEEE Journal on Selected Areas in Communications, 2021, 39(5): 1183-1210. DOI: 10.1109/JSAC.2021.3065072.

[15] Che Z, Purushotham S, Cho K, et al. Recurrent neural networks for multivariate time series with missing values[J]. Scientific Reports, 2018. DOI: 10.1038/s41598-018-24271-9.

[16] Liu X, Qiu X, Cheng H, et al. ASTGI: Adaptive spatio-temporal graph interactions for irregular multivariate time series forecasting[C/OL]//Proceedings of the 14th International Conference on Learning Representations. 2026[2026-12-17]. https://proceedings.iclr.cc/paper_files/paper/2026/hash/28d38c036365420f61ce03300418e44a-Abstract-Conference.html.

[17] Liu S, Hauskrecht M. Event outlier detection in continuous time[C]//Proceedings of the 38th International Conference on Machine Learning. PMLR, 2021, 139: 6793-6803.

[18] Wang F, Lu X, Mei S, et al. A satellite image data based ultra-short-term solar PV power forecasting method considering cloud information from neighboring plant[J]. Energy, 2022, 238: 121946. DOI: 10.1016/j.energy.2021.121946.

[19] 阮呈隆, 李康平, 李正辉, 等. 分布式光伏集群功率短期预测的空间互补特性初探[J]. 电力系统自动化, 2024, 48(3): 42-50. DOI: 10.7500/AEPS20230518009.

[20] 张昆明, 马龙义, 章天晗, 等. 基于iDGA-LSTM的分布式光伏出力时空协同概率预测方法[J]. 电力系统自动化, 2025, 49(1): 128-138. DOI: 10.7500/AEPS20240119001.

[21] Yang Y, Liu Y, Zhang Y, et al. DEST-GNN: A double-explored spatio-temporal graph neural network for multi-site intra-hour PV power forecasting[J]. Applied Energy, 2025, 378: 124744. DOI: 10.1016/j.apenergy.2024.124744.

[22] Klaes M, Zwartscholten J, Narayan A, et al. Impact of ICT latency, data loss and data corruption on active distribution network control[J]. IEEE Access, 2023, 11: 14693-14701. DOI: 10.1109/ACCESS.2023.3243255.

[23] Wang L, Xie L, Yang Y, et al. Distributed online voltage control with fast PV power fluctuations and imperfect communication[J]. IEEE Transactions on Smart Grid, 2023, 14(5): 3681-3695. DOI: 10.1109/TSG.2023.3236724.

[24] 穆煜, 徐俊俊, 张腾飞, 等. 计及量测终端通信延迟的主动配电网准实时无功-电压控制[J]. 电力自动化设备, 2026, 46(3): 85-92. DOI: 10.16081/j.epae.202511023.

[25] Wang W, Fang X, Florita A. Impact of DER communication delay in AGC: Cyber-physical dynamic co-simulation[C]//2021 IEEE 48th Photovoltaic Specialists Conference. Fort Lauderdale: IEEE, 2021: 2616-2620. DOI: 10.1109/PVSC43889.2021.9518779.

[26] Comden J, Wang J, Bernstein A. Evaluation of communication issues in primal-dual-based distributed energy resource management systems (DERMS)[C]//2023 IEEE Power & Energy Society General Meeting. Orlando: IEEE, 2023: 1-5. DOI: 10.1109/PESGM52003.2023.10252194.

[27] Basnet P, Fang X, Wang W, et al. Distributed optimization and control for autonomous distributed energy resource power dispatch and frequency regulation considering communication failures[J]. Sustainable Energy, Grids and Networks, 2026, 46: 102170. DOI: 10.1016/j.segan.2026.102170.

[28] Abbas S G, Ozmen M O, Alsaheel A, et al. SAIN: Improving ICS Attack Detection Sensitivity via State-Aware Invariants[C]//33rd USENIX Security Symposium. USENIX Association, 2024: 6597-6613.

[29] Cho D, Han J, Kang K, et al. Structured Temporal Causality for Interpretable Multivariate Time Series Anomaly Detection[C]//Advances in Neural Information Processing Systems. 2025, 38. DOI: 10.52202/085713-1983.

[30] Cai J, Xie Y, Lim G, et al. Self-Perturbed Anomaly-Aware Graph Dynamics for Multivariate Time-Series Anomaly Detection[C]//Advances in Neural Information Processing Systems. 2025, 38. DOI: 10.52202/085713-2841.

[31] Liu Q, Paparrizos J. The Elephant in the Room: Towards A Reliable Time-Series Anomaly Detection Benchmark[C]//Advances in Neural Information Processing Systems. 2024, 37. DOI: 10.52202/079017-3437.

[32] Hu Z, Qiu R, Rao H, Jing S. Detection of Measurement Replay Attacks in Power Systems Based on Adaptive Dual-Context Fusion[J]. Future Internet, 2026, 18(11): 630. DOI: 10.3390/fi18110630.

[33] Zhao S, Luo W, Shu Q, Xu F. Unifying temporal continuity and structural decomposition for stealthy FDIA detection in smart grids via implicit neural representations[J]. International Journal of Electrical Power & Energy Systems, 2026, 174: 111507. DOI: 10.1016/j.ijepes.2025.111507.

[34] 马力, 王丹, 计士禹, 等. 基于马尔可夫链的电力工控边界流量遥控行为异常检测模型[J]. 电力系统自动化, 2026, 50(3): 198-207. DOI: 10.7500/AEPS20241209006.

[35] Yu S Z, Kobayashi H. A hidden semi-Markov model with missing data and multiple observation sequences for mobility tracking[J]. Signal Processing, 2003, 83(2): 235-250. DOI: 10.1016/S0165-1684(02)00378-X.

[36] Chang Y, Boyd A, Xiao C, et al. Deep continuous-time state-space models for marked event sequences[C]//Advances in Neural Information Processing Systems. 2025, 38: 162672-162713. DOI: 10.52202/085713-5431.

[37] 钟剑, 陈晨, 别朝红. 基于SDN的配电网信息-物理协同恢复策略[J]. 中国电机工程学报, 2024, 44(11): 4193-4209. DOI: 10.13334/j.0258-8013.pcsee.223099.

[38] 何天玲, 蔡立波. 耦合电网业务约束条件的电力通信故障检修辅助决策的实现[J]. 中国电力, 2024, 57(12): 178-187. DOI: 10.11930/j.issn.1004-9649.202311135.

[39] 董申, 周步祥, 臧天磊, 等. 考虑快速响应应急资源的配电信息物理系统灾后协同恢复方法[J]. 中国电机工程学报, 2026, 46(5): 1806-1820. DOI: 10.13334/j.0258-8013.pcsee.241688.

[40] Mitrentsis G, Schmitt S, Marino D, et al. Intelligent alarm flood management for power systems[J]. Electric Power Systems Research, 2024, 235: 110774. DOI: 10.1016/j.epsr.2024.110774.

[41] Aslansefat K, Bahar Gogani M, Kabir S, et al. Performance evaluation and design for variable threshold alarm systems through semi-Markov process[J]. ISA Transactions, 2020, 97: 282-295. DOI: 10.1016/j.isatra.2019.08.015.

[42] Tatbul N, Lee T J, Zdonik S, et al. Precision and recall for time series[C]//Advances in Neural Information Processing Systems. Curran Associates, Inc., 2018, 31: 1920-1930.

[43] Ofenloch A, Schwarz J S, Tolk D, et al. MOSAIK 3.0: Combining time-stepped and discrete event simulation[C]//Open Source Modelling and Simulation of Energy Systems. IEEE, 2022: 1-5. DOI: 10.1109/OSMSES54027.2022.9769116.

[44] Hardy T, Palmintier B, Top P, et al. HELICS: A co-simulation framework for scalable multi-domain modeling and analysis[J]. IEEE Access, 2024, 12: 24325-24347. DOI: 10.1109/ACCESS.2024.3363615.

[45] Bader L, Wagner E, Serror M. PowerRange: An immersive cyber range for power grid operators[J]. International Journal of Critical Infrastructure Protection, 2026, 53: 100845. DOI: 10.1016/j.ijcip.2026.100845.

[46] Behdadnia T, Savarro D, Terruggia R, et al. Edge-ready anomaly detection using cyber–physical consistency assessment in power systems: A co-simulation-based approach[J]. International Journal of Critical Infrastructure Protection, 2026, 55: 100911. DOI: 10.1016/j.ijcip.2026.100911.

[47] Arifin M A S, Stiawan D, Suprapto B Y, et al. A novel dataset for experimentation with intrusion detection systems in SCADA networks using IEC 60870-5-104 standard[J]. IEEE Access, 2024, 12: 170553-170569. DOI: 10.1109/ACCESS.2024.3473895.

[48] Gutiérrez Mlot E D, Saldana J, Rodríguez R J, et al. A dataset to train intrusion detection systems based on machine learning models for electrical substations[J]. Data in Brief, 2024, 57: 111153. DOI: 10.1016/j.dib.2024.111153.

[49] Wagner E, Bader L, Wolsing K, et al. Sherlock: A dataset for process-aware intrusion detection research on power grid networks: Dataset paper[C]//Proceedings of the 15th ACM Conference on Data and Application Security and Privacy. ACM, 2025: 419-424. DOI: 10.1145/3714393.3726006.

[50] Sen Ö, Bader L, Emara M, et al. Data4Cyber: A labeled cyber-physical dataset for distribution-grid management systems under representative OT attacks[DS/OL]. Geneva: Zenodo, 2026[2026-12-15]. https://doi.org/10.5281/zenodo.19965384.

[51] Zheng H, Li X, Li F. Unsupervised cyberattack detection in smart grids: A novel approach integrating horizontal federated learning for the control center and substations[J]. Reliability Engineering & System Safety, 2025, 264: 111444. DOI: 10.1016/j.ress.2025.111444.


---

## 三 研究内容、拟解决的关键问题、拟采取的研究方案以及可行性分析

### 3.1 研究内容

本课题以分布式光伏电力—通信联合仿真平台为基础，围绕遥测通信和调控通信两个业务环节开展异常检测研究。研究内容包括通信异常数据构建、遥测通信行为表征与异常检测，以及调控业务约束下通信交互过程的异常检测。两项检测研究以前后衔接的方式展开：第一项形成遥测通信行为表征及异常信息，第二项将其作为判断调控反馈和业务交互状态的参考。

**（1）分布式光伏电力—通信联合仿真平台与异常数据集构建（对应学位论文第三章）。** 依托现有光伏物理模型、配网潮流计算和 TCP/IEC 104 协议栈，构建包含不同采集周期和运行状态的分布式光伏站点通信场景。保留已有的通信中断、传输时延增加、遥测缺失、响应迟滞、调控反馈缺失和维护后恢复异常等故障场景，并在隔离仿真环境中逐步补充遥测数据重放、虚假数据注入及调控指令或反馈信息完整性异常等攻击场景。记录主站可见的报文、协议字段、测量信息和业务交互过程，同时保留仿真器内部状态及攻击注入信息作为离线标注依据，形成正常运行、通信故障和攻击异常相互对应的数据。

**（2）复杂运行条件下分布式光伏遥测通信行为的表征与异常检测（对应学位论文第四章）。** 面向周期上报、主动上报和总召唤响应交织，以及不同测点异步更新的特点，组织报文到达时间、测点标识、传送原因、数据品质和测量内容等信息，结合测点历史记录、同站其他测点和邻站同类测点的可用观测，学习正常遥测通信行为。重点研究两类异常：一类是报文缺失、迟到、停报等时效性异常；另一类是报文正常到达但数据陈旧、重放或数值内容异常等完整性问题。检测过程中结合主站可获得的运行状态信息，降低正常光伏出力变化造成的误报。

**（3）调控业务约束下分布式光伏通信交互过程的异常检测（对应学位论文第五章）。** 围绕调控指令下发、命令确认、执行反馈和关联遥测等事件，建立与站点、测点及控制事务相对应的通信事件序列。利用报文交互顺序、事务对应关系、业务时限和授权维护条件描述正常调控通信过程，并引入第四章得到的遥测通信表征及异常信息，检测指令传递、确认和反馈中的报文缺失、迟到、顺序异常及内容不一致。对于仅表现为设备执行结果偏离、但缺乏通信异常证据的情况，不直接归类为通信异常。

![图 1 本课题的研究内容及其关系](figures/图1_本课题的研究内容及其关系_深化版.png)

*图 1 本课题的研究内容及其关系*

### 3.2 拟解决的关键问题

**（1）复杂运行条件下分布式光伏遥测通信行为的表征与异常检测问题。**

分布式光伏遥测通信包含周期上报、主动上报和总召唤响应等不同形式，不同测点的采集周期和报文到达时间存在差异。气象变化、设备状态和调控行为会改变测量值，通信故障及数据攻击也可能造成相似的观测表现；同时，报文按时到达并不代表其携带的信息一定真实、完整。如何从不规则遥测记录中学习能够反映报文时序、协议语义、测量内容及测点间关系的有效表征，并据此检测报文时效性和信息完整性异常，是本课题需要解决的第一个关键问题。

**（2）调控业务约束下分布式光伏通信交互过程的异常检测问题。**

分布式光伏调控通信涉及指令下发、命令确认、执行反馈和关联遥测等多个环节，各环节之间具有事务对应关系、先后顺序和业务时限。通信故障或攻击可能造成报文缺失、迟到、顺序异常或内容不一致，而正常业务分支、授权维护和设备运行变化也可能产生相似现象。如何利用调控业务约束描述正常通信交互过程，并结合遥测通信信息判断指令、确认和反馈之间是否存在异常，是本课题需要解决的第二个关键问题。

### 3.3 拟采取的研究方案

#### （1）分布式光伏电力—通信联合仿真平台与异常数据集构建

在现有平台基础上，将光伏出力模型、配网潮流计算与真实 TCP/IEC 104 协议栈相结合。主站采集各站点遥测信息，并根据业务需要下发有功功率调控指令；终端接收指令后更新控制设定值，光伏物理状态变化再通过遥测报文反馈至主站。通过正常运行、通信故障和攻击异常场景，形成不同来源的通信异常记录。

数据记录区分主站在线观测与仿真离线真值。主站侧记录用于模型输入，包括报文可用时刻、协议字段、测点信息、测量内容及调控交互事件；终端内部状态、故障注入配置和攻击注入记录仅用于离线标注与结果核验，不作为在线检测模型可直接使用的输入。对每类异常记录异常发生时间、影响对象、通信表现、受影响业务及恢复情况，避免将故障注入时刻直接等同于主站能够检测到异常的时刻。联合仿真闭环和证据来源如图 2 所示。

![图 2 电力通信联合仿真闭环与业务证据](figures/图2_电力通信联合仿真闭环与业务证据_深化版.png)

*图 2 电力通信联合仿真闭环与业务证据*

#### （2）复杂运行条件下分布式光伏遥测通信行为的表征与异常检测

遥测通信行为表征与异常检测的基本思路如图 3 所示。主站对接收到的 IEC 104 报文进行解析，按照站点、测点和主站可用时刻组织记录。对第 \(k\) 条遥测记录，定义

$$
o_k=(t_k,s_k,j_k,r_k,q_k,v_k),
\tag{1}
$$

其中，\(t_k\) 表示报文在主站侧可用的时刻，\(s_k\) 表示站点标识，\(j_k\) 表示测点标识，\(r_k\) 表示报文类型及传送原因等协议信息，\(q_k\) 表示数据品质，\(v_k\) 表示测量值。若报文包含可用的源端时标或序列信息，也将其作为辅助信息保留。以主站可用时刻作为在线检测的时间依据，避免使用尚未到达主站的信息。

首先，依据测点标识、传送原因和采集周期区分周期上报、主动上报及总召唤响应，保留不同上报方式的时间特征。对于周期上报，结合历史到达记录估计正常更新范围；对于主动上报和总召唤响应，则依据其协议语义判断其是否构成有效刷新，避免将任意新报文都视为周期报文已经正常到达。针对迟到、缺报和停报等异常，分析报文到达间隔及测点更新状态；针对重放和虚假数据注入等异常，则结合可用时标、测量值变化和其他测点的关联信息，判断当前报文是否符合当时的运行状态。

其次，围绕同一测点的历史记录、同一站点不同测点之间的关联，以及邻站同类测点的可用观测，研究多变量遥测通信行为的表征方法。将历史变化、协议语义、测量内容和运行上下文映射为统一的特征表示，记为

$$
\mathbf z_k=F_\theta(\mathcal H_k,\mathcal R_k,\mathbf c_k),
\tag{2}
$$

其中，\(\mathcal H_k\) 表示截至 \(t_k\) 已经可用的目标测点历史记录，\(\mathcal R_k\) 表示截至该时刻可用的相关测点观测，\(\mathbf c_k\) 表示主站能够获得的运行上下文，\(F_\theta\) 表示待研究的表征学习模型，\(\mathbf z_k\) 为得到的遥测通信行为表征。建模时严格限制输入信息的可用时间，不使用未来报文或仿真器内部真值。

最后，基于学习到的遥测通信行为表征，分别评价报文时效性和信息内容的异常程度。对预期到达但尚未收到的报文，依据测点上报规律和业务条件判断是否存在缺报或迟到；对已经到达的报文，结合其协议属性、数据品质、历史变化和测点间关系检测陈旧、重放及数值异常。模型输出通信异常得分及相关测点、报文和时间范围。若现有观测无法区分通信攻击与设备测量故障，则仅报告观测异常，不强行推断异常根因。

![图 3 不规则多变量遥测的动态图表征与测点级异常检测](figures/图3_多源遥测时序表征与单点缺报检测_深化版.png)

*图 3 不规则多变量遥测的动态图表征与测点级异常检测*

#### （3）调控业务约束下分布式光伏通信交互过程的异常检测

调控通信交互异常检测的基本思路如图 4 所示。主站按照站点和控制事务组织指令下发、命令确认、执行反馈及关联遥测等事件。对第 \(n\) 个通信事件，定义

$$
e_n=(t_n,s_n,\tau_n,\kappa_n,p_n),
\tag{3}
$$

其中，\(t_n\) 表示事件在主站侧可用的时刻，\(s_n\) 表示站点标识，\(\tau_n\) 表示所属控制事务，\(\kappa_n\) 表示事件类型，\(p_n\) 表示报文内容及其协议属性。按照主站可用时刻排列事件，形成站点级调控通信序列。

在此基础上，根据业务规则描述各类调控事务的正常交互过程，包括指令是否已经下发、确认和反馈是否适用、不同报文是否属于同一事务、各环节允许的响应时间，以及计划维护期间的授权豁免条件。对于不同控制类型和业务分支，分别确定应当出现的报文及其先后关系，避免将未启动的业务或授权维护期间的正常静默误判为异常。

随后，将第四章得到的遥测通信表征及异常信息作为调控反馈的辅助证据，与指令、确认和执行反馈等事件共同建模。研究正常业务条件下事件类型、到达时间和报文内容之间的关系，分析实际交互序列与正常交互规律之间的偏离。对报文缺失、响应超时等明确违反业务规则的情况，保留确定性规则判定；对报文按时到达但交互顺序、事务对应关系或反馈内容异常的情况，进一步利用序列关系建模进行检测。模型可根据事件在历史交互序列和业务条件下出现的合理程度计算异常得分，其一般形式可表示为

$$
a_n=-\log P_\phi(e_n\mid \mathcal E_{<n},\mathcal B_n,\mathbf Z_i^{\mathrm{tel}}),
\tag{4}
$$

其中，\(\mathcal E_{<n}\) 表示当前事件之前已到达的调控通信事件，\(\mathcal B_n\) 表示当前业务适用条件、事务关系及时间约束，\(\mathbf Z_i^{\mathrm{tel}}\) 表示该站点已有的遥测通信表征，\(P_\phi\) 表示待研究模型对当前事件在给定历史和业务条件下出现概率的估计，\(a_n\) 表示事件异常得分。具体模型结构和评分方式将在后续研究中结合数据特点确定。

需要强调的是，命令确认正常但设备未按预期执行，并不能仅凭功率偏差直接判定为通信异常。只有当报文传递、确认、反馈内容或其他可观测通信证据表明交互过程存在异常时，才将其纳入通信异常检测结果；缺少足够证据时保留未知或待核查状态。调控通信交互及业务恢复判定如图 5 所示。

![图 4 融合遥测表征与调控事件的连续时间状态建模及站点级异常检测](figures/图4_业务等待建模与站点状态估计_深化版.png)

*图 4 融合遥测表征与调控事件的连续时间状态建模及站点级异常检测*

![图 5 维护后业务恢复过程与逐项核验方法](figures/图5_逐项业务恢复核验与告警解除_深化版.png)

*图 5 维护后业务恢复过程与逐项核验方法*

### 3.4 可行性分析

#### 3.4.1 研究基础可行

前期已搭建分布式光伏电力—通信联合仿真平台，初步实现光伏物理模型、配网潮流计算与 TCP/IEC 104 协议栈的集成，能够支持多站点运行、异步遥测上送、有功调控交互和典型通信故障注入。现有平台已覆盖通信中断、时延增加、遥测缺失、响应迟滞、调控反馈缺失及维护后恢复异常等场景，可为遥测通信和调控通信异常检测提供基础数据。后续可在现有平台上逐步增加数据重放、虚假数据注入及调控信息完整性异常等场景，无需推翻已有平台重新建设。

#### 3.4.2 研究对象与数据来源可行

IEC 104 报文中的测点标识、传送原因、数据品质和到达时间能够支持遥测通信行为分析；主站记录的指令、确认和反馈事件能够支持调控事务及交互过程分析。仿真器内部物理状态和异常注入记录可用于离线标注，主站侧实际收到的信息则用于在线检测，从而区分模型能够使用的观测证据与仅用于评价的真实状态。对于通信异常与设备故障在观测上无法区分的情况，研究中保留不确定结果，避免超出数据证据范围作出判断。

#### 3.4.3 研究方法可行

不规则时间序列建模、多变量异常检测、工业控制协议分析和事件序列建模均已有相关研究基础 [6, 15, 16, 28, 29, 30, 34, 36]。本课题可先利用协议规则、固定阈值和统计方法建立基线，再研究结合时序表征、测点关联和业务交互关系的异常检测方法。明确的报文超时和协议规则仍由确定性方法处理，学习模型主要面向正常工况变化下难以区分的通信异常、测量内容异常及复杂业务交互异常。模型结构不在开题阶段提前限定，可根据数据特征和后续研究结果选择合适的时序模型或关系建模方法。

## 4 创新点

（1）**面向复杂运行条件的遥测通信行为表征方法。** 针对分布式光伏遥测中上报方式交织、测点更新不同步，以及正常出力变化与通信异常容易混淆的问题，综合利用报文到达时间、协议属性、测量内容和测点间关系，研究遥测通信行为的表征方法。该方法不仅关注报文是否按时到达，也关注报文内容是否符合当前运行背景，为检测缺报、迟到、数据重放和虚假数据注入等异常提供依据。

（2）**面向调控业务约束的通信交互异常检测方法。** 针对调控指令、命令确认和执行反馈之间存在事务对应关系、交互顺序及业务时限的问题，研究结合业务约束和遥测通信信息的交互过程检测方法。通过分析报文是否属于同一事务、交互顺序是否合理以及反馈内容是否与相关通信记录相符，检测传统超时规则难以发现的调控通信交互异常，并区分通信证据明确的异常与缺乏证据的设备执行问题。


---

# 二、实施计划

## （一）理论、硬件要求、应达到的程度和结果

### 理论要求

（1）掌握 IEC 60870-5-104 协议交互、分布式光伏运行特性及电力—通信联合仿真方法。

（2）掌握不规则多变量时间序列建模、动态图神经网络和离散时间风险函数，能够开展遥测表征学习与测点级异常检测研究。

（3）掌握时间点过程、连续时间状态空间模型及异常区间评价方法，能够开展多业务异步事件建模与站点级异常检测研究。

### 硬件要求

- CPU：Intel Core Ultra 7 265K
- 显卡：NVIDIA GeForce RTX 5060 Ti（16GB）
- 内存：48GB
- 硬盘：2TB

### 应达到的程度和结果

（1）形成可追溯的分布式光伏电力—通信联合仿真数据基础及业务异常标注。

（2）完成基于动态图神经网络的测点级异常检测和基于连续时间状态空间模型的站点级异常检测方法，明确通信异常与业务违约、恢复之间的时间关系。

（3）完成硕士学位论文撰写和答辩。

## （二）具体进度与安排

| 起讫日期 | 工作内容和要求 | 备注 |
|---|---|---|
| 2025.09—2026.12 | 梳理相关文献，明确研究问题和技术路线，完成开题。 | 已完成 |
| 2027.01—2027.06 | 整理联合仿真平台及数据，完成业务异常标注，开展动态图神经网络遥测表征与测点级异常检测研究。 | 对应第三、四章 |
| 2027.07—2027.12 | 开展连续时间状态建模、站点级异常检测与业务恢复判定研究，完成方法验证。 | 对应第五章 |
| 2028.01—2028.03 | 整理研究结果，撰写并修改学位论文。 | 论文撰写 |
| 2028.04—2028.05 | 完成论文评审、答辩及归档。 | 论文答辩 |
