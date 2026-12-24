# 系统架构设计（ARCHITECTURE）

## 1. 架构定位：Manufacturing-as-Code 硬件编译流水线

`loom-cog` 不自研任何前端渲染器，其本质是一套将“物理实测真值 + 加工工艺规则”编译为“工厂可生产文件 + 数字孪生挂载包”的确定性编译器：

```text
  [references/virtual-loom-3d-demo.mp4]   (视觉结构参考)
                     │
                     ▼
  [specs/*.yaml]  (唯一真值源: 手机实测 / COTS标准件 / 淘宝工艺公差 / 机架布局)
                     │
                     ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │                       loom-cog (Python / build123d)                 │
  │                                                                     │
  │  [1. primitives/]  2020防转凸台 / 沉头孔 / 螺母槽 / 腰型孔 / 加强筋    │
  │  [2. cots/]        标准件与物理禁区包络体 (屏幕/侧键/USB/FOV/扫掠区)   │
  │  [3. parts/]       6 大可制造零件家族 + 首单公差试片 (B-Rep 实体)      │
  │  [4. assemblies/]  槽位 / Z轴头 / 悬臂 / 整机装配关系                 │
  │  [5. checks/]      水密校验 / 布尔零干涉 / 孔距对齐 / DFM与淘宝估价    │
  └───────────────────┬─────────────────────────────┬───────────────────┘
                      │ (全部门禁通过后编译导出)      │
                      ▼                             ▼
           [dist/manufacture/]               [dist/twin/]
           • *.step / *.dxf / *.3mf          • manifest.json (锚点/位姿/材质)
           • inspection.png (四视图标注)      • *.glb (Y-up Three.js 轻量网格)
           • manifest.json (克重/预估价)              │
           • MASTER_BOM.md & ASSEMBLY_GUIDE.md       ▼
                      │                  [virtual-loom-3d (:8770)]
                      ▼                  (只读消费 /api/cog/* 挂载预演)
          [淘宝 / 嘉立创直接下单制造]
```

## 2. 模块职责拆分

| 包路径 | 职责 | 关键约束 |
| :--- | :--- | :--- |
| `src/loom_cog/specs.py` | Pydantic v2 配置加载与校验器，聚合工艺、COTS、机架与手机规格 | 严格类型校验；暴露未实测项清单（`verify_before_order`） |
| `src/loom_cog/video_ref.py` | 读取 `references/virtual-loom-3d-demo.mp4` 并按关键视角抽帧 | 无视频文件时优雅降级提示，不阻塞离线测试 |
| `src/loom_cog/primitives/` | 可复用机械特征构建器（纯参数化，消费 `ProcessSpec` 公差） | 零硬编码间隙；支持任意工艺切换 |
| `src/loom_cog/cots/` | 外购件与禁区包络体（仅用于干涉测试与装配图，不纳入制造下单） | 精确建模五大手机禁区与相机 FOV 视锥 |
| `src/loom_cog/parts/` | 全部定制零件注册表（每个零件返回标准 `PartArtifact`） | 每个零件自带推荐工艺、BOM 紧固件清单、Twin 锚点声明 |
| `src/loom_cog/assemblies/` | 将零件与 COTS/禁区按真实物理坐标装配，输出装配校验报告 | 验证多件间螺孔对齐与相对净空 |
| `src/loom_cog/checks/` | 四道自动化物理门禁（水密、零干涉、孔距、DFM 与估价） | Fail-Closed，任意红线不通过直接阻断发布 |
| `src/loom_cog/exporters/` | 双路导出：`manufacture.py`、`drawing.py`、`twin.py` | 离线纯 Python 渲染四视图；严格执行 Z-up 转 Y-up 坐标变换 |
| `src/loom_cog/cli.py` | 统一 Typer CLI 入口 | 提供 `validate-specs`、`inspect-video`、`coupon`、`check`、`build` |

## 3. CLI 命令设计

- `loom-cog validate-specs`：校验全部 YAML 配置合法性，并打印“下单前待卡尺复核项”。
- `loom-cog inspect-video [--video references/virtual-loom-3d-demo.mp4]`：从参考视频提取关键视角帧至 `workspace/video_frames/` 并生成结构摘要。
- `loom-cog coupon [--process taobao_fdm_petg]`：仅编译首单公差测试片至 `dist/manufacture/tolerance_coupon/`。
- `loom-cog check [--part <id> | --all] [--process taobao_fdm_petg]`：运行全套物理门禁并打印每件的干涉体积、包络尺寸、预估克重与价格。
- `loom-cog build [--part <id> | --all] [--process taobao_fdm_petg] [--export-twin]`：执行校验并编译输出 `dist/manufacture/`（以及可选 `dist/twin/`）。
