"""Typed physical inputs. Dimensions in mm, machine Y points towards the operator."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic import PositiveFloat as Length

DEFAULT_PRINT = "taobao_fdm_petg"
DEFAULT_SHEET = "taobao_laser_acrylic"
SPECS = Path("specs")
Screw = Literal["m3", "m4", "m5"]
Offset = Annotated[float, Field(ge=0)]
Name = Annotated[str, Field(min_length=1)]
Angle = Annotated[float, Field(gt=0, lt=90)]


class Spec(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, frozen=True)


class Provenance(Spec):
    verified: bool
    source: Name
    verify_before_order: bool = False

    @model_validator(mode="after")
    def honest_source(self) -> Self:
        if self.verified and self.source.lower().startswith("nominal"):
            raise ValueError("verified requires a measured source")
        return self


class ProcessSpec(Provenance):
    display_name: Name
    category: Literal["3d_print", "sheet_cut"]
    export_formats: list[Literal["step", "3mf", "dxf"]]
    color_hint: Name
    bed_max_mm: list[Length] = Field(min_length=3, max_length=3)
    min_wall_mm: Length
    structural_wall_mm: Length
    min_feature_mm: Length
    clearance_tight_mm: Length
    clearance_normal_mm: Length
    clearance_loose_mm: Length
    hole_diameter_offset_mm: Length
    slot_width_offset_mm: Length
    extrusion_slot_boss_clearance_mm: Length
    density_g_per_cm3: Length
    price_cny_per_g: Length | None = None
    price_cny_per_cm2: Length | None = None
    sheet_thickness_mm: Length | None = None
    min_order_price_cny: Offset

    @model_validator(mode="after")
    def check_process(self) -> Self:
        sheet = self.category == "sheet_cut"
        if (
            sheet != bool(self.sheet_thickness_mm)
            or sheet != bool(self.price_cny_per_cm2)
            or sheet == bool(self.price_cny_per_g)
            or set(self.export_formats) != {"step", "dxf" if sheet else "3mf"}
        ):
            raise ValueError("process formats, thickness or price unit mismatch")
        if self.min_wall_mm > self.structural_wall_mm or not (
            self.clearance_tight_mm <= self.clearance_normal_mm <= self.clearance_loose_mm
        ):
            raise ValueError("inconsistent wall/clearance rules")
        return self


class Features(Spec):
    boss_height_mm: Length = Field(ge=1.5, le=2)
    nominal_key_mm: Length
    adjustment_mm: Length = Field(ge=4)
    fillet_mm: Length = Field(ge=1.5)
    clamp_floor_mm: Length = Field(ge=2.5)
    lug_mm: Length = Field(ge=3)
    faceplate_mm: Length
    carriage_rib_height_mm: Length
    camera_root_gt2_clearance_mm: Length = Field(ge=3)
    heavy_plate_mm: Length
    tie_width_mm: Length
    tie_length_mm: Length
    tensioner_travel_mm: Length = Field(ge=4)
    pad_lift_mm: Length
    vent_inset_mm: Length = Field(ge=8, le=10)
    vent_radius_mm: Length = Field(ge=4, le=5)
    acrylic_web_mm: Length = Field(ge=6)
    edge_slot_travel_mm: Length
    charge_span_mm: Length
    charge_width_mm: Length
    charge_offset_mm: Length
    rack_width_mm: Length
    rack_depth_mm: Length
    rack_web_mm: Length
    rack_terminal_gap_mm: Length = Field(ge=20)
    rack_ear_mm: Length
    loom_clamp_length_mm: Length
    countersink_angle_deg: float = Field(gt=0, lt=180)


class Vise(Spec):
    min_width_mm: Length
    max_width_mm: Length
    min_height_mm: Length
    max_height_mm: Length
    min_thickness_mm: Length
    max_thickness_mm: Length
    bump_limit_mm: Length
    open_x_mm: Length
    open_y_mm: Length
    ceiling_mm: Length
    rail_mm: Length
    web_mm: Length
    ear_mm: Length
    top_ear_mm: Length
    ear_length_mm: Length
    pad_height_mm: Length
    pad_center_z_mm: Length
    shoe_depth_mm: Length
    shoe_inside_mm: Length
    stop_width_mm: Length
    stop_offset_mm: Length
    boss_width_mm: Length
    boss_offset_mm: Length
    boss_height_mm: Length
    lock_floor_mm: Length
    x_lock_offset_mm: Length
    x_lock_depth_mm: Length
    y_lock_mm: Length
    key_width_mm: Length
    x_key_length_mm: Length
    x_key_offset_mm: Length
    x_key_positions_mm: list[Length] = Field(min_length=2, max_length=2)
    y_key_length_mm: Length
    y_key_pitch_mm: Length
    y_sole_width_mm: Length
    y_sole_depth_mm: Length
    top_offset_mm: Length

    @property
    def left(self) -> float:
        return -self.max_width_mm / 2

    @property
    def bottom(self) -> float:
        return -self.max_height_mm / 2

    @property
    def min_stylus_compliance_mm(self) -> float:
        return self.max_thickness_mm - self.min_thickness_mm + 1.0

    def check_size(self, phone: PhoneSpec) -> None:
        b = phone.body
        if not (
            self.min_width_mm <= b.width_mm <= self.max_width_mm < self.open_x_mm
            and self.min_height_mm <= b.height_mm <= self.max_height_mm < self.open_y_mm
            and self.min_thickness_mm <= b.thickness_mm <= self.max_thickness_mm
            and phone.camera_bump_keepout.protrusion_mm <= self.bump_limit_mm
        ):
            raise ValueError(f"{phone.model_id}: outside vise capacity")


class Processes(Spec):
    features: Features
    vise: Vise
    processes: dict[Name, ProcessSpec]


class Component(Provenance):
    name: Name


class Extrusion(Component):
    width_mm: Length
    height_mm: Length
    slot_width_mm: Length
    slot_depth_mm: Length
    center_bore_diameter_mm: Length


class Foot(Component):
    width_mm: Length
    installed_height_mm: Length


class Fastener(Provenance):
    nominal_diameter_mm: Length
    clearance_hole_mm: Length
    head_diameter_mm: Length
    head_height_mm: Length
    nut_across_flats_mm: Length
    nut_thickness_mm: Length
    t_nut_2020_length_mm: Length | None = None
    t_nut_2020_width_mm: Length | None = None


class Rail(Component):
    guide_length_mm: Length
    rail_width_mm: Length
    rail_height_mm: Length
    carriage_length_mm: Length
    carriage_width_mm: Length
    carriage_height_mm: Length
    hole_pitch_x_mm: Length
    hole_pitch_y_mm: Length
    thread_size: Screw


class Motor(Component):
    body_width_mm: Length
    body_length_mm: Length
    mounting_pitch_mm: Length
    pilot_boss_diameter_mm: Length
    pilot_boss_height_mm: Length
    shaft_diameter_mm: Length
    shaft_length_mm: Length
    thread_size: Screw


class BeltClamp(Component):
    pitch_mm: Length
    width_mm: Length
    height_mm: Length
    thickness_mm: Length
    mounting_pitch_mm: Length


class Idler(Component):
    outer_flange_diameter_mm: Length
    belt_width_mm: Length
    total_height_mm: Length
    bore_diameter_mm: Length
    axle_length_mm: Length
    tension_screw_length_mm: Length
    sleeve_outer_mm: Length
    washer_outer_mm: Length
    washer_thickness_mm: Length
    top_shim_mm: Length


class DrivePulley(Component):
    outer_diameter_mm: Length
    bore_diameter_mm: Length
    total_height_mm: Length
    belt_centre_from_base_mm: Length


class Solenoid(Component):
    body_width_mm: Length
    body_depth_mm: Length
    body_height_mm: Length
    mounting_hole_pitch_mm: Length
    mounting_thread: Screw
    plunger_diameter_mm: Length
    stroke_mm: Length
    stylus_tip_diameter_mm: Length
    stylus_total_extension_mm: Length
    stylus_compliance_mm: Length


class HeadHardware(Component):
    washer_outer_mm: Length = Field(ge=7)
    washer_thickness_mm: Length
    root_bolt_length_mm: Length
    socket_outer_mm: Length
    driver_outer_mm: Length


class Camera(Component):
    mounting_hole_pitch_mm: Length
    mounting_thread: Screw
    lens_diameter_mm: Length
    lens_protrusion_mm: Length
    fov_half_angle_deg: Angle


class Hand(Camera):
    pcb_width_mm: Length
    pcb_height_mm: Length
    pcb_thickness_mm: Length
    spacer_outer_mm: Length
    standoff_mm: Length = Field(ge=4)


class Sentry(Camera):
    sensor_aspect: Length = Field(ge=1)
    body_width_mm: Length
    body_depth_mm: Length
    body_height_mm: Length


class Pad(Component):
    thickness_mm: Length
    compression_allowance_mm: Length

    @property
    def recess(self) -> float:
        return self.thickness_mm - self.compression_allowance_mm


class Harness(Component):
    width_mm: Length = Field(ge=10, le=12)
    thickness_mm: Length = Field(ge=3, le=4)
    fold_radius_mm: Length
    strip_mm: Length
    charge_diameter_mm: Length
    lead_diameter_mm: Length

    @property
    def bend_strain(self) -> float:
        return self.strip_mm / (2 * self.fold_radius_mm)

    @model_validator(mode="after")
    def check_strip(self) -> Self:
        if self.bend_strain > 0.006:
            raise ValueError("spring strip bending strain exceeds 0.6%")
        return self


Dimensions = Annotated[list[Length], Field(min_length=3, max_length=3)]


class Electronics(Component):
    psu_mm: Dimensions
    grbl_mm: Dimensions
    buck_mm: Dimensions
    spark_mm: Dimensions
    gateway_mm: Dimensions
    switch_mm: Dimensions
    standoff_mm: Length


class Bridge(Component):
    clip_pitch_mm: Length
    width_mm: Length
    depth_mm: Length
    height_mm: Length
    inboard_mm: Length
    spacer_mm: Length
    spacer_diameter_mm: Length


class ViseHardware(Component):
    knob_diameter_mm: Length
    knob_depth_mm: Length
    thread_pitch_mm: Length
    lock_length_mm: Length
    washer_outer_mm: Length
    washer_thickness_mm: Length
    thread_loss_mm: Length
    neck_width_mm: Length
    neck_height_mm: Length
    foot_width_mm: Length
    foot_length_mm: Length
    foot_thickness_mm: Length
    mount_length_mm: Length
    flat_head_mm: Length


class Cots(Spec):
    vise_hardware: ViseHardware
    frame_foot: Foot
    y_bridge: Bridge
    extrusion_2020: Extrusion
    fasteners: dict[Screw, Fastener]
    linear_rail_mgn12h: Rail
    stepper_nema17: Motor
    gt2_idler_pulley: Idler
    gt2_drive_pulley: DrivePulley
    gt2_clamp: BeltClamp
    solenoid_actuator: Solenoid
    head_hardware: HeadHardware
    hand_camera_uvc: Hand
    sentry_camera_4k: Sentry
    harness: Harness
    silicone_pad: Pad
    electronics: Electronics

    @model_validator(mode="after")
    def check_cots(self) -> Self:
        if self.silicone_pad.recess <= 0 or set(self.fasteners) != {"m3", "m4", "m5"}:
            raise ValueError("invalid pad or incomplete fasteners")
        drive = self.gt2_drive_pulley
        idler = self.gt2_idler_pulley
        if (
            drive.bore_diameter_mm != self.stepper_nema17.shaft_diameter_mm
            or idler.bore_diameter_mm != self.fasteners["m5"].nominal_diameter_mm
            or not self.fasteners["m5"].clearance_hole_mm
            < idler.sleeve_outer_mm
            < idler.outer_flange_diameter_mm
            or not 0 < drive.belt_centre_from_base_mm < drive.total_height_mm
        ):
            raise ValueError("inconsistent GT2 stack or nominal shaft sizes")
        for key, fastener in self.fasteners.items():
            if not (
                int(key[1:])
                == fastener.nominal_diameter_mm
                < fastener.clearance_hole_mm
                < fastener.head_diameter_mm
            ):
                raise ValueError(f"{key} diameter mismatch")
        return self


class Body(Spec):
    width_mm: Length
    height_mm: Length
    thickness_mm: Length
    corner_radius_mm: Offset


class Screen(Spec):
    margin_left_mm: Offset
    margin_right_mm: Offset
    margin_top_mm: Offset
    margin_bottom_mm: Offset
    clearance_above_glass_mm: Length


class Bump(Spec):
    from_left_mm: Offset
    from_top_mm: Offset
    width_mm: Length
    height_mm: Length
    protrusion_mm: Length


class Button(Spec):
    side: Literal["left", "right"]
    from_bottom_mm: Offset
    length_mm: Length
    protrusion_mm: Length
    extra_clearance_mm: Offset


class Port(Spec):
    offset_from_center_x_mm: float
    cable_diameter_mm: Length = 3.0
    plug_width_mm: Length
    plug_thickness_mm: Length
    plug_and_bend_length_mm: Length
    elbow_reach_mm: Length


class Thermal(Spec):
    margin_x_mm: Offset
    margin_y_mm: Offset


class PhoneSpec(Provenance):
    model_id: Name
    display_name: Name
    body: Body
    screen_keepout: Screen
    camera_bump_keepout: Bump
    side_buttons_keepout: list[Button]
    usb_port_keepout: Port
    thermal_vent_zone: Thermal

    @model_validator(mode="after")
    def inside_body(self) -> Self:
        w, h = self.body.width_mm, self.body.height_mm
        s, b = self.screen_keepout, self.camera_bump_keepout
        t, u = self.thermal_vent_zone, self.usb_port_keepout
        if (
            2 * self.body.corner_radius_mm >= min(w, h)
            or b.from_left_mm + b.width_mm > w
            or b.from_top_mm + b.height_mm > h
            or s.margin_left_mm + s.margin_right_mm >= w
            or s.margin_top_mm + s.margin_bottom_mm >= h
            or 2 * t.margin_x_mm >= w
            or 2 * t.margin_y_mm >= h
            or abs(u.offset_from_center_x_mm) + u.plug_width_mm / 2 > w / 2
            or not u.plug_thickness_mm < u.elbow_reach_mm < u.plug_and_bend_length_mm
            or any(v.from_bottom_mm + v.length_mm > h for v in self.side_buttons_keepout)
        ):
            raise ValueError(f"{self.model_id}: impossible phone keep-out")
        return self


class PhoneFile(Spec):
    phone: PhoneSpec


class WorkArea(Spec):
    x_min: float
    x_max: float
    y_min: float
    y_max: float

    @property
    def center(self) -> tuple[float, float]:
        return (self.x_min + self.x_max) / 2, -(self.y_min + self.y_max) / 2


class Rails(Spec):
    left: float
    right: float
    back: float
    front: float


class Envelope(Spec):
    width_x: Length
    depth_y: Length
    height_z: Length


class Levels(Spec):
    lower_rail_center_z: Length
    mid_rail_center_z: Length
    deck_bottom_z: Length
    deck_top_z: Length
    upper_gantry_rail_z: Length
    cross_beam_z: Length
    sentry_boom_top_z: Length
    sentry_boom_reach_y_mm: Length


class Motion(Spec):
    belt_half_pitch_mm: Length
    hand_height_above_deck_mm: Length
    motor_spindle_x_mm: Length
    pulley_height_mm: Length
    rear_station_from_post_mm: Length
    front_station_from_post_mm: Length


class Machine(Spec):
    motion: Motion
    name: Name
    work_area_mm: WorkArea
    rails_mm: Rails
    frame_outer_mm: Envelope
    levels_z_mm: Levels


class Deck(Spec):
    width_x_mm: Length
    depth_y_mm: Length
    thickness_mm: Length
    stiffener_y_mm: Length
    stiffener_washer_mm: Length
    stiffener_x_mm: list[Length] = Field(min_length=4, max_length=4)


class Slot(Spec):
    slot_id: Name
    phone_spec: Name | None = None
    center_x_mm: float
    center_y_mm: float
    yaw_deg: float

    @property
    def xy(self) -> tuple[float, float]:
        return self.center_x_mm, -self.center_y_mm


class Slots(Spec):
    default_phone_spec: Name
    layout: list[Slot] = Field(min_length=8, max_length=8)


class Frame(Spec):
    machine: Machine
    deck_plate: Deck
    phone_slots: Slots


class Allowance(Spec):
    name: Name
    count: int = Field(gt=0)
    unit_cny: Offset


class Purchasing(Provenance):
    gateway: Allowance
    extrusion_cny_per_m: Offset
    lines: list[Allowance] = Field(min_length=1)


class Specs(Spec):
    purchasing: Purchasing
    features: Features
    vise: Vise
    processes: dict[Name, ProcessSpec]
    cots: Cots
    frame: Frame
    phones: dict[Name, PhoneSpec]

    @property
    def phone(self) -> PhoneSpec:
        return self.phones[self.frame.phone_slots.default_phone_spec]

    def phone_for(self, slot: Slot) -> PhoneSpec:
        return self.phones[slot.phone_spec or self.frame.phone_slots.default_phone_spec]

    @property
    def archived_phones(self) -> list[str]:
        slots = self.frame.phone_slots
        used = {station.phone_spec or slots.default_phone_spec for station in slots.layout}
        return sorted(self.phones.keys() - used)

    @property
    def verify_before_order(self) -> dict[str, Provenance]:
        items: dict[str, Provenance] = dict(self.processes)
        for key, item in self.cots:
            if isinstance(item, Component):
                items[key] = item
        items.update(self.cots.fasteners.items())
        archived = self.archived_phones
        items.update((k, phone) for k, phone in self.phones.items() if k not in archived)
        return {k: v for k, v in items.items() if not v.verified or v.verify_before_order}

    @model_validator(mode="after")
    def relationships(self) -> Self:
        f = self.frame
        m = f.machine
        s = self.cots.solenoid_actuator
        if s.stylus_compliance_mm < self.vise.min_stylus_compliance_mm:
            raise ValueError("insufficient stylus compliance for mixed phone thicknesses")
        z, r, a = m.levels_z_mm, m.rails_mm, m.work_area_mm
        if f.phone_slots.default_phone_spec not in self.phones or len(
            {p.model_id for p in self.phones.values()}
        ) != len(self.phones):
            raise ValueError("missing default or duplicate model_id")
        if not {DEFAULT_PRINT, DEFAULT_SHEET} <= self.processes.keys():
            raise ValueError("missing default process")
        if (
            self.processes[DEFAULT_SHEET].sheet_thickness_mm != f.deck_plate.thickness_mm
            or self.processes[DEFAULT_PRINT].category != "3d_print"
            or abs(z.deck_top_z - z.deck_bottom_z - f.deck_plate.thickness_mm) > 1e-6
            or not z.lower_rail_center_z
            < z.mid_rail_center_z
            < z.deck_bottom_z
            < z.deck_top_z
            < z.upper_gantry_rail_z
            < z.cross_beam_z
            < z.sentry_boom_top_z
        ):
            raise ValueError("inconsistent levels or sheet thickness")
        width = self.cots.extrusion_2020.width_mm
        half = self.cots.extrusion_2020.height_mm / 2
        if (
            abs(z.lower_rail_center_z - half - self.cots.frame_foot.installed_height_mm) > 1e-6
            or abs(m.frame_outer_mm.height_z - z.upper_gantry_rail_z - half) > 1e-6
            or self.cots.frame_foot.width_mm > width
        ):
            raise ValueError("foot stack or frame height mismatch")
        if (
            r.right - r.left + width != m.frame_outer_mm.width_x
            or r.front - r.back + width != m.frame_outer_mm.depth_y
            or not r.left < a.x_min < a.x_max < r.right
            or not r.back < a.y_min < a.y_max < r.front
        ):
            raise ValueError("inconsistent frame extents")
        layout = f.phone_slots.layout
        for slot in layout:
            if slot.yaw_deg != 0 or (slot.phone_spec and slot.phone_spec not in self.phones):
                raise ValueError("unknown profile or non-upright slot")
            self.vise.check_size(self.phone_for(slot))
        if (
            {s.slot_id for s in layout} != {f"phone_{n:02d}" for n in range(1, 9)}
            or len({s.xy for s in layout}) != len(layout)
            or any(
                not (a.x_min <= s.center_x_mm <= a.x_max and a.y_min <= s.center_y_mm <= a.y_max)
                for s in layout
            )
        ):
            raise ValueError("invalid slot ID or pose")
        return self


class _StrictLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[object, object]:
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError(f"duplicate YAML key near {node.start_mark}")
        return result


def _read(path: Path) -> object:
    return yaml.load(path.read_text(encoding="utf-8-sig"), Loader=_StrictLoader)


def load_specs(root: Path = SPECS) -> Specs:
    try:
        processes = Processes.model_validate(_read(root / "processes.yaml"))
        cots = Cots.model_validate(_read(root / "cots.yaml"))
        frame = Frame.model_validate(_read(root / "machine_frame.yaml"))
        phones = {
            path.relative_to(root).as_posix(): PhoneFile.model_validate(_read(path)).phone
            for path in sorted((root / "phones").glob("*.yaml"))
        }
        return Specs(
            features=processes.features,
            vise=processes.vise,
            purchasing=Purchasing.model_validate(_read(root / "purchasing.yaml")),
            processes=processes.processes,
            cots=cots,
            frame=frame,
            phones=phones,
        )
    except (OSError, ValueError, yaml.YAMLError) as exc:
        raise ValueError(f"{root}: {exc}") from exc
