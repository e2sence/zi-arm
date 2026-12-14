// "Joint set-up": declare the pose the arm stands in as the joints' zeros, and reverse a joint
// that counts the wrong way. Done once after assembly; docs/OPERATIONS.md has the procedure.
import { $, btn, el } from './dom.js';
import { zeroSketch } from './logic.js';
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
    const range = el('small');
    row.append(el('b', '', 'J' + (i + 1)), out, range, zero, flip);
    $('setup-rows').appendChild(row);
    rows.push({ out, zero, flip, range });
  });
  const all = $('setup-all');
  all.addEventListener('click', () => send({ op: 'zero', at: [0, 0, 0, 0] }));

  $('setup').addEventListener('toggle', () => { S.settingUp = $('setup').open; app.render(); });

  return {
    // The picture of the zero pose with each joint's range, from what the process says at start.
    limits(hello) {
      const k = zeroSketch(hello.zero, hello.field, hello.joints), svg = $('setup-sketch');
      const [field, line, phone] = svg.children, NS = svg.namespaceURI;
      svg.setAttribute('viewBox', k.box.join(' '));
      ['x', 'y', 'width', 'height'].forEach((a, i) => field.setAttribute(a, k.field[i]));
      line.setAttribute('points', k.line);
      phone.setAttribute('transform', `translate(${k.lens.join()}) rotate(${k.head})`);
      k.sectors.forEach((d, i) => {
        const path = document.createElementNS(NS, 'path'), name = document.createElementNS(NS, 'text');
        path.setAttribute('d', d);
        name.textContent = 'J' + (i + 1);
        name.setAttribute('x', k.axes[i][0] + 12);
        name.setAttribute('y', k.axes[i][1] + 42);
        svg.insertBefore(path, line);
        svg.append(name);
      });
      rows.forEach((r, i) => { r.range.textContent = texts.travel(hello.joints[i]); });
      $('setup-pose').textContent = texts.zeroPose(hello.zero.pose);
    },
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
