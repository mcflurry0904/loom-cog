# Loom Cog 数字孪生挂载契约 2.0.0

入口为 `dist/twin/manifest.json`，压缩包为 `dist/twin.zip`。同一份 STEP 母体生成 16 个定制件 GLB。场景清单包含 9 种机架件、4 种滑车件和 3 种槽位件，共 57 个挂载实例。公差试片只进制造包。

## 坐标与父节点

所有数值均为 mm。顶点已将 CAD 的 `(x,y,z)` 变换成 Three.js 的 `(x,z,-y)`，机控平面 `(X,Y)` 对应场景 `(X,0,Y)`。保持 GLB 比例 1，加载后无需再次转轴。实例先绕本地原点应用 `rotation_deg`，再按父节点坐标系设置 `position_mm`。传给 Three.js 时将角度转为弧度。

| anchor | 父节点定位 | 子件 |
|---|---|---|
| frame | 行程左后角的台面点 [0,0,0] | 底板、风扇支架、立柱底座、臂架、相机座、电机座、张紧座、电控支架、线夹 |
| carriage | 笔轴与 X 导轨高度的交点，机控位置加 [0,146,0] | 背板、电磁铁座、手眼支架、线束固定座 |
| slot | 80 × 172 最大手机包络在底板上的投影中心 | 每槽一个基座、一个 X 压板和一个 Y 压块 |

`anchor_bindings.slot.stations` 以 `slot_id` 关联实例，含 `model_id`、`verified`、`body_size_mm` 和位姿。机顶向后，对应局部 −Z，USB 端向前。两排中心 Z 为 86、314，每排 X 为 41、147、253、359。槽心在台面上，场景 Y 为 0。第一排底边 Z=172，第二排 Z=400。此版改变了 v1 的槽心、间距与抬高基准。导入端应以本清单重建父节点。

## 单槽运动学

取 `anchor_bindings.slot.clamp_kinematics`。输入 `body_size_mm=[W,H,T]`，闭合范围分别为 66–80、135–172、7.4–10.5。矩阵按行保存，平移为 `offset_mm + coefficients @ body_size_mm`。结果是**完整的槽内局部位置**。静态预览可以直接使用各实例预先计算的 `position_mm`。运行时换机则覆盖该属性，只计算一次。

| 字段 | 闭合的 [X,Y,Z] | 完全松开 |
|---|---|---|
| `phone_vise_base` | [−W/2, 0, 86] | 保持 |
| `phone_vise_jaw_x` | [W/2, 0, 86] | [81.5−W/2, 0, 86] |
| `phone_vise_jaw_y` | [0, 0, 86−H] | [0, 0, −88] |
| `phone_center` | [0, 4.5+T/2, 86−H/2] | 保持至取走 |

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

`node` 为已按 station 定位的独立槽位组，`phone` 的原点在机身几何中心。缩小机宽时，现实中须手调底座横移量后锁紧，夹紧时左靠山固定。机身中心始终与槽心同 X，尺寸变化只沿底边往机顶延伸。夹持点以硅胶面为零，模型取未压缩值。厚度只改变机身高度和落笔行程。

`hardware_local` 各项的 `parent_part_id` 指向同槽定制件。按父件原点使用 `bbox_center_mm`、`bbox_size_mm` 放置硅胶等外购件。滚花件另给 `head_center_mm`、`diameter_mm`、`head_depth_mm`、`screw_axis`、`shaft_length_mm`。轴向从头部指向螺杆。X 手轮留在基座，埋母随 X 压板，顶部手轮随 Y 压块。全松时还应对五金局部位置加上 `fully_open_hardware_delta_mm` 中对应父件及五金名称的向量。X 丝杆与挡圈退至轴向止点，Y 手轮上升一个螺距。外购件精确包络可查 `dist/review/assembly_reference.step`。

## 光学、限位与验证

`optics.hand_carriage_mm` 是镜头前端中心。相机背面中心直接贴在 `optics.hand_cam_mount_face_carriage_mm` 指定的托架下表面，两个点同 X、Z，Y 差为镜筒 22 加 PCB 1.6。轴线上有线束窗口，安装面位置由成品下平面向轴线投影得出。哨兵镜头 `optics.sentry_frame_mm` 取 [200,460,200]。相机对焦、遮挡、畸变和实机笔尖映射仍需标定。

跨槽移动采用收笔姿态，笔尖距台面 21.9。逐台触屏名义下降量为 17.4−T。执行器与笔头必须具备相应限程或压缩顺应能力，混装前逐台试触。

每个 GLB 经 trimesh 回读，`bbox_mm` 与 Y-up 解析包络六个边界的绝对误差上限为 0.00005 mm。测试另核对封闭性、体积、质心方向和全部世界位姿。板下风扇、型材及电机属外购件。本仓库只交付挂载数据，未改动消费端。
