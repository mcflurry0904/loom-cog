"""One checked build record is consumed by the two independent exporters."""

import json
import shutil
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

import build123d as b

from .assemblies import AssemblyReport, verify_machine
from .assemblies.layout import Layout, layout
from .checks import Inspection, Rejected, inspect
from .model import PartArtifact
from .parts import catalogue
from .specs import Specs


@dataclass
class Build:
    cfg: Specs
    process: str
    parts: dict[str, PartArtifact]
    placements: Layout
    reports: dict[str, Inspection]
    assembly: AssemblyReport | None
    scene: dict[str, b.Solid]

    def count(self, key: str) -> int:
        return len(self.placements[key]) if self.parts[key].anchor else 1

    @property
    def price(self) -> float:
        return round(sum(self.count(k) * r.unit_price_cny for k, r in self.reports.items()), 2)

    @property
    def print_mass(self) -> float:
        return sum(
            self.count(k) * r.mass_g
            for k, r in self.reports.items()
            if self.cfg.processes[self.parts[k].process].category == "3d_print"
        )

    @property
    def mass(self) -> float:
        return sum(self.count(k) * r.mass_g for k, r in self.reports.items())


def check(cfg: Specs, process: str, part: str | None = None) -> Build:
    parts = catalogue(cfg, process, part)
    reports = {k: inspect(p, cfg) for k, p in parts.items()}
    placements = layout(cfg, process)
    scene: dict[str, b.Solid] = {}
    assembly = (
        verify_machine(cfg, parts, placements, process, scene=scene) if part is None else None
    )
    return Build(cfg, process, parts, placements, reports, assembly, scene)


def _publish_full(stage: Path, output: Path, twin: bool) -> None:
    # Swap only managed trees. Keep the previous release until all renames succeed.
    names = ["manufacture", "orders", "review"]
    if twin:
        names.extend(["twin", "twin.zip"])
    previous = stage / ".previous"
    previous.mkdir()
    with ExitStack() as rollback:
        for name in names:
            src, dest = stage / name, output / name
            if dest.exists() or dest.is_symlink():
                saved = dest.replace(previous / name)
                rollback.callback(saved.replace, dest)
            if name == "review" and not src.exists():
                continue
            src.replace(dest)
            rollback.callback(dest.replace, src)
        rollback.pop_all()


def _check_selection_target(job: Build, output: Path) -> None:
    """Allow refresh of the same isolated selection, never a full or ambiguous release."""
    manifest = output / "manufacture/manifest.json"
    if manifest.is_file():
        try:
            previous = json.loads(manifest.read_text(encoding="utf8"))
            if (
                previous["generated_by"] == "loom-cog"
                and previous["assembly_report"] is None
                and {p["part_id"] for p in previous["parts"]} == job.parts.keys()
                and not (output / "manufacture/assembly.json").exists()
            ):
                return
        except (ValueError, KeyError, TypeError):
            pass
    elif not any(
        (output / name).exists()
        for name in (
            "manufacture/assembly.json",
            "manufacture/MASTER_BOM.md",
            "orders",
            "review",
            "twin",
            "twin.zip",
        )
    ):
        return
    raise Rejected(f"拒绝覆盖已有发布目录 {output}，请为 --part 指定独立输出目录")


def publish(job: Build, output: Path, twin: bool) -> None:
    from .exporters.bundles import bundles
    from .exporters.manufacture import manufacture
    from .exporters.review import review
    from .exporters.twin import export_twin

    if job.assembly is None:
        _check_selection_target(job, output)
    if twin and not any(p.anchor for p in job.parts.values()):
        raise Rejected("所选零件无数字孪生锚点，无法导出 twin")
    output.parent.mkdir(parents=True, exist_ok=True)
    # All writes and round trips complete in an isolated staging area. In
    # particular a failed GLB cannot publish an unchecked manufacturing set.
    with TemporaryDirectory(dir=output.parent, prefix=".loom-") as temp:
        stage = Path(temp)
        manufacture(stage / "manufacture", job)
        if twin:
            export_twin(stage / "twin", job.cfg, job.parts, job.process, job.placements)
        if job.scene:
            review(stage / "review", job)
        bundles(stage, job, twin)
        output.mkdir(exist_ok=True)
        if job.assembly is not None:
            _publish_full(stage, output, twin)
            return
        # Check again before replacing files after a potentially long export.
        _check_selection_target(job, output)
        if not twin:
            stale_twin = output / "twin"
            if stale_twin.is_symlink() or stale_twin.is_file():
                stale_twin.unlink()
            elif stale_twin.is_dir():
                shutil.rmtree(stale_twin)
            stale_zip = output / "twin.zip"
            if stale_zip.is_symlink() or stale_zip.exists():
                stale_zip.unlink()
        for src in sorted(stage.rglob("*"), key=lambda p: p.name == "manifest.json"):
            if src.is_file():
                dest = output / src.relative_to(stage)
                dest.parent.mkdir(parents=True, exist_ok=True)
                src.replace(dest)
