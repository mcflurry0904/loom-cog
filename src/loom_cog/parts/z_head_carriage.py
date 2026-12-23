"""Carriage-local solids. Z=0 crosses the tip axis at the X guide centre."""

from dataclasses import dataclass
from math import radians, tan

import build123d as b

from loom_cog import cots
from loom_cog.model import PartArtifact, Wall
from loom_cog.primitives import at, gusset, join, pattern, plate, slot, window
from loom_cog.specs import DEFAULT_PRINT, Specs

from .fixtures import Drill, round_root, slab


@dataclass(frozen=True)
class Head:
    specs: Specs
    process: str

    @property
    def screen_z(self) -> float:
        z = self.specs.frame.machine.levels_z_mm
        return (
            z.deck_top_z
            - z.cross_beam_z
            + self.specs.features.pad_lift_mm
            + self.specs.vise.min_thickness_mm
        )

    @property
    def coil_z(self) -> float:
        s = self.specs.cots.solenoid_actuator
        return self.screen_z + s.stylus_total_extension_mm + s.stroke_mm + s.body_height_mm / 2

    @property
    def light(self) -> tuple[float, float, float]:
        """Downward camera. Reserve the full cone, including at full stroke."""
        cfg = self.specs
        c = cfg.cots
        m = cfg.frame.machine
        h = (
            m.motion.hand_height_above_deck_mm
            + m.levels_z_mm.deck_top_z
            - m.levels_z_mm.cross_beam_z
        )
        radius = (h - self.screen_z) * tan(radians(c.hand_camera_uvc.fov_half_angle_deg))
        tip = (
            max(c.solenoid_actuator.stylus_tip_diameter_mm, c.solenoid_actuator.plunger_diameter_mm)
            / 2
        )
        return 0, -(radius + tip + cfg.processes[self.process].clearance_loose_mm), h

    def mount_face(self, bracket: b.Solid) -> tuple[float, float, float]:
        # The optical axis passes through the wiring cutout. Use the largest
        # downward planar face, not a point sample in the middle of the void.
        face = max(
            (
                s
                for s in bracket.faces()
                if s.geom_type == b.GeomType.PLANE and s.normal_at().Z < -0.999999
            ),
            key=lambda s: s.area,
        )
        return self.light[0], self.light[1], face.center().Z

    @property
    def face_y(self) -> float:
        return (
            self.specs.cots.solenoid_actuator.body_depth_mm / 2 + self.specs.features.faceplate_mm
        )

    @property
    def beam_y(self) -> float:
        c = self.specs.cots
        r = c.linear_rail_mgn12h
        return (
            self.face_y
            + self.specs.features.faceplate_mm
            + r.carriage_height_mm
            + r.rail_height_mm
            + c.extrusion_2020.height_mm / 2
        )

    def envelopes(self) -> dict[str, b.Solid]:
        c = self.specs.cots
        r = c.linear_rail_mgn12h
        t = self.specs.features.faceplate_mm
        offset = self.face_y + t
        cam = c.hand_camera_uvc
        rail = at(
            plate(120, r.rail_height_mm, r.rail_width_mm),
            y=offset + r.carriage_height_mm + r.rail_height_mm / 2,
            z=-r.rail_width_mm / 2,
        )
        block = at(cots.mgn12h(c).rotate(b.Axis.X, -90), y=offset)
        zones = {
            "coil": at(cots.solenoid(c), z=self.coil_z),
            "stroke": at(cots.plunger_sweep(c), z=self.coil_z),
            "hand": at(cots.camera(cam), *self.light),
            "hand_fov": at(cots.fov(cam, self.light[2] - self.screen_z), *self.light),
            "MGN12H": block,
            "guide": rail,
        }
        clamp = c.gt2_clamp
        for side in (-1, 1):
            zones[f"GT2 {side}"] = slab(
                clamp.width_mm,
                clamp.height_mm,
                clamp.thickness_mm,
                (
                    0,
                    offset + clamp.thickness_mm / 2,
                    side * self.specs.frame.machine.motion.belt_half_pitch_mm,
                ),
                0,
            )
        return zones


def _plate(h: Head, zones: dict[str, b.Solid]) -> PartArtifact:
    cfg = h.specs
    c = cfg.cots
    r = c.linear_rail_mgn12h
    f = cfg.features
    t = f.faceplate_mm
    d = Drill(cfg, h.process)
    y = h.face_y + t / 2
    hi, lo = 42, h.coil_z - 18
    stock = slab(54, hi - lo, t, (0, y, (hi + lo) / 2), 2 * f.fillet_mm)
    for x, z in pattern(r.hole_pitch_x_mm, r.hole_pitch_y_mm):
        d.add("MGN12H", (x, y, z), "Y", r.thread_size, t)
    for x, z in pattern(
        c.gt2_clamp.mounting_pitch_mm, 2 * cfg.frame.machine.motion.belt_half_pitch_mm
    ):
        d.add("GT2 clamp", (x, y, z), "Y", "m3", t)
    for x, z in pattern(34, 20):
        d.add("coil carrier", (x, y, h.coil_z + z), "Y", "m3", t)
    for sign in (-1, 1):
        d.add("camera root", (sign * 12, y, -31), "Y", "m3", t)
        d.add("strain relief", (sign * 10, y, 34), "Y", "m3", t)
    d.bores.extend(
        [
            slab(22, 20, t, (0, y, h.coil_z), f.fillet_mm),
            slab(32, 24, t, (0, y, (h.coil_z - 22) / 2), 2 * f.fillet_mm),
        ]
    )
    return PartArtifact(
        "z_carriage_plate",
        "X 向滑车背板",
        d.finish(stock),
        h.process,
        "carriage",
        (Wall("guide seat", (0, y, 0), "Y"), Wall("web", (21, y, -50), "X")),
        tuple(d.holes),
        (
            f"MGN12H {r.hole_pitch_x_mm:g} x {r.hole_pitch_y_mm:g}   /   M3",
            f"GT2 toothed clamps on {c.gt2_clamp.mounting_pitch_mm:g} pitch",
            "Centre opening for driver access",
        ),
        {"M3x8 内六角（滑块）": 4, "GT2 金属齿形压条": 2, "M3x10 内六角（压条）": 4},
        zones,
    )


def _coil(h: Head, zones: dict[str, b.Solid]) -> PartArtifact:
    cfg = h.specs
    c = cfg.cots.solenoid_actuator
    f = cfg.features
    t = f.faceplate_mm
    y = h.face_y - t / 2
    d = Drill(cfg, h.process)
    stock = slab(46, 34, t, (0, y, h.coil_z), 2 * f.fillet_mm)
    for x, z in pattern(34, 20):
        d.add("backplate", (x, y, h.coil_z + z), "Y", "m3", t)
    for sign in (-1, 1):
        d.add(
            "actuator",
            (sign * c.mounting_hole_pitch_mm / 2, y, h.coil_z),
            "Y",
            c.mounting_thread,
            t,
            travel=f.adjustment_mm,
            angle=90,
        )
    return PartArtifact(
        "solenoid_mount",
        "推拉电磁铁微调座",
        d.finish(stock),
        h.process,
        "carriage",
        (Wall("coil web", (0, y, h.coil_z), "Y"), Wall("bolt land", (0, y, h.coil_z), "X")),
        tuple(d.holes),
        (
            f"2 x vertical M3   /   travel {f.adjustment_mm:g}",
            f"Coil pitch {c.mounting_hole_pitch_mm:g}   /   stroke {c.stroke_mm:g}",
            f"Full extension reaches Z {h.screen_z:.2f} in carriage frame",
        ),
        {"M3x14 + 平垫 + 防松螺母": 4, "M3x8 + 垫圈（电磁铁）": 2},
        zones,
    )


def _hand(h: Head, zones: dict[str, b.Solid]) -> PartArtifact:
    cfg = h.specs
    cam = cfg.cots.hand_camera_uvc
    f = cfg.features
    t = f.lug_mm
    d = Drill(cfg, h.process)
    _, y, z = h.light
    root = h.face_y - t
    base = z + cam.lens_protrusion_mm + cam.pcb_thickness_mm
    front = y - cam.pcb_height_mm / 2 - 2 * t
    length = h.face_y - front
    shelf = at(plate(54, length, t, f.fillet_mm), 0, (front + h.face_y) / 2, base)
    tab = slab(50, -26 - base - t, t, (0, root + t / 2, (base + t - 26) / 2), 0)
    stock = round_root(join(shelf, tab), b.Axis.X, (0, root, base + t), f.fillet_mm)
    for sign in (-1, 1):
        x = sign * 21
        rib = gusset(25, 10, t, f.fillet_mm).rotate(b.Axis.Z, -90)
        # A small overlap into the flange anchors the rounded gusset.
        stock = join(stock, at(rib, x + t / 2, root, base + t))
        d.add("backplate", (sign * 12, root + t / 2, -31), "Y", "m3", t)
    for dx, dy in pattern(cam.mounting_hole_pitch_mm, cam.mounting_hole_pitch_mm):
        d.add(
            "hand UVC",
            (dx, y + dy, base + t / 2),
            "Z",
            cam.mounting_thread,
            t,
            travel=f.adjustment_mm,
        )
    d.bores.append(at(window(24, 32, t, 2 * f.fillet_mm), 0, y, base))
    return PartArtifact(
        "hand_cam_bracket",
        "眼在手上相机加强托架",
        d.finish(stock),
        h.process,
        "carriage",
        (Wall("tray", (0, -12, base + t / 2), "Z"), Wall("upright", (0, root + t / 2, -31), "Y")),
        tuple(d.holes),
        (
            f"UVC pitch {cam.mounting_hole_pitch_mm:g}   /   X travel {f.adjustment_mm:g}",
            f"Optical centre (0, {y:.2f}, {z:.2f})",
            f"Clear half-angle {cam.fov_half_angle_deg:g} deg",
        ),
        {"M3x14 + 平垫 + 防松螺母": 2, "M3x10 + 外侧绝缘垫 + 防松螺母（手眼板直接贴底）": 4},
        zones,
    )


def _anchor(h: Head, zones: dict[str, b.Solid]) -> PartArtifact:
    cfg = h.specs
    f = cfg.features
    t = f.lug_mm
    d = Drill(cfg, h.process)
    y = h.face_y - t / 2
    stock = slab(36, 26, t, (0, y, 41), 2 * f.fillet_mm)
    for sign in (-1, 1):
        d.add("backplate", (sign * 10, y, 34), "Y", "m3", t)
        tool = slot(f.tie_width_mm, f.tie_length_mm - f.tie_width_mm, t, 90).rotate(b.Axis.X, 90)
        d.bores.append(at(tool, sign * 7, h.face_y, 47))
    return PartArtifact(
        "umbilical_anchor",
        "滑车线束应力释放片",
        d.finish(stock),
        h.process,
        "carriage",
        (Wall("tie bridge", (0, y, 47), "Y"),),
        tuple(d.holes),
        (
            "2 x M3   /   20 pitch",
            f"2 x {f.tie_width_mm:g} x {f.tie_length_mm:g} tie slots",
            "Route a service loop above the X rail",
        ),
        {"M3x14 + 平垫 + 防松螺母": 2, "2.5 mm 尼龙扎带": 1},
        zones,
    )


def z_head_carriage(cfg: Specs, process: str = DEFAULT_PRINT) -> list[PartArtifact]:
    h = Head(cfg, process)
    zones = h.envelopes()
    return [builder(h, zones) for builder in (_plate, _coil, _hand, _anchor)]
