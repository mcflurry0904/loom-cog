# 硬件自动化测试策略与验收标准（TESTING_AND_ACCEPTANCE）

## 1. 四道物理自动化测试门禁

| 门禁层 | 验证内容 | 失败判定 |
| :--- | :--- | :--- |
| **G1 实体合法性** | B-Rep 实体非空、单一连通有效实体（或声明的多件装配）、`volume > 0`、无自交/破面 | 任一零件无有效体积或非封闭即 FAIL |
| **G2 布尔零干涉** | 将定制零件与对应 COTS 禁区包络体执行 B-Rep `intersect`（手机屏幕、侧键、镜头凸起、USB-C 插头与弯折空间、底部核心风道、Z 轴压头扫掠区、眼在手上相机核心 FOV 视锥、Y=0 停车位随动线与哨兵视锥） | 交集体积 `> 1e-6 mm^3` 即 FAIL |
| **G3 装配与孔距对齐** | 测安装孔、腰槽的轴心和开口，检查 MGN12H 20×20、NEMA 17 31×31、UVC 34×34 孔距和挂耳。按工艺目标直径穿入全长通规，圆孔量两个方向，腰槽量短轴 | 孔位偏差超过 0.05 mm、宽径偏差超过 0.1 mm 或通规碰壁即 FAIL |
| **G4 DFM 与双路产物校验** | 尺寸不超目标工艺打印床上限；克重与估价非负合理；STEP/DXF/PNG 非空；`.glb` 可被 `trimesh.load()` 回读且 Y-up 包络与 `loom-cog` 坐标变换一致 | 任意导出文件损坏或坐标失配即 FAIL |

## 2. 自动化测试文件规划

- `tests/test_specs_and_video.py`：YAML 规格校验、未实测项提取、视频抽帧器在无视频文件时的优雅降级。
- `tests/test_primitives_and_cots.py`：全部机械原语与 COTS 禁区包络体的几何尺寸与体积断言。
- `tests/test_checks_and_coupon.py`：故意构造干涉实体验证拦截器必报错；公差试片端到端导出 STEP/3MF/PNG 验证。
- `tests/test_deck_and_vise.py` 覆盖四机型与尺寸边界、八槽夹紧与全开、六托耳完整投影和连续行程、方颈螺母防转、松一圈有效啮合、垫圈贴合、充电下穿及 DXF 回读。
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
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/verify_all.ps1
python scripts/inspect_v1.py
```

## 4. 离线复验

在 Windows 仓库根目录运行 `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/verify_all.ps1`。脚本直接调用项目 `.venv\Scripts`，切换至仓库根并在退出时恢复工作目录和进程环境。仅需提前按 README 装好依赖。视频分析单独执行，测试用临时样本模拟 ffmpeg，复验无需网络、显示器、上游仓库或原片。

- 实际构建前执行静态检查、严格类型检查、物理试验与临时目录端到端导出。每个核心模块用已执行行数除以语句总数分别判定 85% 门槛。原始数据见 `workspace/coverage.json`。
- `scripts/audit_release.py` 再次读取实际发布的 STEP、3MF、DXF、PNG、GLB、清单与压缩包，核对数量、体积、报价、装配校验、挂载分组、单件边界和归档的文件内容。结果写到 `workspace/release-audit.json`。任一步出错即返回非零退出码。
- `dist/manufacture/assembly.json` 记录每个接触、对齐与求交项目。轴向包围盒可排除完全分离或仅边界相接的候选，对其余候选做 OCCT 求交。XY 行程采用连续保守扫掠包络，压头按全伸位置检查，参考 STEP 显示收回位置。
- 板件自报最小实体筋宽与期望内环数。每个受检截面用双向射线量实厚。整机包含 32 只虎钳平垫圈、手眼四根隔柱、张紧五金、前后支承及八处金属角码包络。扁线分段扫掠对上下层 X 和两侧 Y 带路分别求交。标称结果不能代替全域壁厚分析、试装、疲劳、振动、热负荷或电气验收。

## 5. 批次复验

仓库的回归用例以八槽预设和四款标称手机及两个历史模板为基准。实测数据可放到独立目录，详见 [README](../README.md)。`-SpecRoot` 决定实际构建的规格，`-OutputRoot` 决定试片和整机产物的保存位置。覆盖率与审计摘要始终写入 `workspace/`，表示最近一次成功运行的结果。请先确认脚本退出码为 0，再交付该次输出。

审计对每份 3MF 用 Lib3MF 严格模式核查单位、构建项、网格方向和流形，并由 trimesh 独立比对解析体积。对板材 DXF 则按端点拼接直线和圆弧，检查闭环及环数，以线积分计算去掉全部内孔的净面积，再乘板厚与实际 STEP 的体积对照。

## 6. V1 交付复核

- 在默认发布目录生成后运行 `python scripts/inspect_v1.py`，依照底板清单中的 `expected_inner_wires` 加一条外环，核对 STEP 闭环数并逐对测距，检查四款手机轮换八槽的充电下穿，以及 30 个滑车姿态与发布件的配合。输出中 `all_sampled_poses_clear` 单列哨兵原始视锥的抽样可见性。当前结果为 false，Y=0 停车位已通过，不能据此承诺运动全程无遮挡。
- 已安装同级前端依赖时，可选运行 `node scripts/smoke_consumer.cjs --assets-only`，用 Three.js 独立检查所有 GLB 的边界及托盘下表面。去掉此选项会执行实际消费端联调，任何装配异常均返回非零。两项均只读，无需启动服务。[迁移核对](TWIN_CONTRACT.md#消费端迁移核对) 记录当前前端对安装面的旧假设。这两项不在离线验收脚本内。
