"""Offline CLI. Leave the CAD kernel unloaded for configuration and video inspection."""

import subprocess
from pathlib import Path

import typer

from .specs import SPECS, Specs, load_specs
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
def coupon(process: str = "taobao_mjf_pa12", output: Path = Path("dist")) -> None:
    """Compile the first-order calibration piece."""
    from .checks import inspect
    from .exporters.single import write_part
    from .parts.fit_test_coupon import fit_test_coupon

    cfg = read_specs()
    if process not in cfg.processes or cfg.processes[process].category != "3d_print":
        raise typer.BadParameter(f"未知打印工艺 {process}")
    part = fit_test_coupon(cfg, process)
    report = inspect(part, cfg)
    path = write_part(output / "manufacture", part, report, cfg)
    typer.echo(f"{path}  {report.mass_g:.2f} g  CNY {report.unit_price_cny:.2f}")
