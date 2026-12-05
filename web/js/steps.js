// The table of a program's steps: one row per action, edited in place.
import { btn, el, numberInput, textInput } from './dom.js';
import { STEPS } from './texts.js';

const cell = (cls, ...content) => { const td = el('td', cls); td.append(...content); return td; };

// The cells between the action's name and the tools: label or zone, then X, Y, Z.
function fields(step, i, api) {
  if (step.type === 'move') {
    const xyz = ['x', 'y', 'z'].map((k) => numberInput(Math.round(step[k]), k.toUpperCase() + ', мм',
      () => api.set(i, { x: +xyz[0].value, y: +xyz[1].value, z: +xyz[2].value })));
    return [cell('', textInput(step.label || '', 'Метка точки', (v) => api.set(i, { label: v }), 'метка')),
      ...xyz.map((input) => cell('num', input))];
  }
  if (step.type === 'shot') {
    const zone = textInput(String(step.zone), 'Зона', (v) => api.set(i, { zone: v }));
    zone.className = 'short';
    return [cell('', zone), cell('num'), cell('num'), cell('num')];
  }
  if (step.type === 'wait') {
    const seconds = numberInput(step.s, 'Пауза, секунд', () => api.set(i, { s: +seconds.value }), 0.1);
    seconds.className = 'short';
    return [cell('', seconds), cell('num'), cell('num'), cell('num')];
  }
  return [cell(''), cell('num'), cell('num'), cell('num')];
}

// api: {select(i), set(i, patch), run(i), move(i, to), remove(i)}
export function renderSteps(body, steps, api) {
  body.textContent = '';
  steps.forEach((step, i) => {
    const row = el('tr');
    row.dataset.i = i;
    const tools = [];
    if (step.type === 'move') tools.push(btn('Сюда', 'Записать в шаг текущее положение объектива', () => api.set(i, { here: true })));
    tools.push(
      btn('▶', 'Выполнить только этот шаг', () => api.run(i)),
      btn('↑', 'Выше', () => api.move(i, i - 1)),
      btn('↓', 'Ниже', () => api.move(i, i + 1)),
      btn('×', 'Удалить шаг', () => api.remove(i)));
    const unit = step.type === 'wait' ? ', с' : '';
    row.append(cell('n', btn(String(i + 1), 'Выбрать шаг', () => api.select(i))),
      cell('act', (STEPS[step.type] || step.type) + unit), ...fields(step, i, api), cell('tools', ...tools));
    // a click anywhere on the row that is not a control selects it
    row.addEventListener('click', (ev) => { if (!ev.target.closest('button, input')) api.select(i); });
    body.appendChild(row);
  });
}

// Highlight the selected step and the one the process is on (or has just finished).
export function markSteps(body, selected, run) {
  body.querySelectorAll('tr').forEach((row) => {
    const i = +row.dataset.i;
    const running = !!run && run.active && run.step === i;
    row.classList.toggle('sel', i === selected);
    row.classList.toggle('done', !!run && !run.active && run.step === i);
    if (running && !row.classList.contains('run')) row.scrollIntoView({ block: 'nearest' });
    row.classList.toggle('run', running);
  });
}
