// English: what the process says in codes (docs/PROTOCOL.md) and what the controllers report, in
// words. tests/test_page.py checks that every code of the protocol has an entry in every language.

const round = (v) => Math.round(v);

const REFUSALS = {
  bad_command: (p) => `Bad command: field "${p.field}"`,
  out_of_reach: (p) => `Point out of reach: ${round(p.over)} mm beyond full extension`,
  too_close: () => 'Point too close to the J1 axis',
  height_out_of_range: (p) => `Height ${round(p.z)} mm is outside the lift's travel`,
  joint_limit: (p) => `Joint J${p.joint} would go to ${p.angle}°, its limits are ${p.min}…${p.max}°`,
  head_in_link: () => 'The phone would hit link 2 there: raise the lens',
  bad_step: (p) => `Bad step: field "${p.field}"`,
  no_program: (p) => `No program "${p.name}"`,
  program_exists: (p) => `Program "${p.name}" already exists`,
  empty_program: (p) => `Program "${p.name}" has no steps`,
  no_step: (p) => `No step ${p.step}`,
  no_recording: (p) => `No recording "${p.name}"`,
  busy: () => 'The arm is moving: stop it first',
  sim_only: () => 'The arm is moved from the page only in the simulator: guide it by hand',
  motor_on: (p) => `Motor ${p.joint} is on: settings and zero are written to a controller only with its motor off`,
  no_controller: (p) => `Joint ${p.joint} has no controller: it is not installed`,
  bad_answer: (p) => `Controller ${p.joint} answered something else than asked (${p.said}). Settings not taken, read again`,
  no_answer: (p) => `Controllers do not answer: ${p.joints.join(', ')}`,
  fault: (p) => `Controller ${p.joint} fault, code ${p.fault}`,
  watchdog: (p) => `Controller ${p.joint} switched off on timeout`,
  move_timeout: (p) => `The arm did not arrive in ${round(p.seconds)} s: an obstacle or a low torque limit`,
  not_at_rest: () => 'The arm does not settle after a stop',
  inspection_off: () => 'Zone Inspect is not connected: no inspect.json file',
  inspection_unreachable: () => 'Zone Inspect does not answer',
  inspection_refused: (p) => 'Zone Inspect: ' + (INSPECT[p.reason] || p.text || p.reason),
  no_picture: () => 'This picture is no longer kept: take the frame again',
  no_marks: (p) => `Program "${p.name}" has no marks: mark zones with the "Mark" button`,
  not_at_point: (p) => `The lens is not at the point of step ${p.step}: bring the arm to the point before this frame first`,
  mark_not_found: (p) => `Mark, zone ${p.zone}: the zone was not found in the frame`,
  mark_not_reached: (p) => `Mark, zone ${p.zone}: could not home in, ${p.off} mm left`,
  fit_unsound: (p) => `The fit was not taken: shift ${p.shift} mm, turn ${p.turn}° is more than allowed`,
  link_down: () => 'No link to the control process',
};

// Zone Inspect's own reasons, where the operator can do something about them.
const INSPECT = {
  code_not_found: 'the board code cannot be read: closer, sharper, less glare',
  wrong_board: 'this board belongs to another product',
  recipe_not_found: 'no published recipe with the program\'s name',
  camera_offline: 'the phone is offline: open the camera page on it',
  camera_busy: 'the phone is busy with another frame',
  camera_timeout: 'the phone did not send the frame in time',
  no_board: 'no board started: the program has no serial number frame before the zones',
  no_zones: 'no zone has been checked',
  zone_not_found: 'the recipe has no zone with this number',
  api_old: 'the Zone Inspect service is of an old version: it has no zone try and no pictures',
  image_gone: 'Zone Inspect no longer keeps this picture',
};

const NOTES = {
  arrived: () => 'Arrived',
  lift_done: () => 'Lift in place',
  parked: () => 'Lift lowered',
  stopped: () => 'Stopped',
  powered: () => 'Motors on',
  limp: () => 'Motors released, the lift holds',
  tour_done: () => 'Tour finished',
  program_done: (p) => `Program "${p.name}" done`,
  tour_point: (p) => `Tour: point (${p.x}, ${p.y})`,
  shot: (p) => `Frame: zone ${p.zone} (dry run, no inspection)`,
  board_started: (p) => `Board ${p.serial}` + (p.previous ? `, inspected before: ${p.previous}` : ''),
  zone_checked: (p) => `Zone ${p.zone}: ${ZONES[p.status] || p.status}`,
  board_done: (p) => `Board ${p.serial}: ${VERDICTS[p.verdict] || p.verdict}`,
  mark_found: (p) => `Mark, zone ${p.zone}: found ${p.off} mm from the taught point`,
  fitted: (p) => `Program "${p.name}" fitted by its marks (${p.marks}): shift ${p.shift} mm, turn ${p.turn}°`,
};

const STATUS = {
  no_link: () => 'No link to the control process',
  other_version: () => 'The control process is of another version than this page: restart the process and reload the page',
  fault: (st) => 'Fault: ' + refusal(st.fault),
  program: (st) => `Program "${st.run.name}", step ${st.run.step + 1}`,
  moving: () => 'Moving',
  off: () => 'Motors off',
  limp: () => 'Motors released, the lift holds',
  partial: () => 'Some motors are off',
  holding: () => 'Holding',
};

export const ZONES = { ok: 'ok', warn: 'attention', defect: 'DEFECT', not_matched: 'frame not matched' };
export const VERDICTS = { pass: 'PASS', fail: 'FAIL' };
// The controller's own codes (moteus register 0x00f). 32..52 are faults, 96 and up are limits in effect.
const FAULTS = {
  32: 'calibration fault', 33: 'motor driver fault', 34: 'overvoltage', 35: 'encoder fault',
  36: 'motor not calibrated', 37: 'PWM cycle overrun', 38: 'board overtemperature', 39: 'start outside travel limits',
  40: 'undervoltage', 41: 'settings changed while running', 42: 'no commutation angle', 43: 'no output position',
  44: 'driver did not enable', 45: 'stale command', 46: 'timing violation', 47: 'bemf without acceleration',
  48: 'invalid travel limits', 49: 'position error', 50: 'velocity error', 51: 'power stage overtemperature',
  52: 'motor overtemperature',
  96: 'limited by velocity', 97: 'limited by power', 98: 'limited by voltage', 99: 'limited by current',
  100: 'limited by board temperature', 101: 'limited by motor temperature', 102: 'limited by commanded torque',
  103: 'at a travel limit', 104: 'flux braking', 105: 'field weakening', 106: 'limited by power stage temperature',
};
export const fault = (code) => (code ? `${code} · ${FAULTS[code] || 'unknown code'}` : 'none');

export function refusal(error) {
  const make = REFUSALS[error.code];
  return make ? make(error.params || {}) : 'Refused: ' + error.code;
}

// The line under the status: how the last motion ended, or what it is doing.
export function note(n) {
  if (!n) return '';
  if (n.kind === 'refused') return 'Refused: ' + refusal(n);
  const make = NOTES[n.code];
  return make ? make(n.params || {}) : n.code;
}

export const status = (key, st) => STATUS[key](st);
