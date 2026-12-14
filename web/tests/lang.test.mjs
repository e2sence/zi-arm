// The three languages say the same things: same names, same keys, the same kinds of values.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { chosen, LANGUAGES, setLanguage, texts, wordPage } from '../js/texts.js';

const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const words = (code) => { setLanguage(code); const copy = { ...texts }; setLanguage('ru'); return copy; };
// The shape of a dictionary: every name with its kind, tables with their keys.
const shape = (value) => (typeof value === 'function' ? 'function' : Array.isArray(value) ? `list of ${value.length}`
  : value && typeof value === 'object' ? Object.keys(value).sort().map((k) => `${k}: ${shape(value[k])}`) : typeof value);
const others = Object.keys(LANGUAGES).filter((code) => code !== 'ru');

test('every language has the same words as Russian', () => {
  const { page, language, ...ru } = words('ru');
  assert.equal(page, null);
  for (const code of others) {
    const { page: itsPage, language: its, ...rest } = words(code);
    assert.equal(its, code);
    assert.deepEqual(shape(rest), shape(ru), code);
  }
});

test('every standing word of the page is translated', () => {
  const keys = new Set([...html.matchAll(/data-t(?:-[a-z-]+)?="([^"]+)"/g)].map((m) => m[1]));
  assert.ok(keys.size > 100);
  for (const code of others) {
    const page = words(code).page;
    assert.deepEqual([...keys].filter((key) => !page[key]), [], code + ' lacks page words');
    assert.deepEqual(Object.keys(page).filter((key) => !keys.has(key)), [], code + ' has words the page does not use');
  }
});

test('the words of a language are in that language', () => {
  const state = { cycle_ms: 21, asked: 500, pose: [400, 0, 110, 0], joints: [{ heard: 498 }] };
  for (const code of others) {
    const w = words(code);
    const said = [w.refusal({ code: 'busy' }), w.note({ code: 'arrived' }), w.status('moving'), w.fault(39),
      w.cycleLine(state, { watchdog_ms: 500 }), w.liveLine(state), w.cycleShort(state), w.jointLine({ mode: 'position', voltage: 48, temperature: 30 }),
      w.event({ kind: 'lost', joint: 'J1', lost: 2, asked: 500 }), w.nowStep(null), ...Object.values(w.page)].join(' ');
    assert.doesNotMatch(said, /[а-яё]/i, code);
    assert.doesNotMatch(said, /undefined|NaN/, code);
  }
  assert.match(words('zh').status('moving'), /[一-鿿]/);
  assert.equal(words('en').degrees(-12.34), '-12.3°');
});

test('the rate of the command cycle is not written on the page', () => {
  const state = { cycle_ms: 21, asked: 500, pose: [400, 0, 110, 0], joints: [] };
  for (const code of Object.keys(LANGUAGES)) {
    const w = words(code);
    assert.doesNotMatch(w.cycleLine(state, { rate_hz: 37, watchdog_ms: 500 }) + w.liveLine({ ...state, rate_hz: 37 }), /37|Гц|Hz|赫兹/, code);
  }
});

test('the language is the one chosen before, else the browser\'s, else Russian', () => {
  assert.equal(chosen('zh', 'en-US'), 'zh');
  assert.equal(chosen(null, 'en-US'), 'en');
  assert.equal(chosen(null, 'zh-CN'), 'zh');
  assert.equal(chosen(null, 'de-DE'), 'ru');
  assert.equal(chosen('xx', undefined), 'ru');
});

test('the page is worded in the chosen language and left as written in Russian', () => {
  const made = (attrs) => ({ dataset: { t: attrs['data-t'] }, textContent: 'было', set: {},
    getAttribute: (name) => attrs[name], setAttribute(name, value) { this.set[name] = value; } });
  const text = made({ 'data-t': 'btn-stop' }), titled = made({ 'data-t-title': 'top-cycle.title' });
  const root = { documentElement: {}, querySelectorAll: (q) => (q === '[data-t]' ? [text] : q === '[data-t-title]' ? [titled] : []) };
  wordPage(root);
  assert.deepEqual([root.documentElement.lang, text.textContent], ['ru', 'было']);
  setLanguage('en');
  wordPage(root);
  setLanguage('ru');
  assert.deepEqual([root.documentElement.lang, text.textContent, titled.set.title],
    ['en', 'STOP', 'The longest gap of the command cycle and the controllers\' lost answers']);
});

test('a zone tried is said in words: the status, and how the frame sits on the zone', () => {
  const fit = { aligned: true, coverage: 0.97, offset: [0.02, -0.03], rotation_deg: -1.8, view_deviation_deg: 4 };
  setLanguage('ru');
  assert.equal(texts.tryLine({ zone: 3, label: 'C1', status: 'not_matched', verdict: '' }), 'Примерка зоны 3 C1: кадр не совпал. В плату ничего не записано.');
  assert.equal(texts.fitLine(fit), 'Зона в кадре на 97 % · центр зоны правее на 2 %, выше на 3 % · повёрнута на -1,8° · ракурс отличается на 4,0°');
  assert.equal(texts.fitLine({ ...fit, offset: [0, 0.001], view_deviation_deg: null }), 'Зона в кадре на 97 % · центр зоны в центре кадра · повёрнута на -1,8°');
  assert.equal(texts.fitLine(null), 'Положение зоны в кадре неизвестно.');
  assert.equal(texts.fitLine({ aligned: false, coverage: null, offset: null }), 'Плата в кадре не найдена.');
  for (const code of others) {
    const w = words(code), said = w.tryLine({ zone: 3, label: '', status: 'ok', verdict: 'fine' }) + w.fitLine(fit) + w.fitLine(null) + w.fitLine({ aligned: false });
    assert.doesNotMatch(said, /[а-яё]|undefined|NaN/i, code);
    assert.match(w.fitLine(fit), /97 %.*2 %.*3 %.*1\.8°.*4\.0°/, code);
  }
});

test('how a program is fitted to the board is said in one line', () => {
  const fix = { when: '2026-12-14 21:40', marks: 3, shift: 3.24, turn: 0.4 };
  setLanguage('ru');
  assert.equal(texts.fixLine(fix, 3), 'привязана 2026-12-14 21:40 · меток 3 · сдвиг 3,2 мм · поворот 0,40°');
  assert.equal(texts.fixLine(undefined, 2), 'меток 2 · не привязана: привязка пройдёт перед первой проверкой платы');
  for (const code of others) {
    const w = words(code), said = w.fixLine(fix, 3) + w.fixLine(undefined, 2) + w.note({ code: 'fitted', params: { name: 'A', marks: 3, shift: 3.2, turn: 0.4 } })
      + w.refusal({ code: 'mark_not_reached', params: { zone: 2, off: 1.4 } });
    assert.doesNotMatch(said, /[а-яё]|undefined|NaN/i, code);
    assert.match(w.fixLine(fix, 3), /3\.2 mm.*0\.40°/, code);
  }
});
