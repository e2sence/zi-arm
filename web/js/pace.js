// On the "Controllers" tab: each joint's own speed and acceleration limits, with the picture of a
// move under them (speed against time: a trapezoid). A typed value is saved in arm.json and used by
// the next move. The process does the sums (pace_read); the page only draws them.
import { $, el, numberInput } from './dom.js';
import { profilePoints } from './logic.js';
import * as texts from './texts.js';

const W = 320, H = 56;                                 // the box of the picture; the same numbers are in index.html

function picture(p, tMax, vMax) {
  const svg = $('pace-shape').content.firstElementChild.cloneNode(true);       // an empty drawing from the page's template
  svg.setAttribute('aria-label', texts.paceLine(p));
  svg.firstElementChild.setAttribute('points', profilePoints(p, tMax, vMax, W, H));
  return svg;
}

export function createPace(app) {
  const body = $('pace-rows'), travel = $('pace-travel'), fields = [];
  let table = null;                                    // the last reply of pace_read or pace_set

  async function ask(msg) {
    const reply = await app.send({ ...msg, travel: +travel.value });
    if (reply.ok) table = reply;
    draw();                                            // after a refusal the fields go back to what is in force
  }
  travel.addEventListener('change', () => ask({ op: 'pace_read' }));

  function draw() {
    body.replaceChildren();
    fields.length = 0;
    if (!table) return;
    travel.value = table.travel;
    const tMax = Math.max(...table.pace.map((p) => p.time)) * 1.02, vMax = Math.max(...table.pace.map((p) => p.peak)) * 1.1;
    table.pace.forEach((p, i) => {
      const tr = body.appendChild(el('tr'));
      const set = () => ask({ op: 'pace_set', joint: i, velocity: +velocity.value, accel: +accel.value });
      const velocity = numberInput(p.velocity, `${p.name}: ${texts.PACE.velocity}`, set, 'any');
      const accel = numberInput(p.accel, `${p.name}: ${texts.PACE.accel}`, set, 'any');
      const shape = el('td', 'shape');
      shape.append(picture(p, tMax, vMax), el('span', '', texts.paceLine(p)));
      tr.append(el('td', '', p.name + ' · ' + texts.JOINTS[i]), el('td', 'num'), el('td', 'num'), shape,
        el('td', 'num', texts.paceTime(p.time)));
      tr.children[1].appendChild(velocity);
      tr.children[2].appendChild(accel);
      fields.push(velocity, accel);
    });
    app.render();
  }

  return {
    load: () => ask({ op: 'pace_read' }),
    render() {
      const st = app.S.st, usable = app.S.live && !!st && !st.busy;
      fields.forEach((f) => { f.disabled = !usable; });
      travel.disabled = !app.S.live;
    },
  };
}
