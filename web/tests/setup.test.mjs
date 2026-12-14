// Joint set-up: the picture of the zero pose and what the model shows meanwhile.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ghostPose, zeroSketch } from '../js/logic.js';
import * as texts from '../js/texts.js';

const G = { L1: 220, L2: 220, lift_bar: 150, lens_ahead: 58, lens_height: 185.4, elbow: -1 };
const FIELD = { x0: 280, size: 300 };
const range = (min, max) => ({ min, max });

test('the zero pose is the links in one line along X, the lens at its far end', () => {
  const k = zeroSketch(G, FIELD, [range(-90, 90), range(-90, 90), range(-90, 90), range(-30, 30)]);
  assert.equal(k.line, '0,0 220,0 440,0 648,0');
  assert.equal(k.lens, 648);
  assert.deepEqual(k.field, [280, -150, 300, 300]);
  assert.equal(k.sectors.length, 3);                   // the lift does not turn in this plane
  assert.ok(k.box[0] < -95 && k.box[0] + k.box[2] > 648 && k.box[1] < -150 && k.box[1] + k.box[3] > 150);
});

test('a sector runs from the least to the greatest angle, counter-clockwise positive, even or not', () => {
  const k = zeroSketch(G, FIELD, [range(-10, 135), range(-165, 5), range(-90, 90), range(-30, 30)], 100);
  // J1 at the base: -10 degrees is below the line (y turned over: +17.4), 135 is up and back
  assert.equal(k.sectors[0], 'M 0 0 L 98.5 17.4 A 100 100 0 0 0 -70.7 -70.7 Z');
  // J2 at the elbow: -165 is back and below, 5 is just above the line
  assert.equal(k.sectors[1], 'M 220 0 L 123.4 25.9 A 100 100 0 0 0 319.6 -8.7 Z');
  assert.equal(k.sectors[2], 'M 440 0 L 440 100 A 100 100 0 0 0 440 -100 Z');
});

test('a range wider than half a turn takes the long way round', () => {
  const k = zeroSketch(G, FIELD, [range(-170, 170), range(-90, 90), range(-90, 90), range(-30, 30)], 100);
  assert.match(k.sectors[0], /A 100 100 0 1 0 /);
});

test('while the joints are set up the ghost stands in the zero pose', () => {
  const st = { q: [60, -120, 60, -30], target: [null, null, null, null] };
  assert.deepEqual(ghostPose(null, st, 1.0, true), [0, 0, 0, 0]);
  assert.equal(ghostPose(null, st, 1.0, false), null);
  assert.equal(ghostPose(null, null, 1.0, true), null);
});

test('a range is written with its signs', () => {
  assert.equal(texts.travel(range(-10, 135)), 'ход −10…+135°');
  assert.equal(texts.travel(range(-165, 0)), 'ход −165…0°');
});
