"""Twin hollow standoffs share the fan's two M4 bolts and the 2020 T nuts."""

import build123d as b

from loom_cog import cots
from loom_cog.model import Hole, PartArtifact, Wall
from loom_cog.primitives import Tools, at, cut, cylinder, join, plate
from loom_cog.specs import DEFAULT_PRINT, Specs


def fan_mount(cfg: Specs, process: str = DEFAULT_PRINT) -> PartArtifact:
    f, c = cfg.features, cfg.cots
    tool = Tools(cfg, cfg.processes[process])
    fan, pad = c.cooling_fan_120, c.silicone_pad
    z = cfg.frame.machine.levels_z_mm
    beam = c.extrusion_2020
    height = z.fan_top_z - fan.thickness_mm - z.lower_rail_center_z - beam.height_mm / 2
    top = height - pad.compression_allowance_mm
    pitch = fan.hole_pitch_mm / 2
    foot = f.fan_foot_mm
    web = f.fan_web_mm
    cap = f.lug_mm
    gap = f.fan_tie_offset_mm
    # The rings sit in the upper flanges. Only the two narrow ties span the fan.
    post = join(
        plate(foot, foot, web, 2 * f.fillet_mm),
        at(cylinder(f.fan_tube_mm, top - web - cap), z=web),
        at(plate(foot, foot, cap, 2 * f.fillet_mm), z=top - cap),
    )
    post = cut(
        post,
        tool.bore("m4", top),
        at(cylinder(pad.fan_ring_outer_mm, pad.recess), z=top - pad.recess),
    )
    bridge = plate(2 * pitch, web, web)
    stock = join(at(post, -pitch), at(post, pitch), at(bridge, y=-gap), at(bridge, y=gap))
    rings = {}
    holes = []
    walls = [Wall("tie", (0, gap, web / 2), "Y"), Wall("tie floor", (0, -gap, web / 2), "Z")]
    for sign in (-1, 1):
        x = sign * pitch
        rings[f"ring_{sign}"] = at(
            cots.sleeve(pad.fan_ring_outer_mm, pad.fan_ring_inner_mm, pad.thickness_mm),
            x,
            z=top - pad.recess,
        )
        holes.append(
            Hole(f"fan {sign}", (x, 0, top / 2), "Z", c.fasteners["m4"].nominal_diameter_mm, top)
        )
        walls.extend(
            [
                Wall(f"tube {sign}", (x, f.fan_tube_mm / 3, top / 2), "Y"),
                Wall(
                    f"ring rim {sign}",
                    (x, (foot + pad.fan_ring_outer_mm) / 4, top - pad.recess / 2),
                    "Y",
                    False,
                ),
            ]
        )
    return PartArtifact(
        "fan_mount",
        "12025 风扇空心双柱隔振座",
        stock,
        process,
        "frame",
        tuple(walls),
        tuple(holes),
        (
            f"2 mounts per fan / {fan.hole_pitch_mm:g} pitch",
            "2 x M4 through fan and hollow posts into rail",
            f"Rail to fan {height:g} / silicone recess {pad.recess:g}",
        ),
        {
            "M4x45 + 2020 M4 凸台式 T 母": 2,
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
