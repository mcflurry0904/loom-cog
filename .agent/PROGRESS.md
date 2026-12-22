# PROGRESS.md - loom-cog 执行进度

状态标记：`[ ]` 未开始 | `[~]` 进行中 | `[x]` 已完成 | `[!]` BLOCKED

- [x] M0：环境基线、`specs` 契约加载器、视频抽帧器 + 单测
- [x] M1：机械特征原语库与 COTS 禁区包络体 + 单测
- [x] M2：物理校验引擎、四视图离线渲染器与公差试片 `fit_test_coupon` + 单测
- [x] M3：手机定位夹具 `phone_clamp`、激光切割底板 `deck_plate`、风扇挂架 `fan_mount` + 零干涉单测
- [x] M4：Z 轴执行头组件、哨兵悬臂加强套件、龙门与电控箱套件 + 零干涉单测
- [x] M5：整机装配校验、淘宝制造包导出器（`dist/manufacture/`）与数字孪生导出器（`dist/twin/`）+ E2E 单测
- [ ] M6：一键复验脚本 `scripts/verify_all.ps1`、全量编译实测与 `reports/final_summary.md` 收口

## 当前状态快照

- 当前里程碑：M5 通过，下一步 M6
- 参考视频路径：`references/virtual-loom-3d-demo.mp4`
- 目标主力工艺：`taobao_mjf_pa12`（结构件）+ `taobao_laser_fr4`（平面底板）
- M0 · ruff、mypy strict、pytest -v（17 passed）、validate-specs 与 inspect-video 通过。
- M1 · ruff、mypy strict、pytest -v（23 passed）。
- M2 · ruff、mypy strict、pytest -v（27 passed）、coupon 通过，STEP 与 3MF 回读成功。
- M3 · ruff、mypy strict、pytest -v（32 passed）。双机型、双打印工艺、螺丝操作空间、相邻夹具及 DXF 回读通过。
- M4 · ruff、mypy strict、pytest -v（47 passed）。双工艺、全行程、两视锥、支架孔距通过，11 件试导出均为单一水密 3MF。
- M5 · ruff、mypy strict、pytest -v --cov=loom_cog --cov-report=term-missing（53 passed，1989/2018 行）、全量 build --export-twin 均通过。
