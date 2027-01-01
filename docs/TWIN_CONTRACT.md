# Loom Cog 数字孪生挂载契约 2.0.0

整机入口为 `dist/twin/manifest.json`，压缩包为 `dist/twin.zip`。清单的 `schema_version` 保持 `"2.0.0"`。同一组 B-Rep 母体生成 STEP 和 15 个定制件 GLB。场景包含 8 种机架件、4 种滑车件和 3 种槽位件，共 39 个挂载实例。公差试片只进制造包。单件导出只供独立预览，消费端应成套替换整机清单及 GLB。

下列数值采用默认 PETG 批次，外购件与机型仍为标称尺寸，`verified: false`。消费端从当前清单读取坐标和尺寸，避免把示例常量带到其他批次。

## 坐标与父节点

所有长度单位为 mm。顶点已将 CAD 的 `(x,y,z)` 变换成 Three.js 的 `(x,z,-y)`，机控平面 `(X,Y)` 对应场景 `(X,0,Y)`。保持 GLB 比例 1，加载后无需再次转轴。实例先绕本地原点应用 `rotation_deg`，再按父节点坐标系设置 `position_mm`。传给 Three.js 时将角度转为弧度。

| anchor | 父节点定位 | 子件 |
|---|---|---|
| frame | 行程左后角的台面点 [0,0,0] | 底板、右端扣中立位、立柱底座、臂架、相机座、电机座、张紧座、开放挂架 |
| carriage | 笔轴与 X 导轨高度的交点，机控位置加 [0,146,0] | 背板、电磁铁座、手眼支架、线束固定座 |
| slot | 80 × 172 最大手机包络在底板上的投影中心 | 每槽一个基座、一个 X 压板和一个 Y 压块 |

`anchor_bindings.slot.stations` 以 `slot_id` 关联实例，含 `model_id`、`verified`、`body_size_mm` 和位姿。机顶向后，对应局部 −Z，USB 端向前。两排中心 Z 为 88、312，每排 X 为 44、148、252、356。槽心在台面上，场景 Y 为 0。第一排底边 Z=174，第二排 Z=398。8 个 R4 散热窗均为 46.8 × 115.8，窗心相对槽心的台面投影为 [−7,0,18.5]。它们随底板固定，换机时保持原位。

## 单槽运动学

取 `anchor_bindings.slot.clamp_kinematics`。输入 `body_size_mm=[W,H,T]`，闭合范围分别为 66–80、135–172、7.4–10.5。矩阵按行保存，平移为 `offset_mm + coefficients @ body_size_mm`。结果是**完整的槽内局部位置**。静态预览可以直接使用各实例预先计算的 `position_mm`。运行时换机则覆盖该属性，只计算一次。

| 字段 | 闭合的 [X,Y,Z] | 完全松开 |
|---|---|---|
| `phone_vise_base` | [0, 0, 0] | 保持 |
| `phone_vise_jaw_x` | [W−40, 0, 86] | [42, 0, 86] |
| `phone_vise_jaw_y` | [−4, 0, 86−H] | [−4, 0, −88] |
| `phone_center` | [W/2−40, 4.5+T/2, 86−H/2] | 保持至取走 |

```js
function placeSlot(node, phone, parts, rules, size, release = 0) {
  if (size.length !== 3 || size.some((n, i) =>
    !Number.isFinite(n) || n < rules.min_mm[i] || n > rules.max_mm[i])) {
    throw new RangeError("body_size_mm")
  }
  const point = rule => rule.coefficients.map((row, i) =>
    row.reduce((sum, c, j) => sum + c * size[j], rule.offset_mm[i]))
  const mix = Math.max(0, Math.min(1, release))
  for (const id of ["phone_vise_base", "phone_vise_jaw_x", "phone_vise_jaw_y"]) {
    const a = point(rules[id])
    const b = point(rules.fully_open[id] ?? rules[id])
    node.add(parts[id])
    parts[id].position.set(...a.map((v, i) => v + mix * (b[i] - v)))
  }
  node.add(phone)
  phone.position.set(...point(rules.phone_center))
}
```

`node` 为已按 station 定位的独立槽位组，`phone` 的原点在机身几何中心。底座网格自带固定基准的位置，所有尺寸及开度下局部位移均为零。左下硅胶靠面交点的台面投影 `datum_left_bottom_mm` 为 [−40,0,86]。机宽改变，机身中心沿 X 移动半个宽度差。顶块导轨固定在距左侧 36 mm 处。夹持点以硅胶面为零，模型取未压缩值。厚度只改变机身高度和落笔行程。

`hardware_local` 是单槽的外购件模板，按 `parent_part_id` 和 `name` 共同定位。用 `bbox_center_mm`、`bbox_size_mm` 相对父件原点放置硅胶、垫圈等五金。下表中的位置均为相应父件的局部坐标。

| 父件 | 名称 | 默认位置及尺寸 |
|---|---|---|
| `phone_vise_base` | `mount_0_screw`、`mount_1_screw` | 两颗 M4×12 沉头螺钉，轴线 X=−45、Z=82/−10。凸耳高 4.2，PETG 工艺下头部顶面 Y=4.1，螺钉包络中心 Y=−1.9 |
| `phone_vise_base` | `mount_0_washer`、`mount_1_washer` | Ø9 × 0.8 平垫，中心 [−45,−3.4,82]、[−45,−3.4,−10]，位于板底与螺母之间 |
| `phone_vise_jaw_x` | `washer`、`knob` | Ø9 × 0.8 平垫中心 [−4.5,4.3,10]，M4×12 螺钉头中心 [−4.5,6.7,10] |
| `phone_vise_jaw_y` | `washer`、`knob` | Ø9 × 0.8 平垫中心 [0,4.3,−12]，M4×12 螺钉头中心 [0,6.7,−12] |

为兼容旧渲染器，M4 内六角螺钉沿用 `knob` 名称，标出 `drive=hex_socket`，另给 `head_center_mm`、`diameter_mm`、`head_depth_mm`、`screw_axis`、`shaft_length_mm`。轴向从头部指向螺杆，均为场景 −Y。全松时对五金局部位置加上 `fully_open_hardware_delta_mm` 中对应父件及五金名称的向量，缺项按零向量处理。两颗 `knob` 上升一个螺距 0.7，平垫随压块平移，方颈 T 母贴在板底。全机共 16 只底座垫圈和 16 只压块垫圈。外购件的三维包络见 `dist/review/assembly_reference.step`。

## 光学、限位与验证

| `optics` 字段 | 空间 | 默认值 | 物理含义 |
|---|---|---|---|
| `hand_carriage_mm` | carriage | [0,−68,45.203864] | 手眼镜头前端中心，距台面 78 |
| `hand_cam_mount_face_carriage_mm` | carriage | [0,−40.4,45.203864] | 托盘下表面与光轴的交点，距台面 105.6 |
| `hand_cam_standoff_mm` | 长度 | 4 | 新增字段，PCB 背面与托盘之间的绝缘隔柱高度 |
| `sentry_frame_mm` | frame | [200,460,200] | 哨兵镜头前端中心 |

用 `anchor_bindings.carriage.offset_from_state_tick_mm` 加到机控位置，再加上述手眼局部坐标。托盘到镜头的 Y 差为 4 + 1.6 + 22 = 27.6。PCB 背面 Y 等于安装面 Y 减去隔柱高度，标称 −44.4。4 根 Ø5 绝缘隔柱的中心分别位于 [±17,−42.4,45.203864±17]，X、Z 符号独立。外购隔柱已进入装配 STEP，加载端可据此绘制。

手眼支架根部向下翻，和线束压口共用的两颗 M3 在滑车局部 X=±13、Y=−52 处沿 Z 安装。托盘中央有 22 × 32 线窗，安装面取最大朝下平面向光轴投影。按整个支架的包围盒最低点定位会落在翻边。相机对焦、遮挡、畸变和实机笔尖映射仍需标定。

跨槽移动采用收笔姿态，笔尖距台面 21.9。逐台触屏名义下降量为 17.4−T。弹簧笔头的有效顺应行程至少为 10.5−7.4+1.0 = 4.1，当前标称 5，混装前须逐台试触并核对实际压力。

每个 GLB 经 trimesh 回读，`bbox_mm` 与 Y-up 解析包络六个边界的绝对误差上限为 0.00005 mm。测试另核对封闭性、体积、质心方向和全部世界位姿。型材、电源、板卡及电机属外购件。本仓库只交付挂载数据，未改动消费端。

## V1 增量字段

`drivetrain` 记录三套 500 mm MGN12H、两台 17HS4401 的轴心、插座方向和连线 ID，两条带中心面 Y=124/168，以及两只 20T 同步轮、六只 20T 惰轮。外购转向轮按端座总成包络计。两只前惰轮角座的原点为 [−66,109,414] 和 [466,109,414]，左侧绕 Y 旋转 180°。每座由两颗 M3×25 平端紧定螺钉沿槽顶推 M5 轴头。轴的 ±4 张紧调节量沿场景 Z 方向，角座本体保持固定。

开放挂架 `open_electronics_mount_1` 的 frame 原点为 [331,−110,365]，主承托面 178 × 120，板厚 6。锁线鼻上表面中心 [470,−104,405]。右端扣 `y_rail_harness_clip_1` 的参考原点为 [431,110,156]。挂架与右端扣各自的连接点相对原点有偏移，布线应使用清单中的点列。

`wiring` 是 frame 空间 Y-up 参考路径，单位 mm。每条路径有 `id`、有序的 `points_mm`、`section_mm` 和 `length_mm`。线长按折线和两处半圆计算，未加端接和调试余长。圆线用外接方形作检具，扁线按宽厚计。CAD 与路径的点都由同一组参数计算。电机和相机止于控制区接线边界，充电线到母板，随动线到锁线鼻。

| 字段 | 用法 |
|---|---|
| umbilical_flat | 两个折返点随各自轴半速移动，额定截面 12 × 4。`anchors` 存压口、穿扣、外轨与锁线鼻入口的点序号 |
| charging_cables | 由 slot_id 关联 8 个底端接口。穿线点取实际线心，slot_center_mm 是固定开槽中心，两者横向可不同 |
| motor_cables | 两个后电机分别经 −X 和 +X 插座出线，左侧另预留延长 |
| sentry_cable | 相机侧面到悬臂顶槽、后立柱背槽、下框与挂架 |

取笔轴机控位置 X、Y 和参考位 Xref、Yref（默认 200、200）。对每个点，取同序 `motion_xy_coefficients` 的 kx、ky，点位加 [kx × (X−Xref), 0, ky × (Y−Yref)]。对每组 `folds.tangent_indices` 用两切点为直径端点，按 `outward` 指定的外向单位向量生成半圆，禁止直接以直径作线。其余拐点是过线参考，实际折弯和护套过渡需试装。

`wiring.umbilical_flat.strip_point_ranges` 为从 0 开始、包含两端的点索引区间 `[[0,3],[7,10]]`，分别覆盖两段水平直线及其中的 R20 折返。两片锰钢独立，竖直下落、转向和锁线鼻处仅有柔性护套及导线。`strip_mm` 为 0.15，`strip_bend_strain` 为无量纲比值 0.00375（0.375%）。右侧线束中心线 X=478，最后两点为 [478,−102,405]、[462.4,−102,405]，横跨锁线鼻上方。

`y_rail_harness_clip` 的 frame 实例在参考位，更新时只给该实例初始位置加 [0,0,Y−Yref]，不跟随 X。压口已挂在 carriage，挂架留在 frame。停车位 Y=0 通过原始哨兵视锥检查，横梁运行时可能进入画面。

## 消费端迁移核对

`virtual-loom-3d` 消费端（`CogHardware.ts`、`Toolhead.ts` 等）已完成适配，完整 `node scripts/smoke_consumer.cjs` 联调已通过（退出码 0，15 个 GLB 与 39 个实例在两次加载/释放及夹持/行程测试下均正常）。下列坐标与安装基准继续作为双方契约核对标准（均使用 Three.js 顺序）：

1. 在支架局部网格中按投影面积确定最大朝下平面，见本仓 `scripts/smoke_consumer.cjs` 的 `checkTray`。滑车原点高度 146，根部翻边下端高 88，安装面高 105.6。光轴穿过中央避空窗，不能在光轴处直接取首次射线交点。
2. 将板背定位到 `hand_cam_mount_face_carriage_mm − [0,hand_cam_standoff_mm,0]`。PCB 应为 38 × 38 × 1.6，板背高 101.6，镜头前端高 78。两根共用螺钉在局部 X=±13、Y=−52。装入四根隔柱和压块、底座平垫圈。
3. 挂架原点 X 从 340 改为 331。若另绘设备，电源和开关包络中心分别为 [312.5,−89,365] 和 [406,−91.5,365]。锁线鼻上表面中心 X 从 478 改为 470，右外折返段 X 从 486 改为 478。
4. 充电线在母板侧的末点高度均为 −43.5。01–04 末点 X 依次为 345/360/375/390，Z=378。05–08 为 386/372/358/344，Z=404。左电机线末点为 [242,−55,344]。完整线型按同批 `points_mm` 重建。
