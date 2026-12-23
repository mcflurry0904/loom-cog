"""Physical checks for the whole vise including purchased hardware."""

from itertools import combinations
from typing import TYPE_CHECKING

import build123d as b

from loom_cog import cots
from loom_cog.checks import Probes, Rejected, aligned, require_solid
from loom_cog.model import PartArtifact
from loom_cog.parts import GROUPS
from loom_cog.parts.deck_plate import slot_xy
from loom_cog.parts.phone_vise import BASE, JAW_X, JAW_Y, offsets
from loom_cog.primitives import at, plate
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
        play = cfg.processes[parts[BASE].process].clearance_normal_mm
        for key in ("lead_knob", "retainer"):
            name = f"{BASE}/{key}"
            shapes[name] = at(shapes[name], x=-play)
        shapes[f"{JAW_Y}/knob"] = at(
            shapes[f"{JAW_Y}/knob"], z=cfg.cots.vise_hardware.thread_pitch_mm
        )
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
    if opened:
        report.seat(shapes[f"{BASE}/retainer"], shapes[f"{BASE}/part"], f"{prefix} thrust stop")
        for sign in (-1, 1):
            report.seat(
                shapes[f"{BASE}/pin_{sign}"], shapes[f"{JAW_X}/part"], f"{prefix} pin stop {sign}"
            )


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
    ceiling = min(11.5, v.ceiling_mm)
    z = span.bounding_box().max.Z
    report.test(
        span, at(plate(2 * v.max_width_mm, 2 * v.max_height_mm, 100), z=ceiling), "vise / Z ceiling"
    )
    if z > ceiling + 1e-6 or z >= cfg.features.pad_lift_mm + v.min_thickness_mm:
        raise Rejected("vise exceeds thinnest glass")
    report.travel_mm["vise max Z"] = z
    report.travel_mm["vise to thin glass"] = cfg.features.pad_lift_mm + v.min_thickness_mm - z
    # The beam's washer sits between the two rows. Separate the sliding
    # members here so the empty corners of the overall box remain usable.
    fasteners = b.Compound(
        [
            s
            for name, s in fixed.items()
            if name.startswith(("stiffener_washer_", "stiffener_bolt_"))
        ]
    )
    for member in GROUPS["phone_vise"]:
        sweep = _swept_box(cfg, parts, member)
        for sid, root in roots.items():
            report.test(root.apply(sweep), fasteners, f"{sid} {member} travel / stiffener hardware")
    envelopes = {key: root.apply(span) for key, root in roots.items()}
    for (key, left), (other, right) in combinations(envelopes.items(), 2):
        report.test(left, right, f"all poses {key} / {other}")
        gap = left.distance_to(right)
        if gap < cfg.processes[parts[BASE].process].clearance_loose_mm:
            raise Rejected(f"insufficient release clearance {key} / {other}")
        for station_id in (key, other):
            name = station_id + " release margin"
            report.travel_mm[name] = min(gap, report.travel_mm.get(name, gap))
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
        # The slot centres correspond to the midpoint of each adjustment.
        centres = [
            (h.point[0], h.point[1], 0.0) for h in deck.holes if h.name.startswith(sid + " base")
        ]
        expected = [
            (*slot_xy(station, (x - (v.min_width_mm + v.max_width_mm) / 4, y + v.bottom)), 0.0)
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
        x0, y0 = station.xy
        px, py, _ = offsets(cfg, cfg.phone_for(station))[JAW_X]
        seat_at(
            side, [(x0 + px + cfg.vise.rail_mm / 2, y0 + py + y) for y in (18, 72, 120, 30, 52, 90)]
        )
        for key, stud in [(base, f"{base}_mount_{i}") for i in range(3)] + [(top, top)]:
            report.seat(fixed[stud + "_knob"], fixed[key], stud + " / head")
            centre = fixed[stud + "_nut"].bounding_box().center()
            points = [
                (centre.X + sign * 4.8, centre.Y)
                if key == top
                else (centre.X, centre.Y + sign * 4.8)
                for sign in (-1, 1)
            ]
            seat_at(stud + "_nut", points, True)
            seat_at(key, points)
            report.seat(fixed[stud + "_nut"], fixed[stud + "_knob"], stud + " / M4 engagement")
        report.seat(fixed[base + "_washer"], fixed[base], base + " thrust")
        report.seat(fixed[base + "_lead_knob"], fixed[base + "_washer"], base + " wheel")
        report.seat(fixed[side + "_travelling_nut"], fixed[side], side + " trap")
        report.seat(fixed[base + "_lead_knob"], fixed[side + "_travelling_nut"], side + " thread")
