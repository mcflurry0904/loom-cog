# V1 硬件编译架构

`loom-cog` 用同一份 build123d 解析实体生成制造包和数字孪生挂载包。视频提供布局线索。`specs/` 提供几何、装配、工艺和预算输入，其中尚待测量的外购件与手机保持 `verified: false`。

## 编译路径

```text
specs/ ──→ specs.py ──→ primitives/ + cots/ ──→ parts/
                                                │
                              checks/ ←─────────┤
                                                ↓
                                      assemblies/ + build.py
                                                │
                             ┌──────────────────┴──────────────────┐
                             ↓                                     ↓
                   manufacture/ + orders/                     twin/ + twin.zip
                 STEP、3MF、DXF、四视图                      GLB、Y-up 挂载清单
                  BOM、装配指南、校验记录                  frame / carriage / slot
                             │
                             └── review/ 参考整机 STEP 与总览图
```

| 层 | 实现与职责 |
|---|---|
| 输入 | `specs.py` 用 Pydantic v2 解析 `machine_frame.yaml`、`processes.yaml`、`cots.yaml`、`phones/` 和 `purchasing.yaml`，区分当前八槽在用机型与归档模板。`video_ref.py` 提供独立的可选抽帧入口。 |
| 实体 | `primitives/` 按工艺创建钻孔、腰槽、沉头、键、加强筋和窗口。`cots/` 描述标准件实体、禁区和视场。`parts/` 注册公差试片、虎钳、底板、滑车、悬臂、传动与开放电控套件。 |
| 检验与装配 | `checks/` 实测受力截面、孔轴与孔径，执行水密性、通规、零干涉及制造限制校验。`assemblies/` 统一放置实例、五金、支承、导轨与线束，核对贴合、行程、桌面和带路净空。 |
| 发布 | `build.py` 汇集校验结果、实例数量和预算。`exporters/` 写入暂存目录，完成所选导出及回读后再发布。整机输出替换受管理的目录，替换失败时回滚。 |

## 几何与装配契约

每个 `PartArtifact` 持有一个可制造实体、工艺、受力截面、孔位、说明、五金清单和挂载类型。`keepouts` 供零件与禁区求交，`inserts` 保存安装在零件局部坐标系下的外购实体。平垫圈、手眼隔柱、张紧螺钉和螺母等随父件安装，独立参与装配检查，不并入定制 STEP 或打印克重。底板通过 `min_ligament_mm` 和 `expected_inner_wires` 声明板材检验条件。

位置单位为 mm。机控 (X,Y) 先映射为 CAD (X,−Y)，再将 CAD (x,y,z) 转成 Three.js (x,z,−y)。槽心机控 X = 44/148/252/356，Y = 88/312。最大机身投影中心为槽位原点，窄机贴固定左下基准。固定底座挂载契约保持 `2.0.0`，光学、传动和布线参数详见 [孪生契约](TWIN_CONTRACT.md)。

## CLI 与目录隔离

| 命令 | 行为 |
|---|---|
| `loom-cog validate-specs` | 验证配置并列出下单前复核项目和归档模板 |
| `loom-cog inspect-video [--video <path>]` | 可选提取本地参考帧，缺片时给出提示 |
| `loom-cog coupon --process taobao_fdm_petg` | 单独生成 `dist/manufacture/tolerance_coupon/` 下的试片资料 |
| `loom-cog check --all` | 在内存执行全部零件及整机装配校验。用 `--part <id>` 可缩小到单件或套件 |
| `loom-cog build --all --process taobao_fdm_petg --export-twin` | 完整校验并发布到 `dist/`，默认板材采用 `taobao_laser_acrylic` |
| `loom-cog build --part idler_corner_mount --output workspace/idler` | 仅生成选中件资料。省略 `--output` 时单件和套件默认写入 `dist/selected/<id>/`，遇到已有整机发布目录则拒绝覆盖 |

`check` 与 `build` 在 `--part` 和 `--all` 之间二选一。实测批次可通过 `--specs` 传入独立配置目录。整机装配与完整预算以 `--all` 发布结果为准。全套门禁和产物审计见 [测试与验收](TESTING_AND_ACCEPTANCE.md)。
