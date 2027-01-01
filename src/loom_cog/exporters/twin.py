"""GLB assets in Three.js millimetres, with the Z-up transform baked into vertices."""

from pathlib import Path

import numpy as np
import trimesh
from OCP.BRepTools import BRepTools
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

from loom_cog.assemblies.layout import Layout, Mount, guide_height, stations
from loom_cog.assemblies.wiring import Route, flat, stationary
from loom_cog.checks import Rejected
from loom_cog.model import PartArtifact
from loom_cog.parts.phone_vise import BASE, JAW_X, JAW_Y
from loom_cog.parts.sentry_boom_kit import optics
from loom_cog.parts.wiring_kit import CLIP, RACK
from loom_cog.parts.z_head_carriage import Head
from loom_cog.primitives import Point
from loom_cog.specs import DEFAULT_PRINT, Specs

from .single import write_json

# At the 0.5 m scale one float32 ULP is about 0.000031 mm.
BOUND_TOLERANCE_MM = 0.00005


def y_up(point: Point) -> Point:
    x, y, z = point
    return x, z, -y


def _instance(mount: Mount) -> dict[str, object]:
    record: dict[str, object] = {
        "instance_id": mount.name,
        "position_mm": y_up(mount.offset),
        "rotation_deg": [0, mount.yaw, 0],
    }
    if mount.slot:
        record["slot_id"] = mount.slot
    return record


def write_glb(path: Path, part: PartArtifact, cfg: Specs, mounts: list[Mount]) -> dict[str, object]:
    stock = cfg.processes[part.process]
    sheet = stock.category == "sheet_cut"
    color = "#141518" if sheet else "#222428"
    hint = {
        "preset": stock.color_hint,
        "base_color_hex": color,
        "roughness": 0.85,
        "metalness": 0.05,
    }
    shape = part.solid
    bounds = shape.bounding_box()
    expected = np.array(
        [[bounds.min.X, bounds.min.Z, -bounds.max.Y], [bounds.max.X, bounds.max.Z, -bounds.min.Y]]
    )
    # Discard any finer 3MF triangulation cached by OCCT on this B-Rep.
    BRepTools.Clean_s(shape.wrapped)
    vertices, faces = shape.tessellate(0.07, 0.52 if sheet else 0.27)
    mesh = trimesh.Trimesh([y_up((v.X, v.Y, v.Z)) for v in vertices], faces)
    if not mesh.is_volume or len(mesh.faces) > (50000 if sheet else 15000):
        raise Rejected(f"{part.part_id}: open or oversized twin mesh")
    material = PBRMaterial(  # type: ignore[no-untyped-call]  # trimesh lacks PBR annotations
        name=stock.color_hint,
        baseColorFactor=list(bytes.fromhex(color[1:])) + [255],
        roughnessFactor=0.85,
        metallicFactor=0.05,
    )
    mesh.visual = TextureVisuals(material=material)  # type: ignore[no-untyped-call]
    path.write_bytes(trimesh.exchange.gltf.export_glb(mesh, include_normals=True))  # type: ignore[no-untyped-call]
    check = trimesh.load_mesh(path)
    if (
        not check.is_volume
        or check.body_count != 1
        or len(check.faces) != len(mesh.faces)
        or not np.allclose(check.bounds, expected, rtol=0, atol=BOUND_TOLERANCE_MM)
        or not np.isclose(check.volume, shape.volume, rtol=0.002)
    ):
        raise Rejected(f"{part.part_id}: GLB round trip failed")
    return {
        "part_id": part.part_id,
        "display_name": part.display_name,
        "glb_path": path.name,
        "anchor": part.anchor,
        "instances": [_instance(m) for m in mounts],
        "material_hint": hint,
        "bbox_mm": {"min": expected[0].tolist(), "max": expected[1].tolist()},
        "triangle_count": len(check.faces),
        "max_bound_error_mm": float(np.max(abs(check.bounds - expected))),
    }


def _kinematics(cfg: Specs, parts: dict[str, PartArtifact]) -> dict[str, object]:
    v = cfg.vise
    bottom = -v.bottom
    hw = cfg.cots.vise_hardware

    def rule(bias: Point, w: float = 0, h: float = 0, t: float = 0) -> dict[str, object]:
        return {"offset_mm": bias, "coefficients": [[w, 0, 0], [0, 0, t], [0, h, 0]]}

    stock = []
    for key in (BASE, JAW_X, JAW_Y):
        if key not in parts:
            continue
        for name, body in parts[key].inserts.items():
            bb = body.bounding_box()
            c, size = bb.center(), bb.size
            entry: dict[str, object] = {
                "parent_part_id": key,
                "name": name,
                "bbox_center_mm": [c.X, c.Z, -c.Y],
                "bbox_size_mm": [size.X, size.Z, size.Y],
            }
            if name.endswith("knob"):
                entry.update(
                    {
                        "head_center_mm": [c.X, bb.max.Z - hw.knob_depth_mm / 2, -c.Y],
                        "screw_axis": [0, -1, 0],
                        "diameter_mm": hw.knob_diameter_mm,
                        "head_depth_mm": hw.knob_depth_mm,
                        "thread": "M4",
                        "drive": "hex_socket",
                        "shaft_length_mm": hw.lock_length_mm,
                    }
                )
            stock.append(entry)
    return {
        "input": "body_size_mm",
        "input_order": ["W", "H", "T"],
        "min_mm": [v.min_width_mm, v.min_height_mm, v.min_thickness_mm],
        "max_mm": [v.max_width_mm, v.max_height_mm, v.max_thickness_mm],
        "max_camera_bump_mm": v.bump_limit_mm,
        "formula": "position_mm = offset_mm + coefficients @ body_size_mm",
        "space": "absolute slot-local Three.js Y-up, replace instance position_mm",
        "bottom_mm": [0, 0, bottom],
        "datum_left_bottom_mm": [v.left, 0, bottom],
        BASE: rule((0, 0, 0)),
        JAW_X: rule((v.left, 0, bottom), w=1),
        JAW_Y: rule((v.left + v.top_offset_mm, 0, bottom), h=-1),
        "phone_center": rule((v.left, cfg.features.pad_lift_mm, bottom), w=0.5, h=-0.5, t=0.5),
        "fully_open": {
            JAW_X: rule((v.left + v.open_x_mm, 0, bottom)),
            JAW_Y: rule((v.left + v.top_offset_mm, 0, bottom - v.open_y_mm)),
        },
        "hardware_local": stock,
        "fully_open_hardware_delta_mm": {
            key: {"knob": [0, hw.thread_pitch_mm, 0]} for key in (JAW_X, JAW_Y)
        },
    }


def _slot_binding(cfg: Specs, parts: dict[str, PartArtifact]) -> dict[str, object]:
    roots = stations(cfg)
    seats = []
    for station in cfg.frame.phone_slots.layout:
        phone = cfg.phone_for(station)
        body = phone.body
        seats.append(
            {
                **_instance(roots[station.slot_id]),
                "slot_id": station.slot_id,
                "model_id": phone.model_id,
                "verified": phone.verified,
                "body_size_mm": [body.width_mm, body.height_mm, body.thickness_mm],
            }
        )
    return {
        "origin": "max_phone_footprint_center_on_deck",
        "phone_lift_mm": cfg.features.pad_lift_mm,
        "stations": seats,
        "clamp_kinematics": _kinematics(cfg, parts),
    }


def _route(path: Route) -> dict[str, object]:
    return {
        "id": path.label,
        "points_mm": [y_up(p) for p in path.points],
        "length_mm": path.length,
        "section_mm": [path.width, path.thickness],
    }


def wiring(cfg: Specs, process: str, placements: Layout) -> dict[str, object]:
    x, y = cfg.frame.machine.work_area_mm.center
    feed = flat(cfg, process, x, -y)
    lines = stationary(cfg, placements)
    return {
        "unit": "mm",
        "up_axis": "Y",
        "space": "frame",
        "reference_xy_mm": [x, -y],
        "umbilical_flat": {
            **_route(feed),
            "strip_mm": cfg.cots.harness.strip_mm,
            "strip_point_ranges": feed.strip_spans,
            "strip_bend_strain": cfg.cots.harness.bend_strain,
            "motion_formula": "points_mm[i] + [kx*(X-Xref), 0, ky*(Y-Yref)]",
            "motion_xy_coefficients": feed.motion,
            "folds": [
                {
                    "tangent_indices": [i, i + 1],
                    "radius_mm": r,
                    "outward": [-1, 0, 0] if side < 0 else [0, 0, -1],
                }
                for i, r, side in feed.folds
            ],
            "anchors": {
                "umbilical_anchor": 0,
                "y_rail_harness_clip": 4,
                "right_outer_rail": 7,
                "open_electronics_mount": 11,
            },
            "clip_instance": placements[CLIP][0].name,
            "clip_delta_xyz": "[0,0,Y-Yref]",
            "rack_instance": placements[RACK][0].name,
            "sentry_clear_at_machine_y_mm": 0,
        },
        "charging_cables": [
            {
                **_route(line),
                "slot_id": s.slot_id,
                "port_index": 0,
                "through_deck_index": 2,
                "slot_center_mm": [
                    s.center_x_mm
                    + cfg.vise.left
                    + (cfg.vise.min_width_mm + cfg.vise.max_width_mm) / 4
                    + cfg.phone_for(s).usb_port_keepout.offset_from_center_x_mm,
                    0,
                    s.center_y_mm - cfg.vise.bottom + cfg.features.charge_offset_mm,
                ],
                "aperture_mm": [cfg.features.charge_span_mm, cfg.features.charge_width_mm],
            }
            for line, s in zip(lines[:8], cfg.frame.phone_slots.layout, strict=True)
        ],
        "motor_cables": [
            {**_route(line), "socket_axis": axis}
            for line, axis in zip(lines[8:10], ("-X", "+X"), strict=True)
        ],
        "sentry_cable": _route(lines[-1]),
    }


def drivetrain(cfg: Specs, placements: Layout) -> dict[str, object]:
    h = guide_height(cfg)
    c = cfg.cots
    m = cfg.frame.machine.motion
    return {
        "verified": (
            c.stepper_nema17.verified
            and c.linear_rail_mgn12h.verified
            and c.gt2_drive_pulley.verified
            and c.gt2_idler_pulley.verified
        ),
        "motor": "17HS4401",
        "motors": [
            {
                "mount_id": pose.name,
                "socket_axis": axis,
                "cable_id": f"motor_cable_{i}",
                "shaft_mm": y_up(
                    (
                        pose.offset[0] + (2 * i - 1) * m.motor_spindle_x_mm,
                        pose.offset[1],
                        pose.offset[2],
                    )
                ),
            }
            for i, (pose, axis) in enumerate(
                zip(placements["nema17_corner_mount"], ("-X", "+X"), strict=True)
            )
        ],
        "guides": {
            "model": "MGN12H",
            "count": 3,
            "length_mm": c.linear_rail_mgn12h.guide_length_mm,
        },
        "belt": {
            "model": "2GT-6mm",
            "stock_length_mm": 4000,
            "planes_y_mm": [h - m.belt_half_pitch_mm, h + m.belt_half_pitch_mm],
        },
        "pulleys": {"teeth": 20, "count": 2, "bore_mm": c.gt2_drive_pulley.bore_diameter_mm},
        "idlers": {
            "teeth": 20,
            "count": 6,
            "bore_mm": c.gt2_idler_pulley.bore_diameter_mm,
            "front": 4,
            "bridge": 2,
        },
    }


def export_twin(
    folder: Path, cfg: Specs, parts: dict[str, PartArtifact], process: str, placements: Layout
) -> None:
    anchored = [(key, part) for key, part in parts.items() if part.anchor]
    if not anchored:
        raise Rejected("所选零件无数字孪生锚点，无法导出 twin")
    folder.mkdir(parents=True, exist_ok=True)
    assets = [
        write_glb(folder / f"{key}.glb", part, cfg, placements[key])
        for key, part in anchored
    ]
    light = optics(cfg)["sentry"].bounding_box()
    centre = light.center()
    print_process = (
        DEFAULT_PRINT
        if cfg.processes[process].category == "sheet_cut"
        and DEFAULT_PRINT in cfg.processes
        and cfg.processes[DEFAULT_PRINT].category == "3d_print"
        else next(
            (k for k, spec in cfg.processes.items() if spec.category == "3d_print"),
            DEFAULT_PRINT,
        )
        if cfg.processes[process].category == "sheet_cut"
        else process
    )
    head = Head(cfg, print_process)
    bracket = parts.get("hand_cam_bracket")
    if bracket is None:
        from loom_cog.parts import catalogue

        bracket = catalogue(cfg, print_process, "hand_cam_bracket")["hand_cam_bracket"]
    mount_face = head.mount_face(bracket.solid)
    write_json(
        folder / "manifest.json",
        {
            "schema_version": "2.0.0",
            "generated_by": "loom-cog",
            "process": process,
            "unit": "mm",
            "up_axis": "Y",
            "cad_to_three": [[1, 0, 0], [0, 0, 1], [0, -1, 0]],
            "anchor_bindings": {
                "frame": {"origin": "deck_top", "position_mm": [0, 0, 0]},
                "carriage": {
                    "origin": "stylus_at_X_guide",
                    "offset_from_state_tick_mm": [0, guide_height(cfg), 0],
                },
                "slot": _slot_binding(cfg, parts),
            },
            "optics": {
                "sentry_frame_mm": [centre.X, light.min.Z, -centre.Y],
                "hand_carriage_mm": y_up(head.light),
                "hand_cam_mount_face_carriage_mm": y_up(mount_face),
                "hand_cam_standoff_mm": cfg.cots.hand_camera_uvc.standoff_mm,
            },
            "parts": assets,
            "drivetrain": drivetrain(cfg, placements),
            "wiring": wiring(cfg, process, placements),
        },
    )
