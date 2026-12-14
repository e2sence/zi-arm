// "Motion journal": save the last two minutes, list the recordings, and replay one on the
// model. While a recording is shown the scene leaves the live arm; the panel keeps working.
import { $, btn } from './dom.js';
import { eventsNear, recordingTitle, replayFrame } from './logic.js';
import { texts } from './texts.js';

export function createJournal(app) {
  const S = app.S;
  const listEl = $('journal-list'), box = $('replay'), slider = $('replay-at'), banner = $('replay-note');
  let timer = 0;

  async function refresh() {
    const r = await app.link.command({ op: 'journal_list' });
    listEl.textContent = '';
    (r.ok ? r.names : []).forEach((name) => {
      const b = btn(recordingTitle(name), texts.REPLAY.play, () => open(name));
      if (S.replay && S.replay.recording.name === name) b.setAttribute('aria-current', 'true');
      listEl.appendChild(b);
    });
    if (r.ok && !r.names.length) listEl.textContent = texts.REPLAY.none;
  }

  async function open(name) {
    const r = await app.send(name, app.link.recording);
    if (!r.ok) return;
    S.replay = { recording: r.recording, index: r.recording.rows.length - 1 };
    slider.max = r.recording.rows.length - 1;
    slider.value = S.replay.index;
    refresh();
    app.render();
  }

  function pause() {
    clearInterval(timer);
    timer = 0;
    $('replay-play').textContent = '▶';
  }

  function play() {
    if (S.replay.index >= S.replay.recording.rows.length - 1) S.replay.index = 0;      // from the start again
    $('replay-play').textContent = '❚❚';
    timer = setInterval(() => {
      S.replay.index += 1;
      if (S.replay.index >= S.replay.recording.rows.length - 1) pause();
      app.render();
    }, S.replay.recording.period * 1000);
  }

  function close() {
    pause();
    S.replay = null;
    refresh();
    app.render();
  }

  $('journal').addEventListener('toggle', () => { if ($('journal').open) refresh(); });
  $('journal-save').addEventListener('click', async () => { if ((await app.send({ op: 'journal_save' })).ok) refresh(); });
  $('replay-play').addEventListener('click', () => (timer ? pause() : play()));
  $('replay-exit').addEventListener('click', close);
  slider.addEventListener('input', () => { pause(); S.replay.index = +slider.value; app.render(); });

  return {
    render() {
      const on = !!S.replay;
      box.hidden = !on;
      banner.hidden = !on;
      $('journal-save').disabled = !S.live;
      if (!on) return;
      const rec = S.replay.recording, frame = replayFrame(rec, S.replay.index);
      slider.value = S.replay.index;
      $('replay-time').textContent = texts.seconds(frame.t);
      $('replay-events').textContent = eventsNear(rec, frame.t).join(', ');
      banner.textContent = texts.REPLAY.banner + '  ' + recordingTitle(rec.name) + '  ·  ' + texts.seconds(frame.t);
    },
  };
}
