# 动态云影与三站点响应可视化

范围：只读既有运行。复用既有光学层配置、manifest场景时钟、electrical_state原件及M2 snapshot。新增显式Oracle诊断接口，主站默认接口不追加真值。前端功能同时保存在仓库frontend及当前运行时outputs/v10-workbench/ns-frontend；保留运行时既有ns-ui外壳与NsScrollbar布局。无新依赖、数据库、仿真、标签或特征变化。

文件：src/pvcomm/web/cloud_replay.py、web/runs.py、web/app.py及OpenAPI；当前前端CloudReplayPanel.vue、cloudGeometry.ts、RunWorkbench.vue、api/client.ts及生成类型。服务器只更新独立pvcomm-web/v10只读工作台，冻结生产代码与数据不变；部署前备份既有文件。

验收：独立诊断路由、路径隔离、因果游标、零功率/缺测及跨运行隔离单测；几何方向/边界/站点投影单测；真实N03运行在经过前/经过中/经过后对照原件；播放暂停和拖动时间；SVG/曲线/站点值同一游标；宽窄屏、真实浏览器与静态检查。原件只读，部署前后核对源文件SHA。记录真实命令、结果、示例和截图。
