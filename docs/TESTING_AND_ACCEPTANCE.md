# 硬件自动化测试策略与验收标准（TESTING_AND_ACCEPTANCE）

## 1. 四道物理自动化测试门禁

| 门禁层 | 验证内容 | 失败判定 |
| :--- | :--- | :--- |
| **G1 实体合法性** | B-Rep 实体非空、单一连通有效实体（或声明的多件装配）、`volume > 0`、无自交/破面 | 任一零件无有效体积或非封闭即 FAIL |
| **G2 布尔零干涉** | 将定制零件与对应 COTS 禁区包络体执行 B-Rep `intersect`（手机屏幕、侧键、镜头凸起、USB-C 插头与弯折空间、底部核心风道、Z 轴压头扫掠区、眼在手上相机核心 FOV 视锥、Y=0 停车位随动线与哨兵视锥） | 交集体积 `> 1e-6 mm^3` 即 FAIL |
| **G3 装配与孔距对齐** | 校验安装孔/腰型槽中心线是否命中 2020 槽中心、MGN12H 20x20 孔距、NEMA 17 31x31 孔距、右端座侧孔和挂架四个挂耳、UVC 34x34 孔距 | 孔位偏差超过 `0.05 mm` 即 FAIL |
| **G4 DFM 与双路产物校验** | 尺寸不超目标工艺打印床上限；克重与估价非负合理；STEP/DXF/PNG 非空；`.glb` 可被 `trimesh.load()` 回读且 Y-up 包络与 `loom-cog` 坐标变换一致 | 任意导出文件损坏或坐标失配即 FAIL |

## 2. 自动化测试文件规划

- `tests/test_specs_and_video.py`：YAML 规格校验、未实测项提取、视频抽帧器在无视频文件时的优雅降级。
- `tests/test_primitives_and_cots.py`：全部机械原语与 COTS 禁区包络体的几何尺寸与体积断言。
- `tests/test_checks_and_coupon.py`：故意构造干涉实体验证拦截器必报错；公差试片端到端导出 STEP/3MF/PNG 验证。
- `tests/test_deck_and_vise.py`：顶置锁紧夹具（四机型与尺寸边界、夹紧与松开）与亚克力底板、充电走线的零干涉与 DXF 合法性校验。
- `tests/test_motion_and_vision_parts.py`：Z 轴执行头组件（含 `hand` 相机 FOV 校验）、哨兵悬臂加强套件、龙门与开放挂架套件全量物理门禁。
- `tests/test_exporters_and_e2e.py`：整机装配校验、`dist/manufacture/`（STEP/DXF/BOM/装配手册/PNG）与 `dist/twin/`（GLB 回读与坐标断言）端到端测试。

## 3. 最终验收命令（全部退出码必须为 `0`）

```powershell
ruff check src tests
mypy src
pytest -v --cov=loom_cog --cov-report=term-missing
loom-cog validate-specs
loom-cog coupon --process taobao_fdm_petg
loom-cog build --all --process taobao_fdm_petg --export-twin
```

## 4. 离线复验

在 Windows 仓库根目录运行 `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/verify_all.ps1`。脚本直接调用项目 `.venv\Scripts`，切换至仓库根并在退出时恢复工作目录和进程环境。仅需提前按 README 装好依赖。视频分析单独执行，测试用临时样本模拟 ffmpeg，复验无需网络、显示器、上游仓库或原片。

- 实际构建前执行静态检查、严格类型检查、物理试验与临时目录端到端导出。每个核心模块用已执行行数除以语句总数分别判定 85% 门槛。原始数据见 `workspace/coverage.json`。
- `scripts/audit_release.py` 再次读取实际发布的 STEP、3MF、DXF、PNG、GLB、清单与压缩包，核对数量、体积、报价、装配校验、挂载分组、单件边界和归档的文件内容。结果写到 `workspace/release-audit.json`。任一步出错即返回非零退出码。
- `dist/manufacture/assembly.json` 记录每个接触、对齐与求交项目。轴向包围盒可排除完全分离或仅边界相接的候选，对其余候选做 OCCT 求交。XY 行程采用连续保守扫掠包络，压头按全伸位置检查，参考 STEP 显示收回位置。
- 壁厚记录是对指定受力截面的实体测量。布尔零干涉针对已建模包络。校验不涵盖实际加工偏差、所有紧固件、柔性线缆和皮带路径、振动、热负荷或电气性能。按装配手册完成实机验收。

## 5. 批次复验

仓库的回归用例以八槽预设和四款标称手机及两个历史模板为基准。实测数据可放到独立目录，详见 [README](../README.md)。`-SpecRoot` 决定实际构建的规格，`-OutputRoot` 决定试片和整机产物的保存位置。覆盖率与审计摘要始终写入 `workspace/`，表示最近一次成功运行的结果。请先确认脚本退出码为 0，再交付该次输出。

审计对每份 3MF 用 Lib3MF 严格模式核查单位、构建项、网格方向和流形，并由 trimesh 独立比对解析体积。对板材 DXF 则按端点拼接直线和圆弧，检查闭环及环数，以线积分计算去掉全部内孔的净面积，再乘板厚与实际 STEP 的体积对照。

## 6. V1 交付复核

- 在默认发布目录生成后运行 `python scripts/inspect_v1.py`，对 STEP 的 91 个闭环逐对测距，检查 32 种手机与槽位的充电下穿，以及 30 个滑车姿态与发布件的配合。输出中 `all_sampled_poses_clear` 单列哨兵原始视锥全程可见性。当前结果为 false，Y=0 停车位已通过，不能据此承诺运动全程无遮挡。
- 已安装同级前端依赖时可选运行 `node scripts/smoke_consumer.cjs`。读取当前前端 TypeScript 并在内存中装配两次，检查每个 GLB、挂载实例、八槽开合、手眼安装面及头部行程。此项不写入同级仓库，也不启动浏览器或开发服务器。
