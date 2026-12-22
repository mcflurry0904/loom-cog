"""Rear mast fishplate, paired cheek braces and a slotted nadir camera stage."""

import build123d as b

from loom_cog import cots
from loom_cog.model import PartArtifact, Wall
from loom_cog.primitives import Point, at, pattern, plate, prism, window
from loom_cog.specs import DEFAULT_PRINT, Specs

from .fixtures import Drill, turn


def datums(cfg: Specs) -> tuple[Point, Point, Point]:
    m = cfg.frame.machine
    z = m.levels_z_mm
    rail = cfg.cots.extrusion_2020
    cx, cy = m.work_area_mm.center
    back = -m.rails_mm.back
    if abs(back - z.sentry_boom_reach_y_mm - cy) > 1e-6:
        raise ValueError("boom misses table centre")
    top = z.sentry_boom_top_z - z.deck_top_z
    return (
        (cx, back, z.upper_gantry_rail_z - z.deck_top_z),
        (cx, back, top - rail.height_mm / 2),
        (cx, cy, top - rail.height_mm - cfg.features.heavy_plate_mm),
    )


def optics(cfg: Specs) -> dict[str, b.Solid]:
    cam = cfg.cots.sentry_camera_4k
    x, y, base = datums(cfg)[2]
    height = base - cam.body_height_mm - cam.lens_protrusion_mm
    return {
        "sentry": at(cots.camera(cam), x, y, height),
        "sentry_fov": at(cots.fov(cam, height), x, y, height),
    }


def boom_stock(cfg: Specs) -> dict[str, b.Solid]:
    """Coordinates relative to the work surface, used by both the kit and the machine."""
    base, corner, stage = datums(cfg)
    x, y, z = base
    c = cfg.cots
    half = c.extrusion_2020.width_mm / 2
    span = cfg.frame.machine.frame_outer_mm.width_x - 4 * half
    length = corner[2] - z - 2 * half
    reach = y - stage[1] + half + 40
    return {
        "rear": at(cots.extrusion_2020(c, span).rotate(b.Axis.Y, 90), x - span / 2, y, z),
        "mast": at(cots.extrusion_2020(c, length), x, y, z + half),
        "boom": at(cots.extrusion_2020(c, reach).rotate(b.Axis.X, 90), x, y + half, corner[2]),
    }


def _foot(cfg: Specs, process: str) -> PartArtifact:
    f = cfg.features
    t = f.heavy_plate_mm
    d = Drill(cfg, process)
    half = cfg.cots.extrusion_2020.width_mm / 2
    shape = prism(
        [(-90, -half), (90, -half), (90, half), (half, 110), (-half, 110), (-90, half)], t
    )
    shape = shape.fillet(2 * f.fillet_mm, shape.edges().filter_by(b.Axis.Z))
    stock = at(turn(shape, "Y"), y=half + t)
    y = half + t / 2
    for side in (-1, 1):
        for x in (35, 72):
            d.add("rear rail", (side * x, y, 0), "Y", "m5", t, travel=f.adjustment_mm)
        hole = prism([(side * 16, 15), (side * 69, 15), (side * 16, 80)], t)
        hole = hole.fillet(3 * f.fillet_mm, hole.edges().filter_by(b.Axis.Z))
        d.bores.append(at(turn(hole, "Y"), y=half + t))
    for z in (32, 86):
        d.add("mast", (0, y, z), "Y", "m5", t, travel=f.adjustment_mm, angle=90)
    c = cfg.cots
    return PartArtifact(
        "mast_base_gusset",
        "哨兵立柱跨梁三角加强板",
        d.finish(stock),
        process,
        "frame",
        (Wall("mast land", (0, y, 60), "Y"), Wall("rail land", (50, y, 0), "Y")),
        tuple(d.holes),
        (
            "4 x M5 rear beam   /   2 x M5 mast",
            f"Slot travel {f.adjustment_mm:g}",
            "Fit to rear faces of both 2020 profiles",
        ),
        {"M5x10 + 2020 M5 T 母": 6},
        {
            "mast": at(cots.extrusion_2020(c, 120), z=half),
            "beam": at(cots.extrusion_2020(c, 200).rotate(b.Axis.Y, 90), x=-100),
        },
    )


def _brace(cfg: Specs, process: str) -> PartArtifact:
    # Origin at mast/boom centreline crossing. Use the same part on either face.
    f = cfg.features
    t = f.heavy_plate_mm
    d = Drill(cfg, process)
    half = cfg.cots.extrusion_2020.width_mm / 2
    shape = prism([(-86, half), (half, half), (half, -86), (-half, -86), (-86, -half)], t)
    shape = shape.fillet(2 * f.fillet_mm, shape.edges().filter_by(b.Axis.Z))
    stock = turn(shape, "X")
    for offset in (26, 64):
        d.add("boom", (t / 2, -offset, 0), "X", "m5", t, travel=f.adjustment_mm)
        d.add("mast", (t / 2, 0, -offset), "X", "m5", t, travel=f.adjustment_mm, angle=90)
    cutout = prism([(-16, -16), (-58, -16), (-16, -58)], t)
    d.bores.append(turn(cutout.fillet(3 * f.fillet_mm, cutout.edges().filter_by(b.Axis.Z)), "X"))
    c = cfg.cots
    return PartArtifact(
        "boom_corner_brace",
        "悬臂 90 度双侧肘板",
        d.finish(stock),
        process,
        "frame",
        (Wall("elbow", (t / 2, 0, 0), "X"),),
        tuple(d.holes),
        (
            "4 x M5   /   38 pitch per leg",
            f"Slot travel {f.adjustment_mm:g}",
            "Use one on each side",
        ),
        {"M5x10 + 2020 M5 T 母": 4},
        {
            "mast": at(cots.extrusion_2020(c, 100), x=-half, z=-100 - half),
            "boom": at(cots.extrusion_2020(c, 120).rotate(b.Axis.X, 90), x=-half, y=half),
        },
    )


def _stage(cfg: Specs, process: str) -> PartArtifact:
    f = cfg.features
    t = f.heavy_plate_mm
    c = cfg.cots
    cam = c.sentry_camera_4k
    d = Drill(cfg, process)
    stock = plate(54, 80, t, 2 * f.fillet_mm)
    for x, y in pattern(cam.mounting_hole_pitch_mm, cam.mounting_hole_pitch_mm):
        d.add("4K UVC", (x, y, t / 2), "Z", cam.mounting_thread, t, travel=f.adjustment_mm)
    for sign in (-1, 1):
        d.add("boom", (0, sign * 30, t / 2), "Z", "m5", t, travel=f.adjustment_mm, angle=90)
    d.bores.append(window(18, 26, t, 2 * f.fillet_mm))
    x, y, z = datums(cfg)[2]
    zones = {k: at(obj, -x, -y, -z) for k, obj in optics(cfg).items()}
    zones["boom"] = at(
        cots.extrusion_2020(c, 90).rotate(b.Axis.X, 90), y=50, z=t + c.extrusion_2020.height_mm / 2
    )
    return PartArtifact(
        "sentry_cam_mount",
        "4K 哨兵正交微调座",
        d.finish(stock),
        process,
        "frame",
        (Wall("camera land", (20, 0, t / 2), "Z"),),
        tuple(d.holes),
        (
            f"UVC {cam.mounting_hole_pitch_mm:g} square   /   M3",
            f"Orthogonal adjust {f.adjustment_mm:g}   /   M5 pitch 60",
            f"Clear half-angle {cam.fov_half_angle_deg:g} deg",
        ),
        {"M5x10 + 2020 M5 T 母": 2, "M3x10 + 绝缘垫（相机壳螺纹孔）": 4},
        zones,
    )


def sentry_boom_kit(cfg: Specs, process: str = DEFAULT_PRINT) -> list[PartArtifact]:
    return [fn(cfg, process) for fn in (_foot, _brace, _stage)]
