# Loom Cog · 八槽手拧虎钳 v2 验收记录

2026-12-23 · Windows x64 · Python 3.12 · 长度 mm · 质量 g · 金额人民币元

**四款标称手机混装通过。** 三件套 PA12 每槽 26.819 g、28.21 元。加每槽 12.00 元专用五金与硅胶预算，合计 40.21 元，八槽 321.68 元。质量只计打印件。四款档案均为 `verified: false`。本次为 B-Rep 和交付文件验收，未做实物测量、负载试验、供应商询价或消费端联调。

[总采购表](../dist/manufacture/MASTER_BOM.md) · [装配与放样](../dist/manufacture/ASSEMBLY_GUIDE.md) · [测量记录](measurement_record.md) · [装配图](../dist/review/assembly.png) · [参考 STEP](../dist/review/assembly_reference.step) · [装配数据](../dist/manufacture/assembly.json)

[首单试片](../dist/orders/00_coupon.zip) · [打印询价](../dist/orders/01_print.zip) · [底板询价](../dist/orders/02_sheet.zip) · [底板 DXF](../dist/manufacture/deck_plate/deck_plate.dxf) · [孪生压缩包](../dist/twin.zip) · [v2 清单](../dist/twin/manifest.json)

## 1　机械基准与适配

机顶向后，USB 端向前。按 80 × 172 外廓定义槽心，列 X 为 41、147、253、359，两排机控 Y 为 86、314，底边分别在 172、400。换机宽时先松开三颗底座手拧件，把左垫面设在槽心左侧 W/2 并锁紧。底板给出 7 mm 横向调节量。日常装取只需松紧 X 手轮和 Y 顶块。固定左靠山需要这次手工对中，未配置双向自定心丝杆。

- 宽 66–80、长 135–172、厚 7.4–10.5。六个承托位距底 18、72、112，背部标高 4.5，镜组最大凸起 4 时与板面名义差 0.5。上托耳仅宽 3.5，中央散热区悬空。垫厚 1、嵌入 0.8。按键避空段为距底 24–114，需逐台核实。
- X 采用 Ø3 × 35 带头双导销、M4 × 35 金属丝杆、Ø10 × 4 轮头、推力垫、防脱圈和右压板六角埋母。末端限开 81.5。Y 采用双导键、Ø14 × 4 低头 M4 及反装法兰母，六角端嵌入 FR4 直槽防转，最大开度 174。没有打印螺纹。
- 夹紧及松开按标称手轮外径、导销帽、螺母、硅胶与挡圈检查。松开按 X 退至轴向止点、Y 旋松一圈并滑到顶。工艺及五金公差需用试片和单槽实物复验。历史两份 6.7 英寸模板把按键区延伸至距底 134，覆盖上压点，未纳入本次适配，保留用于拒绝错误装机。

## 2　禁区与整机干涉

表中体积为 OCCT 对每款闭合和全开两种姿态的最大值，单位 mm³。侧键取全部按键的最大值。单件结果另见各自 manifest。最后一列为收笔位置下降至玻璃的名义行程，单位 mm。

| 档案 | 槽号 | 机身尺寸 | 屏幕 | 侧键 | 后摄 | USB-C | 散热 | 机身 | 触屏 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| [iphone_16_pro](../specs/phones/iphone_16_pro.yaml) | 01、07 | 71.5 × 149.6 × 8.25 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.15 |
| [android_budget_67](../specs/phones/android_budget_67.yaml) | 02、08 | 76.5 × 168 × 8.9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 8.50 |
| [android_flagship_63](../specs/phones/android_flagship_63.yaml) | 03、05 | 71.2 × 152.3 × 8.1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.30 |
| [legacy_compact_16_9](../specs/phones/legacy_compact_16_9.yaml) | 04、06 | 68 × 138 × 9.5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 7.90 |

另测宽、长、厚上下界的 8 种组合。对导轨平移取端点外包络覆盖连续开度，八槽两两共 28 对做实体求交。最小保守间隔 0.75，最高点 11.50，与最薄手机顶面相差 0.40。上方限高体积求交为 0.0 mm³。整机记录 977 次布尔检查，最大交集 0.0 mm³，拒绝阈值 10⁻⁶ mm³。584 项贴合检查最大间隙 5.684e-14，最大孔位或装配偏差 0。

## 3　结构隐患处理

| 项目 | 设计与 B-Rep 验证 |
|---|---|
| 后立柱 | 后横梁、立柱和 `mast_base_gusset` 同移至机控 Y=−80，横臂伸距 280。X 梁到立柱 16.00，滑车 MGN12H 扫掠至立柱 44.00，背板至立柱 54.00。取扫掠和极限位置的最小值 16.00，门槛 12。 |
| 板底加固 | 460 × 460 × 3 FR4，320 个 Ø8 风孔，24 条底座槽、8 条顶部锁紧槽、16 条键槽和 8 个 USB-C 下穿口。两侧 6 点加中梁 4 点。新增 420 长 2020 横梁，机控 Y=204，M5 通孔中心 X=73、179、285、391。3 厚硬隔套传力，实机再测挠度与振动。 |
| 手眼安装 | 取消隔柱，取成品托架最大朝下平面。光窗 [0, -68, 45.203864]，安装面 [0, -44.4, 45.203864]，高度差 23.6，PCB 与托架间隙 0。坐标均为滑车局部 Y-up。 |

收笔后跨机，名义笔尖标高 21.9。触屏下降量为 17.4−T，混装厚度差可达 3.1。实际驱动要能限程或配置经验证的限力顺应笔头。不能按所有手机都可用 10 mm 硬行程操作。标称模型未验证软头压缩、螺纹强度、夹力、线缆疲劳、振动、温升和动态标定。

## 4　制造与预算

| 零件与四视图 | 工艺 | 数量 | 外包络 | 单重 | 单价 | 小计 |
|---|---|---:|---|---:|---:|---:|
| [`fit_test_coupon`](../dist/manufacture/fit_test_coupon/inspection.png) | PA12 | 1 | 56 × 48 × 8.65 | 9.274 | 8.00 | 8.00 |
| [`phone_vise_base`](../dist/manufacture/phone_vise_base/inspection.png) | PA12 | 8 | 70.5 × 151.2 × 11.5 | 14.359 | 12.21 | 97.68 |
| [`phone_vise_jaw_x`](../dist/manufacture/phone_vise_jaw_x/inspection.png) | PA12 | 8 | 13.5 × 151.2 × 11.5 | 8.258 | 8.00 | 64.00 |
| [`phone_vise_jaw_y`](../dist/manufacture/phone_vise_jaw_y/inspection.png) | PA12 | 8 | 34 × 19.8 × 13.3 | 4.202 | 8.00 | 64.00 |
| [`deck_plate`](../dist/manufacture/deck_plate/inspection.png) | FR4 | 1 | 460 × 460 × 3 | 1022.920 | 95.22 | 95.22 |
| [`fan_mount`](../dist/manufacture/fan_mount/inspection.png) | PA12 | 12 | 120 × 19.2 × 15.8 | 17.416 | 14.80 | 177.60 |
| [`z_carriage_plate`](../dist/manufacture/z_carriage_plate/inspection.png) | PA12 | 1 | 54 × 4 × 143.1 | 25.827 | 21.95 | 21.95 |
| [`solenoid_mount`](../dist/manufacture/solenoid_mount/inspection.png) | PA12 | 1 | 46 × 4 × 34 | 5.951 | 8.00 | 8.00 |
| [`hand_cam_bracket`](../dist/manufacture/hand_cam_bracket/inspection.png) | PA12 | 1 | 54 × 84.2039 × 18.4 | 18.677 | 15.88 | 15.88 |
| [`umbilical_anchor`](../dist/manufacture/umbilical_anchor/inspection.png) | PA12 | 1 | 36 × 4 × 26 | 3.492 | 8.00 | 8.00 |
| [`mast_base_gusset`](../dist/manufacture/mast_base_gusset/inspection.png) | PA12 | 1 | 180 × 6 × 120 | 60.516 | 51.44 | 51.44 |
| [`boom_corner_brace`](../dist/manufacture/boom_corner_brace/inspection.png) | PA12 | 2 | 6 × 96 × 96 | 32.158 | 27.33 | 54.66 |
| [`sentry_cam_mount`](../dist/manufacture/sentry_cam_mount/inspection.png) | PA12 | 1 | 54 × 80 × 6 | 22.147 | 18.83 | 18.83 |
| [`nema17_corner_mount`](../dist/manufacture/nema17_corner_mount/inspection.png) | PA12 | 2 | 65 × 72 × 103 | 69.956 | 59.46 | 118.92 |
| [`idler_corner_mount`](../dist/manufacture/idler_corner_mount/inspection.png) | PA12 | 2 | 65 × 72 × 103 | 67.978 | 57.78 | 115.56 |
| [`control_box_bracket`](../dist/manufacture/control_box_bracket/inspection.png) | PA12 | 2 | 10 × 50 × 102 | 33.510 | 28.48 | 56.96 |
| [`cable_clip_2020`](../dist/manufacture/cable_clip_2020/inspection.png) | PA12 | 6 | 42 × 19.2 × 13 | 4.445 | 8.00 | 48.00 |

17 种、58 件，含一块试片。定制共 2026.23 g、1024.70 元。外购件预算含型材和八套虎钳五金 1849.75 元，整机合计 **2874.45 元**，不含手机、运费、工时和损耗。按 [工艺单价](../specs/processes.yaml) 与 [预算占位值](../specs/purchasing.yaml) 计算。支架为 MJF PA12，底板为 FR4。Y 压块总高度含伸入底板的导键。全部零件通过单实体水密、孔规、指定壁厚测点和床尺寸检查。

## 5　数字孪生与门禁

`schema_version=2.0.0`。CAD 到 Three.js 为 (x,y,z) → (x,z,−y)，GLB 内已变换。按 [契约](../docs/TWIN_CONTRACT.md) 查 `anchor_bindings.slot.clamp_kinematics`，绝对槽内平移为 `offset_mm + coefficients @ [W,H,T]`。底座 [−W/2,0,86]，X 压板 [W/2,0,86]，Y 压块 [0,0,86−H]，机身中心 [0,4.5+T/2,86−H/2]。滚花件父件、轴向和头部中心见 `hardware_local`。另用发布清单独立回算 8 个预装实例与 27 种边界和中间尺寸组合。每组 13 片垫共 455 次接触检查均为正面积贴合、无穿入。

- `ruff check src tests`、`mypy src`、`pytest -v --cov=loom_cog --cov-report=term-missing`、`pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/verify_all.ps1` 均退出 0。79 项通过，覆盖 2674/2715 行（98.49%）。specs 99.78%、primitives 100.00%、cots 100.00%、checks 96.69%、exporters 98.74%。
- 审计回读 16 个 3MF、17 个 STEP、DXF 的 387 个闭环、429 实体的参考装配和全部询价 ZIP。孪生共 16 个 GLB、57 个实例，机架 29、滑车 4、槽位 24。STEP 对 GLB 最大边界差 1.5258789e-06 mm。
- M0 至 M6 基线依次为 `32d8f79`、`4d80fb3`、`07b3d9f`、`b3377c5`、`b526af6`、`d55f478`、`687fec7`。本次沿用[原视频复核](video_analysis.md)的两排四列、下置风扇与滑车相机，按机械需求更新中心距和安装面。输出目录被 Git 忽略。本次仅在 loom-cog 写入，未改动同级仓库。

下单前按[卡尺复核表](measurement_record.md)逐项核对手机外廓、按键与镜头、弯头线、硅胶压缩、导销与螺母埋槽、旋钮高度、型材槽口、底板、限位、相机背面元件和笔头行程。建议先打试片，试装相邻两槽和执行头后再批量加工。
