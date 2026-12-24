# Loom Cog 数字孪生挂载契约 2.0.0

入口为 `dist/twin/manifest.json`，压缩包为 `dist/twin.zip`。同一份 STEP 母体生成 15 个定制件 GLB。场景清单包含 8 种机架件、4 种滑车件和 3 种槽位件，共 39 个挂载实例。公差试片只进制造包。

## 坐标与父节点

所有数值均为 mm。顶点已将 CAD 的 `(x,y,z)` 变换成 Three.js 的 `(x,z,-y)`，机控平面 `(X,Y)` 对应场景 `(X,0,Y)`。保持 GLB 比例 1，加载后无需再次转轴。实例先绕本地原点应用 `rotation_deg`，再按父节点坐标系设置 `position_mm`。传给 Three.js 时将角度转为弧度。

| anchor | 父节点定位 | 子件 |
|---|---|---|
| frame | 行程左后角的台面点 [0,0,0] | 底板、右端扣中立位、立柱底座、臂架、相机座、电机座、张紧座、开放挂架 |
| carriage | 笔轴与 X 导轨高度的交点，机控位置加 [0,146,0] | 背板、电磁铁座、手眼支架、线束固定座 |
| slot | 80 × 172 最大手机包络在底板上的投影中心 | 每槽一个基座、一个 X 压板和一个 Y 压块 |

`anchor_bindings.slot.stations` 以 `slot_id` 关联实例，含 `model_id`、`verified`、`body_size_mm` 和位姿。机顶向后，对应局部 −Z，USB 端向前。两排中心 Z 为 88、312，每排 X 为 44、148、252、356。槽心在台面上，场景 Y 为 0。第一排底边 Z=174，第二排 Z=398。固定底座版本保留 2.0.0，更新了槽心、夹具几何和运动系数。导入端须一起更换 GLB 与清单，以新清单重建父节点。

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

`hardware_local` 各项的 `parent_part_id` 指向同槽定制件。按父件原点使用 `bbox_center_mm`、`bbox_size_mm` 放置硅胶等外购件。为兼容旧渲染器，M4 内六角螺丝沿用 `knob` 名称，标出 `drive=hex_socket`，另给 `head_center_mm`、`diameter_mm`、`head_depth_mm`、`screw_axis`、`shaft_length_mm`。轴向从头部指向螺杆。两颗螺丝分别随 X、Y 压块移动，螺杆均指向场景 −Y。全松时还应对五金局部位置加上 `fully_open_hardware_delta_mm` 中对应父件及五金名称的向量。两颗螺丝均上升一个螺距 0.7 mm，方颈 T 母始终贴底。外购件精确包络可查 `dist/review/assembly_reference.step`。

## 光学、限位与验证

`optics.hand_carriage_mm` 是镜头前端中心。相机背面中心直接贴在 `optics.hand_cam_mount_face_carriage_mm` 指定的托架下表面，两个点同 X、Z，Y 差为镜筒 22 加 PCB 1.6。轴线上有线束窗口，安装面位置由成品下平面向轴线投影得出。哨兵镜头 `optics.sentry_frame_mm` 取 [200,460,200]。相机对焦、遮挡、畸变和实机笔尖映射仍需标定。

跨槽移动采用收笔姿态，笔尖距台面 21.9。逐台触屏名义下降量为 17.4−T。执行器与笔头必须具备相应限程或压缩顺应能力，混装前逐台试触。

每个 GLB 经 trimesh 回读，`bbox_mm` 与 Y-up 解析包络六个边界的绝对误差上限为 0.00005 mm。测试另核对封闭性、体积、质心方向和全部世界位姿。型材、电源、板卡及电机属外购件。本仓库只交付挂载数据，未改动消费端。

## V1 增量字段

`drivetrain` 记录三套 500 mm MGN12H、两台 17HS4401 的轴心、插座方向和连线 ID，两条带中心面 Y=124/168，以及两只 20T 同步轮、六只 20T 惰轮。外购转向轮按端座总成包络计。更换打印材料后支架、槽心、夹具偏移矩阵和手眼安装面保持原基准。

`wiring` 是 frame 空间 Y-up 参考路径，单位 mm。每条路径有 `id`、有序的 `points_mm`、`section_mm` 和 `length_mm`。线长按折线和两处半圆计算，未加端接和调试余长。圆线用外接方形作检具，扁线按宽厚计。CAD 与路径的点都由同一组参数计算。电机和相机止于控制区接线边界，充电线到母板，随动线到锁线鼻。

| 字段 | 用法 |
|---|---|
| umbilical_flat | 两个折返点随行程半速移动，额定截面 12 × 4，含 0.5 弹片。anchors 存压口、穿扣、外轨与锁线鼻的点序号 |
| charging_cables | 由 slot_id 关联 8 个底端接口。穿线点取实际线心，slot_center_mm 是固定开槽中心，两者横向可不同 |
| motor_cables | 两个后电机分别经 −X 和 +X 插座出线，左侧另预留延长 |
| sentry_cable | 相机侧面到悬臂顶槽、后立柱背槽、下框与挂架 |

取笔轴机控位置 X、Y 和参考位 Xref、Yref（默认 200、200）。对每个点，取同序 `motion_xy_coefficients` 的 kx、ky，点位加 [kx × (X−Xref), 0, ky × (Y−Yref)]。对每组 `folds.tangent_indices` 用两切点为直径端点，按 `outward` 指定的外向单位向量生成半圆，禁止直接以直径作线。其余拐点是过线参考，实际折弯和护套过渡需试装。

`y_rail_harness_clip` 的 frame 实例在参考位，更新时只给该实例初始位置加 [0,0,Y−Yref]，不跟随 X。压口已挂在 carriage，挂架留在 frame。旧版只使用三类锚点，仍能加载整包，扣件保持参考位置。旧版自行生成的控制器仍会显示，新增线束需要读取 wiring 才能显示。停车位 Y=0 通过原始哨兵视锥检查，横梁运行时可能进入画面。
