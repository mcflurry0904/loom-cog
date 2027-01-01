"""Offline CLI. Leave the CAD kernel unloaded for configuration and video inspection."""

import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .build import Build

import typer

from .specs import DEFAULT_PRINT, SPECS, Specs, load_specs
from .video_ref import REFERENCE, extract_frames

app = typer.Typer(no_args_is_help=True, pretty_exceptions_show_locals=False)


def read_specs(root: Path = SPECS) -> Specs:
    try:
        return load_specs(root)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc


@app.command()
def validate_specs(specs: Path = SPECS) -> None:
    cfg = read_specs(specs)
    typer.echo(
        f"规格有效，工艺 {len(cfg.processes)}，手机 {len(cfg.phones)}，"
        f"槽位 {len(cfg.frame.phone_slots.layout)}，默认 {cfg.phone.model_id}"
    )
    typer.echo("下单前卡尺复核 / 试片校准")
    for key, item in cfg.verify_before_order.items():
        typer.echo(f"- {key} ({item.source})")
    if cfg.archived_phones:
        typer.echo("未引用归档模板（不计入当前八槽待测项）")
        for key in cfg.archived_phones:
            typer.echo(f"- {key}")


@app.command()
def inspect_video(video: Path = REFERENCE) -> None:
    try:
        frames = extract_frames(video)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    if not frames:
        typer.echo(f"未找到视频 {video}，按 docs/VIDEO_DECONSTRUCTION.md 和 specs/ 继续。")
    for frame in frames:
        typer.echo(frame)


@app.command()
def coupon(process: str = DEFAULT_PRINT, output: Path = Path("dist"), specs: Path = SPECS) -> None:
    """Compile the first-order calibration piece."""
    from .checks import Rejected, inspect
    from .exporters.single import write_part
    from .parts.fit_test_coupon import fit_test_coupon

    cfg = read_specs(specs)
    if process not in cfg.processes or cfg.processes[process].category != "3d_print":
        raise typer.BadParameter(f"未知打印工艺 {process}")
    if (output / "manufacture/assembly.json").exists():
        typer.echo(
            f"拒绝覆盖已有全量发布目录 {output}，请使用 --output 指定独立目录",
            err=True,
        )
        raise typer.Exit(1)
    try:
        part = fit_test_coupon(cfg, process)
        report = inspect(part, cfg)
        path = write_part(output / "manufacture", part, report, cfg)
    except (Rejected, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"{path}  {report.mass_g:.2f} g  CNY {report.unit_price_cny:.2f}")


def _checked(part: str | None, all_parts: bool, process: str, specs: Path) -> "Build":
    from .build import check as inspect_build
    from .checks import Rejected

    if (part is not None) == all_parts:
        raise typer.BadParameter("请指定 --part ID 或 --all，二选一")
    cfg = read_specs(specs)
    try:
        job = inspect_build(cfg, process, part)
    except (Rejected, ValueError) as exc:
        typer.echo(f"检验未通过，停止导出。{exc}", err=True)
        raise typer.Exit(1) from exc
    for key, report in job.reports.items():
        dims = " x ".join(f"{v:.2f}" for v in report.bbox_size_mm)
        peak = max(report.intersections_mm3.values(), default=0.0)
        typer.echo(
            f"{key:24} {dims} mm   {report.mass_g:.2f} g   CNY {report.unit_price_cny:.2f}   "
            f"max overlap {peak:.6g} mm3   DFM OK"
        )
    if job.assembly:
        typer.echo(
            f"整机通过，{len(job.assembly.seats_mm)} 处接触，"
            f"{len(job.assembly.booleans_mm3)} 次装配求交"
        )
    typer.echo(f"定制小计 CNY {job.price:.2f}")
    return job


@app.command()
def check(
    part: str | None = None,
    all_parts: bool = typer.Option(False, "--all"),
    process: str = DEFAULT_PRINT,
    specs: Path = SPECS,
) -> None:
    """Inspect a part, kit or the complete installation."""
    _checked(part, all_parts, process, specs)


@app.command()
def build(
    part: str | None = None,
    all_parts: bool = typer.Option(False, "--all"),
    process: str = DEFAULT_PRINT,
    export_twin: bool = False,
    output: Path | None = None,
    specs: Path = SPECS,
) -> None:
    """Generate manufacturing assets and optionally the Three.js package."""
    from .build import publish
    from .checks import Rejected

    job = _checked(part, all_parts, process, specs)
    root = output or (Path("dist/selected") / part if part else Path("dist"))
    try:
        publish(job, root, export_twin)
    except (Rejected, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"已生成 {root}")
