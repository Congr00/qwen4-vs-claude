import * as THREE from 'three';
import { OrbitControls } from './lib/OrbitControls.js';
import { RoomEnvironment } from './lib/RoomEnvironment.js';

/* ------------------------------------------------------------------ *
 *  Coordinates: metres. Horse faces +X, up is +Y, ground is y = 0.
 *  Everything is built in world space and then grouped where it needs
 *  to animate (head, ears, eyes, mane, tail).
 * ------------------------------------------------------------------ */

const TAU = Math.PI * 2;
const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

// deterministic RNG so the horse looks identical on every load
let _seed = 1337;
const rnd = () => { _seed = (_seed * 1664525 + 1013904223) >>> 0; return _seed / 4294967296; };
const rr = (a, b) => a + (b - a) * rnd();

/* ------------------------------ colours ----------------------------- */

const C_COAT   = new THREE.Color('#7a3d18');
const C_DARK   = new THREE.Color('#4b230d');
const C_LIGHT  = new THREE.Color('#9a5a2c');
const C_BLACK  = new THREE.Color('#17100c');
const C_MUZZLE = new THREE.Color('#33211a');
const C_WHITE  = new THREE.Color('#f1ebe0');
const _c = new THREE.Color();

function hash3(x, y, z) {
  const s = Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453;
  return s - Math.floor(s);
}

// Bay coat: reddish-brown body, black "points" (lower legs, muzzle, ears), white blaze.
function coat(p, ctx) {
  _c.copy(C_COAT);
  // soft low-frequency mottling + lighter underside / darker topline
  const m = Math.sin(p.x * 5.1 + p.y * 3.3) * Math.sin(p.z * 7.7 + p.y * 4.1) * 0.5 + 0.5;
  _c.lerp(C_LIGHT, 0.22 * m * (1 - smooth(1.2, 1.55, p.y)));
  _c.lerp(C_DARK, 0.45 * smooth(1.32, 1.58, p.y));
  _c.lerp(C_LIGHT, 0.35 * (1 - smooth(0.78, 1.0, p.y)) * smooth(0.6, 0.8, p.y));

  // black stockings; hind legs get them a bit higher (hock)
  const lim = p.x < 0 ? 0.74 : 0.64;
  _c.lerp(C_BLACK, 1 - smooth(lim - 0.16, lim, p.y));

  // head details
  if (ctx.part === 'head') {
    _c.lerp(C_MUZZLE, smooth(0.52, 0.76, ctx.u));
    // narrow white blaze down the nose bridge
    const top = new THREE.Vector3().subVectors(p, ctx.c).dot(ctx.a) < 0;
    if (top) {
      const w = 0.012 + 0.012 * smooth(0.2, 0.46, ctx.u);
      const inBlaze = (1 - smooth(w * 0.7, w, Math.abs(p.z))) * smooth(0.2, 0.27, ctx.u) * (1 - smooth(0.46, 0.53, ctx.u));
      _c.lerp(C_WHITE, inBlaze);
    }
  }
  if (ctx.part === 'ear') _c.lerp(C_BLACK, smooth(0.55, 0.9, ctx.u));
  if (ctx.part === 'hoof') _c.set('#2b241f');

  // per-vertex fine variation
  const n = (hash3(Math.round(p.x * 400), Math.round(p.y * 400), Math.round(p.z * 400)) - 0.5) * 0.07;
  _c.multiplyScalar(1 + n);
  return _c;
}

/* ------------------------------ lofting ----------------------------- */

// uniform Catmull-Rom interpolation of a 1-D array at index position t
function cr1(arr, t) {
  const n = arr.length;
  const i = Math.min(Math.floor(t), n - 2);
  const f = t - i;
  const p0 = arr[Math.max(i - 1, 0)], p1 = arr[i], p2 = arr[i + 1], p3 = arr[Math.min(i + 2, n - 1)];
  return 0.5 * (2 * p1 + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (-p0 + 3 * p1 - 3 * p2 + p3) * f * f * f);
}

// extend an end of a loft with a rounded (hemispherical-ish) cap
function extendEnd(pts, A, B, len, atEnd) {
  if (!len) return;
  const n = pts.length;
  const i0 = atEnd ? n - 1 : 0, i1 = atEnd ? n - 2 : 1;
  const base = pts[i0].clone(), a0 = A[i0], b0 = B[i0];
  const dir = base.clone().sub(pts[i1]).normalize();
  for (const deg of [25, 50, 70, 85]) {
    const ph = deg * Math.PI / 180;
    const p = base.clone().addScaledVector(dir, len * Math.sin(ph));
    const a = a0 * Math.cos(ph), b = b0 * Math.cos(ph);
    if (atEnd) { pts.push(p); A.push(a); B.push(b); }
    else { pts.unshift(p); A.unshift(a); B.unshift(b); }
  }
}

/**
 * Sweep an elliptical cross-section along a Catmull-Rom path.
 *   pts : [[x,y,z],...]   path control points
 *   A,B : per-point semi-axes. Frame: a = normalize(tangent x ref), b = a-perp.
 *   ref : reference vector that picks the orientation of the ellipse
 */
function buildLoft(o) {
  const pts = o.pts.map(p => new THREE.Vector3(p[0], p[1], p[2] || 0));
  const A = o.A.slice(), B = o.B.slice();
  extendEnd(pts, A, B, o.capS || 0, false);
  extendEnd(pts, A, B, o.capE || 0, true);
  const ref = new THREE.Vector3(...o.ref);
  const curve = new THREE.CatmullRomCurve3(pts, false, 'catmullrom', 0.5);
  const n = pts.length, seg = o.seg || 10, rad = o.rad || 24;
  const rings = (n - 1) * seg + 1;
  const len = curve.getLength();
  const colorFn = o.color || coat;

  const pos = [], uv = [], col = [], idx = [];
  const c = new THREE.Vector3(), tan = new THREE.Vector3(), a = new THREE.Vector3(), b = new THREE.Vector3(), p = new THREE.Vector3();
  const frameAt = (t, out = {}) => {
    out.c = curve.getPoint(t, new THREE.Vector3());
    out.t = curve.getTangent(t, new THREE.Vector3());
    out.a = new THREE.Vector3().crossVectors(out.t, ref).normalize();
    out.b = new THREE.Vector3().crossVectors(out.a, out.t).normalize();
    out.ra = Math.max(cr1(A, t * (n - 1)), 0.0008);
    out.rb = Math.max(cr1(B, t * (n - 1)), 0.0008);
    return out;
  };

  let firstC = null, lastC = null;
  for (let r = 0; r < rings; r++) {
    const t = r / (rings - 1);
    const f = frameAt(t);
    c.copy(f.c); a.copy(f.a); b.copy(f.b);
    if (r === 0) firstC = c.clone();
    if (r === rings - 1) lastC = c.clone();
    for (let k = 0; k <= rad; k++) {
      const th = k / rad * TAU;
      p.copy(c).addScaledVector(a, f.ra * Math.cos(th)).addScaledVector(b, f.rb * Math.sin(th));
      pos.push(p.x, p.y, p.z);
      uv.push(k / rad * 3, t * len * 3);
      const cc = colorFn(p, { c, a, b, u: t, th, part: o.part });
      col.push(cc.r, cc.g, cc.b);
    }
  }
  const row = rad + 1;
  for (let r = 0; r < rings - 1; r++) {
    for (let k = 0; k < rad; k++) {
      const i0 = r * row + k, i1 = (r + 1) * row + k;
      idx.push(i0, i1, i0 + 1, i0 + 1, i1, i1 + 1);
    }
  }
  // end caps (fans)
  const cs = pos.length / 3;
  pos.push(firstC.x, firstC.y, firstC.z); uv.push(0, 0);
  { const cc = colorFn(firstC, { c: firstC, a, b, u: 0, th: 0, part: o.part }); col.push(cc.r, cc.g, cc.b); }
  const ce = cs + 1;
  pos.push(lastC.x, lastC.y, lastC.z); uv.push(0, 1);
  { const cc = colorFn(lastC, { c: lastC, a, b, u: 1, th: 0, part: o.part }); col.push(cc.r, cc.g, cc.b); }
  for (let k = 0; k < rad; k++) {
    idx.push(cs, k, k + 1);
    const base = (rings - 1) * row;
    idx.push(ce, base + k + 1, base + k);
  }

  // normals (accumulate face normals, then weld the UV seam)
  const nor = new Float32Array(pos.length);
  const va = new THREE.Vector3(), vb = new THREE.Vector3(), vc = new THREE.Vector3();
  for (let i = 0; i < idx.length; i += 3) {
    const ia = idx[i] * 3, ib = idx[i + 1] * 3, ic = idx[i + 2] * 3;
    va.set(pos[ia], pos[ia + 1], pos[ia + 2]);
    vb.set(pos[ib], pos[ib + 1], pos[ib + 2]).sub(va);
    vc.set(pos[ic], pos[ic + 1], pos[ic + 2]).sub(va);
    vb.cross(vc);
    for (const j of [ia, ib, ic]) { nor[j] += vb.x; nor[j + 1] += vb.y; nor[j + 2] += vb.z; }
  }
  for (let r = 0; r < rings; r++) {
    const i0 = r * row * 3, i1 = (r * row + rad) * 3;
    for (let q = 0; q < 3; q++) { const s = nor[i0 + q] + nor[i1 + q]; nor[i0 + q] = nor[i1 + q] = s; }
  }
  for (let i = 0; i < nor.length; i += 3) {
    const l = Math.hypot(nor[i], nor[i + 1], nor[i + 2]) || 1;
    nor[i] /= l; nor[i + 1] /= l; nor[i + 2] /= l;
  }
  const off = o.capS ? 4 : 0;
  const frameAtIdx = (i) => frameAt((off + i) / (n - 1));
  return { pos, nor, uv, col, idx, frameAt, frameAtIdx, n, count: pos.length / 3 };
}

function toGeometry(list) {
  const pos = [], nor = [], uv = [], col = [], idx = [];
  let off = 0;
  for (const d of list) {
    for (let i = 0; i < d.pos.length; i++) pos.push(d.pos[i]);
    for (let i = 0; i < d.nor.length; i++) nor.push(d.nor[i]);
    for (let i = 0; i < d.uv.length; i++) uv.push(d.uv[i]);
    for (let i = 0; i < d.col.length; i++) col.push(d.col[i]);
    for (let i = 0; i < d.idx.length; i++) idx.push(d.idx[i] + off);
    off += d.count;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  return g;
}

function ellipsoid(center, radii, rot = [0, 0, 0], part = 'body') {
  const g = new THREE.SphereGeometry(1, 48, 32);
  const m = new THREE.Matrix4().compose(
    new THREE.Vector3(...center),
    new THREE.Quaternion().setFromEuler(new THREE.Euler(...rot)),
    new THREE.Vector3(...radii));
  g.applyMatrix4(m);
  const P = g.attributes.position, cols = new Float32Array(P.count * 3);
  const p = new THREE.Vector3(), cen = new THREE.Vector3(...center), dummy = new THREE.Vector3(1, 0, 0);
  for (let i = 0; i < P.count; i++) {
    p.fromBufferAttribute(P, i);
    const cc = coat(p, { c: cen, a: dummy, b: dummy, u: 0, th: 0, part });
    cols.set([cc.r, cc.g, cc.b], i * 3);
  }
  g.setAttribute('color', new THREE.BufferAttribute(cols, 3));
  return g;
}

/* ------------------------------ materials --------------------------- */

function noiseTexture(size, contrast) {
  const cv = document.createElement('canvas'); cv.width = cv.height = size;
  const ctx = cv.getContext('2d'), img = ctx.createImageData(size, size);
  for (let i = 0; i < size * size; i++) {
    const v = 128 + (Math.random() - 0.5) * 255 * contrast;
    img.data[i * 4] = img.data[i * 4 + 1] = img.data[i * 4 + 2] = v; img.data[i * 4 + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
}

const furBump = noiseTexture(256, 0.9);
const coatMat = new THREE.MeshPhysicalMaterial({
  vertexColors: true, roughness: 0.58, metalness: 0,
  bumpMap: furBump, bumpScale: 0.35,
  sheen: 0.6, sheenRoughness: 0.5, sheenColor: new THREE.Color('#c98a55'),
});
const hairMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.4, side: THREE.DoubleSide });
const hoofMat = new THREE.MeshStandardMaterial({ color: '#2b241f', roughness: 0.4, metalness: 0.05 });
const eyeMat = new THREE.MeshPhysicalMaterial({ color: '#1d0f07', roughness: 0.08, clearcoat: 1, clearcoatRoughness: 0.03 });
const nostrilMat = new THREE.MeshStandardMaterial({ color: '#120b09', roughness: 0.7 });

/* ------------------------------ scene ------------------------------- */

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
{
  const cv = document.createElement('canvas'); cv.width = 2; cv.height = 256;
  const g = cv.getContext('2d'), gr = g.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, '#7fa9d1'); gr.addColorStop(0.7, '#cfe0ea'); gr.addColorStop(1, '#e6eef0');
  g.fillStyle = gr; g.fillRect(0, 0, 2, 256);
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace;
  scene.background = t;
}
scene.fog = new THREE.Fog('#d3e2ea', 14, 42);

const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.35;

scene.add(new THREE.HemisphereLight('#cfe4ff', '#6b5a3a', 0.55));
const sun = new THREE.DirectionalLight('#fff1da', 3.0);
sun.position.set(4, 7, 3.5);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -3.5, right: 3.5, top: 3.5, bottom: -3.5, near: 1, far: 20 });
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.02;
scene.add(sun);
const rim = new THREE.DirectionalLight('#9bbcff', 0.8);
rim.position.set(-4, 3, -4);
scene.add(rim);

// ground
{
  const cv = document.createElement('canvas'); cv.width = cv.height = 512;
  const g = cv.getContext('2d');
  g.fillStyle = '#6f8a45'; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 26000; i++) {
    const l = 30 + Math.random() * 30, h = 78 + Math.random() * 25;
    g.fillStyle = `hsl(${h},${40 + Math.random() * 20}%,${l}%)`;
    g.fillRect(Math.random() * 512, Math.random() * 512, 1 + Math.random() * 2, 2 + Math.random() * 5);
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(24, 24);
  t.anisotropy = 8;
  const ground = new THREE.Mesh(new THREE.CircleGeometry(60, 64), new THREE.MeshStandardMaterial({ map: t, roughness: 1 }));
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  scene.add(ground);
}

/* ------------------------------ the horse --------------------------- */

const horse = new THREE.Group();
scene.add(horse);

function addMesh(geo, mat = coatMat, parent = horse, offset) {
  const m = new THREE.Mesh(geo, mat);
  m.castShadow = true; m.receiveShadow = true;
  if (offset) m.position.copy(offset);
  parent.add(m);
  return m;
}

// ---- torso ----
const torso = buildLoft({
  part: 'body', ref: [0, 1, 0], seg: 12, rad: 40, capS: 0.1, capE: 0.1,
  //  chest front → rump.  a = half-width (z), b = half-height (y)
  pts: [[0.74, 1.05, 0], [0.64, 1.07, 0], [0.42, 1.12, 0], [0.12, 1.11, 0], [-0.22, 1.16, 0], [-0.55, 1.22, 0], [-0.86, 1.19, 0], [-1.02, 1.12, 0]],
  A:   [0.10,            0.21,            0.26,            0.28,            0.25,             0.27,             0.26,             0.19],
  B:   [0.15,            0.30,            0.40,            0.39,            0.31,             0.31,             0.30,             0.24],
});
const bodyParts = [torso];

// ---- neck ----
const neck = buildLoft({
  part: 'neck', ref: [0, 0, 1], seg: 12, rad: 36, capS: 0.05, capE: 0.03,
  // a = depth in the sagittal plane, b = width
  pts: [[0.38, 1.24, 0], [0.62, 1.44, 0], [0.86, 1.68, 0], [1.05, 1.87, 0]],
  A:   [0.33,             0.26,            0.19,            0.12],
  B:   [0.20,             0.15,            0.115,           0.09],
});
bodyParts.push(neck);

addMesh(toGeometry(bodyParts));

// ---- legs ----
const legRef = [1, 0, 0]; // a = lateral (z), b = fore-aft (x)

function makeLeg(side, front) {
  const z = (v) => side * v;
  let pts, A, B;
  if (front) {
    pts = [[0.49, 1.24, z(0.150)], [0.51, 0.96, z(0.158)], [0.52, 0.79, z(0.155)], [0.545, 0.60, z(0.150)], [0.55, 0.49, z(0.145)], [0.55, 0.36, z(0.143)], [0.555, 0.20, z(0.142)], [0.59, 0.115, z(0.142)], [0.625, 0.068, z(0.142)]];
    A   = [0.080, 0.108, 0.088, 0.066, 0.064, 0.044, 0.050, 0.037, 0.050];
    B   = [0.110, 0.130, 0.100, 0.075, 0.078, 0.052, 0.058, 0.040, 0.054];
  } else {
    pts = [[-0.78, 1.22, z(0.165)], [-0.80, 0.95, z(0.165)], [-0.88, 0.71, z(0.160)], [-0.98, 0.54, z(0.145)], [-0.955, 0.40, z(0.140)], [-0.91, 0.20, z(0.140)], [-0.87, 0.115, z(0.140)], [-0.84, 0.068, z(0.140)]];
    A   = [0.110, 0.115, 0.082, 0.062, 0.043, 0.049, 0.037, 0.050];
    B   = [0.170, 0.185, 0.125, 0.095, 0.054, 0.057, 0.040, 0.054];
  }
  const g = buildLoft({ part: 'leg', ref: legRef, pts, A, B, seg: 10, rad: 24, capS: 0.04, capE: 0.0 });
  // hoof: truncated cone, sheared so the sole stays flat on the ground
  const h = 0.075;
  const hg = new THREE.CylinderGeometry(0.056, 0.071, h, 32, 3);
  const P = hg.attributes.position;
  const shear = Math.tan(0.62);
  for (let i = 0; i < P.count; i++) {
    const y = P.getY(i);
    P.setX(i, P.getX(i) * 1.12 + (-y) * shear);
    P.setZ(i, P.getZ(i) * 0.96);
  }
  hg.computeVertexNormals();
  const last = pts[pts.length - 1];
  hg.translate(last[0] + 0.012 + (front ? 0.014 : -0.0), h / 2 - 0.002, last[2]);
  if (!front) { /* hind hooves are slightly steeper; keep same shear */ }
  return { leg: g, hoof: hg };
}
const legGeos = [];
const hoofGeos = [];
for (const side of [-1, 1]) for (const front of [true, false]) {
  const { leg, hoof } = makeLeg(side, front);
  legGeos.push(leg); hoofGeos.push(hoof);
}
addMesh(toGeometry(legGeos));
for (const hg of hoofGeos) addMesh(hg, hoofMat);

// ---- muscle masses (shoulders, hindquarters, chest, forearm, gaskin) ----
for (const s of [-1, 1]) {
  addMesh(ellipsoid([-0.74, 1.15, s * 0.165], [0.30, 0.29, 0.105], [0, 0, 0.1]));        // hindquarter
  addMesh(ellipsoid([-0.80, 0.93, s * 0.16], [0.12, 0.22, 0.085], [0, 0, 0.15]));       // stifle / gaskin top
}

// ---- head (animated group, pivots at the poll) ----
const POLL = new THREE.Vector3(1.10, 1.92, 0);
const headGroup = new THREE.Group();
headGroup.position.copy(POLL);
horse.add(headGroup);
const toLocal = POLL.clone().negate();

const head = buildLoft({
  part: 'head', ref: [0, 0, 1], seg: 14, rad: 40, capE: 0.05, capS: 0.02,
  // a = depth (bridge→jaw), b = width
  pts: [[1.09, 1.89, 0], [1.19, 1.785, 0], [1.34, 1.65, 0], [1.455, 1.55, 0], [1.525, 1.49, 0]],
  A:   [0.105,            0.165,            0.118,            0.088,            0.079],
  B:   [0.092,            0.106,            0.076,            0.066,            0.064],
});
addMesh(toGeometry([head]), coatMat, headGroup, toLocal);

// muzzle lips & jaw masses
addMesh(ellipsoid([1.53, 1.495, 0], [0.07, 0.06, 0.066], [0, 0, -0.75], 'head'), coatMat, headGroup, toLocal)
  .material = coatMat;
for (const s of [-1, 1]) {
  addMesh(ellipsoid([1.205, 1.755, s * 0.065], [0.09, 0.095, 0.034], [0, 0, 0.9], 'body'), coatMat, headGroup, toLocal); // cheek/masseter
  // brow ridge over the eye
  addMesh(ellipsoid([1.205, 1.86, s * 0.066], [0.040, 0.022, 0.026], [0, 0, -0.6], 'body'), coatMat, headGroup, toLocal);
}

// eyes + nostrils
const eyes = [];
for (const s of [-1, 1]) {
  const f = head.frameAtIdx(0.75);
  const lat = f.rb * 0.937 - 0.004;
  const pos = f.c.clone().addScaledVector(f.a, -f.ra * 0.35).addScaledVector(f.b, s * lat);
  const eye = new THREE.Mesh(new THREE.SphereGeometry(0.024, 32, 24), eyeMat);
  eye.position.copy(pos).add(toLocal);
  eye.scale.set(1.0, 0.92, 0.7);
  eye.lookAt(eye.position.clone().add(new THREE.Vector3(0, 0, s)));
  eye.castShadow = false;
  headGroup.add(eye);
  eyes.push(eye);
  // specular catch-light (small white sphere)
  const gl = new THREE.Mesh(new THREE.SphereGeometry(0.0055, 12, 8), new THREE.MeshBasicMaterial({ color: '#ffffff' }));
  gl.position.copy(eye.position).add(new THREE.Vector3(0.008, 0.008, s * 0.011));
  headGroup.add(gl);
  eye.userData.glint = gl;

  // nostril
  const fn = head.frameAtIdx(4.0);
  const np = fn.c.clone().addScaledVector(fn.a, -fn.ra * 0.45).addScaledVector(fn.b, s * fn.rb * 0.72);
  const nos = new THREE.Mesh(new THREE.SphereGeometry(1, 20, 14), nostrilMat);
  nos.scale.set(0.03, 0.016, 0.011);
  nos.position.copy(np).add(toLocal);
  nos.rotation.set(0, s * 0.35, -0.75);
  headGroup.add(nos);
}

// ears
const ears = [];
for (const s of [-1, 1]) {
  const ear = buildLoft({
    part: 'ear', ref: [0, 0, 1], seg: 8, rad: 20, capE: 0.045, capS: 0.01,
    pts: [[1.12, 1.915, s * 0.062], [1.135, 2.01, s * 0.078], [1.16, 2.095, s * 0.092]],
    A:   [0.026, 0.021, 0.014],
    B:   [0.040, 0.040, 0.026],
  });
  const pivot = new THREE.Group();
  pivot.position.set(1.12, 1.915, s * 0.062);
  headGroup.add(pivot);
  pivot.position.add(toLocal);
  const geo = toGeometry([ear]);
  geo.translate(-1.12, -1.915, -s * 0.062);
  addMesh(geo, coatMat, pivot);
  pivot.userData.side = s;
  pivot.rotation.z = -0.05;
  ears.push(pivot);
}

/* ------------------------------ hair -------------------------------- */

// hair lock ribbons that can be animated per vertex
const hairLocks = [];
function lockWidths(w) { return [w, w * 1.05, w * 0.8, w * 0.25]; }

function makeLock(pts, width, thick, tint) {
  // pts must have exactly 4 points
  const col = new THREE.Color().copy(C_BLACK).lerp(new THREE.Color('#3a2417'), tint);
  const A = lockWidths(width), B = lockWidths(thick);
  return buildLoft({
    part: 'hair', ref: [0, 0, 1], seg: 5, rad: 6, capE: width * 1.6,
    pts, A, B, color: () => col,
  });
}

// the neck centre-line is needed to seat the mane on the crest

// ---- mane ----
const maneData = [];
{
  const N = 78;
  for (let i = 0; i < N; i++) {
    const s = 0.04 + 0.92 * (i / (N - 1)) + rr(-0.004, 0.004);
    // neck loft includes a start cap point group; map to the "real" range (cap start adds 4 pts)
    const f = neck.frameAtIdx(s * 3);
    const crest = f.a.clone().multiplyScalar(-1);
    const base = f.c.clone().addScaledVector(crest, f.ra * 0.93).addScaledVector(f.b, rr(-0.012, 0.012));
    const side = 1, len = rr(0.26, 0.40) * (0.75 + 0.25 * Math.sin(s * 3));
    const j = () => rr(-0.012, 0.012);
    const sx = -0.02 - 0.02 * rnd();
    const zc = f.rb * 1.12 + 0.012;
    const pts = [
      [base.x, base.y, base.z],
      [base.x + sx * 0.5 + j(), base.y - len * 0.12, base.z + side * zc * 0.55],
      [base.x + sx * 1.0 + j(), base.y - len * 0.55, side * (zc + 0.004) + j()],
      [base.x + sx * 1.3 + j() + 0.02, base.y - len, side * (zc + 0.025) + j()],
    ];
    maneData.push(makeLock(pts, rr(0.020, 0.032), 0.006, rnd() * 0.5));
  }
  // forelock, falls over the forehead
  for (let i = 0; i < 9; i++) {
    const f = head.frameAtIdx(0.05 + rnd() * 0.3);
    const top = f.a.clone().multiplyScalar(-1);
    const base = f.c.clone().addScaledVector(top, f.ra * 0.95).addScaledVector(f.b, rr(-0.05, 0.05));
    const dirAlong = f.t.clone();
    const L = rr(0.09, 0.15);
    const outw = top.clone();
    const mk = (u, o, g) => {
      const p = base.clone().addScaledVector(dirAlong, u * L).addScaledVector(outw, o).add(new THREE.Vector3(0, -g, 0));
      return [p.x, p.y, p.z + (p.z > 0 ? 1 : -1) * u * 0.01];
    };
    maneData.push(makeLock([mk(0, 0, 0), mk(0.3, 0.014, 0.004), mk(0.65, 0.018, 0.02), mk(1.0, 0.012, 0.05)], rr(0.014, 0.022), 0.005, rnd() * 0.4));
  }
}

// ---- tail ----
const tailData = [];
{
  const N = 130;
  for (let i = 0; i < N; i++) {
    const jz = rr(-1, 1), jy = rr(-1, 1);
    const root = [-1.00 + rr(-0.01, 0.01), 1.43 + jy * 0.015, jz * 0.022];
    const L = rr(0.78, 1.0);   // vertical drop
    const sp = 0.4 + 0.8 * rnd();
    const pts = [
      root,
      [-1.10 + rr(-0.01, 0.01), 1.425 + jy * 0.02, jz * 0.04 * sp + jz * 0.02],
      [-1.20 + rr(-0.02, 0.02), 1.28, jz * 0.07 * sp + jz * 0.02],
      [-1.265 + rr(-0.03, 0.03), 1.43 - L * 0.85 + (1 - L) * 0.1, jz * 0.115 * sp + jz * 0.02],
    ];
    // last point further down: make the lock long
    pts[3][1] = 1.43 - L;
    tailData.push(makeLock(pts, rr(0.022, 0.036), 0.006, rnd() * 0.5));
  }
  // tail dock (bare top part of the tail)
  addMesh(toGeometry([buildLoft({
    part: 'body', ref: [0, 0, 1], seg: 8, rad: 16, capE: 0.02,
    pts: [[-0.93, 1.42, 0], [-1.03, 1.42, 0], [-1.12, 1.40, 0]],
    A: [0.05, 0.04, 0.03], B: [0.04, 0.035, 0.028],
  })]));
}

function hairMesh(list) {
  const geo = toGeometry(list);
  geo.userData.rest = Float32Array.from(geo.attributes.position.array);
  // per-vertex sway weight (0 at root → 1 at tip) and phase
  const cnt = geo.attributes.position.count;
  const w = new Float32Array(cnt), ph = new Float32Array(cnt);
  let o = 0;
  for (const d of list) {
    const phase = rnd() * TAU;
    const rings = (d.count - 2) / 7; // rad 6 → 7 verts per ring, +2 cap centres
    for (let i = 0; i < d.count; i++) {
      let r = Math.floor(i / 7);
      if (i >= d.count - 2) r = (i === d.count - 2) ? 0 : rings - 1;
      w[o + i] = r / (rings - 1);
      ph[o + i] = phase;
    }
    o += d.count;
  }
  geo.userData.w = w; geo.userData.ph = ph;
  const m = new THREE.Mesh(geo, hairMat);
  m.castShadow = true; m.receiveShadow = true; m.frustumCulled = false;
  horse.add(m);
  return geo;
}
const maneGeo = hairMesh(maneData);
const tailGeo = hairMesh(tailData);

function animateHair(geo, time, strength, swish) {
  const P = geo.attributes.position, rest = geo.userData.rest, w = geo.userData.w, ph = geo.userData.ph;
  for (let i = 0; i < P.count; i++) {
    const f = w[i] * w[i];
    const rx = rest[i * 3], ry = rest[i * 3 + 1], rz = rest[i * 3 + 2];
    const dz = (Math.sin(time * 1.4 + ph[i] + ry * 4) * strength + swish) * f;
    const dx = Math.sin(time * 1.1 + ph[i] * 1.7) * strength * 0.5 * f;
    P.setXYZ(i, rx + dx, ry, rz + dz);
  }
  P.needsUpdate = true;
}

/* ------------------------------ camera ------------------------------ */

const camera = new THREE.PerspectiveCamera(34, innerWidth / innerHeight, 0.1, 120);
camera.position.set(3.9, 1.9, 4.4);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0.1, 1.0, 0);
controls.enableDamping = true;
controls.minDistance = 1.2;
controls.maxDistance = 14;
controls.maxPolarAngle = Math.PI / 2 - 0.02;
controls.autoRotate = true;
controls.autoRotateSpeed = 0.8;
controls.addEventListener('start', () => { controls.autoRotate = false; });

// optional fixed views for screenshots:  ?view=side|front|back|top|head|rear
const view = new URLSearchParams(location.search).get('view');
if (view) {
  controls.autoRotate = false;
  const V = {
    side: [0.1, 1.0, 5.8], front: [6, 1.4, 0], back: [-6, 1.4, 0.001], top: [0.1, 7, 0.01],
    head: [2.4, 1.9, 1.3], rear: [-3.5, 1.5, 2.5], three: [3.9, 1.9, 4.4], hind: [-2.5, 1.2, 2.6],
  }[view];
  if (V) camera.position.set(...V);
  if (view === 'head') controls.target.set(1.3, 1.7, 0);
}
controls.update();

addEventListener('keydown', e => { if (e.key === 'r' || e.key === 'R') controls.autoRotate = !controls.autoRotate; });
addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

/* ------------------------------ animate ----------------------------- */

const t0 = performance.now();
let nextBlink = 2.5, blinkT = -1;
let nextFlick = 3, flickT = -1, flickEar = 0;
const still = !!view;

function tick() {
  const t = still ? 0.5 : (performance.now() - t0) / 1000;

  // head: slow breathing nod + gentle sway
  headGroup.rotation.z = Math.sin(t * 0.55) * 0.02 + Math.sin(t * 1.9) * 0.004;
  headGroup.rotation.y = Math.sin(t * 0.37) * 0.05;

  // ears: idle micro-motion + occasional flick
  if (!still && t > nextFlick && flickT < 0) { flickT = 0; flickEar = Math.random() < 0.5 ? 0 : 1; nextFlick = t + 3 + Math.random() * 5; }
  ears.forEach((e, i) => {
    const s = e.userData.side;
    e.rotation.x = s * (0.12 + Math.sin(t * 0.9 + i) * 0.03);
    e.rotation.z = -0.05 + Math.sin(t * 0.7 + i * 2) * 0.03;
    if (flickT >= 0 && i === flickEar) e.rotation.x += s * Math.sin(Math.min(flickT, 0.3) / 0.3 * Math.PI) * 0.35;
  });
  if (flickT >= 0) { flickT += 1 / 60; if (flickT > 0.3) flickT = -1; }

  // blink
  if (!still && t > nextBlink && blinkT < 0) { blinkT = 0; nextBlink = t + 2.5 + Math.random() * 4; }
  let lid = 1;
  if (blinkT >= 0) { blinkT += 1 / 60; lid = 1 - Math.sin(Math.min(blinkT / 0.18, 1) * Math.PI) * 0.92; if (blinkT > 0.18) blinkT = -1; }
  for (const e of eyes) { e.scale.y = 0.92 * lid; e.userData.glint.visible = lid > 0.5; }

  // hair
  animateHair(maneGeo, t, 0.012, Math.sin(t * 0.8) * 0.01);
  animateHair(tailGeo, t, 0.02, Math.sin(t * 0.6) * 0.05 + Math.sin(t * 1.7) * 0.015);

  controls.update();
  renderer.render(scene, camera);
  requestAnimationFrame(tick);
}
tick();
