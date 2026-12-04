# OpenLayers 双图与 GPU 场渲染

最新用户授权优先于此前不引入GIS框架的限制。仅增加OpenLayers，复用局部米制坐标、现有低频云场、已完成30分钟运行及左右布局；不改物理模型/数据/API。

先执行Chrome DevTools Protocol CPU Profiler/Performance采样。上一版真实浏览器交互9.57 FPS未通过18 FPS门槛；不将其记为交付完成。CPU原始证据保存outputs/v10-workbench/openlayers-evidence/before。

实现：两个独立OL Map/View；自定义米制Projection，无在线底图；WebGL2冻结高斯结点纹理+B样条同公式片元采样（连续空间，无低分辨率贴图放大）；模块实例化批绘、静态几何/动态标量缓冲；相机状态与GPU对象不进入Vue深响应；同一rAF时钟驱动两图，低频展示与高频渲染分开。

验收：真实30分钟数据、多倍速播放/缩放/拖拽/选站/查询；地图实例/曲线实例不变、视角不重置；GPU像素对照CPU原公式，纹理/几何上传计数验证；报告FPS、P95间隔/渲染耗时、长任务、CDP堆与显式GPU分配量及测量限制；实际连续交互视频。运行单元/类型/构建/静态与真实浏览器测试，保存失败事实，更新文档。

## 实际完成

最终双图与GPU实现、三倍率真实连续交互、66.4秒录像及测试已完成。最终不录屏54.70/53.32/53.05 FPS，未虚报软件后端稳定60 FPS；详见[完整验收报告](../reports/2026-11-30-openlayers-performance.md)。旧CPU原型失败/中间测试证据保留。
