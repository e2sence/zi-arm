// English: the words the page's modules put on the screen themselves: labels, units, the lines of
// the tables and of the event log. The page's standing words in English are in en.page.js.
import { fault, note, refusal, VERDICTS, ZONES } from './en.js';

const round = (v) => Math.round(v);
export const MODES = { off: 'off', position: 'holding', fault: 'FAULT', timeout: 'TIMEOUT' };
// What a controller reports, in one line: mode, fault code if any, supply voltage, board temperature.
export function jointLine(j) {
  const mode = (MODES[j.mode] || j.mode) + (j.fault ? ' ' + j.fault : '');
  return `${mode} · ${j.voltage.toFixed(1)} V · ${j.temperature}°`;
}
export const ABSENT = 'not installed';
// The controllers' own settings, by their names in the controller (app/tuning.py, SETTINGS).
export const SETTINGS = {
  'servo.pid_position.kp': 'Stiffness kp, N·m per turn', 'servo.pid_position.ki': 'Integral term ki',
  'servo.pid_position.kd': 'Damping kd', 'servo.pid_position.ilimit': 'Integral term limit, N·m',
  'servo.max_current_A': 'Current limit, A', 'servopos.position_min': 'Travel limit, from, turns',
  'servopos.position_max': 'Travel limit, to, turns', 'servo.position_derate': 'Torque roll-off beyond the travel limit, turns',
  'servo.timeout_mode': 'On loss of commands: 12 stand, 10 hold, 0 release',
};
export const SETTING_STATES = { same: 'the controller has the same as arm.json', differs: 'the controller has another value',
  unset: 'no value set in arm.json' };
export const setting = (v) => (v === null ? 'not set' : String(+v.toPrecision(6)));
const fixed = (v, digits) => v.toFixed(digits);
export const REACH = 'Where the controller lets the joint go, joint degrees';
const end = (v) => (v === null ? 'no limit' : fixed(v, 1) + '°');
export const reach = (r) => (r.from === null && r.to === null ? 'no limits' : `from ${end(r.from)} to ${end(r.to)}`)
  + (r.inside ? '' : ` · on the page ${r.min}…${r.max}°`);
export const PACE = { velocity: 'velocity, degrees per second', accel: 'acceleration, degrees per second squared' };
export const paceTime = (t) => fixed(t, 2) + ' s';
export const paceLine = (p) => (p.time - 2 * p.ramp > 0.0005
  ? `ramp up ${fixed(p.ramp, 2)} s · steady ${fixed(p.time - 2 * p.ramp, 2)} s at ${fixed(p.peak, 0)} °/s · ramp down ${fixed(p.ramp, 2)} s`
  : `ramp up ${fixed(p.ramp, 2)} s to ${fixed(p.peak, 0)} °/s, then straight down: the joint does not reach its velocity`);
export const volts = (v) => v.toFixed(1) + ' V';
export const torque = (t) => t.toFixed(2) + ' N·m';
export function cycleLine(st, hello) {
  if (!st) return '—';
  return `longest gap ${st.cycle_ms} ms, the controllers wait ${hello.watchdog_ms} ms for a command`;
}
export const linkLine = (live, sim) => (!live ? 'no link to the control process'
  : sim ? 'simulator: no controllers and no pi3hat, the numbers are nominal' : 'pi3hat, CAN-FD bus');
export const JOINTS = ['Shoulder, MAD 1005', 'Elbow, MAD 1005', 'Head rotation, 8308', 'Lift, 8308'];
export const STEPS = { move: 'Move to point', shot: 'Zone frame', wait: 'Pause', park: 'Lower the lift' };

export function subtitle(live, limp, sim) {
  if (!live) return 'The arm of a Zone Inspect station.';
  if (!limp) return 'Release the slider and the arm moves.';
  return sim ? 'Motors released: the sliders move the arm as the operator\'s hand would. Height is set by the lift.'
    : 'Motors released: guide the arm by hand, set the height with the Z slider.';
}

export const mm = (v) => (Math.abs(v) < 0.5 ? 0 : Math.round(v)) + ' mm';
// Seconds before the end of a recording; never "-0.0".
export const seconds = (t) => (Math.abs(t) < 0.05 ? 0 : t).toFixed(1) + ' s';
export const degrees = (v) => v.toFixed(1) + '°';
// A joint's range beside its zero in joint set-up: "travel −10…+135°".
const signed = (v) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v);
export const travel = (j) => `travel ${signed(j.min)}…${signed(j.max)}°`;
// Where the lens is in the zero pose, to check the arm against the table.
export const zeroPose = ([x, y, z, yaw]) => `In this pose the lens is over X ${Math.round(x)}, Y ${Math.round(y)} mm of the table, `
  + `at a height of ${Math.round(z)} mm, the frame turned by ${Math.round(yaw)}°.`;
// The working screen's monitor: the live table's columns and the lines of the event log (events.js).
export const LIVE = ['Joint', 'Angle', 'Target', 'Error', 'Torque', 'Mode', 'Code', 'V', '°C', 'Lost'];
const num = (v, digits) => (v === null ? '—' : fixed(v, digits));
export const liveCells = (name, r) => [name, num(r.angle, 2), num(r.target, 2), num(r.error, 2), num(r.torque, 2),
  MODES[r.mode] || r.mode, r.fault || '', fixed(r.voltage, 1), r.temperature, r.lost || ''];
export const liveLine = (st) => `X ${num(st.pose[0], 1)}  Y ${num(st.pose[1], 1)}  Z ${num(st.pose[2], 1)} mm  `
  + `frame ${num(st.pose[3], 1)}°  ·  cycle gap up to ${st.cycle_ms} ms  ·  polls ${st.asked}`;
const EVENTS = {
  note: (e) => note(e.note),
  fault: (e) => 'Fault: ' + refusal(e.error),
  step: (e) => `Program "${e.name}": step ${e.step + 1}`,
  mode: (e) => `${e.joint}: ${MODES[e.mode] || e.mode}` + (e.fault ? `, code ${fault(e.fault)}` : ''),
  lost: (e) => `${e.joint}: answer lost, ${e.lost} of ${e.asked} in all`,
  cycle: (e) => `Command cycle: gap ${e.ms} ms`,
  sent: (e) => '→ ' + e.text,
  refused: (e) => '✗ ' + refusal(e.error),
  up: () => 'Link to the control process is up',
  down: () => 'Link to the control process is lost',
};
export const event = (e) => EVENTS[e.kind](e);
// The command cycle in the top bar: its longest gap, and answers lost by all controllers together.
export const cycleShort = (st) => `cycle up to ${st.cycle_ms} ms · lost ${st.joints.reduce((n, j) => n + Math.max(0, st.asked - j.heard), 0)}`;
// The Work tab, in large: the step and the board (events.js, nowView).
export const nowStep = (s) => (!s ? 'No program running' : s.active ? `Step ${s.n} of ${s.of}` : `Last step: ${s.n} of ${s.of}`);
export const nowAct = (s) => (STEPS[s.type] || s.type) + (s.type === 'move' ? ` · ${s.label || `${round(s.x)}, ${round(s.y)}, ${round(s.z)}`}`
  : s.type === 'shot' ? ` · ${s.zone}` : s.type === 'wait' ? ` · ${s.s} s` : '');
export const nowBoard = (b) => (b.serial || 'Board: reading the number') + (b.verdict ? ' — ' + (VERDICTS[b.verdict] || b.verdict) : '');
export const nowZones = (b) => `Zones checked: ${b.checked}` + (b.bad ? ` · not ok: ${b.bad}` : '');
// What the modules say themselves.
export const conn = (live, sim) => (!live ? 'no link' : sim ? 'simulator' : 'robot');
export const answers = (r, asked) => `${r.heard} of ${asked}` + (r.lost ? `, lost ${r.lost}` : '');
export const CAMERA_FAKE = 'imitation: no phone needed';
export const phone = (online) => (online ? 'Phone online' : 'Phone not connected');
export const REPLAY = { play: 'Play the recording on the model', none: 'No recordings yet.', banner: 'RECORDING' };
export const axisLabel = (name, unit) => `${name}, ${unit === 'mm' ? 'mm' : 'degrees'}`;
export const commanded = (target) => (target === null ? 'motor off' : 'commanded ' + degrees(target));
export const PROGRAMS = { none: 'no programs yet', remove: 'Delete', sure: 'Sure?',
  create: 'Create a program: its name must match the name of the recipe in Zone Inspect.',
  empty: 'No steps. Aim the lens and press "+ Point here".' };
export const programOption = (name, steps) => `${name}  ·  ${steps} steps`;
export const changed = (when) => `changed ${when}`;
export const SETUP = { saved: 'Written to arm.json.', here: '0° here',
  unsaved: 'Taken until restart: the process runs on the sample settings, nothing is written to a file.' };
export const zeroTitle = (n) => `Joint J${n} is at its zero now`;
export const flipTitle = (n) => `Joint J${n} counts the wrong way: reverse it`;
export const VIEWS = ['Front', 'Back', 'Right', 'Left', 'Top', 'Bottom'];
export const STEP = { mark: 'Mark', markTitle: 'Make this zone a mark for fitting: the lens must stand at the point before this frame; how the zone lies in the frame is recorded. Again: unmark', try: 'Try', tryTitle: 'Take a frame and check it against this zone of the recipe: nothing is written to a board', label: 'Point label', labelHint: 'label', zone: 'Zone', pause: 'Pause, seconds', seconds: ', s', here: 'Here',
  hereTitle: 'Write the lens\'s current position into the step', run: 'Run only this step', up: 'Up', down: 'Down',
  remove: 'Delete the step', select: 'Select the step' };
export const CONF = { setting: 'Setting', apply: 'Write', take: 'Take', columns: 'arm.json · controller',
  applyTitle: 'Write the values of arm.json into the controller and save them there. This joint\'s motor must be off',
  takeTitle: 'Take what the controller has now as the values of arm.json' };
export const wantLabel = (joint, name) => `${joint}: ${name}, in arm.json`;
// A frame looked at and a zone tried while a program is taught (look.js).
export const LOOK = { frame: 'Frame', zone: 'Zone in the frame', reference: 'Reference', close: 'Close',
  now: 'A frame from the phone: nothing was checked.' };
export const tryLine = (r) => `Zone ${r.zone}${r.label ? ' ' + r.label : ''} tried: ${ZONES[r.status] || r.status}` + (r.verdict ? ` (${r.verdict})` : '') + '. Nothing was written to a board.';
const aside = (v, plus, minus) => (Math.abs(v) < 0.005 ? null : `${round(Math.abs(v) * 100)} % ${v > 0 ? plus : minus}`);
export const fitLine = (f) => (!f ? 'Where the zone is in the frame is not known.' : !f.aligned ? 'The board was not found in the frame.'
  : `${round(f.coverage * 100)} % of the zone is in the frame · zone centre ${[aside(f.offset[0], 'to the right', 'to the left'), aside(f.offset[1], 'below', 'above')].filter(Boolean).join(', ') || 'at the frame centre'}`
    + ` · turned by ${fixed(f.rotation_deg, 1)}°` + (f.view_deviation_deg == null ? '' : ` · viewpoint off by ${fixed(f.view_deviation_deg, 1)}°`));
// The program fitted to the board by its marks (app/register.py).
export const FIX = { reset: 'Reset', resetTitle: 'Forget the fit: the arm will go to the points as they were taught' };
export const fixLine = (fix, marks) => (fix ? `fitted ${fix.when} · marks ${fix.marks} · shift ${fixed(fix.shift, 1)} mm · turn ${fixed(fix.turn, 2)}°`
  : `marks ${marks} · not fitted: the fit is made before the first board is inspected`);
