"""Two identical isolation bars per fan. Origin on the lower rail's top slot."""

import build123d as b

from loom_cog import cots
from loom_cog.model import Hole, PartArtifact, Wall
from loom_cog.primitives import Tools, at, cut, cylinder, join, plate, window
from loom_cog.specs import DEFAULT_PRINT, Specs


def fan_mount(cfg: Specs, process: str = DEFAULT_PRINT) -> PartArtifact:
    p = cfg.processes[process]
    f = cfg.features
    tool = Tools(cfg, p)
    c = cfg.cots
    fan = c.cooling_fan_120
    pad = c.silicone_pad
    z = cfg.frame.machine.levels_z_mm
    beam = c.extrusion_2020
    height = z.fan_top_z - fan.thickness_mm - z.lower_rail_center_z - beam.height_mm / 2
    top = height - pad.compression_allowance_mm
    width = fan.width_mm - fan.hole_pitch_mm
    depth = beam.width_mm - 2 * p.clearance_loose_mm
    base = f.lug_mm + p.structural_wall_mm
    pitch = fan.hole_pitch_mm / 2
    posts = []
    rings = {}
    bores = []
    holes = []
    walls = [Wall("centre bridge", (0, depth / 2 - f.lug_mm / 2, base / 2), "Z")]
    for sign in (-1, 1):
        x = sign * pitch
        post = at(plate(width, depth, top, f.fillet_mm), x)
        posts.append(post)
        socket = at(cylinder(pad.fan_ring_outer_mm, pad.recess), x, z=top - pad.recess)
        rings[f"ring_{sign}"] = at(
            cots.sleeve(pad.fan_ring_outer_mm, pad.fan_ring_inner_mm, pad.thickness_mm),
            x,
            z=top - pad.recess,
        )
        bores.extend([socket, at(tool.bore("m4", top), x)])
        holes.append(
            Hole(f"fan {sign}", (x, 0, top / 2), "Z", c.fasteners["m4"].nominal_diameter_mm, top)
        )
        bx = sign * (pitch - beam.width_mm)
        bores.append(at(tool.adjust("m5", base), bx))
        holes.append(
            Hole(
                f"rail {sign}", (bx, 0, base / 2), "Z", c.fasteners["m5"].nominal_diameter_mm, base
            )
        )
        walls.append(Wall(f"fan post {sign}", (x, 0.4 * depth, top / 2), "Y"))
    stock = join(plate(fan.width_mm, depth, base, f.fillet_mm), *posts)
    bores.append(window(2 * (pitch - 2 * beam.width_mm), depth - 2 * f.lug_mm, base, f.fillet_mm))
    return PartArtifact(
        "fan_mount",
        "12025 风扇隔振横托",
        cut(stock, *bores),
        process,
        "frame",
        tuple(walls),
        tuple(holes),
        (
            f"2 bars per fan   /   {fan.hole_pitch_mm:g} pitch",
            "2 x M4 through rubber seats   /   2 x M5 adjustable",
            f"Rail to fan {height:g}   /   pad pocket depth {pad.recess:g}",
        ),
        {
            "M4x45 + 2020 M4 T 母": 2,
            "M5x10 + 2020 M5 T 母": 2,
            f"{pad.thickness_mm:g} mm 硅胶环 Ø{pad.fan_ring_outer_mm:g} / Ø{pad.fan_ring_inner_mm:g}": 2,
        },
        {
            "fan": at(cots.fan_120(c), y=pitch, z=height),
            "rail": at(
                cots.extrusion_2020(c, fan.width_mm).rotate(b.Axis.Y, 90),
                -fan.width_mm / 2,
                0,
                -beam.height_mm / 2,
            ),
        },
        rings,
    )
