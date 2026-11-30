// The Preview scene: the Part as it will sit on the printer. For looking at, never evidence.
//
// Everything here is in millimetres, three.js Y-up. The Preview GLB is in metres and already
// rotated Y-up by build123d's exporter, so the Part's build Z is three's Y and its build Y is
// three's -Z. A Build Envelope [x, y, z] from the listing is therefore a box (x, z, y) here.
//
// Colour is a browser preference only. It is never read from or written to the Spec or gate.toml.
import * as THREE from "three";

const MM_PER_METRE = 1000;
const DEFAULT_COLOUR = "#e8792b"; // one filament-like orange
const COLOUR_KEY = "cadgate.preview.colour";
const HEX_COLOUR = /^#[0-9a-f]{6}$/i;

/**
 * Wrap the loaded GLB scene, scaled to millimetres, and move it so its lowest point (from its
 * bounding box) is at build Z = 0 and its footprint is centred on the plate, as a slicer would.
 */
export function placeOnPlate(gltfScene) {
  const holder = new THREE.Group();
  holder.scale.setScalar(MM_PER_METRE);
  holder.add(gltfScene);
  holder.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(holder);
  const centre = box.getCenter(new THREE.Vector3());
  holder.position.set(-centre.x, -box.min.y, -centre.z);
  holder.updateMatrixWorld(true);
  return holder;
}

const PLATE_CELL_MM = 10;

const lines = (geometry, colour) => new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({ color: colour }));

/** Positions for lines every `step` from 0 outwards to ±half, so the plate's centre lines are drawn. */
function rulings(half, step) {
  const out = [];
  for (let at = 0; at < half - 1e-6; at += step) out.push(at, ...(at > 0 ? [-at] : []));
  return out;
}

/**
 * The plate: a surface spanning the envelope's footprint at Z=0, ruled every 10 mm.
 * The surface is pushed back in depth (polygonOffset) rather than moved down, so the rulings and
 * the Part's bottom face sit exactly at Z=0 and still draw cleanly over it.
 */
export function buildPlate([x, y], { surface, line, border }) {
  const plate = new THREE.Group();
  plate.name = "plate";
  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(x, y).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({
      color: surface, roughness: 0.9, metalness: 0, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 4,
    }),
  );
  plate.add(ground);

  const [hx, hz] = [x / 2, y / 2];
  const points = [];
  for (const px of rulings(hx, PLATE_CELL_MM)) points.push(px, 0, -hz, px, 0, hz);
  for (const pz of rulings(hz, PLATE_CELL_MM)) points.push(-hx, 0, pz, hx, 0, pz);
  plate.add(lines(new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(points, 3)), line));
  plate.add(lines(new THREE.EdgesGeometry(new THREE.PlaneGeometry(x, y).rotateX(-Math.PI / 2)), border));
  return plate;
}

/** The Build Envelope as a wireframe box standing on the plate. Hidden until toggled on. */
export function envelopeWireframe([x, y, z], colour) {
  const box = lines(new THREE.EdgesGeometry(new THREE.BoxGeometry(x, z, y)), colour);
  box.name = "build-envelope";
  box.position.y = z / 2;
  box.visible = false;
  return box;
}

/** A valid Build Envelope from the listing, or null: three positive numbers. */
export function validEnvelope(value) {
  return Array.isArray(value) && value.length === 3 && value.every((n) => Number.isFinite(n) && n > 0)
    ? value
    : null;
}

// Browser storage can be missing, blocked or throwing (private windows, blocked site data).
// Every read and write is guarded; without storage the colour just isn't remembered.
export function loadColour() {
  const storage = defaultStorage();
  try {
    const value = storage?.getItem(COLOUR_KEY);
    if (typeof value === "string" && HEX_COLOUR.test(value)) return value.toLowerCase();
  } catch {
    // fall through to the default
  }
  return DEFAULT_COLOUR;
}

export function saveColour(value) {
  const storage = defaultStorage();
  if (!HEX_COLOUR.test(value)) return;
  try {
    storage?.setItem(COLOUR_KEY, value.toLowerCase());
  } catch {
    // not remembered; the page carries on
  }
}

function defaultStorage() {
  try {
    return globalThis.localStorage ?? null; // the getter itself can throw a SecurityError
  } catch {
    return null;
  }
}
