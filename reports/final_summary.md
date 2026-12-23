# Loom Cog · 固定基准与顶置滑块验收记录

2026-12-23 · Windows x64 · Python 3.12 · 长度 mm · 质量 g · 金额人民币元

**做法 A 通过四款标称手机混装检查。** 三件套 PA12 每槽 14.191 g、24.00 元。加每槽 6.00 元专用五金与硅胶预算，合计 30.00 元，八槽 240.00 元。上轮打印件 26.82 g，本轮减重 47.09%。单槽质量只计 PA12。四款档案均为 `verified: false`。本次为 B-Rep 和交付文件验收，未做实物测量、负载试验、供应商询价或消费端联调。

[总采购表](../dist/manufacture/MASTER_BOM.md) · [装配与放样](../dist/manufacture/ASSEMBLY_GUIDE.md) · [测量记录](measurement_record.md) · [装配图](../dist/review/assembly.png) · [参考 STEP](../dist/review/assembly_reference.step) · [装配数据](../dist/manufacture/assembly.json)

[首单试片](../dist/orders/00_coupon.zip) · [打印询价](../dist/orders/01_print.zip) · [底板询价](../dist/orders/02_sheet.zip) · [底板 DXF](../dist/manufacture/deck_plate/deck_plate.dxf) · [孪生压缩包](../dist/twin.zip) · [v2 清单](../dist/twin/manifest.json)

## 1　机械基准与适配

槽心取 80 × 172 最大手机投影中心。机控 X 为 44、148、252、356，Y 为 88、312。列距 104，行距 224，机顶向后，USB 端向前。左垫面 X 为 4、108、212、316，底边 Y 为 174、398。机身换宽或换长时，两个基准面都保持不动。

- 每槽两颗 M4×12 沉头螺钉经圆孔固定 L 座。六个承托点距底 18、72、112，硅胶厚 1，嵌入 0.8，背部标高 4.5。上托耳宽 3.5，中央风道悬空。机身宽 66–80、长 135–172、厚 7.4–10.5，镜组凸起 4 时与板面名义净空 0.5。右侧分段压块在距底 24–114 处留空。两个分离的底挡之间走 USB-C 弯头，开口覆盖机宽变化引起的 7 mm 横移。
- X 和 Y 压块各有两条伸入 FR4 的 1.8 高导键和一颗顶置 M4×10 滚花螺钉。方颈 7 × 7，高 2.7，沿 7.5 宽锁紧槽滑动。12 × 10 × 2.5 的肩部在板底跨槽。首次装配用台面托住螺母，从上方穿入螺钉。换机时各松一圈，推块贴边再锁紧，无需在板下扶母。不要将螺钉完全旋出。全开时宽 82、长 174，旋钮 Ø12 × 4，锁紧时顶高 8.5，松一圈时 9.2。
- 侧键、后摄及弯头仍须按实际手机逐台量。两份早期 6.7 英寸模板的侧键禁区覆盖上压点，保留为负例。本次验收的四款机型见下表。

## 2　禁区与整机干涉

表中体积为 OCCT 对每款闭合和全开两种姿态的最大值，单位 mm³。侧键取全部按键的最大值。单件结果另见各自 manifest。最后一列为收笔位置下降至玻璃的名义行程，单位 mm。

| 档案 | 槽号 | 机身尺寸 | 屏幕 | 侧键 | 后摄 | USB-C | 散热 | 机身交集 | 触屏行程 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| [iphone_16_pro](../specs/phones/iphone_16_pro.yaml) | 01、07 | 71.5 × 149.6 × 8.25 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.15 |
| [android_budget_67](../specs/phones/android_budget_67.yaml) | 02、08 | 76.5 × 168 × 8.9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 8.50 |
| [android_flagship_63](../specs/phones/android_flagship_63.yaml) | 03、05 | 71.2 × 152.3 × 8.1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 9.30 |
| [legacy_compact_16_9](../specs/phones/legacy_compact_16_9.yaml) | 04、06 | 68 × 138 × 9.5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 7.90 |

宽、长、厚上下界共 8 种组合均检查夹紧与松开。对导轨平移取端点包络，覆盖 X、Y 任意独立开度及五金。共 28 对槽位做实体求交和 5 mm 扩张检查。**最小间隔 7.50**，在 X 全开与相邻 L 座之间由两件实体直接复测。4 款手机轮换至 8 槽的 32 项有效屏越界体积均为零，工作区为 [0,400] × [0,400]。按各档案边距另算得有效屏幕在机控 X 5.38–389.90、Y 9.20–396.62 内。

独立补检将两压块从贴合点至全开的进度分别设为 (0.5,0)、(0,0.5)、(0.25,0.75)、(0.75,0.25)，移动中的螺钉抬升一个螺距。四款共 16 个中间姿态，含机身及两侧按键在内的 104 次区域求交均为 0.0 mm³。

**台面以上最高 9.50**，与最薄手机玻璃顶面 11.9 相差 2.40。限高区交集 0.0 mm³。整机共 845 次布尔检查，最大交集 0.0 mm³，拒绝阈值 10⁻⁶ mm³。550 项贴合检查最大间隙 5.684e-14，最大孔位或安装偏差 0。

## 3　保留上一轮结构并复验

| 项目 | 设计与 B-Rep 验证 |
|---|---|
| 后立柱 | 后横梁、立柱和 `mast_base_gusset` 保持在机控 Y=−80，横臂伸距 280。X 梁到立柱 16.00，滑车 MGN12H 扫掠至立柱 44.00，背板至立柱 54.00。取扫掠和极限位置的最小值 16.00，门槛 12。 |
| 板底加固 | 460 × 460 × 3 FR4，308 个 Ø8 风孔，16 个底座 M4 圆孔、16 条锁紧槽、32 条键槽和 8 个 USB-C 下穿口。两侧 6 点加中梁 4 点。保留 420 长 2020 横梁，机控 Y=204，M5 通孔中心 X=73、179、285、391。3 厚硬隔套传力，实机再测挠度与振动。 |
| 手眼安装 | 手眼板直接贴合托架下表面。光窗 [0, -68, 45.203864]，安装面 [0, -44.4, 45.203864]，高度差 23.6，PCB 与托架间隙 0。坐标均为滑车局部 Y-up。 |

逐项比对上一轮与本次发布的 25 根型材记录和光学坐标，结果一致。立柱底座及手眼支架的 GLB 与上一轮逐字节相同。

收笔后跨机，名义笔尖标高 21.9。触屏下降量为 17.4−T，混装厚度差可达 3.1。实际驱动要能限程或配置经验证的限力顺应笔头。混装时须逐台调节，避免对所有手机施加 10 mm 刚性行程。标称模型未验证软头压缩、螺纹强度、夹力、线缆疲劳、振动、温升和动态标定。

## 4　制造与预算

按 `43e8bea` 的原始制造清单对账，保持 PA12 价格、单件起步价、底板毛坯面积计价和通用五金预算不变。

| 项目 | 上一轮 | 本轮 | 节省 |
|---|---:|---:|---:|
| 8 槽 PA12 三件套 | 225.68 | 192.00 | 33.68 |
| 12 件风扇座 | 177.60 | 96.00 | 81.60 |
| 6 件打印理线卡扣 | 48.00 | 0.00 | 48.00 |
| **全部定制件** | **1,024.70** | **861.42** | **163.28** |
| 外购件与型材 | 1,849.75 | 1,803.55 | 46.20 |
| **整机** | **2,874.45** | **2,664.97** | **209.48** |

风扇座保留 105 孔距与风扇标高，改用双空心柱和 3 × 3 双筋。12 件从 209.00 g 降至 80.93 g，减重 61.28%。每台风扇用两件支座，四颗 M4×45 贯穿风扇与支柱，锁入 2020 横梁的凸台式 T 母。12025 风扇、下横梁和底板的求交均为零。理线改购 6 个注塑 2020 嵌入式卡扣，共 1.80 元，打印订单中已移除。每槽外购估算含两套固定螺钉与螺母共 1 元、两套手轮与 T 母共 4 元、硅胶垫 1 元。八槽从 96 元降到 48 元。

### 制造明细

| 零件与四视图 | 工艺 | 数量 | 外包络 | 单重 | 单价 | 小计 |
|---|---|---:|---|---:|---:|---:|
| [`fit_test_coupon`](../dist/manufacture/fit_test_coupon/inspection.png) | PA12 | 1 | 56 × 48 × 8.65 | 9.274 | 8.00 | 8.00 |
| [`phone_vise_base`](../dist/manufacture/phone_vise_base/inspection.png) | PA12 | 8 | 30 × 134 × 9.5 | 5.035 | 8.00 | 64.00 |
| [`phone_vise_jaw_x`](../dist/manufacture/phone_vise_jaw_x/inspection.png) | PA12 | 8 | 24.5 × 144 × 11.3 | 5.685 | 8.00 | 64.00 |
| [`phone_vise_jaw_y`](../dist/manufacture/phone_vise_jaw_y/inspection.png) | PA12 | 8 | 34 × 19.8 × 11.3 | 3.470 | 8.00 | 64.00 |
| [`deck_plate`](../dist/manufacture/deck_plate/inspection.png) | FR4 | 1 | 460 × 460 × 3 | 1018.625 | 95.22 | 95.22 |
| [`fan_mount`](../dist/manufacture/fan_mount/inspection.png) | PA12 | 12 | 121.5 × 16.5 × 15.8 | 6.744 | 8.00 | 96.00 |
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

16 种、52 件，含一块试片。定制共 1766.17 g、861.42 元。外购件预算含型材和八套虎钳五金 1803.55 元，整机合计 **2664.97 元**，不含手机、运费、工时和损耗。按 [工艺单价](../specs/processes.yaml) 与 [预算占位值](../specs/purchasing.yaml) 计算。支架为 MJF PA12，底板为 FR4。X 和 Y 压块的包络高度均含伸入板内的 1.8 高导键。全部零件通过单实体水密、孔规、指定壁厚测点和床尺寸检查。

## 5　数字孪生与门禁

`schema_version=2.0.0`。CAD 到 Three.js 为 (x,y,z) → (x,z,−y)，GLB 内已变换。按 [契约](../docs/TWIN_CONTRACT.md) 查 `anchor_bindings.slot.clamp_kinematics`，绝对槽内平移为 `offset_mm + coefficients @ [W,H,T]`。底座 [0,0,0]，X 压块 [W−40,0,86]，Y 压块 [−4,0,86−H]，机身中心 [W/2−40,4.5+T/2,86−H/2]。运行时直接覆盖 `position_mm`。全开时 X 为 [42,0,86]，Y 为 [−4,0,−88]，底座不变。滚花件父件、轴向和头部中心见 `hardware_local`。另用发布清单独立回算 8 个预装实例与 27 种边界和中间尺寸组合。每组按 13 片硅胶垫的包络复算，共 455 次，均与机身对应表面贴合且无穿入。

- `ruff check src tests`、`mypy src`、`pytest -v --cov=loom_cog --cov-report=term-missing`、`pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/verify_all.ps1` 均退出 0。81 项通过，覆盖 2681/2725 行（98.39%）。specs 99.79%、primitives 100.00%、cots 100.00%、checks 96.69%、exporters 98.74%。
- 审计回读 15 个 3MF、16 个 STEP、DXF 的 391 个闭环、375 实体的参考装配和全部询价 ZIP。孪生共 15 个 GLB、51 个实例，机架 23、滑车 4、槽位 24。STEP 对 GLB 最大边界差 1.5258789e-06 mm。
- M0 至 M6 基线依次为 `32d8f79`、`4d80fb3`、`07b3d9f`、`b3377c5`、`b526af6`、`d55f478`、`687fec7`。本次沿用[原视频复核](video_analysis.md)的两排四列、下置风扇与滑车相机，按机械需求更新中心距和导向机构。输出目录被 Git 忽略。本次仅在 loom-cog 写入，未改动同级仓库。

下单前按[卡尺复核表](measurement_record.md)逐项核对手机外廓、按键与镜头、弯头线、硅胶压缩、导键与方颈 T 母、旋钮高度、型材槽口、底板、限位、相机背面元件和笔头行程。建议先打试片，试装相邻两槽和执行头后再批量加工。
