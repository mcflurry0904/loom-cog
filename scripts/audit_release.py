"""Audit the actual output folder as a downstream consumer, not the test fixtures."""

import argparse
import json
from collections import Counter, defaultdict
from math import pi, radians
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import build123d as b
import ezdxf
import numpy as np
import trimesh
from PIL import Image
from py_lib3mf import Lib3MF

from loom_cog.assemblies.layout import layout
from loom_cog.exporters.twin import BOUND_TOLERANCE_MM
from loom_cog.parts import GROUPS
from loom_cog.specs import SPECS, load_specs


def demand(condition, label):
    if not condition:
        raise ValueError(f"Release audit failed: {label}")


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def coverage():
    results = read(Path("workspace/coverage.json"))
    output = {}
    for section in ("specs", "primitives", "cots", "checks", "exporters"):
        rows = [
            entry["summary"]
            for path, entry in results["files"].items()
            if section in path.replace("\\", "/").split("/") or Path(path).stem == section
        ]
        total = sum(s["num_statements"] for s in rows)
        hits = sum(s["covered_lines"] for s in rows)
        demand(total and hits >= 0.85 * total, f"coverage {section} {hits}/{total}")
        output[section] = [hits, total]
        print(f"{section:12} {hits}/{total} ({100 * hits / total:.2f}%)")
    return output


def check_print(path, volume, wrapper):
    model = wrapper.CreateModel()
    reader = model.QueryReader("3mf")
    reader.SetStrictModeActive(True)
    reader.ReadFromFile(str(path.resolve()))
    demand(
        reader.GetWarningCount() == 0 and model.GetUnit() == Lib3MF.ModelUnit.MilliMeter, path.name
    )
    objects = model.GetMeshObjects()
    demand(model.GetBuildItems().Count() == objects.Count() == 1 and objects.MoveNext(), path.name)
    obj = objects.GetCurrentMeshObject()
    demand(obj.IsValid() and obj.IsManifoldAndOriented() and obj.GetTriangleCount() > 0, path.name)
    with ZipFile(path) as archive:
        demand(archive.testzip() is None, path.name)
        xml = ElementTree.fromstring(archive.read("3D/3dmodel.model"))
    demand(xml.get("unit", "millimeter") == "millimeter", path.name)
    mesh = trimesh.Trimesh(
        [[float(p.attrib[k]) for k in ("x", "y", "z")] for p in xml.iterfind(".//{*}vertex")],
        [[int(t.attrib[k]) for k in ("v1", "v2", "v3")] for t in xml.iterfind(".//{*}triangle")],
    )
    demand(
        mesh.is_volume and mesh.body_count == 1 and np.isclose(mesh.volume, volume, rtol=0.002),
        path.name,
    )


def profile_area(sheet):
    """Compute net DXF area analytically for one outer wire and its through cuts.

    LINE and ARC entities are unordered. Stitch their endpoints and integrate
    (x dy - y dx) / 2 with each edge's actual traversal direction.
    """
    areas = []
    edges = []
    graph = defaultdict(list)
    for e in sheet.modelspace():
        if e.dxftype() == "CIRCLE":
            areas.append(pi * e.dxf.radius**2)
            continue
        demand(e.dxftype() in {"ARC", "LINE"}, "unsupported cutting entity")
        if e.dxftype() == "LINE":
            a, b = e.dxf.start, e.dxf.end
            integral = (a.x * b.y - a.y * b.x) / 2
        else:
            a, b = e.start_point, e.end_point
            c = e.dxf.center
            delta = radians((e.dxf.end_angle - e.dxf.start_angle) % 360)
            demand(delta > 0 and e.dxf.extrusion.z == 1, "unsupported cutting arc")
            integral = (c.x * (b.y - a.y) - c.y * (b.x - a.x) + e.dxf.radius**2 * delta) / 2
        a, b = ((round(v.x, 6), round(v.y, 6)) for v in (a, b))
        demand(a != b, "zero length profile edge")
        graph[a].append(len(edges))
        graph[b].append(len(edges))
        edges.append((a, b, integral))
    demand(edges and all(len(adj) == 2 for adj in graph.values()), "open or branched cutting path")
    unseen = set(range(len(edges)))
    while unseen:
        start = point = edges[next(iter(unseen))][0]
        signed = 0.0
        while True:
            idx = next(k for k in graph[point] if k in unseen)
            unseen.remove(idx)
            x, y, value = edges[idx]
            signed += value if point == x else -value
            point = y if point == x else x
            if point == start:
                break
        areas.append(abs(signed))
    return len(areas), 2 * max(areas) - sum(areas)


def audit(root, specs=SPECS):
    cfg = load_specs(specs)
    wrapper = Lib3MF.Wrapper(str(Path(Lib3MF.__file__).parent / "lib3mf"))
    factory = root / "manufacture"
    twin = root / "twin"
    order = read(factory / "manifest.json")
    scene = read(twin / "manifest.json")
    process = scene["process"]
    demand(process in cfg.processes and cfg.processes[process].category == "3d_print", "process")
    installed = layout(cfg, process)
    expected = {name for group in GROUPS.values() for name in group}
    demand(
        len(order["parts"]) == len(expected) and {p["part_id"] for p in order["parts"]} == expected,
        "SKU list",
    )
    demand(
        scene["up_axis"] == "Y" and scene["unit"] == "mm" and scene["schema_version"] == "2.0.0",
        "axes",
    )
    slot = scene["anchor_bindings"]["slot"]
    rules = slot["clamp_kinematics"]
    sizes = {s["slot_id"]: s["body_size_mm"] for s in slot["stations"]}
    for station, record in zip(cfg.frame.phone_slots.layout, slot["stations"], strict=True):
        body = cfg.phone_for(station).body
        demand(
            sizes[station.slot_id] == [body.width_mm, body.height_mm, body.thickness_mm]
            and record["position_mm"] == [station.center_x_mm, 0, station.center_y_mm],
            "station and phone",
        )
    demand(
        not np.any(rules["phone_vise_base"]["offset_mm"])
        and not np.any(rules["phone_vise_base"]["coefficients"]),
        "permanent base",
    )
    demand({f.stem for f in twin.glob("*.glb")} == set(installed), "stale assets")
    demand({f.name for f in factory.iterdir() if f.is_dir()} == expected, "stale SKUs")
    wiring = scene["wiring"]
    demand(
        len(wiring["charging_cables"]) == 8
        and len(wiring["motor_cables"]) == 2
        and len(wiring["umbilical_flat"]["folds"]) == 2
        and wiring["sentry_cable"]["points_mm"],
        "wiring routes",
    )
    demand(
        scene["drivetrain"]["guides"]["length_mm"] == cfg.cots.linear_rail_mgn12h.guide_length_mm,
        "guides",
    )
    feed = wiring["umbilical_flat"]
    demand(
        feed["strip_mm"] == cfg.cots.harness.strip_mm
        and feed["strip_bend_strain"] == cfg.cots.harness.bend_strain
        and feed["strip_point_ranges"]
        == [[a - 1, b + 1] for a, b in (fold["tangent_indices"] for fold in feed["folds"])],
        "spring strip",
    )
    for part in scene["parts"]:
        if part["anchor"] != "slot":
            continue
        rule = rules[part["part_id"]]
        for obj in part["instances"]:
            point = (
                np.array(rule["offset_mm"]) + np.array(rule["coefficients"]) @ sizes[obj["slot_id"]]
            )
            demand(np.allclose(point, obj["position_mm"], atol=1e-6, rtol=0), "vise kinematics")
    cam = cfg.cots.hand_camera_uvc
    offset = np.array(scene["optics"]["hand_cam_mount_face_carriage_mm"]) - np.array(
        scene["optics"]["hand_carriage_mm"]
    )
    demand(
        scene["optics"]["hand_cam_standoff_mm"] == cam.standoff_mm
        and np.allclose(
            offset, [0, cam.lens_protrusion_mm + cam.pcb_thickness_mm + cam.standoff_mm, 0]
        ),
        "camera seating",
    )
    demand({p["part_id"] for p in scene["parts"]} == installed.keys(), "GLB index")
    demand(
        all((factory / file).stat().st_size for file in ("MASTER_BOM.md", "ASSEMBLY_GUIDE.md")),
        "documents",
    )
    details = read(factory / "assembly.json")
    assembly = details["checks"]
    demand(
        assembly["travel_mm"]["rear clearance"] >= 12
        and assembly["travel_mm"]["MGN12H sweep to mast"] >= 40
        and assembly["travel_mm"]["rack to bench"] > 0
        and assembly["travel_mm"]["vise max Z"] <= 9.5
        and assembly["travel_mm"]["vise to thin glass"] >= 2.4 - 1e-6
        and min(
            assembly["travel_mm"][f"{s.slot_id} release margin"]
            for s in cfg.frame.phone_slots.layout
        )
        >= 5.0
        and assembly["travel_mm"]["PSU to switch"] >= cfg.features.rack_terminal_gap_mm
        and all(
            assembly["seats_mm"][f"hand spacer {i} on {face}"] <= 1e-6
            for i in range(4)
            for face in ("tray", "PCB")
        ),
        "swept clearances",
    )
    reference = details["reference_pose"]
    with Image.open(root / "review" / "assembly.png") as im:
        im.verify()
    study = b.import_step(root / "review" / "assembly_reference.step")
    demand(
        study.is_valid()
        and len(study.solids()) == reference["solid_count"]
        and np.isclose(sum(s.volume for s in study.solids()), reference["volume_mm3"], rtol=1e-6),
        "neutral assembly",
    )
    demand(
        max(assembly["booleans_mm3"].values()) <= 1e-6
        and max(assembly["seats_mm"].values()) <= 1e-5
        and max(assembly["alignment_mm"].values()) <= 0.05,
        "assembly",
    )
    cost = 0
    mass = 0
    boxes = {}
    shops = {"00_coupon": [], "01_print": [], "02_sheet": []}
    for item in order["parts"]:
        key = item["part_id"]
        folder = factory / key
        note = read(folder / "manifest.json")
        demand(
            note["process"] == item["process"]
            and (key == "deck_plate" or item["process"] == process),
            "manufacturing process",
        )
        demand(
            note["quantity"] == len(installed.get(key, [None])) and note["inspection"] == "pass",
            key,
        )
        demand(max(note["intersections_mm3"].values(), default=0) <= 1e-6, key)
        cost += note["quantity"] * note["unit_price_cny"]
        mass += note["quantity"] * note["mass_g"]
        with Image.open(folder / "inspection.png") as im:
            im.verify()
        step = folder / (key + ".step")
        cad = b.import_step(step)
        demand(
            cad.is_valid()
            and len(cad.solids()) == 1
            and np.isclose(cad.volume, note["volume_mm3"], rtol=1e-6),
            key,
        )
        box = cad.bounding_box()
        boxes[key] = np.array(
            [[box.min.X, box.min.Z, -box.max.Y], [box.max.X, box.max.Z, -box.min.Y]]
        )
        if key == "deck_plate":
            from loom_cog.checks import minimum_ligament

            demand(
                abs(
                    minimum_ligament(cad.faces().sort_by(b.Axis.Z)[-1], cfg.features.acrylic_web_mm)
                    - note["walls_mm"]["minimum ligament"]
                )
                < 1e-6,
                "acrylic web",
            )
            drawing = folder / (key + ".dxf")
            sheet = ezdxf.readfile(drawing)
            demand(
                sheet.units == 4 and not sheet.audit().has_errors and len(sheet.modelspace()) > 0,
                "DXF",
            )
            loops, net = profile_area(sheet)
            top = cad.faces().sort_by(b.Axis.Z)[-1]
            demand(
                loops == len(top.wires()) == note["expected_inner_wires"] + 1
                and abs(net * box.size.Z - cad.volume) < 1e-4,
                "DXF vs STEP",
            )
            shops["02_sheet"].append(drawing)
        else:
            check_print(folder / (key + ".3mf"), cad.volume, wrapper)
            shops["01_print"].append(step)
            if key not in installed:
                shops["00_coupon"].append(step)
    demand(
        round(cost, 2) == order["custom_total_cny"] and abs(mass - order["custom_mass_g"]) < 1e-6,
        "totals",
    )
    for name, files in shops.items():
        with ZipFile(root / "orders" / (name + ".zip")) as pkg:
            demand(set(pkg.namelist()) == {"ORDER.txt", *(f.name for f in files)}, name)
            demand(
                pkg.testzip() is None and all(pkg.read(f.name) == f.read_bytes() for f in files),
                name,
            )
    errors = []
    counts = Counter()
    with ZipFile(root / "twin.zip") as package:
        demand(
            package.testzip() is None
            and package.read("manifest.json") == (twin / "manifest.json").read_bytes(),
            "twin archive",
        )
        demand(len(package.namelist()) == len(installed) + 1, "twin ZIP contents")
        for part in scene["parts"]:
            key = part["part_id"]
            path = twin / part["glb_path"]
            demand(path.read_bytes() == package.read(path.name), key)
            mesh = trimesh.load_mesh(path)
            errors.append(float(np.abs(mesh.bounds - boxes[key]).max()))
            demand(
                mesh.is_volume
                and len(mesh.faces) == part["triangle_count"]
                and errors[-1] <= BOUND_TOLERANCE_MM,
                key,
            )
            demand(len(part["instances"]) == len(installed[key]), key)
            counts[part["anchor"]] += len(part["instances"])
    demand(set(counts) == {"frame", "carriage", "slot"}, "anchors")
    return {
        "sku_count": len(expected),
        "custom_cny": round(cost, 2),
        "mass_g": mass,
        "max_step_glb_bound_error_mm": max(errors),
        "instances": counts,
        "assembly_intersections": len(assembly["booleans_mm3"]),
        "seats": len(assembly["seats_mm"]),
        "review_solids": reference["solid_count"],
        "dxf_closed_loops": loops,
        "dxf_net_area_mm2": net,
        "strict_3mf_count": len(shops["01_print"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--specs", type=Path, default=SPECS)
    parser.add_argument("--root", type=Path, default=Path("dist"))
    args = parser.parse_args()
    result = audit(args.root, args.specs)
    result["coverage"] = coverage()
    data = json.dumps(result, indent=2)
    Path("workspace/release-audit.json").write_text(data + "\n", encoding="utf8")
    print(data)
