// The controllers' own settings on the "Controllers" tab: what arm.json wants beside what each
// controller holds. A typed value goes into arm.json; "write" puts arm.json into the controller,
// "take" puts the controller into arm.json. Nothing here moves the arm.
import { $, btn, el, numberInput } from './dom.js';
import { settingState } from './logic.js';
import * as texts from './texts.js';

export function createTuning(app) {
  const head = $('conf-head'), body = $('conf-rows'), foot = $('conf-actions');
  let controllers = null;                              // the last conf_read, kept up to date by the other commands

  async function ask(msg) {
    const reply = await app.send(msg);
    if (!reply.ok) return;
    if (reply.controllers) controllers = reply.controllers;
    else if (controllers) controllers = controllers.map((c, i) => (i === msg.joint ? reply.controller : c));
    draw();
  }
  $('conf-read').addEventListener('click', () => ask({ op: 'conf_read' }));

  function cell(joint, index, setting) {
    const td = el('td', 'num');
    if (joint.absent) { td.textContent = '—'; return td; }
    const state = settingState(setting.want, setting.have);
    const want = numberInput(setting.want === null ? '' : setting.want, `${joint.name}: ${setting.name}, в arm.json`,
      () => { if (want.value !== '') ask({ op: 'conf_want', joint: index, name: setting.name, value: +want.value }); }, 'any');
    want.placeholder = '—';
    td.append(want, el('span', 'have', texts.setting(setting.have)));
    td.classList.toggle('differs', state === 'differs');
    td.title = texts.SETTING_STATES[state];
    return td;
  }

  function draw() {
    head.replaceChildren(); body.replaceChildren(); foot.replaceChildren();
    if (!controllers) return;
    const top = head.appendChild(el('tr'));
    top.append(el('th', '', 'Настройка'), ...controllers.map((c) => el('th', 'num', c.name + ': в arm.json · в контроллере')));
    const names = (controllers.find((c) => !c.absent) || { settings: [] }).settings.map((s) => s.name);
    names.forEach((name, k) => {
      const tr = body.appendChild(el('tr'));
      const label = tr.appendChild(el('td', '', texts.SETTINGS[name] || name));
      label.title = name;
      controllers.forEach((c, i) => tr.appendChild(cell(c, i, c.settings[k])));
    });
    const reach = body.appendChild(el('tr'));
    reach.appendChild(el('td', '', texts.REACH));
    controllers.forEach((c) => {
      const td = reach.appendChild(el('td', 'num', c.absent ? '—' : texts.reach(c.reach)));
      td.classList.toggle('differs', !c.absent && !c.reach.inside);
    });
    const actions = foot.appendChild(el('tr'));
    actions.appendChild(el('td'));
    controllers.forEach((c, i) => {
      const td = actions.appendChild(el('td', 'num'));
      if (c.absent) { td.textContent = texts.ABSENT; return; }
      td.append(
        btn('Записать в контроллер', 'Записать значения из arm.json в контроллер и сохранить в нём. Мотор этой оси должен быть выключен',
          () => ask({ op: 'conf_apply', joint: i })),
        btn('Взять из контроллера', 'Принять то, что сейчас в контроллере, как значения arm.json',
          () => ask({ op: 'conf_take', joint: i })));
    });
  }

  return {
    render() {
      $('conf-read').disabled = !app.S.live;
      if (!app.S.live && controllers) { controllers = null; draw(); }      // after a break the numbers may be stale
    },
  };
}
