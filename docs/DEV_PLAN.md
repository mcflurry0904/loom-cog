# 分阶段开发计划（DEV_PLAN）

本开发计划与 `.agent/PLAN.md` 严格同步，按 M0 -> M6 依次推进，每个里程碑完成后必须过门禁并提交一次清晰的 `git commit`。

- **Milestone 0：工程脚手架、规格加载与视频参考摸底**
  - 完成独立 `.venv` 依赖安装、`specs.py`、`video_ref.py`、`loom-cog validate-specs` 与 `loom-cog inspect-video`。
  - 门禁：`tests/test_specs_and_video.py` + `ruff` + `mypy`。
- **Milestone 1：机械特征原语库与 COTS 禁区包络体**
  - 完成 `primitives/` 与 `cots/` 全部真实外购件及禁区包络体建模。
  - 门禁：`tests/test_primitives_and_cots.py` + `ruff` + `mypy`。
- **Milestone 2：物理校验引擎、四视图渲染与公差试片（P0）**
  - 完成 `checks/`（水密、零干涉、对齐、DFM 估价）、`exporters/drawing.py` 与 `parts/fit_test_coupon.py`。
  - 门禁：`tests/test_checks_and_coupon.py` + `loom-cog coupon`。
- **Milestone 3：工作台承载与手机夹具子系统（P1 + P2）**
  - 完成手机夹具（现为 `phone_vise` 三件套）、`deck_plate`（含 `.dxf` 导出）、`fan_mount`。
  - 门禁：`tests/test_deck_and_clamp.py`（严格验证手机五大禁区零干涉）。
- **Milestone 4：Z 轴执行头、哨兵悬臂与骨架电控套件（P3 + P4 + P5）**
  - 完成 `z_head_carriage`、`sentry_boom_kit`、`gantry_and_enclosure_kit` 全部可制造子零件。
  - 门禁：`tests/test_motion_and_vision_parts.py`（含相机 FOV 零侵入与孔距断言）。
- **Milestone 5：整机子装配与双路编译（Manufacture + Twin）**
  - 完成 `assemblies/`、`exporters/manufacture.py`（含 `MASTER_BOM.md` 与 `ASSEMBLY_GUIDE.md`）与 `exporters/twin.py`（Y-up `.glb` + `manifest.json`）。
  - 门禁：`tests/test_exporters_and_e2e.py` + 全量 `loom-cog build --all --export-twin`。
- **Milestone 6：离线复验脚本与最终交付收口**
  - 完成 `scripts/verify_all.ps1`、`reports/final_summary.md`，核对 `.agent/ACCEPTANCE.md` 全部验收项并最终提交。
