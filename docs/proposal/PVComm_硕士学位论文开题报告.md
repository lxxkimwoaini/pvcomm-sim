**南京信息工程大学**

**研究生学位论文（实践成果）开题报告及实施计划**

学号　［待填写］

<table>
  <tr><th>所在院（所）</th><td>计算机学院</td></tr>
  <tr><th>学科专业</th><td>计算机科学与技术</td></tr>
  <tr><th>研究生姓名</th><td>［待填写］</td></tr>
  <tr><th>学位类别</th><td>［待填写］</td></tr>
  <tr><th>导师姓名</th><td>［待填写］</td></tr>
  <tr><th>开题报告日期</th><td>［待填写］</td></tr>
  <tr><th>入学年月</th><td>［待填写］</td></tr>
</table>

南京信息工程大学研究生院

［年］　［月］　［日］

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
  <tr><td>□</td><td>□</td><td>□</td><td>□</td></tr>
</table>

**开题报告内容**

## 课题摘要

分布式光伏配电主站通过 IEC 60870-5-104（IEC 104）接收周期、越死区主动上报和总召唤响应。主站在未收到新报文时保持前值，同值按期刷新与停报后的旧值滞留容易混淆。通信时延增加可能仍在业务期限内，连接在线或重建后也可能出现遥测停报、调控反馈缺失与业务尚未恢复。仅凭流量变化或连接状态难以区分这些情况。

本课题研究两个问题。针对不规则多源遥测，分别表征测点有效更新与会话周期节律，仅在主站证据支持时关联原周期轮次。结合有效的同轮参考测点和网络观测估计正常条件下的剩余等待概率。目标测点在约定跨度后仍未到达，且正常情况下继续未到的概率较低时，形成缺报证据。邻站新鲜数据用于辅助判断目标站停更。针对遥测与调控业务，建立含右删失的响应时间模型，并以显式持续时间的隐半马尔可夫模型估计站点状态。到期硬违约由确定性业务规则判定，告警解除依据逐项业务证据，并在规则允许选择的过渡时段考虑过早解除、滞后和重复告警的代价。

本课题依托真实 TCP/IEC 104 协议栈及光伏物理—配网潮流联合仿真平台，构建覆盖三个异构站点、六类通信故障及正常业务对照的长时数据基础。在线方法使用主站单端因果观测，研究目标是识别隐性停报、估计通信退化的持续状态，并明确业务恢复的判定条件。

---

## 一 研究背景、目的和意义

在“双碳”目标与新型电力系统加速演进的背景下，大量屋顶光伏与台区分布式光伏以点多面广、装机容量异构的形态接入中低压配电网。配电主站依赖 IEC 60870-5-104（IEC 104）工业远动通信协议对分散的光伏站点执行实时遥测采集与有功功率调控（包括限发、解除限发及计划维护后的业务恢复管理）。通信链路已直接承载分布式光伏**可观、可测、可控**的业务运行能力，其可靠性关系到配电网安全监控与调控指令的有效闭环 [1, 2, 3]。

然而，在分布式光伏配电主站在线监测场景中，通信异常检测面临两类紧密交织的难题。一方面，主站侧遥测观测具有多机制混合上报与前值保持特征：不同站点的周期遥测间隔存在异构性（如 2 s、5 s、10 s），光伏出力随云影过境或工况切换越过死区时又会触发主动上报，再叠加总召唤响应；由于主站遥测表默认保持前值，连续相同的功率读数既可能是现场出力平稳并按期刷新，也可能是测点已停止上报、主站仍滞留过期旧值。课题组前期在非计划通信中断开发样例中的分析表明，业务违约期间有功功率读数并未出现空值，全部违约样本均保留了过期旧值，且部分接收超限记录实际上处于合法的授权维护期或维护后恢复宽限期，单靠空值检查或滑窗报文计数难以辨识隐性停报与合法豁免。

另一方面，通信链路状态与业务实际状态并不等价。轻度网络时延或偶发重传若落在业务期限内，并不会导致监控或调控失效，一刀切告警容易引发运维告警疲劳；相反，即便 TCP 连接与协议保活维持正常，应用层仍可能发生遥测静默停报、调控命令获肯定确认却缺失执行反馈，或维护结束后业务迟迟未恢复等静默故障。课题组前期 V0.5.1 规则基线实验发现：在主站证据齐备的有限测试事件（对应三个时间尺度仅 4、4、1 个可评估事件）上，完整在线业务规则的点级 F1 已达 1.0000；在 30 s 滑窗尺度（W30）下，随机森林剔除 9 项规则代理特征后，点级 F1 由 0.9908 降至 0.7173。[^pvcomm-v051] 这一事实揭示了明确的研究边界：对于证据齐备、到期即可唯一判定的硬业务违约，应保留确定性规则直接判定；真正需要概率统计建模的，是规则难以充分刻画的观测到达歧义、未违约通信退化程度、多业务交织下的持续异常状态以及证据不足过渡时段的恢复判定。

因此，本课题以遥测与调控业务期限为约束，面向主站单端在线因果观测场景，系统研究不规则多源遥测观测表征与缺报检测（SP1）及业务约束下的通信状态估计与恢复判定（SP2）。从理论与计算机方法价值看，本研究将单阶段流量异常分类解耦为观测到达过程建模与受业务硬约束的概率状态估计两个清晰问题，推动不规则时间序列编码、条件生存分析、隐半马尔可夫在线状态推断与代价敏感告警决策的方法融合；从电力信息物理系统应用价值看，本研究构建可追溯的电力—通信闭环联合仿真数据基础，输出指向明确受影响业务项、异常持续状态与恢复证据的可解释结果，对提升分布式光伏主站在线监测准确性与降低误告警具有实际意义。

---

## 二 国内外研究现状及存在的问题

本课题关注主站如何从 IEC 104 报文判断光伏遥测是否按期更新、调控是否完成，以及通信退化后的业务是否恢复。相关工作涉及协议报文与异步观测建模、响应等待与告警决策，以及电力—通信联合仿真。以下以 2021 年以来的研究为主，回溯直接构成方法基础的早期工作。

### 2.1 IEC 104 工业流量建模与不规则多源时序观测表征研究现状

电力工控流量检测逐步从包速率统计转向应用层协议语义。Lin 和 Nadjm-Tehrani [4, 5] 分析实际 SCADA 流量中的自发事件时间规律，并将服务端主动流量的周期性和多流相关性用于异常检测。IPAL [6] 对不同工控协议的报文及过程量进行统一表示，便于比较检测方法。国内研究已从应用层报文提取多维特征，并利用无监督自适应方法识别会话流量异常 [7, 8]。这些工作说明传送原因和报文序列有助于识别异常。对周期与主动上报交织的遥测业务，还需要明确具体测点是否应当到达，以及周期报文能否与原轮次关联。

不规则观测研究主要处理观测时刻、观测间隔及缺失信息。信息年龄研究将数据新鲜度作为独立指标 [9]。GRU-D 与 mTAN 分别用缺失掩码及时间衰减、连续时间嵌入表达不规则观测 [10, 11]。电力量测研究已引入可用性门控、观测年龄及因果前值保持 [12, 13]，国内也有针对配电量测的事件触发状态估计和多时刻缺失修复方法 [14, 15]。GRIN、SAITS 和 ImputeFormer 从变量或站点关联入手重构缺失值 [16, 17, 18]。这些方法为描述不规则观测提供了基础。主站通信检测还须保留“是否收到新报文”这一证据，否则修复后的数值会掩盖停报造成的陈旧观测。

连续时间点过程直接建模报文的到达间隔和条件风险。Shchur 等 [19] 梳理了事件历史与条件到达分布的建模方法，EasyTPP [20] 给出了可比较的事件时序基准。Liu 和 Hauskrecht [21] 将意外出现与意外缺席纳入同一检测框架，Gupta 等 [22] 研究了观测间歇中断下的点过程学习。对 IEC 104 周期遥测，正常的轮内等待、跨周期迟到和观察中断都可能表现为暂时没有报文。判断局部缺报还需结合会话周期、同轮其他测点及主站网络证据，并保留轮次不可辨时的不确定性。

分布式光伏站点之间的出力关联受云团移动、站点距离和空间互补影响。邻站云信息、站群空间互补和时空关联已用于分布式光伏出力预测 [23, 24, 25, 26]。这些结果支持把邻站变化作为现场出力的辅助背景。若邻站数据自身已陈旧，或同一云团尚未到达目标站，邻站变化对判断目标站停更的证明力会下降。

### 2.2 通信响应延迟评估、状态估计与告警恢复决策研究现状

经典累积故障检测器以正常心跳到达间隔的尾概率衡量等待异常程度 [27]。Komosny [28] 将不完整时延记录纳入生存分析，Mostafavi 等 [29, 30] 分别研究端到端时延越限与无线网络时延尾部概率。国内研究将生存分析与失效率用于低时延高可靠通信的连通度预测 [31]。这些工作给出了刻画正常等待和低概率延迟的方法。针对调控事务，行政截止、报文抑制和后续指令替代会影响如何解释等待时间。删失回归和竞争风险研究表明，完成的原因别风险与实际期限内完成概率需要分别解释 [32, 33]。因此，本课题分别描述期限前的正常响应参照与到期后的业务违约判定。

在状态识别方面，国内已有研究对 IEC 104 遥控交互建立在线马尔可夫链基准 [34]。显式持续时间 HSMM 及其缺测扩展可利用异步观测估计状态与驻留历时 [35, 36]，在线贝叶斯变点预测也能描述状态变化的时间不确定性 [37]。在主站场景下，持续遥测和离散调控事务具有不同的监测尺度，且有功报文可能同时承担遥测和执行反馈语义。站点退化估计需要确认当时哪些业务适用、主站观测是否有效，并避免同一条报文提供两次似然。

工业告警研究从阈值、延时器和异常干预时机出发。半马尔可夫告警设计和基于告警持续时间的研究分析了阈值与延时对误报、漏报的影响 [38, 39]。Dong 和 Zhang [40] 联合考虑告警触发率与解除率，电力系统的告警风暴研究利用调度历史告警进行归组和筛选 [41]，过程监测则将风险预测、处置时机与代价联系起来 [42]。分布式光伏场景还需确认各项业务是否恢复。站点链路重建后，遥测可能已刷新而原有调控仍缺少执行证据。业务硬约束据此限制告警解除，概率状态估计主要服务于证据不足的过渡时段。

### 2.3 公开 IEC 104 数据集与电力—通信联合仿真基准研究现状

电力信息物理联合仿真需要对齐电气模型的时间推进与通信报文的离散事件。mosaik 3.0 支持按时间步和离散事件组织不同模型，HELICS 提供跨域仿真同步与数据交换机制 [43, 44]。PowerRange 将联合仿真与电网控制室软件、硬件在环环境结合 [45]。国内研究讨论了电力信息物理系统的运行与演进 [2]，也将通信失效纳入配电网协同恢复模型 [46]。在 IEC 104 场景中，Behdadnia 等 [47] 将遥控交互与电网响应对齐，用于检验信息物理一致性。这些工作为同时记录通信与电气后果提供了基础，本文进一步关注主站在何时能够确认具体业务受影响或已恢复。

现有公开数据提供了多层次参照。IEC 104 试验台数据包含正常和异常通信记录 [48]。SANDI-2024 覆盖 IEC 104 和 IEC 61850，并包含实际变电站的部分正常抓包 [49]。Sherlock 提供多观测位置的 IEC 104 抓包、物理真值及正常、良性和恢复标签 [50]。Data4Cyber 则提供含分布式资源的配电管理系统通信与过程量数据 [51]。通用时序异常基准也指出，数据质量和评价口径会改变方法比较结果 [52]。对本课题所关注的遥测更新与有功调控，上述数据在业务完成证据、期限内仍可完成的退化对照，以及主站可判定时刻的标注方面仍有不足。

*表 1 代表性研究与本课题的关系*

| 研究方向 | 代表性证据 | 对本课题的启发 |
|---|---|---|
| IEC 104 流量分析 | 协议语义、主动流量节律与相关性 [5, 6, 7] | 利用测点地址和传送原因区分不同更新机制 |
| 不规则观测与事件缺席 | 数据年龄、间歇观测与意外缺席 [9, 21, 22] | 同时记录更新时刻与周期节律，区分迟到、观测中断和缺报 |
| 等待与持续状态 | 生存参照、竞争终止与显式状态持续时间 [28, 33, 36] | 按业务定义等待起止，以有效证据估计站点退化 |
| 告警解除 | 延时器、触发和解除率 [39, 40] | 根据业务恢复证据约束解除，再考虑处置代价 |
| 联合仿真与数据 | 多域同步、多位置通信和物理记录 [44, 50] | 对齐通信、业务后果和主站可判定时刻 |

### 2.4 现有研究不足总结与本研究切入点

1. **遥测观测表征。** 周期上报、主动上报、总召唤与前值保持共同影响主站观察。需要分别表达测点是否有效刷新与会话周期节律，在轮次可辨范围内区分整批迟到和局部缺报，并界定邻站辅助信息的适用条件。
2. **业务约束下的状态估计与恢复。** 确定性规则能够判定证据齐备的硬违约。期限前通信退化、持续异常状态及尚未证实恢复的过渡时段仍需概率建模。共享报文应在状态估计中计权一次，在业务层分别核验其证明作用。
3. **数据与业务标注。** 需要面向分布式光伏遥测与有功调控的联合仿真数据，将正常业务、期限内退化与实际违约作对照，并记录业务完成证据、可判定时刻及恢复状态。

学位论文第三章构建联合仿真与业务标注基础，第四章研究主站遥测表征与缺报检测，第五章研究通信状态估计与业务恢复判定。

### 参考文献

[1] 曾琦, 刘友波, 李梓玮, 等. 支持新型电力系统的5G/6G高可靠低时延电力物联网通信设计与分析[J]. 中国电机工程学报, 2024, 44(21): 8435-8443, I0009. DOI: 10.13334/j.0258-8013.pcsee.230647.

[2] 樊强, 刘东, 王宇飞, 等. 电力信息物理系统形态演进关键技术及其进展[J]. 中国电机工程学报, 2024, 44(21): 8341-8352, I0002. DOI: 10.13334/j.0258-8013.pcsee.230658.

[3] 刘文霞, 张书宁, 张艺伟, 等. 计及系统运行状态转换的含风电电力通信耦合网络连锁故障建模[J]. 中国电机工程学报, 2025, 45(3): 960-973. DOI: 10.13334/j.0258-8013.pcsee.231209.

[4] Lin C Y, Nadjm-Tehrani S. Timing patterns and correlations in spontaneous SCADA traffic for anomaly detection[C]//22nd International Symposium on Research in Attacks, Intrusions and Defenses. USENIX Association, 2019: 73-88.

[5] Lin C Y, Nadjm-Tehrani S. Protocol study and anomaly detection for server-driven traffic in SCADA networks[J]. International Journal of Critical Infrastructure Protection, 2023, 42: 100612. DOI: 10.1016/j.ijcip.2023.100612.

[6] Wolsing K, Wagner E, Saillard A, et al. IPAL: Breaking up silos of protocol-dependent and domain-specific industrial intrusion detection systems[C]//25th International Symposium on Research in Attacks, Intrusions and Defenses. ACM, 2022: 510-525. DOI: 10.1145/3545948.3545968.

[7] 王文博, 刘绚, 林海, 等. 基于深度学习的电力工控流量应用层报文异常检测[J]. 电力系统自动化, 2023, 47(11): 69-76. DOI: 10.7500/AEPS20220817001.

[8] 马力, 王丹, 计士禹, 等. 基于无监督自适应机制的电力工控流量异常检测方法[J]. 山东电力技术, 2025, 52(6): 52-61. DOI: 10.20097/j.cnki.issn1007-9904.2025.06.006.

[9] Yates R D, Sun Y, Brown D R, et al. Age of information: An introduction and survey[J]. IEEE Journal on Selected Areas in Communications, 2021, 39(5): 1183-1210. DOI: 10.1109/JSAC.2021.3065072.

[10] Che Z, Purushotham S, Cho K, et al. Recurrent neural networks for multivariate time series with missing values[J]. Scientific Reports, 2018. DOI: 10.1038/s41598-018-24271-9.

[11] Shukla S N, Marlin B M. Multi-time attention networks for irregularly sampled time series[C]//International Conference on Learning Representations (ICLR). 2021.

[12] Li S, Ding L, Wu X, et al. Continuous-time alignment and availability-gated fusion of asynchronous multi-rate power system measurements[J]. Electronics, 2026, 15(19): 4401. DOI: 10.3390/electronics15194401.

[13] Yang M, Li Y, Zhao K, et al. Observation-age-aware short-term frequency prediction in PV-integrated power systems under measurement loss[J]. Energies, 2026, 19(23): 5878. DOI: 10.3390/en19235878.

[14] 黄蔓云, 徐启颖, 孙国强, 等. 事件触发机制下配电网三相动态状态估计[J]. 电力系统自动化, 2024, 48(13): 100-108. DOI: 10.7500/AEPS20231106005.

[15] 郭凌旭, 王天昊, 黄盼, 等. 基于MLSTM-CI的配电系统多时刻量测缺失数据修复[J]. 山东电力技术, 2025, 52(8): 56-66. DOI: 10.20097/j.cnki.issn1007-9904.2025.08.006.

[16] Cini A, Marisca I, Alippi C. Filling the gaps: Multivariate time series imputation by graph neural networks[C]//International Conference on Learning Representations. 2022.

[17] Du W, Côté D, Liu Y. SAITS: Self-attention-based imputation for time series[J]. Expert Systems with Applications, 2023, 219: 119619. DOI: 10.1016/j.eswa.2023.119619.

[18] Nie T, Qin G, Ma W, et al. ImputeFormer: Low rankness-induced transformers for generalizable spatiotemporal imputation[C]//Proceedings of the 30th ACM SIGKDD Conference on Knowledge Discovery and Data Mining. ACM, 2024: 2260-2271. DOI: 10.1145/3637528.3671751.

[19] Shchur O, Türkmen A C, Januschowski T, et al. Neural temporal point processes: A review[C]//Proceedings of the 30th International Joint Conference on Artificial Intelligence. IJCAI, 2021: 4585-4593. DOI: 10.24963/ijcai.2021/623.

[20] Xue S, Shi X, Chu Z, et al. EasyTPP: Towards open benchmarking temporal point processes[C]//International Conference on Learning Representations. 2024.

[21] Liu S, Hauskrecht M. Event outlier detection in continuous time[C]//Proceedings of the 38th International Conference on Machine Learning. PMLR, 2021, 139: 6793-6803.

[22] Gupta V, Bedathur S, Bhattacharya S, et al. Learning temporal point processes with intermittent observations[C]//Proceedings of the 24th International Conference on Artificial Intelligence and Statistics. PMLR, 2021, 130: 3790-3798.

[23] Wang F, Lu X, Mei S, et al. A satellite image data based ultra-short-term solar PV power forecasting method considering cloud information from neighboring plant[J]. Energy, 2022, 238: 121946. DOI: 10.1016/j.energy.2021.121946.

[24] 阮呈隆, 李康平, 李正辉, 等. 分布式光伏集群功率短期预测的空间互补特性初探[J]. 电力系统自动化, 2024, 48(3): 42-50. DOI: 10.7500/AEPS20230518009.

[25] 张昆明, 马龙义, 章天晗, 等. 基于iDGA-LSTM的分布式光伏出力时空协同概率预测方法[J]. 电力系统自动化, 2025, 49(1): 128-138. DOI: 10.7500/AEPS20240119001.

[26] Yang Y, Liu Y, Zhang Y, et al. DEST-GNN: A double-explored spatio-temporal graph neural network for multi-site intra-hour PV power forecasting[J]. Applied Energy, 2025, 378: 124744. DOI: 10.1016/j.apenergy.2024.124744.

[27] Hayashibara N, Defago X, Yared R, et al. The φ accrual failure detector[C]//IEEE Symposium on Reliable Distributed Systems (SRDS). 2004. DOI: 10.1109/RELDIS.2004.1353004.

[28] Komosny D. General Internet service assessment by latency including partial measurements[J]. PeerJ Computer Science, 2022, 8: e1072. DOI: 10.7717/peerj-cs.1072.

[29] Mostafavi S, Dán G, Gross J. Data-driven end-to-end delay violation probability prediction with extreme value mixture models[C]//ACM/IEEE Symposium on Edge Computing (SEC). 2021. DOI: 10.1145/3453142.3493506.

[30] Mostafavi S, Sharma G P, Gross J. Data-driven latency probability prediction for wireless networks: Focusing on tail probabilities[C]//IEEE Global Communications Conference. IEEE, 2023: 4338-4344. DOI: 10.1109/GLOBECOM54140.2023.10437281.

[31] 王希, 任惠, 王威, 等. URLLC场景下信道可靠连通度预测[J]. 系统工程与电子技术, 2024, 46(5): 1810-1819. DOI: 10.12305/j.issn.1001-506X.2024.05.34.

[32] Nagpal C, Potosnak W, Dubrawski A. auton-survival: An open-source package for regression, counterfactual estimation, evaluation and phenotyping with censored time-to-event data[C]//Proceedings of the 7th Machine Learning for Healthcare Conference. PMLR, 2022, 182: 585-608.

[33] Coemans M, Verbeke G, Döhler B, et al. Bias by censoring for competing events in survival analysis[J]. BMJ, 2022, 378: e071349. DOI: 10.1136/bmj-2022-071349.

[34] 马力, 王丹, 计士禹, 等. 基于马尔可夫链的电力工控边界流量遥控行为异常检测模型[J]. 电力系统自动化, 2026, 50(3): 198–207. DOI: 10.7500/AEPS20241209006.

[35] Yu S Z, Kobayashi H. A hidden semi-Markov model with missing data and multiple observation sequences for mobility tracking[J]. Signal Processing, 2003, 83(2): 235–250. DOI: 10.1016/S0165-1684(02)00378-X.

[36] Yu S Z. Hidden semi-Markov models[J]. Artificial Intelligence, 2010, 174(2): 215–243. DOI: 10.1016/j.artint.2009.11.011.

[37] Agudelo-España D, Gomez-Gonzalez S, Bauer S, et al. Bayesian online prediction of change points[C]//Conference on Uncertainty in Artificial Intelligence (UAI). PMLR, 2020.

[38] Aslansefat K, Bahar Gogani M, Kabir S, et al. Performance evaluation and design for variable threshold alarm systems through semi-Markov process[J]. ISA Transactions, 2020, 97: 282-295. DOI: 10.1016/j.isatra.2019.08.015.

[39] Gyasi P, Wang J. Design of alarm thresholds and delay timers for non-IID process variables based on alarm durations[J]. Process Safety and Environmental Protection, 2023, 170: 1173-1187. DOI: 10.1016/j.psep.2022.12.069.

[40] Dong H, Zhang S. Design of generalized delay timers based on alarm trigger and clearance rates[J]. Process Safety and Environmental Protection, 2026, 213: 108944. DOI: 10.1016/j.psep.2026.108944.

[41] Mitrentsis G, Schmitt S, Marino D, et al. Intelligent alarm flood management for power systems[J]. Electric Power Systems Research, 2024, 235: 110774. DOI: 10.1016/j.epsr.2024.110774.

[42] Fahrenkrog-Petersen S A, Tax N, Teinemaa I, et al. Fire now, fire later: alarm-based systems for prescriptive process monitoring[J]. Knowledge and Information Systems, 2022, 64(2): 559-587. DOI: 10.1007/s10115-021-01633-w.

[43] Ofenloch A, Schwarz J S, Tolk D, et al. MOSAIK 3.0: Combining time-stepped and discrete event simulation[C]//Open Source Modelling and Simulation of Energy Systems. IEEE, 2022: 1-5. DOI: 10.1109/OSMSES54027.2022.9769116.

[44] Hardy T, Palmintier B, Top P, et al. HELICS: A co-simulation framework for scalable multi-domain modeling and analysis[J]. IEEE Access, 2024, 12: 24325-24347. DOI: 10.1109/ACCESS.2024.3363615.

[45] Bader L, Wagner E, Serror M. PowerRange: An immersive cyber range for power grid operators[J]. International Journal of Critical Infrastructure Protection, 2026, 53: 100845. DOI: 10.1016/j.ijcip.2026.100845.

[46] 钟剑, 陈晨, 别朝红. 基于SDN的配电网信息-物理协同恢复策略[J]. 中国电机工程学报, 2024, 44(11): 4193-4209, 中插3. DOI: 10.13334/j.0258-8013.pcsee.223099.

[47] Behdadnia T, Savarro D, Terruggia R, et al. Edge-ready anomaly detection using cyber–physical consistency assessment in power systems: A co-simulation-based approach[J]. International Journal of Critical Infrastructure Protection, 2026, 55: 100911. DOI: 10.1016/j.ijcip.2026.100911.

[48] Arifin M A S, Stiawan D, Suprapto B Y, et al. A novel dataset for experimentation with intrusion detection systems in SCADA networks using IEC 60870-5-104 standard[J]. IEEE Access, 2024, 12: 170553-170569. DOI: 10.1109/ACCESS.2024.3473895.

[49] Gutiérrez Mlot E D, Saldana J, Rodríguez R J, et al. A dataset to train intrusion detection systems based on machine learning models for electrical substations[J]. Data in Brief, 2024, 57: 111153. DOI: 10.1016/j.dib.2024.111153.

[50] Wagner E, Bader L, Wolsing K, et al. Sherlock: A dataset for process-aware intrusion detection research on power grid networks: Dataset paper[C]//Proceedings of the 15th ACM Conference on Data and Application Security and Privacy. ACM, 2025: 419-424. DOI: 10.1145/3714393.3726006. 数据集 v3 DOI: 10.5281/zenodo.18467070.

[51] Sen Ö, Bader L, Emara M, et al. Data4Cyber: A labeled cyber-physical dataset for distribution-grid management systems under representative OT attacks[DS/OL]. Zenodo, 2026. DOI: 10.5281/zenodo.19965384.

[52] Liu Q, Paparrizos J. The elephant in the room: Towards a reliable time-series anomaly detection benchmark[C]//Advances in Neural Information Processing Systems. 2024, 37. DOI: 10.52202/079017-3437.

---

## 三 研究内容、拟解决的关键问题、拟采取的研究方案以及可行性分析

### 3.1 研究内容

本课题拟构建分布式光伏电力—通信联合仿真数据基础，进而研究主站遥测观测表征与异常检测（SP1），以及遥测与调控业务约束下的通信状态估计与恢复判定（SP2）。三部分的关系如图 1 所示。

**（1）分布式光伏电力—通信联合仿真平台与数据集构建（对应学位论文第三章）。** 依托真实 TCP/IEC 104 协议栈和光伏物理—配网潮流联合仿真平台，构建三个异构光伏站点 PV01、PV02、PV03，采集周期分别为 2 s、5 s、10 s。覆盖 A01 非计划通信中断、A02 传输时延增加、A04 遥测缺失、A05 响应迟滞、A06 调控反馈缺失、A08 维护后恢复失败六类故障机制。主数据集 A 计划组织为 7 组独立 24 h 数据，独立数据集 B 计划记录连续 168 h 运行。结合正常调控、授权维护和未违约退化场景，关联故障作用、主站可观测证据、业务违约和恢复状态，为两个科学问题提供统一的数据基础。

**（2）面向不规则多源遥测数据的主站观测表征与异常检测（对应学位论文第四章）。**

（2.1）提出有效更新与周期节律的双时间表征方法。结合报文传送原因和品质，分别记录测点最近有效更新时间与会话周期相位。在光伏出力变化触发主动上报时识别周期上报是否按计划发生，在功率读数保持相同的情况下判断测点是否实际刷新。

（2.2）提出基于条件剩余等待的缺报检测方法。对可辨识轮次，结合已到达的同轮参考测点与主站网络观测，估计正常条件下目标测点继续未到的概率。到达预期较强而目标实际仍未到时形成缺报证据。对轮次含混或同轮证据不足的情形保留不确定性，并分析邻站功率变化在不同数据新鲜度下对站点停更判断的辅助作用。

**（3）遥测与调控业务约束下的通信异常检测与恢复判定（对应学位论文第五章）。**

（3.1）构建四类业务的正常响应时间模型。针对遥测更新、命令确认、执行反馈和维护恢复，分别界定等待起点、合格完成证据与期限，利用含删失及竞争终止信息的正常等待记录描述期限前的响应退化。到期且证据齐备的硬违约由确定性业务规则判定。

（3.2）提出基于显式持续时间的站点状态估计与业务恢复判定方法。利用去重后的主站观测估计持续迟滞与恢复过渡，结合各业务的适用条件逐项核验恢复。对证据尚不足且规则允许选择的过渡时段，依据站点退化后验比较保持与解除告警的代价。

```mermaid
flowchart TB
    Data["联合仿真平台与分层业务标注（第三章）"]
    SP1["SP1 主站遥测表征与异常检测（第四章）"]
    SP2["SP2 通信状态估计与恢复判定（第五章）"]
    Data --> SP1
    Data --> SP2
    SP1 -.->|可用遥测证据| SP2
```

*图 1 本课题的研究内容及其关系*

### 3.2 拟解决的关键问题

（1）**不规则、多源遥测观测条件下的主站观测表征与异常检测问题（SP1）。** 周期上报、主动上报和总召唤响应交织，前值保持使读数变化与报文更新脱钩。主站缺少显式批次标识，较长时延还可能使相邻轮次在观测时间上混淆。如何在可辨识条件下关联轮次，在正常到达预期较强且实际未到时辨识局部缺报，并在证据不足时保留歧义，是拟解决的第一个问题。

（2）**遥测与调控业务约束下的通信异常状态估计与恢复判定问题（SP2）。** 网络时延、业务违约及业务恢复可能发生在不同时间。持续遥测与离散调控事务共享部分报文，业务不适用与观测失效也都会造成证据缺失。如何在确定性业务规则约束下利用异步证据估计站点退化状态及持续时间，并根据逐项业务证据判定恢复，是拟解决的第二个问题。

### 3.3 拟采取的研究方案

#### （1）分布式光伏电力—通信联合仿真平台与数据集构建

将光伏出力与配网潮流计算接入真实 TCP/IEC 104 通信链路，使主站能够接收遥测，终端受理调控后能够改变仿真电力状态。对正常操作、非违约退化与通信故障，分别记录主站能看到的证据和实际业务后果。同一通信退化可能影响不同业务，是否违约以及何时恢复均按业务期限和完成证据标注。

在线检测只使用决策时已在主站完成重组并可用的数据。终端 P1、故障注入记录、物理真值、事后标签和未来报文均不得用于在线推断。

#### （2）面向不规则多源遥测数据的主站观测表征与异常检测

方案如图 2 所示。功率读数及其最近有效更新时间共同描述遥测是否刷新，周期报文另用于估计会话到达节律。设 $\mathcal A_{ij}$ 为站点 $i$、测点 $j$ 的有效报文可用时刻集合，$\hat\phi_i$ 为会话相位，$T_i^{\mathrm{cyc}}$ 为标称周期，$\omega_{ij}$ 为测点相对 IOA1001 的轮内偏移，有

$$
t_{ij}^{\mathrm{upd}}(t)=\max\{a\in\mathcal A_{ij}:a\le t\},\qquad
\hat t_{ijr}^{\mathrm{cyc}}=\hat\phi_i+rT_i^{\mathrm{cyc}}+\omega_{ij}.
\tag{1}
$$

$t$ 指当时可用报文处理后的判断时刻，无有效历史时更新年龄未知。主动上报与总召唤响应可刷新 $t_{ij}^{\mathrm{upd}}$，由周期报文单独估计 $\hat\phi_i$，以识别被非周期刷新掩盖的周期缺报。

```mermaid
flowchart TB
    P["主站报文与网络状态"]
    U["有效更新时间与读数年龄"]
    C["周期相位与候选轮次"]
    Q["起点预测正常剩余等待概率"]
    N["邻站新鲜度与功率变化"]
    M["观察终点核验未到达并评分"]
    P --> U
    P --> C --> Q
    P --> Q
    Q --> M
    U --> M
    N -.->|辅助判断停更| M
```

*图 2 主站遥测观测表征与缺报检测方法*

轮次关联依赖主站能够核验的会话边界、传输次序及候选批次。A02 开发验收的单向附加时延为 0.2、1、3 s，3 s 档实测终端到主站的 APDU 可交付时延约为 3.003 s，超过 PV01 和 PV02 的半周期，低于 PV03 的半周期。[^pvcomm-a02] 这些数值说明按最近周期匹配可能错配。新会话或重连后，先由节律稳定的周期报文建立相对相位。只有证据能排除其他轮次时，才把迟到报文关联到原轮次。正常到达窗只提供参照。相位未知或多轮仍有可能时，保留歧义，仅使用更新年龄与业务期限判断停更，节律重新得到确认后再恢复周期表征。

对轮次可辨且观测有效的目标测点，令 $T_{\mathrm{arr}}$ 为该轮的主站可用到达时刻，$\mathcal H_u$ 为判断起点 $u$ 已有的同轮测点、相位和网络证据。用离散时间条件风险模型估计各子区间的正常到达风险 $\lambda_\ell(\mathcal H_u)$，得到预测跨度 $h$ 内的正常剩余等待概率与终点缺报得分

$$
\begin{aligned}
q(u,h)&=P_0(T_{\mathrm{arr}}>u+h\mid T_{\mathrm{arr}}>u,\mathcal H_u)
=\prod_{\ell=1}^{L}\left[1-\lambda_\ell(\mathcal H_u)\right],\\
s_{\mathrm{miss}}(u,h)&=\mathbf 1\{T_{\mathrm{arr}}>u+h\}[1-q(u,h)].
\end{aligned}
\tag{2}
$$

其中 $P_0$ 为正常参照，$L$ 为预测区间数。$q$ 在 $u$ 估计，$s_{\mathrm{miss}}$ 在 $u+h$ 处理完当时可用报文后给出。只有正常继续等待的概率较低且目标实际仍未到时，才形成较强缺报证据。若观测中断或轮次转为含混，得分标为未知。缺少可靠同轮参考时，仅描述更新异常，局部缺报定位依赖同轮其他测点有效到达。

正常到达模型和后续业务等待模型均区分删失与终止。行政截止以及仅中止观测的正常会话结束，只有在给定上下文后满足非信息性条件时才按右删失处理。使原等待失去完成机会的会话结束、与退化有关的断开及结构性缺报分别记录。A04 抑制日常测点的周期、主动及总召唤上送，保留 IOA1006 和命令确认。A06 在命令受理后抑制 IOA1001 与 IOA1006 的上送。[^pvcomm-faults]

邻站信息用于辅助解释目标站停更。采用装机容量归一化后的功率变化率，根据有效邻站的更新年龄和标称周期之比赋予新鲜度权重。邻站均不可用时回到单站判断。云影传播时差和邻站本身的观测陈旧共同限制该信息的辅助价值。

#### （3）遥测与调控业务约束下的通信异常状态估计与恢复判定

方案如图 3 所示。分别定义遥测更新、命令确认、执行反馈与维护恢复的等待起点、完成证据与业务期限。由于四类业务的等待尺度不同，采用分业务位置与尺度、共享上下文斜率的 Weibull 加速失效时间（AFT）模型

$$
\begin{aligned}
\ln W_e&=\mu_{m(e)}+\boldsymbol\beta^\top\mathbf z_e+\sigma_{m(e)}\varepsilon_e,\\
\ell_0&=\sum_{e\in\mathcal E_0}\left[\delta_e\ln f_0^{(m(e))}(y_e\mid\mathbf z_e)
+(1-\delta_e)\ln S_0^{(m(e))}(y_e\mid\mathbf z_e)\right].
\end{aligned}
\tag{3}
$$

$W_e$ 为交互 $e$ 的参照等待时长，$m(e)$ 为业务类型，$\mathbf z_e$ 为启动时已知的上下文，误差 $\varepsilon_e$ 服从标准最小型极值分布。$\mathcal E_0$ 为正常参照样本，$y_e$ 为观测时长，$\delta_e$ 为合格完成指示量，$f_0^{(m)}$ 和 $S_0^{(m)}$ 为正常参照的密度和生存函数。新事务使旧事务实际失效时，旧事务作为竞争终止，按合格完成的原因别风险估计，保留退出前在险时间 [33]。符合右删失假设及已观察到的正常竞争终止均取 $\delta_e=0$，两类退出原因分别记录。对已等待 $\tau$ 的业务，以 $S_0^{(m)}(D_m\mid\mathbf z)/S_0^{(m)}(\tau\mid\mathbf z)$ 描述距期限 $D_m$ 的剩余等待。存在竞争终止时，实际完成概率还取决于终止过程。到期且证据齐备的硬违约由确定性规则判定。

```mermaid
flowchart TB
    E["主站业务证据与显式链路状态"]
    R["确定性期限规则与逐项恢复核验"]
    A["AFT 正常响应参照"]
    H["HSMM 三态估计与历时后验"]
    D["业务恢复状态与告警决策"]
    E --> R --> D
    E -->|适用与有效标记，合并共享证据| H
    A --> H --> D
```

*图 3 通信状态估计与业务恢复判定方法*

以隐半马尔可夫模型 [35, 36] 描述站点正常、持续迟滞和恢复过渡三态，退化状态集合为 $\mathcal X_{\mathrm{deg}}=\{1,2\}$，包含后两态。设 $d_b$ 为驻留分箱的左端点。状态保持时历时递增，切换时置零。基础状态时钟 $\Delta$ 约束历时分辨率，分箱内的实际历时按该时钟推进。状态 $x$ 从历时 $d$ 开始经过一步后离开的概率为 $1-S_{\mathrm{dur},x}(d+\Delta)/S_{\mathrm{dur},x}(d)$，其中 $S_{\mathrm{dur},x}$ 为驻留生存函数。尾箱采用常数危险率。由此得到状态及历时的转移核 $K_\Delta$。

正常状态以 AFT 等待分布为参照，持续迟滞状态允许更长的等待和静默，恢复过渡采用介于两者之间的等待尺度。若状态 $x$ 下的业务等待生存函数和密度分别为 $S_x^{(m)}$ 和 $f_x^{(m)}$，对已等待 $\tau^-$ 的有效业务，至 $\tau^+$ 仍未收到报文时使用生存比 $S_x^{(m)}(\tau^+)/S_x^{(m)}(\tau^-)$，合格报文到达时使用 $f_x^{(m)}(\tau^+)/S_x^{(m)}(\tau^-)$。 业务适用标记和观测有效标记限定参与更新的证据。共享的 IOA1001 按遥测更新计入一次等待或到达似然，是否同时满足执行反馈由该事务的规则核验。可独立核实的断开记录作为连接证据，事务终止和采集失效分别处理。

设 $y=(x,d)$ 为站点状态与历时，$L_n(x;t)$ 为当前时段截至判断时刻 $t$ 的有效证据似然。先由上一个时段的后验预测本期状态，再以当时可用的异步证据更新

$$
\alpha_n(y;t)=\frac{L_n(x;t)}{Z_n(t)}
\sum_{y'}K_\Delta(y\mid y',\mathbf c_n)\,\alpha_{n-1}(y').
\tag{4}
$$

$\mathbf c_n$ 为时段开始前已知的维护及业务安排，$Z_n(t)$ 为归一化因子。时段内可实时利用新增报文修正后验，状态驻留只按基础时钟推进。对$\mathcal X_{\mathrm{deg}}$求和得到站点退化后验，业务恢复仍由对应证据逐项核验。存在未恢复的硬违约时保持相应告警。证据不足且规则允许选择时，以站点退化后验权衡过早解除与滞后解除的代价，为告警解除提供依据。

### 3.4 可行性分析

#### 3.4.1 研究基础可行

课题组已完成真实 TCP/IEC 104 协议栈与光伏物理—配网潮流联合仿真平台的前期建设，具备三站运行、故障注入和分层业务核验基础。V0.5.1 开发版的规则基线与规则代理对比已经揭示有限测试事件下的规则优势及统计模型对代理特征的依赖，为划定后续研究范围提供了依据。

#### 3.4.2 研究方向可行

分布式光伏在线监测需要从主站异步观测中识别缺报，并在通信重连后核验业务恢复。两个问题分别对应不规则时间序列表征与带持续时间的概率状态估计，研究范围与现有联合仿真条件相匹配。预期结论面向三站给定场景，跨拓扑、跨设备及真实电站的适用性有待独立数据验证。

#### 3.4.3 研究方案可行

双时间表征使用主站已有的到达时刻、传送原因与品质字段。条件风险模型与共享斜率 AFT 模型以正常样本建立参照，显式持续时间模型用于研究常规规则难以描述的退化过程。周期歧义、采集失效和恢复证据不足均保留对应的未知状态，确定性业务规则可据已有证据继续工作。相关方法具备条件生存分析和半马尔可夫推断的理论基础，现有仿真场景能够支持对主要假设及适用范围的检验。

## 4 创新点

（1）**分布式光伏电力—通信联合仿真数据基础及业务异常标注。** 在真实协议交互和光伏—配网物理闭环中组织异构站点运行、典型通信故障和未违约对照，按主站证据关联业务违约与逐项恢复状态，为面向业务后果的异常检测提供可核验的数据基础。

（2）**面向 IEC 104 混合上报与前值保持的多源遥测观测表征及缺报检测方法。** 针对前值保持下读数未变与报文未更新难以区分的问题，联合表达最近有效更新和会话周期节律，保留时延导致的轮次歧义。对可辨识轮次，在正常继续等待概率较低且目标实际未到时形成缺报证据，以区分同值刷新、整批迟到和局部缺报。

（3）**遥测与调控业务约束下的通信异常状态估计与恢复判定方法。** 针对链路状态、业务违约与业务恢复不同步的问题，将业务期限规则、正常等待参照与站点持续状态估计结合，按原始证据合并共享观测。在逐项核验业务恢复的基础上，利用站点退化后验辅助证据不足时段的告警解除。

---

# 二、实施计划

## （一）理论、硬件要求、应达到的程度和结果

### 理论要求

（1）掌握 IEC 60870-5-104 协议交互、分布式光伏运行特性及电力—通信联合仿真方法。

（2）掌握不规则多源时序表征、周期相位估计和条件到达风险建模方法，能够开展主站缺报检测研究。

（3）掌握右删失生存分析、HSMM 在线推断和代价敏感决策方法，能够分析业务状态与恢复证据。

### 硬件要求

个人计算机及可运行 IEC 104 联合仿真、支持多站长时数据存储的 Linux 计算环境。CPU、显卡、内存及硬盘配置［待填写］。

### 应达到的程度和结果

（1）形成可追溯的分布式光伏电力—通信联合仿真数据基础及业务异常标注。

（2）完成主站遥测缺报检测、站点通信状态估计及业务恢复判定方法的实现与验证，分析方法适用范围。

（3）完成硕士学位论文撰写和答辩。

## （二）具体进度与安排

| 起讫日期 | 工作内容和要求 | 备注 |
|---|---|---|
| ［待填写］ | 梳理相关文献，明确研究问题和技术路线，完成开题。 | |
| ［待填写］ | 整理联合仿真平台及数据，完成业务异常标注，开展主站遥测表征及缺报检测研究。 | 对应第三、四章 |
| ［待填写］ | 开展通信异常状态估计和业务恢复判定研究，完成方法验证。 | 对应第五章 |
| ［待填写］ | 整理研究结果，撰写并修改学位论文。 | |
| ［待填写］ | 完成论文评审、答辩及归档。 | |

[^pvcomm-a02]: 课题组前期开发记录。[V0.4c A02 三站单向时延开发验收](https://github.com/lxxkimwoaini/pvcomm-sim/blob/a3ca9d77d60b09f56626019a091c359643881ce1/docs/reports/2026-11-26-v04c-a02-acceptance.md)。
[^pvcomm-v051]: 课题组前期开发记录。[V0.5.1 数据集质量修正验收](https://github.com/lxxkimwoaini/pvcomm-sim/blob/a3ca9d77d60b09f56626019a091c359643881ce1/docs/reports/2026-11-27-v051-quality.md)。
[^pvcomm-faults]: 课题组前期开发记录。[V0.4c 终端机制与 V0.4d 配对和标签](https://github.com/lxxkimwoaini/pvcomm-sim/blob/a3ca9d77d60b09f56626019a091c359643881ce1/README.md)。
