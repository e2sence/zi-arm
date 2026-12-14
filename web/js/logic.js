// What the page derives from the state. Pure functions: tested with `node --test web/tests`.

export const wrap = (deg) => ((deg + 180) % 360 + 360) % 360 - 180;

// Some motor is off, so the arm is led by hand.
export const isLimp = (target) => target.some((v) => v === null);

// The one word for what the arm is doing; texts.js has the sentence for each.
export function statusKey(live, st, mismatch = false) {
  if (mismatch) return 'other_version';
  if (!live || !st) return 'no_link';
  if (st.fault) return 'fault';
  if (st.busy) return st.run && st.run.active ? 'program' : 'moving';
  if (!st.powered) return 'off';
  const off = st.target.map((v) => v === null);
  if (off.every((v) => !v)) return 'holding';
  return off.slice(0, 3).every((v) => v) && !off[3] ? 'limp' : 'partial';
}

// Joint angles the ghost arm shows: the pose being dragged, else the commanded pose,
// and only when it differs visibly from where the arm is. While the joints are being set up it
// shows the zero pose instead, so the operator sees how the arm must stand.
export function ghostPose(edit, st, tolerance = 1.0, settingUp = false) {
  if (!st) return null;
  if (settingUp) return st.q.map(() => 0);             // joint set-up: the pose that is declared as the zeros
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

// A value typed next to a slider: a whole number inside the slider's range, or null when it is not a number.
export function typed(text, min, max) {
  const v = Number(String(text).replace(',', '.'));
  if (String(text).trim() === '' || !Number.isFinite(v)) return null;
  return Math.max(Number(min), Math.min(Number(max), Math.round(v)));
}

// A controller setting: what arm.json wants against what the controller holds.
// 'unset': arm.json says nothing; 'same' within what a controller's 32-bit number can keep; 'differs'.
export function settingState(want, have) {
  if (want === null || want === undefined) return 'unset';
  if (have === null || have === undefined) return 'differs';
  return Math.abs(want - have) <= 1e-4 * Math.max(1, Math.abs(want), Math.abs(have)) ? 'same' : 'differs';
}

// What releasing an X, Y, Z slider does. Motors on: go there. Led by hand: the height is the lift's
// to reach; on a simulated arm X and Y are the hand, so the place of release is pushed once more,
// because the last preview of the drag may still be on its way and is dropped at release.
export function releaseOf(byHand, sim, axis, d) {
  if (!byHand) return { send: { op: 'goto', x: d.x, y: d.y, z: d.z, yaw: 0 } };
  if (axis === 2) return { send: { op: 'lift', z: d.z } };
  return sim ? { push: d } : {};
}

// The zone a new "shot" step gets: the serial number first, then 1, 2, 3...
export function nextZone(steps) {
  const zones = steps.filter((s) => s.type === 'shot').map((s) => s.zone);
  if (!zones.includes('serial')) return 'serial';
  const numbers = zones.filter((z) => typeof z === 'number');
  return numbers.length ? Math.max(...numbers) + 1 : 1;
}

// Programs in the order of the list.
// One line of the controllers table. A lost answer, a fault, a timeout or no supply marks the row.
// Controller codes 32..52 are faults; 96 and up only say what limits the output at the moment.
export function controllerRow(j, asked) {
  const lost = Math.max(0, asked - j.heard);
  const faulty = j.mode === 'fault' || j.mode === 'timeout' || (j.fault > 0 && j.fault < 96);
  return { ...j, lost, answers: lost ? `${j.heard} из ${asked}, потеряно ${lost}` : `${j.heard} из ${asked}`,
    alarm: lost > 0 || faulty || j.voltage < 10 };
}

// How close the longest gap between command exchanges came to the controllers' watchdog.
export function cycleMargin(cycleMs, watchdogMs) {
  return cycleMs >= watchdogMs ? 'over' : cycleMs >= watchdogMs / 2 ? 'near' : 'ok';
}

export const programNames = (programs) => Object.keys(programs).sort((a, b) => a.localeCompare(b));

// One moment of a recording (docs/PROTOCOL.md, the motion journal) in the shape of a state,
// so the scene can show it as it shows the live arm.
export function replayFrame(recording, index) {
  const row = recording.rows[Math.max(0, Math.min(recording.rows.length - 1, index))];
  const at = (column) => row[recording.columns.indexOf(column)];
  return { t: at('t'), q: at('q'), target: at('target'), pose: at('pose'), torque: at('torque'), mode: at('mode') };
}

// "20261205-113214-move_timeout" -> "05.12 11:32:14 · move_timeout"
export function recordingTitle(name) {
  const m = /^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})-(.*)$/.exec(name);
  return m ? `${m[3]}.${m[2]} ${m[4]}:${m[5]}:${m[6]} · ${m[7]}` : name;
}

// The events of a recording within a second of a moment, as codes.
export function eventsNear(recording, t, window = 1.0) {
  return recording.events.filter((e) => Math.abs(e.t - t) <= window)
    .map((e) => (e.value && e.value.code) || (e.kind === 'run' ? `step ${e.value.step + 1}` : e.kind));
}

// The speed-against-time picture of a move (pace_read: ramp, peak, time) as the points of an SVG
// polyline in a box w by h, whose full width is tMax seconds and full height vMax degrees/s.
export function profilePoints(p, tMax, vMax, w, h) {
  const at = (t, v) => +(t / tMax * w).toFixed(1) + ',' + +(h - v / vMax * h).toFixed(1);
  return [at(0, 0), at(p.ramp, p.peak), at(p.time - p.ramp, p.peak), at(p.time, 0)].join(' ');
}

// What changes in the scene between two states; the scene is redrawn only when this changes.
export function sceneKey(st, ghost, shown) {
  if (!st) return 'none';
  // to a tenth of a degree: a standing joint's reading flickers by hundredths, which no one can see
  return st.q.map((v) => v.toFixed(1)).join() + '|' + (ghost ? ghost.map((v) => v.toFixed(1)).join() : '')
    + '|' + shown.join();
}

// The zero pose seen from above, for joint set-up, in millimetres with X to the right and Y up
// the page (SVG's y is turned over): the links in one line along X, and for each turning joint
// the sector it may travel, counted from that line; a range need not be even about its zero.
export function zeroSketch(g, field, joints, r = 95) {
  const ahead = g.lift_bar + g.lens_ahead, axes = [0, g.L1, g.L1 + g.L2], lens = axes[2] + ahead;
  const at = (cx, deg) => [cx + r * Math.cos(deg * Math.PI / 180), -r * Math.sin(deg * Math.PI / 180)]
    .map((v) => +v.toFixed(1)).join(' ');
  const half = Math.max(field.size / 2, r) + 25;
  return {
    box: [-r - 25, -half, lens + r + 90, 2 * half],     // the phone reaches 39 mm past the lens
    line: axes.concat(lens).map((x) => x + ',0').join(' '),
    lens,
    field: [field.x0, -field.size / 2, field.size, field.size],
    sectors: axes.map((cx, i) => {
      const { min, max } = joints[i];                  // positive is counter-clockwise seen from above
      return `M ${cx} 0 L ${at(cx, min)} A ${r} ${r} 0 ${max - min > 180 ? 1 : 0} 0 ${at(cx, max)} Z`;
    }),
  };
}
