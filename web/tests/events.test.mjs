// The monitor of the working screen: what becomes a line of the event log, and the live table.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { alarming, changes, clock, liveRow, nowView } from '../js/events.js';
import * as texts from '../js/texts.js';

const joint = (over) => ({ name: 'J1', mode: 'position', fault: 0, torque: 0.12, voltage: 48.1, temperature: 26, heard: 100, ...over });
const state = (over) => ({ q: [10, -20], target: [10.5, null], pose: [430, 0, 185.4, 0], joints: [joint(), joint({ name: 'J2', mode: 'off' })],
  asked: 100, cycle_ms: 22, note: null, fault: null, run: null, ...over });

test('nothing is said of the first state, nor when nothing changed', () => {
  assert.deepEqual(changes(null, state()), []);
  assert.deepEqual(changes(state(), state({ q: [11, -20] })), []);
});

test('a new note, a fault and a step of a program are events', () => {
  const note = { kind: 'done', code: 'arrived', params: {} }, fault = { code: 'fault', params: { joint: 'J1', fault: 39 } };
  assert.deepEqual(changes(state(), state({ note })), [{ kind: 'note', note }]);
  assert.deepEqual(changes(state({ note }), state({ note })), []);
  assert.deepEqual(changes(state(), state({ fault })), [{ kind: 'fault', error: fault }]);
  assert.deepEqual(changes(state(), state({ run: { name: 'A', step: 2 } })), [{ kind: 'step', name: 'A', step: 2 }]);
  const on = { name: 'A', step: 2, active: true };
  assert.deepEqual(changes(state({ run: on }), state({ run: { ...on, active: false } })), []);       // the run ended on that step
});

test('a joint that changes mode or loses an answer is an event', () => {
  const now = state({ asked: 150, joints: [joint({ mode: 'fault', fault: 39, heard: 149 }), joint({ name: 'J2', mode: 'off', heard: 150 })] });
  assert.deepEqual(changes(state(), now), [{ kind: 'mode', joint: 'J1', mode: 'fault', fault: 39 },
    { kind: 'lost', joint: 'J1', lost: 1, asked: 150 }]);
});

test('a gap of the command cycle is an event when it is a new longest and half a period over', () => {
  assert.deepEqual(changes(state(), state({ cycle_ms: 24 })), []);
  assert.deepEqual(changes(state(), state({ cycle_ms: 41 })), [{ kind: 'cycle', ms: 41 }]);
  assert.deepEqual(changes(state({ cycle_ms: 41 }), state({ cycle_ms: 41 })), []);
  assert.deepEqual(changes(state({ cycle_ms: 41 }), state({ cycle_ms: 22 })), []);      // counted afresh
});

test('what has gone wrong is marked', () => {
  assert.ok(alarming({ kind: 'refused' }) && alarming({ kind: 'lost' }) && alarming({ kind: 'mode', mode: 'timeout' }));
  assert.ok(alarming({ kind: 'note', note: { kind: 'refused', code: 'move_timeout' } }));
  assert.ok(!alarming({ kind: 'note', note: { kind: 'done', code: 'arrived' } }) && !alarming({ kind: 'sent' })
    && !alarming({ kind: 'mode', mode: 'position' }));
});

test('a row of the live table: the error is where the joint stands from its target', () => {
  const st = state();
  assert.deepEqual(liveRow(st, 0), { angle: 10, target: 10.5, error: -0.5, torque: 0.12, mode: 'position', fault: 0,
    voltage: 48.1, temperature: 26, lost: 0 });
  assert.equal(liveRow(st, 1).error, null);            // its motor is off: no target
  assert.deepEqual(texts.liveCells('J1', liveRow(st, 0)), ['J1', '10,00', '10,50', '-0,50', '0,12', 'держит', '', '48,1', 26, '']);
  assert.equal(texts.liveCells('J2', liveRow(st, 1))[3], '—');
});

test('the words of the log', () => {
  assert.equal(texts.event({ kind: 'mode', joint: 'J3', mode: 'fault', fault: 39 }), 'J3: ОШИБКА, код 39 · старт за пределом хода');
  assert.equal(texts.event({ kind: 'lost', joint: 'J1', lost: 2, asked: 900 }), 'J1: ответ потерян, всего 2 из 900');
  assert.equal(texts.event({ kind: 'sent', text: '{"op":"power"}' }), '→ {"op":"power"}');
  assert.equal(texts.event({ kind: 'refused', error: { code: 'busy' } }), '✗ Рука в движении: сначала остановите её');
  assert.equal(texts.event({ kind: 'cycle', ms: 91 }), 'Цикл команд: пауза 91 мс');
  assert.match(texts.liveLine(state(), { rate_hz: 50 }), /^X 430,0 {2}Y 0,0 {2}Z 185,4 мм {2}кадр 0,0°/);
});

test('the time of day to the millisecond', () => {
  assert.equal(clock(new Date(2026, 11, 14, 9, 5, 7, 42)), '09:05:07.042');
});

test('the Work tab says in large the step the process is on, and the board', () => {
  const programs = { A: { steps: [{ type: 'move', x: 330, y: -80, z: 180, label: 'угол' }, { type: 'shot', zone: 1 }] } };
  assert.deepEqual(nowView(null, programs), { step: null, board: null });
  assert.deepEqual(nowView(state(), programs), { step: null, board: null });
  const v = nowView(state({ run: { name: 'A', step: 1, active: true },
    board: { recipe: 'A', serial: 'SN7', zones: { 1: { status: 'ok' }, 2: { status: 'defect' } }, verdict: null, url: '', active: true } }), programs);
  assert.deepEqual(v.step, { name: 'A', n: 2, of: 2, active: true, type: 'shot', zone: 1 });
  assert.deepEqual(v.board, { serial: 'SN7', verdict: null, active: true, checked: 2, bad: 1, url: '' });
  assert.equal(texts.nowStep(v.step), 'Шаг 2 из 2');
  assert.equal(texts.nowAct(v.step), 'Кадр зоны · 1');
  assert.equal(texts.nowAct({ type: 'move', x: 330, y: -80, z: 180, label: '' }), 'Ехать в точку · 330, -80, 180');
  assert.equal(texts.nowZones(v.board), 'Зон проверено: 2 · не в норме: 1');
  assert.equal(texts.nowBoard({ serial: 'SN7', verdict: 'fail' }), 'SN7 — БРАК');
  assert.equal(texts.nowStep({ n: 2, of: 5, active: false }), 'Последний шаг: 2 из 5');
  assert.equal(texts.nowStep(null), 'Программа не запущена');
  assert.equal(nowView(state({ run: { name: 'gone', step: 0 } }), programs).step, null);       // a program deleted meanwhile
});
