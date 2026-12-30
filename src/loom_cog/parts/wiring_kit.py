"""Rear cable turn, under-frame rack and its removable equipment stack."""

import build123d as b

from loom_cog.model import PartArtifact, Wall
from loom_cog.primitives import Point, at, cut, cylinder, join, plate, slot
from loom_cog.specs import Specs

from .fixtures import Drill
from .z_head_carriage import Head

CLIP = "y_rail_harness_clip"
RACK = "open_electronics_mount"


def clip_position(cfg: Specs, process: str, travel: float) -> Point:
    m = cfg.frame.machine
    bridge = cfg.cots.y_bridge
    return (
        m.rails_mm.right - bridge.inboard_mm - bridge.width_mm / 2,
        Head(cfg, process).beam_y + travel,
        m.levels_z_mm.cross_beam_z - m.levels_z_mm.deck_top_z - 36,
    )


def y_rail_harness_clip(cfg: Specs, process: str) -> PartArtifact:
    # Paired holes on the exposed end-adapter cheek. The tip turns down
    # inside the bridge, then passes below the upper rail to the outer side.
    f, c = cfg.features, cfg.cots
    t = f.lug_mm
    wire = c.harness
    d = Drill(cfg, process)
    width = wire.width_mm + 2 * f.tie_length_mm + 2 * t
    # Offset the return strand by a full fold diameter below the exit.
    drop = 2 * wire.fold_radius_mm + 3 * t
    flange = at(plate(t, width, drop + 2 * t), -t / 2, 0, -drop)
    tab = at(plate(5 * t, width, t), -2.5 * t, 0, -drop)
    for sign in (-1, 1):
        d.add("bridge", (-t / 2, sign * c.y_bridge.clip_pitch_mm / 2, 0), "X", "m3", t)
        d.bores.append(
            at(
                slot(f.tie_width_mm, f.tie_length_mm - f.tie_width_mm, t),
                -2.6 * t,
                sign * (wire.width_mm / 2 + 1.4 * t),
                -drop,
            )
        )
    # Ribbon turns through a clearance pass-through, two ties flank its jacket.
    clear = cfg.processes[process].clearance_normal_mm
    throat = at(
        plate(wire.thickness_mm + 2 * clear, wire.width_mm + 2 * clear, t), -2.75 * t, 0, -drop
    )
    d.bores.append(throat)
    return PartArtifact(
        CLIP,
        "右 Y 端座随动束线转角",
        d.finish(join(flange, tab)),
        process,
        "frame",
        (Wall("cheek", (-t / 2, 0, 0), "X"), Wall("lip", (-1.5 * t, 0, -drop + t / 2), "Z")),
        tuple(d.holes),
        (
            "End adapter inner cheek / two M3",
            "Paired tie slots / downward ribbon",
            "Y travel only / fit before loading the rail",
        ),
        {"M3x10 内六角（端座预制侧牙）": 2, "2.5 mm 尼龙扎带": 2},
        {
            "end adapter": at(
                plate(c.y_bridge.width_mm, c.y_bridge.depth_mm, c.y_bridge.height_mm),
                c.y_bridge.width_mm / 2,
                0,
                -16,
            )
        },
    )


def rack_position(cfg: Specs) -> Point:
    m = cfg.frame.machine
    f = cfg.features
    return (
        m.rails_mm.right - f.rack_width_mm / 2 - 30,
        -m.rails_mm.front + f.rack_depth_mm / 2 + 25,
        m.levels_z_mm.lower_rail_center_z
        - m.levels_z_mm.deck_top_z
        - cfg.cots.extrusion_2020.height_mm / 2
        - f.heavy_plate_mm,
    )


def nose(cfg: Specs) -> Point:
    _, y, z = rack_position(cfg)
    return (
        cfg.frame.machine.rails_mm.right + cfg.cots.extrusion_2020.width_mm,
        y - 40,
        z + cfg.features.heavy_plate_mm,
    )


def post_points(cfg: Specs) -> list[tuple[float, float]]:
    f = cfg.features
    return [
        (sx * (f.rack_width_mm - f.rack_web_mm) / 2, sy * (f.rack_depth_mm - f.rack_web_mm) / 2)
        for sx in (-1, 1)
        for sy in (-1, 1)
    ]


def power_centres(cfg: Specs) -> tuple[float, float]:
    f, e = cfg.features, cfg.cots.electronics
    span = f.rack_width_mm - f.rack_web_mm
    if span - e.psu_mm[0] - e.switch_mm[0] < f.rack_terminal_gap_mm:
        raise ValueError("insufficient PSU to switch terminal access")
    return (e.psu_mm[0] - span) / 2, (span - e.switch_mm[0]) / 2


def devices(cfg: Specs) -> dict[str, b.Solid]:
    f, c = cfg.features, cfg.cots
    spec = c.electronics
    t = f.heavy_plate_mm
    psu, switch = power_centres(cfg)
    level = t + spec.standoff_mm
    pcb = f.clamp_floor_mm
    bodies = {
        "psu": at(plate(*spec.psu_mm), psu, 0, t),
        "switch": at(plate(*spec.switch_mm), switch, 0, t),
        "grbl": at(plate(*spec.grbl_mm), -36, 24, level + pcb),
        "gateway": at(plate(*spec.gateway_mm), 36, 24, level + pcb),
        "buck": at(plate(*spec.buck_mm), -36, -28, level + pcb),
        "spark": at(plate(*spec.spark_mm), 36, -28, level + pcb),
        "perfboard": at(plate(f.rack_width_mm, f.rack_depth_mm, pcb), 0, 0, level),
    }
    for i, (x, y) in enumerate(post_points(cfg)):
        bodies[f"rack_post_{i}"] = at(
            cylinder(c.fasteners["m3"].nut_across_flats_mm, spec.standoff_mm), x, y, t
        )
    return bodies


def open_electronics_mount(cfg: Specs, process: str) -> PartArtifact:
    f = cfg.features
    d = Drill(cfg, process)
    w, l, web = f.rack_width_mm, f.rack_depth_mm, f.rack_web_mm
    t, ear = f.heavy_plate_mm, f.rack_ear_mm
    support = f.heavy_plate_mm
    body = plate(w, l, t, f.fillet_mm)
    # A single lattice carries the PSU on straps and the logic deck on four spacers.
    dx = (w - 4 * web) / 3
    dy = (l - 3 * web) / 2
    body = cut(
        body,
        *(
            at(plate(dx, dy, t, 2 * f.fillet_mm), i * (dx + web), j * (dy + web) / 2)
            for i in (-1, 0, 1)
            for j in (-1, 1)
        ),
    )
    for x, y in post_points(cfg):
        d.add("standoff", (x, y, t / 2), "Z", "m3", t)
    psu, _ = power_centres(cfg)
    for x in (psu - w / 4, psu + w / 4):
        for sign in (-1, 1):
            d.bores.append(
                at(
                    slot(f.tie_width_mm, f.tie_length_mm - f.tie_width_mm, t),
                    x,
                    sign * (l - web) / 2,
                )
            )
    for sign in (-1, 1):
        d.bores.append(
            at(
                slot(f.tie_width_mm, f.tie_length_mm - f.tie_width_mm, t),
                (w - web) / 2,
                sign * (cfg.cots.electronics.switch_mm[1] + web) / 2,
            )
        )
    x0, y0, _ = rack_position(cfg)
    front = -cfg.frame.machine.rails_mm.front - y0
    right = cfg.frame.machine.rails_mm.right - x0
    parts = [body]
    for x in (-60, 60):
        length = abs(front) - l / 2 + ear / 2
        parts.append(at(plate(ear, length, support), x, -(l + length) / 2))
        d.add("front T", (x, front, support / 2), "Z", "m5", support, travel=f.adjustment_mm)
    tip = nose(cfg)[0] - x0
    for y in (-40, 40):
        span = (tip + ear / 2 if y < 0 else right + ear / 2) - w / 2
        parts.append(at(plate(span, ear, support), (w + span) / 2, y))
        d.add(
            "right T", (right, y, support / 2), "Z", "m5", support, travel=f.adjustment_mm, angle=90
        )
    # Clamp the jacket to the extended ear with two independent straps.
    nose_span = cfg.cots.harness.width_mm + 2 * web
    parts.append(at(plate(2 * web, nose_span, support, f.fillet_mm), tip, -40))
    for side in (-1, 1):
        for sign in (-1, 1):
            d.bores.append(
                at(
                    slot(f.tie_width_mm, f.tie_length_mm / 2, support),
                    tip + side * web / 2,
                    -40 + sign * (nose_span - web) / 2,
                )
            )
    return PartArtifact(
        RACK,
        "右前开放式双层电控挂架及锁线鼻",
        d.finish(join(*parts)),
        process,
        "frame",
        (
            Wall("lattice", (0, 0, t / 2), "Z"),
            Wall("front lug", (60, front + 7, support / 2), "Z"),
            Wall("strain relief", (tip, -40, support / 2), "Z"),
        ),
        tuple(d.holes),
        (
            f"Open tray {w:g} x {l:g} / 4 x M5 T nuts",
            "4 x M3 posts / upper equipment carrier",
            "Two pairs of tie slots on outboard lug",
        ),
        {
            "M5x10 + 2020 M5 T 母": 4,
            "2.5 mm 尼龙扎带": 5,
            "M3 绝缘隔柱 39 mm 及紧固件": 4,
            f"{w:g}×{l:g}×{f.clamp_floor_mm:g} 绝缘洞洞板（通用五金包）": 1,
        },
        devices(cfg),
    )
