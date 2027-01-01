# Loom Cog V1 装配与发布复核

基于 `7a6b212` · Windows x64 · Python 3.12 · 尺寸单位 mm

全部配置仍为 **`verified: false`**。以下为标称 B-Rep 计算和离线文件复核，尚未完成样机加载、限力、温升、电气安全或疲劳试验。运动时横梁和扁线可能遮挡哨兵视野，取全景时先停回机控 Y=0。

[采购表](../dist/manufacture/MASTER_BOM.md) · [装配手册](../dist/manufacture/ASSEMBLY_GUIDE.md) · [实测记录](measurement_record.md) · [装配图](../dist/review/assembly.png) · [参考 STEP](../dist/review/assembly_reference.step) · [装配数据](../dist/manufacture/assembly.json)

[选打试片](../dist/orders/00_coupon.zip) · [整单打印](../dist/orders/01_print.zip) · [底板询价](../dist/orders/02_sheet.zip) · [底板 DXF](../dist/manufacture/deck_plate/deck_plate.dxf) · [孪生压缩包](../dist/twin.zip) · [v2 清单](../dist/twin/manifest.json)

## 机械定型与换件

| 对象 | 本批标称值 | 安装复核 |
|---|---|---|
| 底板 | 460 × 460 × 3 哑光磨砂黑亚克力，八窗均为 46.8 × 115.8、R4。按最小兼容机身 66 × 135 四边内缩 9.6，最小实体筋 6.35 | 保留八处 14 × 6 下穿槽。中梁机控 Y=204，侧梁与中梁共十套 M5。前后边搭接各 4，沿搭接区贴 420 × 3 × 3 硬质 EPDM 垫条，加载后测挠度 |
| 虎钳 | 基准沉头孔轴线不动，固定座凸耳宽 14、高 4.2。硅胶压缩 0.2 后机背与凸耳仍间隔 0.1。X 导键距底 32 和 98。全开最小邻距 5.50 | 底板和 X 压块成组更换。全开与闭合均核对所有槽位六托耳的完整承压面积 |
| 紧固件 | 底座和压块各 16 片 Ø9 × 0.8 平垫。顶锁 M4×12 松一圈后螺钉最高 9.4，夹具最高 9.5，计入 1.0 不完全牙后有效啮合 4.2 | 试装检验沉头贴合、板底防裂、方颈攻通和松夹保持力 |
| 执行头 | 纵向双翻边 4 × 8 × 111.4。根部孔 X=±13、Z=−52，共用 M3×18 和 Ø7 平垫，至下压条 21.5。取消顶部闲孔 | 前 Ø6 批头、后 Ø10 套筒。电磁铁背窗 22 × 20，扫掠 ±2.5。弹簧笔头有效顺应行程至少 4.1，标称 5，逐台试触 |
| 手眼 | 4 根 M3 绝缘隔柱 Ø5 × 4，托盘底面高 105.6，镜头前端高 78 | 先共锁支架和压口，再装 PCB。核对背面器件和 PH2.0 接口。安装面从托盘朝下平面取得，不能取整个包围盒最低点 |
| 传动 | 两款角座的局部 −Y 单侧 6 厚大筋贴床，根部 R7.6，法兰三段 45° 斜顶窗。每座惰轮用两枚 M3×25 平端顶丝和埋入六角母对顶 M5 轴头，调节 ±4 | 松开让位侧，另一侧顶推，回抵后锁轴。复核带面和热态蠕变 |
| 电控 | 主托面 178 × 120 × 6，筋宽 12。挂架 4 圈壁、40% 填充，电源至开关水平净距 21.0，离桌 10.0 | 装配保留 8 处 2020 金属角码包络。实物另核接线、工具、端子护罩、接地与绝缘 |
| 走线 | 双半圆 R20，独立 0.15 厚锰钢片只嵌入水平折返区，名义应变 0.375%。扁线参考长 1249.26 | 垂直、转向和锁线鼻段仅用柔性线。前排充电线入板点内移，避让右前角码。另留端接及弯曲余量 |

## 预算与制造明细

| 项目 | 标称金额（元） |
|---|---:|
| 整批黑色 PETG 打印，含试片 | 183.12 |
| 亚克力激光切割 | 40.20 |
| 定制件小计 | 223.32 |
| 外购硬件与型材 | 933.43 |
| 整机，不含网关 | 1156.75 |
| 整机，含网关 | 1281.75 |

共 15 种打印件、39 件，含一件试片。打印 CAD 实体折重 **963.774 g**，按 1.27 g/cm³、¥0.19/g 估算。各分项显示到分，合计使用未舍入金额。实际耗材取决于切片、填充与支撑。外购采用[标称预算](../specs/purchasing.yaml)，两条 EPDM 垫条各按 ¥2 估算，其他新增五金沿用套包预算。未询价，手机、运费、工时及返工另计。

| 定制件 | 件数 | 单重 g | 合重 g | 金额 元 |
|---|---:|---:|---:|---:|
| [tolerance_coupon](../dist/manufacture/tolerance_coupon/manifest.json) | 1 | 11.661 | 11.66 | 2.22 |
| [phone_vise_base](../dist/manufacture/phone_vise_base/manifest.json) | 8 | 6.849 | 54.79 | 10.41 |
| [phone_vise_jaw_x](../dist/manufacture/phone_vise_jaw_x/manifest.json) | 8 | 7.006 | 56.05 | 10.65 |
| [phone_vise_jaw_y](../dist/manufacture/phone_vise_jaw_y/manifest.json) | 8 | 3.921 | 31.37 | 5.96 |
| [deck_plate](../dist/manufacture/deck_plate/manifest.json) | 1 | 562.604 | 562.60 | 40.20 |
| [z_carriage_plate](../dist/manufacture/z_carriage_plate/manifest.json) | 1 | 50.082 | 50.08 | 9.52 |
| [solenoid_mount](../dist/manufacture/solenoid_mount/manifest.json) | 1 | 7.483 | 7.48 | 1.42 |
| [hand_cam_bracket](../dist/manufacture/hand_cam_bracket/manifest.json) | 1 | 25.629 | 25.63 | 4.87 |
| [umbilical_anchor](../dist/manufacture/umbilical_anchor/manifest.json) | 1 | 10.407 | 10.41 | 1.98 |
| [mast_base_gusset](../dist/manufacture/mast_base_gusset/manifest.json) | 1 | 76.094 | 76.09 | 14.46 |
| [boom_corner_brace](../dist/manufacture/boom_corner_brace/manifest.json) | 2 | 40.436 | 80.87 | 15.37 |
| [sentry_cam_mount](../dist/manufacture/sentry_cam_mount/manifest.json) | 1 | 27.849 | 27.85 | 5.29 |
| [nema17_corner_mount](../dist/manufacture/nema17_corner_mount/manifest.json) | 2 | 98.645 | 197.29 | 37.49 |
| [idler_corner_mount](../dist/manufacture/idler_corner_mount/manifest.json) | 2 | 108.973 | 217.95 | 41.41 |
| [open_electronics_mount](../dist/manufacture/open_electronics_mount/manifest.json) | 1 | 102.963 | 102.96 | 19.56 |
| [y_rail_harness_clip](../dist/manufacture/y_rail_harness_clip/manifest.json) | 1 | 13.294 | 13.29 | 2.53 |

## 发布契约和物理门禁

- 固定底座契约 `2.0.0`，三个父节点及机控槽心 X=44/148/252/356、Y=88/312 保持不变。15 个 GLB，机架 11、滑车 4、槽位 24，总计 39 个实例。加载端成组更新模型和清单。
- 手眼局部挂面 [0,−40.4,45.203864]，新增 `optics.hand_cam_standoff_mm`。挂架 frame 原点 [331,−110,365]。两段弹片用 `strip_point_ranges` 和 `strip_bend_strain` 标明范围和应变。压块及底座平垫列入 `hardware_local`。详见[消费契约](../docs/TWIN_CONTRACT.md)。
- 参考装配 427 个实体，100,319 对候选检查，2,142 项装配求交，最大 0.0 mm³。其中 12 段扁线分别复核上下层横带、左右各两层纵带，共 72 项。583 项贴合最大间隙 5.68e-14，20 项对齐最大误差 0。
- 通规按目标孔径穿过受检厚度，圆孔两轴及腰槽短轴偏差上限 0.1。截面探针检查指定薄弱位置。装配碰撞阈值为 1e−6 mm³。工艺与几何检查均不能取代试片和实机验证。
- 单件、套件发布拒绝覆盖整机目录，回归测试逐文件比较拒绝前后的内容。四个在用手机档案与两个未引用模板分列。

## 验收记录

| 顺序 | 命令 | 退出码 | 结果 |
|---|---|---:|---|
| 1 | `ruff check src tests` | 0 | 通过 |
| 2 | `mypy src` | 0 | 严格检查 31 个源文件 |
| 3 | `pytest -v --cov=loom_cog --cov-report=term-missing` | 0 | 108 项通过，3,297 / 3,358 行，98.18% |
| 4 | `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/verify_all.ps1` | 0 | 再次通过 108 项测试、规格、试片、整机双路发布和文件审计 |
| 5 | `python scripts/inspect_v1.py` | 0 | 4,095 对轮廓最小间距 6.35，32 项充电下穿和 90 项随动线束检查通过 |

核心行覆盖率分别为 specs 99.80%、primitives 100%、cots 100%、checks 95.42%、exporters 98.91%，均超过 85% 门槛。见[覆盖率原始数据](../workspace/coverage.json)、[发布审计](../workspace/release-audit.json)和[独立复核输出](../workspace/review-inspect.log)。

- **发布文件回读**。16 款单件 STEP 均为单一有效实体，四视图、单件清单、批量报价和三个订单压缩包通过核对。15 款打印件通过尺寸检查和 Lib3MF 严格校验。亚克力 DXF 共 91 条闭环，净面积 157,592.282 mm²，另逐窗核对 32 段 R4 圆弧和 32 条相切直边。GLB 与 STEP 最大边界误差约 0.00000153 mm。
- **光学边界**。`inspect_v1.py` 在 Y=0 的五个停车采样点上测得扁线与哨兵原始视锥的交集为 0。在 X=200、Y=200/244/400 处测得遮挡，故 `all_sampled_poses_clear=false`。全景采集需停车。装配图局部视图经过简化，检查全部紧固件和隔柱请使用参考 STEP。
- **附加只读联调**。`node scripts/smoke_consumer.cjs --assets-only` 与完整 `node scripts/smoke_consumer.cjs` 均返回 0：`virtual-loom-3d` 消费端（`CogHardware.ts`、`Toolhead.ts` 等）已完成适配，内存编译加载 15 个 GLB 与 39 个实例，手眼安装面（高 105.6）、PCB 板背（高 101.6）、滑车行程与双次加载释放均通过校验。详见[迁移核对](../docs/TWIN_CONTRACT.md#消费端迁移核对)。这项跨仓联调独立于上述五项本仓验收。
- **仓库边界**。本轮只修改 `loom-cog`。只读检查时 `virtual-loom-3d` 工作树干净，`weaver` 与 `loom-workspace` 另有工作树变更，均未操作。未将视频、制造包、孪生包或运行目录纳入提交。
