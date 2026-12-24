# Loom Cog V1 定型与布线验收

2026-12-24 · 基于 `a50fcaa` · Windows x64 · Python 3.12 · 单位为 mm、g、人民币元

**机械装配与发布门禁通过，移动全程哨兵无遮挡未达成。** 原始视锥覆盖台心的随动机构。Y=0 停车拍摄时，扁线和右端扣与视锥的交集为零。夹具全行程与筋宽约束也使部分窗缘需要额外留料。以下均为标称几何数据，未实测或询价。全部四款手机与外购件保持 `verified: false`。

[总采购表](../dist/manufacture/MASTER_BOM.md) · [装配与放样](../dist/manufacture/ASSEMBLY_GUIDE.md) · [实测记录](measurement_record.md) · [装配图](../dist/review/assembly.png) · [参考 STEP](../dist/review/assembly_reference.step) · [装配数据](../dist/manufacture/assembly.json)

[选打试片](../dist/orders/00_coupon.zip) · [整单打印](../dist/orders/01_print.zip) · [底板询价](../dist/orders/02_sheet.zip) · [底板 DXF](../dist/manufacture/deck_plate/deck_plate.dxf) · [孪生压缩包](../dist/twin.zip) · [v2 清单](../dist/twin/manifest.json)

## 预算

| 项目 | 上轮 | V1 | 节省 | 降幅 |
|---|---:|---:|---:|---:|
| 定制件（含试片） | 861.42 | 199.19 | 662.23 | 76.88% |
| 纯硬件外购 | 1,803.55 | 929.43 | 874.12 | 48.47% |
| 纯硬件整机 | 2,664.97 | 1,128.62 | 1,536.35 | 57.65% |
| 含网关完整配置 | 2,664.97 | 1,253.62 | 1,411.35 | 52.96% |

上轮未单列网关，末行按原总价比较。新增内置 Linux 网关和 TF 卡为 125 元。外购含 8.752 m 2020 型材、角码、端座、五金、左电机 0.5 m 延长线和独立配电器材。按用户给定的标称价和 [分项假设](../specs/purchasing.yaml) 估算。手机、运输、工时和返工另计。

15 种打印件共 39 件，含一块试片。CAD 净体积按 PETG 密度 1.27 g/cm³ 折算 **836.797 g**。按整单 ¥0.19/g 计 158.99 元，另加 3 mm 哑光磨砂黑亚克力激光切割 40.20 元。未扣除填充空隙，也未计支撑和耗损，实际耗材以切片为准。合计按未舍入数据计算。单槽三件几何维持原设计，换材后实心折重 17.844 g。整单已含 tolerance_coupon，使用独立试片包时须去重。

| 定制件 | 件数 | 单重 | 合重 | 分项金额 |
|---|---:|---:|---:|---:|
| [tolerance_coupon](../dist/manufacture/tolerance_coupon/manifest.json) | 1 | 11.661 | 11.66 | 2.22 |
| [phone_vise_base](../dist/manufacture/phone_vise_base/manifest.json) | 8 | 6.332 | 50.65 | 9.62 |
| [phone_vise_jaw_x](../dist/manufacture/phone_vise_jaw_x/manifest.json) | 8 | 7.149 | 57.19 | 10.87 |
| [phone_vise_jaw_y](../dist/manufacture/phone_vise_jaw_y/manifest.json) | 8 | 4.364 | 34.91 | 6.63 |
| [deck_plate](../dist/manufacture/deck_plate/manifest.json) | 1 | 537.000 | 537.00 | 40.20 |
| [z_carriage_plate](../dist/manufacture/z_carriage_plate/manifest.json) | 1 | 32.476 | 32.48 | 6.17 |
| [solenoid_mount](../dist/manufacture/solenoid_mount/manifest.json) | 1 | 7.483 | 7.48 | 1.42 |
| [hand_cam_bracket](../dist/manufacture/hand_cam_bracket/manifest.json) | 1 | 23.485 | 23.48 | 4.46 |
| [umbilical_anchor](../dist/manufacture/umbilical_anchor/manifest.json) | 1 | 7.651 | 7.65 | 1.45 |
| [mast_base_gusset](../dist/manufacture/mast_base_gusset/manifest.json) | 1 | 76.094 | 76.09 | 14.46 |
| [boom_corner_brace](../dist/manufacture/boom_corner_brace/manifest.json) | 2 | 40.436 | 80.87 | 15.37 |
| [sentry_cam_mount](../dist/manufacture/sentry_cam_mount/manifest.json) | 1 | 27.849 | 27.85 | 5.29 |
| [nema17_corner_mount](../dist/manufacture/nema17_corner_mount/manifest.json) | 2 | 87.965 | 175.93 | 33.43 |
| [idler_corner_mount](../dist/manufacture/idler_corner_mount/manifest.json) | 2 | 85.477 | 170.95 | 32.48 |
| [open_electronics_mount](../dist/manufacture/open_electronics_mount/manifest.json) | 1 | 66.294 | 66.29 | 12.60 |
| [y_rail_harness_clip](../dist/manufacture/y_rail_harness_clip/manifest.json) | 1 | 13.294 | 13.29 | 2.53 |

所有打印件用同批黑色 PETG，严禁 PLA。0.2 层高，承力件至少 4 圈、1.6 壁、40% 填充。夹具和开放挂架 3 圈、20%。前惰轮用 M5 钢轴和金属套筒承剪。详细要求已写入采购表与打印包 ORDER.txt。

## 机械基准与底板

- 对照上轮的制造清单，11 种保留件体积与孔位、底板原有 74 个孔槽中心、8 个槽心、固定基准运动学、相机坐标一致。槽心为 X=44、148、252、356 与 Y=88、312，底端机控 Y=174、398。左下 L 座永久固定，顶置锁紧件改为普通 M4 内六角配防转方颈 T 母。六支点升高 4.5，夹具最高 9.5，最薄玻璃上表面余量 2.4。
- 保留 420 中梁和 Y=204、X=73/179/285/391 的四个 M5 通孔。后柱到梁、滑车最小距离为 16、44。三根国产普通级 MGN12H 实体按 500 建模，修正原模型 X=480、Y=530 的长度差异。X 梁仍为 480，导轨两端各伸出 10。导轨最短余量 X=27.3、Y=18.3。背板和两层带孔位不动。手眼托架底面与 PCB 背面零间隙，局部挂点 [0, −44.4, 45.203864]。
- 取消 6 台风扇、12 个支座和 4 根专用横档。单块 460 × 460 亚克力板上有 8 个 R4 通风窗和 8 个 14 × 6 长圆穿线槽。线槽中心在底边前方 4，即机控 Y=178、402。矮头按宽 14、厚 5、伸出 5.5、线径 3 建模，只有线身穿板。四款轮换八槽共 32 个弯头检验通过。
- **开窗取舍**。按机身内缩 9 放样，X 两个导键附近和 Y 轨组一端保留连续圆角护筋。以 168 长机身为例，即使均匀内缩 10，窗后缘仍到距底 158，Y 锁槽从 141.65 起，二者重叠。实际窗后缘最远 135.30，无法保持四边统一内缩 8–10。四款窗外接宽 × 长按下表机型顺序为 53.5 × 126.3、58.5 × 126.3、53.2 × 126.3、50 × 120。
- 边缘六个 M5 腰孔保持中心，调节行程由 5 改成 2。DXF 共 91 个闭环，STEP 对所有 4,095 对内外轮廓直接求距，最小实体筋宽 **6.35**，位于窗缘与导向槽之间。仍须按成品补偿激光切缝并检查裂纹。

## 手机和装配检查

四档均比较夹紧与松开两姿态。表内交集取最大值，单位 mm³。

| 档案 | 槽号 | 机身尺寸 | 屏幕 | 侧键 | 后摄 | USB-C | 散热 | 机身交集 | 触屏行程 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| [iphone_16_pro](../specs/phones/iphone_16_pro.yaml) | 01、07 | 71.5 × 149.6 × 8.25 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.15 |
| [android_budget_67](../specs/phones/android_budget_67.yaml) | 02、08 | 76.5 × 168 × 8.9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 8.50 |
| [android_flagship_63](../specs/phones/android_flagship_63.yaml) | 03、05 | 71.2 × 152.3 × 8.1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.30 |
| [legacy_compact_16_9](../specs/phones/legacy_compact_16_9.yaml) | 04、06 | 68 × 138 × 9.5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 7.90 |

宽、长、厚上下界共 8 种组合均检查夹紧与松开。对导轨平移取端点包络，覆盖 X、Y 任意独立开度及五金。共 28 对槽位做实体求交和 5 mm 扩张检查。**最小间隔 7.50**，在 X 全开与相邻 L 座之间由两件实体直接复测。4 款手机轮换至 8 槽的 32 项有效屏越界体积均为零，工作区为 [0,400] × [0,400]。按各档案边距另算得有效屏幕在机控 X 5.38–389.90、Y 9.20–396.62 内。

整机参考 STEP 共 351 个实体。68,455 对候选检查，1,592 项装配求交最大 **0.0 mm³**。502 项贴合最大间隙 5.68e-14，19 项对齐最大误差 0。刚体与禁区检查包括开口、设备、台面、夹具、工作区域、两层带下方走廊和停车时的哨兵视锥。运动时的可见性另列。

## 开放电控与线束

- 取消侧箱与两片侧挂板。右前下框两根型材各锁两个挂耳。托面 160 × 120，含挂耳、锁线鼻的打印外形 228 × 154 × 6，最低面离桌 10。LRS-100-12 和开关在下层，四根 39 隔柱支承绝缘板，降压、GRBL、loom-spark、网关在上层。选 150-12 须先核实尺寸。供电按八路 MOSFET 和手机电池温度 BLE 上报规划，未修改固件或网关。
- 滑车压口复用手眼支架根部两孔，通道 12.5 × 4.5。线束标称 12 × 4，含 0.5 锰钢片。右端扣利用右端座朝向台心的外露侧面，整体在工作区外，经上轨下方转至右外侧。右前锁线鼻用两道扎带承受随动拉力。线长约 1259.66，两段 R20 半速折返。分段连续包络与固定实体、工作区和带面检查通过，另对 30 个姿态做 90 项压口、随动扣及工作区求交。
- 充电参考线长 73.2–610.38，左右电机分别 1289.15 和 803.15，顶部相机 1906.5。左电机原配 1 m 不足，预算含延长线。参考路径止于挂架或锁线鼻，需另留端接和弯曲余量。
- **视野限制**。Y=0 的 X=0、100、200、300、400 五个位置，扁线与原始哨兵视锥交集均为零。移动到 (200,200) 时，原始光锥与扁线包络相交 36,443.73 mm³。该值表示光学可见性，不能转换为屏幕遮挡面积。建议全景取图停车。未在其他仓库实现停车联锁。
- 挂架端子防护、绝缘与接地、供电容量和温升、压口夹持、钢片许用弯曲半径和寿命、夹具保持力、板材挠度、端座接口及紧固件啮合均需实物复核。几何验收不代表通电或疲劳试验通过。

## 孪生与复验

保留 v2.0.0、Y-up 毫米、15 个 GLB。机架 11、滑车 4、槽位 24，共 39 个实例。移除 fan_mount 和 control_box_bracket，更新 deck_plate 与 umbilical_anchor，新增 y_rail_harness_clip 和 open_electronics_mount。最大 STEP/GLB 边界误差 1.52588e-06 mm。运动系数、槽心、光学均保持。M4 锁紧头沿用旧字段 knob，外径按 7 输出。

[消费契约](../docs/TWIN_CONTRACT.md) 中 drivetrain 提供导轨、17HS4401、外向插座、2GT 带面和轮组。wiring 提供 umbilical_flat、charging_cables、motor_cables、sentry_cable。以机控 [200,200] 为参考，扁线点按逐点 X/Y 系数平移，折返点系数为 0.5。右侧扣的中立 frame 实例只需加 [0,0,Y−200]。

用当前同级仓库的只读 FastAPI 路由、Three.js 加载器及装配模块各重载两次。清单、全部 GLB、相机贴合、八槽开合和头部移动通过。前端测试在内存中执行，使用本地文件模拟 fetch。当前前端自行生成控制器，只读取三类锚点，右端扣为静态中立位，尚未消费新增走线数据。没有改动任何同级仓库，也未验证浏览器文件监听自动刷新。

| 门禁 | 结果 |
|---|---|
| `ruff check src tests` | 0 |
| `mypy src` | 0，31 个文件 |
| `pytest -v --cov=loom_cog --cov-report=term-missing` | 0，85 通过，2913/2959 行，98.45% |
| `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/verify_all.ps1` | 0，复验、全量编译、15 个严格 3MF 和发布审计均通过 |

核心覆盖率为 specs 99.79%、primitives 100.00%、cots 100.00%、checks 95.77%、exporters 98.81%。可选独立几何复测用 `python scripts/inspect_v1.py`，同级前端已安装依赖时可用 `node scripts/smoke_consumer.cjs` 验证装载。版本库只跟踪源码、规格和文档。旧发布已在本仓库 workspace 内归档。历史参考见[视频拆解](video_analysis.md)。
