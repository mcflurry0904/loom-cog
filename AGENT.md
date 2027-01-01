# AGENT.md - loom-cog 最高优先级协作规则

## 项目原点与第一信条：Loom Cog（织机古齿）

`loom-cog` 得名于古老织布机上的一颗小齿轮。屏幕中的数字孪生没有重力、公差和振动，而现实世界里，正是这一颗颗不起眼却严丝合缝的小齿轮，把算法与蓝图真正咬合成能持续运转的机器。

留下这个名字，既是给项目的艺术注脚，也是写给每一位参与协作的人类与 Coding Agent 的工程直觉：**虚界理想，实界咬合。**

在编写任何一行建模或校验代码前，请牢记四条机械本能：

1. **拒绝悬浮建模**：零件不是为了渲染图好看，而是为了拧上真螺丝投入使用。每个零件必须有清晰的受力路径、标准紧固件安装位以及拧螺丝的扳手/批头操作空间。
2. **敬畏公差与工艺**：现实世界不存在 `0.000 mm` 配合。所有孔径、槽宽、间隙与壁厚必须从 `specs/processes.yaml` 读取，严禁在零件源码里硬编码魔数；固定孔优先做成腰型调节槽以吸收淘宝代加工与型材误差。
3. **标准件承重，定制件咬合**。2020 铝型材和角码、直线导轨、步进电机、推拉电磁铁、硅胶垫、隔柱、理线卡扣和 M3/M4/M5 五金全部用现成标准件（COTS），绝不试图用 3D 打印一体成型精密螺纹或脆弱弹性卡扣。
4. **物理单测先行，双端编译闭环**：零件能不能用，不靠肉眼猜，靠 B-Rep 布尔求交零干涉单测与四视图工程图验证；同一套源码同时编译出淘宝制造包与数字孪生 `.glb` 挂载包。

## 必须按顺序通读的规范文档

动手写代码前，请依次阅读：

1. `AGENT.md`（本文件，最高红线）
2. `.agent/GOAL.md`、`.agent/PLAN.md`、`.agent/PROGRESS.md`、`.agent/DECISIONS.md`、`.agent/ACCEPTANCE.md`
3. `references/README.md` 与 `docs/VIDEO_DECONSTRUCTION.md`（参考视频路径与真实机械拆解清单）
4. `docs/ARCHITECTURE.md`（四层架构与 CLI 契约）
5. `docs/DFM_AND_TAOBAO_GUIDE.md`（黑色 PETG 整单 FDM 与哑光黑亚克力激光切割规范）
6. `docs/TWIN_CONTRACT.md`（面向 `virtual-loom-3d` 的 `.glb` 与 `manifest.json` 导出契约）
7. `docs/TESTING_AND_ACCEPTANCE.md` 与 `docs/DEV_PLAN.md`
8. `specs/` 下全部 YAML 真值文件与 `pyproject.toml`

## 不可违背的 8 条硬红线

1. **严禁修改任何同级业务仓库**：严禁改动 `../virtual-loom-3d`、`../loom-gateway`、`../weaver`、`../loom-workspace`、`../magic-cloth`、`../loom-arena` 内的任何文件。允许以只读方式查阅 `../virtual-loom-3d/config/` 或源码核对尺寸基准与孪生消费契约。
2. **核心内核强制 B-Rep（`build123d`）**：所有可制造零件必须由 `build123d` 构建精确解析实体并原生导出 `.step`（以及板材 `.dxf`）。严禁用三角网格手工拼凑或用 Three.js 替代实体建模。
3. **面向淘宝代加工的可制造性**：
   - 严禁设计超过 `250 x 250 mm` 的大块 3D 打印平板（大平面件如多孔底板必须拆分为 `.dxf` 激光切割件，其余结构件拆分为模块化小件）。
   - 壁厚不得低于当前工艺 `min_wall_mm`，承力截面另须达到 `structural_wall_mm`。V1 默认 PETG 两项分别为 `>= 2.0 mm`、`>= 2.5 mm`。亚克力底板实体筋宽必须 `>= 6.0 mm`。
   - 所有需与 2020 铝型材对齐的零件必须带 `6.0 mm` 槽防转凸台（扣除工艺间隙）或双孔防转定位。
4. **零干涉红线（Fail-Closed）**：所有零件必须通过与 COTS 禁区包络体（手机屏幕区、侧键区、镜头凸起、USB-C 插头与弯折空间、底部散热风道、压头扫掠区、相机 FOV 视锥）的布尔求交测试，交集体积必须严格为 `0`（容差 `1e-6 mm^3`）。
5. **诚实标注实测与标称尺寸**：`specs/cots.yaml` 与 `specs/phones/` 中尚未经游标卡尺实测的尺寸必须显式标记 `verified: false`（`source: nominal`），并在最终下单清单中列出“下单前卡尺复核清单”，严禁伪造实测数据。
6. **无头离线可复验**：全部测试、STEP/DXF/GLB 导出和四视图 PNG 工程图渲染必须在无显示器、无外部网络、无 Blender、无外部 API Key 的纯本地 Python 环境中跑通。
7. **长任务持久化纪律**：严格按 `.agent/PLAN.md` 的 M0 -> M6 里程碑推进；每完成一个里程碑，必须通过 `ruff`、`mypy`、`pytest`，同步更新 `.agent/PROGRESS.md` 并记录关键机械权衡至 `.agent/DECISIONS.md`，然后提交一次清晰的 `git commit`。单个环境/依赖阻塞连续失败 3 次即停止死循环，记录至 `.agent/DECISIONS.md` 并采用文档规定的稳健备选方案。
8. **严禁大文件与运行产物污染 Git**：`references/*.mp4`、`dist/`、`workspace/`、`artifacts/` 必须在 `.gitignore` 中忽略，严禁提交到 Git 历史。

## V1 设计基准

固定左下底座与两只顶锁压块沿用 `schema_version: "2.0.0"`。机控槽心 X 为 44、148、252、356，Y 为 88、312，单位 mm。槽心是最大手机包络的投影中心，窄机仍靠左下基准。八槽共用同一散热窗轮廓。全量发布用 `--all`，单件或套件用 `--part` 写入独立目录。任何规格、几何或装配位置改动后均须同步复验制造包与孪生包。

## Windows 验证命令

在 `C:\repo\loom-cog` 根目录使用原生 Windows `pwsh` 执行：

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_all.ps1
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\mypy.exe src
.\.venv\Scripts\loom-cog.exe validate-specs
.\.venv\Scripts\pytest.exe -v --cov=loom_cog
.\.venv\Scripts\python.exe scripts\inspect_v1.py
node scripts/smoke_consumer.cjs
```

- `scripts\verify_all.ps1` 会依次执行 `ruff`、`mypy`、`pytest --cov=loom_cog`、`validate-specs`、`coupon`、`build --all --export-twin` 与 `scripts/audit_release.py`。
- `node scripts/smoke_consumer.cjs` 需同级 `..\virtual-loom-3d\frontend\node_modules` 已安装（纯内存运行，不写文件）；若仅需检查导出的 `.glb` 包络与托盘安装面，可用 `node scripts/smoke_consumer.cjs --assets-only`。
