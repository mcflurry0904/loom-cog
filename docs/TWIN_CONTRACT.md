# 数字孪生挂载契约（TWIN_CONTRACT）

本文档定义 `loom-cog` 编译产物 `dist/twin/` 与同级仓库 `virtual-loom-3d`（Three.js 3D 舞台）之间的零侵入对接规范。

## 1. 解耦原则

- `virtual-loom-3d` **不依赖** Python `build123d` / OpenCascade，只通过只读目录（例如 `LOOM_COG_TWIN_DIR=../loom-cog/dist/twin`）及只读静态路由 `/api/cog/*` 加载 `manifest.json` 与 `.glb` 文件。
- `loom-cog` 在本仓库内完成全部坐标换算、网格轻量化与材质标注，保证 `virtual-loom-3d` 侧用 Three.js `GLTFLoader` 加载后**零手动旋转、零手动缩放**即可严丝合缝扣在 2020 机架、Z 轴滑车和手机槽位上。

## 2. 坐标系换算规范（强制在导出阶段完成）

- **`loom-cog` 源坐标系（`build123d`）**：右手系 **Z-up**，单位 `mm`（`+X` 向右，`+Y` 向后/屏幕上方，`+Z` 向上）。
- **数字孪生坐标系（Three.js / `virtual-loom-3d`）**：右手系 **Y-up**，单位 `mm`（按 `virtual-loom-3d` 实际场景单位保持一致；在 `manifest.json` 中显式声明 `unit: "mm"` 与 `up_axis: "Y"`）。
- **标准变换矩阵（绕 X 轴旋转 -90°）**：
  - `x_three = x_cog`
  - `y_three = z_cog`
  - `z_three = -y_cog`
- 导出每个 `.glb` 时，必须先将零件几何以该变换转换至 Y-up，并把其局部原点对齐到声明的锚点基准面。

## 3. 三类物理挂载锚点（`anchor`）

| `anchor` 值 | 对应 `virtual-loom-3d` 场景节点 | 局部原点基准 | 典型零件 |
| :--- | :--- | :--- | :--- |
| `frame` | 静态机架根节点（不动） | 整机底脚中心或工作台 `(0, 0, 0)` 基准 | `deck_plate`、`fan_mount`、`mast_base_gusset`、`boom_corner_brace`、`sentry_cam_mount`、`nema17_corner_mount`、`idler_corner_mount`、`control_box_bracket`、`cable_clip_2020` |
| `carriage` | Z 轴滑车移动节点（随 60Hz `state_tick` 移动） | Z 轴压头中心轴与 X 梁安装面交点 | `z_carriage_plate`、`solenoid_mount`、`hand_cam_bracket`、`umbilical_anchor` |
| `slot` | 单个手机槽位局部节点（随槽位位姿与拖歪偏角联动） | 单台手机底面中心 `(0, 0, 0)` | `phone_clamp`（固定基准角块 + 滑移锁紧压块） |

## 4. `dist/twin/manifest.json` Schema

```json
{
  "schema_version": "1.0.0",
  "generated_by": "loom-cog",
  "process": "taobao_mjf_pa12",
  "unit": "mm",
  "up_axis": "Y",
  "parts": [
    {
      "part_id": "phone_clamp_base",
      "display_name": "手机夹具固定基准角块",
      "glb_path": "phone_clamp_base.glb",
      "anchor": "slot",
      "instances": [
        {
          "instance_id": "phone_clamp_base_default",
          "position_mm": [0.0, 0.0, 0.0],
          "rotation_deg": [0.0, 0.0, 0.0]
        }
      ],
      "material_hint": {
        "preset": "matte_pa12_black",
        "base_color_hex": "#2B2F36",
        "roughness": 0.85,
        "metalness": 0.05
      },
      "bbox_mm": {
        "min": [-45.0, -3.0, -88.0],
        "max": [45.0, 12.0, 88.0]
      },
      "triangle_count": 1840
    }
  ]
}
```

## 5. 网格轻量化与白底工程风视觉约束

- 单个 `.glb` 零件三角面数建议控制在 `15,000` 以内（复杂多孔底板可放宽至 `50,000`），确保 8 槽位全挂载时 Three.js 渲染帧率不掉帧。
- 材质配色严格对齐 `virtual-loom-3d` 白底工程风：PA12 尼龙采用哑光炭灰 `#2B2F36`（避免纯死黑丢轮廓），FR4 哑光底板 `#374151`，金属标准件保持哑光银灰 `#9CA3AF`，绝不使用发光材质或高饱和霓虹色。
