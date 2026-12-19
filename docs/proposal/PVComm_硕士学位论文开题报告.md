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

分布式光伏接入配电网后，配电主站通过 IEC 60870-5-104（IEC 104）协议采集遥测数据、下发有功调控指令。周期上报、主动上报和总召唤响应交错到达，同一测点的读数可能多次刷新而保持不变，也可能因停报而长期沿用旧值。即使报文按时到达，历史数据重放或反馈与指令不匹配仍会影响主站判断。单一超时阈值难以识别这类异常，单看功率偏差又容易把云影变化、限发或设备响应滞后误判为通信异常。

**一是研究复杂运行条件下分布式光伏遥测通信行为的表征与异常检测。** 根据报文类型和传送原因区分不同上报方式，结合到达间隔、数据品质和测量值，从不规则上报记录中学习测点的时间变化规律及其与相关测点的联系。对预期上报的测点，估计正常情况下报文在给定时段内到达的概率，识别缺报和迟到。对已收到的报文，结合更新间隔、历史片段和当前运行条件，分析数据陈旧、疑似重放及内容不一致的迹象，给出受影响的测点和判断依据。

**二是研究调控业务约束下分布式光伏通信交互过程的异常检测。** 以一次有功调控指令为起点，依据控制对象、交互顺序和业务时限关联命令确认、执行反馈与相关遥测。利用前一项研究得到的遥测表征及异常证据，分析不同调控环节的响应时间和报文内容是否与当前指令相符，识别响应缺失、迟到、顺序异常及内容不一致。通过分别核查设定值回报与实际出力变化，为主站定位通信异常所在的业务环节、区分通信异常与设备执行偏差提供依据。

---

## 一 研究背景、目的和意义

随着分布式光伏接入规模扩大，配电主站需要持续掌握各站点的有功功率、电压和运行状态，并根据配电网运行要求调整有功功率限值。电力系统的运行监测与控制日益依赖通信网络提供及时、可靠的信息 [1, 2]。在采用 IEC 104 的远动系统中，主站既接收各测点上送的数据，也通过同一通信通道下发指令、接收响应 [3, 4]。通信时延、数据丢失和内容失真对配电网控制的影响随业务环节和运行条件而变化 [5, 6]。

主站遥测表中的一个读数，可能来自刚收到的报文，也可能沿用上一次更新的结果。即使查阅报文记录，也不能仅凭最近一次到达时间判断测点是否正常上报。例如，某测点漏发一次周期报文，随后响应总召唤，主站读数得到了更新，周期上报的中断却容易被忽略。相反，测量值在死区内变化时，缺少主动上报符合正常通信规律。判别这两种情况需要结合上报方式确定何时应当收到哪一类报文。

按时收到的遥测信息也可能已经陈旧。光照平稳时，连续几次有功功率读数接近是正常现象，历史报文重放也可能呈现相似的数值序列。云影经过时，相邻站点出力变化的时间和幅度又可能不同。若把测点间的关系视为固定不变，局地气象变化和正常限发都可能引起误报。因此，需要把报文的时间特征、协议语义与测量值的变化联系起来，从不同运行条件下的正常记录中学习遥测通信行为的表征，分析哪些偏离能够由运行变化解释，哪些伴随通信异常证据。

有功调控进一步提出了报文之间的对应问题。主站连续下发两条指令时，前一条指令的迟到反馈可能落在后一条指令的等待期内。若只核查是否收到反馈，两次交互都可能被错误解释。命令得到肯定确认后，还需分清终端接受的设定值与设备实际达到的功率。可用功率低于限值时，实际出力低于设定值符合正常运行规律。只有把反馈与具体指令关联起来，结合相关遥测的更新时间和内容，才能判断偏差出现在哪个环节。

本课题从主站可获得的通信记录出发，先研究复杂运行条件下遥测通信行为的表征与异常检测，再将测点级判断用于调控通信交互过程的异常检测。前者回答某项遥测应否更新、所传信息是否与当前观测相符，后者进一步判断这些信息能否作为本次调控的有效反馈。研究结果可为主站发现被其他上报掩盖的缺报、追溯异常反馈所属事务和定位受影响的通信环节提供依据。

---

## 二 国内外研究现状及存在的问题

### 2.1 工业控制系统通信异常检测与 IEC 104 协议分析

工业控制网络中的通信通常由采集周期、控制逻辑和设备状态共同决定。对周期轮询，报文间隔可以反映通信节律。对由终端主动发送的报文，到达间隔还取决于现场事件。Lin 和 Nadjm-Tehrani 从 IEC 104 自发报文的时间分布和不同数据流的相关性入手，进一步分析了服务端主动发送流量的协议特征 [7, 8]。这些工作表明，即使缺少固定的请求与响应配对，报文之间仍存在可用于异常检测的时间联系。对分布式光伏站点而言，出力快速变化可能使主动上报集中出现，判断流量突增的含义还需知道哪些测点因何上报。

协议解析使检测对象从连接和流量细化到具体操作。IPAL 将不同工业协议的报文转换成统一的消息表示，保留通信对象、操作和过程数据，便于在不同协议上研究检测方法 [9]。国内电力工控研究从应用层报文中提取字段特征，利用深度学习和无监督自适应方法识别异常流量 [10, 11]。针对 IEC 104，有状态协议分析将当前报文放回已有的通信过程，检查报文与协议状态是否相符 [12]。例如，两个报文携带相同的有功功率值，但传送原因分别为周期上报和响应总召唤，两者对核查周期更新的意义不同。保留信息对象地址、类型标识和传送原因，才能把异常具体到某个站点的某次上报。

检测方法能够回答什么问题，还取决于数据中保留了哪些信息。IEC 104 入侵检测综述从协议真实性、数据来源和评价条件等方面比较了已有工作 [13]。配电网和变电站公开数据集提供了不同攻击条件下的协议流量，可用于研究连接和报文行为变化 [14, 15]。Sherlock 将多处采集的 IEC 104 流量与设备日志、电网运行记录对应起来，便于追溯通信事件与物理过程的关系 [16]。Data4Cyber 将分布式能源管理场景中的过程数据、网络记录与攻击阶段关联起来，为分析通信内容与运行状态的偏离提供了实例 [17]。

在主站开展在线检测时，终端日志和物理过程真值通常只能用于事后核验。一次链路异常可能跨越多个测点的上报周期，也可能在调控时限内恢复。仅有异常来源和起止时间，难以确定漏掉了哪一次更新、哪一条指令仍缺少反馈。分布式光伏通信异常检测需要把协议记录分别关联到测点的上报过程和主站发起的调控事务。

### 2.2 多变量时序表征与遥测通信异常检测

配电网量测来自不同采集装置，主站在同一时刻读到的各项数值往往对应不同的采样时间。事件触发状态估计利用量测变化决定是否传输，连续缺失数据修复则利用历史信息补足状态估计所需的输入 [18, 19]。针对异步、多速率量测，已有研究在时间对齐时保留观测是否可用的信息，在含光伏的电力系统中还考虑了沿用旧值的时长 [20, 21]。这一区别对通信检测尤其重要。补出的数值可以支持运行估计，却不能说明主站收到了新报文。

信息年龄以接收端已获得的最新信息在源端的生成时刻为计时依据 [22]。当遥测报文缺少可靠源端时标时，主站能直接计算的是距上一次有效接收经过的时间。历史数据被重新发送时，两种时间可能相差很大。因而，识别数据陈旧需要区分报文何时到达、内容对应何时以及最近一次有效更新属于何种上报。

不规则时间序列研究为保留这些差异提供了方法。GRU-D 将观测间隔和缺失标记引入序列学习，使模型能够利用观测过程本身的信息 [23]。ASTGI 按变量与时间组织观测点，依据查询位置选择邻近观测并在图上传播信息，处理不同变量观测时刻不一致的问题 [24]。在遥测通信中，预期上报时刻可能没有目标测点的记录。连续时间事件异常检测通过考察正常情况下某一时段内事件发生的可能性，度量预期事件缺席的异常程度 [25]。由此可以将“报文应否到达”与“到达后数值是否合理”分开考察。

测点之间的联系随光伏运行条件变化。邻站云信息、站群空间互补性和多站时空依赖已用于解释光伏出力的共同变化和局部差异 [26–29]。这些研究为选择相关测点提供了依据，也说明相邻站点的出力不必同步。在多变量异常检测中，图神经网络通过学习变量间的关系，用相关变量预测目标变量并据此定位异常 [30]。近期工作进一步利用变量各自的历史序列及随时间变化的变量关系，分析局部偏差和异常变量 [31, 32]。用于遥测通信时，某个邻站读数对当前测点是否有参考价值，还取决于该读数的新鲜程度、数据品质及两站的限发状态。

工业控制系统中按控制状态分别建立变量约束的方法表明，同一组测量值在不同控制阶段可能具有不同含义 [33]。电力量测重放与虚假数据注入检测也利用时间连续性及测量之间的结构关系，寻找单个数值范围检查难以发现的偏离 [34, 35]。条件分位数估计能够根据已有观测描述目标值的变化范围 [36]，适合分析不同光照和调控条件下正常波动幅度的差异。对分布式光伏主站，关键在于先根据协议语义确定哪些观测可比，再根据当时可用的测点记录判断偏离程度。当出力偏差缺少时标、报文次序或协议内容方面的佐证时，仍需保留对变化原因的判断余地。

### 2.3 调控业务交互异常检测与电力信息物理安全

主站下发有功调控指令后，命令确认、设定值回报和有功功率更新分别提供不同的业务信息。国内已有研究利用马尔可夫链描述 IEC 104 遥控报文的转移规律，识别偏离正常遥控过程的行为 [37]。针对报文顺序异常的研究通过简化流量模型保留关键事件之间的先后关系 [38]。对允许路径上传输的 IEC 104 命令，结合协议语义和操作条件还可发现仅检查通信双方身份时遗漏的异常操作 [39]。这些方法将检查范围扩展到报文之间的关系。连续发令时，即使报文类型的排列符合常规，反馈仍可能属于另一条指令。

调控事件间隔不规则，不同响应还受前序事件影响。时间点过程通过事件历史描述后续事件发生的时间和类型 [40]。连续时间状态空间模型可以在相邻事件之间描述状态演化，在新事件到达时更新状态，用于估计不同类型事件的条件强度 [41]。对于调控事务，肯定确认、明确拒绝和指令被替代分别对应不同的后续要求。若将所有未收到反馈的记录视为同一种等待，正常结束的事务也会产生异常得分。因此，分析下一项响应何时出现，首先要判明当前事务还需要哪些响应。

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

[41] Chang Y, Boyd A, Xiao C, et al. Deep continuous-time state-space models for marked event sequences[C]//Advances in Neural Information Processing Systems. 2025, 38: 162672-162713. DOI: [10.52202/085713-5431](https://doi.org/10.52202/085713-5431).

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

本课题以配电主站接收和发出的 IEC 104 报文为研究对象。一次遥测更新既反映测点的上报行为，也可能为核查调控指令提供反馈。围绕这一联系，学位论文第三章建立数据基础，第四章研究测点上报过程，第五章将第四章的检测结果用于具体调控事务。图 3-1 以周期缺报和站点响应等待为例说明两章之间的信息传递。

**（1）分布式光伏电力—通信联合仿真平台及异常检测数据集构建。** 依托光伏物理模型、配网潮流计算和真实 TCP/IEC 104 协议栈，整理不同采集周期、出力变化及调控条件下的通信记录。分别标注异常来源、主站可见的报文变化及业务完成情况，保留通信退化但业务按期完成的记录。针对历史数据重放和反馈内容不一致等情形，拟补充相同运行条件下的正常与异常通信记录。

**（2）复杂运行条件下分布式光伏遥测通信行为的表征与异常检测。** 研究周期上报、主动上报和总召唤响应交织时，如何利用测点历史、同站相关变量与邻站可用观测学习遥测通信行为。根据报文的预期到达时间和实际更新情况识别缺报及迟到，结合更新间隔、协议字段和测量序列的变化分析陈旧数据、疑似重放和信息完整性异常。输出测点的遥测表征、异常程度、证据来源及适用时间。

**（3）调控业务约束下分布式光伏通信交互过程的异常检测。** 从主站发令记录出发，研究命令确认、执行反馈及关联遥测与指令之间的对应关系。结合第四章提供的测点表征和异常证据，分析不同业务分支下响应的顺序、时限与内容，定位缺失、迟到、顺序异常和内容不一致发生的交互环节。对存在多种解释的反馈，分别保留事务归属和异常原因的判断结果。

![图 3-1 遥测通信检测与调控交互检测的关系及站点等待分析示例](figures/图1_本课题的研究内容及其关系_深化版.png)

*图 3-1 遥测通信检测与调控交互检测的关系及站点等待分析示例*

### 3.2 拟解决的关键科学问题

**（1）复杂运行条件下分布式光伏遥测通信行为的表征与异常检测问题。**

遥测记录同时受到光伏运行过程和报文上报机制的影响。云影经过会改变出力，也可能触发多个测点主动上报。通信迟滞则可能使不同时刻的测量集中到达。两种情况下主站都能观察到报文密集、读数快速变化。另一方面，历史数据重放可能保留正常的数值范围和局部变化规律，单看数值或时间间隔都难以发现。核心困难在于从异步记录中分辨哪些变化可以由上报机制和运行条件解释，哪些变化破坏了正常的时间或内容联系。需要研究如何根据传送原因和观测时间选取相关记录，使学得的表征既能反映多测点的共同变化，又能保留特定测点应报未报、内容过时或与其他报文冲突的证据。

**（2）调控业务约束下分布式光伏通信交互过程的异常检测问题。**

单条遥测记录合理，仍可能与当前指令无关。相邻指令的响应时间可能重叠，确认和反馈又可能与周期遥测交错到达。若按照最近一次发令配对，迟到反馈可能掩盖另一条指令的缺失。反之，明确拒绝、后续指令替代或授权维护会改变原本应当出现的响应。核心困难在于事务归属信息不完整时，如何依据已发生的交互确定仍然有效的业务要求，并利用第一项研究提供的遥测时间与内容证据，区分正常业务分支、交互关系异常和设备执行偏差。为此需要同时考察一条反馈能否归入该事务，以及归入后是否符合其顺序、时限和内容要求。

### 3.3 拟采取的研究方案

#### （1）分布式光伏电力—通信联合仿真平台及异常检测数据集构建

平台将光伏出力计算、配网潮流和 TCP/IEC 104 通信过程相联。PV01、PV02、PV03 的采集周期分别为 2 s、5 s、10 s。主站下发有功调控指令后，终端回报接受的设定值，并上送运行状态变化后的测量值。主数据集 A 由 7 组独立的 24 h 记录组成，连续 168 h 的数据集 B 单独保留，用于独立检验。利用 A 的训练记录学习模型参数及正常范围，利用独立划分的验证记录确定检测阈值。

如图 3-2 所示，主站可用的收发记录、会话状态、发令和维护信息用于在线检测。终端记录、物理真值和故障注入信息用于离线核验。保留通信中断、传输时延增加、遥测缺失、响应迟滞、调控反馈缺失和维护后恢复异常六类场景。按测点和调控事务补充预期上报、实际接收、指令归属及业务完成标注，分别记录故障发生、主站首次获得异常证据及业务恢复的时刻。

现有数据中，同站指令按序下发。拟在隔离仿真中补充相邻指令反馈等待期重叠、回报内容与指令不一致等情形，并从历史数据重放、虚假数据注入等场景中选取代表性案例。参考公开数据集对通信记录和物理过程的同步标注方式 [16, 17]，保留相同运行条件下的正常记录，以区分异常报文与云影变化、限发及设备响应。

![图 3-2 分布式光伏联合仿真与主站观测、离线标注的关系](figures/图2_电力通信联合仿真闭环与业务证据_深化版.png)

*图 3-2 分布式光伏联合仿真与主站观测、离线标注的关系*

#### （2）复杂运行条件下分布式光伏遥测通信行为的表征与异常检测

**遥测记录与上报时间。** 以主站完成解析、能够使用信息的时刻作为在线判断的时间依据。将一条报文中的不同信息对象分别记录，保留它们与原报文的对应关系。第 $k$ 条记录表示为

$$
o_k=(t_k,i_k,j_k,b_k,r_k,q_k,v_k).
\tag{1}
$$

其中，$t_k$ 为主站可用时刻，$i_k$ 为站点标识，$j_k$ 为信息对象地址，$b_k$、$r_k$ 分别为类型标识和传送原因，$q_k$ 为数据品质，$v_k$ 为测量值或状态值。现有模拟量和单点状态分别采用无时标类型 `M_ME_NC_1` 和 `M_SP_NA_1`。主站按可用时刻组织记录，以距上次有效更新的时间描述更新情况，按业务规定的接收时刻核验期限。对带有可靠源端时标的补充记录，可进一步检查信息生成时间。

主站按传送原因分别记录周期上报、主动上报和总召唤响应。后两者可以刷新读数，周期上报是否到达仍按其所属轮次判断。每次建立会话后，依据稳定周期记录估计各测点的周期上报的相位和预期到达时刻。以时延增加 3 s 为例，该时延已超过前两个站点采集周期的一半，按最近的预计时刻匹配可能产生错配。拟根据截至判断时刻已知的会话边界、报文次序和同轮其他测点的到达情况筛选候选轮次。若仍有多个候选，则保留轮次歧义，按有效更新间隔评价停报，不追溯改写此前的在线判断。

**多测点遥测通信行为表征。** 对站点 $i$ 的测点 $j$，以 $u$ 表示查询或核验时刻，以测点标识、上报方式、距上次有效更新的时间和主站已知的限发、维护等信息构成向量 $\mathbf c_{ij}(u)$。周期查询采用预期上报方式，已到报文按实际传送原因确定上报方式。从截至 $u$ 已可用的记录中分别选择本测点历史、同站相关测点和邻站同类测点，三组记录的索引集合记为 $\mathcal N_g(i,j,u)$，$g=1,2,3$。同站记录按上报方式和测量含义选取，使用同轮信息时要求轮次可辨。邻站记录按更新间隔、品质和运行条件判断是否适用。

结合不规则时间序列与图学习研究 [23, 24, 30–32]，拟将遥测记录作为节点，随报文到达更新节点之间的联系，并按三类关系分别聚合。令 $\mathbf h_k(u)$ 为由记录 $o_k$ 及时间差 $u-t_k$ 编码得到的定长向量，对给定的 $(i,j,u)$，组内权重简记为 $\alpha_{gk}$，$m_g$ 为该组是否有可用记录的指示量。令 $\mathbf a_g$ 表示各组聚合结果，$F_\theta$ 为参数为 $\theta$ 的映射，方括号表示向量拼接，则测点在时刻 $u$ 的表征为

$$
\begin{aligned}
\mathbf a_g&=\sum_{k\in\mathcal N_g(i,j,u)}\alpha_{gk}\mathbf h_k(u),\\
\mathbf z_{ij}(u)&=F_\theta\!\left([\mathbf c_{ij}(u),\mathbf a_1,\mathbf a_2,\mathbf a_3,m_1,m_2,m_3]\right).
\end{aligned}
\tag{2}
$$

非空组内，依据时间差、上报方式和测点关系学习非负权重，使其和为 1。空组取零向量且 $m_g=0$。本测点历史限于 $t_k<u$，相关测点可使用截至 $u$ 已完成解析的同期记录，包括同一报文中的其他测点。聚合时排除待检记录及由其数值计算的特征。拟以动态图聚合为主，用正常记录中的报文到达情况和测量值作为学习目标。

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

![图 3-3 基于动态图的周期遥测缺报检测示例](figures/图3_多源遥测时序表征与单点缺报检测_深化版.png)

*图 3-3 基于动态图的周期遥测缺报检测示例*

**数据新鲜度与内容一致性。** 对已到达的数值型记录，令 $u=t_k$，以式（2）的测点表征及当前报文类型为条件，估计正常测量值的下分位数和上分位数 $L_k$、$U_k$ [36]。两个分位水平关于 0.5 对称，按正常记录确定，并约束 $L_k\le U_k$。待检值 $v_k$ 仅用于与估计范围比较。对 $i=i_k$、$j=j_k$，令 $\epsilon_{ij}>0$ 为依据测量分辨率确定的最小尺度，其量纲与测量值相同，定义无量纲偏离得分

$$
s_{\mathrm{val},k}=
\frac{\max\{L_k-v_k,\,0,\,v_k-U_k\}}
{\max\{U_k-L_k,\epsilon_{ij}\}} .
\tag{4}
$$

缺报和数值偏离的判定阈值分别依据同类测点在相近运行条件及相同上报方式下的正常得分分布确定。品质无效时保留品质标记，暂停数值评分。

历史数据重放时，单个测量值仍可能落在正常范围内。拟从同一测点、同一上报方式的记录中选取与当前片段不重叠的历史片段。以各片段首条记录为时间起点，按相对到达时间依次匹配有效读数。对时间间隔相近的连续匹配记录，比较读数及其变化量，按测量分辨率归一化后计算平均绝对差。对高度相似且包含明显变化的片段，进一步核查报文次序、控制指令和相关测点的同期变化。仅有数值偏离或片段重复时，记录信息一致性疑点。同一链路上传输的测量值可帮助解释运行变化，若另有报文时序或协议内容冲突，再标记疑似重放或完整性异常 [33–35]。

#### （3）调控业务约束下分布式光伏通信交互过程的异常检测

**调控事务与报文关联。** 主站每下发一条指令，即为本次交互建立一条事务记录，保存会话、站点、控制对象、发令时刻、设定值和适用时限。依据站点点表将控制对象与反馈测点对应起来。例如，本课题中信息对象地址 3001 对应有功设定指令，1006 回报终端接受的设定值，1001 反映实际有功功率。三者分别用于核对主站发令、终端接受的内容和后续运行变化。

直接从主站原始收发报文中提取确认和反馈记录，先依据会话、控制对象、报文类型及已发生的交互确定候选事务，再核对回报值。这样可保留数值不符的确认报文。对等待期重叠的指令，若不同归属会改变判断，则暂记为归属未定。若所有候选均违反同一约束，可报告该项异常。

**交互顺序与响应时间。** 根据尚需核验的响应确定事务所处阶段 [37–39]。发令后，命令确认与设定值回报可以交错到达。若先收到地址 1006 的主动上报，则记录回报内容，继续核查地址 3001 的命令确认。肯定确认先到时，仍需核验相应回报。明确拒绝后不再等待执行反馈。若设定值回报与否定确认均能唯一归属于同一指令，且前者表明终端已接受该设定值，则记录两条报文之间的矛盾。授权维护按规定范围豁免，新指令替代旧指令时保留旧事务已经发生的超时。

在每个阶段内，按预先确定的时间边界划分等待区间，估计下一项响应的类别和到达时间 [40, 41]。记 $m$ 为事务，$b$ 为阶段，$\ell$ 为该阶段内从 1 开始的区间序号。设 $\mathcal D_{mb}$ 为当前阶段允许的响应类别集合，另以 0 表示整个区间无响应。对区间起点仍在等待的事务，记 $\mathcal C_{mb\ell}$ 为已知的交互历史、业务时限、已等待时长、区间宽度及阶段开始时可用的遥测信息。

拟用多项逻辑回归估计区间响应概率，以无响应为参照类，令 $g_\phi(\mathcal C_{mb\ell},0)=0$。其余类别的评分函数 $g_\phi$ 由随业务阶段和等待时段变化的截距项与上下文变量的线性项组成，以描述响应概率随等待时间先升后降等变化。根据正常记录中各区间首个响应的类别或无响应标记估计参数 $\phi$。令 $p_{mb\ell}(d)$ 为类别 $d$ 的条件概率，$A_{mb\ell}$ 为连续等待至本区间末的累积得分，则

$$
\begin{aligned}
p_{mb\ell}(d)&=\frac{\exp\{g_\phi(\mathcal C_{mb\ell},d)\}}
{\sum_{c\in\mathcal D_{mb}\cup\{0\}}\exp\{g_\phi(\mathcal C_{mb\ell},c)\}},\quad d\in\mathcal D_{mb}\cup\{0\},\\
A_{mb\ell}&=-\sum_{r=1}^{\ell}\log p_{mbr}(0).
\end{aligned}
\tag{5}
$$

发令后，肯定确认、否定确认和设定值回报均可能首先到达。若首个响应可与多条指令关联，则分别计算各候选事务的 $p_{mb\ell}(d)/[1-p_{mb\ell}(0)]$。该比值 $p_{mb\ell}(d)/[1-p_{mb\ell}(0)]$ 表示已知该区间有响应时首个响应属于实际类别 $d$ 的条件概率，作为核查归属的辅助依据。

等待得分仅由无响应概率计算，初始值为零。每完整观测一个无响应区间，累积得分增加该区间无响应概率的负对数。收到合法响应时，保留此前的等待得分，按尚需核验的响应进入下一阶段或结束事务。新阶段重新累计，原业务期限不变。正常早到和合法拒绝均按实际业务分支处理。区间末到达的响应计入本区间。到达观察截止时刻，或因正常会话结束、授权维护、指令替代及采集失效而中止观察时，仅对已完整观测的无响应区间计分。

依据同阶段正常等待得分的分布评价迟滞程度。对归属明确且违反先后约束或业务时限的事件，直接记录违规环节。同刻报文按可核实的接收顺序处理，顺序或归属不明时暂缓相应判断。图 3-4 以连续时间模型为例展示等待过程及其站点汇总，具体异常定位到相应事务和业务环节。

![图 3-4 调控交互中响应等待与站点异常区间分析示例](figures/图4_业务等待建模与站点状态估计_深化版.png)

*图 3-4 调控交互中响应等待与站点异常区间分析示例*

**反馈内容与遥测证据核验。** 设当前阶段起点为 $u$，$u^-$ 表示该阶段开始前的时刻。式（5）采用此时已获得的关联测点表征 $\mathbf z_{ij}(u^-)$ 及可用性标记描述运行条件。式（3）的缺报得分与式（4）的数值偏离得分分别用于定位缺失测点和核查反馈内容，不参与正常等待概率估计。同一条遥测可同时用于测点更新和调控核验，在事务序列中只记作一次事件。

对唯一匹配且回报有效的事务，按约定的单位、量化精度和设定值处理规则，核对终端回报与主站指令。若报文按时到达、回报内容却与该指令冲突，则记录内容不一致及对应的报文对。若设定值相符而实际出力偏低，则结合可用功率、设备状态及式（4）的偏离得分分析运行条件。缺乏独立通信证据时，保留执行结果待核查的判断。对受影响的业务，分别记录首次异常证据、超时和后续有效响应。维护结束后的核验示例如图 3-5 所示，连接重建、遥测恢复与反馈恢复分别依据相应记录确定。

![图 3-5 维护后业务恢复过程与逐项核验示例](figures/图5_逐项业务恢复核验与告警解除_深化版.png)

*图 3-5 维护后业务恢复过程与逐项核验示例*

### 3.4 可行性分析

#### 3.4.1 研究基础可行

课题组在配电网运行监测、电力信息物理系统和时序异常检测方面已有研究积累。前期已搭建多站点联合仿真平台，完成光伏物理模型、配网潮流计算与 TCP/IEC 104 协议栈的集成，实现异步遥测上送、有功调控及六类通信故障场景。主数据集 A 已完成采集与质量核验，独立数据集 B 已完成采集，后续将核验其数据质量。已有业务规则和常规机器学习方法的探索性研究为区分明确超时与通信行为偏离提供了基础。

#### 3.4.2 研究方向可行

主站能够从报文及业务记录中获取测点地址、传送原因、接收时刻、发令内容及响应信息。通过区分有功测量值与设定值回报，可在同一条调控记录中分别考察通信内容和物理响应。现有场景中的时延增加、遥测缺失和通信中断可用于研究更新时效性，响应迟滞、调控反馈缺失和维护后恢复异常可用于研究事务等待及完成条件。针对逐测点上报及事务归属，拟结合终端记录和主站报文细化已有标注。公开数据集提供了通信记录与运行过程同步标注的实例 [16, 17]，可为补充信息完整性异常场景提供依据。

#### 3.4.3 研究方案可行

不规则时间序列建模和多变量异常检测研究已给出利用观测间隔、历史序列与相关变量估计正常行为的方法 [23, 24, 30–32]。对遥测上报，预期时段内有无报文和实际收到的测量值可分别作为学习目标，因而可以利用正常通信记录建立到达与内容两方面的判断依据。对调控交互，主站发令记录提供事务起点，协议语义和业务规定给出可核验的响应要求。结合事件序列分析 [37, 38, 40, 41]，可将遥测侧已获得的时间与内容证据用于判断反馈归属，进一步分析按时到达但与当前事务不符的报文。

## 4 创新点

（1）**提出区分上报方式的多测点遥测通信行为表征与异常检测方法。** 根据传送原因区分测点读数刷新与周期上报完成，按报文可用时间选择同站及邻站相关观测。在同一测点表征基础上，分别估计预期报文的到达概率和当前运行条件下测量值的正常范围，结合历史片段比对与协议证据识别被其他上报掩盖的缺报及按时到达的异常信息。

（2）**提出结合指令与反馈对应关系的调控通信交互异常检测方法。** 依据控制对象和已发生的交互确定反馈可能所属的事务，将反馈归属判断与内容核验分开。利用遥测表征和更新证据，按业务阶段分析响应类型、等待时间及内容是否符合当前指令，识别跨事务错配、顺序异常和反馈缺失，区分报文内容冲突与实际出力偏差。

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
