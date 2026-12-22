"""Per-part production files. Run checks before calling this writer."""

import json
from dataclasses import asdict
from pathlib import Path

import build123d as b

from loom_cog.checks import Inspection, Rejected
from loom_cog.model import PartArtifact
from loom_cog.specs import Specs

from .drawing import draw


def write_json(path: Path, data: object) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )


def write_part(
    root: Path, part: PartArtifact, report: Inspection, cfg: Specs, quantity: int = 1
) -> Path:
    path = root / part.part_id
    path.mkdir(parents=True, exist_ok=True)
    stock = cfg.processes[part.process]
    step = path / f"{part.part_id}.step"
    if not b.export_step(part.solid, step):
        raise Rejected(f"STEP export failed: {step}")
    files = [step.name, "inspection.png"]
    if stock.category == "3d_print":
        mesher = b.Mesher()
        mesher.add_shape(part.solid, linear_deflection=0.025, angular_deflection=0.18)
        mesh = path / f"{part.part_id}.3mf"
        mesher.write(mesh)
        files.append(mesh.name)
    draw(part, report, path / "inspection.png")
    if not all((path / f).stat().st_size for f in files):
        raise Rejected(f"incomplete export: {part.part_id}")
    write_json(
        path / "manifest.json",
        {
            "part_id": part.part_id,
            "display_name": part.display_name,
            "process": part.process,
            "unit": "mm",
            "quantity": quantity,
            "files": files,
            "hardware_per_piece": part.hardware,
            "notes": part.notes,
            "holes": [asdict(h) for h in part.holes],
            "price_basis": "gross sheet cm2" if stock.category == "sheet_cut" else "net printed g",
            "inspection": "pass",
            "source": stock.source,
            "verified": stock.verified,
            **asdict(report),
        },
    )
    return path
