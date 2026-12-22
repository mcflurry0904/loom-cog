# Loom Cog · 八槽工作站验收记录

2026-12-23 · Windows x64 · Python 3.12.14 · 标称输入 · 单位 mm、g、人民币元

**建议首单只加工一块 [PA12 公差试片](../dist/orders/00_coupon.zip)，预算 8.00 元。** M0 至 M6 的程序测试、标称几何校验和文件回读均通过。整机定制 50 件，含试片约 926.24 元，计入标准件后约 2671.70 元。批量开工前还需按实物复核并试装相邻两槽和单个执行头。未询价或下单，尚未做实机试验和上游在线联调。

- [总采购表](../dist/manufacture/MASTER_BOM.md) · [装配与型材放样手册](../dist/manufacture/ASSEMBLY_GUIDE.md) · [首件测量记录表](measurement_record.md)
- [整机总览](../dist/review/assembly.png) · [中位装配 STEP](../dist/review/assembly_reference.step) · [装配校验明细](../dist/manufacture/assembly.json)
- [打印询价包](../dist/orders/01_print.zip) · [板材询价包](../dist/orders/02_sheet.zip) · [孪生包](../dist/twin.zip) · [挂载清单](../dist/twin/manifest.json)

本地交付目录由 [一键复验脚本](../scripts/verify_all.ps1) 生成，按仓库要求忽略。新克隆请先按 [README](../README.md) 安装环境。

## 1　提交记录与静态门禁

初始目录无 Git 元数据，仅在本目录建立 main。每阶段在静态检查、严格类型检查与对应测试通过后记录取舍并提交，见 [进度](../.agent/PROGRESS.md) 和 [决策](../.agent/DECISIONS.md)。

| 里程碑 | 提交 | pytest | 交付 |
|---|---|---:|---|
| M0 | `32d8f79` | 17 | 环境、严格配置、视频抽帧、八槽基准 |
| M1 | `4d80fb3` | 23 | 参数化特征与标准件包络 |
| M2 | `07b3d9f` | 27 | 物理门禁、试片、四视图 |
| M3 | `b3377c5` | 32 | 双件夹具、底板、隔振横托 |
| M4 | `b526af6` | 47 | 滑车、哨兵、驱动和电控支架 |
| M5 | `d55f478` | 53 | 整机校验、工厂与孪生双路编译 |
| M6 | 本报告首次提交 | 63 | 离线复验、装配补检、询价归档与交付审计 |

M6 的提交号可用 `git log --diff-filter=A -1 --format=%h -- reports/final_summary.md` 读取。

`ruff check src tests` 与 `mypy src` 退出码均为 0。mypy 使用 strict 模式。环境以 build123d 0.9.1、cadquery-ocp 7.8.1.1.post1 为基线，经验证的组合见 [Windows 依赖快照](../requirements-win-py312.txt)。build123d 0.11.1 在本机系统字体探测时失败，采用兼容组合，未改系统字体。

## 2　测试与覆盖率

`pytest -v --cov=loom_cog --cov-report=term-missing` 通过 63 项。全包语句行覆盖 2379/2415，即 98.51%。按模块分别汇总，均达到 85% 要求。

| 核心模块 | 命中行 / 总行 | 行覆盖率 |
|---|---:|---:|
| specs | 397 / 397 | 100.00% |
| primitives | 72 / 72 | 100.00% |
| cots | 111 / 111 | 100.00% |
| checks | 117 / 121 | 96.69% |
| exporters | 426 / 432 | 98.61% |

同时执行 `loom-cog validate-specs`、`loom-cog coupon --process taobao_mjf_pa12`、`loom-cog build --all --process taobao_mjf_pa12 --export-twin` 及实际发布目录审计，退出码均为 0。故意注入的碰撞、过薄壁、盲孔、孔位偏差、短轴、缺件、错误装配偏移和错误 GLB 均被拦截。另在临时副本中删去一段 DXF 圆弧、将 3MF 单位改为厘米，发布审计分别拒绝了两份错误文件。

另用独立目录测试 76 × 162 × 8.6 mm 机型，把试片防转键宽从 5.80 调到 5.72。复验脚本返回 0，回读 STEP 量得 5.72，孪生清单同步切换对应机型，原始交付目录保持默认值。这是参数传递测试，未将样例数据标成实测。

## 3　影像拆解、实体与装配

[五帧分析及上游依据](video_analysis.md) 记录 3840 × 2064、30 fps、65.4 s 原片在第 2、15、25、52、62 秒的取景。画面用于识别相对位置。机架及槽位以只读上游 `67670d3` 的机控配置、八槽预设和场景实现交叉核对。外购孔位、公差、镜头与按键数据仍为标称输入。

| 影像或装配风险 | 设计改动与核验 |
|---|---|
| 手机悬置、两排间隙仅 20 | 左后基准与右前滑移夹轨各 8 件。背面托高 4，1 mm 垫嵌入 0.8 深的槽。核对屏幕、按键、镜头、弯头、风道。选前伸 14、向背面下出线的 USB-C 弯头，预留总路径 32 |
| 宽手机松夹时安装耳撞邻槽 | 76 mm 宽备用机型在滑块全开时会碰到相邻夹具，按列距及行程重新定位安装耳。两机型共用 M4 孔位，测试覆盖锁紧与松开。72 mm 机型采用 MJF 时，邻槽保守余量至少 2.75。76 mm 备用模板的 MJF 与 SLA 余量分别为 0.750 和 0.475 |
| 板件翘曲与风扇振动 | 460 × 460 × 3 黑色 FR4 单独板切，六点支承。326 个 Ø8 风孔，32 处 M4 槽、6 处 M5 槽和 8 个下线口。从视频和上游代码能确认三台风扇，制造版按规格装两排共六台 12025，105 孔距、12 根横托与 24 个隔振环 |
| 压头和相机相互遮挡 | MGN12H 背板、微调座、相机托架与线束释放片分开锁紧。笔尖回位高 22.2 mm，下行 10 mm 后接触标高 12.2 mm 的玻璃面。手眼光窗高 78、向前 45.02，避开 32° 半角视锥。笔尖在保护锥外，必须重新标定手眼偏移 |
| 单杆悬臂易摆、箱底过低 | 立柱跨梁三角加强，双侧肘板，横臂中心高 524，正交调节座保持哨兵光窗高 460。按水平半角 42°、16∶9 检查八机四角。箱体双梁锁定，四只标称 16 高脚座支承，箱底离桌 10.00 |
| 传动层错位与极限位碰撞 | 端部角座加 6 mm 隔套，左右同步轮和前惰轮的两层带中心相差 44。张紧槽检查两个极限，X、Y 导轨端部余量分别为 17.30、6.30，背板到端座至少 6.80，活动梁至后立柱名义净空仅 2.00 |

- 16 种定制件各为一个有效实体，外壳闭合，体积为正。校验 41 个指定壁厚截面和 124 个孔槽轴线及通孔量规，最大轴线误差 1.07e-13 mm，限值 0.05。打印件最长外形尺寸为 180 mm，小于 250 mm 打印床上限。Lib3MF 严格读取 15 个打印文件，无警告。DXF 含 326 圆、112 圆弧、112 直线，共 373 个闭环，独立积分净面积 192,232.817 mm²，与 STEP 厚度和体积相符。
- 74 个单件禁区检查与 392 项具名装配求交的最大体积均为 0.0 mm³，阈值 1 × 10⁻⁶ mm³。349 处设计接触点的最大间隙为 5.68e-14 mm。非接触候选先做包围盒排除，剩余以 OCCT 实体求交。滑车相对横梁检查 X 运动，整组相对机架检查 400 × 400 连续扫掠。
- [参考 STEP](../dist/review/assembly_reference.step) 含 272 个实体，在机控 (200, 200) 收笔位回读核对数量、有效性和体积。含简化的外购件和禁区，省略了皮带、线束和大部分紧固件，仅供装配参考。

## 4　制造清单与预算

[制造清单 JSON](../dist/manufacture/manifest.json) 记录完整精度体积、计价和校验。16 种定制件共 50 件，含 1 件一次性试片。各目录内都有 STEP、四视图和单件清单。15 种打印件另有 3MF，底板另有 DXF。询价包只放该批所需的一份几何文件和数量说明。下表按每件列克重与单价，截面为指定测点的最小读数，交集为本件禁区最大值。试片无装机禁区。

| 零件与四视图 | 询价文件 | 工艺 | 数量 | 单重 g | 单价 元 | 小计 元 | 截面 mm | 交集 mm³ | DFM |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| [首单公差试片](../dist/manufacture/fit_test_coupon/inspection.png) | [fit_test_coupon.step](../dist/manufacture/fit_test_coupon/fit_test_coupon.step) | MJF PA12 | 1 | 9.27 | 8.00 | 8.00 | 2.50 | — | 通过 |
| [手机固定 L 型基准角块](../dist/manufacture/phone_clamp_base/inspection.png) | [phone_clamp_base.step](../dist/manufacture/phone_clamp_base/phone_clamp_base.step) | MJF PA12 | 8 | 4.80 | 8.00 | 64.00 | 3.00 | 0.0 | 通过 |
| [手机滑移锁紧压块](../dist/manufacture/phone_clamp_slider/inspection.png) | [phone_clamp_slider.step](../dist/manufacture/phone_clamp_slider/phone_clamp_slider.step) | MJF PA12 | 8 | 7.26 | 8.00 | 64.00 | 3.00 | 0.0 | 通过 |
| [八槽通风定位底板](../dist/manufacture/deck_plate/inspection.png) | [deck_plate.dxf](../dist/manufacture/deck_plate/deck_plate.dxf) | FR4 板切 | 1 | 1066.89 | 95.22 | 95.22 | 3.00 | 0.0 | 通过 |
| [12025 风扇隔振横托](../dist/manufacture/fan_mount/inspection.png) | [fan_mount.step](../dist/manufacture/fan_mount/fan_mount.step) | MJF PA12 | 12 | 17.42 | 14.80 | 177.60 | 6.50 | 0.0 | 通过 |
| [X 向滑车背板](../dist/manufacture/z_carriage_plate/inspection.png) | [z_carriage_plate.step](../dist/manufacture/z_carriage_plate/z_carriage_plate.step) | MJF PA12 | 1 | 25.76 | 21.90 | 21.90 | 4.00 | 0.0 | 通过 |
| [推拉电磁铁微调座](../dist/manufacture/solenoid_mount/inspection.png) | [solenoid_mount.step](../dist/manufacture/solenoid_mount/solenoid_mount.step) | MJF PA12 | 1 | 5.95 | 8.00 | 8.00 | 4.00 | 0.0 | 通过 |
| [眼在手上相机加强托架](../dist/manufacture/hand_cam_bracket/inspection.png) | [hand_cam_bracket.step](../dist/manufacture/hand_cam_bracket/hand_cam_bracket.step) | MJF PA12 | 1 | 17.83 | 15.15 | 15.15 | 4.00 | 0.0 | 通过 |
| [滑车线束应力释放片](../dist/manufacture/umbilical_anchor/inspection.png) | [umbilical_anchor.step](../dist/manufacture/umbilical_anchor/umbilical_anchor.step) | MJF PA12 | 1 | 3.49 | 8.00 | 8.00 | 4.00 | 0.0 | 通过 |
| [哨兵立柱跨梁三角加强板](../dist/manufacture/mast_base_gusset/inspection.png) | [mast_base_gusset.step](../dist/manufacture/mast_base_gusset/mast_base_gusset.step) | MJF PA12 | 1 | 60.52 | 51.44 | 51.44 | 6.00 | 0.0 | 通过 |
| [悬臂 90 度双侧肘板](../dist/manufacture/boom_corner_brace/inspection.png) | [boom_corner_brace.step](../dist/manufacture/boom_corner_brace/boom_corner_brace.step) | MJF PA12 | 2 | 32.16 | 27.33 | 54.66 | 6.00 | 0.0 | 通过 |
| [4K 哨兵正交微调座](../dist/manufacture/sentry_cam_mount/inspection.png) | [sentry_cam_mount.step](../dist/manufacture/sentry_cam_mount/sentry_cam_mount.step) | MJF PA12 | 1 | 22.15 | 18.83 | 18.83 | 6.00 | 0.0 | 通过 |
| [42 步进电机双层定位角座](../dist/manufacture/nema17_corner_mount/inspection.png) | [nema17_corner_mount.step](../dist/manufacture/nema17_corner_mount/nema17_corner_mount.step) | MJF PA12 | 2 | 69.96 | 59.46 | 118.92 | 6.00 | 0.0 | 通过 |
| [GT2 双层惰轮张紧角座](../dist/manufacture/idler_corner_mount/inspection.png) | [idler_corner_mount.step](../dist/manufacture/idler_corner_mount/idler_corner_mount.step) | MJF PA12 | 2 | 67.98 | 57.78 | 115.56 | 6.00 | 0.0 | 通过 |
| [电控箱双梁侧挂板](../dist/manufacture/control_box_bracket/inspection.png) | [control_box_bracket.step](../dist/manufacture/control_box_bracket/control_box_bracket.step) | MJF PA12 | 2 | 33.51 | 28.48 | 56.96 | 4.65 | 0.0 | 通过 |
| [2020 防转穿带理线扣](../dist/manufacture/cable_clip_2020/inspection.png) | [cable_clip_2020.step](../dist/manufacture/cable_clip_2020/cable_clip_2020.step) | MJF PA12 | 6 | 4.44 | 8.00 | 48.00 | 4.00 | 0.0 | 通过 |

**定制净重 1951.23 g，预估 926.24 元。** 包含试片 8.00 元、48 件装机打印件 823.02 元和底板 95.22 元。打印按每件 0.85 元/g 与 8 元起步价取大，底板按 46 × 46 cm 毛坯面积和每平方厘米 0.045 元估算。总重按未取整克重汇总。板材优先询专业 FR4 数控板切，向加工方确认材料、刀径、孔槽与边缘处理。

外购预算 **1745.46 元**，含 24 根共 10.154 m 的 2020 型材、紧固件、脚座、滑轨、传动、执行器、相机、风扇、电控与线材。分项见 [采购表](../dist/manufacture/MASTER_BOM.md) 和 [预算假设](../specs/purchasing.yaml)。含试片的整机预算 **2671.70 元**，不含八台手机、运费、工时、返工与加工附加费。费用仅为配置演算，实际以报价和试片计费规则为准。

## 5　数字孪生挂载包

15 个 GLB 共 65,116 个三角面，复用为 49 个实例、合计 116,404 个三角面。试片不装机。底板 39,492 面，其他单件最多 3,700 面，均符合建议上限。

| 锚点 | GLB | 实例 | 定位 |
|---|---:|---:|---|
| frame | 9 | 29 | 台面左后工作原点，静态支架及底板 |
| carriage | 4 | 4 | 笔轴与导轨高度交点，机控平面位置加 [0, 146, 0] |
| slot | 2 | 16 | 按 phone_01 至 phone_08 挂到背面中心，手机垫高 4 后相对中心下移 4.1 |

- 机控点 (x, y) 转 CAD (x, −y, 0)，CAD (X, Y, Z) 烘焙成 Three.js (X, Z, −Y)，Y-up、毫米。两排 X 都是 56、146、236、326，场景 Z 分别为 100、280。详见 [挂载约定](../docs/TWIN_CONTRACT.md)。
- 用 trimesh 回读全部文件并核对非空、封闭、面数、边界、体积和质心。按父节点与局部位姿重建 49 件，逐一比对装配坐标。STEP 与 GLB 的最大单边界绝对差为 3.05175782e-06 mm，在 float32 容差 0.00005 mm 内。加载时不必再次转轴或缩放。以上差值来自浮点存储精度。
- 设计中的手眼光窗相对滑车为 [0, -68, 45.0164]，哨兵光窗为 [200, 460, 200]。消费端需同步垫高量、横臂和相机位置，隐藏相应的理想几何。未安装上游路由或修改默认预设。

## 6　仓库边界与复验

- [一键复验](../scripts/verify_all.ps1) 退出码 0，使用项目 .venv、Agg 后端及本地依赖，完整构建与审计无需显示器、网络、Blender 或 API 密钥。运行记录在 `workspace/coverage.json` 和 `workspace/release-audit.json`。抽帧复查单独使用本机 ffmpeg。
- 七个同级仓库 virtual-loom-3d、loom-gateway、loom-motion、loom-eval、weaver、loom-workspace、magic-cloth 的 Git 工作区均无改动。检查本库索引和历史，未跟踪大视频、.venv、dist、workspace 或 artifacts。

## 下单前卡尺复核清单

尺寸单位 mm。下列数值是本次模型的输入。请记录型号、批次、测量人和日期。先改对应 YAML，再把实测项目的来源改成测量记录，确认后设 verified 为 true 并解除 verify_before_order 标记。

- [ ] **试片与五金**。按列试 M3、M4、M5。按行记录紧配孔、补偿孔与六角槽、宽松孔、腰孔。核对真实头径、头高、螺母对边与厚度，验证垫圈和扳手操作空间，再更新 processes.yaml。
- [ ] **型材与板材**。量 2020 槽口、深度、槽唇、T 母可用啮合深度和实际外宽。核对下料直角度、梁距、台面板厚与平面度。四只脚座标称受载高 16，核对端面接口、平稳性及电控箱底部离桌间隙。确认垫片压缩后仍有净空，按叠厚重新选螺钉长度。
- [ ] **八台手机逐台量**。默认 matrix_67，外廓 72 × 160 × 8.2，圆角 R8。核对屏幕四边、各键起止与凸出、保护膜和壳。背摄距左/上 4/4，占地 34 × 40，凸出 3.2。检查四托点受力和背部风道。
- [ ] **弯头**。USB-C 中心横偏 0，插头 14 × 8，向前伸出 14，总路径 32。带线实插，核对向背面转折方向和下穿包络。
- [ ] **运动**。MGN12H 孔距 20 × 20，核对滑块与导轨装好后的总高、偏心和有效行程。端座包络 32 × 45 × 42，内移 3。核对端座承台、转向轮高度、GT2 压条孔距和皮带路径。电机孔距 31，止口 Ø22，复核轴径、轴长、带轮、惰轮孔和隔套。
- [ ] **带轮叠高**。同步轮 Ø18 × 16，内孔 5，带中心距轮底 7。惰轮 Ø18 × 8.5，孔径 5。核对 M5 × 70 轴光杆段、锁母有效啮合、下垫 1、底隔套 3.75、层间隔套 35.5、顶垫 1。检查 Ø7 隔套只抵住轴承内圈，手转无卡滞，两层带中心距 44。
- [ ] **执行器**。20 × 16 × 30，背孔横距 12，核对孔向、孔深、杆径、断电伸长 26、有效行程 10、软头直径及受压变形。
- [ ] **相机**。手眼板 38 × 38 × 1.6，哨兵壳 41 × 41 × 24。孔距 34/34，核对安装螺纹、镜筒外径与伸出、背面元件、插线空间。另用标定板实拍有效视场、畸变、焦距与工作距离，确认哨兵水平半角 42° 和 16∶9 裁切。
- [ ] **散热与电控**。风扇厚 25，四孔距 105、孔径 4.5。确认胶垫硬度与实际厚度。箱体 150 × 95 × 110，孔距 120 × 80，从箱内复核螺钉、接口、开关、通风和线束出线空间。

仍待确认的配置项（含未选模板）为 taobao_mjf_pa12, taobao_sla_tough_8200, taobao_laser_fr4, taobao_laser_alu_5052, frame_foot, y_bridge, extrusion_2020, linear_rail_mgn12h, stepper_nema17, gt2_idler_pulley, gt2_drive_pulley, gt2_clamp, solenoid_actuator, hand_camera_uvc, sentry_camera_4k, cooling_fan_120, silicone_pad, control_box, m3, m4, m5, phones/matrix_67.yaml, phones/phone_standard_67.yaml。

## 放行条件

1. 先用 [记录表](measurement_record.md) 复核试片与实物。所有外购及机型模板均保留未实测标志。可按 [README](../README.md) 在独立批次目录回填，`--specs` 选择规格、`--output` 隔离输出。重新构建并复核目录、工艺及数量。
2. 先做相邻两槽松夹和 USB-C 穿线、单头手推与回位、镜头覆盖、驱动端座接口和带路验证。移动横梁会进入全景画面，可能需要停车补拍。
3. 壁厚门禁覆盖指定截面。实物还要检查全部紧固件的牙深、扳手通道、端座刚度、皮带张紧、线束动态、满载挠度、温升、振动、限位、急停和重复定位。未完成这些验证前不建议批量复制。
