"""One keyed coupon. The three columns are M3/M4/M5, narrow to wide."""

import build123d as b

from loom_cog.model import Hole, PartArtifact, Wall
from loom_cog.primitives import Tools, at, cut, cylinder, join, plate
from loom_cog.specs import DEFAULT_PRINT, Screw, Specs


def fit_test_coupon(cfg: Specs, process: str = DEFAULT_PRINT) -> PartArtifact:
    p = cfg.processes[process]
    if p.category != "3d_print":
        raise ValueError("coupon requires a 3D print process")
    f = cfg.features
    tool = Tools(cfg, p)
    screws: tuple[Screw, ...] = ("m3", "m4", "m5")
    # Preserve the bearing floor even below the deepest nut.
    thickness = (
        cfg.cots.fasteners["m5"].nut_thickness_mm
        + p.clearance_tight_mm
        + max(f.clamp_floor_mm, p.structural_wall_mm)
    )
    px, py = 14, 12
    w, d = 4 * px, 4 * py
    web = p.structural_wall_mm
    blank = plate(w, d, web, f.fillet_mm)
    row = cfg.cots.fasteners["m5"].nut_across_flats_mm + 2 * (p.clearance_tight_mm + web)
    land = at(plate(w, row, thickness - web), y=py / 2, z=web)
    key = tool.key(d - px).rotate(b.Axis.Z, 90)
    stock = join(blank, land, at(key, x=1.65 * px))
    drills = []
    holes = []
    walls = [Wall("base web", (0, -py / 2, web / 2), "Z")]
    for i, size in enumerate(screws):
        x = (i - 1.25) * px
        nominal = cfg.cots.fasteners[size].nominal_diameter_mm
        for j, offset in enumerate(
            (p.clearance_tight_mm, p.hole_diameter_offset_mm, p.clearance_loose_mm)
        ):
            y = (1.5 - j) * py
            drills.append(at(cylinder(nominal + offset, thickness), x, y))
            depth = thickness if j == 1 else web
            # Probe the round land below the hex pocket, not the nut across flats.
            grip = (
                depth - cfg.cots.fasteners[size].nut_thickness_mm - p.clearance_tight_mm
                if j == 1
                else depth
            )
            holes.append(
                Hole(f"{size}-{j}", (x, y, grip / 2), "Z", nominal, grip, nominal + offset)
            )
        y = py / 2
        nut = tool.nut_trap(size)
        floor = thickness - nut.bounding_box().size.Z
        drills.append(at(nut, x, y, floor))
        walls.append(
            Wall(
                f"{size} nut floor", (x + nominal / 2 + 2 * p.clearance_loose_mm, y, floor / 2), "Z"
            )
        )
        drills.append(at(tool.adjust(size, thickness), x, -1.5 * py))
        holes.append(
            Hole(
                f"{size}-slot",
                (x, -1.5 * py, web / 2),
                "Z",
                nominal,
                web,
                tool.diameter(size, slotted=True),
                slotted=True,
            )
        )
    return PartArtifact(
        "tolerance_coupon",
        "首单公差试片",
        cut(stock, *drills),
        process,
        None,
        tuple(walls),
        tuple(holes),
        (
            "Columns  M3 / M4 / M5   |   key on right underside",
            f"Top down  +{p.clearance_tight_mm:g} / +{p.hole_diameter_offset_mm:g} (hex) / +{p.clearance_loose_mm:g} / slots",
            f"Slot travel {f.adjustment_mm:g}   |   key width {key.bounding_box().size.X:.2f}",
        ),
    )
