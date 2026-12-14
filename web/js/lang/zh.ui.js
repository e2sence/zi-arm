// Chinese: the words the page's modules put on the screen themselves: labels, units, the lines of
// the tables and of the event log. The page's standing words in Chinese are in zh.page.js.
import { fault, note, refusal, VERDICTS, ZONES } from './zh.js';

const round = (v) => Math.round(v);
export const MODES = { off: '关闭', position: '保持', fault: '故障', timeout: '超时' };
// What a controller reports, in one line: mode, fault code if any, supply voltage, board temperature.
export function jointLine(j) {
  const mode = (MODES[j.mode] || j.mode) + (j.fault ? ' ' + j.fault : '');
  return `${mode} · ${j.voltage.toFixed(1)} V · ${j.temperature}°`;
}
export const ABSENT = '未安装';
// The controllers' own settings, by their names in the controller (app/tuning.py, SETTINGS).
export const SETTINGS = {
  'servo.pid_position.kp': '刚度 kp，N·m/圈', 'servo.pid_position.ki': '积分项 ki',
  'servo.pid_position.kd': '阻尼 kd', 'servo.pid_position.ilimit': '积分项限幅，N·m',
  'servo.max_current_A': '电流限值，A', 'servopos.position_min': '行程限位，起，圈',
  'servopos.position_max': '行程限位，止，圈', 'servo.position_derate': '超出行程限位后的力矩衰减，圈',
  'servo.timeout_mode': '命令丢失时：12 停住，10 保持，0 释放',
};
export const SETTING_STATES = { same: '控制器中的值与 arm.json 相同', differs: '控制器中的值不同',
  unset: 'arm.json 中未设置该值' };
export const setting = (v) => (v === null ? '未设置' : String(+v.toPrecision(6)));
const fixed = (v, digits) => v.toFixed(digits);
export const REACH = '控制器允许的范围，关节角度';
const end = (v) => (v === null ? '无限位' : fixed(v, 1) + '°');
export const reach = (r) => (r.from === null && r.to === null ? '没有限位' : `从 ${end(r.from)} 到 ${end(r.to)}`)
  + (r.inside ? '' : ` · 页面上为 ${r.min}…${r.max}°`);
export const PACE = { velocity: '速度，度/秒', accel: '加速度，度/秒²' };
export const paceTime = (t) => fixed(t, 2) + ' 秒';
export const paceLine = (p) => (p.time - 2 * p.ramp > 0.0005
  ? `加速 ${fixed(p.ramp, 2)} 秒 · 以 ${fixed(p.peak, 0)} °/s 匀速 ${fixed(p.time - 2 * p.ramp, 2)} 秒 · 减速 ${fixed(p.ramp, 2)} 秒`
  : `加速 ${fixed(p.ramp, 2)} 秒到 ${fixed(p.peak, 0)} °/s 后立即减速：该轴达不到设定速度`);
export const volts = (v) => v.toFixed(1) + ' V';
export const torque = (t) => t.toFixed(2) + ' N·m';
export function cycleLine(st, hello) {
  if (!st) return '—';
  return `最长间隔 ${st.cycle_ms} ms，控制器等待命令 ${hello.watchdog_ms} ms`;
}
export const linkLine = (live, sim) => (!live ? '与控制进程的连接中断'
  : sim ? '仿真器：没有控制器和 pi3hat，数值为模拟值' : 'pi3hat，CAN-FD 总线');
export const JOINTS = ['肩部，MAD 1005', '肘部，MAD 1005', '云台旋转，8308', '升降，8308'];
export const STEPS = { move: '移动到点', shot: '拍摄检测区', wait: '暂停', park: '降下升降' };

export function subtitle(live, limp, sim) {
  if (!live) return 'Zone Inspect 工作站的机械臂。';
  if (!limp) return '松开滑块，机械臂即开始运动。';
  return sim ? '电机已释放：滑块像操作员的手一样移动机械臂。高度由升降设定。'
    : '电机已释放：请用手引导机械臂，用 Z 滑块设定高度。';
}

export const mm = (v) => (Math.abs(v) < 0.5 ? 0 : Math.round(v)) + ' mm';
// Seconds before the end of a recording; never "-0.0".
export const seconds = (t) => (Math.abs(t) < 0.05 ? 0 : t).toFixed(1) + ' 秒';
export const degrees = (v) => v.toFixed(1) + '°';
// A joint's range beside its zero in joint set-up: "行程 −10…+135°".
const signed = (v) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v);
export const travel = (j) => `行程 ${signed(j.min)}…${signed(j.max)}°`;
// Where the lens is in the zero pose, to check the arm against the table.
export const zeroPose = ([x, y, z, yaw]) => `在此姿态下，镜头位于工作台 X ${Math.round(x)}、Y ${Math.round(y)} mm 上方，`
  + `高度 ${Math.round(z)} mm，画面旋转 ${Math.round(yaw)}°。`;
// The working screen's monitor: the live table's columns and the lines of the event log (events.js).
export const LIVE = ['轴', '角度', '目标', '误差', '力矩', '模式', '代码', 'V', '°C', '丢失'];
const num = (v, digits) => (v === null ? '—' : fixed(v, digits));
export const liveCells = (name, r) => [name, num(r.angle, 2), num(r.target, 2), num(r.error, 2), num(r.torque, 2),
  MODES[r.mode] || r.mode, r.fault || '', fixed(r.voltage, 1), r.temperature, r.lost || ''];
export const liveLine = (st) => `X ${num(st.pose[0], 1)}  Y ${num(st.pose[1], 1)}  Z ${num(st.pose[2], 1)} mm  `
  + `画面 ${num(st.pose[3], 1)}°  ·  周期间隔最长 ${st.cycle_ms} ms  ·  轮询 ${st.asked} 次`;
const EVENTS = {
  note: (e) => note(e.note),
  fault: (e) => '故障：' + refusal(e.error),
  step: (e) => `程序“${e.name}”：第 ${e.step + 1} 步`,
  mode: (e) => `${e.joint}：${MODES[e.mode] || e.mode}` + (e.fault ? `，代码 ${fault(e.fault)}` : ''),
  lost: (e) => `${e.joint}：应答丢失，共 ${e.lost}/${e.asked}`,
  cycle: (e) => `命令周期：间隔 ${e.ms} ms`,
  sent: (e) => '→ ' + e.text,
  refused: (e) => '✗ ' + refusal(e.error),
  up: () => '与控制进程的连接已建立',
  down: () => '与控制进程的连接已丢失',
};
export const event = (e) => EVENTS[e.kind](e);
// The command cycle in the top bar: its longest gap, and answers lost by all controllers together.
export const cycleShort = (st) => `周期最长 ${st.cycle_ms} ms · 丢失 ${st.joints.reduce((n, j) => n + Math.max(0, st.asked - j.heard), 0)}`;
// The Work tab, in large: the step and the board (events.js, nowView).
export const nowStep = (s) => (!s ? '程序未运行' : s.active ? `第 ${s.n} 步，共 ${s.of} 步` : `最后一步：第 ${s.n} 步，共 ${s.of} 步`);
export const nowAct = (s) => (STEPS[s.type] || s.type) + (s.type === 'move' ? ` · ${s.label || `${round(s.x)}, ${round(s.y)}, ${round(s.z)}`}`
  : s.type === 'shot' ? ` · ${s.zone}` : s.type === 'wait' ? ` · ${s.s} 秒` : '');
export const nowBoard = (b) => (b.serial || '电路板：正在读取编号') + (b.verdict ? ' — ' + (VERDICTS[b.verdict] || b.verdict) : '');
export const nowZones = (b) => `已检查检测区：${b.checked}` + (b.bad ? ` · 异常：${b.bad}` : '');
// What the modules say themselves.
export const conn = (live, sim) => (!live ? '无连接' : sim ? '仿真器' : '机器人');
export const answers = (r, asked) => `${r.heard}/${asked}` + (r.lost ? `，丢失 ${r.lost}` : '');
export const CAMERA_FAKE = '模拟：不需要手机';
export const phone = (online) => (online ? '手机在线' : '手机未连接');
export const REPLAY = { play: '在模型上回放记录', none: '暂无记录。', banner: '回放' };
export const axisLabel = (name, unit) => `${name}，${unit === 'mm' ? 'mm' : '度'}`;
export const commanded = (target) => (target === null ? '电机关闭' : '给定 ' + degrees(target));
export const PROGRAMS = { none: '暂无程序', remove: '删除', sure: '确定？',
  create: '请创建程序：其名称必须与 Zone Inspect 中的配方名称一致。',
  empty: '没有步骤。对准镜头后按“+ 当前点”。' };
export const programOption = (name, steps) => `${name}  ·  ${steps} 步`;
export const changed = (when) => `修改于 ${when}`;
export const SETUP = { saved: '已写入 arm.json。', here: '此处为 0°',
  unsaved: '在重启前有效：进程使用示例设置运行，未写入文件。' };
export const zeroTitle = (n) => `J${n} 轴现在位于零点`;
export const flipTitle = (n) => `J${n} 轴计数方向相反：反向`;
export const VIEWS = ['前', '后', '右', '左', '上', '下'];
export const STEP = { mark: '标记', markTitle: '把该检测区设为定位标记：镜头必须位于该拍摄步骤之前的点；记录检测区在画面中的位置。再按一次取消标记', try: '试拍', tryTitle: '拍摄一帧并与配方的该检测区比对：不写入电路板记录', label: '点的标签', labelHint: '标签', zone: '检测区', pause: '暂停，秒', seconds: '，秒', here: '取当前',
  hereTitle: '把镜头当前位置写入该步骤', run: '只执行这一步', up: '上移', down: '下移',
  remove: '删除步骤', select: '选择步骤' };
export const CONF = { setting: '参数', apply: '写入', take: '取回', columns: 'arm.json · 控制器',
  applyTitle: '把 arm.json 中的值写入控制器并保存在其中。该轴电机必须关闭',
  takeTitle: '把控制器中当前的值作为 arm.json 的值' };
export const wantLabel = (joint, name) => `${joint}：${name}，arm.json`;
// A frame looked at and a zone tried while a program is taught (look.js).
export const LOOK = { frame: '画面', zone: '画面中的检测区', reference: '基准图', close: '关闭',
  now: '手机拍摄的画面：未做任何检测。' };
export const tryLine = (r) => `试拍检测区 ${r.zone}${r.label ? ' ' + r.label : ''}：${ZONES[r.status] || r.status}` + (r.verdict ? `（${r.verdict}）` : '') + '。未写入电路板记录。';
const aside = (v, plus, minus) => (Math.abs(v) < 0.005 ? null : `${v > 0 ? plus : minus} ${round(Math.abs(v) * 100)} %`);
export const fitLine = (f) => (!f ? '检测区在画面中的位置未知。' : !f.aligned ? '画面中未找到电路板。'
  : `检测区有 ${round(f.coverage * 100)} % 在画面内 · 检测区中心${[aside(f.offset[0], '偏右', '偏左'), aside(f.offset[1], '偏下', '偏上')].filter(Boolean).join('，') || '位于画面中心'}`
    + ` · 旋转 ${fixed(f.rotation_deg, 1)}°` + (f.view_deviation_deg == null ? '' : ` · 视角偏差 ${fixed(f.view_deviation_deg, 1)}°`));
// The program fitted to the board by its marks (app/register.py).
export const FIX = { reset: '重置', resetTitle: '清除定位：机械臂将按示教的点运动' };
export const fixLine = (fix, marks) => (fix ? `已定位 ${fix.when} · 标记 ${fix.marks} 个 · 偏移 ${fixed(fix.shift, 1)} mm · 旋转 ${fixed(fix.turn, 2)}°`
  : `标记 ${marks} 个 · 未定位：将在首次检测电路板前定位`);
