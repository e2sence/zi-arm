// The bar over every tab: connection, what the arm is doing, how the last command ended, the
// command cycle, and the buttons that are always at hand (stop, motors, park).
import { $ } from './dom.js';
import { isLimp, statusKey } from './logic.js';
import * as texts from './texts.js';

export function createStatus(app, scene) {
  const stateEl = $('state'), noteEl = $('note'), connEl = $('conn');

  $('btn-stop').addEventListener('click', () => { app.S.edit = null; app.send({ op: 'stop' }); });
  $('btn-limp').addEventListener('click', () => app.send({ op: 'limp' }));
  $('btn-power').addEventListener('click', () => app.send({ op: 'power' }));
  $('btn-park').addEventListener('click', () => app.send({ op: 'park' }));
  $('btn-tour').addEventListener('click', () => app.send({ op: 'tour', z: +$('cz').value }));
  $('btn-view').addEventListener('click', () => scene.home());

  return {
    render() {
      const S = app.S, st = S.st, live = S.live;
      const key = statusKey(live, st, S.mismatch);
      stateEl.firstChild.nodeValue = texts.status(key, st);
      stateEl.classList.toggle('err', key === 'no_link' || key === 'other_version' || key === 'fault');
      // a refusal of the last command stays until the next command; otherwise the process's own note
      noteEl.textContent = S.refused || (st ? texts.note(st.note) : '');
      connEl.textContent = !live ? 'нет связи' : S.sim ? 'симулятор' : 'робот';
      connEl.classList.toggle('sim', live && S.sim);
      $('top-cycle').textContent = st ? texts.cycleShort(st) : '';
      $('top-cycle').classList.toggle('bad', !!st && st.joints.some((j) => j.heard < st.asked));
      const limp = !!st && isLimp(st.target);
      $('sub').textContent = texts.subtitle(live, limp, S.sim);
      ['btn-stop', 'btn-limp', 'btn-park', 'btn-tour', 'btn-power'].forEach((id) => { $(id).disabled = !live; });
      $('btn-power').hidden = !limp;
      $('btn-limp').hidden = !!st && st.target.slice(0, 3).every((v) => v === null);     // already released
    },
  };
}
