# Horse — three.js

A procedurally modeled, animated bay horse rendered with [three.js](https://threejs.org).
Everything (model, materials, animation) is built in code — no external model files.

## Run

The page uses ES modules, so it must be served over HTTP (not `file://`):

```sh
python3 -m http.server 8000
# then open http://localhost:8000/
```

`three@0.180.0` is vendored under `vendor/three/` (including the `three.core.js`
chunk that `three.module.js` imports), so no network access is needed at runtime.

## Controls

- Drag to orbit, scroll to zoom (OrbitControls).
- Buttons switch gait: **Walk**, **Trot**, **Gallop** (different cadence, stride
  amplitude, and leg phasing — diagonal pairs for walk/trot, staggered for gallop).
- Optional debug camera: `?cam=<azimuthRad>,<elevationRad>,<distance>`.

## Structure

- `index.html` — scene, lighting, materials, and the horse rig/animation.
- `vendor/three/` — three.js module build + OrbitControls addon.

The horse is assembled from primitives (capsules, spheres, tapered tubes built
with a custom variable-radius `taperedTube` helper). Legs are two-segment rigs
(upper/lower + hoof) with knee/hock flexion peaking mid-swing; the neck and head
are nested pivot groups so gait bob propagates naturally.