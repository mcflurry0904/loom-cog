"""GLB assets in Three.js millimetres, with the Z-up transform baked into vertices."""

from pathlib import Path

import numpy as np
import trimesh
from OCP.BRepTools import BRepTools
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

from loom_cog.assemblies.layout import Layout, Mount, guide_height, stations
from loom_cog.checks import Rejected
from loom_cog.model import PartArtifact
from loom_cog.parts.phone_vise import BASE, JAW_X, JAW_Y
from loom_cog.parts.sentry_boom_kit import optics
from loom_cog.parts.z_head_carriage import Head
from loom_cog.primitives import Point
from loom_cog.specs import Specs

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
    color = "#374151" if sheet else "#2B2F36"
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
                along_x = name == "lead_knob"
                entry.update(
                    {
                        "head_center_mm": [bb.min.X + hw.knob_depth_mm / 2, c.Z, -c.Y]
                        if along_x
                        else [c.X, bb.max.Z - hw.knob_depth_mm / 2, -c.Y],
                        "screw_axis": [1, 0, 0] if along_x else [0, -1, 0],
                        "diameter_mm": hw.lock_diameter_mm if key == JAW_Y else hw.knob_diameter_mm,
                        "head_depth_mm": hw.knob_depth_mm,
                        "thread": "M4",
                        "shaft_length_mm": (size.X if along_x else size.Z) - hw.knob_depth_mm,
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
        BASE: rule((0, 0, bottom), w=-0.5),
        JAW_X: rule((0, 0, bottom), w=0.5),
        JAW_Y: rule((0, 0, bottom), h=-1),
        "phone_center": rule((0, cfg.features.pad_lift_mm, bottom), h=-0.5, t=0.5),
        "fully_open": {
            JAW_X: rule((v.open_x_mm, 0, bottom), w=-0.5),
            JAW_Y: rule((0, 0, bottom - v.open_y_mm)),
        },
        "hardware_local": stock,
        "fully_open_hardware_delta_mm": {
            BASE: {
                name: [-cfg.processes[parts[BASE].process].clearance_normal_mm, 0, 0]
                for name in ("lead_knob", "retainer")
            }
            if BASE in parts
            else {},
            JAW_Y: {"knob": [0, hw.thread_pitch_mm, 0]},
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


def export_twin(
    folder: Path, cfg: Specs, parts: dict[str, PartArtifact], process: str, placements: Layout
) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    assets = [
        write_glb(folder / f"{key}.glb", part, cfg, placements[key])
        for key, part in parts.items()
        if part.anchor
    ]
    light = optics(cfg)["sentry"].bounding_box()
    centre = light.center()
    head = Head(cfg, process)
    bracket = parts.get("hand_cam_bracket")
    if bracket is None:
        from loom_cog.parts import catalogue

        bracket = catalogue(cfg, process, "hand_cam_bracket")["hand_cam_bracket"]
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
            },
            "parts": assets,
        },
    )
