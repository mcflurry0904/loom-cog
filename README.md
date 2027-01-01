# loom-cog

`loom-cog` 是基于 Python `build123d` 的 Loom 硬件参数化设计与导出工具。它以 `specs/` 为唯一物理参数源，同一套源码同时生成可发给代工厂的加工包（`dist/manufacture/` 与 `dist/orders/`）和供 `virtual-loom-3d` 加载的数字孪生模型包（`dist/twin/` 与 `dist/twin.zip`）。

## 核心能力

- **真实制造导出（面向淘宝 / 嘉立创代加工）**：基于 `build123d`（OpenCascade B-Rep 内核）导出解析曲面 `.step`（V1 黑色 FDM PETG）、`.3mf` 与激光切割板材 `.dxf`，不依赖手工画图或三角网格拼接。
- **按参考视频拆解子系统**：以 `references/virtual-loom-3d-demo.mp4` 为参考蓝图，拆出 6 大可制造子系统与首单公差试片（Fit-Test Coupon）。
- **离线硬件物理门禁（pytest）**：在代码中自动检查水密性、布尔求交零干涉（避让屏幕、侧键、镜头凸起、USB-C 线缆、压头行程与相机视锥）、孔距对齐与克重估价。
- **双路导出**：同一份源码同时输出 `dist/manufacture/`（先打试片校准，再整批下单）与 `dist/twin/`（符合 `virtual-loom-3d` 坐标系与 `frame` / `carriage` / `slot` 锚点契约的 `.glb` + `manifest.json`）。

## 预留参考视频路径

请将录制的 `virtual-loom-3d` 运行参考视频放到下面路径（该路径已被 `.gitignore` 忽略，不会提交大文件）：

```text
references/virtual-loom-3d-demo.mp4
```

详细说明见 [references/README.md](references/README.md) 与 [docs/VIDEO_DECONSTRUCTION.md](docs/VIDEO_DECONSTRUCTION.md)。

## 快速开始

在 Windows x64 的仓库根目录执行。已安装 `.venv` 时直接运行复验脚本；脚本只使用本地解释器，不下载依赖。

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_all.ps1
```

新机器首次安装需要包源或本地 wheel 缓存，可用已验证的 Python 3.12 锁定组合（也可用标准 `venv` + `pip` 安装相同约束）：

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -c requirements-win-py312.txt -e ".[dev]"
```

### 日常命令

```powershell
.\.venv\Scripts\Activate.ps1
loom-cog validate-specs
loom-cog inspect-video
loom-cog coupon --process taobao_fdm_petg
loom-cog check --part phone_vise
loom-cog build --part z_head_carriage --export-twin
loom-cog check --all
loom-cog build --all --process taobao_fdm_petg --export-twin
```

- 仅手动复核视频时需要本机 ffmpeg 和原片，抽帧索引输出到 `workspace/video_frames/index.json`；缺少视频时提示并正常退出，详见 [影像分析](reports/video_analysis.md)。
- `--part` 接受单件 ID 或套件名，默认输出到 `dist/selected/<ID>/`，也可用 `--output` 指定独立目录；已有整机发布或其他选件清单的目录会被拒绝。整机发布需运行 `--all`。
- 试片单独编译到 `dist/manufacture/tolerance_coupon/`，首单请选用与批量相同的工艺。游标卡尺复测后更新 `specs/cots.yaml`、`specs/phones/`、`specs/processes.yaml`，再重新全量编译以同步更新询价包。外购件预算假设见 `specs/purchasing.yaml`。

### 八槽混装与顶置内六角压块

八个机位复用相同的 `phone_vise_base`、`phone_vise_jaw_x` 和 `phone_vise_jaw_y`。支持机身宽 66–80、长 135–172、厚 7.4–10.5 mm，背摄突出不超过 4 mm；尺寸落入范围后仍需核对键位、镜组、底边接口和散热区。四款样机为标称档案；旧版两份 6.7 英寸模板仅留作历史比对，其右键禁区与上侧压垫相交，不能直接套用。

每槽用两个 M4 沉头螺钉永久锁住左下 L 座，板底配 Ø9 平垫。手机贴左靠底，X、Y 压块各用两个底键在板上滑动。顶锁采用 M4×12 内六角、Ø9 平垫和防转方颈 T 母；换机时从上方各松一圈，标称有效啮合仍有 4.2 mm。六个托点将机背抬高 4.5 mm。X 导键现在距机底 32、98 mm，底板和压块须配套更新。下料、锁紧顺序和限程详见[装配手册](dist/manufacture/ASSEMBLY_GUIDE.md)。

### V1 走线和光学边界

3 mm 亚克力板上的八个 R4 通风窗均为 46.8 × 115.8 mm，按最小机身统一定位。前后横梁各贴一根 EPDM 垫条。八个 14 × 6 mm 穿线槽中心位于底端靠山前方 4 mm。电控挂架锁在右前底框，电源与开关之间留有 21 mm 装配净空。扁线的 X、Y 折返段各用一片 0.15 mm 锰钢，转向和垂直段使用柔性线。手眼使用四根 4 mm 绝缘隔柱，镜头仍高出台面 78 mm，详见[挂载与走线](docs/TWIN_CONTRACT.md)。全景拍摄按机控 Y=0 停车姿态校验，行进时原始视锥内会出现横梁和扁线。

如果同级目录 `../virtual-loom-3d/frontend` 已安装依赖，可运行下方联调检查：

```powershell
node scripts/smoke_consumer.cjs --assets-only   # 独立回读 GLB 网格边界与手眼相机安装面
node scripts/smoke_consumer.cjs                 # 只读联调 virtual-loom-3d 前端加载与行程/夹持校验（通过退出码为 0）
```

详细坐标约定见[消费端迁移核对](docs/TWIN_CONTRACT.md#消费端迁移核对)。

### 试片与实测批次

可以在 Git 忽略的 `workspace/` 目录下保留独立实测批次：先复制一份 `specs/` 副本，回填卡尺数据、试片补偿和实际报价（记录见[测量记录表](reports/measurement_record.md)），再针对该批次校验与编译，不改动原始模板。

```powershell
New-Item -ItemType Directory -Path workspace -Force | Out-Null
Copy-Item -LiteralPath specs -Destination workspace\sample-01 -Recurse
loom-cog validate-specs --specs workspace\sample-01
loom-cog coupon --specs workspace\sample-01 --output workspace\sample-01-out
loom-cog check --specs workspace\sample-01 --all
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\verify_all.ps1 -SpecRoot workspace\sample-01 -OutputRoot workspace\sample-01-out
```

`build` 同样支持 `--specs` 和 `--output`。`verify_all.ps1` 从仓库根目录解析相对路径，先以默认 `specs/` 跑完回归门禁，再用指定批次编译并审核实际输出目录；未指定 `--export-twin` 时保留既有孪生包。如需更换手机，将机型 YAML 放进该批次的 `phones/`，并在 `machine_frame.yaml` 的对应槽位行设置 `phone_spec`（未填写时回退 `default_phone_spec`），换机后必须重跑整机检查确认禁区无干涉。

### 全量输出与下单顺序

`dist/` 下所有制造文件、整机图和孪生包均由本地命令（`verify_all.ps1` 或 `loom-cog build --all --export-twin`）现场生成，Git 仅保存源码、规格与[本次验收记录](reports/final_summary.md)。

| 顺序 | 文件（运行全量构建后生成于 `dist/`） | 用途 |
|---|---|---|
| 1 | [总采购表](dist/manufacture/MASTER_BOM.md) · [复核记录表](reports/measurement_record.md) · [装配手册](dist/manufacture/ASSEMBLY_GUIDE.md) | 核对标准件、五金、裁垫、型材下料和待测项 |
| 2 | [公差试片](dist/orders/00_coupon.zip) | 可选单独打样（整单已含同一试片，请勿重复下单）；试插 M3/M4/M5、螺母和防转键 |
| 3 | [整机图](dist/review/assembly.png) · [参考装配 STEP](dist/review/assembly_reference.step) | 检查台面、头部和槽位关系，含简化外购包络，仅供装配参考 |
| 4 | [结构件](dist/orders/01_print.zip) · [底板](dist/orders/02_sheet.zip) | 校准后分开询价，先试一槽与执行头；按各自 `ORDER.txt` 数量核对，避免 STEP 与 3MF 重复计件 |
| 5 | [挂载包](dist/twin.zip) · [场景清单](dist/twin/manifest.json) | 按 [Three.js 锚点约定](docs/TWIN_CONTRACT.md) 以 v2 槽心和机身尺寸装载到 `virtual-loom-3d` |

实测复核前请保持规格中的 `verified: false`。

开发者或接手的 Agent 请先阅读 [AGENT.md](AGENT.md)。

## 目录结构

```text
loom-cog/
├── AGENT.md                      # 开发协作规范、工具链命令与 8 条制造红线
├── README.md                     # 项目说明与常用命令
├── CODEX_PROMPT.md               # 长任务参考说明
├── pyproject.toml                # Python 依赖、CLI 入口与 ruff/mypy 配置
├── requirements-win-py312.txt    # Windows Python 3.12 锁定依赖约束
├── .agent/                       # 长任务状态记录（GOAL/PLAN/PROGRESS/DECISIONS/ACCEPTANCE）
├── references/                   # 参考视频预留目录（放置 virtual-loom-3d-demo.mp4）
├── specs/                        # 唯一物理参数源（工艺公差、COTS 标准件、机架与手机实测档案）
├── docs/                         # 视频拆解、架构设计、淘宝 DFM 规范、孪生契约与开发计划
├── src/loom_cog/                 # 参数化建模、禁区包络、干涉校验与双路导出源码
├── tests/                        # 物理单测与编译链路回归测试
├── scripts/                      # 全量验证（verify_all.ps1）、产物审计与消费端联调脚本
├── reports/                      # 影像分析、测量记录与验收汇总
└── dist/                         # 本地构建产物（manufacture/、orders/、review/、twin/ 和 twin.zip）
```
