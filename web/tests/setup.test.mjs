// Joint set-up: the picture of the zero pose and what the model shows meanwhile.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { barsAngle, ghostPose, showsZero, zeroSketch } from '../js/logic.js';
import { texts } from '../js/texts.js';

const FIELD = { x0: 280, size: 300 };
const range = (min, max) => ({ min, max });
const STRAIGHT = { points: [[0, 0], [220, 0], [440, 0], [648, 0]], turn: [0, 0, 0], pose: [648, 0, 0] };
// the lens over the middle of the field: shoulder 59.7 degrees up, elbow at (111, 190), head on the X axis
const BENT = { points: [[0, 0], [111, 189.9], [222, 0], [430, 0]], turn: [59.7, -59.7, 0], pose: [430, 0, 0] };

test('the picture is the zero pose as the process gives it, Y turned over for the screen', () => {
  const k = zeroSketch(BENT, FIELD, [range(-70, 70), range(-45, 85), range(-70, 70)]);
  assert.equal(k.line, '0,0 111,-189.9 222,0 430,0');
  assert.deepEqual([k.lens, k.head], [[430, 0], -0]);
  assert.deepEqual(k.field, [280, -150, 300, 300]);
  assert.equal(k.sectors.length, 3);                   // one for each joint
  const [x, y, w, h] = k.box;
  assert.ok(x < -95 && x + w > 580 + 95 && y < -189.9 - 95 && y + h > 150 + 95);
});

test('a sector is the travel either way from the link as it lies in the zero pose', () => {
  const k = zeroSketch(BENT, FIELD, [range(-60, 60), range(-45, 85), range(-90, 90), range(-30, 30)], 100);
  // J1: the link lies at 59.7 degrees, so the sector runs from -0.3 to 119.7
  assert.equal(k.sectors[0], 'M 0 0 L 100 0.5 A 100 100 0 0 0 -49.5 -86.9 Z');
  // J2 at the elbow: link 2 lies at -59.7, the sector from -104.7 to 25.3
  assert.equal(k.sectors[1], 'M 111 -189.9 L 85.6 -93.2 A 100 100 0 0 0 201.4 -232.6 Z');
  assert.equal(k.sectors[2], 'M 222 0 L 222 100 A 100 100 0 0 0 222 -100 Z');
});

test('the straight arm is the zero pose when the settings name no other', () => {
  const k = zeroSketch(STRAIGHT, FIELD, [range(-170, 170), range(-90, 90), range(-90, 90), range(-30, 30)], 100);
  assert.equal(k.line, '0,0 220,0 440,0 648,0');
  assert.match(k.sectors[0], /A 100 100 0 1 0 /);       // wider than half a turn: the long way round
});

test('while the joints are set up the ghost stands in the zero pose', () => {
  const st = { q: [60, -120, 60], target: [null, null, null] };
  assert.deepEqual(ghostPose(null, st, 1.0, true), [0, 0, 0]);
  assert.equal(ghostPose(null, st, 1.0, false), null);
  assert.equal(ghostPose(null, null, 1.0, true), null);
});

test('set-up left open does not hold the ghost in the zero pose on the other tabs', () => {
  assert.equal(showsZero('ctl', true, null), true);
  assert.deepEqual(['run', 'move', 'program'].map((tab) => showsZero(tab, true, null)), [false, false, false]);
  assert.equal(showsZero('ctl', false, null), false);
  assert.equal(showsZero('ctl', true, { index: 0 }), false);      // a recording is shown, not the arm
  // on Move the ghost is where the arm is told to go
  const st = { q: [0, 0, 0], target: [20, 0, 0] };
  assert.deepEqual(ghostPose(null, st, 1.0, showsZero('move', true, null)), [20, 0, 0]);
});

test('the lens place in the zero pose is said in words', () => {
  assert.equal(texts.zeroPose([430, 0, 0]), 'В этой позе объектив над точкой X 430, Y 0 мм стола, кадр повёрнут на 0°.');
});

test('a range is written with its signs', () => {
  assert.equal(texts.travel(range(-10, 135)), 'ход −10…+135°');
  assert.equal(texts.travel(range(-165, 0)), 'ход −165…0°');
});

test('the model, still the arm with a lift, is drawn with its bars where the lens is at its fixed height', () => {
  const m = { LP: 150, Z_POST: 100, ZA: 105.4, lens_below: 20 };       // the lens at 185.4 mm with the bars level
  assert.equal(barsAngle(m, 185.4), 0);
  const down = barsAngle(m, 130);
  assert.ok(Math.abs(m.LP * Math.sin(down) - (130 - 185.4)) < 1e-9 && down < 0);
  assert.ok(Math.abs(barsAngle(m, 260.4) - Math.PI / 6) < 1e-9);       // 75 mm up on bars of 150
  assert.ok(Math.abs(barsAngle(m, 900) - Math.PI / 2) < 1e-9);         // a height the bars cannot reach: straight up, no NaN
});
