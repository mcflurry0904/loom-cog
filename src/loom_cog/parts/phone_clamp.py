"""Two low-profile edge rails in the phone's local frame (back centre z=0)."""

from loom_cog import cots
from loom_cog.model import Hole, PartArtifact, Wall
from loom_cog.primitives import XY, Tools, at, cut, join, plate, prism
from loom_cog.specs import DEFAULT_PRINT, PhoneSpec, Specs


def mount_points(cfg: Specs, phone: PhoneSpec, sliding: bool) -> list[XY]:
    # Stagger ears in the 18 mm aisle. The right-hand bolt clears the button band.
    pitch = cfg.frame.deck_plate.clamp_mount_slot_pitch_mm
    side = 1 if sliding else -1
    offset = cfg.cots.fasteners["m4"].head_diameter_mm / 2 + cfg.features.clamp_travel_mm / 2 + 1
    x = side * (phone.body.width_mm / 2 + offset)
    return [(x, j * pitch) for j in ((-1, 3) if sliding else (-2, 1))]


def _rail(cfg: Specs, phone: PhoneSpec, process: str, sliding: bool) -> PartArtifact:
    p = cfg.processes[process]
    tools = Tools(cfg, p)
    f, pad = cfg.features, cfg.cots.silicone_pad
    side = 1 if sliding else -1
    half = phone.body.height_mm / 2
    edge = side * phone.body.width_mm / 2
    lift = f.pad_lift_mm
    proud = pad.compression_allowance_mm
    web = lift - proud
    wall = f.lug_mm
    radius = f.fillet_mm
    bump = phone.camera_bump_keepout
    margin = phone.thermal_vent_zone.margin_x_mm
    available = (
        phone.body.width_mm - bump.from_left_mm - bump.width_mm if sliding else bump.from_left_mm
    )
    ledge = min(available - p.clearance_loose_mm, margin - p.clearance_loose_mm, 2 * wall)
    if ledge < max(p.structural_wall_mm, 2 * p.min_feature_mm + pad.thickness_mm):
        raise ValueError("insufficient camera-free ledge")
    x0 = edge - side * ledge / 2
    end = -side
    # The two long supports bear directly on the deck. A local triangular web
    # spreads the load from each end stop without extending into the lens zone.
    members = [at(plate(ledge, 2 * half - wall, web), x0, end * wall / 2, -lift)]
    recesses = []
    holes = []
    walls = []
    y_end = end * (half + proud + wall / 2)
    reach = phone.body.corner_radius_mm + 3 * wall
    ztop = phone.body.thickness_mm - p.structural_wall_mm
    if ztop <= wall:
        raise ValueError("insufficient side contact height")
    members.extend(
        [
            at(
                plate(reach + wall, wall, ztop + lift, radius),
                edge - side * (reach - wall) / 2,
                y_end,
                -lift,
            ),
            at(plate(ledge, 2 * wall, web), x0, end * half, -lift),
            at(
                prism([(0, 0), (-side * 2 * wall, 0), (0, -end * 2 * wall)], web),
                edge,
                end * (half + wall),
                -lift,
            ),
        ]
    )
    # Stop on the short edge, outside the central cable route.
    stop_x = edge - side * (reach - wall * 1.5)
    recesses.append(
        at(
            plate(2 * wall, pad.recess, wall),
            stop_x,
            end * (half + proud + pad.recess / 2),
            (ztop - wall) / 2,
        )
    )
    walls.append(Wall("end stop", (stop_x, y_end, ztop / 2), "Y"))

    # Side fingers clear both the button interval and the neighbouring ears.
    fingers = (-(half - 18), half - 10 if sliding else half - 40)
    for i, y in enumerate(fingers):
        finger_len = 2 * wall if sliding and i else 3 * wall
        centre = edge + side * (proud + wall / 2)
        members.extend(
            [
                at(plate(wall, finger_len, ztop + lift, radius), centre, y, -lift),
                at(
                    plate(ledge + wall, finger_len, web), edge + side * (wall - ledge) / 2, y, -lift
                ),
            ]
        )
        recesses.append(
            at(
                plate(pad.recess, finger_len - 2 * radius, wall),
                edge + side * (proud + pad.recess / 2),
                y,
                (ztop - wall) / 2,
            )
        )
        walls.append(Wall(f"side {i}", (centre, y, ztop / 2), "X"))
    for i, y in enumerate((18 - half, half - 18)):
        recesses.append(
            at(tools.pad_pocket(ledge - 2 * p.min_feature_mm, 12), x0, y, -pad.thickness_mm)
        )
        walls.append(Wall(f"pad floor {i}", (x0, y, -lift / 2), "Z"))

    bolt = cfg.cots.fasteners["m4"]
    for i, (x, y) in enumerate(mount_points(cfg, phone, sliding)):
        travel = f.clamp_travel_mm if sliding else 0.0
        width = tools.diameter("m4", slotted=sliding)
        projection = abs(x - edge) + (travel + width) / 2 + p.structural_wall_mm
        members.append(
            at(
                plate(projection + ledge, 3 * wall, web, radius),
                edge + side * (projection - ledge) / 2,
                y,
                -lift,
            )
        )
        bore = tools.adjust("m4", web, travel=travel) if sliding else tools.bore("m4", web)
        recesses.append(at(bore, x, y, -lift))
        holes.append(
            Hole(f"deck M4 {i}", (x, y, -lift + web / 2), "Z", bolt.nominal_diameter_mm, web)
        )
        walls.append(Wall(f"ear {i}", (x, y + wall, -lift + web / 2), "Z"))
    zones = cots.phone_keepouts(phone, lift)
    zones["body"] = cots.phone_body(phone)
    stock = join(*members)
    return PartArtifact(
        "phone_clamp_slider" if sliding else "phone_clamp_base",
        "手机滑移锁紧压块" if sliding else "手机固定 L 型基准角块",
        cut(stock, *recesses),
        process,
        "slot",
        tuple(walls),
        tuple(holes),
        (
            f"{phone.model_id}   /   {phone.body.width_mm:g} x {2 * half:g} phone",
            f"2 x M4    /    {'X travel ' + str(f.clamp_travel_mm) if sliding else 'datum'}",
            f"Back lift {lift:g}   /   {pad.thickness_mm:g} silicone in {pad.recess:g} recesses",
        ),
        {"M4x14 内六角 + 平垫 + 防松螺母": 2, "1 mm 自粘硅胶垫（按槽裁）": 5},
        zones,
    )


def phone_clamp(
    cfg: Specs, process: str = DEFAULT_PRINT, phone: PhoneSpec | None = None
) -> tuple[PartArtifact, PartArtifact]:
    phone = phone or cfg.phone
    return _rail(cfg, phone, process, False), _rail(cfg, phone, process, True)
