// What the page derives from the state. Pure functions: tested with `node --test web/tests`.

export const wrap = (deg) => ((deg + 180) % 360 + 360) % 360 - 180;

// Some motor is off, so the arm is led by hand.
export const isLimp = (target) => target.some((v) => v === null);

// The one word for what the arm is doing; texts.js has the sentence for each.
export function statusKey(live, st) {
  if (!live || !st) return 'no_link';
  if (st.fault) return 'fault';
  if (st.busy) return st.run && st.run.active ? 'program' : 'moving';
  if (!st.powered) return 'off';
  const off = st.target.map((v) => v === null);
  if (off.every((v) => !v)) return 'holding';
  return off.slice(0, 3).every((v) => v) && !off[3] ? 'limp' : 'partial';
}

// Joint angles the ghost arm shows: the pose being dragged, else the commanded pose,
// and only when it differs visibly from where the arm is.
export function ghostPose(edit, st, tolerance = 1.0) {
  if (!st) return null;
  const want = edit || (isLimp(st.target) ? null : st.target);
  if (!want) return null;
  return want.some((v, i) => Math.abs(wrap(v - st.q[i])) > tolerance) ? want : null;
}

// Where the X, Y, Z sliders stand: what is being dragged, else the commanded pose, else the actual one.
export function sliderPose(drag, st) {
  if (drag) return [drag.x, drag.y, drag.z];
  if (!st) return null;
  return (st.target_pose || st.pose).slice(0, 3);
}

// The zone a new "shot" step gets: the serial number first, then 1, 2, 3...
export function nextZone(steps) {
  const zones = steps.filter((s) => s.type === 'shot').map((s) => s.zone);
  if (!zones.includes('serial')) return 'serial';
  const numbers = zones.filter((z) => typeof z === 'number');
  return numbers.length ? Math.max(...numbers) + 1 : 1;
}

// Programs in the order of the list.
export const programNames = (programs) => Object.keys(programs).sort((a, b) => a.localeCompare(b));

// What changes in the scene between two states; the scene is redrawn only when this changes.
export function sceneKey(st, ghost, shown) {
  if (!st) return 'none';
  return st.q.map((v) => v.toFixed(2)).join() + '|' + (ghost ? ghost.map((v) => v.toFixed(1)).join() : '')
    + '|' + shown.join();
}
