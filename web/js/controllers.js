// The "Controllers" tab: what every moteus controller and the pi3hat link report (their settings: tuning.js).
// The same facts as `python3 -m zi_arm --check`, live. Nothing here moves the arm.
import { $, el } from './dom.js';
import { controllerRow, cycleMargin } from './logic.js';
import * as texts from './texts.js';

const CELLS = ['name', 'id', 'port', 'answers', 'mode', 'fault', 'voltage', 'temperature', 'torque', 'turns', 'angle'];

export function createControllers(app) {
  const body = $('ctl-rows'), rows = [];
  let hello = null;

  function show(tab) {
    const ctl = tab === 'ctl';
    $('stage').hidden = $('dock').hidden = ctl;
    $('ctl').hidden = !ctl;
    $('tab-work').setAttribute('aria-pressed', String(!ctl));
    $('tab-ctl').setAttribute('aria-pressed', String(ctl));
    app.render();
  }
  $('tab-work').addEventListener('click', () => show('work'));
  $('tab-ctl').addEventListener('click', () => show('ctl'));
  $('ctl-recount').addEventListener('click', () => app.send({ op: 'recount' }));

  return {
    // hello: what does not change while the process runs (ids, ports, rate, watchdog)
    limits(h) {
      hello = h;
      body.replaceChildren();
      rows.length = 0;
      h.joints.forEach((j, i) => {
        const tr = el('tr'), cells = {};
        CELLS.forEach((key) => { cells[key] = tr.appendChild(el('td', key === 'name' || key === 'mode' || key === 'fault' ? '' : 'num')); });
        cells.name.textContent = j.name + ' · ' + texts.JOINTS[i];
        cells.id.textContent = j.id;
        cells.port.textContent = j.absent ? texts.ABSENT : j.port === null ? '—' : 'JC' + j.port;
        body.appendChild(tr);
        rows.push({ tr, cells });
      });
    },
    render() {
      if ($('ctl').hidden || !hello) return;
      const st = app.S.live ? app.S.st : null;
      rows.forEach((r, i) => {
        // a joint that is not installed has no controller to report: its row stays empty
        const row = st && !hello.joints[i].absent ? controllerRow(st.joints[i], st.asked) : null, c = r.cells;
        r.tr.classList.toggle('bad', !!row && row.alarm);
        c.answers.textContent = row ? row.answers : '—';
        c.mode.textContent = row ? (texts.MODES[row.mode] || row.mode) : '—';
        c.fault.textContent = row ? texts.fault(row.fault) : '—';
        c.voltage.textContent = row ? texts.volts(row.voltage) : '—';
        c.temperature.textContent = row ? row.temperature + '°' : '—';
        c.torque.textContent = row ? texts.torque(row.torque) : '—';
        c.turns.textContent = row ? row.turns.toFixed(4) : '—';
        c.angle.textContent = st ? texts.degrees(st.q[i]) : '—';
      });
      const margin = st ? cycleMargin(st.cycle_ms, hello.watchdog_ms) : 'none';
      $('ctl-cycle').textContent = texts.cycleLine(st, hello);
      $('ctl-cycle').classList.toggle('bad', margin === 'near' || margin === 'over');
      $('ctl-link').textContent = texts.linkLine(app.S.live, app.S.sim);
      $('ctl-recount').disabled = !st;
    },
  };
}
