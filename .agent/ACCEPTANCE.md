# ACCEPTANCE.md - loom-cog 最终验收清单

完成后逐项核对，并在 `reports/final_summary.md` 中如实汇报：

1. **静态与类型门禁全绿**：
   - `ruff check src tests` 退出码 `0`。
   - `mypy src` 退出码 `0`（strict 模式）。
2. **物理自动化测试全绿与覆盖率达标**：
   - `pytest -v --cov=loom_cog --cov-report=term-missing` 全部通过。
   - 核心模块（`specs`、`primitives`、`cots`、`checks`、`exporters`）行覆盖率 `>= 85%`。
3. **零干涉与 DFM 硬门禁**：
   - 全部 12+ 个定制零件均通过单一有效水密实体校验（或明确的多件装配校验）。
   - 手机夹具、Z 轴执行头、哨兵悬臂与各自 COTS 禁区包络体布尔交集体积严格为 `0.0`（容差 `1e-6 mm^3`）。
   - 所有 3D 打印件尺寸符合淘宝打印床限制，所有平面大板输出合法 `.dxf`。
4. **工厂下单包完整可用（`dist/manufacture/`）**：
   - 每个零件均产出 `.step`（或 `.dxf`）、四视图尺寸标注 `inspection.png` 与 `manifest.json`（含体积、克重与淘宝预估人民币单价）。
   - 根目录生成完整的 `MASTER_BOM.md`（含标准件采购清单、定制上传文件表与下单前卡尺复核清单）与 `ASSEMBLY_GUIDE.md`。
5. **数字孪生挂载包完整可用（`dist/twin/`）**：
   - 产出符合 `docs/TWIN_CONTRACT.md` 的 `manifest.json` 与全部 `.glb` 文件。
   - 自动化测试回读每个 `.glb`，验证其为非空有效网格、坐标系已正确转为 Three.js Y-up、锚点类型与物理尺寸无偏差。
6. **边界与仓库洁净度**：
   - 同级上游仓库（`../virtual-loom-3d` 等）`git status` 零改动。
   - 无 `.mp4` 大视频、`dist/`、`workspace/` 被误提交进 Git 仓库。
   - `scripts/verify_all.ps1` 一键离线复验退出码 `0`。
