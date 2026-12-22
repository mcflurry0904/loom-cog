# 硬件自动化测试策略与验收标准（TESTING_AND_ACCEPTANCE）

## 1. 四道物理自动化测试门禁

| 门禁层 | 验证内容 | 失败判定 |
| :--- | :--- | :--- |
| **G1 实体合法性** | B-Rep 实体非空、单一连通有效实体（或声明的多件装配）、`volume > 0`、无自交/破面 | 任一零件无有效体积或非封闭即 FAIL |
| **G2 布尔零干涉** | 将定制零件与对应 COTS 禁区包络体执行 B-Rep `intersect`（手机屏幕、侧键、镜头凸起、USB-C 插头与弯折空间、底部核心风道、Z 轴压头扫掠区、眼在手上相机核心 FOV 视锥） | 交集体积 `> 1e-6 mm^3` 即 FAIL |
| **G3 装配与孔距对齐** | 校验安装孔/腰型槽中心线是否命中 2020 槽中心、MGN12H 20x20 孔距、NEMA 17 31x31 孔距、120mm 风扇 105x105 孔距、UVC 34x34 孔距 | 孔位偏差超过 `0.05 mm` 即 FAIL |
| **G4 DFM 与双路产物校验** | 尺寸不超目标工艺打印床上限；克重与估价非负合理；STEP/DXF/PNG 非空；`.glb` 可被 `trimesh.load()` 回读且 Y-up 包络与 `loom-cog` 坐标变换一致 | 任意导出文件损坏或坐标失配即 FAIL |

## 2. 自动化测试文件规划

- `tests/test_specs_and_video.py`：YAML 规格校验、未实测项提取、视频抽帧器在无视频文件时的优雅降级。
- `tests/test_primitives_and_cots.py`：全部机械原语与 COTS 禁区包络体的几何尺寸与体积断言。
- `tests/test_checks_and_coupon.py`：故意构造干涉实体验证拦截器必报错；公差试片端到端导出 STEP/3MF/PNG 验证。
- `tests/test_deck_and_clamp.py`：手机夹具（多机型参数化）与多孔底板、风扇挂架的零干涉与 DXF 合法性校验。
- `tests/test_motion_and_vision_parts.py`：Z 轴执行头组件（含 `hand` 相机 FOV 校验）、哨兵悬臂加强套件、龙门与电控箱套件全量物理门禁。
- `tests/test_exporters_and_e2e.py`：整机装配校验、`dist/manufacture/`（STEP/DXF/BOM/装配手册/PNG）与 `dist/twin/`（GLB 回读与坐标断言）端到端测试。

## 3. 最终验收命令（全部退出码必须为 `0`）

```powershell
ruff check src tests
mypy src
pytest -v --cov=loom_cog --cov-report=term-missing
loom-cog validate-specs
loom-cog coupon --process taobao_mjf_pa12
loom-cog build --all --process taobao_mjf_pa12 --export-twin
```
