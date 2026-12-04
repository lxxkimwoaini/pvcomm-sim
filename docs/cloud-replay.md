# 双尺度动态云影与光伏响应

工作台位于 `http://127.0.0.1:5173`。在“运行与回放”展开云影诊断，选择低频云场独立试验 `trial_correlated_cloud_20261130_02`。仅本机可访问。旧 `trial_dual_scale_20261130_01` 和下方N03章节保留历史记录，不代表修正后的云场。

本机直达：[低频云团回放，PV01遮挡附近](http://127.0.0.1:5173/?run=b8e652885b99757f&cloud=1&at_s=262)。`at_s`相对首条可用记录，场景零点晚约1.79秒；精确场景时刻可直接拖动云影时间轴。新运行已完成30分钟且协议/电力/组件QC通过，真实页面检查结果见进度记录。

最新交互与实测见[OpenLayers性能验收](reports/2026-11-30-openlayers-performance.md)：软件后端53～55 FPS，P95帧间隔33.3 ms，含真实连续交互录屏及内存/GPU测量边界。旧`verify-dual-scale.mjs`面向此前固定Canvas布局，当前地图验收入口为`verify-openlayers.mjs`。

2026-11-30 19:27（上海）交付复查时远端SSH端口拒绝连接，前端可打开但API暂时500；既有启动器恢复转发失败。已保存的验收报告和录像可离线查看，当前在线状态详见上述性能报告。

## 双尺度查看与联动

左侧为东向x、北向y的10 km × 10 km正方形。三站中心PV01(-3.0,-1.8)、PV02(0.2,-0.4)、PV03(2.8,2.4) km，容量30/100/300 kW。站点符号放大，中心保持配置坐标。连续透射率场采用深蓝灰至浅色的0～1色标，带坐标、比例尺及8 m/s、25°传播箭头。

右侧默认PV01，点击区域站点切换。实际计算布局分别72/240/720块组件、6/20/60串、2/4/6逆变器，每串12块0.5 kW STC组件。可按透射率、GHI、独立MPP、MPP/STC、工作DC着色；悬停显示组件原始值，展开区显示组串/逆变器聚合。布局为参与计算的仿真假设，非测绘清单。

两图和底部曲线共用一个场景时钟，支持播放、暂停、1/5/10倍浏览、拖动时间轴、点击或拖动曲线。曲线可切换合计实际AC、三站实际AC、可用AC、GHI、归一化出力；缺测断线，合计明确覆盖率。默认M2当前值按`available_at`、品质、连接和新鲜度筛选，可显式切换Oracle。组件物理记录始终为Oracle，不能补M2遥测。

区域场采用OpenLayers两个独立米制地图及原生WebGL2，同一模型结点纹理只初始化上传一次；在GPU按当前世界坐标和时间重构原场。不再将25 m旧区域位图放大，也不逐帧在CPU重算整图。组件几何实例化批绘，颜色读取实际采样；Vue数值约10 Hz、地图rAF驱动，时间推进保留视角。滚轮鼠标中心无级缩放、惯性拖拽、站点双击平滑定位、动态比例尺及各自复位均可在播放中使用。点击站点切换并适配右图。初始区域10 km × 10 km，右图适配完整站点；局部组件坐标加配置站点坐标进入同一世界系。全程站点曲线一次预载，状态窗口120秒有界缓存，组件按站30秒保留当前/下一段并提前预取。

## 独立试验与科学边界

本次用户授权的低频云场30分钟试验配置为 `configs/trials/correlated-cloud-30m.json`，服务器目录 `/home/zy/pvcomm-web/dual-scale-trial-20261130/runs/trial_correlated_cloud_20261130_02`，冻结源码独立位于 `/home/zy/pvcomm-web/correlated-cloud-trial-20261130`。采用真实1×IEC104/TCP、PCAP及RTU电气/组件原始日志；不进入正式V1.0的451次运行、168小时数据与划分，不增加异常或训练模型。此前多正弦试验及其源码、PCAP与结果全部保留。

背景复用NASA POWER `2024-06-23T04:00:00Z` 历史小时输入。当前二维场显式采用 `frozen_correlated_optical_depth_v2`，用冻结整数哈希及Box–Muller生成高斯结点，经三次B样条空间相关插值形成主云团；主尺度1600 m，次级350 m、权重8%。同一模型供后端组件采样、前端区域投影及独立复算。冻结场按8 m/s、东偏北25°整体传播，不演化或重新生成云团。

设相关场为`G`，次级场为`D`，`c=max(0,(G+0.08D-0.15)/1.0)`，则`tau=2.8*c²/(1+c²)`、有效透射率`T=exp(-tau)`。阈值以下保留精确晴空T=1，连续过渡至强阴影核心；不使用正弦叠加、周期贴图或高频纹理。配置中的`contrast/bias`仅为旧v1字段，v2使用`correlated.clear_threshold/edge_width`。种子20261135按三站顺序遮挡及2～5主阴影区的场景几何条件选择，未以训练/测试性能筛选。

100 m诊断网格在0/450/900/1350/1790秒识别3/5/4/4/3个主要阴影区（T<0.45、四邻接面积≥0.4 km²），晴空T>0.95约64%～79%；加Hann窗的透射率谱中，波长小于500 m的能量占比约0.032%～0.081%。按独立结点权重重叠推导并对结点相位平均，主高斯场沿坐标轴的集合相关系数降至1/e约在1.90 km（25 m诊断分辨率）；1600 m为结点尺度，不把两者混称。这些是冻结模型诊断，真实协议及物理运行仍须独立QC。站点中心T最低时刻约260/690/1530秒；组件按自身坐标采样，因此站点平均值略有不同。不模拟云团生消，不是卫星云图或秒级实测。

旧v1使用九个固定正弦波，经Softplus及Beer–Lambert转换。该模型真实参与过旧试验，但区域场出现干涉纹，未满足用户的低频云团视觉要求；仅为旧数据保留兼容路径，不将其历史输出改套v2渲染。

组件模型 `pvwatts_module_current_limited_strings_v1` 在实际布局位置采样同一区域场，以pvlib计算POA、温度、PVWatts独立MPP及配置DC损失。串联工作电流取最小组件MPP电流，结合温度修正Vmp得到工作DC；每串理想独立MPPT，逆变器按效率及AC容量限幅。无旁路二极管、详细I–V扫描或设备实测校准，不宣称精确遮挡串MPP。组件独立MPP、组串工作DC、逆变器可用AC和站点实际AC分别显示。600秒10 kW调控、900秒释放也会影响实际功率，应结合目标解释。

组件原始流 `truth/component_state_rtu*.jsonl` 只经Oracle只读接口读取，不进入主站IPC/特征。复算用精确`source_weather_ts`，日志事件时间稍晚。原N03无组件物理记录时沿用旧图，不把示意组件冒充计算对象。

## 启动、文件与验收

在PowerShell的 `E:\project\pv` 下执行 `& .\outputs\v10-workbench\workbench.ps1 start`，启动现有ns-ui前端及只读转发，不启动仿真。运行时前端 `outputs/v10-workbench/ns-frontend` 保留铺满宽度、固定导航和内容区NsScrollbar；后端为独立 `/home/zy/pvcomm-web/v10`，生产源码不覆盖。其他部署可设置 `PVCOMM_TRIAL_RUN_ROOT` 指向独立试验根，云影诊断显式请求`include_trials=true`，普通运行列表不含试验。

模型/记录：新增 `src/pvcomm/config/spatial.py`、`power/array.py`、`qc/components.py`，修改config/power及multisite、weather、power/runtime、storage/events及power_parquet、qc/power及v01。API：web/cloud_replay、runs、app。前端：新增DualScaleCloud.vue、dualScaleGeometry.ts，修改CloudReplayPanel、RunWorkbench及api/client；schema/OpenAPI/TS类型使用既有生成入口。

复核：`tests/unit/test_correlated_cloud.py`（低频谱、主云团、冻结平移、三站顺序及组件同场采样）、`test_component_cloud.py`、`test_component_replay.py`、`test_cloud_replay.py`及现有物理/契约回归；前端Vitest、vue-tsc、build。真实浏览器脚本 `frontend/scripts/verify-dual-scale.mjs` 无mock，检查原始值、场公式、切站、游标、缓存请求、DOM/图表实例及滚动稳定性；通过环境变量`PVCOMM_DUAL_EVIDENCE`指定 `outputs/v10-workbench/correlated-cloud-evidence`保存修正后五时刻截图和连续录屏。旧证据仍在`dual-scale-evidence`，不能替代新模型验收。实际QC与浏览器结果见 `docs/progress.md` 最新条目；脚本存在不等于通过。

## 旧N03回放记录（保留）

当前工作台入口：[N03 云影回放，约场景45秒](http://127.0.0.1:5173/?run=d7e1c9351466020f&cloud=1&at_s=47)。仅本机可访问。进入“运行与回放”也可选择运行并展开“动态云影与光伏站点响应”。

在 PowerShell 的 `E:\project\pv` 下启动已有工作台及只读服务转发：

```powershell
& .\outputs\v10-workbench\workbench.ps1 start
```

该启动器复用当前本机已配置的 SSH 和服务器只读工作台，不运行任何仿真。服务端仅更新 `/home/zy/pvcomm-web/v10`；生产冻结源码 `/home/zy/pvcomm-sim` 不变。当前 ns-ui 前端在 `outputs/v10-workbench/ns-frontend`，保留铺满可用宽度、固定导航和内容区 NsScrollbar。功能源码同时保存在仓库 `frontend`；该目录现有外壳不替换本机 ns-ui 外壳。

其他本地部署可用现有入口：后端设置 `PVCOMM_RUN_ROOT` 指向已有运行父目录，执行 `uv run uvicorn pvcomm.web.app:create_app --factory --host 127.0.0.1 --port 8000`；在 `frontend` 执行 `pnpm dev`。示例 run_key 依赖当前服务索引，其他数据根应从运行列表选择。

## 查看与联动

时间轴支持播放、暂停、1/5/10倍回放和拖动；倍率仅改变浏览已有记录的速度。SVG、站点卡片和三行 ECharts 使用同一 UTC 游标，曲线点击绘图区可跳回历史时刻。URL 的 `at_s` 为首条可用记录后的秒数，场景秒由 manifest.scene_clock 换算，因此本示例 `at_s=47` 对应场景约45.1秒。

站点按原 x_m/y_m 等米比例绘制，北朝上；方向角从东向北逆时针，云影中心为 speed×(场景秒−center_s)，横风深度及沿风半宽严格复用 weather.py 现有光学层公式。阴影表达配置投影，站点颜色表达主站实际收到的 IOA1005；缺测或过期为灰色。悬停显示 IOA1005/1008/1001/1006 和通信状态。调控目标无当前记录时显示未知，不用电气真值补齐。

曲线默认采用 M2 主站遥测，另外可显式切到“终端电气记录（Oracle）”。三行分别为辐照度、实际有功及可用功率，三条线分别为 PV01/02/03；只展示游标以前的数据，缺口不连线。卡片可展开历史背景、模型辐照度、透过率及物理响应；底部可展开原参数和证据 SHA256。

背景气象为 NASA POWER 历史小时数据，局部云影为既有模型生成的空间扰动；站点响应来自已执行仿真输出及真实 IEC104 遥测。不是卫星云图或秒级实测气象，也不是独立 M3 来源。云影诊断默认折叠，显式展开或 `cloud=1` 才读取 Oracle 路由；M2 快照、标签、特征和数据集均未改变。

## 已有演示及实测

采用开发来源 N03 `run_25f6c678d358408ea8ab467b48887bc9`，历史气象起点 `2024-06-23T04:00:00Z`，未使用封存 test 日期。坐标为 PV01(0,0)、PV02(100,0)、PV03(200,0)m。direction=30°、speed=10m/s、half_width=150m、crosswind_width=1500m、optical_depth=1.2、center_s=45s。

| 场景秒 | PV01辐照度 | PV02辐照度 | PV03辐照度 | 单位 |
|---|---:|---:|---:|---|
| 20 | 1002.67 | 1002.67 | 1002.67 | W/m² |
| 45 | 302.02 | 653.14 | 1002.67 | W/m² |
| 54 | 656.25 | 302.25 | 616.28 | W/m² |
| 63 | 1002.67 | 671.17 | 304.22 | W/m² |
| 90 | 1002.67 | 1002.67 | 1002.67 | W/m² |

三站低谷依次发生；PV01实际功率从20秒24.80kW降到45秒8.01kW、90秒恢复24.81kW；PV02在54秒为26.41kW，PV03在63秒为78.31kW。后端5个时刻×3站×6字段共90项与原电气JSONL完全一致；配置、manifest、电气原件及release共8文件部署前后SHA一致。这些为已有运行回放，不是新实验。

## 修改与复核

后端：`src/pvcomm/web/cloud_replay.py`、`runs.py`、`app.py`；只增加隔离诊断读取和API。前端：`frontend/src/components/CloudReplayPanel.vue`、`RunWorkbench.vue`、`cloudGeometry.ts`、`api/client.ts`；OpenAPI及TS类型由既有工具生成。回归：`tests/unit/test_cloud_replay.py`、`frontend/tests/unit/cloudGeometry.test.ts`；真实浏览器脚本 `frontend/scripts/verify-cloud-replay.mjs`。

```powershell
uv run pytest tests/unit/test_cloud_replay.py tests/contract/test_run_observations.py tests/contract/test_schemas_api.py tests/unit/test_web_reduction.py -q
uv run python scripts/generate_schemas.py --check
# 在当前运行时前端目录，服务已启动时：
node scripts/verify-cloud-replay.mjs
```

浏览器脚本读取真实接口，核验坐标、时序低谷与功率恢复、因果截断、M2隔离、播放暂停、拖动和曲线点击及390px无横向溢出；截图和JSON写入前端 `test-results`。单元测试使用明确标注的合成fixture。完整检查结果、部署备份和限制见 `docs/progress.md`。
