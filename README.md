# loom-cog

**Loom** 硬件工作站的参数化制造工坊（Manufacturing-as-Code）——将数字孪生里的理想结构，编译为现实世界可下单、可装配、可投入使用的真实机械零件组合。

## 关于名字：Loom Cog（织机古齿）

`loom-cog` 的名字，取自古老织布机上的一颗小齿轮。

在屏幕和数字孪生里，一切都是轻盈而完美的：铝型材不会下垂，悬臂不会共振，八台手机安静地悬停在平板上，既不需要螺丝锁紧，也没有电源线在背后拉扯。然而在古老的木架织布机里，真正把抽象的提花图样与经纬算法变成真实布匹的，从来不是宏大的概念，而是藏在梁柱与转轴之间、那一颗颗沉默咬合的小齿轮。

它小、朴素、甚至带着一点金属与机油的实感——要算壁厚，要留倒角，要敬畏代工厂 `0.2 mm` 的热收缩，要扛住 CoreXY 高速急停的惯性，要顶住手机长时运行的温升，还要在不遮挡顶部镜头和触控屏的前提下，把每一颗标准五金件严丝合缝地拧在一起。

`loom-cog` 就站在虚拟蓝图与物理世界的咬合面上：上游承接 `virtual-loom-3d` 的机架布局与真实卡尺尺寸，下游一边产出能直接发给淘宝或嘉立创打样的工业制造包（STEP / DXF / BOM / 成本核算），一边把带真实公差与外形的 `.glb` 实体反向送回数字孪生舞台接受视觉与行程联调。

留下这颗古老的小齿轮，算是给项目立一块铭牌：**虚界理想，实界咬合。**

## 核心能力

- **真实制造优先（面向淘宝 / 嘉立创代加工）**：基于 Python `build123d`（OpenCascade B-Rep 工业内核），原生导出无损解析曲面 `.step`（V1 黑色 FDM PETG）与 `.dxf`（激光切割板材），零手工画图、零网格破面。
- **从理想视频到真实装配**：以 `references/virtual-loom-3d-demo.mp4` 为视觉参考蓝图，把理想化拼接结构拆解为 6 大可制造子系统与首单公差试片（Fit-Test Coupon）。
- **硬件自动化单测（pytest 物理门禁）**：用代码做水密校验、布尔求交零干涉校验（避让屏幕、侧键、镜头凸起、USB-C 线缆、压头行程与相机 FOV）、孔距对齐校验与克重估价。
- **双路编译（工厂包 + 数字孪生包）**：同一份参数化源码同时生成 `dist/manufacture/`（先试片与实测，再批量）与 `dist/twin/`（符合 `virtual-loom-3d` 坐标系与 `frame` / `carriage` / `slot` 锚点契约的 `.glb` + `manifest.json`）。

## 预留参考视频路径

请将录制的 `virtual-loom-3d` 运行参考视频放置于以下路径（该路径已被 `.gitignore` 忽略，不会误提交大文件）：

```text
references/virtual-loom-3d-demo.mp4
```

详细说明见 `references/README.md` 与 `docs/VIDEO_DECONSTRUCTION.md`。

## 快速开始

在 Windows x64 的仓库根目录执行。已安装本项目 `.venv` 时直接跑复验即可。脚本使用本地解释器，不下载依赖。

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_all.ps1
```

新机器首次安装需要包源或本地 wheel 缓存。此处给出经过验证的 Python 3.12 依赖组合。也可用标准 `venv` 与 `pip` 安装相同约束。

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -c requirements-win-py312.txt -e ".[dev]"
```

### 日常使用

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

- 仅手动复核视频时需要本机 ffmpeg 和原片。抽帧索引在 `workspace/video_frames/index.json`。缺片时提示并正常退出。见[影像分析](reports/video_analysis.md)。
- `--part` 接受单件 ID 或套件名。选件默认输出到 `dist/selected/<ID>/`。可用 `--output` 指定独立目录。已有整机发布或其他选件清单的目录会被拒绝。同一选件可在独立目录重建。整机发布需跑 `--all`。
- 试片单独编译到 `dist/manufacture/tolerance_coupon/`。首单用与批量相同的工艺。用实物更新 `specs/cots.yaml`、`specs/phones/`、`specs/processes.yaml` 后重新全量编译，确保询价包也已更新。外购预算假设在 `specs/purchasing.yaml`。

### 八槽混装与顶置内六角压块

每槽复用 `phone_vise_base`、`phone_vise_jaw_x` 和 `phone_vise_jaw_y`。机身宽 66–80、长 135–172、厚 7.4–10.5 mm，背摄突出不超过 4 mm。尺寸符合还需核对键位、镜组、底边接口和散热区。四款样机为标称档案。旧版两份 6.7 英寸模板留作历史比对，其右键禁区与上侧压垫相交，不能直接套用。

每槽两个 M4 沉头螺钉永久锁住左下 L 座，板底配 Ø9 平垫。手机贴左靠底，X、Y 压块各用两个底键在板上滑动。顶锁使用 M4×12 内六角、Ø9 平垫和防转方颈 T 母。换机时从上方各松一圈，标称有效啮合仍有 4.2 mm。六个托点将机背抬高 4.5 mm。X 导键现在距机底 32、98 mm，底板和压块须配套更新。下料、锁紧顺序和限程详见[装配手册](dist/manufacture/ASSEMBLY_GUIDE.md)。

### V1 走线和光学边界

3 mm 亚克力板上的八个 R4 通风窗均为 46.8 × 115.8 mm，按最小机身统一定位。前后横梁各贴一根 EPDM 垫条。八个 14 × 6 mm 穿线槽中心在底端靠山前方 4 mm。电控挂架锁在右前底框，电源与开关之间留 21 mm 装配净空。扁线的 X、Y 折返段各用一片 0.15 mm 锰钢，转向和垂直段用柔性线。手眼使用四根 4 mm 绝缘隔柱，镜头仍高出台面 78 mm。详见[挂载与走线](docs/TWIN_CONTRACT.md)。全景拍摄按机控 Y=0 停车姿态校验，行进时原始视锥内会出现横梁和扁线。

安装了同级前端依赖时可运行 `node scripts/smoke_consumer.cjs --assets-only` 独立回读网格和托盘安装面；直接运行 `node scripts/smoke_consumer.cjs` 会只读联调实际前端（`virtual-loom-3d` 消费端已完成适配，完整加载与行程/夹持校验退出码为 0），详细坐标约定见[消费端迁移核对](docs/TWIN_CONTRACT.md#消费端迁移核对)。

### 试片与实测数据

可以在 Git 忽略的目录保留独立批次。首次复制后，在副本里回填卡尺数据、试片补偿和实际价格。记录见 [测量记录表](reports/measurement_record.md)。请保留测量原件，构建只在输出目录内写文件。

```powershell
New-Item -ItemType Directory -Path workspace -Force | Out-Null
Copy-Item -LiteralPath specs -Destination workspace\sample-01 -Recurse
loom-cog validate-specs --specs workspace\sample-01
loom-cog coupon --specs workspace\sample-01 --output workspace\sample-01-out
loom-cog check --specs workspace\sample-01 --all
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\verify_all.ps1 -SpecRoot workspace\sample-01 -OutputRoot workspace\sample-01-out
```

`build` 也接受 `--specs` 和 `--output`。脚本从仓库根解析相对路径，先按仓库基准运行回归测试，再用指定批次校验、编译并审核实际产物。每个批次单独设输出目录。全量发布校验后整体替换本次生成的受管目录，未请求导出孪生时保留既有孪生包。若更换手机，将机型 YAML 放进该批次的 `phones/`，在 `machine_frame.yaml` 的每行槽位上设置 `phone_spec`。未填写时使用 `default_phone_spec`。每台手机的禁区由自身档案给出，选定新机型后请跑整机检查。

### 全量输出与下单顺序

| 顺序 | 文件 | 用途 |
|---|---|---|
| 1 | [总采购表](dist/manufacture/MASTER_BOM.md) · [复核记录表](reports/measurement_record.md) · [装配手册](dist/manufacture/ASSEMBLY_GUIDE.md) | 核对标准件、五金、裁垫、型材下料和待测项 |
| 2 | [公差试片](dist/orders/00_coupon.zip) | 可选单独打样。整单已含同一试片，请勿重复下单。试插 M3/M4/M5、螺母和防转键 |
| 3 | [整机图](dist/review/assembly.png) · [参考装配 STEP](dist/review/assembly_reference.step) | 检查台面、头部和槽位关系，含简化外购包络，仅供装配参考 |
| 4 | [结构件](dist/orders/01_print.zip) · [底板](dist/orders/02_sheet.zip) | 校准后分开询价，先试一槽和执行头。按各自 ORDER.txt 数量核对，避免 STEP 与 3MF 重复计件 |
| 5 | [挂载包](dist/twin.zip) · [场景清单](dist/twin/manifest.json) | 使用 [Three.js 锚点约定](docs/TWIN_CONTRACT.md)，按 v2 槽心和机身尺寸装载 |

实测前请保留 `verified: false`。制造文件和整机图均由本地命令生成，Git 只保存源码、规格与[本次验收记录](reports/final_summary.md)。

## 目录结构

```text
loom-cog/
├── AGENT.md                      # 写给 Coding Agent 的原点信念与硬红线
├── README.md                     # 项目总览与使用手册
├── CODEX_PROMPT.md               # 长任务一键开工提示词
├── pyproject.toml                # Python 依赖、CLI 入口与静态检查配置
├── .agent/                       # 长任务持久化五件套（GOAL/PLAN/PROGRESS/DECISIONS/ACCEPTANCE）
├── references/                   # 参考视频预留目录（放入 virtual-loom-3d-demo.mp4）
├── specs/                        # 唯一物理真值源（加工工艺公差、COTS标准件、机架与手机实测）
├── docs/                         # 视频结构拆解、架构设计、淘宝DFM规范、数字孪生契约与开发计划
├── src/loom_cog/                 # 核心建模、禁区包络、干涉校验与双路导出源码
├── tests/                        # 物理单测与编译链路回归测试
├── scripts/                      # 全量离线复验及实际产物回读
├── reports/                      # 影像分析、最终验收与单件核算
└── dist/                         # manufacture/、orders/、review/、twin/ 和 twin.zip
```
