# PROGRESS.md - loom-cog 执行进度

状态标记：`[ ]` 未开始 | `[~]` 进行中 | `[x]` 已完成 | `[!]` BLOCKED

- [x] M0：环境基线、`specs` 契约加载器、视频抽帧器 + 单测
- [x] M1：机械特征原语库与 COTS 禁区包络体 + 单测
- [x] M2：物理校验引擎、四视图离线渲染器与公差试片 `fit_test_coupon` + 单测
- [x] M3：手机定位夹具 `phone_clamp`、激光切割底板 `deck_plate`、风扇挂架 `fan_mount` + 零干涉单测
- [x] M4：Z 轴执行头组件、哨兵悬臂加强套件、龙门与电控箱套件 + 零干涉单测
- [x] M5：整机装配校验、淘宝制造包导出器（`dist/manufacture/`）与数字孪生导出器（`dist/twin/`）+ E2E 单测
- [x] M6：一键复验脚本 `scripts/verify_all.ps1`、全量编译实测与 `reports/final_summary.md` 收口

## 当前状态快照

- 当前里程碑为固定底座与轻量化返修，已完成
- 参考视频路径：`references/virtual-loom-3d-demo.mp4`
- 目标主力工艺：`taobao_mjf_pa12`（结构件）+ `taobao_laser_fr4`（平面底板）
- M0 · ruff、mypy strict、pytest -v（17 passed）、validate-specs 与 inspect-video 通过。
- M1 · ruff、mypy strict、pytest -v（23 passed）。
- M2 · ruff、mypy strict、pytest -v（27 passed）、coupon 通过，STEP 与 3MF 回读成功。
- M3 · ruff、mypy strict、pytest -v（32 passed）。双机型、双打印工艺、螺丝操作空间、相邻夹具及 DXF 回读通过。
- M4 · ruff、mypy strict、pytest -v（47 passed）。双工艺、全行程、两视锥、支架孔距通过，11 件试导出均为单一水密 3MF。
- M5 · ruff、mypy strict、pytest -v --cov=loom_cog --cov-report=term-missing（53 passed，1989/2018 行）、全量 build --export-twin 均通过。
- M6 · ruff、mypy strict、pytest -v --cov=loom_cog --cov-report=term-missing（63 passed，2379/2415 行）、validate-specs、coupon、全量双路构建与发布审计全部通过。scripts/verify_all.ps1 默认和备用批次均返回 0。16 种定制件、15 个 GLB、49 个挂载实例，392 次整机求交和 349 处接触检查通过。详见 reports/final_summary.md。


## 虎钳与异构手机升级

2026-12-23 完成 3 件通用虎钳、4 款标称手机与 8 槽混装、底板中梁、后立柱净空和手眼贴合校准。四项门禁返回 0，79 项通过，2674/2715 行。17 种定制件、16 个 GLB、57 个实例。977 次装配求交均为零。交付与复验边界见 [验收记录](../reports/final_summary.md)。

## 固定底座与轻量化

2026-12-23 基于 `43e8bea` 完成做法 A、FR4 双键导向、顶部单手锁紧、轻量化风扇座和外购理线卡扣。四项门禁全部返回 0，81 项通过，2681/2725 行。整机 845 次求交均为零，最小邻距 7.50 mm，最高 9.50 mm。单槽打印件 14.191 g。保留 16/44 mm 后柱净空、420 mm 中梁和零间隙手眼贴合。发布 16 种定制件、15 个 GLB、51 个实例，核算、验收与实测边界见 [验收记录](../reports/final_summary.md)。

## V1 保精度降本与零拖链布线

2026-12-24 从 `a50fcaa` 升级，保留槽心、夹具、74 个底板安装与导向孔槽中心、手眼坐标及后柱净空。改用亚克力圆角窗与充电槽、PETG 整批打印、开放电控挂架和水平折返扁线。取消风扇及侧箱。四项门禁退出码均为 0，85 项测试通过，2913/2959 行。1,592 项装配求交最大 0.0 mm³，最小实体筋 6.35 mm。15 个 GLB 和 39 个挂载实例完成只读消费端回读。含网关标称 ¥1,253.62。停车位视锥通过，移动中不能保证无遮挡。窗口局部留筋、端扣安装、外购复核与现有前端显示范围见 [验收记录](../reports/final_summary.md)。
