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
  <tr><th>论文题目</th><td colspan="5"><strong>遥测与调控业务约束下的分布式光伏通信异常检测</strong></td></tr>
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

配电主站通过 IEC 60870-5-104（IEC 104）协议采集分布式光伏遥测数据并下发有功调控指令。通信中断和传输迟滞会造成遥测停更或调控反馈缺失，网络攻击也可能使主站按时收到过时或失真的信息。多种上报方式交织时，其他报文的到达可能掩盖周期缺报。即使每条报文的数值都在正常范围内，历史数据重放或指令与反馈错配仍可能破坏报文之间的联系。针对单一超时阈值难以识别的通信异常，本课题从测点上报和调控交互两个层次开展研究。

**一是研究复杂运行条件下分布式光伏遥测通信行为的表征与异常检测。** 根据报文类型、传送原因和数据品质区分不同上报方式，利用动态图神经网络从不规则遥测记录中学习测点的时间依赖和多测点之间的关联。结合预期上报与实际更新识别缺报和迟到。对按时到达的报文，比较测量值与相关测点的同期变化，核查重复出现的历史片段，分析数据陈旧、疑似重放和内容不一致的迹象，区分云影、限发引起的正常波动与通信异常。

**二是研究调控业务约束下分布式光伏通信交互过程的异常检测。** 以有功调控指令为起点，建立命令确认、设定值回报与指令之间的候选对应关系。对可能属于不同指令的响应进行联合匹配，检查各条指令能否同时得到符合业务要求的反馈。结合遥测表征、测点异常证据和业务时限，定位响应缺失、迟到、顺序异常及反馈内容冲突，区分调控通信异常与设备实际出力偏差。

---

## 一 研究背景、目的和意义

随着分布式光伏接入规模扩大，配电主站需要持续掌握各站点的有功功率、电压和运行状态，并根据配电网运行要求调整有功功率限值。电力系统的运行监测与控制日益依赖通信网络提供及时、可靠的信息 [1, 2]。在采用 IEC 104 的远动系统中，主站既接收各测点上送的数据，也通过同一通信通道下发指令、接收响应 [3, 4]。通信时延、数据丢失和内容失真对配电网控制的影响随业务环节和运行条件而变化 [5, 6]。

主站遥测表中的一个读数，可能来自刚收到的报文，也可能沿用上一次更新的结果。即使查阅报文记录，也不能仅凭最近一次到达时间判断测点是否正常上报。例如，某测点漏发一次周期报文，随后响应总召唤，主站读数得到了更新，周期上报的中断却容易被忽略。相反，测量值在死区内变化时，缺少主动上报符合正常通信规律。判别这两种情况需要结合上报方式确定何时应当收到哪一类报文。

通信故障与网络攻击可能产生相似的主站记录。链路中断和拒绝服务都可能使多个测点同时停更。另一类异常则保留了报文的正常节律，例如历史数据重放或虚假数据注入可能改变测量内容与当前运行状态之间的关系。主站首先需要判断哪些通信行为偏离了正常规律，以及这些偏离影响了哪项业务。

按时收到的遥测信息也可能已经陈旧。光照平稳时，连续几次有功功率读数接近是正常现象，历史报文重放也可能呈现相似的数值序列。云影经过时，相邻站点出力变化的时间和幅度又可能不同。若把测点间的关系视为固定不变，局地气象变化和正常限发都可能引起误报。因此，需要把报文的时间特征、协议语义与测量值的变化联系起来，从不同运行条件下的正常记录中学习遥测通信行为的表征，分析哪些偏离能够由运行变化解释，哪些伴随通信异常证据。

有功调控进一步提出了报文之间的对应问题。主站连续下发两条指令时，前一条指令的迟到反馈可能落在后一条指令的等待期内。旧反馈被重放也可能出现类似现象。即使主站收到的回报数量与指令数量相等，多条回报仍可能只与同一条指令相符。命令得到肯定确认后，还需分清终端接受的设定值与设备实际达到的功率。可用功率低于限值时，实际出力低于设定值符合正常运行规律。只有把反馈与具体指令关联起来，结合相关遥测的更新时间和内容，才能判断偏差出现在哪个环节。

本课题从主站可获得的通信记录出发，先研究复杂运行条件下遥测通信行为的表征与异常检测，再将测点级判断用于调控通信交互过程的异常检测。前者回答某项遥测应否更新、所传信息是否与当前观测相符，后者进一步判断这些信息能否作为本次调控的有效反馈。研究结果可为主站发现被其他上报掩盖的缺报、追溯异常反馈所属事务和定位受影响的通信环节提供依据。

---

## 二 国内外研究现状及存在的问题

### 2.1 工业控制系统通信异常检测与 IEC 104 协议分析

工业控制网络中的通信通常由采集周期、控制逻辑和设备状态共同决定。对周期轮询，报文间隔可以反映通信节律。对由终端主动发送的报文，到达间隔还取决于现场事件。Lin 和 Nadjm-Tehrani 从 IEC 104 自发报文的时间分布和不同数据流的相关性入手，进一步分析了服务端主动发送流量的协议特征 [7, 8]。这些工作表明，即使缺少固定的请求与响应配对，报文之间仍存在可用于异常检测的时间联系。对分布式光伏站点而言，出力快速变化可能使主动上报集中出现，判断流量突增的含义还需知道哪些测点因何上报。

协议解析使检测对象从连接和流量细化到具体操作。IPAL 将不同工业协议的报文转换成统一的消息表示，保留通信对象、操作和过程数据，便于在不同协议上研究检测方法 [9]。国内电力工控研究从应用层报文中提取字段特征，利用深度学习和无监督自适应方法识别异常流量 [10, 11]。针对 IEC 104，有状态协议分析将当前报文放回已有的通信过程，检查报文与协议状态是否相符 [12]。例如，两个报文携带相同的有功功率值，但传送原因分别为周期上报和响应总召唤，两者对核查周期更新的意义不同。保留信息对象地址、类型标识和传送原因，才能把异常具体到某个站点的某次上报。

检测方法能够回答什么问题，还取决于数据中保留了哪些信息。IEC 104 入侵检测综述从协议真实性、数据来源和评价条件等方面比较了已有工作 [13]。配电网和变电站公开数据集提供了不同攻击条件下的协议流量，可用于研究连接和报文行为变化 [14, 15]。Sherlock 将多处采集的 IEC 104 流量与设备日志、电网运行记录对应起来，便于追溯通信事件与物理过程的关系 [16]。Data4Cyber 将分布式能源管理场景中的过程数据、网络记录与攻击阶段关联起来，为分析通信内容与运行状态的偏离提供了实例 [17]。

主站能够直接判定证据齐备的超时违约。更难识别的是同一次故障造成的局部缺报被其他上报掩盖，或报文按时到达却携带与当前业务不符的信息。故障与攻击的起止标签只能说明异常来源及发生时段。要判断受影响的测点和调控环节，还需把主站收发记录分别关联到预期上报和具体指令，并从中提取时间、内容及报文之间的对应关系。

### 2.2 多变量时序表征与遥测通信异常检测

配电网量测来自不同采集装置，主站在同一时刻读到的各项数值往往对应不同的采样时间。事件触发状态估计利用量测变化决定是否传输，连续缺失数据修复则利用历史信息补足状态估计所需的输入 [18, 19]。针对异步、多速率量测，已有研究在时间对齐时保留观测是否可用的信息，在含光伏的电力系统中还考虑了沿用旧值的时长 [20, 21]。这一区别对通信检测尤其重要。补出的数值可以支持运行估计，却不能说明主站收到了新报文。

信息年龄以接收端已获得的最新信息在源端的生成时刻为计时依据 [22]。当遥测报文缺少可靠源端时标时，主站能直接计算的是距上一次有效接收经过的时间。历史数据被重新发送时，两种时间可能相差很大。因而，识别数据陈旧需要区分报文何时到达、内容对应何时以及最近一次有效更新属于何种上报。

不规则时间序列研究为保留这些差异提供了方法。GRU-D 将观测间隔和缺失标记引入序列学习，使模型能够利用观测过程本身的信息 [23]。ASTGI 按变量与时间组织观测点，依据查询位置选择邻近观测并在图上传播信息，处理不同变量观测时刻不一致的问题 [24]。在遥测通信中，预期上报时刻可能没有目标测点的记录。连续时间事件异常检测通过考察正常情况下某一时段内事件发生的可能性，度量预期事件缺席的异常程度 [25]。由此可以将“报文应否到达”与“到达后数值是否合理”分开考察。

测点之间的联系随光伏运行条件变化。邻站云信息、站群空间互补性和多站时空依赖已用于解释光伏出力的共同变化和局部差异 [26–29]。这些研究为选择相关测点提供了依据，也说明相邻站点的出力不必同步。在多变量异常检测中，图神经网络通过学习变量间的关系，用相关变量预测目标变量并据此定位异常 [30]。近期工作进一步利用变量各自的历史序列及随时间变化的变量关系，分析局部偏差和异常变量 [31, 32]。用于遥测通信时，某个邻站读数对当前测点是否有参考价值，还取决于该读数的新鲜程度、数据品质及两站的限发状态。

工业控制系统中按控制状态分别建立变量约束的方法表明，同一组测量值在不同控制阶段可能具有不同含义 [33]。电力量测重放与虚假数据注入检测也利用时间连续性及测量之间的结构关系，寻找单个数值范围检查难以发现的偏离 [34, 35]。条件分位数估计能够根据已有观测描述目标值的变化范围 [36]，适合分析不同光照和调控条件下正常波动幅度的差异。当重放片段保留原有的变化轨迹时，单点时间序列仍可能符合以往规律。反过来，正常限发也会使本站功率与邻站出现差异。由此需要研究在相同上报方式和相近运行条件下，测点自身历史与其他测点分别能解释哪些变化，进而判断一段看似正常的记录是否符合当前工况。

### 2.3 调控业务交互异常检测与电力信息物理安全

主站下发有功调控指令后，命令确认、设定值回报和有功功率更新分别提供不同的业务信息。国内已有研究利用马尔可夫链描述 IEC 104 遥控报文的转移规律，识别偏离正常遥控过程的行为 [37]。针对报文顺序异常的研究通过简化流量模型保留关键事件之间的先后关系 [38]。对允许路径上传输的 IEC 104 命令，结合协议语义和操作条件还可发现仅检查通信双方身份时遗漏的异常操作 [39]。这些方法将检查范围扩展到报文之间的关系。连续发令时，即使报文类型的排列符合常规，反馈仍可能属于另一条指令。

时间点过程从历史事件中估计后续事件的时间和类型 [40]。当多条指令的响应交错时，首先面临的是事件归属问题。过程挖掘研究将事件属性与流程约束结合，在缺少实例标识的日志中推断事件所属的流程实例 [41]。在分布式光伏调控中，设定值既是关联报文的线索，又是需要核验的内容。若预先剔除数值不符的回报，内容冲突就会被误记为反馈缺失。若逐条选择最接近的指令，同一条回报又可能被重复使用。因此，需要比较多条报文共同满足交互约束的情况，保留不同匹配结果之间的分歧。

从配电网控制效果看，通信延迟会改变控制器可用的量测及控制动作的生效时间。主动配电网电压控制、分布式能源参与自动发电控制及功率调度研究分别讨论了量测时延、指令传递延迟与通信失效的影响 [42–44]。同样的功率偏差也可能来自可用出力不足或设备调节过程。遥测侧对数据是否更新、读数是否符合运行条件的判断，可以帮助分辨主站看到的是新反馈、旧读数，还是正常的设备响应过程。

联合仿真为区分这些情况提供了条件。mosaik 和 HELICS 支持不同时间推进方式与多领域模型间的数据交换 [45, 46]，电网仿真环境和信息物理一致性研究进一步将通信行为与电力过程联系起来 [47, 48]。配电网协同恢复和电力通信检修研究则从业务依赖关系出发分析通信恢复对电网运行的作用 [49, 50]。从主站看，连接恢复后仍需核查受影响的测点是否更新、未完成的指令是否收到对应反馈。由此，本课题将调控通信异常定位到具体事务，结合遥测检测结果检验交互顺序、响应时限与内容对应关系，并分别记录通信证据和设备响应情况。

### 参考文献

[1] 樊强, 刘东, 王宇飞, 等. 电力信息物理系统形态演进关键技术及其进展[J]. 中国电机工程学报, 2024, 44(21): 8341-8352. DOI: [10.13334/j.0258-8013.pcsee.230658](https://doi.org/10.13334/j.0258-8013.pcsee.230658).

[2] 曾琦, 刘友波, 李梓玮, 等. 支持新型电力系统的5G/6G高可靠低时延电力物联网通信设计与分析[J]. 中国电机工程学报, 2024, 44(21): 8435-8443. DOI: [10.13334/j.0258-8013.pcsee.230647](https://doi.org/10.13334/j.0258-8013.pcsee.230647).

[3] IEC. Telecontrol equipment and systems – Part 5-104: Transmission protocols – Network access for IEC 60870-5-101 using standard transport profiles: IEC 60870-5-104:2006+AMD1:2016 CSV[S/OL]. IEC, 2016[2026-12-19]. https://webstore.iec.ch/en/publication/25035.

[4] IEC. Telecontrol equipment and systems – Part 5-101: Transmission protocols – Companion standard for basic telecontrol tasks: IEC 60870-5-101:2003+AMD1:2015 CSV[S/OL]. IEC, 2015[2026-12-19]. https://webstore.iec.ch/en/publication/23822.

[5] Klaes M, Zwartscholten J, Narayan A, et al. Impact of ICT latency, data loss and data corruption on active distribution network control[J]. IEEE Access, 2023, 11: 14693-14701. DOI: [10.1109/ACCESS.2023.3243255](https://doi.org/10.1109/ACCESS.2023.3243255).

[6] Wang L, Xie L, Yang Y, et al. Distributed online voltage control with fast PV power fluctuations and imperfect communication[J]. IEEE Transactions on Smart Grid, 2023, 14(5): 3681-3695. DOI: [10.1109/TSG.2023.3236724](https://doi.org/10.1109/TSG.2023.3236724).

[7] Lin C Y, Nadjm-Tehrani S. Timing patterns and correlations in spontaneous SCADA traffic for anomaly detection[C/OL]//22nd International Symposium on Research in Attacks, Intrusions and Defenses. USENIX Association, 2019: 73-88[2026-12-19]. https://www.usenix.org/conference/raid2019/presentation/lin.

[8] Lin C Y, Nadjm-Tehrani S. Protocol study and anomaly detection for server-driven traffic in SCADA networks[J]. International Journal of Critical Infrastructure Protection, 2023, 42: 100612. DOI: [10.1016/j.ijcip.2023.100612](https://doi.org/10.1016/j.ijcip.2023.100612).

[9] Wolsing K, Wagner E, Saillard A, et al. IPAL: Breaking up silos of protocol-dependent and domain-specific industrial intrusion detection systems[C]//25th International Symposium on Research in Attacks, Intrusions and Defenses. ACM, 2022: 510-525. DOI: [10.1145/3545948.3545968](https://doi.org/10.1145/3545948.3545968).

[10] 王文博, 刘绚, 林海, 等. 基于深度学习的电力工控流量应用层报文异常检测[J]. 电力系统自动化, 2023, 47(11): 69-76. DOI: [10.7500/AEPS20220817001](https://doi.org/10.7500/AEPS20220817001).

[11] 马力, 王丹, 计士禹, 等. 基于无监督自适应机制的电力工控流量异常检测方法[J]. 山东电力技术, 2025, 52(6): 52-61, 74. DOI: [10.20097/j.cnki.issn1007-9904.2025.06.006](https://doi.org/10.20097/j.cnki.issn1007-9904.2025.06.006).

[12] Yang Y, McLaughlin K, Sezer S, et al. Stateful intrusion detection for IEC 60870-5-104 SCADA security[C]//2014 IEEE PES General Meeting Conference & Exposition. IEEE, 2014: 1-5. DOI: [10.1109/PESGM.2014.6939218](https://doi.org/10.1109/PESGM.2014.6939218).

[13] Skrodelis H K, Romanovs A, Senevirathna T. IEC 60870-5-104 intrusion detection systems: A systematic survey, realism taxonomy, and evaluation framework[C]//Proceedings of the 13th IEEE Workshop on Advances in Information, Electronic and Electrical Engineering. IEEE, 2026: 1-7. DOI: [10.1109/AIEEE71113.2026.11577057](https://doi.org/10.1109/AIEEE71113.2026.11577057).

[14] Arifin M A S, Stiawan D, Suprapto B Y, et al. A novel dataset for experimentation with intrusion detection systems in SCADA networks using IEC 60870-5-104 standard[J]. IEEE Access, 2024, 12: 170553-170569. DOI: [10.1109/ACCESS.2024.3473895](https://doi.org/10.1109/ACCESS.2024.3473895).

[15] Gutiérrez Mlot E D, Saldana J, Rodríguez R J, et al. A dataset to train intrusion detection systems based on machine learning models for electrical substations[J]. Data in Brief, 2024, 57: 111153. DOI: [10.1016/j.dib.2024.111153](https://doi.org/10.1016/j.dib.2024.111153).

[16] Wagner E, Bader L, Wolsing K, et al. Sherlock: A dataset for process-aware intrusion detection research on power grid networks: Dataset paper[C]//Proceedings of the 15th ACM Conference on Data and Application Security and Privacy. ACM, 2025: 419-424. DOI: [10.1145/3714393.3726006](https://doi.org/10.1145/3714393.3726006).

[17] Sen Ö, Bader L, Emara M, et al. Data4Cyber: A labeled cyber-physical dataset for distribution-grid management systems under representative OT attacks[DS/OL]. Version 4. Zenodo, 2026[2026-12-19]. https://doi.org/10.5281/zenodo.24105329.

[18] 黄蔓云, 徐启颖, 孙国强, 等. 事件触发机制下配电网三相动态状态估计[J]. 电力系统自动化, 2024, 48(13): 100-108. DOI: [10.7500/AEPS20231106005](https://doi.org/10.7500/AEPS20231106005).

[19] 郭凌旭, 王天昊, 黄盼, 等. 基于MLSTM-CI的配电系统多时刻量测缺失数据修复[J]. 山东电力技术, 2025, 52(8): 56-66. DOI: [10.20097/j.cnki.issn1007-9904.2025.08.006](https://doi.org/10.20097/j.cnki.issn1007-9904.2025.08.006).

[20] Li S, Ding L, Wu X, et al. Continuous-time alignment and availability-gated fusion of asynchronous multi-rate power system measurements[J]. Electronics, 2026, 15(19): 4401. DOI: [10.3390/electronics15194401](https://doi.org/10.3390/electronics15194401).

[21] Yang M, Li Y, Zhao K, et al. Observation-age-aware short-term frequency prediction in PV-integrated power systems under measurement loss[J]. Energies, 2026, 19(23): 5878. DOI: [10.3390/en19235878](https://doi.org/10.3390/en19235878).

[22] Yates R D, Sun Y, Brown D R, et al. Age of information: An introduction and survey[J]. IEEE Journal on Selected Areas in Communications, 2021, 39(5): 1183-1210. DOI: [10.1109/JSAC.2021.3065072](https://doi.org/10.1109/JSAC.2021.3065072).

[23] Che Z, Purushotham S, Cho K, et al. Recurrent neural networks for multivariate time series with missing values[J]. Scientific Reports, 2018, 8: 6085. DOI: [10.1038/s41598-018-24271-9](https://doi.org/10.1038/s41598-018-24271-9).

[24] Liu X, Qiu X, Cheng H, et al. ASTGI: Adaptive spatio-temporal graph interactions for irregular multivariate time series forecasting[C/OL]//Proceedings of the 14th International Conference on Learning Representations. 2026[2026-12-19]. https://proceedings.iclr.cc/paper_files/paper/2026/hash/28d38c036365420f61ce03300418e44a-Abstract-Conference.html.

[25] Liu S, Hauskrecht M. Event outlier detection in continuous time[C/OL]//Proceedings of the 38th International Conference on Machine Learning. PMLR, 2021, 139: 6793-6803[2026-12-19]. https://proceedings.mlr.press/v139/liu21g.html.

[26] Wang F, Lu X, Mei S, et al. A satellite image data based ultra-short-term solar PV power forecasting method considering cloud information from neighboring plant[J]. Energy, 2022, 238: 121946. DOI: [10.1016/j.energy.2021.121946](https://doi.org/10.1016/j.energy.2021.121946).

[27] 阮呈隆, 李康平, 李正辉, 等. 分布式光伏集群功率短期预测的空间互补特性初探[J]. 电力系统自动化, 2024, 48(3): 42-50. DOI: [10.7500/AEPS20230518009](https://doi.org/10.7500/AEPS20230518009).

[28] 张昆明, 马龙义, 章天晗, 等. 基于iDGA-LSTM的分布式光伏出力时空协同概率预测方法[J]. 电力系统自动化, 2025, 49(1): 128-138. DOI: [10.7500/AEPS20240119001](https://doi.org/10.7500/AEPS20240119001).

[29] Yang Y, Liu Y, Zhang Y, et al. DEST-GNN: A double-explored spatio-temporal graph neural network for multi-site intra-hour PV power forecasting[J]. Applied Energy, 2025, 378: 124744. DOI: [10.1016/j.apenergy.2024.124744](https://doi.org/10.1016/j.apenergy.2024.124744).

[30] Deng A, Hooi B. Graph neural network-based anomaly detection in multivariate time series[C]//Proceedings of the AAAI Conference on Artificial Intelligence. 2021, 35(5): 4027-4035. DOI: [10.1609/aaai.v35i5.16523](https://doi.org/10.1609/aaai.v35i5.16523).

[31] Cho D, Han J, Kang K, et al. Structured Temporal Causality for Interpretable Multivariate Time Series Anomaly Detection[C]//Advances in Neural Information Processing Systems. 2025, 38. DOI: [10.52202/085713-1983](https://doi.org/10.52202/085713-1983).

[32] Cai J, Xie Y, Lim G, et al. Self-Perturbed Anomaly-Aware Graph Dynamics for Multivariate Time-Series Anomaly Detection[C]//Advances in Neural Information Processing Systems. 2025, 38. DOI: [10.52202/085713-2841](https://doi.org/10.52202/085713-2841).

[33] Abbas S G, Ozmen M O, Alsaheel A, et al. SAIN: Improving ICS Attack Detection Sensitivity via State-Aware Invariants[C/OL]//33rd USENIX Security Symposium. USENIX Association, 2024: 6597-6613[2026-12-19]. https://www.usenix.org/conference/usenixsecurity24/presentation/abbas.

[34] Hu Z, Qiu R, Rao H, Jing S. Detection of Measurement Replay Attacks in Power Systems Based on Adaptive Dual-Context Fusion[J]. Future Internet, 2026, 18(11): 630. DOI: [10.3390/fi18110630](https://doi.org/10.3390/fi18110630).

[35] Zhao S, Luo W, Shu Q, Xu F. Unifying temporal continuity and structural decomposition for stealthy FDIA detection in smart grids via implicit neural representations[J]. International Journal of Electrical Power & Energy Systems, 2026, 174: 111507. DOI: [10.1016/j.ijepes.2025.111507](https://doi.org/10.1016/j.ijepes.2025.111507).

[36] Meinshausen N. Quantile regression forests[J/OL]. Journal of Machine Learning Research, 2006, 7: 983-999[2026-12-19]. https://www.jmlr.org/papers/v7/meinshausen06a.html.

[37] 马力, 王丹, 计士禹, 等. 基于马尔可夫链的电力工控边界流量遥控行为异常检测模型[J]. 电力系统自动化, 2026, 50(3): 198-207. DOI: [10.7500/AEPS20241209006](https://doi.org/10.7500/AEPS20241209006).

[38] Ferling B, Chromik J J, Caselli M, et al. Intrusion detection for sequence-based attacks with reduced traffic models[C]//Measurement, Modelling and Evaluation of Computing Systems. Springer, 2018: 53-67. DOI: [10.1007/978-3-319-74947-1_4](https://doi.org/10.1007/978-3-319-74947-1_4).

[39] Lillevik S, Nweke L O. Protocol-aware SDN enforcement for trusted-path IEC-104 command abuse: Delivery-oriented evaluation in smart grid control networks[J]. Computer Networks, 2026, 290: 112767. DOI: [10.1016/j.comnet.2026.112767](https://doi.org/10.1016/j.comnet.2026.112767).

[40] Shchur O, Türkmen A C, Januschowski T, et al. Neural temporal point processes: A review[C]//Proceedings of the Thirtieth International Joint Conference on Artificial Intelligence. IJCAI, 2021: 4585-4593. DOI: [10.24963/ijcai.2021/623](https://doi.org/10.24963/ijcai.2021/623).

[41] Bayomie D, Di Ciccio C, Mendling J. Event-case correlation for process mining using probabilistic optimization[J]. Information Systems, 2023, 114: 102167. DOI: [10.1016/j.is.2023.102167](https://doi.org/10.1016/j.is.2023.102167).

[42] 穆煜, 徐俊俊, 张腾飞, 等. 计及量测终端通信延迟的主动配电网准实时无功-电压控制[J]. 电力自动化设备, 2026, 46(3): 85-92. DOI: [10.16081/j.epae.202511023](https://doi.org/10.16081/j.epae.202511023).

[43] Wang W, Fang X, Florita A. Impact of DER communication delay in AGC: Cyber-physical dynamic co-simulation[C]//2021 IEEE 48th Photovoltaic Specialists Conference. IEEE, 2021: 2616-2620. DOI: [10.1109/PVSC43889.2021.9518779](https://doi.org/10.1109/PVSC43889.2021.9518779).

[44] Basnet P, Fang X, Wang W, et al. Distributed optimization and control for autonomous distributed energy resource power dispatch and frequency regulation considering communication failures[J]. Sustainable Energy, Grids and Networks, 2026, 46: 102170. DOI: [10.1016/j.segan.2026.102170](https://doi.org/10.1016/j.segan.2026.102170).

[45] Ofenloch A, Schwarz J S, Tolk D, et al. MOSAIK 3.0: Combining time-stepped and discrete event simulation[C]//Open Source Modelling and Simulation of Energy Systems. IEEE, 2022: 1-5. DOI: [10.1109/OSMSES54027.2022.9769116](https://doi.org/10.1109/OSMSES54027.2022.9769116).

[46] Hardy T, Palmintier B, Top P, et al. HELICS: A co-simulation framework for scalable multi-domain modeling and analysis[J]. IEEE Access, 2024, 12: 24325-24347. DOI: [10.1109/ACCESS.2024.3363615](https://doi.org/10.1109/ACCESS.2024.3363615).

[47] Bader L, Wagner E, Serror M. PowerRange: An immersive cyber range for power grid operators[J]. International Journal of Critical Infrastructure Protection, 2026, 53: 100845. DOI: [10.1016/j.ijcip.2026.100845](https://doi.org/10.1016/j.ijcip.2026.100845).

[48] Behdadnia T, Savarro D, Terruggia R, et al. Edge-ready anomaly detection using cyber–physical consistency assessment in power systems: A co-simulation-based approach[J]. International Journal of Critical Infrastructure Protection, 2026, 55: 100911. DOI: [10.1016/j.ijcip.2026.100911](https://doi.org/10.1016/j.ijcip.2026.100911).

[49] 钟剑, 陈晨, 别朝红. 基于SDN的配电网信息-物理协同恢复策略[J]. 中国电机工程学报, 2024, 44(11): 4193-4209. DOI: [10.13334/j.0258-8013.pcsee.223099](https://doi.org/10.13334/j.0258-8013.pcsee.223099).

[50] 何天玲, 蔡立波. 耦合电网业务约束条件的电力通信故障检修辅助决策的实现[J]. 中国电力, 2024, 57(12): 178-187. DOI: [10.11930/j.issn.1004-9649.202311135](https://doi.org/10.11930/j.issn.1004-9649.202311135).

---

## 三 研究内容、拟解决的关键问题、拟采取的研究方案以及可行性分析

### 3.1 研究内容

本课题研究通信故障和网络攻击在配电主站收发记录中的表现。学位论文第三章提供联合仿真数据与业务标注，第四章分析各测点的遥测通信行为，第五章进一步研究多条报文能否共同反映一次完整、有效的调控交互。各章关系如图 3-1 所示。

**（1）分布式光伏电力—通信联合仿真平台及异常检测数据集构建。** 依托光伏物理模型、配网潮流计算和真实 TCP/IEC 104 协议栈，整理不同采集周期、出力变化及调控条件下的通信记录。分别标注异常来源、主站可见的报文变化及业务完成情况，保留通信退化但业务按期完成的记录。针对历史数据重放和反馈内容不一致等情形，拟补充相同运行条件下的正常与异常通信记录。

**（2）复杂运行条件下分布式光伏遥测通信行为的表征与异常检测。** 研究周期上报、主动上报和总召唤响应交织时，如何从测点历史、同站相关变量和邻站有效记录中学习正常上报规律。分别考察报文未按预期到达、报文到达但内容与同期观测不符两类现象。针对重放片段和虚假数据可能保留单点正常特征的问题，分析历史轨迹与当前多测点变化之间的差异，输出测点表征、异常程度及相应的报文证据。

**（3）调控业务约束下分布式光伏通信交互过程的异常检测。** 研究同一控制对象的指令、确认和设定值回报之间的对应关系。依据业务分支判断哪些响应应当出现，比较核对回报内容前后能够同时匹配的响应数量，识别反馈缺失、跨事务错配及疑似旧反馈重放。结合第四章的遥测表征和异常证据，核查实际功率变化与指令、终端回报之间的关系，区分通信内容冲突与设备响应偏差。

![图 3-1 课题总体研究框架及各章研究内容之间的关系](figures/图1_本课题的研究内容及其关系_深化版.png)

*图 3-1 课题总体研究框架及各章研究内容之间的关系*

### 3.2 拟解决的关键科学问题

**（1）复杂运行条件下遥测通信行为的有效表征与异常区分问题。**

分布式光伏出力变化既影响测量值，也会改变主动上报的频率。云影经过和通信迟滞都可能使主站在短时间内收到大量读数变化的报文。另一方面，重放历史数据可能保留单个测点的正常变化规律，却与其他测点当前的变化不符。若只学习各测点的共同趋势，局部停报和内容异常容易被掩盖，若把测点之间的关系视为固定不变，局地天气变化和限发又可能引起误报。如何从不规则多变量遥测记录中学习上报方式、时间依赖与测点关联，使表征能够适应正常运行变化，同时保留区分异常通信行为的特征，是本课题拟解决的第一个科学问题。

**（2）调控业务约束下多报文交互关系建模与通信异常检测问题。**

遥测记录符合当前运行条件，并不意味着它能作为本次调控的有效反馈。相邻指令的响应交错时，一条迟到或重复的回报可能与多条指令在时间上相容。即使每条回报都能单独找到合理的解释，这些解释也可能无法同时成立。实际功率偏离设定值还可能源于可用出力不足或设备调节过程。如何利用遥测通信行为表征，刻画指令、确认与反馈之间的时序依赖和内容约束，在报文归属尚不明确时识别局部合理、整体矛盾的交互过程，是本课题拟解决的第二个科学问题。

### 3.3 拟采取的研究方案

#### （1）分布式光伏电力—通信联合仿真平台及异常检测数据集构建

平台将光伏出力计算、配网潮流和 TCP/IEC 104 通信过程相联。PV01、PV02、PV03 的采集周期分别为 2 s、5 s、10 s。主站下发有功调控指令后，终端回报接受的设定值，并上送运行状态变化后的测量值。主数据集 A 由 7 组独立的 24 h 记录组成，连续 168 h 的数据集 B 单独保留，用于独立检验。利用 A 的训练记录学习模型参数及正常范围，利用独立划分的验证记录确定检测阈值。

如图 3-2 所示，主站可用的收发记录、会话状态、发令和维护信息用于在线检测。终端记录、物理真值和故障注入信息用于离线核验。保留通信中断、传输时延增加、遥测缺失、响应迟滞、调控反馈缺失和维护后恢复异常六类场景。按测点和调控事务补充预期上报、实际接收、指令归属及业务完成标注，分别记录故障发生、主站首次获得异常证据及业务恢复的时刻。

现有数据中，同站指令按序下发。拟在隔离仿真中补充反馈等待期重叠、设定值回报与指令不一致等情形，选取遥测片段重放、虚假数据注入和历史反馈重放作为候选攻击场景。参考公开数据集的同步标注方式 [16, 17]，将异常来源、报文表现和业务后果分别记录。保留正常重复发令、云影变化、限发及通信退化但业务按期完成的对照记录。

![图 3-2 分布式光伏联合仿真与主站观测、离线标注的关系](figures/图2_电力通信联合仿真闭环与业务证据_深化版.png)

*图 3-2 分布式光伏联合仿真与主站观测、离线标注的关系*

#### （2）复杂运行条件下分布式光伏遥测通信行为的表征与异常检测

**遥测记录与上报时间。** 以主站完成解析、能够使用信息的时刻作为在线判断的时间依据。将一条报文中的不同信息对象分别记录，保留它们与原报文的对应关系。第 $k$ 条记录表示为

$$
o_k=(t_k,i_k,j_k,b_k,r_k,q_k,v_k).
\tag{1}
$$

其中，$t_k$ 为主站可用时刻，$i_k$ 为站点标识，$j_k$ 为信息对象地址，$b_k$、$r_k$ 分别为类型标识和传送原因，$q_k$ 为数据品质，$v_k$ 为测量值或状态值。现有模拟量和单点状态分别采用无时标类型 `M_ME_NC_1` 和 `M_SP_NA_1`。主站按可用时刻组织记录，以距上次有效更新的时间描述更新情况，按业务规定的接收时刻核验期限。对带有可靠源端时标的补充记录，可进一步检查信息生成时间。

主站按传送原因分别记录周期上报、主动上报和总召唤响应。后两者可以刷新读数，周期上报是否到达仍按其所属轮次判断。每次建立会话后，依据稳定周期记录估计各测点周期上报的相位和预期到达时刻。以时延增加 3 s 为例，该时延已超过前两个站点采集周期的一半，按最近的预计时刻匹配可能产生错配。拟根据截至判断时刻已知的会话边界、报文次序和同轮其他测点的到达情况筛选候选轮次。若仍有多个候选，则保留轮次歧义，按有效更新间隔评价停报，不追溯改写此前的在线判断。

**多测点遥测通信行为表征。** 对站点 $i$ 的测点 $j$，以 $u$ 表示查询或核验时刻，以测点标识、上报方式、距上次有效更新的时间和主站已知的限发、维护等信息构成向量 $\mathbf c_{ij}(u)$。周期查询采用预期上报方式，已到报文按实际传送原因确定上报方式。从截至 $u$ 已可用的记录中分别选择本测点历史、同站相关测点和邻站同类测点，三组记录的索引集合记为 $\mathcal N_g(i,j,u)$，$g=1,2,3$。同站记录按上报方式和测量含义选取，使用同轮信息时要求轮次可辨。邻站记录按更新间隔、品质和运行条件判断是否适用。

结合不规则时间序列与图学习研究 [23, 24, 30–32]，拟将遥测记录作为节点，随报文到达更新节点之间的联系，并按三类关系分别聚合。令 $\mathbf h_k(u)$ 为由记录 $o_k$ 及时间差 $u-t_k$ 编码得到的定长向量，对给定的 $(i,j,u)$，组内权重简记为 $\alpha_{gk}$，$m_g$ 为该组是否有可用记录的指示量。令 $\mathbf a_g$ 表示各组聚合结果，$F_\theta$ 为参数为 $\theta$ 的映射，方括号表示向量拼接，则测点在时刻 $u$ 的表征为

$$
\begin{aligned}
\mathbf a_g&=\sum_{k\in\mathcal N_g(i,j,u)}\alpha_{gk}\mathbf h_k(u),\\
\mathbf z_{ij}(u)&=F_\theta\!\left([\mathbf c_{ij}(u),\mathbf a_1,\mathbf a_2,\mathbf a_3,m_1,m_2,m_3]\right).
\end{aligned}
\tag{2}
$$

非空组内，依据时间差、上报方式和测点关系学习非负权重，使其和为 1。空组取零向量且 $m_g=0$。本测点历史限于 $t_k<u$，相关测点可使用截至 $u$ 已完成解析的同期记录，包括同一报文中的其他测点。聚合时排除待检记录及由其数值计算的特征。在正常记录中，以预期报文的到达情况和被遮盖的测量值为学习目标，分别采用二元交叉熵和分位数损失训练式（2）的共享表征。对已到报文，距上次有效更新的时间按纳入该报文前的记录计算。

**缺报与迟到。** 如图 3-3 所示，轮次可辨时，可根据历史上报相位在预计到达时刻 $u$ 对目标测点发起查询，无须等到同轮其他报文到达。先处理当时已收到的报文，仅对尚未到达的目标继续计时。设 $T$ 为该轮目标报文的主站可用时刻，$h>0$ 为根据同类正常记录的剩余等待时间确定的观察时长，$P_0$ 表示正常通信条件下的概率。记 $\mathbf z=\mathbf z_{ij}(u)$，以 $\mathbf 1$ 表示指示函数，定义

$$
\begin{aligned}
q(u,h)&=P_0(T>u+h\mid T>u,\mathbf z),\\
s_{\mathrm{miss}}(u,h)&=\mathbf 1\{T>u+h\}\,[1-q(u,h)] .
\end{aligned}
\tag{3}
$$

将观察时段划分为若干子区间，固定查询时的表征，依次估计在各区间起点仍未到达的条件下，该区间继续未到达的概率。各项相乘得到 $q(u,h)$。正常情况下越可能在该时段内到达，期末仍缺报的证据越强 [25]。查询时同轮记录为空的测点仍可利用历史和邻站信息估计概率。到 $u+h$ 时，结合此时已收到的同轮报文区分局部缺报与成批停报。迟到报文按实际到达情况另记延迟。

授权豁免期间不启动相应查询。若等待期间业务因授权维护或正常会话结束而中止，仅保留中止前的有效观测，不判缺报。非计划断连另记为通信事件。采集失效或轮次归属不明时，该轮得分记为未知。

![图 3-3 不规则遥测通信行为表征、缺报检测与内容核验](figures/图3_多源遥测时序表征与单点缺报检测_深化版.png)

*图 3-3 不规则遥测通信行为表征、缺报检测与内容核验*

**数据新鲜度与内容一致性。** 对已到达的数值型记录，令 $u=t_k$，以式（2）的测点表征及当前报文类型为条件，估计正常测量值的下分位数和上分位数 $L_k$、$U_k$ [36]。两个分位水平关于 0.5 对称，按正常记录确定，并约束 $L_k\le U_k$。待检值 $v_k$ 仅用于与估计范围比较。对 $i=i_k$、$j=j_k$，令 $\epsilon_{ij}>0$ 为依据测量分辨率确定的最小尺度，其量纲与测量值相同，定义无量纲偏离得分

$$
s_{\mathrm{val},k}=
\frac{\max\{L_k-v_k,\,0,\,v_k-U_k\}}
{\max\{U_k-L_k,\epsilon_{ij}\}} .
\tag{4}
$$

缺报和数值偏离的判定阈值分别依据同类测点在相近运行条件及相同上报方式下的正常得分分布确定。品质无效时保留品质标记，暂停数值评分。

**多测点关联与历史片段核查。** 对虚假数据注入可能造成的局部偏离，分别利用本测点历史和同期相关测点估计目标值的正常范围。训练时按组遮盖部分可用记录，并同步更新式（2）的可用性标记。核验时在两类参照均可用的条件下，固定上报方式和运行条件，分别保留本测点历史或相关测点，按式（4）计算两种偏离得分，各自按相同输入条件下的正常记录确定阈值。若一段记录符合自身变化规律，却持续偏离同期测点给出的范围，则结合限发指令、邻站更新情况和数据品质核查偏离原因 [30–33]。

对疑似重放的记录，从同一测点、同一上报方式的历史中选取与当前片段不重叠的等长片段，按相对到达时间对齐有效读数。对时间间隔相近的匹配记录，按测量分辨率归一化后计算读数及其变化量的平均绝对差。若包含明显变化的轨迹高度重复，进一步比较两段记录对应的控制指令和相关测点变化。仅有数值偏离或轨迹重复时保留内容疑点，若同时存在报文次序、可靠时标或协议内容冲突，则标记疑似重放或信息完整性异常 [34, 35]。

#### （3）调控业务约束下分布式光伏通信交互过程的异常检测

**调控事务与报文关联。** 主站每下发一条指令，即为本次交互建立一条事务记录，保存会话、站点、控制对象、发令时刻、设定值和适用时限。依据站点点表将控制对象与反馈测点对应起来。例如，本课题中信息对象地址 3001 对应有功设定指令，1006 回报终端接受的设定值，1001 反映实际有功功率。三者分别用于核对主站发令、终端接受的内容和后续运行变化。

**交互顺序与响应要求。** 从主站原始报文提取发令、确认和设定值回报，按会话、控制对象、报文类型和已发生的交互确定候选事务 [37–39]。命令确认和设定值回报可以交错到达。肯定确认与回报分别核验，明确拒绝后不再要求设定值回报。若同一指令既被拒绝又有明确的接受记录，则标记交互矛盾。授权维护和指令替代按生效时间调整后续要求，保留已发生的违约。对明确违反先后关系的报文记录顺序异常，同刻报文的先后以可核实的接收次序为准。

**多条指令与回报的联合匹配。** 同一回报若被多条指令重复使用，真实的反馈缺失就可能被掩盖。结合事件与流程实例关联研究 [41]，拟将同一控制对象的指令与响应作为二分图的两类节点，按响应类型分别匹配。以每条已接受指令应有一次设定值回报为例，取截至主站判断时刻 $t$ 业务要求明确且已到期的指令集合 $I_t$，以及相应业务期间主站已收到的有效设定值回报集合 $R_t$。总召唤刷新、周期遥测及同一报文的重复采集记录不作为新的调控回报。

对 $I_t$ 中的指令和 $R_t$ 中的回报，先按会话、控制对象、允许的交互次序和规定时限建立候选边集 $E_t$，保留数值不符的回报。再按单位、量化精度和终端设定值处理规则核对内容，得到内容相符的边集 $E_t^{+}\subseteq E_t$。记 $\nu(E)$ 为边集 $E$ 上最大匹配所含的边数，即每条指令和每条回报至多使用一次时能够同时匹配的最大对数。定义

$$
\begin{aligned}
D_{\mathrm{resp}}(t)&=|I_t|-\nu(E_t),\\
D_{\mathrm{val}}(t)&=\nu(E_t)-\nu(E_t^{+}).
\end{aligned}
\tag{5}
$$

$D_{\mathrm{resp}}$ 表示仅考虑交互次序与时限时，至少有多少条指令缺少合格响应。$D_{\mathrm{val}}$ 表示进一步核对内容后减少的匹配数。两项均非负，之和为无法同时获得按期且内容相符回报的最少指令数。图 3-4 以拟补充的响应交错场景为例。两条已接受指令的设定值分别为 60 kW 和 80 kW，两条回报均为 60 kW，且到达时刻均落在两个允许响应时段的交集内。仅按时间可以匹配两对，核对内容后至多匹配一对。由此可发现单独检查每条回报时容易遗漏的内容冲突。

若确认缺失、指令替代或报文归属存在歧义，则在各个与当前记录相容的业务分支下分别构造上述集合，仅报告各分支均成立的异常。对仍可能属于未到期指令的回报，保留其候选归属，待相关期限届满后再作联合判断。只有在所有相容分支中都找不到与某条指令相符的回报时，才将异常定位到该指令。若只知有冲突而无法确定具体指令，则报告相关指令集合。对未被采用的额外回报，结合历史事务核查重复上报与旧反馈重放的可能性。迟到的回报另记实际到达时刻，不撤销已发生的超时。

![图 3-4 有功调控中指令与设定值回报的联合匹配示例](figures/图4_业务等待建模与站点状态估计_深化版.png)

*图 3-4 有功调控中指令与设定值回报的联合匹配示例*

**反馈重放与运行变化的区分。** 对多余或与指令冲突的回报，核查其是否与先前事务的设定值、确认次序和关联遥测片段重复。设当前指令的发令时刻为 $u$，以 $\mathbf z_{ij}(u^-)$ 表示发令前已获得的关联测点表征。在控制对象和可用性标记相同的已完成历史事务中，按各自发令前表征向量间的欧氏距离选取相近记录，按事件类型和相对发令时间比较响应序列 [40]。在指令值发生变化时，若旧回报与历史遥测轨迹一同重复，并与本次确认内容冲突，则标记疑似反馈重放。正常重复发令以本次交互记录为依据，单纯的设定值重复不产生告警。

对反馈中断、响应迟滞等通信故障，依据业务时限记录确认或回报的缺失与迟到，利用式（3）核查同期遥测是否也发生停报。若终端回报的设定值与指令一致而实际出力偏低，则结合式（4）的偏离得分及主站可获得的设备状态、可用功率等信息核查运行条件。缺乏通信异常证据时，保留执行情况待核查的判断。维护结束后分别记录连接重建及相关测点的有效更新时间，如图 3-5 所示。

![图 3-5 维护后业务恢复过程与逐项核验示例](figures/图5_逐项业务恢复核验与告警解除_深化版.png)

*图 3-5 维护后业务恢复过程与逐项核验示例*

### 3.4 可行性分析

#### 3.4.1 研究基础可行

课题组在配电网运行监测、电力信息物理系统和时序异常检测方面已有研究积累。前期已搭建多站点联合仿真平台，完成光伏物理模型、配网潮流计算与 TCP/IEC 104 协议栈的集成，实现异步遥测上送、有功调控及六类通信故障场景。主数据集 A 已完成采集与质量核验，独立数据集 B 已完成采集，后续将核验其数据质量。已有业务规则和常规机器学习方法的探索性研究为区分明确超时与通信行为偏离提供了基础。

#### 3.4.2 研究方向可行

已有六类故障提供了单点缺报、成批停更、响应迟滞及反馈中断等通信记录。主站可利用传送原因区分上报方式，利用指令、确认与设定值回报核查交互内容。对拟补充的重放和信息失真场景，可从已有正常遥测片段和调控事务中选取对照记录，参照公开数据集 [16, 17] 同步保存报文变化与运行条件，分析相同出力变化在不同通信条件下的表现。

#### 3.4.3 研究方案可行

不规则时间序列建模与图学习可利用异步观测和变量间的关系估计正常行为 [23, 24, 30–32]。按测点关系分组后，既能利用多测点共同变化解释正常波动，也能分别考察测点历史与同期观测对当前读数的支持程度。调控侧可依据协议语义和业务分支缩小候选范围，利用事件关联与序列分析方法 [37, 38, 40, 41] 核查响应之间的对应关系。已有按序发令记录可用于单条事务核验，多条指令共享候选回报的情形将在补充仿真中研究。

## 4 创新点

（1）**提出结合上报方式与多测点关联的遥测通信行为表征及异常检测方法。** 将预期上报与实际到达的报文分别作为查询对象，在同一动态图中学习报文到达规律与测量值的条件分位数。比较测点自身历史和同期相关测点对待检记录的估计结果，结合历史片段重复情况，识别被其他更新掩盖的缺报及单点变化正常但与当前运行条件不符的遥测信息。

（2）**提出基于多报文联合匹配的调控通信交互异常检测方法。** 将指令与回报的对应关系置于同一组业务约束下，比较核验内容前后可同时匹配的指令数，区分响应不足与回报内容冲突。进一步利用遥测表征选择相近的历史事务，结合测点缺报和数值偏离证据，核查迟到反馈、疑似旧反馈重放及实际出力偏差。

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
