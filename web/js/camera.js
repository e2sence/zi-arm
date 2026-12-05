// Pairing the phone that is the station's camera: the link, its QR code, and whether the phone
// is connected. The box is asked for again every two seconds while it is open.
import { $ } from './dom.js';
import { refusal } from './texts.js';

const POLL_MS = 2000;

// rows: strings of '0' and '1', '1' is a dark module (docs/PROTOCOL.md, command `camera`).
function drawQr(canvas, rows) {
  const g = canvas.getContext('2d');
  g.fillStyle = '#fff';
  g.fillRect(0, 0, canvas.width, canvas.height);
  if (!rows.length) return;
  const quiet = 2, cell = Math.floor(canvas.width / (rows.length + 2 * quiet));
  const offset = Math.floor((canvas.width - cell * rows.length) / 2);
  g.fillStyle = '#000';
  rows.forEach((row, y) => [...row].forEach((bit, x) => {
    if (bit === '1') g.fillRect(offset + x * cell, offset + y * cell, cell, cell);
  }));
}

export function createCamera(app) {
  const box = $('pair'), link = $('pair-url'), stateEl = $('pair-state');
  let timer = 0;

  async function ask(fresh) {
    const r = await app.link.command(fresh ? { op: 'camera', new: true } : { op: 'camera' });
    if (!r.ok) { close(); app.S.refused = refusal(r.error); app.render(); return; }
    drawQr($('pair-qr'), r.qr || []);
    link.textContent = r.url || 'имитация: телефон не нужен';
    if (r.url) link.href = r.url; else link.removeAttribute('href');
    stateEl.textContent = r.online ? 'Телефон на связи' : 'Телефон не подключён';
  }

  function close() {
    clearInterval(timer);
    timer = 0;
    box.hidden = true;
  }

  $('btn-cam').addEventListener('click', () => {
    if (!box.hidden) { close(); return; }
    box.hidden = false;
    ask(false);
    timer = setInterval(() => ask(false), POLL_MS);
  });
  $('pair-new').addEventListener('click', () => ask(true));
  $('pair-close').addEventListener('click', close);
}
