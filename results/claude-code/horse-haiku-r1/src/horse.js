// Procedural horse model for three.js.
//
// Coordinate system: the horse faces +X, +Y is up, +Z is the horse's left/right
// axis. Units are metres. The hooves stand on y = 0, centred on x = 0, z = 0.
//
// Body parts (torso, neck, head, legs, ears) are "lofted" tubes: a smooth path
// of elliptical cross-sections, which is how the organic silhouette is built
// without an external model file. Mane and tail are hair strands.

import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const PALETTE = {
  bay: new THREE.Color('#4f2d19'),
  muzzle: new THREE.Color('#9c7b66'),
  black: new THREE.Color('#1b1411'),
  hair: '#1d1410',
  eye: '#0a0503',
  nostril: '#2a1612',
};

// Deterministic random so the horse looks identical on every load.
function mulberry32(seed) {
  return function () {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rand = mulberry32(20261210);
const rr = (a, b) => a + (b - a) * rand();

// ---------------------------------------------------------------------------
// Lofting
// ---------------------------------------------------------------------------

// Uniform Catmull-Rom interpolation of a scalar.
function cr(p0, p1, p2, p3, t) {
  const t2 = t * t;
  const t3 = t2 * t;
  return (
    0.5 *
    (2 * p1 +
      (-p0 + p2) * t +
      (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
      (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
  );
}

// Smooth the section list so the surface has no visible kinks between sections.
function resample(secs, perSpan) {
  const n = secs.length;
  const out = [];
  for (let i = 0; i < n - 1; i++) {
    const s0 = secs[Math.max(i - 1, 0)];
    const s1 = secs[i];
    const s2 = secs[i + 1];
    const s3 = secs[Math.min(i + 2, n - 1)];
    for (let k = 0; k < perSpan; k++) {
      const t = k / perSpan;
      out.push({
        p: [0, 1, 2].map((a) => cr(s0.p[a], s1.p[a], s2.p[a], s3.p[a], t)),
        rz: Math.max(cr(s0.rz, s1.rz, s2.rz, s3.rz, t), 0.002),
        ry: Math.max(cr(s0.ry, s1.ry, s2.ry, s3.ry, t), 0.002),
        tint: THREE.MathUtils.clamp(
          cr(s0.tint ?? 0, s1.tint ?? 0, s2.tint ?? 0, s3.tint ?? 0, t),
          0,
          1,
        ),
      });
    }
  }
  const last = secs[n - 1];
  out.push({ p: [...last.p], rz: last.rz, ry: last.ry, tint: last.tint ?? 0 });
  return out;
}

/**
 * Sweep an ellipse along a path lying in the X/Y plane.
 *   secs: [{ p:[x,y,z], rz, ry, tint }]
 *     rz = half-width along the lateral axis (Z)
 *     ry = half-size along the in-plane normal (up/down relative to the path)
 *     tint = 0..1, blends `base` colour towards `accent`
 *   z: lateral offset added to every point (for left/right pairs)
 * Both ends are closed with fan caps. Triangle winding is outward-facing.
 */
function loft(secs, { z = 0, seg = 28, perSpan = 4, base = PALETTE.bay, accent = PALETTE.bay } = {}) {
  const S = resample(secs, perSpan);
  const n = S.length;
  const seg1 = seg + 1;
  const L = new THREE.Vector3(0, 0, 1); // lateral axis, constant for sagittal paths

  const positions = [];
  const uvs = [];
  const colors = [];
  const indices = [];
  const centers = [];
  const col = new THREE.Color();
  let arc = 0;

  for (let i = 0; i < n; i++) {
    const a = S[Math.max(i - 1, 0)].p;
    const b = S[Math.min(i + 1, n - 1)].p;
    const T = new THREE.Vector3(b[0] - a[0], b[1] - a[1], b[2] - a[2]).normalize();
    const N = new THREE.Vector3().crossVectors(L, T).normalize();
    const c = new THREE.Vector3(S[i].p[0], S[i].p[1], S[i].p[2] + z);
    if (i > 0) {
      const q = S[i - 1].p;
      arc += Math.hypot(S[i].p[0] - q[0], S[i].p[1] - q[1], S[i].p[2] - q[2]);
    }
    col.copy(base).lerp(accent, S[i].tint);
    const { rz, ry } = S[i];
    centers.push({ c, col: col.clone() });

    for (let j = 0; j <= seg; j++) {
      const th = (j / seg) * Math.PI * 2;
      const cs = Math.cos(th);
      const sn = Math.sin(th);
      positions.push(
        c.x + L.x * rz * cs + N.x * ry * sn,
        c.y + L.y * rz * cs + N.y * ry * sn,
        c.z + L.z * rz * cs + N.z * ry * sn,
      );
      uvs.push(j / seg, arc * 4);
      colors.push(col.r, col.g, col.b);
    }
  }

  // Cap centre vertices.
  const startCenter = n * seg1;
  const endCenter = startCenter + 1;
  for (const idx of [0, n - 1]) {
    const { c, col: cc } = centers[idx];
    positions.push(c.x, c.y, c.z);
    uvs.push(0.5, 0);
    colors.push(cc.r, cc.g, cc.b);
  }

  // Side quads. (a, c, b) with c one ring further along the path gives
  // outward-facing triangles.
  for (let i = 0; i < n - 1; i++) {
    for (let j = 0; j < seg; j++) {
      const a = i * seg1 + j;
      const b = a + 1;
      const cIdx = a + seg1;
      const d = cIdx + 1;
      indices.push(a, cIdx, b, b, cIdx, d);
    }
  }
  // Start cap faces -T (outward at the start), end cap faces +T.
  for (let j = 0; j < seg; j++) {
    indices.push(startCenter, j, j + 1);
    const last = (n - 1) * seg1;
    indices.push(endCenter, last + j + 1, last + j);
  }

  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  g.setIndex(indices);
  g.computeVertexNormals();
  return g;
}

// Solid-colour ellipsoid geometry (used for muscles, eyes, nostrils).
function ellipsoidGeometry(center, radii, color, mirrorZ = 0) {
  const g = new THREE.SphereGeometry(1, 40, 28);
  const count = g.attributes.position.count;
  const colors = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    colors[i * 3] = color.r;
    colors[i * 3 + 1] = color.g;
    colors[i * 3 + 2] = color.b;
  }
  g.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  g.scale(radii[0], radii[1], radii[2]);
  g.translate(center[0], center[1], center[2] + mirrorZ);
  return g;
}

// Tube strand between control points (hair).
function strand(points, radius, segments = 14) {
  const curve = new THREE.CatmullRomCurve3(points);
  return new THREE.TubeGeometry(curve, segments, radius, 5, false);
}

// ---------------------------------------------------------------------------
// Body layout (metres)
// ---------------------------------------------------------------------------

// Torso: chest at x = +0.7, rump at x = -1.0. Back line about y = 1.48,
// belly about y = 0.78, withers top about y = 1.53.
const TORSO = [
  { p: [0.70, 1.02, 0], rz: 0.14, ry: 0.2 },
  { p: [0.56, 1.1, 0], rz: 0.19, ry: 0.3 },
  { p: [0.32, 1.16, 0], rz: 0.21, ry: 0.37 },
  { p: [0.02, 1.13, 0], rz: 0.22, ry: 0.35 },
  { p: [-0.3, 1.12, 0], rz: 0.21, ry: 0.34 },
  { p: [-0.58, 1.14, 0], rz: 0.22, ry: 0.34 },
  { p: [-0.8, 1.19, 0], rz: 0.2, ry: 0.3 },
  { p: [-0.93, 1.22, 0], rz: 0.13, ry: 0.18 },
  { p: [-0.99, 1.25, 0], rz: 0.06, ry: 0.08 },
  { p: [-1.01, 1.26, 0], rz: 0.01, ry: 0.02 },
];

// Neck rises from the withers to the poll at about (0.94, 1.86).
const NECK = [
  { p: [0.12, 1.12, 0], rz: 0.19, ry: 0.3 },
  { p: [0.38, 1.38, 0], rz: 0.16, ry: 0.24 },
  { p: [0.6, 1.6, 0], rz: 0.125, ry: 0.19 },
  { p: [0.8, 1.78, 0], rz: 0.1, ry: 0.15 },
  { p: [0.94, 1.86, 0], rz: 0.085, ry: 0.12 },
];

// Head runs from the poll (0.98, 1.86) down and forward to the muzzle.
const HEAD = [
  { p: [0.98, 1.86, 0], rz: 0.07, ry: 0.1, tint: 0 },
  { p: [1.064, 1.76, 0], rz: 0.085, ry: 0.11, tint: 0 },
  { p: [1.156, 1.65, 0], rz: 0.095, ry: 0.12, tint: 0 },
  { p: [1.25, 1.53, 0], rz: 0.075, ry: 0.1, tint: 0.3 },
  { p: [1.34, 1.43, 0], rz: 0.058, ry: 0.07, tint: 0.8 },
  { p: [1.4, 1.36, 0], rz: 0.05, ry: 0.06, tint: 1 },
  { p: [1.415, 1.345, 0], rz: 0.03, ry: 0.03, tint: 1 },
  { p: [1.42, 1.34, 0], rz: 0.005, ry: 0.005, tint: 1 },
];

// Front leg: upper arm inside the body, down through elbow, knee, cannon,
// fetlock, pastern and hoof. Tint goes to black from the knee down.
const FRONT_LEG = [
  { p: [0.32, 1.15, 0], rz: 0.1, ry: 0.12, tint: 0 },
  { p: [0.33, 0.93, 0], rz: 0.085, ry: 0.11, tint: 0 },
  { p: [0.33, 0.8, 0], rz: 0.06, ry: 0.085, tint: 0 },
  { p: [0.34, 0.64, 0], rz: 0.05, ry: 0.065, tint: 0 },
  { p: [0.34, 0.5, 0], rz: 0.055, ry: 0.07, tint: 0.15 },
  { p: [0.34, 0.42, 0], rz: 0.04, ry: 0.045, tint: 0.6 },
  { p: [0.34, 0.26, 0], rz: 0.034, ry: 0.038, tint: 1 },
  { p: [0.345, 0.14, 0], rz: 0.04, ry: 0.045, tint: 1 },
  { p: [0.36, 0.08, 0], rz: 0.03, ry: 0.032, tint: 1 },
  { p: [0.37, 0.04, 0], rz: 0.04, ry: 0.04, tint: 1 },
  { p: [0.395, 0.0, 0], rz: 0.045, ry: 0.004, tint: 1 },
];

// Hind leg: thigh, stifle, gaskin, hock (points backward), cannon, hoof.
const HIND_LEG = [
  { p: [-0.55, 1.12, 0], rz: 0.13, ry: 0.22, tint: 0 },
  { p: [-0.5, 0.95, 0], rz: 0.115, ry: 0.18, tint: 0 },
  { p: [-0.42, 0.8, 0], rz: 0.08, ry: 0.12, tint: 0 },
  { p: [-0.58, 0.67, 0], rz: 0.065, ry: 0.095, tint: 0 },
  { p: [-0.74, 0.56, 0], rz: 0.05, ry: 0.075, tint: 0.05 },
  { p: [-0.8, 0.5, 0], rz: 0.05, ry: 0.055, tint: 0.3 },
  { p: [-0.79, 0.4, 0], rz: 0.04, ry: 0.045, tint: 0.7 },
  { p: [-0.77, 0.26, 0], rz: 0.035, ry: 0.038, tint: 1 },
  { p: [-0.76, 0.14, 0], rz: 0.04, ry: 0.045, tint: 1 },
  { p: [-0.745, 0.09, 0], rz: 0.03, ry: 0.035, tint: 1 },
  { p: [-0.72, 0.04, 0], rz: 0.04, ry: 0.04, tint: 1 },
  { p: [-0.7, 0.0, 0], rz: 0.045, ry: 0.004, tint: 1 },
];

// Ear: a thin leaf standing up from the top of the head.
const EAR = [
  { p: [1.0, 1.9, 0], rz: 0.012, ry: 0.022, tint: 0 },
  { p: [1.012, 1.95, 0], rz: 0.011, ry: 0.02, tint: 0.2 },
  { p: [1.025, 1.995, 0], rz: 0.007, ry: 0.014, tint: 0.6 },
  { p: [1.035, 2.03, 0], rz: 0.003, ry: 0.007, tint: 1 },
  { p: [1.04, 2.04, 0], rz: 0.001, ry: 0.001, tint: 1 },
];

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

/**
 * Build the horse.
 * @param {object} [opts]
 * @param {THREE.Texture|null} [opts.bumpMap] fine coat-grain bump texture
 * @returns {THREE.Group} group; `userData.tail` is the tail pivot to animate
 */
export function createHorse({ bumpMap = null } = {}) {
  const horse = new THREE.Group();
  horse.name = 'horse';

  const coat = new THREE.MeshPhysicalMaterial({
    vertexColors: true,
    roughness: 0.52,
    metalness: 0,
    clearcoat: 0.25,
    clearcoatRoughness: 0.4,
    bumpMap,
    bumpScale: 0.8,
  });
  const hairMat = new THREE.MeshStandardMaterial({ color: PALETTE.hair, roughness: 0.45 });
  const eyeMat = new THREE.MeshPhysicalMaterial({ color: PALETTE.eye, roughness: 0.12, clearcoat: 1 });
  const glintMat = new THREE.MeshBasicMaterial({ color: '#ffffff' });
  const nostrilMat = new THREE.MeshStandardMaterial({ color: PALETTE.nostril, roughness: 0.8 });

  const add = (geometry, material) => {
    const m = new THREE.Mesh(geometry, material);
    horse.add(m);
    return m;
  };

  // --- Torso, neck, head ---------------------------------------------------
  add(loft(TORSO, { base: PALETTE.bay }), coat);
  add(loft(NECK, { base: PALETTE.bay }), coat);
  add(loft(HEAD, { base: PALETTE.bay, accent: PALETTE.muzzle, seg: 32 }), coat);

  // --- Legs (four, mirrored) -----------------------------------------------
  for (const side of [-1, 1]) {
    add(loft(FRONT_LEG, { z: side * 0.13, base: PALETTE.bay, accent: PALETTE.black }), coat);
    add(loft(HIND_LEG, { z: side * 0.14, base: PALETTE.bay, accent: PALETTE.black }), coat);
  }

  // --- Ears ------------------------------------------------------------------
  for (const side of [-1, 1]) {
    add(loft(EAR, { z: side * 0.04, seg: 12, base: PALETTE.bay, accent: PALETTE.black }), coat);
  }

  // --- Eyes and nostrils ----------------------------------------------------
  // Eye centre sits on the cheek at about 30% along the head.
  for (const side of [-1, 1]) {
    add(ellipsoidGeometry([1.128, 1.73, 0], [0.024, 0.024, 0.02], PALETTE.bay, side * 0.072), eyeMat);
    add(ellipsoidGeometry([1.136, 1.738, 0], [0.007, 0.007, 0.007], PALETTE.bay, side * 0.09), glintMat);
    add(ellipsoidGeometry([1.37, 1.39, 0], [0.018, 0.012, 0.012], PALETTE.bay, side * 0.026), nostrilMat);
  }

  // --- Mane ---------------------------------------------------------------
  // Strands start on the crest of the neck and drape down the +Z side.
  const neckCurve = new THREE.CatmullRomCurve3(NECK.map((s) => new THREE.Vector3(s.p[0], s.p[1], 0)));
  // Neck half-depth at a point, interpolated from the two nearest neck sections.
  const neckRyAt = (P) => {
    const near = NECK.map((s) => ({ ry: s.ry, d: Math.hypot(P.x - s.p[0], P.y - s.p[1]) }))
      .sort((a, b) => a.d - b.d)
      .slice(0, 2);
    const wa = 1 / (near[0].d + 1e-6);
    const wb = 1 / (near[1].d + 1e-6);
    return (near[0].ry * wa + near[1].ry * wb) / (wa + wb);
  };
  const maneGeos = [];
  for (let k = 0; k < 120; k++) {
    const u = rr(0.03, 0.95);
    const P = neckCurve.getPointAt(u);
    const T = neckCurve.getTangentAt(u);
    const N = new THREE.Vector3(-T.y, T.x, 0); // crest normal: up and back
    const base = P.clone().addScaledVector(N, neckRyAt(P) * 0.93);
    base.z += rr(0.0, 0.03);
    const len = rr(0.8, 1.2);
    // The mane falls over the +Z side of the neck, clear of the skin, with a soft wave.
    const sway = rr(-0.012, 0.012);
    const pts = [
      base,
      base.clone().add(new THREE.Vector3(0.0, -0.04 * len, 0.02)),
      base.clone().add(new THREE.Vector3(sway, -0.1 * len, 0.06)),
      base.clone().add(new THREE.Vector3(-0.02 + sway, -0.17 * len, 0.085 + rr(0, 0.03))),
    ];
    maneGeos.push(strand(pts, rr(0.008, 0.011)));
  }
  // Forelock falling forward over the forehead.
  for (let k = 0; k < 8; k++) {
    const z = rr(-0.025, 0.025);
    const pts = [
      new THREE.Vector3(1.0, 1.92, z),
      new THREE.Vector3(1.03, 1.9, z),
      new THREE.Vector3(1.07, 1.86, z * 1.2),
      new THREE.Vector3(1.1, 1.82, z * 1.3),
    ];
    maneGeos.push(strand(pts, rr(0.006, 0.009)));
  }
  add(mergeGeometries(maneGeos), hairMat);

  // --- Tail (pivot at the dock so it can sway) -----------------------------
  const tailPivot = new THREE.Group();
  tailPivot.position.set(-0.97, 1.27, 0);
  horse.add(tailPivot);
  const tailGeos = [];
  for (let k = 0; k < 80; k++) {
    const spread = rr(-0.5, 0.5);
    const zo = spread * 0.09; // the tail flares out as it falls
    const yo = rr(-0.02, 0.02);
    const pts = [
      new THREE.Vector3(0.0, yo, zo * 0.25),
      new THREE.Vector3(-0.03, -0.12, zo * 0.5),
      new THREE.Vector3(-0.07, -0.3, zo * 0.8),
      new THREE.Vector3(-0.1, -0.5, zo),
      new THREE.Vector3(-0.115, -0.66, zo * 1.2),
      new THREE.Vector3(-0.12, -0.74, zo * 1.3 + rr(-0.01, 0.01)),
    ];
    tailGeos.push(strand(pts, rr(0.012, 0.018)));
  }
  const tail = new THREE.Mesh(mergeGeometries(tailGeos), hairMat);
  tailPivot.add(tail);

  horse.userData.tail = tailPivot;
  return horse;
}

/**
 * Signed volume of an indexed triangle mesh (positive means outward normals).
 * Exported for tests.
 */
export function signedVolume(geometry) {
  const pos = geometry.attributes.position;
  const idx = geometry.index;
  const count = idx ? idx.count : pos.count;
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  let v = 0;
  for (let i = 0; i < count; i += 3) {
    const ia = idx ? idx.getX(i) : i;
    const ib = idx ? idx.getX(i + 1) : i + 1;
    const ic = idx ? idx.getX(i + 2) : i + 2;
    a.fromBufferAttribute(pos, ia);
    b.fromBufferAttribute(pos, ib);
    c.fromBufferAttribute(pos, ic);
    v += a.dot(b.clone().cross(c)) / 6;
  }
  return v;
}
