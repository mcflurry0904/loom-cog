"""Independent checks on the delivered STEP outlines and v2 wiring coordinates.

Run from the repository root after verify_all.ps1. The returned optical volume
measures visibility in the raw image frustum, not a mechanical collision.
"""

import json
from itertools import combinations, product
from math import comb
from pathlib import Path

import build123d as b

from loom_cog.assemblies.wiring import flat
from loom_cog.checks import Rejected, clearance, common_volume
from loom_cog.cots import phone_keepouts
from loom_cog.parts.phone_vise import offsets
from loom_cog.parts.sentry_boom_kit import optics
from loom_cog.primitives import at, plate
from loom_cog.specs import load_specs


def read_step(key):
    path = Path("dist/manufacture") / key / (key + ".step")
    (body,) = b.import_step(path).solids()
    return body


def inspect_v1():
    cfg = load_specs()
    deck = read_step("deck_plate")
    loops = deck.faces().sort_by(b.Axis.Z)[-1].wires()
    spec = json.loads(Path("dist/manufacture/deck_plate/manifest.json").read_text(encoding="utf8"))
    if len(loops) != spec["expected_inner_wires"] + 1:
        raise Rejected("missing profile")
    # Deliberately omit broad-phase culling for this independent measurement.
    minimum = min(a.distance_to(b0) for a, b0 in combinations(loops, 2))
    if minimum < cfg.features.acrylic_web_mm:
        raise Rejected(f"as-exported web {minimum} mm")

    stations = cfg.frame.phone_slots.layout
    profiles = {cfg.phone_for(s).model_id: cfg.phone_for(s) for s in stations}
    if len(profiles) < 4:
        raise Rejected("incomplete phone matrix")
    for station, phone in product(stations, profiles.values()):
        usb = phone_keepouts(phone, cfg.features.pad_lift_mm)["usb_c"]
        plug = at(at(usb, *offsets(cfg, phone)["phone"]), *station.xy)
        clearance(plug, deck, f"{station.slot_id} / {phone.model_id} drop")

    clip = read_step("y_rail_harness_clip")
    anchor = read_step("umbilical_anchor")
    work = at(plate(400, 400, 31), 200, -200)
    manifest = json.loads(Path("dist/twin/manifest.json").read_text(encoding="utf8"))
    items = {p["part_id"]: p for p in manifest["parts"]}
    x0, clip_z, depth = items["y_rail_harness_clip"]["instances"][0]["position_mm"]
    reference_y = manifest["wiring"]["reference_xy_mm"][1]
    head_z = manifest["anchor_bindings"]["carriage"]["offset_from_state_tick_mm"][1]
    checks = 0
    for x, y in product((0, 33, 167, 225, 385, 400), (0, 95, 203, 299, 400)):
        cable = flat(cfg, manifest["process"], x, y).envelope()
        for label, stock in (
            ("clip", at(clip, x0, reference_y - y - depth, clip_z)),
            ("anchor", at(anchor, x, -y, head_z)),
            ("work", work),
        ):
            clearance(stock, cable, label)
            checks += 1
    sensor = optics(cfg)["sentry_fov"]
    volumes = {}
    for x, y in (
        (0, 0),
        (100, 0),
        (200, 0),
        (300, 0),
        (400, 0),
        (200, 200),
        (200, 244),
        (200, 400),
    ):
        cable = flat(cfg, manifest["process"], x, y).envelope()
        volumes[f"{x},{y}"] = common_volume(cable, sensor)
        if not y and volumes[f"{x},{y}"] != 0:
            raise Rejected("parked harness in sentry field")
    return {
        "deck_pairs": comb(len(loops), 2),
        "min_web_mm": minimum,
        "drop_checks": len(stations) * len(profiles),
        "harness_checks": checks,
        "sentry_intersection_mm3_by_xy": volumes,
        "all_sampled_poses_clear": not any(volumes.values()),
    }


if __name__ == "__main__":
    print(json.dumps(inspect_v1(), indent=2))
