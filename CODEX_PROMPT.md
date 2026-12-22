你是一名资深机械结构设计师（熟悉铝型材机架、3D 打印 DFM 与淘宝/嘉立创代加工）兼 Python 工业软件架构师。请在当前仓库 `loom-cog` 中，完成从“理想 3D 参考视频”到“现实可下单制造的零件组合 + 数字孪生挂载包”的长任务全流程落地。

### 第一步：通读规范与摸底输入（只读，严禁修改同级仓库）
1. 按顺序完整阅读仓库规范：
   - `AGENT.md`、`README.md`
   - `.agent/GOAL.md`、`.agent/PLAN.md`、`.agent/PROGRESS.md`、`.agent/DECISIONS.md`、`.agent/ACCEPTANCE.md`
   - `references/README.md`、`docs/VIDEO_DECONSTRUCTION.md`
   - `docs/ARCHITECTURE.md`、`docs/DFM_AND_TAOBAO_GUIDE.md`、`docs/TWIN_CONTRACT.md`、`docs/TESTING_AND_ACCEPTANCE.md`、`docs/DEV_PLAN.md`
   - `pyproject.toml` 与 `specs/` 下全部 YAML 文件
2. 检查参考视频 `references/virtual-loom-3d-demo.mp4` 是否存在：
   - 若存在，使用本机 `ffmpeg`（或 Python 视频抽帧工具）提取关键视角帧到 `workspace/video_frames/`（如总览视角、俯视多孔板视角、Z 轴压头与眼在手上相机特写视角、底部散热风扇与电控盒视角），结合 `docs/VIDEO_DECONSTRUCTION.md` 核对全部结构比例与装配关系，并将抽帧分析结论写入 `reports/video_analysis.md`。
   - 若用户尚未放入该文件，严格依据 `docs/VIDEO_DECONSTRUCTION.md` 与只读核对 `../virtual-loom-3d`（若存在）推进建模，同时实现 `loom-cog inspect-video` 子命令，确保用户放入视频后可一键复核抽帧。
3. 若本机存在平级目录 `../virtual-loom-3d`，仅以只读方式核对其机架尺寸、8 槽位坐标与坐标系定义（严禁修改上游任何文件），确保 `dist/twin/` 导出坐标与锚点与其严丝合缝。

### 第二步：严格按 `.agent/PLAN.md` 的 M0 -> M6 顺序推进
每完成一个里程碑，必须立即执行对应门禁（`ruff check src tests`、`mypy src`、`pytest -v`），全部通过后更新 `.agent/PROGRESS.md` 与 `.agent/DECISIONS.md` 并做一次清晰的 `git commit`：

- **M0**：初始化独立 `.venv`，安装 `pyproject.toml` 依赖，验证 `build123d`、`trimesh`、`ezdxf`、`matplotlib`、`pytest`、`ruff`、`mypy` 在本机可用；实现 `specs` 的 Pydantic v2 严格加载器与 `loom-cog validate-specs`、`loom-cog inspect-video`；记录环境检查结果。
- **M1**：实现 `primitives/`（2020 防转凸台、沉头孔、六角螺母埋槽、腰型调节槽、加强筋、减重镂空、硅胶垫凹槽）与 `cots/` 全部标准件及物理禁区包络体（2020 型材、手机机身与屏幕/侧键/镜头/USB-C 弯折/底部风道禁区、电磁铁、1080P/4K UVC 相机及 FOV 视锥、120mm 风扇、MGN12H 滑块、NEMA 17 电机、电控箱）。
- **M2**：实现核心物理校验引擎 `checks/`（水密合法性、布尔求交零干涉、孔距对齐、DFM 壁厚/打印床尺寸/克重与淘宝人民币估价）与首单验证件 `fit_test_coupon`（公差试片），打通 `loom-cog coupon` 与四视图工程 PNG 离线渲染器。
- **M3**：实现工作台与手机承载子系统：
  - `phone_clamp`（模块化可调手机夹具套件：固定基准角块 + 腰型孔滑移锁紧压块 + 1mm 硅胶防滑垫位，避开侧键/屏幕/充电线/散热孔）；
  - `deck_plate`（`.dxf` 激光切割 8 槽位镂空散热定位底板，集成散热孔阵列、夹具腰型孔阵列与 USB-C 下穿槽）；
  - `fan_mount`（120mm 底部散热风扇 2020 型材减震挂架）。
- **M4**：实现运动与视觉核心子系统：
  - `z_head_carriage` 组件（X 轴滑车背板 `z_carriage_plate` + 推拉电磁铁夹持微调座 `solenoid_mount` + 眼在手上相机支架 `hand_cam_bracket` + 线束释放卡扣 `umbilical_anchor`）；
  - `sentry_boom_kit` 组件（立柱大三角加强底座 `mast_base_gusset` + 顶部 90 度转角加强肘板 `boom_corner_brace` + 4K 哨兵相机俯拍云台座 `sentry_cam_mount`）；
  - `gantry_and_enclosure_kit` 组件（CoreXY 42 步进电机座 `nema17_corner_mount` + 惰轮张紧座 `idler_corner_mount` + 电控箱 2020 侧挂支架 `control_box_bracket` + 2020 嵌入理线卡扣 `cable_clip_2020`）。
- **M5**：实现整机子装配校验（`assemblies/`）与双路编译导出器（`exporters/`）：
  - `dist/manufacture/`：输出全部 `.step`、`.dxf`、`.3mf`/`.stl`、四视图带尺寸标注 `inspection.png`、`manifest.json`、总采购与淘宝下单清单 `MASTER_BOM.md`（含下单前卡尺复核项）与分步实体装配说明书 `ASSEMBLY_GUIDE.md`。
  - `dist/twin/`：输出符合 `docs/TWIN_CONTRACT.md` 坐标系转换（Z-up 转 Three.js Y-up）与 `frame`/`carriage`/`slot` 挂载锚点的全部轻量化 `.glb` 与 `manifest.json`，并编写自动化校验断言每个 `.glb` 可被 `trimesh` 正确回读且尺寸零偏差。
- **M6**：编写离线一键复验脚本 `scripts/verify_all.ps1`，全量跑通 `ruff check src tests`、`mypy src`、`pytest -v --cov=loom_cog --cov-report=term-missing`、`loom-cog validate-specs`、`loom-cog build --all --process taobao_mjf_pa12 --export-twin`，核对 `.agent/ACCEPTANCE.md` 全部条款，输出最终汇报 `reports/final_summary.md` 并完成收口提交。

### 第三步：最终汇报要求
完成后请简明汇报：
1. 各里程碑 commit hash 与全量门禁结果（`ruff`、`mypy`、`pytest` 数量与核心模块覆盖率）；
2. 视频抽帧分析与现实化改造汇总（从理想模型转化了哪些真实零件、解决了哪些悬浮/干涉/振动痛点）；
3. 全部零件清单（工艺、克重、淘宝预估单价、零干涉与 DFM 校验结果、总成本估算）；
4. `dist/twin/` 导出结果（`.glb` 数量、锚点分类与坐标系自检结果）；
5. 用户在淘宝真正下单前需要拿游标卡尺核对的实测参数清单。

现在开始执行 Milestone 0。
