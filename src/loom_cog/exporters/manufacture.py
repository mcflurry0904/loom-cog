"""Create order files and Chinese shop-floor documentation from the same build."""

from collections import Counter
from dataclasses import asdict
from pathlib import Path

from loom_cog import cots
from loom_cog.assemblies.stock import Beam, beams, cross_beam
from loom_cog.build import Build
from loom_cog.parts.deck_plate import stiffener_points, supports, vent_dimensions
from loom_cog.parts.phone_vise import released_engagement
from loom_cog.parts.wiring_kit import power_centres
from loom_cog.parts.z_head_carriage import Head
from loom_cog.specs import DEFAULT_PRINT, Specs

from .bundles import PETG, motor_checks
from .single import write_json, write_part


def cut_list(job: Build) -> list[Beam]:
    h = Head(job.cfg, job.process)
    neutral_y = job.cfg.frame.machine.work_area_mm.center[1]
    return beams(job.cfg) + [cross_beam(job.cfg, h.beam_y + neutral_y)]


def budget(job: Build) -> float:
    p = job.cfg.purchasing
    length = sum(b.length for b in cut_list(job)) / 1000
    return round(sum(r.count * r.unit_cny for r in p.lines) + p.extrusion_cny_per_m * length, 2)


def totals(job: Build) -> dict[str, float]:
    external = budget(job)
    gateway = job.cfg.purchasing.gateway
    return {
        "custom_cny": job.price,
        "hardware_cots_cny": external,
        "hardware_total_cny": round(job.price + external, 2),
        "with_gateway_cny": round(job.price + external + gateway.count * gateway.unit_cny, 2),
    }


ACRYLIC_WARNING = (
    "每颗固定螺钉配一只 M4 平垫圈（Ø9 mm），垫于亚克力底面与六角螺母之间。"
    "锁紧亚克力时务必垫平垫，切勿过度拧紧导致裂纹。"
)


def deck_spacer_height(cfg: Specs) -> float:
    z = cfg.frame.machine.levels_z_mm
    return z.deck_bottom_z - z.mid_rail_center_z - cfg.cots.extrusion_2020.width_mm / 2


def assembly_limits(cfg: Specs) -> str:
    """Use the same purchases, heights and limits in both shop documents."""
    v, f, c = cfg.vise, cfg.features, cfg.cots
    hw, wire, e = c.vise_hardware, c.harness, c.electronics
    width, height = vent_dimensions(cfg)
    psu, switch = power_centres(cfg)
    gap = switch - psu - (e.switch_mm[0] + e.psu_mm[0]) / 2
    loaded_z = f.pad_lift_mm - c.silicone_pad.compression_allowance_mm
    return f"""### 本批装配控制值（标称，单位 mm）

- 八窗统一为 {width:g} × {height:g}、R{f.vent_radius_mm:g}，按 {v.min_width_mm:g} × {v.min_height_mm:g} 最小机身定位，成品筋宽 ≥{f.acrylic_web_mm:g}。X 导键距机底 {v.x_key_positions_mm[0]:g}/{v.x_key_positions_mm[1]:g}，底板与压块成组更换。
- 底托硅胶压缩 {c.silicone_pad.compression_allowance_mm:g} 后机背高 {loaded_z:g}，固定座沉头凸耳高 {v.boss_height_mm:g}，标称净距 {loaded_z - v.boss_height_mm:g}。试装加载后复测，机背不得压到凸耳或螺钉。
- 16 只底座垫圈和 16 只压块顶置垫圈均为 Ø{hw.washer_outer_mm:g} × {hw.washer_thickness_mm:g}。压块用 M4×{hw.lock_length_mm:g}，松一圈 {hw.thread_pitch_mm:g} 后扣除 {hw.thread_loss_mm:g} 倒角和未攻通余量，标称有效啮合 {released_engagement(cfg):g}，实物须 ≥4。
- 手眼 PCB 与托盘之间装 4 根 M3 绝缘隔柱，外径 {c.hand_camera_uvc.spacer_outer_mm:g}，高 {c.hand_camera_uvc.standoff_mm:g}。检查背面贴片和 PH2.0 插座。
- 混装弹簧笔头有效顺应行程 ≥{v.min_stylus_compliance_mm:g}（{v.max_thickness_mm:g} − {v.min_thickness_mm:g} + 1），所选标称 {c.solenoid_actuator.stylus_compliance_mm:g}。逐台试触并测力。
- 电源与开关水平净距 {gap:g}，须 ≥{f.rack_terminal_gap_mm:g}，供端子、叉形压线端、护罩及工具使用。此项仅为机械净空，电气安全另行验收。
- 扁线仅在水平双半圆折返区段嵌入两段独立 {wire.strip_mm:g} mm 锰钢弹片，R{wire.fold_radius_mm:g} 表面弯曲应变 {wire.bend_strain:.3%}。垂直下落与转向段仅留柔性护套和导线，钢片在转向前收尾，禁止宽面死折。"""


def measuring(cfg: Specs, process: str = DEFAULT_PRINT) -> str:
    p, c = cfg.phone, cfg.cots
    u, b = p.usb_port_keepout, p.camera_bump_keepout
    s = c.solenoid_actuator
    hand, sentry = c.hand_camera_uvc, c.sentry_camera_4k
    bridge = c.y_bridge
    stack = cots.IdlerStack(cfg)
    idler, drive = c.gt2_idler_pulley, c.gt2_drive_pulley
    hw = c.vise_hardware
    stations = []
    for slot in cfg.frame.phone_slots.layout:
        phone = cfg.phone_for(slot)
        w = phone.body.width_mm
        h = phone.body.height_mm
        t = phone.body.thickness_mm
        stages = c.solenoid_actuator.stroke_mm + cfg.vise.min_thickness_mm - t
        stations.append(
            f"| {slot.slot_id} | {phone.model_id} | {w:g} × {h:g} × {t:g} | {slot.center_x_mm + cfg.vise.left:g} | {slot.center_y_mm - cfg.vise.bottom:g} | {stages:.2f} | {'实测' if phone.verified else '待测'} |"
        )
    rows = "\n".join(stations)
    motor = "\n".join(f"- [ ] **{note}**" for note in motor_checks(cfg, process))
    return f"""## 手机与虎钳放样

机控坐标单位 mm。实机先校准笔尖，触屏行程仅供限程和顺应性复核。

| 槽号 | 档案 | 宽 × 长 × 厚 | 左垫面 X | 底边 Y | 触屏行程 | 标记 |
|---|---|---|---:|---:|---:|---|
{rows}

{assembly_limits(cfg)}

## 下单前卡尺复核清单

尺寸单位 mm。下列数值是本次模型的输入。请记录型号、批次、测量人和日期。先改对应 YAML，再把实测项目的来源改成测量记录，确认后设 verified 为 true 并解除 verify_before_order 标记。

- [ ] **试片与五金**。按列试 M3、M4、M5。按行记录紧配孔、补偿孔与六角槽、宽松孔、腰孔。核对真实头径、头高、螺母对边与厚度，验证垫圈和扳手操作空间，再更新 processes.yaml。
- [ ] **型材与板材**。量 2020 槽口、深度、槽唇、T 母可用啮合深度和实际外宽。核对下料直角度、梁距、台面板厚与平面度。四只脚座标称受载高 {c.frame_foot.installed_height_mm:g}，核对端面接口、平稳性及电控架底部离桌间隙。确认垫片压缩后仍有净空，按叠厚重新选螺钉长度。
- [ ] **八台手机逐台量**。默认 {p.model_id}，外廓 {p.body.width_mm:g} × {p.body.height_mm:g} × {p.body.thickness_mm:g}，圆角 R{p.body.corner_radius_mm:g}。核对屏幕四边、各键起止与凸出、保护膜和壳。背摄距左/上 {b.from_left_mm:g}/{b.from_top_mm:g}，占地 {b.width_mm:g} × {b.height_mm:g}，凸出 {b.protrusion_mm:g}。检查六托点受力和背部风道。
- [ ] **虎钳**。核对预弯头宽度和下穿距离、镜组距左右边的小余量、按键禁区与 24–114 mm 窗口。复核两颗沉头螺钉、导向凸键、内六角头（Ø{hw.knob_diameter_mm:g} × {hw.knob_depth_mm:g}）与 T 母（方颈边长 {hw.neck_width_mm:g}、高 {hw.neck_height_mm:g}，肩部 {hw.foot_width_mm:g} × {hw.foot_length_mm:g} × {hw.foot_thickness_mm:g}，长边跨槽）。核对肩面跨槽宽度、螺纹啮合和松一圈的防转效果。实装最高点不得超过 9.5 mm。
- [ ] **固定底座防裂**。{ACRYLIC_WARNING} 试装后复核螺母有效啮合。
- [ ] **弯头**。USB-C 中心横偏 {u.offset_from_center_x_mm:g}，插头 {u.plug_width_mm:g} × {u.plug_thickness_mm:g}，向前伸出 {u.elbow_reach_mm:g}，总路径 {u.plug_and_bend_length_mm:g}。带线实插，核对向背面转折方向和下穿包络。
{motor}
- [ ] **运动**。MGN12H 孔距 {c.linear_rail_mgn12h.hole_pitch_x_mm:g} × {c.linear_rail_mgn12h.hole_pitch_y_mm:g}，核对滑块与导轨装好后的总高、偏心和有效行程。端座包络 {bridge.width_mm:g} × {bridge.depth_mm:g} × {bridge.height_mm:g}，内移 {bridge.inboard_mm:g}。核对端座承台、转向轮高度、GT2 压条孔距和皮带路径。电机孔距 {c.stepper_nema17.mounting_pitch_mm:g}，止口 Ø{c.stepper_nema17.pilot_boss_diameter_mm:g}，复核轴径、轴长、带轮、惰轮孔和隔套。
- [ ] **带轮叠高**。同步轮 Ø{drive.outer_diameter_mm:g} × {drive.total_height_mm:g}，内孔 {drive.bore_diameter_mm:g}，带中心距轮底 {drive.belt_centre_from_base_mm:g}。惰轮 Ø{idler.outer_flange_diameter_mm:g} × {idler.total_height_mm:g}，孔径 {idler.bore_diameter_mm:g}。核对 M5 × {idler.axle_length_mm:g} 轴光杆段、锁母有效啮合、下垫 {idler.washer_thickness_mm:g}、底隔套 {stack.base:g}、层间隔套 {stack.between:g}、顶垫 {idler.top_shim_mm:g}。检查 Ø{idler.sleeve_outer_mm:g} 隔套只抵住轴承内圈，手转无卡滞，两层带中心距 {2 * cfg.frame.machine.motion.belt_half_pitch_mm:g}。
- [ ] **执行器**。{s.body_width_mm:g} × {s.body_depth_mm:g} × {s.body_height_mm:g}，背孔横距 {s.mounting_hole_pitch_mm:g}，核对孔向、孔深、杆径、断电伸长 {s.stylus_total_extension_mm:g}、有效行程 {s.stroke_mm:g}、软头直径及受压变形。
- [ ] **相机**。手眼板 {hand.pcb_width_mm:g} × {hand.pcb_height_mm:g} × {hand.pcb_thickness_mm:g}，哨兵含隔柱包络 {sentry.body_width_mm:g} × {sentry.body_depth_mm:g} × {sentry.body_height_mm:g}。孔距 {hand.mounting_hole_pitch_mm:g}/{sentry.mounting_hole_pitch_mm:g}，核对安装螺纹、镜筒外径与伸出、背面元件、插线空间。另用标定板实拍有效视场、畸变、焦距与工作距离，确认哨兵水平半角 {sentry.fov_half_angle_deg:g}° 和 16∶9 裁切。
- [ ] **电控与布线**。按 electronics 逐项复测电源、带插头板卡和绝缘隔柱。量右端座侧牙孔距、12 × 4 扁线、锰钢弹片最小允许动态弯曲半径及各段余长。核对下穿线外径，确认扎带受力处没有拉扯排针。开放挂架需另核端子防护、接地、绝缘、供电容量与温升。

本批待复核项（含当前八槽在用手机）为 {", ".join(cfg.verify_before_order) or "无"}。

未引用归档模板为 {", ".join(cfg.archived_phones) or "无"}。切换档案后须重新校验。
"""


def bom(job: Build) -> str:
    cfg = job.cfg
    process = cfg.processes[job.process]
    minimum = process.min_order_price_cny
    pricing = (
        f"单件最低价 ¥{minimum:g}，按单件取高后四舍五入到分。"
        if minimum
        else "无单件最低价，按未舍入数据合计。"
    )
    if process.price_cny_per_g is not None:
        pricing = (
            f"{process.display_name} 按实体净体积 × {process.density_g_per_cm3:g} g/cm³ 折重，"
            f"费率 ¥{process.price_cny_per_g:g}/g。{pricing}"
            "未扣填充空隙，实际克重以含支撑的切片为准。"
        )
    else:
        pricing = f"{process.display_name} 费率 ¥{process.price_cny_per_cm2}/cm²。{pricing}"
    lines = [
        "# Loom Cog · 加工与采购清单",
        "",
        "**标称打样版，verified: false。** 卡尺复测、试片及单槽试装通过后确认批次。"
        if cfg.verify_before_order
        else "**配置项均已实测，verified: true。** 试片及单槽试装通过后确认批次。",
        "",
        "## 定制件",
        "",
        "打印上传 STEP，3MF 为同件备选。底板交付 1∶1 毫米 DXF，3 mm 哑光磨砂黑亚克力激光切割，成品筋宽 ≥6 mm。",
        "",
        PETG if process.color_hint == "matte_petg_black" else process.display_name,
        "",
        "| 品名 | 工艺 | 件数 | 单重 g | 单价 元 | 小计 元 | 上传文件 |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    hardware: Counter[str] = Counter()
    for key, part in job.parts.items():
        r = job.reports[key]
        stock = cfg.processes[part.process]
        ext = "dxf" if stock.category == "sheet_cut" else "step"
        n = job.count(key)
        lines.append(
            f"| {part.display_name} | {stock.display_name} | {n} | {r.mass_g:.2f} | "
            f"{r.unit_price_cny:.4f} | {n * r.unit_price_cny:.2f} | [{key}.{ext}]({key}/{key}.{ext}) |"
        )
        for item, count in part.hardware.items():
            hardware[item] += n * count
    lines.extend(
        [
            "",
            (
                f"**本包定制小计 {job.price:.2f} 元，净重 {job.mass:.2f} g。** "
                f"打印 CAD 实体折重 {job.print_mass:.3f} g。板材按矩形毛坯面积计价。"
                f"{pricing}"
            ),
            "",
        ]
    )
    if job.assembly:
        bore = cfg.cots.fasteners["m5"].clearance_hole_mm
        count = len(supports(cfg)) + len(stiffener_points(cfg))
        hardware[f"{deck_spacer_height(cfg):g} mm 硬垫隔套 Ø12 / Ø{bore:g}"] = count
        lengths = Counter(beam.length for beam in cut_list(job))
        length = sum(size * n for size, n in lengths.items()) / 1000
        lines.extend(
            [
                "## 2020 下料单",
                "",
                "| 长度 mm | 根数 | 用途（对应 assembly.json） |",
                "|---:|---:|---|",
            ]
        )
        for size, n in sorted(lengths.items()):
            names = "、".join(b.name for b in cut_list(job) if b.length == size)
            lines.append(f"| {size:g} | {n} | {names} |")
        lines.extend(
            [
                "",
                f"净长 {length:.3f} m，另计锯缝与修端。建议供应商定尺切割。",
                "",
                "## 标准件与预算假设",
                "",
                (
                    "下列单价来自 purchasing.yaml 的预算占位值，未询价。手机、运输、返工、工时及加工附加费另计。"
                    "五金与传动套包已含下方展开项，勿重复计价。"
                ),
                "",
                "| 采购项目 | 数量 | 假设单价 元 | 金额 元 |",
                "|---|---:|---:|---:|",
                f"| 2020 型材 | {length:.3f} m | {cfg.purchasing.extrusion_cny_per_m:.2f} | {length * cfg.purchasing.extrusion_cny_per_m:.2f} |",
            ]
        )
        for entry in cfg.purchasing.lines:
            lines.append(
                f"| {entry.name} | {entry.count} | {entry.unit_cny:.2f} | {entry.count * entry.unit_cny:.2f} |"
            )
        gateway = cfg.purchasing.gateway
        lines.extend(
            [
                "",
                "## 独立列示内置边缘网关",
                "",
                f"{gateway.name} × {gateway.count}，共 {gateway.count * gateway.unit_cny:.2f} 元。运行 loom-gateway、双摄推流及 BLE 手机电量和电池温度接收。供电按 loom-spark 八路通断设计，未测试固件与电气性能。",
                "",
                "## 整机预算（元）",
                "",
                "| 项目 | 金额 |",
                "|---|---:|",
            ]
        )
        for label, value in zip(
            ("定制件小计", "纯硬件外购小计", "纯硬件整机总计", "含内置边缘网关完整落地总价"),
            totals(job).values(),
            strict=True,
        ):
            lines.append(f"| {label} | {value:.2f} |")
        lines.extend(["", "预算已含试片。所有金额均为估价。", ""])
    lines.extend(["## 随件五金展开", "", "| 规格与套件 | 件 / 套 |", "|---|---:|"])
    lines.extend(f"| {item} | {n} |" for item, n in sorted(hardware.items()))
    pads: Counter[tuple[str, str, str]] = Counter()
    for key, part in job.parts.items():
        if part.anchor != "slot":
            continue
        for label, insert in part.inserts.items():
            if not label.startswith("pad_"):
                continue
            dims = sorted(round(v, 4) for v in insert.bounding_box().size)
            use = {"back": "底托", "side": "侧挡", "stop": "底挡", "top": "顶挡"}[
                label.split("_")[1]
            ]
            pads[part.display_name, use, f"{dims[2]:g} × {dims[1]:g}"] += job.count(key)
    if pads:
        lines.extend(
            [
                "",
                "## 夹具自粘垫裁切",
                "",
                f"厚度 {cfg.cots.silicone_pad.thickness_mm:g} mm，含背胶。以下为五金表中自粘垫的分配。先试一槽，贴合后测背面标高和镜头净空。",
                "",
                "| 零件 | 位置 | 长 × 宽 mm | 片数 |",
                "|---|---|---:|---:|",
            ]
        )
        lines.extend(f"| {name} | {use} | {size} | {n} |" for (name, use, size), n in pads.items())
    return "\n".join([*lines, "", measuring(cfg, job.process)])


def manufacture(folder: Path, job: Build) -> None:
    from .guide import guide

    folder.mkdir(parents=True, exist_ok=True)
    records = []
    for key, part in job.parts.items():
        report = job.reports[key]
        write_part(folder, part, report, job.cfg, job.count(key))
        records.append(
            {
                "part_id": key,
                "quantity": job.count(key),
                "manifest": f"{key}/manifest.json",
                "process": part.process,
                "display_name": part.display_name,
                **asdict(report),
            }
        )
    if job.assembly:
        write_json(
            folder / "assembly.json",
            {
                "frame": "CAD mm, deck top Z=0, rear +Y",
                "reference_pose": {
                    "stylus_xy_mm": job.cfg.frame.machine.work_area_mm.center,
                    "tip": "retracted",
                    "solid_count": len(job.scene),
                    "volume_mm3": sum(s.volume for s in job.scene.values()),
                },
                "beams": [asdict(beam) for beam in cut_list(job)],
                "mounts": {
                    key: [asdict(m) for m in group] for key, group in job.placements.items()
                },
                "checks": asdict(job.assembly),
            },
        )
    (folder / "MASTER_BOM.md").write_text(bom(job), encoding="utf8")
    (folder / "ASSEMBLY_GUIDE.md").write_text(guide(job), encoding="utf8")
    write_json(
        folder / "manifest.json",
        {
            "generated_by": "loom-cog",
            "unit": "mm",
            "parts": records,
            "custom_total_cny": job.price,
            "custom_mass_g": job.mass,
            "print_solid_mass_g": job.print_mass,
            "budget": totals(job) if job.assembly else None,
            "cots_allowance_cny": budget(job) if job.assembly else None,
            "verify_before_order": list(job.cfg.verify_before_order),
            "archived_phone_templates": job.cfg.archived_phones,
            "assembly_report": "assembly.json" if job.assembly else None,
        },
    )
