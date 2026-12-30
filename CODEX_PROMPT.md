# loom-cog V1 机械与编译任务

在当前 `loom-cog` 仓库维护一套可下单、可装配、可离线复验的硬件设计。以 build123d 解析实体为母体，生成制造资料和数字孪生挂载包。**任何同级仓库均只读。**

## 开始前

1. 依照 `AGENT.md` 的顺序阅读 `.agent/`、参考影像说明、设计与验收文档、规格和 `pyproject.toml`。再核对 `README.md`、当前 Git 状态和有效基线。
2. 需要更新影像记录时，使用 `loom-cog inspect-video` 抽取 `references/virtual-loom-3d-demo.mp4` 到 `workspace/video_frames/`，复核总览、台面、双相机、底层和工具头视角。记录见 `reports/video_analysis.md`。缺片时按文档与规格继续离线工作。
3. 可只读核对 `../virtual-loom-3d` 的坐标约定。V1 固定底座契约保持 `schema_version: "2.0.0"`，槽心机控 X = 44/148/252/356，Y = 88/312，单位 mm。尺寸无实测记录时保留 `verified: false`。

## 按里程碑实施

遵循 [.agent/PLAN.md](.agent/PLAN.md) 的 M0 → M6 顺序。每完成一个里程碑，运行 `ruff check src tests`、`mypy src` 和 `pytest -v`，更新 `.agent/PROGRESS.md`、`.agent/DECISIONS.md` 并提交。遵守 `AGENT.md` 中的阻塞处理和运行产物隔离要求。

- **M0–M2**　准备独立环境，严格加载规格，维护机械特征、标准件与禁区包络、物理门禁和四视图。用 `tolerance_coupon` 验证打印工艺。
- **M3**　维护 `phone_vise` 固定底座、两只顶锁压块和 `deck_plate`。八槽按最窄短机统一留窗。验证两档尺寸极限、底托耳承压、垫圈和充电余量。
- **M4**　维护 `z_head_carriage`、`sentry_boom_kit`、`gantry_and_enclosure_kit`。核对相机隔柱与工具空间、传动座成形和金属张紧、开放电控挂架受力与线束折返。
- **M5**　整机安装和运动包络均须通过干涉、贴合与装配校验。用同一批次生成 `dist/manufacture/`、`dist/orders/`、`dist/review/`、`dist/twin/` 与 `dist/twin.zip`。单件或套件在独立目录构建。
- **M6**　按 [复验说明](docs/TESTING_AND_ACCEPTANCE.md) 执行静态检查、类型检查、覆盖率测试、`scripts/verify_all.ps1` 和 `python scripts/inspect_v1.py`。逐项核对 [.agent/ACCEPTANCE.md](.agent/ACCEPTANCE.md)，刷新 `reports/final_summary.md`。

## 汇报

给出实际提交、校验退出码、核心覆盖率、相对参考影像的机械取舍、打印克重及定制和整机预算。说明 `frame`、`carriage`、`slot` 锚点、变更字段和 GLB 回读结果。列明仍需卡尺、切片与实机复验的项目。
