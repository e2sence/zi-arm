// The operator's language. The process speaks in codes (docs/PROTOCOL.md); every word shown
// on the page is here. tests/test_page.py checks that every code of the protocol has an entry.

const round = (v) => Math.round(v);

const REFUSALS = {
  bad_command: (p) => `Неверная команда: поле «${p.field}»`,
  out_of_reach: (p) => `Точка вне досягаемости: дальше полного вылета на ${round(p.over)} мм`,
  too_close: () => 'Точка слишком близко к оси J1',
  height_out_of_range: (p) => `Высота ${round(p.z)} мм вне хода подъёма`,
  joint_limit: (p) => `Ось J${p.joint} вышла бы на ${p.angle}°, её пределы ${p.min}…${p.max}°`,
  head_in_link: () => 'Там телефон упирается в звено 2: поднимите объектив выше',
  bad_step: (p) => `Шаг задан неверно: поле «${p.field}»`,
  no_program: (p) => `Программы «${p.name}» нет`,
  program_exists: (p) => `Программа «${p.name}» уже есть`,
  empty_program: (p) => `В программе «${p.name}» нет шагов`,
  no_step: (p) => `Шага ${p.step} нет`,
  sim_only: () => 'Двигать руку со страницы можно только в симуляторе: ведите её рукой',
  no_answer: (p) => `Контроллеры не отвечают: ${p.joints.join(', ')}`,
  fault: (p) => `Ошибка контроллера ${p.joint}, код ${p.fault}`,
  watchdog: (p) => `Контроллер ${p.joint} отключился по таймауту`,
  move_timeout: (p) => `Рука не доехала за ${round(p.seconds)} с: упор или мал предел момента`,
  not_at_rest: () => 'Рука не успокаивается после остановки',
  link_down: () => 'Нет связи с процессом управления',
};

const NOTES = {
  arrived: () => 'На месте',
  lift_done: () => 'Подъём на месте',
  parked: () => 'Подъём опущен',
  stopped: () => 'Остановлено',
  powered: () => 'Моторы включены',
  limp: () => 'Моторы отпущены, подъём держит',
  tour_done: () => 'Обход закончен',
  program_done: (p) => `Программа «${p.name}» выполнена`,
  tour_point: (p) => `Обход: точка (${p.x}, ${p.y})`,
  shot: (p) => `Кадр: зона ${p.zone} (пока без Zone Inspect)`,
};

const STATUS = {
  no_link: () => 'Нет связи с процессом управления',
  fault: (st) => 'Ошибка: ' + refusal(st.fault),
  program: (st) => `Программа «${st.run.name}», шаг ${st.run.step + 1}`,
  moving: () => 'Едет',
  off: () => 'Моторы выключены',
  limp: () => 'Моторы отпущены, подъём держит',
  partial: () => 'Часть моторов выключена',
  holding: () => 'Стоит и держит',
};

export const MODES = { off: 'выкл', position: 'держит', fault: 'ОШИБКА', timeout: 'ТАЙМАУТ' };
export const JOINTS = ['Плечо, MAD 1005', 'Локоть, MAD 1005', 'Поворот головки, 8308', 'Подъём, 8308'];
export const STEPS = { move: 'Ехать в точку', shot: 'Кадр зоны', wait: 'Пауза', park: 'Опустить подъём' };

export function refusal(error) {
  const make = REFUSALS[error.code];
  return make ? make(error.params || {}) : 'Отказ: ' + error.code;
}

// The line under the status: how the last motion ended, or what it is doing.
export function note(n) {
  if (!n) return '';
  if (n.kind === 'refused') return 'Отказ: ' + refusal(n);
  const make = NOTES[n.code];
  return make ? make(n.params || {}) : n.code;
}

export const status = (key, st) => STATUS[key](st);

export function subtitle(live, limp, sim) {
  if (!live) return 'Рука станции Zone Inspect.';
  if (!limp) return 'Отпустите ползунок — рука поедет.';
  return sim ? 'Моторы отпущены: ползунки двигают руку как рука оператора. Высота задаётся подъёмом.'
    : 'Моторы отпущены: ведите руку рукой, высоту задавайте ползунком Z.';
}

export const mm = (v) => (Math.abs(v) < 0.5 ? 0 : Math.round(v)) + ' мм';
export const degrees = (v) => v.toFixed(1).replace('.', ',') + '°';
