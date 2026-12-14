// The Work tab's right side under the model: in large, the step the program is on and the board.
import { $ } from './dom.js';
import { nowView } from './events.js';
import { showPicture } from './look.js';
import { texts } from './texts.js';

export function createNow(app) {
  return {
    render() {
      if (app.S.tab !== 'run') return;
      const v = nowView(app.S.live ? app.S.st : null, app.S.programs);
      $('now-step').textContent = texts.nowStep(v.step);
      $('now-act').textContent = v.step ? texts.nowAct(v.step) : '';
      $('now').classList.toggle('going', !!v.step && v.step.active);
      $('now-board').textContent = v.board ? texts.nowBoard(v.board) : '';
      $('now-board').classList.toggle('bad', !!v.board && v.board.verdict === 'fail');
      $('now-zones').textContent = v.board ? texts.nowZones(v.board) : '';
      showPicture(app.link, $('now-picture'), app.S.live && app.S.st && app.S.st.board ? app.S.st.board.picture : null);
    },
  };
}
