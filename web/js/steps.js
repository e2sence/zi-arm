// The rows of a program's steps: each shows one action and lets the operator edit it in place.
import { btn, el, numberInput, textInput } from './dom.js';
import { STEPS } from './texts.js';

// api: {set(i, patch), run(i), move(i, to), remove(i), select(i)}
function editor(step, i, api) {
  const body = el('div', 'body');
  const line = (...parts) => { const l = el('div', 'l'); l.append(...parts); body.appendChild(l); return l; };
  const caption = (text) => el('span', 'k', text);
  if (step.type === 'move') {
    line(caption(STEPS.move), textInput(step.label || '', 'Название точки', (v) => api.set(i, { label: v }), 'Точка'));
    const xyz = ['x', 'y', 'z'].map((k) => numberInput(Math.round(step[k]), k.toUpperCase() + ', мм',
      () => api.set(i, { x: +xyz[0].value, y: +xyz[1].value, z: +xyz[2].value })));
    line(caption('X'), xyz[0], caption('Y'), xyz[1], caption('Z'), xyz[2],
      btn('Сюда', 'Записать в шаг текущее положение объектива', () => api.set(i, { here: true }))).classList.add('xyz');
  } else if (step.type === 'shot') {
    const zone = textInput(String(step.zone), 'Зона', (v) => api.set(i, { zone: v }));
    zone.className = 'short';
    line(caption(STEPS.shot), zone);
  } else if (step.type === 'wait') {
    const seconds = numberInput(step.s, 'Пауза, секунд', () => api.set(i, { s: +seconds.value }), 0.1);
    seconds.className = 'short';
    line(caption(STEPS.wait), seconds, caption('с'));
  } else {
    line(caption(STEPS[step.type] || step.type));
  }
  return body;
}

export function renderSteps(container, steps, api) {
  container.textContent = '';
  if (!steps.length) container.appendChild(el('p', 'note', 'Шагов нет. Наведите объектив и нажмите «+ Точка здесь».'));
  steps.forEach((step, i) => {
    const row = el('div', step.type === 'move' ? 'step' : 'step simple');
    row.dataset.i = i;
    const number = btn(String(i + 1), 'Выбрать шаг', () => api.select(i));
    number.className = 'n';
    const tools = el('div', 'tools');
    tools.append(
      btn('▶', 'Выполнить только этот шаг', () => api.run(i)),
      btn('↑', 'Выше', () => api.move(i, i - 1)),
      btn('↓', 'Ниже', () => api.move(i, i + 1)),
      btn('×', 'Удалить шаг', () => api.remove(i)));
    row.append(number, editor(step, i, api), tools);
    container.appendChild(row);
  });
}

// Highlight the selected step and the one the process is on (or has just finished).
export function markSteps(container, selected, run) {
  container.querySelectorAll('.step').forEach((row) => {
    const i = +row.dataset.i;
    row.classList.toggle('sel', i === selected);
    row.classList.toggle('run', !!run && run.active && run.step === i);
    row.classList.toggle('done', !!run && !run.active && run.step === i);
  });
}
