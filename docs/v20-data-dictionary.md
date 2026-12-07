# PVComm V2.0正式数据字典

发布版本为2.0；复用0.5.1-features.1、0.5.1-dataset.1和既有分层标签契约，不修改其定义。
实际数量/缺测/分区/事件覆盖见statistics.json；release.json仅在全量独立QC完成后存在。

| 文件/字段 | 单位和含义 | 边界 |
|---|---|---|
| runs.jsonl、raw_structured_index.json | 每个有效独立运行、物理/协议文件及SHA、采集与场景时钟、来源路径 | 索引，不作为X |
| split/assignment.json | 先冻结的日期/配对/云实现传递连通分组及角色 | 来源元数据，不作为X |
| W10/W30/W60/features-M*/features.parquet | sample_id与原M0=13/M1=22/M2=39个float64可空字段 | 仅白名单列作为X；sample_id不是特征 |
| labels.parquet | label_at_end、label_any、observable_at_end、anomaly_overlap_ratio、label_status、finding_ids | 事后标签独立于特征 |
| index.parquet | run/station、窗口[start,end)、latest_input_available_at、partition/group_id | 与特征逐行关联，不拼入X |
| rules.parquet | 原业务规则输出 | 单独的规则对照，不当创新模型 |
| scope和contract Arrow metadata | M0/M1/M2及0.5.1-features.1 | 防止列名单或数据层混淆 |
| event_coverage.json | 原始业务违约事件、首次在线可辨识、恢复/截尾、各尺度evaluable/no_sample_endpoint等状态 | 运行/事件/窗口分别统计 |
| feature_evidence_qc/leakage_report | 独立P0重组时间/特征复算、来源隔离、标签/窗口映射及SHA | QC，不作为X |
| master_events*.jsonl | 主站实际收发及ts_event_utc_ns、ts_mono_ns、available_at、品质和COT | M2实际可观测证据 |
| IOA1001 / 1005 / 1006 / 1008 | 实际有功kW / 辐照度W/m² / 已接受目标kW / 可用功率kW | 同一IEC104链路；1005未新增进39项M2 |
| parsed/iec104_apdu、objects | ASDU/type/COT/IOA、P0包引用、重组available_at | M1；只在available_at<end时可用 |
| raw/pcap/primary.pcap | 主站P0真实TCP/IEC104抓包 | 原始证据 |
| diagnostic_rtu*.pcap、终端内部日志 | 三路P1、接受/执行/故障/恢复旁证 | Oracle，不补充M2缺测 |
| electrical_state*.jsonl/source | pvlib_station_spatial_v1场站物理记录 | Oracle |
| ghi_w_m2/dni_w_m2/dhi_w_m2 | 九点代表性透射率作用后的有效GHI/DNI/DHI，W/m² | 合成空间扰动作用于历史背景 |
| source_ghi_w_m2、source_weather_ts | 历史小时全天空GHI及来源UTC | 非实测秒级气象 |
| optical_transmittance、optical_transmittance_mean | 站点9点等权代表性透射率，无量纲 | 非独立气象观测 |
| poa_w_m2、cell_temp_c | pvlib倾斜面辐照度、SAPM等效温度 | W/m²、°C |
| p_dc_available_kw | 聚合可用DC，kW | 原始物理JSONL保留；非组件工作功率，不冒称正式旧Arrow新增字段 |
| p_avail_kw/p_actual_kw/p_set_accepted_kw | 可用/实际AC及协议接受的目标，kW | 保留容量、爬坡、限发、启停约束 |
| 其他场站电气/潮流字段 | 原配置的无功kvar、PCC电压kV、电流A、状态/约束、潮流收敛及平衡 | Oracle原件，单独保存 |
| truth/spatial_pv.json、power_config.json、scene.json | 模型/种子/尺度/光学参数、速度/方向、站点/布局/9点权重、时间原点及天气SHA | 能确定性重构空间场；无逐秒云栅格 |
| component_array | 冻结静态组件位置/规格 | 不存在正式逐组件电气时序；不用于假造MPP/组串功率 |
| 原分层事件标签 | fault_applied/transport_impact/service_violation/observable_anomaly/operating_context/label_status/scope | 故障施加不等于业务违约 |
| production_cost/storage_statistics | 实测8/12路吞吐、阶段耗时、主机资源和各文件类型留存 | 离线成本统计；采样峰值下界 |

所有窗口严格available_at<window_end，不跨运行；未知/缺测/陈旧/零分开，禁止未来插值与Oracle填充。
原始字段的具体schema仍见仓库schemas及原契约；特征39列列表由每模式whitelist.json给出，不能从字段表扩充X。
物理/故障配置、来源日期、run_id和标签不得加入主站异常检测输入。M2部分业务规则代理与标签同源，后续需防止循环论证。
