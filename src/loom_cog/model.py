"""Common representation passed from CAD through inspection and both exporters."""

from dataclasses import dataclass, field
from typing import Literal

import build123d as b

from .primitives import Point

Axis = Literal["X", "Y", "Z"]
Anchor = Literal["frame", "slot", "carriage"]


@dataclass(frozen=True)
class Wall:
    name: str
    point: Point  # A point inside the material, never a declared wall thickness
    axis: Axis
    structural: bool = True


@dataclass(frozen=True)
class Hole:
    name: str
    point: Point  # Expected axis crossing a plane through the bore
    axis: Axis
    diameter_mm: float  # Nominal shank (before process and fit allowances)
    length_mm: float  # Full grip length, centred on point
    target_mm: float  # Finished bore diameter or short width of an obround
    slotted: bool = False


@dataclass(frozen=True)
class PartArtifact:
    part_id: str
    display_name: str
    solid: b.Solid
    process: str
    anchor: Anchor | None
    walls: tuple[Wall, ...]
    holes: tuple[Hole, ...]
    notes: tuple[str, ...]
    hardware: dict[str, int] = field(default_factory=dict)
    keepouts: dict[str, b.Solid] = field(default_factory=dict)
    # Local, purchased inserts, e.g. pads in a pocket. Never fuse these
    # into the shop STEP or count them as additional printed parts.
    inserts: dict[str, b.Solid] = field(default_factory=dict)
    min_ligament_mm: float | None = None
    expected_inner_wires: int | None = None
