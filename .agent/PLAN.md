# PLAN.md - 分阶段执行路线（M0 -> M6）

## M0：环境基线、配置契约与视频抽帧器
1. 初始化独立 Python 3.11+ `.venv`，安装 `pyproject.toml` 及开发依赖，验证 `build123d`、`trimesh`、`ezdxf`、`matplotlib`、`ruff`、`mypy`、`pytest` 全部可用。
2. 实现 `src/loom_cog/specs.py`（Pydantic v2 严格加载 `specs/*.yaml`）与 `src/loom_cog/video_ref.py`（`loom-cog inspect-video`：检测 `references/virtual-loom-3d-demo.mp4` 并抽帧至 `workspace/video_frames/`，若无视频则给出清晰提示并正常退出）。
3. 只读核对同级 `../virtual-loom-3d`（若存在）的尺寸和坐标系，确保 `specs/machine_frame.yaml` 无偏差。
4. 编写配置加载单测并通过 `ruff` / `mypy` / `pytest`。

## M1：机械特征原语库与 COTS 禁区包络体
1. 实现 `src/loom_cog/primitives/`：2020 防转凸台、M3/M4/M5 过孔与沉头孔、六角螺母埋槽、腰型调节槽、加强筋、减重孔、1mm 硅胶垫贴槽。
2. 实现 `src/loom_cog/cots/`：2020 型材、手机机身及五大禁区包络体（屏幕触控区、侧键区、背部镜头凸起、USB-C 插头与弯折空间、底部散热区）、推拉电磁铁与行程扫掠区、1080P/4K 相机本体与 FOV 视锥、120mm 散热风扇、MGN12H 滑块、NEMA 17 电机、电控箱。
3. 编写 `tests/test_primitives_and_cots.py` 验证全部原语与包络体为有效实体且尺寸准确。

## M2：物理校验引擎、工程图渲染器与公差试片（P0）
1. 实现 `src/loom_cog/checks/`：水密合法性检查、B-Rep 布尔求交零干涉检查、孔位对齐检查、淘宝 DFM 与克重/成本估算引擎。
2. 实现 `src/loom_cog/exporters/drawing.py`：离线生成白底工程风四视图（前/顶/侧/等轴测 + 外包络尺寸与关键参数标注）`inspection.png`。
3. 实现 `src/loom_cog/parts/fit_test_coupon.py` 与 `loom-cog coupon` 命令，完成首个端到端编译闭环（STEP + 3MF + inspection.png + manifest.json）并补齐单测。

## M3：工作台承载与手机夹具子系统（P1 + P2）
1. 实现 `parts/phone_clamp.py`：模块化两件套手机夹具（固定 L 型基准角块 + 腰型孔滑移锁紧压块 + 硅胶防滑垫凹槽），支持按 `specs/phones/*.yaml` 参数化适配任意手机尺寸。
2. 实现 `parts/deck_plate.py`：3D 实体建模 + 精确 2D 投影 `.dxf` 激光切割底板（8 槽位散热孔阵列、标准化 M4 夹具腰型孔阵列、USB-C 下穿槽、2020 型材固定孔）。
3. 实现 `parts/fan_mount.py`：120mm 散热风扇 2020 型材减震挂架。
4. 编写 `tests/test_deck_and_clamp.py`，严格校验手机夹具与屏幕、侧键、镜头凸起、USB-C 线缆、底部风道的布尔交集体积严格为 `0`。

## M4：Z 轴执行头、哨兵悬臂与骨架电控套件（P3 + P4 + P5）
1. 实现 `parts/z_head_carriage.py`：`z_carriage_plate`、`solenoid_mount`、`hand_cam_bracket`、`umbilical_anchor`，校验电磁铁与支架不侵入 `hand` 相机核心 FOV 视锥。
2. 实现 `parts/sentry_boom_kit.py`：`mast_base_gusset`、`boom_corner_brace`、`sentry_cam_mount`，解决单杆悬臂刚度与振动痛点。
3. 实现 `parts/gantry_and_enclosure_kit.py`：`nema17_corner_mount`、`idler_corner_mount`、`control_box_bracket`、`cable_clip_2020`。
4. 编写 `tests/test_motion_and_vision_parts.py`，覆盖全部新零件的水密、零干涉、孔距对齐与 DFM 门禁。

## M5：整机装配校验与双路编译器（Manufacture + Twin）
1. 实现 `src/loom_cog/assemblies/`：手机槽位子装配、Z 轴头部子装配、哨兵悬臂子装配与整机装配校验。
2. 实现 `src/loom_cog/exporters/manufacture.py`：导出全套 `.step` / `.dxf` / `.3mf`、`inspection.png`、`manifest.json`、总采购下单表 `MASTER_BOM.md`（区分标准件采购与淘宝定制下单，列出卡尺复核项）与分步实体装配文档 `ASSEMBLY_GUIDE.md`。
3. 实现 `src/loom_cog/exporters/twin.py`：严格按 `docs/TWIN_CONTRACT.md` 将 Z-up 毫米实体转换为 Three.js Y-up 坐标系 `.glb` 文件并生成 `dist/twin/manifest.json`（含 `frame` / `carriage` / `slot` 锚点与哑光材质提示）。
4. 编写 `tests/test_exporters_and_e2e.py`，回读导出的 `.step`、`.dxf`、`.glb`、`manifest.json` 验证完整性与坐标一致性。

## M6：全量复验脚本、文档收口与最终汇报
1. 实现离线一键复验脚本 `scripts/verify_all.ps1`。
2. 实跑全量门禁：`ruff check src tests`、`mypy src`、`pytest -v --cov=loom_cog --cov-report=term-missing`、`loom-cog validate-specs`、`loom-cog build --all --process taobao_mjf_pa12 --export-twin`。
3. 逐项核对 `.agent/ACCEPTANCE.md`，生成 `reports/final_summary.md`（含零件克重/价格汇总、视频改造对照、卡尺复核清单），确认同级仓库零改动、无大文件污染 Git 后提交。
