// Russian: the words the page's modules put on the screen themselves: labels, units, the lines of
// the tables and of the event log. The page's standing words in Russian are in index.html.
import { fault, note, refusal, VERDICTS, ZONES } from './ru.js';

const round = (v) => Math.round(v);
export const MODES = { off: 'выкл', position: 'держит', fault: 'ОШИБКА', timeout: 'ТАЙМАУТ' };
// What a controller reports, in one line: mode, fault code if any, supply voltage, board temperature.
export function jointLine(j) {
  const mode = (MODES[j.mode] || j.mode) + (j.fault ? ' ' + j.fault : '');
  return `${mode} · ${j.voltage.toFixed(1).replace('.', ',')} В · ${j.temperature}°`;
}
export const ABSENT = 'не установлен';
// The controllers' own settings, by their names in the controller (app/tuning.py, SETTINGS).
export const SETTINGS = {
  'servo.pid_position.kp': 'Жёсткость kp, Н·м на оборот', 'servo.pid_position.ki': 'Интегральная часть ki',
  'servo.pid_position.kd': 'Демпфирование kd', 'servo.pid_position.ilimit': 'Предел интегральной части, Н·м',
  'servo.max_current_A': 'Предел тока, А', 'servopos.position_min': 'Предел хода, от, обороты',
  'servopos.position_max': 'Предел хода, до, обороты', 'servo.position_derate': 'Спад момента за пределом хода, обороты',
  'servo.timeout_mode': 'При потере команд: 12 стоять, 10 держать, 0 отпустить',
};
export const SETTING_STATES = { same: 'в контроллере то же, что в arm.json', differs: 'в контроллере другое значение',
  unset: 'в arm.json значение не задано' };
export const setting = (v) => (v === null ? 'не задано' : String(+v.toPrecision(6)).replace('.', ','));
const comma = (v, digits) => v.toFixed(digits).replace('.', ',');
export const REACH = 'Куда пускает контроллер, градусы оси';
const end = (v) => (v === null ? 'без предела' : comma(v, 1) + '°');
export const reach = (r) => (r.from === null && r.to === null ? 'пределов нет' : `от ${end(r.from)} до ${end(r.to)}`)
  + (r.inside ? '' : ` · на странице ${r.min}…${r.max}°`);
export const PACE = { velocity: 'скорость, градусов в секунду', accel: 'ускорение, градусов в секунду за секунду' };
export const paceTime = (t) => comma(t, 2) + ' с';
export const paceLine = (p) => (p.time - 2 * p.ramp > 0.0005
  ? `разгон ${comma(p.ramp, 2)} с · ровно ${comma(p.time - 2 * p.ramp, 2)} с на ${comma(p.peak, 0)} °/с · торможение ${comma(p.ramp, 2)} с`
  : `разгон ${comma(p.ramp, 2)} с до ${comma(p.peak, 0)} °/с и сразу торможение: до своей скорости ось не доходит`);
export const volts = (v) => v.toFixed(1).replace('.', ',') + ' В';
export const torque = (t) => t.toFixed(2).replace('.', ',') + ' Н·м';
export function cycleLine(st, hello) {
  if (!st) return '—';
  return `самая длинная пауза ${st.cycle_ms} мс, контроллеры ждут команду ${hello.watchdog_ms} мс`;
}
export const linkLine = (live, sim) => (!live ? 'нет связи с процессом управления'
  : sim ? 'симулятор: контроллеров и pi3hat нет, числа условные' : 'pi3hat, шина CAN-FD');
export const JOINTS = ['Плечо, MAD 1005', 'Локоть, MAD 1005', 'Поворот головки, 8308', 'Подъём, 8308'];
export const STEPS = { move: 'Ехать в точку', shot: 'Кадр зоны', wait: 'Пауза', park: 'Опустить подъём' };

export function subtitle(live, limp, sim) {
  if (!live) return 'Рука станции Zone Inspect.';
  if (!limp) return 'Отпустите ползунок — рука поедет.';
  return sim ? 'Моторы отпущены: ползунки двигают руку как рука оператора. Высота задаётся подъёмом.'
    : 'Моторы отпущены: ведите руку рукой, высоту задавайте ползунком Z.';
}

export const mm = (v) => (Math.abs(v) < 0.5 ? 0 : Math.round(v)) + ' мм';
// Seconds before the end of a recording; never "-0,0".
export const seconds = (t) => (Math.abs(t) < 0.05 ? 0 : t).toFixed(1).replace('.', ',') + ' с';
export const degrees = (v) => v.toFixed(1).replace('.', ',') + '°';
// A joint's range beside its zero in joint set-up: "ход −10…+135°".
const signed = (v) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v);
export const travel = (j) => `ход ${signed(j.min)}…${signed(j.max)}°`;
// Where the lens is in the zero pose, to check the arm against the table.
export const zeroPose = ([x, y, z, yaw]) => `В этой позе объектив над точкой X ${Math.round(x)}, Y ${Math.round(y)} мм стола, `
  + `на высоте ${Math.round(z)} мм, кадр повёрнут на ${Math.round(yaw)}°.`;
// The working screen's monitor: the live table's columns and the lines of the event log (events.js).
export const LIVE = ['Ось', 'Угол', 'Цель', 'Ошибка', 'Момент', 'Режим', 'Код', 'В', '°C', 'Потери'];
const num = (v, digits) => (v === null ? '—' : comma(v, digits));
export const liveCells = (name, r) => [name, num(r.angle, 2), num(r.target, 2), num(r.error, 2), num(r.torque, 2),
  MODES[r.mode] || r.mode, r.fault || '', comma(r.voltage, 1), r.temperature, r.lost || ''];
export const liveLine = (st) => `X ${num(st.pose[0], 1)}  Y ${num(st.pose[1], 1)}  Z ${num(st.pose[2], 1)} мм  `
  + `кадр ${num(st.pose[3], 1)}°  ·  пауза цикла до ${st.cycle_ms} мс  ·  опросов ${st.asked}`;
const EVENTS = {
  note: (e) => note(e.note),
  fault: (e) => 'Ошибка: ' + refusal(e.error),
  step: (e) => `Программа «${e.name}»: шаг ${e.step + 1}`,
  mode: (e) => `${e.joint}: ${MODES[e.mode] || e.mode}` + (e.fault ? `, код ${fault(e.fault)}` : ''),
  lost: (e) => `${e.joint}: ответ потерян, всего ${e.lost} из ${e.asked}`,
  cycle: (e) => `Цикл команд: пауза ${e.ms} мс`,
  sent: (e) => '→ ' + e.text,
  refused: (e) => '✗ ' + refusal(e.error),
  up: () => 'Связь с процессом управления есть',
  down: () => 'Связь с процессом управления потеряна',
};
export const event = (e) => EVENTS[e.kind](e);
// The command cycle in the top bar: its longest gap, and answers lost by all controllers together.
export const cycleShort = (st) => `цикл до ${st.cycle_ms} мс · потеряно ${st.joints.reduce((n, j) => n + Math.max(0, st.asked - j.heard), 0)}`;
// The Work tab, in large: the step and the board (events.js, nowView).
export const nowStep = (s) => (!s ? 'Программа не запущена' : s.active ? `Шаг ${s.n} из ${s.of}` : `Последний шаг: ${s.n} из ${s.of}`);
export const nowAct = (s) => (STEPS[s.type] || s.type) + (s.type === 'move' ? ` · ${s.label || `${round(s.x)}, ${round(s.y)}, ${round(s.z)}`}`
  : s.type === 'shot' ? ` · ${s.zone}` : s.type === 'wait' ? ` · ${s.s} с` : '');
export const nowBoard = (b) => (b.serial || 'Плата: читается номер') + (b.verdict ? ' — ' + (VERDICTS[b.verdict] || b.verdict) : '');
export const nowZones = (b) => `Зон проверено: ${b.checked}` + (b.bad ? ` · не в норме: ${b.bad}` : '');
// What the modules say themselves.
export const conn = (live, sim) => (!live ? 'нет связи' : sim ? 'симулятор' : 'робот');
export const answers = (r, asked) => `${r.heard} из ${asked}` + (r.lost ? `, потеряно ${r.lost}` : '');
export const CAMERA_FAKE = 'имитация: телефон не нужен';
export const phone = (online) => (online ? 'Телефон на связи' : 'Телефон не подключён');
export const REPLAY = { play: 'Проиграть запись на модели', none: 'Записей пока нет.', banner: 'ЗАПИСЬ' };
export const axisLabel = (name, unit) => `${name}, ${unit === 'mm' ? 'мм' : 'градусы'}`;
export const commanded = (target) => (target === null ? 'мотор выключен' : 'задано ' + degrees(target));
export const PROGRAMS = { none: 'программ пока нет', remove: 'Удалить', sure: 'Точно?',
  create: 'Создайте программу: её имя должно совпадать с именем рецепта в Zone Inspect.',
  empty: 'Шагов нет. Наведите объектив и нажмите «+ Точка здесь».' };
export const programOption = (name, steps) => `${name}  ·  ${steps} шаг.`;
export const changed = (when) => `изменена ${when}`;
export const SETUP = { saved: 'Записано в arm.json.', here: '0° здесь',
  unsaved: 'Принято до перезапуска: процесс работает на образце настроек, в файл не записано.' };
export const zeroTitle = (n) => `Ось J${n} сейчас стоит в нуле`;
export const flipTitle = (n) => `Ось J${n} считает в обратную сторону: развернуть`;
export const VIEWS = ['Спереди', 'Сзади', 'Справа', 'Слева', 'Сверху', 'Снизу'];
export const STEP = { mark: 'Метка', markTitle: 'Сделать эту зону меткой привязки: объектив должен стоять в точке перед этим кадром; запоминается, как зона лежит в кадре. Ещё раз — снять метку', try: 'Примерить', tryTitle: 'Снять кадр и сравнить с этой зоной рецепта: в плату ничего не пишется', label: 'Метка точки', labelHint: 'метка', zone: 'Зона', pause: 'Пауза, секунд', seconds: ', с', here: 'Сюда',
  hereTitle: 'Записать в шаг текущее положение объектива', run: 'Выполнить только этот шаг', up: 'Выше', down: 'Ниже',
  remove: 'Удалить шаг', select: 'Выбрать шаг' };
export const CONF = { setting: 'Настройка', apply: 'Записать', take: 'Взять', columns: 'arm.json · контроллер',
  applyTitle: 'Записать значения из arm.json в контроллер и сохранить в нём. Мотор этой оси должен быть выключен',
  takeTitle: 'Принять то, что сейчас в контроллере, как значения arm.json' };
export const wantLabel = (joint, name) => `${joint}: ${name}, в arm.json`;
// A frame looked at and a zone tried while a program is taught (look.js).
export const LOOK = { frame: 'Кадр', zone: 'Зона в кадре', reference: 'Эталон', close: 'Закрыть',
  now: 'Кадр с телефона: ничего не проверялось.' };
export const tryLine = (r) => `Примерка зоны ${r.zone}${r.label ? ' ' + r.label : ''}: ${ZONES[r.status] || r.status}` + (r.verdict ? ` (${r.verdict})` : '') + '. В плату ничего не записано.';
const aside = (v, plus, minus) => (Math.abs(v) < 0.005 ? null : `${v > 0 ? plus : minus} на ${round(Math.abs(v) * 100)} %`);
export const fitLine = (f) => (!f ? 'Положение зоны в кадре неизвестно.' : !f.aligned ? 'Плата в кадре не найдена.'
  : `Зона в кадре на ${round(f.coverage * 100)} % · центр зоны ${[aside(f.offset[0], 'правее', 'левее'), aside(f.offset[1], 'ниже', 'выше')].filter(Boolean).join(', ') || 'в центре кадра'}`
    + ` · повёрнута на ${comma(f.rotation_deg, 1)}°` + (f.view_deviation_deg == null ? '' : ` · ракурс отличается на ${comma(f.view_deviation_deg, 1)}°`));
// The program fitted to the board by its marks (app/register.py).
export const FIX = { reset: 'Сбросить', resetTitle: 'Забыть привязку: рука поедет по точкам, как они записаны' };
export const fixLine = (fix, marks) => (fix ? `привязана ${fix.when} · меток ${fix.marks} · сдвиг ${comma(fix.shift, 1)} мм · поворот ${comma(fix.turn, 2)}°`
  : `меток ${marks} · не привязана: привязка пройдёт перед первой проверкой платы`);
