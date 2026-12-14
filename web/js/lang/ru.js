// Russian: what the process says in codes (docs/PROTOCOL.md) and what the controllers report, in
// words. tests/test_page.py checks that every code of the protocol has an entry in every language.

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
  no_picture: () => 'Этой картинки уже нет: снимите кадр заново',
  no_marks: (p) => `В программе «${p.name}» нет меток: отметьте зоны кнопкой «Метка»`,
  not_at_point: (p) => `Объектив не в точке шага ${p.step}: сначала приведите руку в точку перед этим кадром`,
  mark_not_found: (p) => `Метка, зона ${p.zone}: зона в кадре не найдена`,
  mark_not_reached: (p) => `Метка, зона ${p.zone}: не удалось навестись, остаётся ${p.off} мм`,
  fit_unsound: (p) => `Привязка не принята: сдвиг ${p.shift} мм, поворот ${p.turn}° — это больше допустимого`,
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
  api_old: 'сервис Zone Inspect старой версии: примерки зон и картинок в нём нет',
  image_gone: 'картинка в Zone Inspect уже не хранится',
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
  mark_found: (p) => `Метка, зона ${p.zone}: найдена в ${p.off} мм от записанной точки`,
  fitted: (p) => `Программа «${p.name}» привязана по меткам (${p.marks}): сдвиг ${p.shift} мм, поворот ${p.turn}°`,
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
