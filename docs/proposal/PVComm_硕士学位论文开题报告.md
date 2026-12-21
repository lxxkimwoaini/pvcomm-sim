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

**一是研究不规则多变量遥测通信行为的表征与异常检测。** 将各测点的上报记录作为动态图节点，依据传送原因、观测时间和测点之间的关系，分别聚合本测点历史、同站相关测点与邻站同类测点的信息。通过分组掩码学习，比较测点自身变化规律与同期多测点观测对当前读数的解释。结合预期报文的到达概率及历史片段比对，识别缺报、迟到与内容异常，分析疑似重放与正常出力波动的差异。

**二是研究调控业务约束下多类型通信事件的关联建模与异常检测。** 将指令下发、命令确认、设定值回报及关联遥测按主站可用时间组织成事件序列。以发令前的遥测表征描述运行条件，用因果 Transformer 编码同站近期交互，另用注意力掩码限定当前指令可引用的报文范围。结合两路信息，依次估计下一事件的到达间隔、类型及相应的遥测读数。结合业务时限与反馈内容核验，定位响应缺失、反馈错配和异常重复等现象，为区分通信异常与设备执行偏差提供依据。

---

## 一 研究背景、目的和意义

随着分布式光伏接入规模扩大，配电主站需要持续掌握各站点的有功功率、电压和运行状态，并根据配电网运行要求调整有功功率限值。电力系统的运行监测与控制日益依赖通信网络提供及时、可靠的信息 [1, 2]。在采用 IEC 104 的远动系统中，主站既接收各测点上送的数据，也通过同一通信通道下发指令、接收响应 [3, 4]。通信时延、数据丢失和内容失真对配电网控制的影响随业务环节和运行条件而变化 [5, 6]。

主站遥测表中的一个读数，可能来自刚收到的报文，也可能沿用上一次更新的结果。即使查阅报文记录，也不能仅凭最近一次到达时间判断测点是否正常上报。例如，某测点漏发一次周期报文，随后响应总召唤，主站读数得到了更新，周期上报的中断却容易被忽略。相反，测量值在死区内变化时，缺少主动上报符合正常通信规律。判别这两种情况需要结合上报方式确定何时应当收到哪一类报文。

通信故障与网络攻击可能产生相似的主站记录。链路中断和拒绝服务都可能使多个测点同时停更。另一类异常则保留了报文的正常节律，例如历史数据重放或虚假数据注入可能改变测量内容与当前运行状态之间的关系。主站首先需要判断哪些通信行为偏离了正常规律，以及这些偏离影响了哪项业务。

按时收到的遥测信息也可能已经陈旧。光照平稳时，连续几次有功功率读数接近是正常现象，历史报文重放也可能呈现相似的数值序列。云影经过时，相邻站点出力变化的时间和幅度又可能不同。若把测点间的关系视为固定不变，局地气象变化和正常限发都可能引起误报。因此，需要把报文的时间特征、协议语义与测量值的变化联系起来，从不同运行条件下的正常记录中学习遥测通信行为的表征，分析哪些偏离能够由运行变化解释，哪些伴随通信异常证据。

调控通信中，主站看到的有功功率变化需要联系具体指令解释。终端接受限发指令后，若可用功率低于限值，实际出力低于设定值符合正常运行规律。反过来，即使出力恰好接近目标值，也不能由此认定本次指令已获确认。旧回报重复出现时，其数值可能合理，甚至与本次设定值相同。判断它是否属于本次交互，还需了解发令前的运行状态、已经收到的确认及同期遥测的变化。

本课题研究主站如何从不规则、多变量的遥测记录中学习正常通信行为，并将这种表征用于调控过程中的多报文关联分析。前者关注某个测点何时应当更新、收到的信息是否符合当时的运行条件，后者进一步判断一组报文能否共同反映本次调控的执行过程。确定性规则用于核验明确的业务期限、确认结果和设定值，学习模型用于分析不同运行条件下的测点关联与交互变化。将异常定位到具体测点、报文和业务环节，有助于主站区分通信中断、信息失真与正常运行变化。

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

不规则时间序列研究为保留这些差异提供了方法。GRU-D 将观测间隔和缺失标记引入序列学习，使模型能够利用观测过程本身的信息 [23]。ASTGI 将不同变量在各时刻的观测建成图节点，随节点特征更新相邻关系，通过消息传递和查询节点聚合完成不规则多变量时间序列预测 [24]。在遥测通信中，预期上报时刻可能没有目标测点的记录。连续时间事件异常检测通过考察正常情况下某一时段内事件发生的可能性，度量预期事件缺席的异常程度 [25]。由此可以将“报文应否到达”与“到达后数值是否合理”分开考察。

测点之间的联系随光伏运行条件变化。邻站云信息、站群空间互补性和多站时空依赖已用于解释光伏出力的共同变化和局部差异 [26–29]。这些研究为选择相关测点提供了依据，也说明相邻站点的出力不必同步。在多变量异常检测中，图神经网络通过学习变量间的关系，用相关变量预测目标变量并据此定位异常 [30]。近期工作进一步利用变量各自的历史序列及随时间变化的变量关系，分析局部偏差和异常变量 [31, 32]。用于遥测通信时，某个邻站读数对当前测点是否有参考价值，还取决于该读数的新鲜程度、数据品质及两站的限发状态。

工业控制系统中按控制状态分别建立变量约束的方法表明，同一组测量值在不同控制阶段可能具有不同含义 [33]。电力量测重放与虚假数据注入检测也利用时间连续性及测量之间的结构关系，寻找单个数值范围检查难以发现的偏离 [34, 35]。条件分位数估计能够根据已有观测描述目标值的变化范围 [36]，适合分析不同光照和调控条件下正常波动幅度的差异。在分布式光伏场景下，重放片段可能符合测点自身的历史规律，却与同期电压、运行状态或邻站变化不符。若将各类记录一次性聚合，很难判断估计结果主要依赖哪一类信息。分别遮盖测点历史和同期相关记录，可以考察两类信息对同一读数的解释是否一致。

### 2.3 调控业务交互异常检测与电力信息物理安全

主站下发有功调控指令后，命令确认、设定值回报和有功功率更新分别提供不同的业务信息。国内已有研究利用马尔可夫链描述 IEC 104 遥控报文的转移规律，识别偏离正常遥控过程的行为 [37]。针对报文顺序异常的研究通过简化流量模型保留关键事件之间的先后关系 [38]。对允许路径上传输的 IEC 104 命令，结合协议语义和操作条件还可发现仅检查通信双方身份时遗漏的异常操作 [39]。这些方法将检查范围扩展到报文之间的关系。连续发令时，即使报文类型的排列符合常规，反馈仍可能属于另一条指令。

报文类型、到达间隔与设定值具有不同的数据形式。业务过程异常检测模型 BINet 同时考察活动顺序和事件属性，将异常定位到具体事件及其属性 [40]。Draxler 等提出的 FlexTPP 使用自回归 Transformer 处理混合类型事件序列，由离散和连续预测分支分别描述不同属性的条件分布 [41]。这些方法为分析按时到达的异常反馈提供了思路。对于光伏有功调控，同一条设定值记录可能是发令后的主动回报，也可能是总召唤引起的刷新。两者的数值可以相同，但只有前者可能满足本次回报要求。因此，预测后续事件时需要区分当前事务的直接证据与反映运行条件的背景信息。

从配电网控制效果看，通信延迟会改变控制器可用的量测及控制动作的生效时间。主动配电网电压控制、分布式能源参与自动发电控制及功率调度研究分别讨论了量测时延、指令传递延迟与通信失效的影响 [42–44]。同样的功率偏差也可能来自可用出力不足或设备调节过程。遥测侧对数据是否更新、读数是否符合运行条件的判断，可以帮助分辨主站看到的是新反馈、旧读数，还是正常的设备响应过程。

联合仿真为区分这些情况提供了条件。mosaik 和 HELICS 支持不同时间推进方式与多领域模型间的数据交换 [45, 46]，电网仿真环境和信息物理一致性研究进一步将通信行为与电力过程联系起来 [47, 48]。配电网协同恢复和电力通信检修研究则从业务依赖关系出发分析通信恢复对电网运行的作用 [49, 50]。从主站看，连接恢复后仍需核查受影响的测点是否更新、未完成的指令是否收到对应反馈。结合这些研究，本课题以调控事务为单位分析响应序列，将发令前的遥测表征用于描述运行条件，将发令后实际收到的报文用于核查响应与指令的关系。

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

[40] Nolle T, Luettgen S, Seeliger A, et al. BINet: Multi-perspective business process anomaly classification[J]. Information Systems, 2022, 103: 101458. DOI: [10.1016/j.is.2019.101458](https://doi.org/10.1016/j.is.2019.101458).

[41] Draxler F, Meng Y, Nelson K, et al. Transformers for mixed-type event sequences[C/OL]//Advances in Neural Information Processing Systems. 2025, 38[2026-12-20]. DOI: [10.52202/085713-3833](https://doi.org/10.52202/085713-3833).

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

本课题以配电主站的 IEC 104 收发记录为研究对象。学位论文第三章建立联合仿真与数据基础，第四章研究各测点的上报规律及其相互联系，第五章进一步利用第四章得到的遥测表征和异常证据，分析有功调控过程中多类报文的交互关系。各章研究内容及其关系如图 3-1 所示。

**（1）分布式光伏电力—通信联合仿真平台及异常检测数据集构建。** 依托光伏物理模型、配网潮流计算和真实 TCP/IEC 104 协议栈，整理不同采集周期、出力变化及调控条件下的通信记录。分别标注异常来源、主站可见的报文变化及业务完成情况，保留通信退化但业务按期完成的记录。针对历史数据重放和反馈内容不一致等情形，拟补充相同运行条件下的正常与异常通信记录。

**（2）基于动态图神经网络的不规则多变量遥测通信行为表征与异常检测。** 研究周期上报、主动上报和总召唤响应交织时，如何利用动态图神经网络学习测点的时间依赖与变量间的关联。按测点关系对输入记录分组，通过掩码分别考察本测点历史与其他测点的参考作用。对预期上报的测点估计报文到达概率，对已到报文核查测量值与当前运行条件的一致性，给出缺报、迟到、数据陈旧及疑似重放的判断依据。

**（3）基于混合类型事件序列建模的分布式光伏调控通信异常检测。** 研究调控指令、命令确认、设定值回报及关联遥测的时间、类型与内容如何相互制约。以发令前的遥测表征为条件，根据控制对象、传送原因和已发生的交互限定注意力范围，学习正常调控过程中的事件序列。结合反馈内容与遥测更新情况，识别响应缺失、顺序异常、异常重复及反馈错配，分析通信内容冲突与实际出力偏差的区别。

![图 3-1 课题总体研究框架及各章研究内容之间的关系](figures/图1_本课题的研究内容及其关系_深化版.png)

*图 3-1 课题总体研究框架及各章研究内容之间的关系*

### 3.2 拟解决的关键科学问题

**（1）复杂运行条件下不规则多变量遥测通信行为的有效表征与异常区分问题。**

分布式光伏出力变化既影响测量值，也会改变主动上报的频率。云影经过和通信迟滞都可能使主站在短时间内收到大量读数变化的报文。另一方面，重放历史数据可能保留单个测点的正常变化规律，却与其他测点当前的变化不符。若只学习各测点的共同趋势，局部停报和内容异常容易被掩盖，若把测点之间的关系视为固定不变，局地天气变化和限发又可能引起误报。如何从不规则多变量遥测记录中学习上报方式、时间依赖与测点关联，使表征能够适应正常运行变化，同时保留区分异常通信行为的特征，是本课题拟解决的第一个科学问题。

**（2）调控业务约束下多类型通信事件的关联建模与异常检测问题。**

分布式光伏调控过程中，命令确认与设定值回报可以先后交错，实际功率又随设备调节和可用出力逐步变化。同一数值在不同业务阶段可能具有不同含义。单条报文的类型、时刻和内容分别看来都合理，多条报文却可能无法共同解释本次交互。若只学习事件的先后顺序，容易遗漏内容冲突，若直接按出力偏差判断，又会混淆通信异常与正常调节过程。如何结合遥测通信行为表征，刻画不同类型事件之间的时间依赖、内容关联与业务约束，识别局部合理而整体异常的通信过程，是本课题拟解决的第二个科学问题。

### 3.3 拟采取的研究方案

#### （1）分布式光伏电力—通信联合仿真平台及异常检测数据集构建

平台将光伏出力计算、配网潮流和 TCP/IEC 104 通信过程相联。PV01、PV02、PV03 的采集周期分别为 2 s、5 s、10 s。主站下发有功调控指令后，终端回报接受的设定值，并上送运行状态变化后的测量值。主数据集 A 由 7 组独立的 24 h 记录组成，连续 168 h 的数据集 B 单独保留，用于独立检验。利用 A 的训练记录学习模型参数及正常范围，利用独立划分的验证记录确定检测阈值。

如图 3-2 所示，主站可用的收发记录、会话状态、发令和维护信息用于在线检测。终端记录、物理真值和故障注入信息用于离线核验。保留通信中断、传输时延增加、遥测缺失、响应迟滞、调控反馈缺失和维护后恢复异常六类场景。按测点和调控事务补充预期上报、实际接收、指令归属及业务完成标注，分别记录故障发生、主站首次获得异常证据及业务恢复的时刻。

现有数据中，同站指令按序下发。拟在隔离仿真中补充异常重复、设定值回报与指令不一致以及反馈等待期重叠等情形，选取遥测片段重放、虚假数据注入和历史反馈重放作为候选攻击场景。参考公开数据集的同步标注方式 [16, 17]，将异常来源、报文表现和业务后果分别记录。保留正常重复发令、云影变化、限发及通信退化但业务按期完成的对照记录。

![图 3-2 分布式光伏联合仿真与主站观测、离线标注的关系](figures/图2_电力通信联合仿真闭环与业务证据_深化版.png)

*图 3-2 分布式光伏联合仿真与主站观测、离线标注的关系*

#### （2）基于动态图神经网络的不规则多变量遥测通信行为表征与异常检测

**遥测记录与上报时间。** 以主站完成解析、能够使用信息的时刻作为在线判断的时间依据。将一条报文中的不同信息对象分别记录，保留它们与原报文的对应关系。第 $k$ 条记录表示为

$$
o_k=(t_k,i_k,j_k,b_k,r_k,q_k,v_k).
\tag{1}
$$

其中，$t_k$ 为主站可用时刻，$i_k$ 为站点标识，$j_k$ 为信息对象地址，$b_k$、$r_k$ 分别为类型标识和传送原因，$q_k$ 为数据品质，$v_k$ 为测量值或状态值。现有模拟量和单点状态分别采用无时标类型 `M_ME_NC_1` 和 `M_SP_NA_1`。主站按可用时刻组织记录，以距上次有效更新的时间描述更新情况，按业务规定的接收时刻核验期限。对带有可靠源端时标的补充记录，可进一步检查信息生成时间。

主站按传送原因分别记录周期上报、主动上报和总召唤响应。后两者可以刷新读数，周期上报是否到达仍按其所属轮次判断。每次建立会话后，依据稳定周期记录估计各测点周期上报的相位和预期到达时刻。以时延增加 3 s 为例，该时延已超过前两个站点采集周期的一半，按最近的预计时刻匹配可能产生错配。拟根据截至判断时刻已知的会话边界、报文次序和同轮其他测点的到达情况筛选候选轮次。若仍有多个候选，则保留轮次歧义，按有效更新间隔评价停报，不追溯改写此前的在线判断。

**观测分组与查询时刻。** 对站点 $i$ 的测点 $j$，以 $u$ 表示查询或核验时刻，以测点标识、上报方式、距上次有效更新的时间和主站已知的限发、维护等信息构成向量 $\mathbf c_{ij}(u)$。周期查询采用预期上报方式，已到报文按实际传送原因确定上报方式。从截至 $u$ 已可用的记录中分别选择本测点历史、同站相关测点和邻站同类测点，三组记录的索引集合记为 $\mathcal N_g(i,j,u)$，$g=1,2,3$。同站记录按上报方式和测量含义选取，使用同轮信息时要求轮次可辨。邻站记录按更新间隔、品质和运行条件判断是否适用。

**动态图构建与分组掩码学习。** 以 ASTGI 的观测节点与查询节点为基础 [24]，随报文到达更新三组邻域。本测点历史限于 $t_k<u$，其他测点可使用截至 $u$ 已解析的同期记录。构图前排除待检记录及其派生特征。以 $\boldsymbol\rho\in\{0,1\}^3$ 表示分组掩码，1 表示保留该组。每个保留组内，节点先编码记录 $o_k$ 及时间差 $u-t_k$，再聚合同组中更早可用的记录，得到 $\mathbf h_k(u)$。查询节点根据时间差、上报方式和测点关系计算组内注意力权重 $\alpha_{gk}$，在非空组内用 softmax 归一化。记 $m_g$ 为第 $g$ 组的可用性标记，$\mathbf a_g$ 为组内聚合向量，空组取零向量。以 $F_\theta$ 表示共享的神经网络映射，方括号表示向量拼接，则

$$
\begin{aligned}
\mathbf a_g&=\sum_{k\in\mathcal N_g(i,j,u)}\alpha_{gk}\mathbf h_k(u),\\
\mathbf z_{ij}^{(\boldsymbol\rho)}(u)&=F_\theta\!\left([\mathbf c_{ij}(u),(\rho_g\mathbf a_g,\rho_g m_g)_{g=1}^{3}]\right).
\end{aligned}
\tag{2}
$$

如图 3-3 所示，完整输入取 $\boldsymbol\rho=(1,1,1)$，相应表征简记为 $\mathbf z_{ij}(u)$。报文到达概率采用完整输入，以正常记录的二元交叉熵为损失，更新间隔按查询前的有效记录计算。核验测量值时，将 $\mathbf c_{ij}(u)$ 中的更新间隔置零，保留测点标识、上报方式与已知运行条件。在完整输入、仅用本测点历史 $(1,0,0)$、仅用相关测点 $(0,1,1)$ 和仅用邻站 $(0,0,1)$ 四种条件下，以分位数损失学习正常测量值的范围。

**缺报与迟到。** 轮次可辨时，可根据历史上报相位在预计到达时刻 $u$ 对目标测点发起查询，无须等到同轮其他报文到达。先处理当时已收到的报文，仅对尚未到达的目标继续计时。设 $T$ 为该轮目标报文的主站可用时刻，$h>0$ 为根据同类正常记录的剩余等待时间确定的观察时长，$P_0$ 表示正常通信条件下的概率。记 $\mathbf z=\mathbf z_{ij}(u)$，以 $\mathbf 1$ 表示指示函数，定义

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

**测量内容与多测点关联。** 对已到达的数值型记录，令 $u=t_k$。根据式（2）的表征 $\mathbf z_{i_kj_k}^{(\boldsymbol\rho)}(t_k)$ 及报文类型，估计正常条件下关于中位数对称的两个分位水平所对应的下界 $L_k^{(\boldsymbol\rho)}$ 和上界 $U_k^{(\boldsymbol\rho)}$ [36]，并约束下界不高于上界。以 $\epsilon_{i_kj_k}>0$ 表示由测量分辨率确定的最小尺度，定义无量纲数值偏离得分

$$
s_{\mathrm{val},k}^{(\boldsymbol\rho)}=
\frac{\max\{L_k^{(\boldsymbol\rho)}-v_k,\,0,\,v_k-U_k^{(\boldsymbol\rho)}\}}
{\max\{U_k^{(\boldsymbol\rho)}-L_k^{(\boldsymbol\rho)},\epsilon_{i_kj_k}\}} .
\tag{4}
$$

缺报与数值偏离的阈值按测点、上报方式和运行条件从正常记录中确定，式（4）对不同掩码分别确定阈值。品质无效或掩码保留的组均无可用记录时，暂停相应数值评分。

**数据陈旧与疑似重放。** 在本测点历史和相关测点均可用时，分别计算掩码 $(1,0,0)$ 和 $(0,1,1)$ 下的偏离得分。当读数符合自身历史规律却持续偏离相关测点给出的范围时，结合限发记录、邻站可用性和数据品质核查局部内容失真。若多个测点共同变化且符合当前运行条件，则可为解释单点突变提供依据。整站记录同步重复时，站内各测点之间的关系可能保持不变。若邻站记录有效且运行条件可比，则用 $(0,0,1)$ 单独估计测量值范围，结合邻站出力变化和主站发令记录核查整站读数。

对疑似重放的记录，在限定的历史时段内，从同一测点、同一上报方式的历史中选取与当前片段不重叠的等长片段，在给定时间容差内按相对到达时间依次对齐有效读数。对时间间隔相近的匹配记录，按测量分辨率归一化后计算读数及其变化量的平均绝对差。若包含明显变化的轨迹高度重复，进一步比较两段记录对应的控制指令和相关测点变化。无可靠源端时标时，以距上次有效更新的时间描述更新滞后。仅有数值偏离或轨迹重复时保留内容疑点，若同时存在报文次序、可靠时标或协议内容冲突，则标记疑似重放或信息完整性异常 [34, 35]。

#### （3）基于混合类型事件序列建模的分布式光伏调控通信异常检测

**调控通信事件序列。** 主站每次发令时记录会话、站点、控制对象、设定值和业务时限。以有功调控为例，信息对象地址 3001 对应设定指令及命令确认，1006 回报终端接受的设定值，1001 反映实际有功功率。1001 的持续更新为分析设备响应提供依据。1006 的主动回报与总召唤刷新按传送原因区分。

按主站可用时刻组织同站事件。固定第四章训练得到的编码器参数。以 $u$ 表示发令时刻，按式（2）的完整输入方式 $\boldsymbol\rho=(1,1,1)$ 保留更新间隔，将发令前一刻 $u^-$ 的关联测点表征 $\mathbf z_{ij}(u^-)$ 和可用性标记按点表顺序拼接，经线性映射后与本次指令编码共同构成起始向量。后续事件记录类型、相邻事件的时间间隔及适用的数值属性。报文方向、类型标识、信息对象地址、传送原因和确认结果用于区分事件类型。同一遥测记录只编码一次。同刻事件按可核实的接收次序排列，次序不明时按同批观测处理，不据此判定顺序异常。

**业务约束下的注意力掩码。** 根据 FlexTPP 的自回归建模方法 [41]，以事件为单位组织历史，分别编码近期交互和当前业务。近期交互分支保留同站近期事件，以识别跨事务重复和意外插入的报文。当前业务分支只引用已归属于本次指令的确认、设定值回报及点表中与控制对象关联的遥测。命令确认与设定值回报可以交错到达。总召唤刷新仅为近期交互分支提供运行背景，不能替代指令回报。

预测第 $n$ 个事件时，记起始向量和前 $n-1$ 个事件构成的历史为 $\mathcal H_{n-1}$，当前业务分支可访问的位置集合为 $B_n$，其中始终包含起始位置 0。由起始向量和已核实的业务阶段生成查询向量 $\mathbf q_n$，由位置 $r$ 的单条记录编码或起始向量生成键向量 $\mathbf k_r$，两者维数均为 $d$。记 $M_{nr}$ 为掩码，$\beta_{nr}$ 为注意力权重，则

$$
\begin{aligned}
M_{nr}&=\begin{cases}0,&0\le r<n,\ r\in B_n,\\-\infty,&\text{otherwise},\end{cases}\\
\beta_{nr}&=\operatorname{softmax}_{r}\!\left(\frac{\mathbf q_n^\top\mathbf k_r}{\sqrt d}+M_{nr}\right).
\end{aligned}
\tag{5}
$$

近期交互分支用带因果掩码的 Transformer 编码已发生的事件。当前业务分支按式（5）直接聚合允许位置的向量，各位置以自身属性和相对发令时间独立编码。两路输出拼接后预测下一事件，输出类别包括当前阶段未预期的报文。训练时，当前业务分支还单独预测下一事件，以学习指令与响应之间的关系。

**事件间隔、类型与内容的异常检测。** 如图 3-4 所示，记 $\Delta_n$ 为相邻事件在主站记录精度下的非负时间间隔，首个间隔从发令时刻算起。记 $c_n$ 为事件类型，$y_n$ 为实际有功功率等遥测量的读数。对命令确认、设定值回报等不需估计测量值的事件，$y_n$ 取唯一空值，相应条件概率为 1。以 $P_\phi$ 表示参数为 $\phi$ 的正常交互模型，将条件概率分解为 [40, 41]

$$
\begin{aligned}
P_\phi(\Delta_n,c_n,y_n\mid\mathcal H_{n-1})
={}&P_\phi(\Delta_n\mid\mathcal H_{n-1})\\
&\cdot P_\phi(c_n\mid\Delta_n,\mathcal H_{n-1})\\
&\cdot P_\phi(y_n\mid c_n,\Delta_n,\mathcal H_{n-1}).
\end{aligned}
\tag{6}
$$

模型先根据历史预测事件间隔，再结合实际间隔预测事件类型，最后以间隔和类型为条件估计遥测读数。间隔与读数按记录精度对对应区间积分，间隔分布的支持域限于非负半轴。联合预测和当前业务分支的辅助预测均以正常交互记录的负对数似然为损失，按权重求和。对同刻且次序不明的记录，统一使用该批到达前的历史和距上一批的间隔核验属性，批内不计间隔得分，整批核验后统一更新历史。

对实际间隔 $\delta_n$，用 $-\log P_\phi(\Delta_n\geq\delta_n\mid\mathcal H_{n-1})$ 衡量长时间未出现新事件的异常程度。类型与遥测读数分别用式（6）后两项的负对数评分，空值不计分。各项得分采用联合预测结果，按业务阶段确定阈值，测量值另按测点区分。逐条到达的报文在评分后加入历史。

![图 3-4 调控通信事件的注意力掩码与多属性异常检测](figures/图4_业务等待建模与站点状态估计_深化版.png)

*图 3-4 调控通信事件的注意力掩码与多属性异常检测*

**异常定位与业务核验。** 主站分别跟踪命令确认和设定值回报。周期遥测陆续到达时，尚缺的确认仍按原期限核验。对未收到的必需响应，依据业务时限判定缺失，迟到后补记实际到达时刻。明确拒绝后不再要求接受设定值的回报。授权维护和指令替代按生效时间调整后续要求。新指令属于已知输入，单独建立事务。观察中止时不把未观察到的后续事件作为训练标签。

对已到报文，先根据会话、控制对象、时序与已发生的交互确定候选指令，再按单位和精度核对回报值与指令值。归属不明的回报保留全部候选，仅作为近期交互记录，暂不据此确认任何指令已完成。一条回报至多满足一条指令。若接受设定值的回报与否定确认明确对应同一指令，则记录交互冲突。

对内容冲突或多余的回报，结合式（3）的缺报证据、式（4）的数值偏离与历史片段核查疑似重放。若设定值相符而实际出力偏低，则结合主站可获得的运行信息分析设备执行情况。图 3-5 以维护后恢复为例说明不同业务的完成条件。

![图 3-5 维护后业务恢复过程与逐项核验示例](figures/图5_逐项业务恢复核验与告警解除_深化版.png)

*图 3-5 维护后业务恢复过程与逐项核验示例*

### 3.4 可行性分析

#### 3.4.1 研究基础可行

课题组在配电网运行监测、电力信息物理系统和时序异常检测方面已有研究积累。前期已搭建多站点联合仿真平台，完成光伏物理模型、配网潮流计算与 TCP/IEC 104 协议栈的集成，实现异步遥测上送、有功调控及六类通信故障场景。主数据集 A 已完成采集与质量核验，独立数据集 B 已完成采集，后续将核验其数据质量。已有业务规则和常规机器学习方法的探索性研究为区分明确超时与通信行为偏离提供了基础。

#### 3.4.2 研究方向可行

现有六类故障场景提供了单点缺报、成批停更、响应迟滞及反馈中断等通信记录。主站可利用传送原因区分上报方式，利用指令、确认与设定值回报核查交互内容。对拟补充的重放和信息失真场景，可从已有正常遥测片段和调控事务中选取对照记录，参照公开数据集 [16, 17] 同步保存报文变化与运行条件，分析相同出力变化在不同通信条件下的表现。同站指令按序下发时，仍可从每次发令前的运行条件和后续响应中研究事件之间的依赖关系。

#### 3.4.3 研究方案可行

不规则多变量时间序列研究为动态图中的邻域选择与消息传递提供了基础 [23, 24, 30–32]。主站记录保留了上报方式、实际到达时刻和测量值，可在不同分组掩码下构造同一测点的学习目标。对调控交互，业务过程异常检测与混合类型事件序列建模分别提供了属性级异常定位和条件分布估计方法 [40, 41]。考虑到调控指令较遥测记录稀疏，拟采用层数较少、隐藏维度较小的 Transformer，在各站点间共享序列模型参数，以控制对象、上报周期和发令前的遥测表征描述差异，并与仅利用最近事件和业务规则的判断结果比较。

## 4 创新点

本课题从测点上报和调控交互两个层次研究分布式光伏通信异常检测。针对正常运行变化与通信异常表现相似、单条报文合理但交互过程存在矛盾的问题，拟在以下两方面开展创新研究。

（1）**提出一种基于分组掩码学习的多变量遥测通信异常检测方法。**

依据上报方式与测点关系构建动态图，分别遮盖目标测点的历史记录和相关测点记录，学习不同观测条件下的遥测通信行为表征。通过比较两类信息对同一读数的估计偏差，结合预期上报的到达概率，识别被其他上报掩盖的缺报和局部变化合理但与同期观测不符的异常信息。

（2）**提出一种基于注意力掩码的调控通信交互异常检测方法。**

针对总召唤刷新与主动回报的设定值相同而业务含义不同的问题，分别编码同站近期交互和当前指令的相关报文。根据控制对象、传送原因和已发生的交互设置注意力掩码，使总召唤刷新仅提供运行背景。结合发令前的遥测表征，估计事件间隔、类型与遥测读数的条件分布，并核对指令与回报内容，识别异常重复、反馈错配与内容冲突。

---

# 二、实施计划

## （一）理论、硬件要求、应达到的程度和结果

### 理论要求

（1）掌握 IEC 60870-5-104 协议交互、分布式光伏运行特性及电力—通信联合仿真方法。

（2）掌握不规则多变量时间序列建模、动态图神经网络与分位数回归方法，能够结合协议语义和测点关联分析遥测报文的到达规律与内容一致性。

（3）掌握混合类型事件序列建模、注意力机制与条件概率估计方法，能够分析调控指令、命令确认、设定值回报与关联遥测之间的关系。

### 硬件要求

- CPU：Intel Core Ultra 7 265K
- 显卡：NVIDIA GeForce RTX 5060 Ti（16GB）
- 内存：48GB
- 硬盘：2TB

### 应达到的程度和结果

（1）形成可追溯的分布式光伏电力—通信联合仿真数据基础及业务异常标注。

（2）形成基于分组掩码学习的多变量遥测通信异常检测方法，识别遥测缺报、迟到和内容异常。

（3）利用发令前的遥测表征和调控事件记录，形成基于注意力掩码的调控通信异常检测方法，定位响应缺失、异常重复与反馈错配。

（4）完成硕士学位论文撰写和答辩。

## （二）具体进度与安排

| 起讫日期 | 工作内容和要求 | 备注 |
|---|---|---|
| 2025.09—2026.12 | 梳理相关文献，明确研究问题和技术路线，完成开题。 | 已完成 |
| 2027.01—2027.06 | 完善联合仿真与数据标注，研究基于动态图神经网络的不规则多变量遥测通信行为表征与异常检测。 | 对应第三、四章 |
| 2027.07—2027.12 | 结合遥测表征与调控业务约束，研究基于混合类型事件序列建模的调控通信异常检测方法，完成方法验证。 | 对应第五章 |
| 2028.01—2028.03 | 整理研究结果，撰写并修改学位论文。 | 论文撰写 |
| 2028.04—2028.05 | 完成论文评审、答辩及归档。 | 论文答辩 |
