# OpenLayers 双图前端性能验收（2026-11-30）

> 2026-12-01退役更新：本报告对应的旧仿真原始payload已按用户授权清理；配置、统计、曲线及报告保留。此前“原件保留/可读取/可复算”描述为当时状态，当前精确范围见[历史退役说明](2026-12-01-legacy-retirement.md)。

本轮只升级地图交互和前端渲染。沿用已完成的 `trial_correlated_cloud_20261130_02`（run_key `b8e652885b99757f`）1800秒真实IEC104/组件仿真输出；未新建仿真、未改气象/光伏模型、正式V1.0或数据组织。以下是浏览器展示测试，不替代既有物理QC。

## 实现与操作

保留左右两图。两个独立OpenLayers 10.11.0 Map/View共用自定义 `PVCOMM:LOCAL-METRES` 米制投影，无瓦片/在线底图服务。滚轮以鼠标为锚点连续缩放，解除整数分辨率约束；支持动画、惯性拖拽、站点单击切换右图、双击平滑定位、独立复位及ScaleLine动态比例尺。右图局部组件坐标加真实配置站点中心，进入同一世界坐标系。视口硬件裁剪，按组件投影宽度显示边界/组件/组串/编号；实际组件数72/240/720不变。

每图一个原生WebGL2上下文。纹理存储冻结的原模型高斯结点，RGBA打包四个相邻结点以减少纹理读取；片元着色器以原三次B样条、方差归一化、阈值、光学厚度及速度/方向计算当前每个屏幕像素。不是放大25 m旧位图，不新增频率或随机演化。原多正弦模型保留同公式GPU兼容路径。

1032块组件坐标用实例化缓冲绘制；两图各一次六顶点实例化调用。初次三站异步到齐期间几何上传3次，之后连续播放/切站/缩放不重传几何。只有新物理采样或指标变更才更新标量缓冲。GPU对象及相机不进入Vue深响应；同一rAF读普通对象时钟，Vue数值/曲线约10 Hz更新。时间文本使用复用Intl格式器和有界缓存。组件窗口三站预载、每站保留当前/下一段，不发逐帧请求。

## 性能采样及环境

通过Chrome DevTools Protocol Profiler采集原始CPU profile，并用rAF、PerformanceObserver longtask、Runtime.getHeapUsage、Memory.getDOMCounters、SystemInfo.getInfo和实际WebGL上传/分配计数验收。原CPU逐帧重采样原型当次验收仅9.57 FPS、未通过18 FPS断言；原始证据保留。六秒CPU剖析中 `visibleFieldGrid` 两个调用位置自耗时合计约1.834秒，另有Vue getter与重复日期格式化开销；最终剖析已无逐帧CPU场重算热点。不同测试负载不是严格受控A/B，不给出精确加速倍数。

测试环境：Chromium/Windows，1800×1500、DPR=1、地图实际491×491像素，ANGLE Vulkan SwiftShader（软件后端，非真实显卡测量）。每档包含两图连续缩放、快速拖拽、PV01→PV02→PV03切换、组件悬停以及保持视角的持续播放。正确性检查/冷加载/主动GPU readPixels不计入下表性能区间；录制与不录制分开执行，未并行跑构建或其他浏览器压测。

| 回放倍率 | 不录制FPS | P95帧间隔ms | >50 ms长任务数 | 同版录屏FPS |
|---|---:|---:|---:|---:|
| 1× | 54.70 | 33.3 | 0 | 48.04 |
| 5× | 53.32 | 33.3 | 1 | 47.21 |
| 10× | 53.05 | 33.3 | 1 | 46.70 |

未录屏时两项长任务分别75、70 ms；没有虚报零长任务或稳定60 FPS。软件后端实测约53～55 FPS，仍低于持续60 FPS目标；真实显卡上的帧率未测量。两地图CPU渲染提交P95约0.2 ms，此数不包含GPU完成/合成等待；GPU timer扩展不可用，不能把0.2 ms称为GPU帧耗时。

## 内存与GPU资源

未录制测试：JS heap开始67.35 MiB、结束55.33 MiB，结束后显式GC40.98 MiB（GC在性能区间外）；各档结束堆66.41/50.46/53.21 MiB。录屏版结束后GC40.94 MiB。这是V8堆使用量，不是整个浏览器进程RSS。

两个WebGL上下文，每个2张RGBA32F冻结结点纹理共1,418,976 B、组件缓冲24,768 B、当前颜色绘制缓冲964,324 B；两图显式有效负载合计4.593 MiB。纹理总上传一直为每图2次，几何初始化完成后一直为每图3次；连续切站及播放不增长。`lost=false`。驱动、内部双缓冲、合成器和GPU进程总显存不在该计数中；浏览器接口未提供可信总量，未将有效负载冒充总显存。

## 正确性及持续交互结果

- 0/260/690/1530/1790秒、两图共640个实际GPU像素与原double公式对照，最大8位RGB通道误差0。显示精度检查不等于证明所有浮点结果逐位相同。
- 鼠标锚点使用OpenLayers实际事件坐标（含边框/小数CSS缩放）核对；无放宽锚点误差门槛。初次测试因忽略边框/视口缩放失败，修正测试坐标后通过。
- PV03组件原始MPP、组串DC、逆变器AC汇总以及查询值与只读组件记录一致；组件独立MPP和工作DC不误标交流实出力。未插值伪造遥测。
- 三倍率均没有buffering事件；左右地图/Canvas/页面节点和ECharts实例标识不变；播放时保持两图中心与分辨率；高度和滚动差均0。
- 不录屏完整播放交互阶段31个API请求（包含组件窗口及120秒状态段）；无逐帧完整数据请求，无在线底图请求，pageErrors为空。
- 390像素页面无根横向溢出；既有NsScrollbar、全宽工作台和内容区独立滚动保持。

## 证据、复现及文件

启动：在 `E:\project\pv` 的PowerShell运行 `& .\outputs\v10-workbench\workbench.ps1 start`。页面 `http://127.0.0.1:5173/?run=b8e652885b99757f&cloud=1&at_s=262`。

交付前复查（2026-11-30 19:27，上海）：前端首页、RunWorkbench及replayClock模块均HTTP 200，组件API返回500；Vite日志为到本机8000端口的ECONNREFUSED。实际执行上述启动器退出1，既有远端SSH端口拒绝连接，独立TCP探测亦失败，因此当前在线数据入口暂不可用。此前成功验收的JSON、CPU profile及录像均已落盘，不受转发中断影响；不能将此前实测成功表述为此刻在线服务可用。远端入口恢复后可重新运行既有启动命令；本轮没有为绕过阻塞替换数据或启动仿真。

在 `frontend` 执行 `pnpm install --frozen-lockfile`、`pnpm test`、`pnpm run build`。真实浏览器验收执行 `node scripts/verify-openlayers.mjs`；设 `PVCOMM_OL_VIDEO=1` 启用录屏，`PVCOMM_OL_EVIDENCE`指定证据目录。该脚本面向当前Vite开发工作台（开发检查入口），无mock。

证据根 `outputs/v10-workbench/openlayers-evidence`：

- `before/cpu.cpuprofile`、`after-final/cpu.cpuprofile`：可直接导入Chrome Performance。
- `final-novideo/verification.json`：最终不录屏逐档帧率、长任务、堆、GPU、请求、公式与稳定性原始指标。
- `final/verification.json`：同版录屏环境指标；`final/continuous-interaction.webm`：66.4秒真实交互录像，1440×1200。
- `final/video-metadata.json`及`recording-contact-sheet.png`：已解码核看20/40/60秒，记录实际视频尺寸/时长。
- `final/component-query.png`、`overview.png`、`after-playback.png`、`mobile.png`：实际浏览器截图。
- `acceptance`、`recorded`保留日期格式缓存前的真实测试记录，不能混称最终数字；旧CPU原型失败及其证据同样保留。

本轮核心文件：`frontend/src/cloudMap.ts`、`cloudGpu.ts`、`replayClock.ts`、`dualScaleGeometry.ts`（仅导出已有结点公式及CPU采样参考）、`components/DualScaleCloud.vue`、`components/RunWorkbench.vue`，以及`frontend/package.json`、`pnpm-lock.yaml`、单元和浏览器验收脚本。同步到实际 `outputs/v10-workbench/ns-frontend` 的对应文件；App、NsScrollbar和Dataset专用接口/方法未覆盖。本轮未修改后端文件。

最终检查：仓库与实际运行目录各26个Vitest测试通过，vue-tsc/Vite build退出0；改动代码ESLint零错误、20条模板格式warning，保留Vite大包提示；既有真实工作台E2E4 passed/7.6s；12项布局检查及NsScrollbar滚轮/拖块通过。未运行后端/模型/仿真测试（本轮纯前端，不改这些实现）；未提交或推送。
