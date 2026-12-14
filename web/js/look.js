// What the camera sees, on the page: a frame on request and a zone tried while a program is
// taught, shown under the steps; and any picture by its number (docs/PROTOCOL.md, /api/picture).
import { $, btn, el } from './dom.js';
import { lookFigures } from './logic.js';
import { texts } from './texts.js';

// Show picture `number` in an <img>; null hides it. A number already shown is not fetched again.
export async function showPicture(link, img, number) {
  const wanted = number ? String(number) : '';
  if (img.dataset.n === wanted) return;
  img.dataset.n = wanted;
  const url = wanted ? await link.picture(number) : null;
  if (img.dataset.n !== wanted) { if (url) URL.revokeObjectURL(url); return; }      // another one was asked for meanwhile
  if (img.src.startsWith('blob:')) URL.revokeObjectURL(img.src);
  if (url) img.src = url; else img.removeAttribute('src');
  img.hidden = !url;
}

export function createLook(app) {
  const box = $('look'), frameBtn = $('btn-frame');

  function close() {
    box.querySelectorAll('img').forEach((img) => showPicture(app.link, img, null));
    box.replaceChildren();
    box.hidden = true;
  }

  // lines: what is said about the pictures; figures: [kind, number] (logic.js, lookFigures).
  function show(lines, figures) {
    close();
    const row = el('div', 'figures');
    figures.forEach(([kind, number]) => {
      const figure = row.appendChild(el('figure')), img = figure.appendChild(el('img'));
      img.alt = texts.LOOK[kind];
      figure.appendChild(el('figcaption', '', texts.LOOK[kind]));
      showPicture(app.link, img, number);
    });
    const words = el('div', 'words');
    lines.forEach((line) => words.appendChild(el('p', '', line)));
    words.appendChild(btn(texts.LOOK.close, '', close));
    box.append(row, words);
    box.hidden = false;
  }

  async function frame() {
    frameBtn.disabled = true;
    const r = await app.send({ op: 'frame' });
    if (r.ok) show([texts.LOOK.now], [['frame', r.picture]]);
  }
  frameBtn.addEventListener('click', frame);

  return {
    async tryZone(name, zone) {
      const r = await app.send({ op: 'zone_try', name, zone });
      if (r.ok) show([texts.tryLine(r), texts.fitLine(r.fit)], lookFigures(r));
    },
  };
}
