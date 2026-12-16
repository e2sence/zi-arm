// The link to the control process: docs/PROTOCOL.md.
export const PROTOCOL = 6;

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

  // A picture the camera took, by its number: an address the page can show, or null.
  async function picture(number) {
    try {
      const r = await fetch('/api/picture', { method: 'POST', body: JSON.stringify({ picture: number }) });
      return r.ok ? URL.createObjectURL(await r.blob()) : null;
    } catch (e) {
      return null;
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

  return { hello, command, recording, picture, listen };
}

// Calls of an async function made faster than it answers (previews while dragging): at most one
// request is in flight, and of those that wait only the newest is sent. Every answer that comes
// is shown: while the hand keeps moving the picture trails by one answer instead of standing still.
export function latestOnly(call, onResult) {
  let busy = false;
  let waiting = null;
  async function pump(arg) {
    busy = true;
    onResult(await call(arg), arg);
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
