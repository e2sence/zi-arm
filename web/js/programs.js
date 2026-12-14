// The program: choose and run it (Work tab); create, copy, delete, add and change steps (Program tab).
import { $, btn, el, remember } from './dom.js';
import { nextZone, programNames } from './logic.js';
import { markSteps, renderSteps } from './steps.js';
import { texts } from './texts.js';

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
    mark: (i, on) => send('mark_set', { i, on }),
    try: (i) => { P.selected = i; mark(); app.look.tryZone(P.name, +current().steps[i].zone); },
    run: (i) => { P.selected = i; send('prog_run', { from: i, single: true }); },
    move: (i, to) => { if (to >= 0 && to < current().steps.length) { send('step_move', { i, to }); if (P.selected === i) P.selected = to; } },
    remove: (i) => { send('step_del', { i }); if (P.selected === i) P.selected = -1; },
  };

  function mark() {
    const run = S.st && S.st.run && S.st.run.name === P.name ? S.st.run : null;
    const board = S.st && S.st.board && S.st.board.recipe === P.name ? S.st.board : null;
    markSteps(stepsEl, P.selected, run, board);
    showBoard(board);
    showFix(current());
    const usable = !!current() && S.live;
    ['add-move', 'add-shot', 'add-wait', 'add-park', 'btn-run', 'btn-step', 'btn-from', 'btn-pdel', 'btn-pcopy']
      .forEach((id) => { $(id).disabled = !usable; });
    $('btn-inspect').disabled = !usable || S.inspection === 'off';
    ['btn-cam', 'btn-frame'].forEach((id) => { $(id).disabled = !S.live || S.inspection === 'off'; });
    $('btn-pnew').disabled = !S.live;
  }

  // How the program is fitted to the board by its marks; nothing for a program without marks.
  function showFix(p) {
    const marks = p ? p.steps.filter((s) => s.mark).length : 0;
    $('btn-fix').disabled = !S.live || !marks || S.inspection === 'off';
    const line = marks ? texts.fixLine(p.fix, marks) : '';
    if ($('fix').dataset.line === line) return;        // drawn already: its button must stay to be pressed
    $('fix').dataset.line = $('fix').textContent = line;
    $('fix').classList.toggle('bad', !!marks && !p.fix);
    if (marks && p.fix) $('fix').append(' ', btn(texts.FIX.reset, texts.FIX.resetTitle, () => send('prog_unfix', {})));
  }

  // The board in work or the last one: serial number and verdict, linked to its record.
  function showBoard(board) {
    const box = $('board');
    box.textContent = '';
    if (!board || !board.serial) return;
    const text = board.serial + (board.verdict ? ': ' + (texts.VERDICTS[board.verdict] || board.verdict) : ' …');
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
      if (!names.length) select.appendChild(el('option', '', texts.PROGRAMS.none));
      names.forEach((n) => { const o = el('option', '', texts.programOption(n, S.programs[n].steps.length)); o.value = n; select.appendChild(o); });
      select.value = P.name;
    }
    const p = current();
    if (document.activeElement !== noteEl) noteEl.value = p ? p.note || '' : '';
    noteEl.disabled = !p;
    metaEl.textContent = p && p.updated ? texts.changed(p.updated) : '';
    $('steps-empty').textContent = !p ? texts.PROGRAMS.create
      : p.steps.length ? '' : texts.PROGRAMS.empty;
    const typing = stepsEl.contains(document.activeElement) && document.activeElement.tagName === 'INPUT';
    if (force || !typing) renderSteps(stepsEl, p ? p.steps : [], steps, S.tab === 'program');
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
  const disarm = () => { armed = 0; del.textContent = texts.PROGRAMS.remove; };
  del.addEventListener('click', () => {
    if (armed && Date.now() - armed < CONFIRM_MS) { send('prog_delete', {}); disarm(); return; }
    armed = Date.now();
    del.textContent = texts.PROGRAMS.sure;
    setTimeout(disarm, CONFIRM_MS);
  });

  $('add-move').addEventListener('click', () => addStep({ type: 'move', here: true }));
  $('add-shot').addEventListener('click', () => addStep({ type: 'shot', zone: nextZone(current().steps) }));
  $('add-wait').addEventListener('click', () => addStep({ type: 'wait', s: 1 }));
  $('add-park').addEventListener('click', () => addStep({ type: 'park' }));
  $('btn-fix').addEventListener('click', () => send('prog_fix', {}));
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

  return { render, mark };
}
