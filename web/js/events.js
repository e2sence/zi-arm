// What the working screen's monitor shows, worked out from the states as they arrive: the lines
// of the event log and the rows of the live table. Pure: no page, no words; tested in web/tests.

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const lost = (st, j) => Math.max(0, st.asked - j.heard);

// What happened between two states, oldest first. periodMs: the command cycle's period; a gap
// between exchanges is an event once it is half as long again, and only when it is a new longest.
export function changes(prev, st, periodMs = 20) {
  if (!prev || !st) return [];
  const out = [];
  if (st.note && !same(st.note, prev.note)) out.push({ kind: 'note', note: st.note });
  if (st.fault && !same(st.fault, prev.fault)) out.push({ kind: 'fault', error: st.fault });
  const at = (run) => (run && run.active !== false ? run.name + ' ' + run.step : '');     // a finished run names its last step still
  if (at(st.run) && at(st.run) !== at(prev.run)) out.push({ kind: 'step', name: st.run.name, step: st.run.step });
  st.joints.forEach((j, i) => {
    const was = prev.joints[i];
    if (j.mode !== was.mode) out.push({ kind: 'mode', joint: j.name, mode: j.mode, fault: j.fault });
    if (lost(st, j) > lost(prev, was)) out.push({ kind: 'lost', joint: j.name, lost: lost(st, j), asked: st.asked });
  });
  if (st.cycle_ms > prev.cycle_ms && st.cycle_ms >= 1.5 * periodMs) out.push({ kind: 'cycle', ms: st.cycle_ms });
  return out;
}

// Is this event something gone wrong?
export function alarming(e) {
  return e.kind === 'fault' || e.kind === 'lost' || e.kind === 'cycle' || e.kind === 'refused' || e.kind === 'down'
    || (e.kind === 'note' && e.note.kind === 'refused') || (e.kind === 'mode' && (e.mode === 'fault' || e.mode === 'timeout'));
}

// One joint's row of the live table; error is how far it stands from where it is commanded.
export function liveRow(st, i) {
  const j = st.joints[i], target = st.target[i];
  return { angle: st.q[i], target, error: target === null ? null : st.q[i] - target, torque: j.torque,
    mode: j.mode, fault: j.fault, voltage: j.voltage, temperature: j.temperature, lost: lost(st, j) };
}

// The time of day of a log line: 09:05:07.042
export function clock(d) {
  const two = (v) => String(v).padStart(2, '0');
  return `${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())}.${String(d.getMilliseconds()).padStart(3, '0')}`;
}

// What the Work tab says in large beside the model: the step the process is on (or ended on) and
// the board in work or the last one. programs: the page's programs; null where there is nothing to say.
export function nowView(st, programs) {
  if (!st) return { step: null, board: null };
  const run = st.run, program = run && programs[run.name], b = st.board;
  const zones = b ? Object.values(b.zones) : [];
  return {
    step: run && program && program.steps[run.step]
      ? { name: run.name, n: run.step + 1, of: program.steps.length, active: run.active !== false, ...program.steps[run.step] } : null,
    board: b && (b.serial || b.active) ? { serial: b.serial, verdict: b.verdict, active: !!b.active, checked: zones.length,
      bad: zones.filter((z) => z.status !== 'ok').length, url: b.url || '' } : null,
  };
}
