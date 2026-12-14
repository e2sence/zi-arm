// The working screen's monitor: the joints' live numbers in a table and a log of what happens,
// each line with its time of day. The 3D model stays small beside it unless asked to be large.
import { $, btn, el, remember } from './dom.js';
import { alarming, changes, clock, liveRow } from './events.js';
import * as texts from './texts.js';

const KEEP = 400;                                      // lines of the log kept on the page

export function createMonitor(app) {
  const logEl = $('log'), rows = [];
  let hello = null, seen = null;

  // One line into the log; the view follows the newest line unless the operator has scrolled up.
  function say(e) {
    const follow = logEl.scrollHeight - logEl.scrollTop - logEl.clientHeight < 30;
    const line = el('p', alarming(e) ? 'err' : '');
    line.append(el('time', '', clock(new Date())), texts.event(e));
    logEl.appendChild(line);
    while (logEl.childElementCount > KEEP) logEl.firstElementChild.remove();
    if (follow) logEl.scrollTop = logEl.scrollHeight;
  }

  const big = $('tab-model');
  function size(large) {
    big.setAttribute('aria-pressed', String(large));
    big.closest('.work').classList.toggle('big', large);
    remember('model-large', large ? '1' : '');
  }
  big.addEventListener('click', () => size(big.getAttribute('aria-pressed') !== 'true'));
  size(remember('model-large') === '1');
  $('tele-line').after(btn('×', texts.LOG_CLEAR, () => logEl.replaceChildren()));

  return {
    say,
    limits(h) {
      hello = h;
      $('tele-head').replaceChildren(el('tr'));
      texts.LIVE.forEach((name) => $('tele-head').firstChild.appendChild(el('th', '', name)));
      $('tele-rows').replaceChildren();
      rows.length = 0;
      h.joints.forEach(() => {
        const tr = $('tele-rows').appendChild(el('tr'));
        rows.push({ tr, cells: texts.LIVE.map(() => tr.appendChild(el('td'))) });
      });
    },
    render() {
      const st = app.S.live ? app.S.st : null;
      if (!hello || !st) { seen = null; return; }
      changes(seen, st, 1000 / hello.rate_hz).forEach(say);
      seen = st;
      rows.forEach((r, i) => {
        const row = liveRow(st, i);
        texts.liveCells(hello.joints[i].name, row).forEach((text, k) => { r.cells[k].textContent = text; });
        r.tr.classList.toggle('bad', row.mode === 'fault' || row.mode === 'timeout' || row.lost > 0);
      });
      $('tele-line').textContent = texts.liveLine(st, hello);
    },
  };
}
