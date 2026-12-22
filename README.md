# loom-cog

**Loom** 硬件工作站的参数化制造工坊（Manufacturing-as-Code）——将数字孪生里的理想结构，编译为现实世界可下单、可装配、可投入使用的真实机械零件组合。

## 关于名字：Loom Cog（织机古齿）

`loom-cog` 的名字，取自古老织布机上的一颗小齿轮。

在屏幕和数字孪生里，一切都是轻盈而完美的：铝型材不会下垂，悬臂不会共振，八台手机安静地悬停在平板上，既不需要螺丝锁紧，也没有电源线在背后拉扯。然而在古老的木架织布机里，真正把抽象的提花图样与经纬算法变成真实布匹的，从来不是宏大的概念，而是藏在梁柱与转轴之间、那一颗颗沉默咬合的小齿轮。

它小、朴素、甚至带着一点金属与机油的实感——要算壁厚，要留倒角，要敬畏代工厂 `0.2 mm` 的热收缩，要扛住 CoreXY 高速急停的惯性，要顶住手机长时运行的温升，还要在不遮挡顶部镜头和触控屏的前提下，把每一颗标准五金件严丝合缝地拧在一起。

`loom-cog` 就站在虚拟蓝图与物理世界的咬合面上：上游承接 `virtual-loom-3d` 的机架布局与真实卡尺尺寸，下游一边产出能直接发给淘宝或嘉立创打样的工业制造包（STEP / DXF / BOM / 成本核算），一边把带真实公差与外形的 `.glb` 实体反向送回数字孪生舞台接受视觉与行程联调。

留下这颗古老的小齿轮，算是给项目立一块铭牌：**虚界理想，实界咬合。**

## 核心能力

- **真实制造优先（面向淘宝 / 嘉立创代加工）**：基于 Python `build123d`（OpenCascade B-Rep 工业内核），原生导出无损解析曲面 `.step`（SLS/MJF 尼龙、SLA 韧性树脂）与 `.dxf`（激光切割板材），零手工画图、零网格破面。
- **从理想视频到真实装配**：以 `references/virtual-loom-3d-demo.mp4` 为视觉参考蓝图，把理想化拼接结构拆解为 6 大可制造子系统与首单公差试片（Fit-Test Coupon）。
- **硬件自动化单测（pytest 物理门禁）**：用代码做水密校验、布尔求交零干涉校验（避让屏幕、侧键、镜头凸起、USB-C 线缆、压头行程与相机 FOV）、孔距对齐校验与克重估价。
- **双路编译（工厂包 + 数字孪生包）**：同一份参数化源码同时生成 `dist/manufacture/`（直接下单）与 `dist/twin/`（符合 `virtual-loom-3d` 坐标系与 `frame` / `carriage` / `slot` 锚点契约的 `.glb` + `manifest.json`）。

## 预留参考视频路径

请将录制的 `virtual-loom-3d` 运行参考视频放置于以下路径（该路径已被 `.gitignore` 忽略，不会误提交大文件）：

```text
references/virtual-loom-3d-demo.mp4
```

详细说明见 `references/README.md` 与 `docs/VIDEO_DECONSTRUCTION.md`。

## 快速开始

```bash
# 1. 创建独立 Python 3.11+ 虚拟环境并安装依赖
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# 2. 校验规格配置与运行物理自动化单测
loom-cog validate-specs
pytest -v --cov=loom_cog

# 3. 编译公差试片（淘宝首单验证件）
loom-cog coupon --process taobao_mjf_pa12

# 4. 全量编译工厂下单包（STEP/DXF/BOM/四视图）与数字孪生挂载包（GLB/manifest）
loom-cog build --all --process taobao_mjf_pa12 --export-twin
```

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
└── dist/                         # 编译产物（manufacture/ 发淘宝下单，twin/ 喂数字孪生）
```
