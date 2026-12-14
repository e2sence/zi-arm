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
  no_recording: (p) => `Записи «${p.name}» нет`,
  busy: () => 'Рука в движении: сначала остановите её',
  sim_only: () => 'Двигать руку со страницы можно только в симуляторе: ведите её рукой',
  motor_on: (p) => `Мотор ${p.joint} включён: настройки и ноль записываются в контроллер только при выключенном моторе`,
  no_controller: (p) => `У оси ${p.joint} нет контроллера: она не установлена`,
  bad_answer: (p) => `Контроллер ${p.joint} ответил не то, что спрошено (${p.said}). Настройки не приняты, повторите чтение`,
  no_answer: (p) => `Контроллеры не отвечают: ${p.joints.join(', ')}`,
  fault: (p) => `Ошибка контроллера ${p.joint}, код ${p.fault}`,
  watchdog: (p) => `Контроллер ${p.joint} отключился по таймауту`,
  move_timeout: (p) => `Рука не доехала за ${round(p.seconds)} с: упор или мал предел момента`,
  not_at_rest: () => 'Рука не успокаивается после остановки',
  inspection_off: () => 'Zone Inspect не подключён: нет файла inspect.json',
  inspection_unreachable: () => 'Zone Inspect не отвечает',
  inspection_refused: (p) => 'Zone Inspect: ' + (INSPECT[p.reason] || p.text || p.reason),
  link_down: () => 'Нет связи с процессом управления',
};

// Zone Inspect's own reasons, where the operator can do something about them.
const INSPECT = {
  code_not_found: 'код платы не читается: ближе, резче, меньше бликов',
  wrong_board: 'это плата другого изделия',
  recipe_not_found: 'нет опубликованного рецепта с именем программы',
  camera_offline: 'телефон не на связи: откройте на нём страницу камеры',
  camera_busy: 'телефон занят другим кадром',
  camera_timeout: 'телефон не прислал кадр вовремя',
  no_board: 'плата не начата: в программе нет кадра серийного номера перед зонами',
  no_zones: 'ни одна зона не проверена',
  zone_not_found: 'в рецепте нет зоны с таким номером',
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
  shot: (p) => `Кадр: зона ${p.zone} (прогон без проверки)`,
  board_started: (p) => `Плата ${p.serial}` + (p.previous ? `, проверялась раньше: ${p.previous}` : ''),
  zone_checked: (p) => `Зона ${p.zone}: ${ZONES[p.status] || p.status}`,
  board_done: (p) => `Плата ${p.serial}: ${VERDICTS[p.verdict] || p.verdict}`,
};

const STATUS = {
  no_link: () => 'Нет связи с процессом управления',
  other_version: () => 'Процесс управления другой версии, чем эта страница: перезапустите процесс и обновите страницу',
  fault: (st) => 'Ошибка: ' + refusal(st.fault),
  program: (st) => `Программа «${st.run.name}», шаг ${st.run.step + 1}`,
  moving: () => 'Едет',
  off: () => 'Моторы выключены',
  limp: () => 'Моторы отпущены, подъём держит',
  partial: () => 'Часть моторов выключена',
  holding: () => 'Стоит и держит',
};

export const ZONES = { ok: 'норма', warn: 'внимание', defect: 'ДЕФЕКТ', not_matched: 'кадр не совпал' };
export const VERDICTS = { pass: 'ГОДЕН', fail: 'БРАК' };
export const MODES = { off: 'выкл', position: 'держит', fault: 'ОШИБКА', timeout: 'ТАЙМАУТ' };
// What a controller reports, in one line: mode, fault code if any, supply voltage, board temperature.
export function jointLine(j) {
  const mode = (MODES[j.mode] || j.mode) + (j.fault ? ' ' + j.fault : '');
  return `${mode} · ${j.voltage.toFixed(1).replace('.', ',')} В · ${j.temperature}°`;
}
// The controller's own codes (moteus register 0x00f). 32..52 are faults, 96 and up are limits in effect.
const FAULTS = {
  32: 'сбой калибровки', 33: 'сбой драйвера мотора', 34: 'перенапряжение', 35: 'сбой энкодера',
  36: 'мотор не откалиброван', 37: 'перегрузка цикла ШИМ', 38: 'перегрев платы', 39: 'старт за пределом хода',
  40: 'низкое напряжение', 41: 'настройки изменены на ходу', 42: 'нет угла коммутации', 43: 'нет положения выхода',
  44: 'драйвер не включился', 45: 'устаревшая команда', 46: 'нарушение тайминга', 47: 'bemf без ускорения',
  48: 'неверные пределы хода', 49: 'ошибка по положению', 50: 'ошибка по скорости', 51: 'перегрев ключей',
  52: 'перегрев мотора',
  96: 'ограничен скоростью', 97: 'ограничен мощностью', 98: 'ограничен напряжением', 99: 'ограничен током',
  100: 'ограничен температурой платы', 101: 'ограничен температурой мотора', 102: 'ограничен заданным моментом',
  103: 'упёрся в предел хода', 104: 'торможение потоком', 105: 'ослабление поля', 106: 'ограничен температурой ключей',
};
export const fault = (code) => (code ? `${code} · ${FAULTS[code] || 'неизвестный код'}` : 'нет');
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
  return `${hello.rate_hz} раз в секунду; самая длинная пауза ${st.cycle_ms} мс, ` +
    `контроллеры ждут команду ${hello.watchdog_ms} мс`;
}
export const linkLine = (live, sim) => (!live ? 'нет связи с процессом управления'
  : sim ? 'симулятор: контроллеров и pi3hat нет, числа условные' : 'pi3hat, шина CAN-FD');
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
export const liveLine = (st, hello) => `X ${num(st.pose[0], 1)}  Y ${num(st.pose[1], 1)}  Z ${num(st.pose[2], 1)} мм  `
  + `кадр ${num(st.pose[3], 1)}°  ·  цикл ${hello.rate_hz} Гц, пауза до ${st.cycle_ms} мс  ·  опросов ${st.asked}`;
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
export const LOG_CLEAR = 'Очистить журнал';
// The command cycle in the top bar: its longest gap, and answers lost by all controllers together.
export const cycleShort = (st) => `цикл до ${st.cycle_ms} мс · потеряно ${st.joints.reduce((n, j) => n + Math.max(0, st.asked - j.heard), 0)}`;
// The Work tab, in large: the step and the board (events.js, nowView).
export const nowStep = (s) => (!s ? 'Программа не запущена' : s.active ? `Шаг ${s.n} из ${s.of}` : `Последний шаг: ${s.n} из ${s.of}`);
export const nowAct = (s) => (STEPS[s.type] || s.type) + (s.type === 'move' ? ` · ${s.label || `${round(s.x)}, ${round(s.y)}, ${round(s.z)}`}`
  : s.type === 'shot' ? ` · ${s.zone}` : s.type === 'wait' ? ` · ${s.s} с` : '');
export const nowBoard = (b) => (b.serial || 'Плата: читается номер') + (b.verdict ? ' — ' + (VERDICTS[b.verdict] || b.verdict) : '');
export const nowZones = (b) => `Зон проверено: ${b.checked}` + (b.bad ? ` · не в норме: ${b.bad}` : '');
