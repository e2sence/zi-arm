// The link to the control process: docs/PROTOCOL.md, version 4.
export const PROTOCOL = 4;

export function createLink({ onState, onPrograms, onUp, onDown }) {
  async function hello() {
    const r = await fetch('/api/hello');
    const h = await r.json();
    // a process of another version: say so, and never draw its states (their shape is not this page's)
    if (h.protocol !== PROTOCOL) throw Object.assign(new Error('protocol ' + h.protocol), { protocol: h.protocol });
    return h;
  }

  // One command. Always resolves: {ok: true, ...} or {ok: false, error: {code, params}}.
  async function command(msg) {
    try {
      const r = await fetch('/api/command', { method: 'POST', body: JSON.stringify(msg) });
      return await r.json();
    } catch (e) {
      return { ok: false, error: { code: 'link_down', params: {} } };
    }
  }

  // A recording of the motion journal: the reply is the recording itself, or a refusal.
  async function recording(name) {
    try {
      const r = await fetch('/api/recording', { method: 'POST', body: JSON.stringify({ name }) });
      const reply = await r.json();
      return r.ok ? { ok: true, recording: reply } : reply;
    } catch (e) {
      return { ok: false, error: { code: 'link_down', params: {} } };
    }
  }

  // The event stream. The browser reconnects it by itself after a break.
  function listen() {
    const es = new EventSource('/api/events');
    es.addEventListener('state', (e) => onState(JSON.parse(e.data)));
    es.addEventListener('programs', (e) => onPrograms(JSON.parse(e.data)));
    es.onopen = onUp;
    es.onerror = onDown;
    return es;
  }

  return { hello, command, recording, listen };
}

// Calls of an async function where only the latest answer matters (previews while dragging):
// at most one request is in flight, and the newest waiting one replaces older ones.
export function latestOnly(call, onResult) {
  let busy = false;
  let waiting = null;
  async function pump(arg) {
    busy = true;
    const result = await call(arg);
    if (waiting === null) onResult(result, arg);
    busy = false;
    if (waiting !== null) { const next = waiting; waiting = null; pump(next); }
  }
  return (arg) => { if (busy) waiting = arg; else pump(arg); };
}

// Work that only the newest call matters to, done at most once per turn of `later` (a frame of the
// display): states that arrive faster than the page draws are not queued, the newest one is drawn.
export function oncePer(later, work) {
  let asked = false;
  return () => {
    if (asked) return;
    asked = true;
    later(() => { asked = false; work(); });
  };
}
