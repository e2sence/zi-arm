// The top of the panel: connection, what the arm is doing, how the last command ended, and the
// buttons that are always at hand (stop, motors, park). Also the two tabs.
import { $, remember } from './dom.js';
import { isLimp, statusKey } from './logic.js';
import * as texts from './texts.js';

const TABS = ['manual', 'prog'];

export function createStatus(app, scene) {
  const stateEl = $('state'), noteEl = $('note'), connEl = $('conn');

  function showTab(name) {
    TABS.forEach((k) => {
      $('tab-' + k).hidden = k !== name;
      $('tabb-' + k).setAttribute('aria-selected', k === name ? 'true' : 'false');
    });
    remember('zi_tab', name);
  }
  TABS.forEach((k) => $('tabb-' + k).addEventListener('click', () => showTab(k)));
  showTab(remember('zi_tab') === 'prog' ? 'prog' : 'manual');

  $('btn-stop').addEventListener('click', () => { app.S.edit = null; app.send({ op: 'stop' }); });
  $('btn-limp').addEventListener('click', () => app.send({ op: 'limp' }));
  $('btn-power').addEventListener('click', () => app.send({ op: 'power' }));
  $('btn-park').addEventListener('click', () => app.send({ op: 'park' }));
  $('btn-tour').addEventListener('click', () => app.send({ op: 'tour', z: +$('cz').value }));
  $('btn-view').addEventListener('click', () => scene.home());

  return {
    render() {
      const S = app.S, st = S.st, live = S.live;
      const key = statusKey(live, st);
      stateEl.firstChild.nodeValue = texts.status(key, st);
      stateEl.classList.toggle('err', key === 'no_link' || key === 'fault');
      // a refusal of the last command stays until the next command; otherwise the process's own note
      noteEl.textContent = S.refused || (st ? texts.note(st.note) : '');
      connEl.textContent = !live ? 'нет связи' : S.sim ? 'симулятор' : 'робот';
      connEl.classList.toggle('sim', live && S.sim);
      const limp = !!st && isLimp(st.target);
      $('sub').textContent = texts.subtitle(live, limp, S.sim);
      ['btn-stop', 'btn-limp', 'btn-park', 'btn-tour', 'btn-power'].forEach((id) => { $(id).disabled = !live; });
      $('btn-power').hidden = !limp;
      $('btn-limp').hidden = !!st && st.target.slice(0, 3).every((v) => v === null);     // already released
    },
  };
}
