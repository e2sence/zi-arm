// "Joint set-up": declare the pose the arm stands in as the joints' zeros, and reverse a joint
// that counts the wrong way. Done once after assembly; docs/OPERATIONS.md has the procedure.
import { $, btn, el } from './dom.js';
import * as texts from './texts.js';

export function createSetup(app) {
  const S = app.S, rows = [], noteEl = $('setup-note');

  async function send(msg) {
    const r = await app.send(msg);
    if (r.ok) {
      noteEl.textContent = r.saved ? 'Записано в arm.json.'
        : 'Принято до перезапуска: процесс работает на образце настроек, в файл не записано.';
    }
  }
  const only = (i) => texts.JOINTS.map((_, k) => (k === i ? 0 : null));

  texts.JOINTS.forEach((name, i) => {
    const row = el('div', 'srow'), out = el('output');
    const zero = btn('0° здесь', `Ось J${i + 1} сейчас стоит в нуле`, () => send({ op: 'zero', at: only(i) }));
    const flip = btn('↔', `Ось J${i + 1} считает в обратную сторону: развернуть`, () => send({ op: 'flip', joint: i }));
    row.append(el('b', '', 'J' + (i + 1)), out, zero, flip);
    $('setup-rows').appendChild(row);
    rows.push({ out, zero, flip });
  });
  const all = $('setup-all');
  all.addEventListener('click', () => send({ op: 'zero', at: [0, 0, 0, 0] }));

  return {
    render() {
      const st = S.st, usable = S.live && !!st && !st.busy;
      rows.forEach((r, i) => {
        r.out.textContent = st ? texts.degrees(st.q[i]) : '';
        r.zero.disabled = r.flip.disabled = !usable;
      });
      all.disabled = !usable;
    },
  };
}
