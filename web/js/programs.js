// The program dock under the 3D view: choose, create, copy and delete programs; add steps; run.
import { $, el, remember } from './dom.js';
import { nextZone, programNames } from './logic.js';
import { markSteps, renderSteps } from './steps.js';
import { VERDICTS } from './texts.js';

const CONFIRM_MS = 3000;

export function createPrograms(app) {
  const S = app.S;
  const select = $('prog'), stepsEl = $('steps'), noteEl = $('pnote'), metaEl = $('pmeta'), newEl = $('pnew');
  const P = { name: remember('zi_prog') || '', selected: -1 };
  const current = () => S.programs[P.name] || null;
  const send = (op, fields) => app.send({ op, name: P.name, ...fields });

  function pick(name) { P.name = name; P.selected = -1; remember('zi_prog', name); render(true); }

  const steps = {
    select: (i) => { P.selected = P.selected === i ? -1 : i; mark(); },
    set: (i, patch) => send('step_set', { i, step: { ...current().steps[i], ...patch } }),
    run: (i) => { P.selected = i; send('prog_run', { from: i, single: true }); },
    move: (i, to) => { if (to >= 0 && to < current().steps.length) { send('step_move', { i, to }); if (P.selected === i) P.selected = to; } },
    remove: (i) => { send('step_del', { i }); if (P.selected === i) P.selected = -1; },
  };

  function mark() {
    const run = S.st && S.st.run && S.st.run.name === P.name ? S.st.run : null;
    const board = S.st && S.st.board && S.st.board.recipe === P.name ? S.st.board : null;
    markSteps(stepsEl, P.selected, run, board);
    showBoard(board);
    const usable = !!current() && S.live;
    ['add-move', 'add-shot', 'add-wait', 'add-park', 'btn-run', 'btn-step', 'btn-from', 'btn-pdel', 'btn-pcopy']
      .forEach((id) => { $(id).disabled = !usable; });
    $('btn-inspect').disabled = !usable || S.inspection === 'off';
    $('btn-cam').disabled = !S.live || S.inspection === 'off';
    $('btn-pnew').disabled = !S.live;
  }

  // The board in work or the last one: serial number and verdict, linked to its record.
  function showBoard(board) {
    const box = $('board');
    box.textContent = '';
    if (!board || !board.serial) return;
    const text = board.serial + (board.verdict ? ': ' + (VERDICTS[board.verdict] || board.verdict) : ' …');
    box.classList.toggle('bad', board.verdict === 'fail');
    if (board.url) { const a = el('a', '', text); a.href = board.url; a.target = '_blank'; a.rel = 'noopener'; box.appendChild(a); }
    else box.textContent = text;
  }

  // force: redraw the step rows even while a field in them has the focus (the list itself changed).
  function render(force) {
    const names = programNames(S.programs);
    if (!S.programs[P.name]) P.name = names[0] || '';
    if (document.activeElement !== select) {
      select.textContent = '';
      if (!names.length) select.appendChild(el('option', '', 'программ пока нет'));
      names.forEach((n) => { const o = el('option', '', `${n}  ·  ${S.programs[n].steps.length} шаг.`); o.value = n; select.appendChild(o); });
      select.value = P.name;
    }
    const p = current();
    if (document.activeElement !== noteEl) noteEl.value = p ? p.note || '' : '';
    noteEl.disabled = !p;
    metaEl.textContent = p && p.updated ? `изменена ${p.updated}` : '';
    $('steps-empty').textContent = !p ? 'Создайте программу: её имя должно совпадать с именем рецепта в Zone Inspect.'
      : p.steps.length ? '' : 'Шагов нет. Наведите объектив и нажмите «+ Точка здесь».';
    const typing = stepsEl.contains(document.activeElement) && document.activeElement.tagName === 'INPUT';
    if (force || !typing) renderSteps(stepsEl, p ? p.steps : [], steps);
    mark();
  }

  async function addStep(step) {
    const p = current();
    if (!p) return;
    const r = await send('step_add', { step, at: P.selected >= 0 ? P.selected + 1 : p.steps.length });
    if (r.ok) { P.selected = r.i; mark(); }
  }

  async function create(copy) {
    const name = newEl.value.trim();
    if (!name) { newEl.focus(); return; }
    const r = await app.send(copy ? { op: 'prog_create', name, copy_of: P.name } : { op: 'prog_create', name });
    if (r.ok) { newEl.value = ''; pick(name); }
  }

  select.addEventListener('change', () => { pick(select.value); select.blur(); });
  noteEl.addEventListener('change', () => { if (current()) send('prog_note', { text: noteEl.value }); noteEl.blur(); });
  $('btn-pnew').addEventListener('click', () => create(false));
  $('btn-pcopy').addEventListener('click', () => create(true));
  newEl.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') create(false); });

  let armed = 0;                                       // deleting takes two clicks within a few seconds
  const del = $('btn-pdel');
  const disarm = () => { armed = 0; del.textContent = 'Удалить'; };
  del.addEventListener('click', () => {
    if (armed && Date.now() - armed < CONFIRM_MS) { send('prog_delete', {}); disarm(); return; }
    armed = Date.now();
    del.textContent = 'Точно?';
    setTimeout(disarm, CONFIRM_MS);
  });

  $('add-move').addEventListener('click', () => addStep({ type: 'move', here: true }));
  $('add-shot').addEventListener('click', () => addStep({ type: 'shot', zone: nextZone(current().steps) }));
  $('add-wait').addEventListener('click', () => addStep({ type: 'wait', s: 1 }));
  $('add-park').addEventListener('click', () => addStep({ type: 'park' }));
  $('btn-run').addEventListener('click', () => send('prog_run', { from: 0 }));
  $('btn-inspect').addEventListener('click', () => send('prog_run', { inspect: true }));
  $('btn-from').addEventListener('click', () => send('prog_run', { from: Math.max(0, P.selected) }));
  $('btn-step').addEventListener('click', () => {
    const p = current();
    if (!p || !p.steps.length) return;
    const i = Math.max(0, P.selected);
    send('prog_run', { from: i, single: true });
    P.selected = (i + 1) % p.steps.length;
    mark();
  });

  // The dock folds down to its title bar to give the model the whole height.
  const fold = $('btn-fold'), body = $('dock-body');
  function setFolded(folded) {
    body.hidden = folded;
    fold.setAttribute('aria-expanded', folded ? 'false' : 'true');
    remember('zi_dock', folded ? 'folded' : 'open');
  }
  fold.addEventListener('click', () => setFolded(!body.hidden));
  setFolded(remember('zi_dock') === 'folded');

  return { render, mark };
}
