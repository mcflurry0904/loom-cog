"""Carriage-local solids. Z=0 crosses the tip axis at the X guide centre."""

from dataclasses import dataclass
from math import radians, sqrt, tan

import build123d as b

from loom_cog import cots
from loom_cog.model import PartArtifact, Wall
from loom_cog.primitives import at, cylinder, gusset, join, pattern, plate, slot, window
from loom_cog.specs import DEFAULT_PRINT, Specs

from .fixtures import Drill, round_root, slab

TRAY_WIDTH = 54.0
ROOT_PITCH = 26.0
ROOT_Z = -52.0  # Below the PCB, clear for a driver from the front and socket from the rear.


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

    def actuator_access(self) -> dict[str, b.Solid]:
        """Continuous sweep of the screw head, washer and bit across the full vertical slot."""
        cfg = self.specs
        coil, hw = cfg.cots.solenoid_actuator, cfg.cots.head_hardware
        bolt = cfg.cots.fasteners[coil.mounting_thread]
        diameter = max(hw.washer_outer_mm, hw.driver_outer_mm, bolt.head_diameter_mm)
        diameter += 2 * cfg.processes[self.process].clearance_normal_mm
        gauge = slot(diameter, cfg.features.adjustment_mm, self.beam_y, 90).rotate(b.Axis.X, -90)
        return {
            f"actuator access {i}": at(
                gauge, sign * coil.mounting_hole_pitch_mm / 2, self.face_y, self.coil_z
            )
            for i, sign in enumerate((-1, 1))
        }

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
    # Face the flanges forwards. The rear surface stays flat for the two belts,
    # slide and wiring anchor, and can go straight onto the print bed.
    inside = TRAY_WIDTH / 2 + cfg.processes[h.process].clearance_loose_mm
    stock = slab(2 * (inside + t), hi - lo, t, (0, y, (hi + lo) / 2), 2 * f.fillet_mm)
    rib_top = r.carriage_width_mm / 2
    rib_bottom = lo + 2 * f.fillet_mm
    rib = plate(t, f.carriage_rib_height_mm, rib_top - rib_bottom)
    rib_y = h.face_y - f.carriage_rib_height_mm / 2
    walls = [Wall("guide seat", (0, y, 0), "Y"), Wall("web", (21, y, -50), "X")]
    for sign in (-1, 1):
        rib_x = sign * (inside + t / 2)
        stock = join(stock, at(rib, rib_x, rib_y, rib_bottom))
        walls.extend(
            [
                Wall(f"longitudinal rib {sign}", (rib_x, rib_y, h.coil_z), "X"),
                Wall(f"root web {sign}", (sign * 9, y, ROOT_Z), "X"),
            ]
        )
    for x, z in pattern(r.hole_pitch_x_mm, r.hole_pitch_y_mm):
        d.add("MGN12H", (x, y, z), "Y", r.thread_size, t)
    for x, z in pattern(
        c.gt2_clamp.mounting_pitch_mm, 2 * cfg.frame.machine.motion.belt_half_pitch_mm
    ):
        d.add("GT2 clamp", (x, y, z), "Y", "m3", t)
    for x, z in pattern(34, 20):
        d.add("coil carrier", (x, y, h.coil_z + z), "Y", "m3", t)
    for sign in (-1, 1):
        d.add("camera root", (sign * ROOT_PITCH / 2, y, ROOT_Z), "Y", "m3", t)

    d.bores.extend(
        [
            slab(22, 20, t, (0, y, h.coil_z), f.fillet_mm),
            slab(15, 24, t, (0, y, ROOT_Z), 2 * f.fillet_mm),
        ]
    )
    return PartArtifact(
        "z_carriage_plate",
        "X 向滑车背板",
        d.finish(stock),
        h.process,
        "carriage",
        tuple(walls),
        tuple(d.holes),
        (
            f"MGN12H {r.hole_pitch_x_mm:g} x {r.hole_pitch_y_mm:g}   /   M3",
            f"GT2 toothed clamps on {c.gt2_clamp.mounting_pitch_mm:g} pitch",
            f"Twin {t:g} x {f.carriage_rib_height_mm:g} ribs / rear face on bed",
            f"Camera & anchor pitch {ROOT_PITCH:g} at Z {ROOT_Z:g}",
        ),
        {"M3x8 内六角（滑块）": 4, "GT2 金属齿形压条": 2, "M3x10 内六角（压条）": 4},
        {**zones, **h.actuator_access()},
    )


def _washer(cfg: Specs) -> b.Solid:
    hw = cfg.cots.head_hardware
    return cots.sleeve(
        hw.washer_outer_mm, cfg.cots.fasteners["m3"].clearance_hole_mm, hw.washer_thickness_mm
    ).rotate(b.Axis.X, -90)


def _coil(h: Head, zones: dict[str, b.Solid]) -> PartArtifact:
    cfg = h.specs
    c = cfg.cots.solenoid_actuator
    f = cfg.features
    t = f.faceplate_mm
    y = h.face_y - t / 2
    d = Drill(cfg, h.process)
    stock = slab(46, 34, t, (0, y, h.coil_z), 2 * f.fillet_mm)
    hw = cfg.cots.head_hardware
    bolt = cfg.cots.fasteners[c.mounting_thread]
    # Model the exposed shank up to the tapped coil face, plus the full socket head.
    screw = join(
        at(
            cylinder(bolt.nominal_diameter_mm, t + hw.washer_thickness_mm),
            z=-t - hw.washer_thickness_mm,
        ),
        cylinder(bolt.head_diameter_mm, bolt.head_height_mm),
    ).rotate(b.Axis.X, -90)
    inserts = {}
    for x, z in pattern(34, 20):
        d.add("backplate", (x, y, h.coil_z + z), "Y", "m3", t)
    for i, sign in enumerate((-1, 1)):
        x = sign * c.mounting_hole_pitch_mm / 2
        inserts[f"washer_{i}"] = at(_washer(cfg), x, h.face_y, h.coil_z)
        inserts[f"screw_{i}"] = at(screw, x, h.face_y + hw.washer_thickness_mm, h.coil_z)
        d.add(
            "actuator",
            (x, y, h.coil_z),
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
        {"M3x14 + 平垫 + 防松螺母": 4, f"M3x8 + Ø{hw.washer_outer_mm:g} 平垫（电磁铁）": 2},
        zones,
        inserts,
    )


def _hand(h: Head, zones: dict[str, b.Solid]) -> PartArtifact:
    cfg = h.specs
    cam = cfg.cots.hand_camera_uvc
    f = cfg.features
    t = f.lug_mm
    d = Drill(cfg, h.process)
    _, y, z = h.light
    root = h.face_y - t
    pcb = z + cam.lens_protrusion_mm + cam.pcb_thickness_mm
    base = pcb + cam.standoff_mm
    front = y - cam.pcb_height_mm / 2 - 2 * t
    length = h.face_y - front
    shelf = at(plate(TRAY_WIDTH, length, t, f.fillet_mm), 0, (front + h.face_y) / 2, base)
    bottom = ROOT_Z - f.heavy_plate_mm
    tab = slab(50, base - bottom, t, (0, root + t / 2, (base + bottom) / 2), 0)
    stock = round_root(join(shelf, tab), b.Axis.X, (0, root, base), f.fillet_mm)
    for sign in (-1, 1):
        x = sign * 21
        rib = gusset(25, base - bottom, t, f.fillet_mm).rotate(b.Axis.Z, -90)
        stock = join(stock, at(rib.rotate(b.Axis.Y, 180), x - t / 2, root, base))
        d.add("backplate", (sign * ROOT_PITCH / 2, root + t / 2, ROOT_Z), "Y", "m3", t)
    spacer = cots.sleeve(
        cam.spacer_outer_mm,
        cfg.cots.fasteners[cam.mounting_thread].clearance_hole_mm,
        cam.standoff_mm,
    )
    inserts = {}
    for i, (dx, dy) in enumerate(pattern(cam.mounting_hole_pitch_mm, cam.mounting_hole_pitch_mm)):
        inserts[f"spacer_{i}"] = at(spacer, dx, y + dy, pcb)
        d.add(
            "hand UVC",
            (dx, y + dy, base + t / 2),
            "Z",
            cam.mounting_thread,
            t,
            travel=f.adjustment_mm,
        )
    # Preserve the diagonal webs between the round-cornered cutout and all four slots.
    opening = at(window(22, 32, t, 2 * f.fillet_mm), 0, y, base)
    if (
        min(opening.distance_to(tool) for tool in d.bores)
        < cfg.processes[h.process].structural_wall_mm
    ):
        raise ValueError("hand camera cable cutout too close to mounting slots")
    d.bores.append(opening)
    return PartArtifact(
        "hand_cam_bracket",
        "眼在手上相机加强托架",
        d.finish(stock),
        h.process,
        "carriage",
        (
            Wall("tray", (0, -12, base + t / 2), "Z"),
            Wall("upright", (0, root + t / 2, ROOT_Z), "Y"),
        ),
        tuple(d.holes),
        (
            f"UVC pitch {cam.mounting_hole_pitch_mm:g}   /   X travel {f.adjustment_mm:g}",
            f"Optical centre (0, {y:.2f}, {z:.2f})",
            f"4 x insulating standoff / height {cam.standoff_mm:g}",
            f"Clear half-angle {cam.fov_half_angle_deg:g} deg",
        ),
        {
            "M3x16 + 绝缘垫两片 + 防松螺母（手眼板）": 4,
            f"M3 绝缘隔柱 Ø{cam.spacer_outer_mm:g} × {cam.standoff_mm:g} mm": 4,
        },
        zones,
        inserts,
    )


def cable_exit(h: Head) -> tuple[float, float, float]:
    # Keep the ribbon below the lower belt, independently of the shared root bolts.
    return (0, h.beam_y, -36)


def _anchor(h: Head, zones: dict[str, b.Solid]) -> PartArtifact:
    cfg = h.specs
    f, wire = cfg.features, cfg.cots.harness
    t = f.lug_mm
    d = Drill(cfg, h.process)
    face = h.face_y + f.faceplate_mm
    _, y, z = cable_exit(h)
    gap = cfg.processes[h.process].clearance_normal_mm
    width = wire.width_mm + 2 * gap
    height = wire.thickness_mm + 2 * gap
    length = f.loom_clamp_length_mm
    low = z - height / 2 - t
    end = y + width / 2 + t
    top = z + height / 2 + t
    bottom = ROOT_Z - f.heavy_plate_mm
    tab = slab(38, top - bottom, t, (0, face + t / 2, (top + bottom) / 2), 0)
    foot = at(plate(length, end - face, t), 0, (face + end) / 2, low)
    sleeve = at(plate(length, width + 2 * t, height + 2 * t), 0, y, low)
    d.bores.append(at(plate(length, width, height), 0, y, z - height / 2))
    bolt, hw = cfg.cots.fasteners["m3"], cfg.cots.head_hardware
    screw = join(
        cylinder(bolt.nominal_diameter_mm, hw.root_bolt_length_mm),
        at(cylinder(bolt.head_diameter_mm, bolt.head_height_mm), z=-bolt.head_height_mm),
    ).rotate(b.Axis.X, -90)
    nut = cots.sleeve(
        2 * bolt.nut_across_flats_mm / sqrt(3), bolt.nominal_diameter_mm, bolt.nut_thickness_mm
    ).rotate(b.Axis.X, -90)
    inserts = {}
    for i, sign in enumerate((-1, 1)):
        x = sign * ROOT_PITCH / 2
        d.add("backplate", (x, face + t / 2, ROOT_Z), "Y", "m3", t)
        inserts[f"screw_{i}"] = at(screw, x, h.face_y - t, ROOT_Z)
        inserts[f"washer_{i}"] = at(_washer(cfg), x, face + t, ROOT_Z)
        inserts[f"nut_{i}"] = at(nut, x, face + t + hw.washer_thickness_mm, ROOT_Z)
    # Two transverse tie passages through the cheek walls straddle the ribbon.
    for sign in (-1, 1):
        d.bores.append(
            at(plate(f.tie_width_mm, t, height), 0, y + sign * (width + t) / 2, z - height / 2)
        )
    return PartArtifact(
        "umbilical_anchor",
        "滑车贴背水平扁线压口",
        d.finish(join(tab, foot, sleeve)),
        h.process,
        "carriage",
        (
            Wall("rear flange", (0, face + t / 2, ROOT_Z), "Y"),
            Wall("roof", (length / 4, y, z + height / 2 + t / 2), "Z"),
        ),
        tuple(d.holes),
        (
            "Rear face / shared camera M3 pair",
            f"Horizontal passage {width:g} x {height:g}",
            "Bind silicone jacket through side slots below lower belt",
        ),
        {
            "2.5 mm 尼龙扎带": 1,
            f"M3x{hw.root_bolt_length_mm:g} + Ø{hw.washer_outer_mm:g} 平垫 + 六角螺母（压口与相机共用）": 2,
        },
        {
            **zones,
            "flat": at(
                plate(length, wire.width_mm, wire.thickness_mm), 0, y, z - wire.thickness_mm / 2
            ),
        },
        inserts,
    )


def z_head_carriage(cfg: Specs, process: str = DEFAULT_PRINT) -> list[PartArtifact]:
    h = Head(cfg, process)
    zones = h.envelopes()
    return [builder(h, zones) for builder in (_plate, _coil, _hand, _anchor)]
