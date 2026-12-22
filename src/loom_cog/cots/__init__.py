"""Purchased-part envelopes. No item here is exported as a custom part."""

from math import radians, tan

import build123d as b

from loom_cog.primitives import at, cut, cylinder, join, pattern, plate
from loom_cog.specs import Camera, Cots, Hand, PhoneSpec, Sentry


def extrusion_2020(c: Cots, length: float) -> b.Solid:
    """Prismatic envelope, axis Z. Slot mouths are conservative rectangular cuts."""
    p = c.extrusion_2020
    w, d = p.width_mm, p.height_mm
    stock = plate(w, d, length)
    sx = plate(p.slot_depth_mm, p.slot_width_mm, length)
    sy = plate(p.slot_width_mm, p.slot_depth_mm, length)
    return cut(
        stock,
        cylinder(p.center_bore_diameter_mm, length),
        *(at(sx, x=sign * (w - p.slot_depth_mm) / 2) for sign in (-1, 1)),
        *(at(sy, y=sign * (d - p.slot_depth_mm) / 2) for sign in (-1, 1)),
    )


def phone_body(p: PhoneSpec) -> b.Solid:
    s = p.body
    return plate(s.width_mm, s.height_mm, s.thickness_mm, s.corner_radius_mm)


def phone_keepouts(p: PhoneSpec, lift: float) -> dict[str, b.Solid]:
    """Origin at back centre. USB envelope follows a moulded downward elbow."""
    w, h, t = p.body.width_mm, p.body.height_mm, p.body.thickness_mm
    a = p.screen_keepout
    screen = at(
        plate(
            w - a.margin_left_mm - a.margin_right_mm,
            h - a.margin_top_mm - a.margin_bottom_mm,
            a.clearance_above_glass_mm,
        ),
        (a.margin_left_mm - a.margin_right_mm) / 2,
        (a.margin_bottom_mm - a.margin_top_mm) / 2,
        t,
    )
    bump = p.camera_bump_keepout
    camera = at(
        plate(bump.width_mm, bump.height_mm, bump.protrusion_mm),
        -w / 2 + bump.from_left_mm + bump.width_mm / 2,
        h / 2 - bump.from_top_mm - bump.height_mm / 2,
        -bump.protrusion_mm,
    )
    u = p.usb_port_keepout
    x = u.offset_from_center_x_mm
    reach = u.elbow_reach_mm
    thick = u.plug_thickness_mm
    drop = u.plug_and_bend_length_mm - reach
    plug = at(plate(u.plug_width_mm, reach, thick), x, -(h + reach) / 2, (t - thick) / 2)
    leg = at(
        plate(u.plug_width_mm, thick, drop), x, -h / 2 - reach + thick / 2, (t - thick) / 2 - drop
    )
    v = p.thermal_vent_zone
    air = at(plate(w - 2 * v.margin_x_mm, h - 2 * v.margin_y_mm, lift), z=-lift)
    zones = {"screen": screen, "camera_bump": camera, "usb_c": join(plug, leg), "air": air}
    for i, button in enumerate(p.side_buttons_keepout):
        margin = button.extra_clearance_mm
        depth = button.protrusion_mm + margin
        sign = 1 if button.side == "right" else -1
        zones[f"button_{i}"] = at(
            plate(depth, button.length_mm + 2 * margin, t),
            sign * (w + depth) / 2,
            -h / 2 + button.from_bottom_mm + button.length_mm / 2,
        )
    return zones


def solenoid(c: Cots) -> b.Solid:
    """Coil centred at origin. Moving portion is kept separate."""
    s = c.solenoid_actuator
    return at(plate(s.body_width_mm, s.body_depth_mm, s.body_height_mm), z=-s.body_height_mm / 2)


def plunger_sweep(c: Cots) -> b.Solid:
    s = c.solenoid_actuator
    travel = s.stylus_total_extension_mm + s.stroke_mm
    return at(
        cylinder(max(s.plunger_diameter_mm, s.stylus_tip_diameter_mm), travel),
        z=-s.body_height_mm / 2 - travel,
    )


def camera(cam: Hand | Sentry) -> b.Solid:
    """Lens surface at z=0, looking down, rear face at positive Z."""
    if isinstance(cam, Hand):
        body = plate(cam.pcb_width_mm, cam.pcb_height_mm, cam.pcb_thickness_mm)
    else:
        body = plate(cam.body_width_mm, cam.body_depth_mm, cam.body_height_mm)
    return join(
        cylinder(cam.lens_diameter_mm, cam.lens_protrusion_mm), at(body, z=cam.lens_protrusion_mm)
    )


def fov(cam: Camera, distance: float) -> b.Solid:
    if distance <= 0:
        raise ValueError("FOV distance must be positive")
    radius = distance * tan(radians(cam.fov_half_angle_deg))
    return at(b.Solid.make_cone(radius, 0, distance), z=-distance)


def sentry_field(cam: Sentry, distance: float) -> b.Solid:
    """Rectilinear 16:9 sensor with the specified horizontal half field of view."""
    width = 2 * distance * tan(radians(cam.fov_half_angle_deg))
    image = b.Face.make_rect(width, width / cam.sensor_aspect, b.Plane((0, 0, -distance)))
    return b.Solid.make_loft([image.outer_wire(), b.Vertex(0, 0, 0)], ruled=True)


def fan_120(c: Cots) -> b.Solid:
    fan = c.cooling_fan_120
    stock = plate(fan.width_mm, fan.depth_mm, fan.thickness_mm)
    hole = cylinder(fan.hole_diameter_mm, fan.thickness_mm)
    return cut(stock, *(at(hole, x, y) for x, y in pattern(fan.hole_pitch_mm, fan.hole_pitch_mm)))


def mgn12h(c: Cots) -> b.Solid:
    r = c.linear_rail_mgn12h
    return plate(r.carriage_length_mm, r.carriage_width_mm, r.carriage_height_mm)


def nema17(c: Cots) -> b.Solid:
    """Flange at z=0 with pilot and shaft on +Z."""
    m = c.stepper_nema17
    body = at(plate(m.body_width_mm, m.body_width_mm, m.body_length_mm), z=-m.body_length_mm)
    return join(
        body,
        cylinder(m.pilot_boss_diameter_mm, m.pilot_boss_height_mm),
        cylinder(m.shaft_diameter_mm, m.shaft_length_mm),
    )


def idler(c: Cots) -> b.Solid:
    p = c.gt2_idler_pulley
    return cut(
        cylinder(p.outer_flange_diameter_mm, p.total_height_mm),
        cylinder(p.bore_diameter_mm, p.total_height_mm),
    )


def control_box(c: Cots) -> b.Solid:
    """Width along Y. Inner mounting face at X=0."""
    s = c.control_box
    return at(plate(s.depth_mm, s.width_mm, s.height_mm), x=s.depth_mm / 2, z=-s.height_mm / 2)
