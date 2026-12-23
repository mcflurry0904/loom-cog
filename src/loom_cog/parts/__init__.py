"""Registry of manufacturing SKUs, with aliases for building a whole kit."""

from collections.abc import Callable

from loom_cog.model import PartArtifact
from loom_cog.specs import DEFAULT_PRINT, DEFAULT_SHEET, Specs

from .deck_plate import deck_plate
from .fan_mount import fan_mount
from .fit_test_coupon import fit_test_coupon
from .gantry_and_enclosure_kit import gantry_and_enclosure_kit
from .phone_vise import phone_vise
from .sentry_boom_kit import sentry_boom_kit
from .z_head_carriage import z_head_carriage

GROUPS: dict[str, tuple[str, ...]] = {
    "fit_test_coupon": ("fit_test_coupon",),
    "phone_vise": ("phone_vise_base", "phone_vise_jaw_x", "phone_vise_jaw_y"),
    "deck_plate": ("deck_plate",),
    "fan_mount": ("fan_mount",),
    "z_head_carriage": (
        "z_carriage_plate",
        "solenoid_mount",
        "hand_cam_bracket",
        "umbilical_anchor",
    ),
    "sentry_boom_kit": ("mast_base_gusset", "boom_corner_brace", "sentry_cam_mount"),
    "gantry_and_enclosure_kit": (
        "nema17_corner_mount",
        "idler_corner_mount",
        "control_box_bracket",
        "cable_clip_2020",
    ),
}


def catalogue(
    cfg: Specs, process: str = DEFAULT_PRINT, part: str | None = None
) -> dict[str, PartArtifact]:
    if process not in cfg.processes:
        raise ValueError(f"unknown process {process}")
    sheet_only = cfg.processes[process].category == "sheet_cut"
    if sheet_only and part != "deck_plate":
        raise ValueError("sheet process requires --part deck_plate")
    builders: dict[str, Callable[[], list[PartArtifact]]] = {
        "fit_test_coupon": lambda: [fit_test_coupon(cfg, process)],
        "phone_vise": lambda: list(phone_vise(cfg, process)),
        "deck_plate": lambda: [deck_plate(cfg, process if sheet_only else DEFAULT_SHEET)],
        "fan_mount": lambda: [fan_mount(cfg, process)],
        "z_head_carriage": lambda: z_head_carriage(cfg, process),
        "sentry_boom_kit": lambda: sentry_boom_kit(cfg, process),
        "gantry_and_enclosure_kit": lambda: gantry_and_enclosure_kit(cfg, process),
    }
    parts = {}
    for group, ids in GROUPS.items():
        if part is None or part == group or part in ids:
            for item in builders[group]():
                if part is None or part in (group, item.part_id):
                    parts[item.part_id] = item
    if not parts:
        raise ValueError(f"unknown part {part}")
    return parts
