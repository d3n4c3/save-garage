// Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
// The Body sliders' "View in 3D" preview (GitHub #465) shapes the SAME real character body the Wardrobe's 3D view uses:
// app.js loads Lucia's or Jason's base model through the models3d plumbing (viewer3d.js loadBase), then hands this
// module's bodyPose() to viewer.setPose(). Nothing is downloaded or embedded here; this file is pure maths, no three.js
// and no game asset. It turns the Body slider amounts into a body shape {bones: {name: {s}}} the viewer lays over the
// base skeleton's rest pose, so the real mesh morphs the way the game's body sliders do. Since 1.64.0 the preview runs
// the Wardrobe's own idle animation (ui/wardrobe/viewer-idle.js) over this shape, so the body breathes and shifts while
// a slider reshapes it; the idle only turns bones (quaternions), this only scales them, so the two never fight.
//
// APPROXIMATE. The game's body sliders are blend shapes on its own rig; here we scale the matching skeleton bones, which
// is an honest approximation of that blend on the real body (the section's banner says so). A slider left alone (absent)
// contributes nothing, so a region no slider touched comes out at its rest size and is left out of the pose, never
// guessed. Weight and Chest: volume axes run -1 to +1, Muscle 0 to 1, Butt: shape and Thigh: upper width 0 to 1 (the
// same names the sliders carry, see app.js CL_SLIDER_HELP). Region names that are not in the dict keep the bone at rest.
//
// Every size (girth) slider maps to a bone scale here: the twelve Weight axes, the fourteen Muscle axes, Chest: volume,
// Butt: shape and Thigh: upper width. The three vertical-position sliders (Chest: height, Chest: lift, Hip: height) move
// a feature up or down, which the game does with blend shapes; the shared body rig has no bone to scale for them (and a
// setPose translation would need each bone's rest position, which a body shape does not carry), so they are left at
// rest here rather than faked. The banner over the preview frames the whole thing as approximate.
//
// WHY UNIFORM SCALE. Each bone is scaled the same on x, y and z. Uniform scale commutes with a bone's rest rotation, so
// there is no shear where the skeleton turns (the spine into an arm, the pelvis into a splayed thigh) and no axis to get
// backwards. A girth change grows its segment a touch in length too, which reads as a bigger or smaller person; the game
// blend is finer, but this stays smooth and can never spike, invert or go NaN. Each bone's LOCAL scale is its intended
// world girth over its parent's, down the standard RAGE skeleton (SKEL_Pelvis -> SKEL_Spine_Root -> SKEL_Spine0..6, and
// the limbs off those), so one region's size does not cascade into the next, and the head, hands and feet are held at
// their own size over the neck, forearms and calves.

const clamp = (v, lo, hi) => (Number.isFinite(v) ? (v < lo ? lo : v > hi ? hi : v) : lo);

// the lowest and highest world girth a region may reach, so a maxed slider is clearly visible but still a body
export const BODY_MIN = 0.80;
export const BODY_MAX = 1.34;

// A body shape for viewer3d's setPose, from the Body slider amounts. regions: {sliderName: amount}. Returns
// {bones: {boneName: {s: [x, y, z]}}} with only the bones that move; an untouched region is left out (rest pose).
export function bodyPose(regions) {
  regions = regions || {};
  const w = n => clamp(regions[n] ?? 0, -1, 1);       // Weight / Chest / Hip axes, -1 to +1
  const m = n => clamp(regions[n] ?? 0, 0, 1);        // Muscle axes, 0 to 1
  const p = n => clamp(regions[n] ?? 0, 0, 1);        // Butt: shape, Thigh: upper width, 0 to 1 (absent is 0 = base)
  const F = x => clamp(x, BODY_MIN, BODY_MAX);        // a region's world girth: never collapses or spikes

  // the world girth of each region (1 is rest). An absent slider adds 0, so a region with no slider touched is 1.
  // Weight axes run slim (-1) to full (+1); Muscle axes 0 to 1 always ADD girth (more muscle = a fuller segment, the
  // honest read of a bone scale); Chest: volume is the headline chest/bust slider, so it carries the most weight on the
  // upper chest. Abs/obliques muscle adds only a touch (a firmed stomach is not a round one). The girth of butt and
  // hips sits on the pelvis, and feeds a little into the thigh tops so the seat and the legs grow together.
  const hip = F(1 + 0.16 * w('Weight: hip') + 0.10 * m('Muscle: hip')
    + 0.13 * p('Butt: shape') + 0.13 * w('Weight: butt') + 0.09 * m('Muscle: butt'));
  const lowBelly = F(1 + 0.18 * w('Weight: belly') + 0.10 * w('Weight: obliques')
    + 0.03 * m('Muscle: belly') + 0.03 * m('Muscle: obliques'));
  const waist = F(1 + 0.12 * w('Weight: belly') + 0.13 * w('Weight: obliques')
    + 0.02 * m('Muscle: belly') + 0.04 * m('Muscle: obliques'));
  const chest = F(1 + 0.20 * w('Chest: volume') + 0.13 * w('Weight: chest') + 0.10 * w('Weight: back')
    + 0.15 * m('Muscle: chest') + 0.11 * m('Muscle: back'));
  const neck = F(1 + 0.15 * w('Weight: neck') + 0.13 * m('Muscle: neck'));
  const shoulder = F(1 + 0.16 * w('Weight: shoulder') + 0.16 * m('Muscle: shoulder'));
  const armBulk = Math.max(m('Muscle: upper arm'), m('Muscle: biceps'), m('Muscle: triceps'));
  const upperArm = F(1 + 0.16 * w('Weight: upper arm') + 0.18 * armBulk);
  const forearm = F(1 + 0.15 * w('Weight: forearm') + 0.15 * m('Muscle: forearm'));
  const thigh = F(1 + 0.16 * w('Weight: thigh') + 0.15 * m('Muscle: thigh') + 0.13 * p('Thigh: upper width')
    + 0.05 * p('Butt: shape') + 0.05 * w('Weight: butt'));
  const calf = F(1 + 0.15 * w('Weight: calf') + 0.14 * m('Muscle: calf'));

  const bones = {};
  // local = this region's world girth over its parent's; skip a bone that would sit at its parent's size (no change
  // from rest down this chain), so an untouched region never writes a bone
  const set = (name, world, parentWorld) => {
    const local = world / parentWorld;
    if (!Number.isFinite(local) || Math.abs(local - 1) < 1e-3) return;
    bones[name] = {s: [local, local, local]};
  };
  // trunk, bottom to top: pelvis (hips), the lower spine (belly), the mid spine (waist), the upper spine (chest). The
  // spine bones above the one set here inherit its size, so the chest size reaches the clavicles and neck that hang off
  // the top of the spine, whichever spine bone that is.
  set('SKEL_Pelvis', hip, 1);
  set('SKEL_Spine_Root', lowBelly, hip);
  set('SKEL_Spine1', waist, lowBelly);
  set('SKEL_Spine2', chest, waist);
  // neck over the chest, and the head held at its own size over the neck
  set('SKEL_Neck0', neck, chest);
  set('SKEL_Head', 1, neck);
  // both sides: shoulder off the chest, the arm down from it, and the hand held at its own size; the leg down from the
  // hip, and the foot held at its own size
  for (const s of ['L', 'R']) {
    set(`SKEL_${s}_Clavicle`, shoulder, chest);
    set(`SKEL_${s}_UpperArm`, upperArm, shoulder);
    set(`SKEL_${s}_Forearm`, forearm, upperArm);
    set(`SKEL_${s}_Hand`, 1, forearm);
    set(`SKEL_${s}_Thigh`, thigh, hip);
    set(`SKEL_${s}_Calf`, calf, thigh);
    set(`SKEL_${s}_Foot`, 1, calf);
  }
  return {bones};
}

export default bodyPose;

// ---- the game's own body-shape poses (experimental). Ported from romeroej2's upstream PR #464
// (https://github.com/NotHGM/save-garage/pull/464, ui/body-preview.js: controlName, poseDelta, blendPose), with thanks.
// The Wardrobe manifest lists, per character, the game's body-shape pose files (character.poses: neutral and one
// gc<control>+1 / -1 file per rig control). Each file holds absolute local bone transforms {t, r, s}. The change a
// control makes is the target against neutral (poseDelta); each slider's change is scaled by its amount and laid on top
// of the model's own rest pose (blendPose), then handed to viewer3d.js setPose, which the idle animation turns on top of.
// Only the Weight controls have -1 files; for a negative amount of a control with only +1, the +1 change is mirrored
// (negated move, inverted turn, reciprocal scale), which is an estimate and is reported back as such.
// Pure maths on plain arrays, no three.js, so the tests can import it in Node.

export function controlName(label) {
  const [group, part] = String(label).split(': ');
  if (group === 'Muscle' || group === 'Weight') {
    return 'gc' + group.toLowerCase() + (part === 'obliques' ? 'muffin' : part.replaceAll(' ', ''));
  }
  return ({
    'Chest: height': 'gcchestheight', 'Chest: lift': 'gcbreastheight',
    'Chest: volume': 'gcbreasts', 'Butt: shape': 'gcbutt',
    'Hip: height': 'gchipheight', 'Thigh: upper width': 'gchipwidth',
    'Breasts: plastic': 'gcplasticbreasts', 'Breasts: spacing': 'gcbreastspacing',
    'Belly: roundness': 'gcbellyround'
  })[label];
}

const qNorm = q => { const l = Math.hypot(q[0], q[1], q[2], q[3]) || 1; return [q[0] / l, q[1] / l, q[2] / l, q[3] / l]; };
const qInv = q => { const n = q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3] || 1; return [-q[0] / n, -q[1] / n, -q[2] / n, q[3] / n]; };
const qMul = (a, b) => [
  a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
  a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
  a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
  a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
function qSlerp(a, b, t) {                       // THREE.Quaternion.slerp, shortest path
  let [x, y, z, w] = b;
  let cos = a[0] * x + a[1] * y + a[2] * z + a[3] * w;
  if (cos < 0) { cos = -cos; x = -x; y = -y; z = -z; w = -w; }
  if (cos > 0.9995) return qNorm([a[0] + t * (x - a[0]), a[1] + t * (y - a[1]), a[2] + t * (z - a[2]), a[3] + t * (w - a[3])]);
  const th = Math.acos(cos), s = Math.sin(th), s1 = Math.sin((1 - t) * th) / s, s2 = Math.sin(t * th) / s;
  return [a[0] * s1 + x * s2, a[1] * s1 + y * s2, a[2] * s1 + z * s2, a[3] * s1 + w * s2];
}
const arr = v => (Array.isArray(v) ? v : v && typeof v.toArray === 'function' ? v.toArray() : null);
// rest: viewer3d's base.rest, a Map name -> [position, quaternion, scale] (three.js objects), or plain arrays
function restOf(rest, key) {
  const v = rest instanceof Map ? rest.get(key) : rest?.[key];
  if (!v) return null;
  const t = arr(v[0]), r = arr(v[1]), s = arr(v[2]);
  return t && r && s ? {t, r: qNorm(r), s} : null;
}
const has = rest => key => !!(rest instanceof Map ? rest.get(key) : rest?.[key]);

// the change one pose file makes against neutral, per bone: {t: move, r: turn, s: scale ratio}. A bone or field a file
// leaves out is the model's own rest value, as in #464.
export function poseDelta(rest, neutral, target) {
  const changes = {};
  for (const key of new Set([...Object.keys(neutral || {}), ...Object.keys(target || {})])) {
    const home = restOf(rest, key);
    if (!home) continue;
    const read = (pose, f) => {
      const v = pose?.[key]?.[f];
      if (v == null) return home[f].slice();
      if (!Array.isArray(v) || v.length !== (f === 'r' ? 4 : 3) || !v.every(Number.isFinite)) return null;
      return f === 'r' ? qNorm(v) : v.slice();
    };
    const t0 = read(neutral, 't'), t1 = read(target, 't');
    const r0 = read(neutral, 'r'), r1 = read(target, 'r');
    const s0 = read(neutral, 's'), s1 = read(target, 's');
    if (!t0 || !t1 || !r0 || !r1 || !s0 || !s1) continue;
    const t = t1.map((x, i) => x - t0[i]);
    const r = qMul(r1, qInv(r0));
    const s = s1.map((x, i) => (s0[i] ? x / s0[i] : 1));
    if (!s.every(x => Number.isFinite(x) && x > 0)) continue;
    if (t.every(x => Math.abs(x) < 1e-6) && Math.abs(r[3]) > 1 - 1e-12 && s.every(x => Math.abs(x - 1) < 1e-6)) continue;
    changes[key] = {t, r, s};
  }
  return changes;
}

// deltas: Map or object '<control>+1' / '<control>-1' -> poseDelta result.
// Returns {bones: {name: {t, r, s}}} for setPose, the slider labels drawn from the game data (game), those drawn from a
// mirrored +1 file (estimated), and those with no usable game data (fallback: {label: amount}) for bodyPose.
export function blendPose(rest, deltas, amounts) {
  const get = k => (deltas instanceof Map ? deltas.get(k) : deltas?.[k]);
  const mixed = new Map(), fallback = {}, game = [], estimated = [];
  for (const label of Object.keys(amounts || {}).sort()) {
    const value = amounts[label], control = controlName(label);
    if (!control || !Number.isFinite(value) || !value) continue;
    const minus = value < 0 && !!get(control + '-1');
    const delta = get(control + (minus ? '-1' : '+1'));
    if (!delta || !Object.keys(delta).length) { fallback[label] = value; continue; }
    const w = minus ? -value : value;
    if (!minus && value < 0) estimated.push(label); else game.push(label);
    for (const [key, change] of Object.entries(delta)) {
      if (!mixed.has(key)) { const h = restOf(rest, key); if (!h) continue; mixed.set(key, h); }
      const b = mixed.get(key), a = Math.abs(w);
      b.t = b.t.map((x, i) => x + change.t[i] * w);
      const q = qSlerp([0, 0, 0, 1], change.r, a);
      b.r = qNorm(qMul(w < 0 ? qInv(q) : q, b.r));
      const sc = change.s.map(x => 1 + (x - 1) * a);
      b.s = b.s.map((x, i) => (w < 0 ? x / sc[i] : x * sc[i]));
    }
  }
  const bones = {};
  for (const [key, b] of mixed) bones[key] = {t: b.t, r: b.r, s: b.s};
  return {bones, game, estimated, fallback};
}

// every pose file the preview wants for one character: neutral and the gc controls' +1 / -1 files, from the manifest's
// character.poses ({name: url}). Returns {name: url}.
export function poseFiles(poses) {
  const out = {};
  for (const [k, url] of Object.entries(poses || {})) {
    if ((k === 'neutral' || /^gc[a-z]+[+-]1$/.test(k)) && typeof url === 'string') out[k] = url;
  }
  return out.neutral ? out : {};
}
