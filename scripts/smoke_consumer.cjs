// Optional integration check. Compile the installed consumer to memory only.
// No Vite server, generated files, npm install, or writes in the frontend checkout.
const path = require("node:path");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const frontend = path.resolve(process.argv[2] || "../virtual-loom-3d/frontend");
const twin = path.resolve(process.argv[3] || "dist/twin");
const esbuild = require(path.join(frontend, "node_modules/esbuild"));
const bundle = esbuild.buildSync({
  stdin: {
    contents: `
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
const { CogOverlayManager, GantryBuilder, PhoneSlotMesh, Vector3, Box3 } = consumer.exports;
const canvas = new Proxy({}, {get: () => () => {}});
globalThis.document = {createElement: () => ({ getContext: () => canvas })};
const manifest = JSON.parse(fs.readFileSync(path.join(twin, "manifest.json"), "utf8"));
const assets = new Set(manifest.parts.map(p => p.glb_path));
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
    const [w, h] = body_size_mm;
    return [slot_id, new PhoneSlotMesh({
      slot_id, station_mm: [x,z], physical_size_mm: body_size_mm, mock_mode: "target_grid",
      finish: "#383838", corner_radius_mm: 5, cutout: "pill", bezel_mm: [2,2,2,2],
      screen_resolution: [1080,2400], pose: {center_mm: [x-40+w/2,z+86-h/2], yaw_deg: 0},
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
    assert.deepEqual(head.getWorldPosition(new Vector3()).toArray(), [x,146,z]);
    const face = gantry.root.getObjectByName("hand_cam_bracket_1");
    assert(Math.abs(new Box3().setFromObject(face).min.y-101.6) < 0.001);
  }
  for (const {slot_id,body_size_mm} of stations) {
    const jaw = gantry.root.getObjectByName("phone_vise_jaw_x_"+slot_id);
    assert.equal(jaw.position.x, body_size_mm[0]-40);
    const phone = phones.get(slot_id);
    phones.delete(slot_id);
    overlay.sync();
    assert.equal(jaw.position.x,42);
    phones.set(slot_id,phone);
    overlay.sync();
    assert.equal(jaw.position.x, body_size_mm[0]-40);
  }
  overlay.dispose();
  gantry.dispose();
  for (const phone of phones.values()) phone.dispose();
}
(async () => {
  await smoke();
  await smoke();
  assert.equal(hits, 2*assets.size);
  console.log("Two clean loads, all GLBs, camera face, head travel and vise rebind passed.");
})().catch(err => {console.error(err); process.exitCode = 1;});
