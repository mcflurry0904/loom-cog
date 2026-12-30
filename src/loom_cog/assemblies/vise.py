"""Physical checks for the whole vise including purchased hardware."""

from itertools import combinations
from typing import TYPE_CHECKING

import build123d as b

from loom_cog import cots
from loom_cog.checks import Probes, Rejected, aligned, common_volume, require_solid
from loom_cog.model import PartArtifact
from loom_cog.parts import GROUPS
from loom_cog.parts.deck_plate import slot_xy
from loom_cog.parts.phone_vise import BASE, JAW_X, JAW_Y, offsets
from loom_cog.primitives import at, cut, plate
from loom_cog.specs import PhoneSpec, Specs

from .layout import stations

if TYPE_CHECKING:
    from . import AssemblyReport


def installed(
    cfg: Specs, parts: dict[str, PartArtifact], phone: PhoneSpec, opened: bool = False
) -> dict[str, b.Solid]:
    poses = offsets(cfg, phone, opened=opened)
    shapes = {
        f"{name}/{key}": at(obj, *poses[name])
        for name in GROUPS["phone_vise"]
        for key, obj in {"part": parts[name].solid, **parts[name].inserts}.items()
    }
    if opened:
        for member in (JAW_X, JAW_Y):
            key = f"{member}/knob"
            shapes[key] = at(shapes[key], z=cfg.cots.vise_hardware.thread_pitch_mm)
    return shapes


def verify_phone(
    cfg: Specs,
    parts: dict[str, PartArtifact],
    phone: PhoneSpec,
    report: "AssemblyReport",
    opened: bool = False,
) -> None:
    from . import pairs

    lift = cfg.features.pad_lift_mm
    pose = offsets(cfg, phone)["phone"]
    shapes = installed(cfg, parts, phone, opened)
    body = at(cots.phone_body(phone), *pose)
    prefix = f"{phone.model_id} {'open' if opened else 'closed'}"
    for key, solid in shapes.items():
        require_solid(solid)
        if "/pad_" in key and not opened:
            report.seat(solid, body, f"{prefix} / {key}")
    pairs({f"{prefix} / {name}": s for name, s in shapes.items()}, report)
    vise = b.Compound(list(shapes.values()))
    zones = cots.phone_keepouts(phone, lift)
    for name, zone in zones.items():
        report.test(vise, at(zone, *pose), f"{prefix} / {name}")
    report.test(vise, body, f"{prefix} / body")
    for jaw in (JAW_X, JAW_Y):
        knob = shapes[f"{jaw}/knob"]
        nut = shapes[f"{jaw}/nut"]
        report.seat(knob, nut, f"{prefix} {jaw} thread")
        screw_box, metal = knob.bounding_box(), nut.bounding_box()
        overlap = metal.max.Z - max(metal.min.Z, screw_box.min.Z)
        net = overlap - cfg.cots.vise_hardware.thread_loss_mm
        if net < cfg.cots.fasteners["m4"].nominal_diameter_mm - 1e-6:
            raise Rejected("insufficient M4 thread engagement")
        report.travel_mm[f"{prefix} {jaw} effective thread"] = net
        if screw_box.max.Z > min(9.5, cfg.vise.ceiling_mm) + 1e-6:
            raise Rejected("knob exceeds low profile in release")


def _swept_box(cfg: Specs, parts: dict[str, PartArtifact], member: str | None = None) -> b.Solid:
    """All translations are affine in W,H,opening. Extremes bound every intermediate pose."""
    v = cfg.vise
    boxes = []
    for w, h in ((v.min_width_mm, v.min_height_mm), (v.max_width_mm, v.max_height_mm)):
        phone = cfg.phone.model_copy(
            update={"body": cfg.phone.body.model_copy(update={"width_mm": w, "height_mm": h})}
        )
        for opened in (False, True):
            for key, shape in installed(cfg, parts, phone, opened).items():
                if member is None or key.startswith(member + "/"):
                    boxes.append(shape.bounding_box())
    # Also cover the maximum phone envelope, without counting its Z as hardware.
    left = min(box.min.X for box in boxes)
    right = max(box.max.X for box in boxes)
    if member is None:
        left = min(left, -v.max_width_mm / 2)
        right = max(right, v.max_width_mm / 2)
    back = max(box.max.Y for box in boxes)
    front = min(box.min.Y for box in boxes)
    low = min(box.min.Z for box in boxes)
    high = max(box.max.Z for box in boxes)
    return at(
        plate(right - left, back - front, high - low), (right + left) / 2, (back + front) / 2, low
    )


def slot_assembly(
    cfg: Specs, parts: dict[str, PartArtifact], fixed: dict[str, b.Solid], report: "AssemblyReport"
) -> None:
    roots = stations(cfg)
    deck = parts["deck_plate"]
    v = cfg.vise
    a = cfg.frame.machine.work_area_mm
    span = _swept_box(cfg, parts)
    ceiling = min(9.5, v.ceiling_mm)
    z = span.bounding_box().max.Z
    report.test(
        span, at(plate(2 * v.max_width_mm, 2 * v.max_height_mm, 100), z=ceiling), "vise / Z ceiling"
    )
    if z > ceiling + 1e-6 or cfg.features.pad_lift_mm + v.min_thickness_mm - z < 2.4 - 1e-6:
        raise Rejected("vise exceeds thinnest glass")
    report.travel_mm["vise max Z"] = z
    report.travel_mm["vise to thin glass"] = cfg.features.pad_lift_mm + v.min_thickness_mm - z
    # The beam's washer sits between the two rows. Separate the sliding
    # members here so the empty corners of the overall box remain usable.
    fasteners = b.Compound(
        [
            s
            for name, s in fixed.items()
            if name.startswith(
                ("stiffener_washer_", "stiffener_bolt_", "edge_washer_", "edge_bolt_")
            )
        ]
    )
    for member in GROUPS["phone_vise"]:
        sweep = _swept_box(cfg, parts, member)
        for sid, root in roots.items():
            report.test(root.apply(sweep), fasteners, f"{sid} {member} travel / stiffener hardware")
    envelopes = {key: root.apply(span) for key, root in roots.items()}
    minimum = 5.0
    for (key, left), (other, right) in combinations(envelopes.items(), 2):
        report.test(left, right, f"all poses {key} / {other}")
        gap = left.distance_to(right)
        bb = left.bounding_box()
        guard = at(
            plate(bb.size.X + 2 * minimum, bb.size.Y + 2 * minimum, bb.size.Z),
            bb.center().X,
            bb.center().Y,
            bb.min.Z,
        )
        report.test(guard, right, f"5 mm margin {key} / {other}")
        if gap < minimum - 1e-6:
            raise Rejected(f"insufficient release clearance {key} / {other}")
        for station_id in (key, other):
            name = station_id + " release margin"
            report.travel_mm[name] = min(gap, report.travel_mm.get(name, gap))
    # Reject any active glass crossing a travel edge for any assignment.
    width, depth = a.x_max - a.x_min, a.y_max - a.y_min
    outside = at(cut(plate(width * 3, depth * 3, 100), plate(width, depth, 100)), *a.center)
    profiles = {cfg.phone_for(s).model_id: cfg.phone_for(s) for s in cfg.frame.phone_slots.layout}
    screens = {
        key: at(
            cots.phone_keepouts(p, cfg.features.pad_lift_mm)["screen"], *offsets(cfg, p)["phone"]
        )
        for key, p in profiles.items()
    }
    checked = set()
    for station in cfg.frame.phone_slots.layout:
        sid = station.slot_id
        root = roots[sid]
        phone = cfg.phone_for(station)
        if not (
            a.x_min + v.max_width_mm / 2 <= station.center_x_mm <= a.x_max - v.max_width_mm / 2
            and a.y_min + v.max_height_mm / 2
            <= station.center_y_mm
            <= a.y_max - v.max_height_mm / 2
        ):
            raise Rejected(f"{sid} outside work area")
        for key, screen in screens.items():
            report.test(root.apply(screen), outside, f"{sid} {key} / screen outside work area")
        if phone.model_id not in checked:
            for opened in (False, True):
                verify_phone(cfg, parts, phone, report, opened)
            checked.add(phone.model_id)
        pose = offsets(cfg, phone)["phone"]
        zones = cots.phone_keepouts(phone, cfg.features.pad_lift_mm)
        zones["body"] = cots.phone_body(phone)
        for label, obj in zones.items():
            if label not in ("screen", "air"):
                fixed[f"{sid}_{label}"] = root.apply(at(obj, *pose))
        # The stationary base is already modelled in the slot frame.
        centres = [
            (h.point[0], h.point[1], 0.0) for h in deck.holes if h.name.startswith(sid + " base")
        ]
        expected = [
            (*slot_xy(station, (x, y)), 0.0)
            for hole in parts[BASE].holes
            if hole.name.startswith("base M4")
            for x, y, _ in [hole.point]
        ]
        report.alignment_mm[sid] = aligned(centres, expected, sid)
        travel = cfg.cots.solenoid_actuator.stroke_mm + v.min_thickness_mm - phone.body.thickness_mm
        if travel <= 0:
            raise Rejected(f"no retraction clearance at {sid}")
        report.travel_mm[sid + " touch stroke"] = travel


def check_seats(cfg: Specs, fixed: dict[str, b.Solid], report: "AssemblyReport") -> None:
    deck = Probes(fixed["deck_plate_1"])
    t = cfg.frame.deck_plate.thickness_mm
    v = cfg.vise
    lands = []

    def seat_at(key: str, points: list[tuple[float, float]], underside: bool = False) -> None:
        # Measure the actual contact land, not the global minimum to a
        # thousand unrelated edges on the perforated plate.
        part = Probes(fixed[key])
        for x, y in points:
            try:
                below, above = deck.sides((x, y, -t / 2), "Z")
                z = -t - 0.5 if underside else 0.5
                lower, upper = part.sides((x, y, z), "Z")
            except Rejected:
                continue
            gap = abs(
                (z + upper if underside else z + lower) - (-t / 2 + (below if underside else above))
            )
            if gap < 1e-5 and fixed[key].is_inside((x, y, z)):
                report.seats_mm[key + " / deck"] = gap
                return
        raise Rejected(f"{key}: missing deck bearing land")

    for station in cfg.frame.phone_slots.layout:
        sid = station.slot_id
        base = f"{BASE}_{sid}"
        side = f"{JAW_X}_{sid}"
        top = f"{JAW_Y}_{sid}"
        # Sweep the whole shelf footprint through the acrylic. The union
        # must be solid sheet under every pad, including between test poses.
        dx = (v.open_x_mm + v.min_width_mm) / 2 - cfg.phone_for(station).body.width_mm
        for member, shift, travel in ((base, 0.0, 0.0), (side, dx, v.open_x_mm - v.min_width_mm)):
            for i, width in enumerate((v.ear_mm, v.ear_mm, v.top_ear_mm)):
                point = fixed[f"{member}_pad_back_{i}"].bounding_box().center()
                footprint = plate(width + travel, v.ear_length_mm, t)
                lands.append(at(footprint, point.X + shift, point.Y, -t))
        for i in range(2):
            stud = f"{base}_mount_{i}"
            report.seat(fixed[stud + "_screw"], fixed[base], stud + " countersink")
            report.seat(fixed[stud + "_nut"], fixed[stud + "_screw"], stud + " thread")
            report.seat(fixed[stud + "_nut"], fixed[stud + "_washer"], stud + " nut / washer")
            centre = fixed[stud + "_nut"].bounding_box().center()
            points = [(centre.X, centre.Y + sign * 3.0) for sign in (-1, 1)]
            seat_at(stud + "_washer", points, True)
            seat_at(base, points)
        for jaw in (side, top):
            knob, nut = fixed[jaw + "_knob"], fixed[jaw + "_nut"]
            washer = fixed[jaw + "_washer"]
            report.seat(knob, washer, jaw + " head / washer")
            report.seat(washer, fixed[jaw], jaw + " washer / jaw")
            report.seat(knob, nut, jaw + " thread")
            c = nut.bounding_box().center()
            r = (cfg.cots.vise_hardware.neck_width_mm + cfg.cots.vise_hardware.foot_width_mm) / 4
            bearing = [
                (c.X + sign * r, c.Y) if jaw == top else (c.X, c.Y + sign * r) for sign in (-1, 1)
            ]
            seat_at(jaw + "_nut", bearing, True)
            seat_at(jaw, bearing)
    gauges = b.Compound(lands)
    if abs(common_volume(gauges, deck.solid) - gauges.volume) > 1e-6:
        raise Rejected("missing continuous deck support under vise shelf")
