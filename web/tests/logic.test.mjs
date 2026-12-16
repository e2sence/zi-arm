// Run: node --test web/tests   (test.sh does it when Node is installed)
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { profilePoints, controllerRow, lookFigures, cycleMargin, eventsNear, ghostPose, isLimp, nextZone, programNames, recordingTitle, releaseOf, replayFrame, sceneKey, settingState, sliderPose, typed,
  statusKey, wrap } from '../js/logic.js';
import { latestOnly, oncePer } from '../js/link.js';
import { texts } from '../js/texts.js';

const state = (over) => ({ q: [60, -120, 60, -30], target: [60, -120, 60, -30], pose: [408, 0, 110, 0],
  target_pose: [408, 0, 110, 0], busy: false, powered: true, fault: null, run: null, note: null, ...over });

test('wrap keeps angles in -180..180', () => {
  assert.equal(wrap(190), -170);
  assert.equal(wrap(-190), 170);
  assert.equal(wrap(45), 45);
});

test('statusKey names what the arm is doing', () => {
  assert.equal(statusKey(false, state()), 'no_link');
  assert.equal(statusKey(true, null), 'no_link');
  assert.equal(statusKey(false, null, true), 'other_version');
  assert.equal(statusKey(true, state()), 'holding');
  assert.equal(statusKey(true, state({ busy: true })), 'moving');
  assert.equal(statusKey(true, state({ busy: true, run: { name: 'A', step: 1, active: true } })), 'program');
  assert.equal(statusKey(true, state({ busy: true, run: { name: 'A', step: 1, active: false } })), 'moving');
  assert.equal(statusKey(true, state({ powered: false, target: [null, null, null, null] })), 'off');
  assert.equal(statusKey(true, state({ target: [null, null, null, -30] })), 'limp');
  assert.equal(statusKey(true, state({ target: [60, null, null, -30] })), 'partial');
  assert.equal(statusKey(true, state({ fault: { code: 'fault', params: { joint: 'J1', fault: 33 } } })), 'fault');
});

test('the ghost shows only a pose that differs from the arm', () => {
  assert.equal(ghostPose(null, state()), null);
  assert.deepEqual(ghostPose(null, state({ target: [70, -120, 60, -30] })), [70, -120, 60, -30]);
  assert.deepEqual(ghostPose([10, 0, 0, 0], state()), [10, 0, 0, 0]);
  assert.equal(ghostPose(null, state({ target: [null, null, null, -30] })), null);
  assert.equal(ghostPose([60.5, -120, 60, -30], state()), null);
  assert.equal(ghostPose(null, null), null);
});

test('sliders follow the drag, then the command, then the arm', () => {
  assert.deepEqual(sliderPose({ x: 1, y: 2, z: 3 }, state()), [1, 2, 3]);
  assert.deepEqual(sliderPose(null, state({ target_pose: [500, 10, 200, 0] })), [500, 10, 200]);
  assert.deepEqual(sliderPose(null, state({ target_pose: null })), [408, 0, 110]);
  assert.equal(sliderPose(null, null), null);
});

test('a controller setting is the same, different, or not set in arm.json', () => {
  assert.equal(settingState(250, 250), 'same');
  assert.equal(settingState(0.139, 0.13900000154972076), 'same');      // what a 32-bit number makes of 0.139
  assert.equal(settingState(250, 75), 'differs');
  assert.equal(settingState(0, 0.02), 'differs');
  assert.equal(settingState(-0.139, null), 'differs');                  // unset in the controller
  assert.equal(settingState(null, 4), 'unset');
});

test('a typed value is a whole number inside the slider range, or nothing', () => {
  assert.equal(typed('12', -17, 17), 12);
  assert.equal(typed('12,6', '-17', '17'), 13);
  assert.equal(typed('90', -17, 17), 17);
  assert.equal(typed('-90', -17, 17), -17);
  assert.equal(typed('', -17, 17), null);
  assert.equal(typed('abc', -17, 17), null);
});

test('releasing a slider commands the arm, or on a simulated arm led by hand pushes it there', () => {
  const d = { x: 400, y: 10, z: 150 };
  assert.deepEqual(releaseOf(false, true, 0, d), { send: { op: 'goto', x: 400, y: 10, z: 150, yaw: 0 } });
  assert.deepEqual(releaseOf(true, true, 2, d), { send: { op: 'lift', z: 150 } });
  assert.deepEqual(releaseOf(true, true, 1, d), { push: d });
  assert.deepEqual(releaseOf(true, false, 0, d), {});
});

test('a new shot gets the serial number first, then the next zone', () => {
  assert.equal(nextZone([]), 'serial');
  assert.equal(nextZone([{ type: 'shot', zone: 'serial' }]), 1);
  assert.equal(nextZone([{ type: 'shot', zone: 'serial' }, { type: 'move' }, { type: 'shot', zone: 4 }]), 5);
});

test('programs are listed in order; isLimp; sceneKey changes with the pose', () => {
  assert.deepEqual(programNames({ b: {}, a: {}, C: {} }), ['a', 'b', 'C']);
  assert.equal(isLimp([1, null, 3, 4]), true);
  assert.equal(isLimp([1, 2, 3, 4]), false);
  const a = sceneKey(state(), null, [true, true]);
  assert.equal(a, sceneKey(state({ note: { code: 'x' } }), null, [true, true]));
  assert.notEqual(a, sceneKey(state({ q: [61, -120, 60, -30] }), null, [true, true]));
  assert.equal(a, sceneKey(state({ q: [60.004, -120.01, 59.99, -30] }), null, [true, true]));   // a standing joint's flicker
  assert.notEqual(a, sceneKey(state({ q: [60.2, -120, 60, -30] }), null, [true, true]));
  assert.notEqual(a, sceneKey(state(), [1, 2, 3, 4], [true, true]));
  assert.notEqual(a, sceneKey(state(), null, [false, true]));
});

test('latestOnly sends the newest request that waited and shows every answer that comes', async () => {
  const seen = [];
  const gates = [];
  const ask = latestOnly((n) => new Promise((resolve) => gates.push(() => resolve(n))), (n) => seen.push(n));
  ask(1); ask(2); ask(3);
  assert.equal(gates.length, 1);                       // one in flight
  gates.shift()();
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(seen, [1]);                         // shown though 3 waits: a drag that never pauses still has a ghost
  gates.shift()();
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(seen, [1, 3]);                      // 2 was never sent
});

test('texts: refusals, notes and statuses read as sentences', () => {
  assert.match(texts.refusal({ code: 'out_of_reach', params: { x: 900, y: 0, over: 252.7 } }), /253 мм/);
  assert.match(texts.refusal({ code: 'joint_limit', params: { joint: 4, angle: -35, min: -30, max: 30 } }), /J4/);
  assert.equal(texts.refusal({ code: 'never_heard_of' }), 'Отказ: never_heard_of');
  assert.equal(texts.note(null), '');
  assert.match(texts.note({ kind: 'refused', code: 'head_in_link', params: { min_lift: -25 } }), /^Отказ: /);
  assert.equal(texts.note({ kind: 'done', code: 'program_done', params: { name: 'A' } }), 'Программа «A» выполнена');
  assert.match(texts.status('fault', state({ fault: { code: 'fault', params: { joint: 'J1', fault: 33 } } })), /J1.*33/);
  assert.equal(texts.jointLine({ mode: 'position', fault: 0, voltage: 47.94, temperature: 31 }), 'держит · 47,9 В · 31°');
  assert.equal(texts.jointLine({ mode: 'fault', fault: 33, voltage: 20, temperature: 31 }), 'ОШИБКА 33 · 20,0 В · 31°');
  assert.equal(texts.mm(0.4), '0 мм');
  assert.equal(texts.degrees(-12.34), '-12,3°');
  assert.equal(texts.seconds(-0.01), '0,0 с');
  assert.equal(texts.seconds(-12.34), '-12,3 с');
});

test('the controllers table marks what needs attention', () => {
  const j = { name: 'J1', mode: 'position', fault: 0, torque: 0.1, voltage: 48, temperature: 30, turns: 0.1, heard: 500 };
  assert.deepEqual([controllerRow(j, 500).alarm, texts.answers(controllerRow(j, 500), 500)], [false, '500 из 500']);
  assert.deepEqual([controllerRow(j, 503).alarm, texts.answers(controllerRow(j, 503), 503)], [true, '500 из 503, потеряно 3']);
  assert.equal(controllerRow({ ...j, mode: 'fault', fault: 33 }, 500).alarm, true);
  assert.equal(controllerRow({ ...j, mode: 'timeout' }, 500).alarm, true);
  assert.equal(controllerRow({ ...j, fault: 99 }, 500).alarm, false);          // limited by current: not a fault
  assert.equal(controllerRow({ ...j, voltage: 3 }, 500).alarm, true);
  assert.deepEqual([cycleMargin(21, 500), cycleMargin(250, 500), cycleMargin(600, 500)], ['ok', 'near', 'over']);
  assert.equal(texts.fault(0), 'нет');
  assert.equal(texts.fault(33), '33 · сбой драйвера мотора');
  assert.equal(texts.fault(99), '99 · ограничен током');
  assert.equal(texts.fault(7), '7 · неизвестный код');
  assert.equal(texts.cycleLine({ cycle_ms: 21 }, { rate_hz: 50, watchdog_ms: 500 }),
    'самая длинная пауза 21 мс, контроллеры ждут команду 500 мс');
});

test('a recording is replayed frame by frame in the shape of a state', () => {
  const rec = { name: '20261205-113214-move_timeout', period: 0.05,
    columns: ['t', 'q', 'target', 'pose', 'torque', 'mode'],
    rows: [[-0.05, [1, 2, 3, 4], [null, null, null, null], [400, 0, 110, 0], [0, 0, 0, 0], ['off', 'off', 'off', 'off']],
      [0, [5, 6, 7, 8], [5, 6, 7, 12], [410, 1, 120, 0], [0.1, 0, 0, 0.5], ['position', 'position', 'position', 'position']]],
    events: [{ t: -0.04, kind: 'note', value: { kind: 'done', code: 'powered' } }, { t: -30, kind: 'fault', value: { code: 'fault' } },
      { t: 0, kind: 'run', value: { name: 'A', step: 2, active: true } }] };
  assert.deepEqual(replayFrame(rec, 1), { t: 0, q: [5, 6, 7, 8], target: [5, 6, 7, 12], pose: [410, 1, 120, 0],
    torque: [0.1, 0, 0, 0.5], mode: ['position', 'position', 'position', 'position'] });
  assert.equal(replayFrame(rec, -5).t, -0.05);         // clamped at both ends
  assert.equal(replayFrame(rec, 99).t, 0);
  assert.deepEqual(ghostPose(null, replayFrame(rec, 0)), null);          // motors off: no ghost
  assert.deepEqual(ghostPose(null, replayFrame(rec, 1)), [5, 6, 7, 12]);
  assert.equal(recordingTitle(rec.name), '05.12 11:32:14 · move_timeout');
  assert.equal(recordingTitle('odd'), 'odd');
  assert.deepEqual(eventsNear(rec, 0), ['powered', 'step 3']);
  assert.deepEqual(eventsNear(rec, -30), ['fault']);
});

test('profilePoints draws a trapezoid, or a triangle for a short move, inside its box', () => {
  assert.equal(profilePoints({ ramp: 0.5, peak: 60, time: 2 }, 2, 60, 200, 50), '0,50 50,0 150,0 200,50');
  assert.equal(profilePoints({ ramp: 0.25, peak: 30, time: 0.5 }, 2, 60, 200, 50), '0,50 25,25 25,25 50,50');
});

test('paceLine says in words what the picture shows', () => {
  assert.match(texts.paceLine({ ramp: 0.6, peak: 54, time: 1.433 }), /разгон 0,60 с · ровно 0,23 с на 54 °\/с · торможение 0,60 с/);
  assert.match(texts.paceLine({ ramp: 0.25, peak: 30, time: 0.5 }), /до своей скорости ось не доходит/);
  assert.equal(texts.paceTime(1.433), '1,43 с');
});

test('texts: where the controller lets a joint go, with the page range when it asks for more', () => {
  assert.equal(texts.reach({ from: -144, to: 108, min: -90, max: 90, inside: true }), 'от -144,0° до 108,0°');
  assert.equal(texts.reach({ from: -183.1, to: 7, min: -90, max: 90, inside: false }), 'от -183,1° до 7,0° · на странице -90…90°');
  assert.equal(texts.reach({ from: null, to: null, min: -30, max: 30, inside: true }), 'пределов нет');
});

test('oncePer: states that arrive between two frames are drawn once, and drawing goes on afterwards', () => {
  const frames = [];
  let drawn = 0;
  const soon = oncePer((fn) => frames.push(fn), () => { drawn += 1; });
  soon(); soon(); soon();
  assert.equal(frames.length, 1);
  assert.equal(drawn, 0);                              // nothing is drawn inside the arrival itself
  frames.shift()();
  assert.equal(drawn, 1);
  soon();
  assert.equal(frames.length, 1);
  frames.shift()();
  assert.equal(drawn, 2);
});

test('the pictures of a zone tried: the frame, the zone cut out of it, the reference; what is missing is left out', () => {
  assert.deepEqual(lookFigures({ picture: 2, zone_picture: 3, reference: 4 }), [['frame', 2], ['zone', 3], ['reference', 4]]);
  assert.deepEqual(lookFigures({ picture: 2, zone_picture: null, reference: 4 }), [['frame', 2], ['reference', 4]]);
});
