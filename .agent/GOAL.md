# GOAL.md - loom-cog 长任务交付目标

以“现实世界可下单、可装配、可投入使用”为唯一目标，基于 `references/virtual-loom-3d-demo.mp4` 展示的 `virtual-loom-3d` 理想结构，构建一套完整的参数化硬件设计、物理校验与双路编译工程 `loom-cog`：

1. **参考视频与上游尺寸对齐**
   - 建立从 `references/virtual-loom-3d-demo.mp4` 抽帧分析与 `specs/` 真值表驱动的机械拆解流水线，明确区分已核对标称值与下单前需卡尺实测项。
2. **覆盖整机 6 大真实零件家族 + 首单公差试片**
   - 使用 `build123d`（OpenCascade B-Rep）完成全部定制零件的参数化实体建模：
     - `fit_test_coupon`（淘宝首单公差测试片）
     - `phone_clamp`（模块化可调手机防滑定位夹具，避开屏幕、侧键、镜头凸起、充电线与风道）
     - `deck_plate` + `fan_mount`（激光切割多孔散热定位底板 `.dxf` + 120mm 风扇 2020 挂架）
     - `z_head_carriage`（X 轴滑车背板 + 电磁铁微调夹持座 + 眼在手上相机支架 + 线束释放卡扣）
     - `sentry_boom_kit`（高空哨兵悬臂加强底座 + 90 度转角加强肘板 + 4K 相机云台座）
     - `gantry_and_enclosure_kit`（CoreXY 电机座 + 惰轮张紧座 + 电控箱侧挂支架 + 2020 嵌入理线卡扣）
3. **物理自动化测试与 DFM 门禁（pytest）**
   - 全部零件通过水密实体校验、COTS 禁区布尔零干涉校验、孔距对齐校验与淘宝代加工 DFM（最小壁厚、打印床包络、体积克重与人民币预估价）测试。
4. **双路无损编译产物**
   - `dist/manufacture/`：直接可发给淘宝/嘉立创下单的 `.step` / `.dxf` / `.3mf`、四视图工程图 `inspection.png`、总采购与下单清单 `MASTER_BOM.md`、实体装配手册 `ASSEMBLY_GUIDE.md`。
   - `dist/twin/`：严格对齐 `virtual-loom-3d` 坐标系与 `frame`/`carriage`/`slot` 挂载锚点的 `.glb` 模型与 `manifest.json`。
