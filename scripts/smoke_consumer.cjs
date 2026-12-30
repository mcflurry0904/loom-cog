// Optional integration check. Compile the installed consumer to memory only.
// No Vite server, generated files, npm install, or writes in the frontend checkout.
const path = require("node:path");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const args = process.argv.slice(2);
const assetsOnly = args.includes("--assets-only");
const [frontendRoot, twinRoot] = args.filter(arg => arg !== "--assets-only");
const frontend = path.resolve(frontendRoot || "../virtual-loom-3d/frontend");
const twin = path.resolve(twinRoot || "dist/twin");
const esbuild = require(path.join(frontend, "node_modules/esbuild"));
const bundle = esbuild.buildSync({
  stdin: {
    contents: assetsOnly ? `
      export { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
      export { Vector3, Box3 } from "three";
    ` : `
      export { CogOverlayManager } from "./src/scene/CogOverlayManager";
      export { GantryBuilder } from "./src/scene/GantryBuilder";
      export { PhoneSlotMesh } from "./src/scene/PhoneSlotMesh";
      export { Vector3, Box3 } from "three";
    `,
    resolveDir: frontend, loader: "ts",
  },
  bundle: true, write: false, platform: "node", format: "cjs",
});
const consumer = { exports: {} };
new Function("module", "exports", "require", bundle.outputFiles[0].text)(
  consumer, consumer.exports, require,
);
const { CogOverlayManager, GantryBuilder, PhoneSlotMesh, Vector3, Box3, GLTFLoader } = consumer.exports;
const canvas = new Proxy({}, {get: () => () => {}});
globalThis.document = {createElement: () => ({ getContext: () => canvas })};
const manifest = JSON.parse(fs.readFileSync(path.join(twin, "manifest.json"), "utf8"));
const assets = new Set(manifest.parts.map(p => p.glb_path));
const rules = manifest.anchor_bindings.slot.clamp_kinematics;
const carriage = manifest.anchor_bindings.carriage.offset_from_state_tick_mm;
const localPoint = (rule, size) => rule.coefficients.map((row, i) =>
  row.reduce((sum, coeff, j) => sum + coeff * size[j], rule.offset_mm[i]));

// The root flange extends below the tray. Measure the largest downward-facing
// horizontal plane in the loaded mesh, just as the CAD exporter measures the B-Rep.
function checkTray(bracket, origin) {
  const planes = new Map();
  bracket.traverse(mesh => {
    if (!mesh.isMesh) return;
    const positions = mesh.geometry.getAttribute("position");
    const indices = mesh.geometry.index;
    const vertex = i => new Vector3()
      .fromBufferAttribute(positions, indices ? indices.getX(i) : i)
      .applyMatrix4(mesh.matrixWorld);
    const count = indices ? indices.count : positions.count;
    for (let i = 0; i < count; i += 3) {
      const a = vertex(i), b = vertex(i + 1), c = vertex(i + 2);
      if (Math.abs(a.y - b.y) > 1e-5 || Math.abs(a.y - c.y) > 1e-5) continue;
      const twiceArea = (b.x - a.x)*(c.z - a.z) - (b.z - a.z)*(c.x - a.x);
      if (twiceArea <= 0) continue;
      const key = a.y.toFixed(4);
      const plane = planes.get(key) ?? {area: 0, box: new Box3()};
      plane.area += twiceArea / 2;
      plane.box.expandByPoint(a).expandByPoint(b).expandByPoint(c);
      planes.set(key, plane);
    }
  });
  const [tray] = [...planes.values()].sort((a,b) => b.area - a.area);
  assert(tray, "missing hand camera tray");
  const optics = manifest.optics;
  const mount = new Vector3(...optics.hand_cam_mount_face_carriage_mm).add(origin);
  assert(tray.box.distanceToPoint(mount) < 0.001, "hand camera mounting face");
  const lens = new Vector3(...optics.hand_carriage_mm).add(origin);
  assert(optics.hand_cam_standoff_mm > 0 && mount.y - lens.y > optics.hand_cam_standoff_mm);
  assert(Math.hypot(mount.x - lens.x, mount.z - lens.z) < 0.001);
}

// Read the actual exported meshes independently of the installed overlay's
// hardware assumptions. This mode never substitutes for a consumer load.
async function checkAssets() {
  const loader = new GLTFLoader();
  let checkedTray = false;
  for (const {glb_path, part_id, bbox_mm} of manifest.parts) {
    assert.equal(path.basename(glb_path), glb_path);
    const data = fs.readFileSync(path.join(twin, glb_path));
    const {scene} = await loader.parseAsync(
      data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength), "",
    );
    scene.updateMatrixWorld(true);
    const box = new Box3().setFromObject(scene);
    for (const end of ["min", "max"]) {
      assert(box[end].distanceTo(new Vector3(...bbox_mm[end])) < 0.001, part_id);
    }
    if (part_id === "hand_cam_bracket") {
      checkTray(scene, new Vector3());
      checkedTray = true;
    }
  }
  assert(checkedTray, "missing hand camera bracket");
  console.log(`Three.js checked ${assets.size} GLB bounds and the tray plane. Overlay not loaded.`);
}

let hits = 0;
globalThis.fetch = async url => {
  if (url === "/api/cog/manifest") return Response.json({...manifest, available: true});
  const name = decodeURIComponent(url.split("/").pop());
  assert(assets.has(name) && path.basename(name) === name);
  hits++;
  return new Response(fs.readFileSync(path.join(twin, name)));
};

async function smoke() {
  const gantry = new GantryBuilder({x_min: 0, x_max: 400, y_min: 0, y_max: 400});
  const stations = manifest.anchor_bindings.slot.stations;
  const phones = new Map(stations.map(({slot_id, body_size_mm, position_mm}) => {
    const [x, , z] = position_mm;
    const [cx, , cz] = localPoint(rules.phone_center, body_size_mm);
    return [slot_id, new PhoneSlotMesh({
      slot_id, station_mm: [x,z], physical_size_mm: body_size_mm, mock_mode: "target_grid",
      finish: "#383838", corner_radius_mm: 5, cutout: "pill", bezel_mm: [2,2,2,2],
      screen_resolution: [1080,2400], pose: {center_mm: [x+cx,z+cz], yaw_deg: 0},
    })];
  }));
  const overlay = new CogOverlayManager(gantry, phones);
  await overlay.load();
  assert(overlay.frameBounds && !overlay.frameBounds.isEmpty());
  for (const {instances} of manifest.parts) {
    for (const {instance_id} of instances) assert(gantry.root.getObjectByName(instance_id), instance_id);
  }
  for (const [x,z] of [[0,0],[200,200],[400,400]]) {
    gantry.updatePose(x,z,false);
    overlay.sync();
    gantry.root.updateMatrixWorld(true);
    const head = gantry.root.getObjectByName("umbilical_anchor_1");
    const origin = new Vector3(...carriage).add(new Vector3(x,0,z));
    assert.deepEqual(head.getWorldPosition(new Vector3()).toArray(), origin.toArray());
    const face = gantry.root.getObjectByName("hand_cam_bracket_1");
    checkTray(face, origin);
  }
  for (const {slot_id,body_size_mm} of stations) {
    const jaw = gantry.root.getObjectByName("phone_vise_jaw_x_"+slot_id);
    const closed = localPoint(rules.phone_vise_jaw_x, body_size_mm);
    assert.deepEqual(jaw.position.toArray(), closed);
    const phone = phones.get(slot_id);
    phones.delete(slot_id);
    overlay.sync();
    assert.deepEqual(jaw.position.toArray(), localPoint(rules.fully_open.phone_vise_jaw_x, body_size_mm));
    phones.set(slot_id,phone);
    overlay.sync();
    assert.deepEqual(jaw.position.toArray(), closed);
  }
  overlay.dispose();
  gantry.dispose();
  for (const phone of phones.values()) phone.dispose();
}
(async () => {
  if (assetsOnly) return checkAssets();
  await smoke();
  await smoke();
  assert.equal(hits, 2*assets.size);
  console.log("Two clean loads, all GLBs, camera face, head travel and vise rebind passed.");
})().catch(err => {console.error(err); process.exitCode = 1;});
