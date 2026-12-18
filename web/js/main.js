// The page: wires the link to the process, the 3D view and the panel together.
// S is the page's whole state; every module reads it and calls app.render() after changing it.
import { createArm } from './armview.js';
import { createCamera } from './camera.js';
import { createControllers } from './controllers.js';
import { $, el, remember } from './dom.js';
import { createLink, oncePer } from './link.js';
import { createLook } from './look.js';
import { createJournal } from './journal.js';
import { ghostPose, replayFrame, sceneKey, showsZero } from './logic.js';
import { createManual } from './manual.js';
import { createMonitor } from './monitor.js';
import { createNow } from './now.js';
import { createOverlay } from './overlay.js';
import { createPace } from './pace.js';
import { createPrograms } from './programs.js';
import { createScene } from './scene.js';
import { createSetup } from './setup.js';
import { createStatus } from './status.js';
import { createTabs } from './tabs.js';
import { createTuning } from './tuning.js';
import { chosen, LANGUAGES, setLanguage, texts, wordPage } from './texts.js';

const S = {
  live: false,       // the event stream is open
  sim: false,        // the process runs a simulated arm
  inspection: 'off', // 'live', 'fake' or 'off': what stands behind "inspect the board"
  st: null,          // the last state event
  programs: {},      // the last programs event
  edit: null,        // joint angles being previewed, not yet commanded
  drag: null,        // {x, y} while an X or Y slider is dragged
  refused: '',       // why the last command was refused, in words
  replay: null,      // {recording, index} while a recording is shown instead of the live arm
  mismatch: false,   // the process answers, but speaks another version of the protocol
  tab: 'run',        // the tab shown: 'run', 'move', 'program' or 'ctl'
};

function fail() {
  $('view').style.display = 'none';
  $('fail').style.display = 'flex';
}

async function start() {
  const app = { S, render: () => {}, send: null, link: null };
  const scene = createScene($('view'), $('stage'), $('cube'), texts.VIEWS);
  const meshes = await (await fetch('meshes.json')).json();
  const arm = createArm(scene, meshes);
  let overlay = null, lastKey = '';

  // A state is kept as it arrives and drawn with the next frame: a display slower than the stream
  // (the Pi's own browser) shows the newest state late by a frame, not every state late by a queue.
  const drawSoon = oncePer((fn) => requestAnimationFrame(fn), () => app.render());
  app.link = createLink({
    onState: (st) => { S.st = st; S.live = true; drawSoon(); },
    onPrograms: (programs) => { S.programs = programs; programs_.render(true); },
    onUp: () => { S.live = true; monitor.say({ kind: 'up' }); app.render(); },
    onDown: () => { if (S.live) monitor.say({ kind: 'down' }); S.live = false; S.st = null; app.render(); },
  });
  // A command from the panel: a refusal is shown in words until the next command.
  app.send = async (msg, ask = app.link.command) => {
    monitor.say({ kind: 'sent', text: JSON.stringify(msg) });
    const reply = await ask(msg);
    S.refused = reply.ok ? '' : texts.refusal(reply.error);
    if (!reply.ok) monitor.say({ kind: 'refused', error: reply.error });
    app.render();
    return reply;
  };

  const monitor = createMonitor(app);
  app.look = createLook(app);
  const status = createStatus(app, scene), manual = createManual(app), programs_ = createPrograms(app);
  createCamera(app);
  const setup = createSetup(app);
  const journal = createJournal(app), controllers = createControllers(app), tuning = createTuning(app);
  const pace = createPace(app), now = createNow(app);
  const tabs = createTabs(app, () => { programs_.render(true); app.render(); });
  ['v-ref', 'v-hw'].forEach((id) => $(id).addEventListener('change', () => app.render()));

  app.render = () => {
    status.render();
    monitor.render();
    manual.render();
    programs_.mark();
    setup.render();
    journal.render();
    controllers.render();
    tuning.render();
    pace.render();
    now.render();
    // the scene shows the live arm, or a moment of a recording being replayed
    const st = S.replay ? replayFrame(S.replay.recording, S.replay.index) : S.st;
    if (!st || !overlay) return;
    const ghost = ghostPose(S.replay ? null : S.edit, st, 1.0, showsZero(S.tab, S.settingUp, S.replay)), shown = [$('v-ref').checked, $('v-hw').checked];
    const key = sceneKey(st, ghost, shown);
    if (key === lastKey) return;                       // the state arrives 20 times a second; redraw only on change
    lastKey = key;
    arm.pose(st.q);
    arm.ghost(ghost);
    arm.show(...shown);
    const frame = overlay.update(st.pose);
    $('fr').textContent = Math.round(frame[0]) + ' × ' + Math.round(frame[1]);
    $('yaw').textContent = Math.round(st.pose[st.pose.length - 1]) + '°';
    scene.redraw();
  };

  tabs.start();
  scene.start();
  // The process may not be up yet: keep asking until it answers.
  for (;;) {
    try {
      const hello = await app.link.hello();
      S.mismatch = false;
      S.sim = hello.sim;
      S.inspection = hello.inspection;
      manual.limits(hello);
      monitor.limits(hello);
      setup.limits(hello);
      arm.zero(hello.geometry.zero_pose);
      arm.height(hello.geometry.lens_height);
      $('cz-out').textContent = texts.mm(hello.geometry.lens_height);
      controllers.limits(hello);
      overlay = createOverlay(scene, hello.field, ['dim-x', 'dim-y', 'dim-z'].map($), hello.geometry.lens_height);
      break;
    } catch (e) {
      S.mismatch = e.protocol !== undefined;
      app.render();
      await new Promise((r) => setTimeout(r, 1000));
    }
  }
  app.link.listen();
  pace.load();
  programs_.render(true);
  app.render();
}

// The operator's language: the one chosen here before, else the browser's. Another choice reloads
// the page, so that every module draws its words anew.
function language() {
  setLanguage(chosen(remember('zi_lang'), navigator.language));
  wordPage(document);
  const pick = $('lang');
  Object.entries(LANGUAGES).forEach(([code, name]) => { pick.append(el('option', '', name)); pick.lastChild.value = code; });
  pick.value = texts.language;
  pick.addEventListener('change', () => { remember('zi_lang', pick.value); location.reload(); });
}

language();
if (window.THREE) start().catch(fail); else fail();
