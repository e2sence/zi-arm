// Chinese: what the process says in codes (docs/PROTOCOL.md) and what the controllers report, in
// words. tests/test_page.py checks that every code of the protocol has an entry in every language.

const round = (v) => Math.round(v);

const REFUSALS = {
  bad_command: (p) => `命令无效：字段“${p.field}”`,
  out_of_reach: (p) => `目标点超出可达范围：比最大伸展远 ${round(p.over)} mm`,
  too_close: () => '目标点离 J1 轴太近',
  height_out_of_range: (p) => `高度 ${round(p.z)} mm 超出升降行程`,
  joint_limit: (p) => `J${p.joint} 轴将转到 ${p.angle}°，其限位为 ${p.min}…${p.max}°`,
  head_in_link: () => '在该位置手机会碰到连杆 2：请抬高镜头',
  bad_step: (p) => `步骤无效：字段“${p.field}”`,
  no_program: (p) => `程序“${p.name}”不存在`,
  program_exists: (p) => `程序“${p.name}”已存在`,
  empty_program: (p) => `程序“${p.name}”没有步骤`,
  no_step: (p) => `没有第 ${p.step} 步`,
  no_recording: (p) => `记录“${p.name}”不存在`,
  busy: () => '机械臂正在运动：请先停止',
  sim_only: () => '只有在仿真器中才能从页面移动机械臂：请用手引导',
  motor_on: (p) => `${p.joint} 电机已使能：只有在电机关闭时才能向控制器写入参数和零点`,
  no_controller: (p) => `${p.joint} 轴没有控制器：尚未安装`,
  bad_answer: (p) => `控制器 ${p.joint} 的应答与查询不符（${p.said}）。参数未采用，请重新读取`,
  no_answer: (p) => `控制器无应答：${p.joints.join('、')}`,
  fault: (p) => `控制器 ${p.joint} 故障，代码 ${p.fault}`,
  watchdog: (p) => `控制器 ${p.joint} 因超时关闭`,
  move_timeout: (p) => `机械臂在 ${round(p.seconds)} 秒内未到位：有阻挡或力矩限值过低`,
  not_at_rest: () => '停止后机械臂未能静止',
  inspection_off: () => 'Zone Inspect 未连接：没有 inspect.json 文件',
  inspection_unreachable: () => 'Zone Inspect 无应答',
  inspection_refused: (p) => 'Zone Inspect：' + (INSPECT[p.reason] || p.text || p.reason),
  no_picture: () => '该图像已不再保存：请重新拍摄',
  no_marks: (p) => `程序“${p.name}”没有标记：请用“标记”按钮标记检测区`,
  not_at_point: (p) => `镜头不在第 ${p.step} 步的点位：请先把机械臂移到该拍摄步骤之前的点`,
  mark_not_found: (p) => `标记，检测区 ${p.zone}：画面中未找到该检测区`,
  mark_not_reached: (p) => `标记，检测区 ${p.zone}：未能对准，还差 ${p.off} mm`,
  fit_unsound: (p) => `未采用定位结果：偏移 ${p.shift} mm，旋转 ${p.turn}°，超出允许范围`,
  link_down: () => '与控制进程的连接中断',
};

// Zone Inspect's own reasons, where the operator can do something about them.
const INSPECT = {
  code_not_found: '无法读取电路板编码：请靠近、对焦清晰、减少反光',
  wrong_board: '这是另一种产品的电路板',
  recipe_not_found: '没有与程序同名的已发布配方',
  camera_offline: '手机不在线：请在手机上打开相机页面',
  camera_busy: '手机正在拍摄另一帧',
  camera_timeout: '手机未按时发送图像',
  no_board: '电路板尚未开始：程序中检测区之前没有序列号拍摄步骤',
  no_zones: '没有任何检测区被检查',
  zone_not_found: '配方中没有该编号的检测区',
  api_old: 'Zone Inspect 服务版本过旧：没有检测区试拍和图像',
  image_gone: 'Zone Inspect 已不再保存该图像',
};

const NOTES = {
  arrived: () => '已到位',
  lift_done: () => '升降已到位',
  parked: () => '升降已降下',
  stopped: () => '已停止',
  powered: () => '电机已使能',
  limp: () => '电机已释放，升降保持',
  tour_done: () => '巡视完成',
  program_done: (p) => `程序“${p.name}”已完成`,
  tour_point: (p) => `巡视：点 (${p.x}, ${p.y})`,
  shot: (p) => `拍摄：检测区 ${p.zone}（空运行，不检测）`,
  board_started: (p) => `电路板 ${p.serial}` + (p.previous ? `，此前检测结果：${p.previous}` : ''),
  zone_checked: (p) => `检测区 ${p.zone}：${ZONES[p.status] || p.status}`,
  board_done: (p) => `电路板 ${p.serial}：${VERDICTS[p.verdict] || p.verdict}`,
  mark_found: (p) => `标记，检测区 ${p.zone}：在距示教点 ${p.off} mm 处找到`,
  fitted: (p) => `程序“${p.name}”已按标记定位（${p.marks} 个）：偏移 ${p.shift} mm，旋转 ${p.turn}°`,
};

const STATUS = {
  no_link: () => '与控制进程的连接中断',
  other_version: () => '控制进程与本页面版本不一致：请重启进程并刷新页面',
  fault: (st) => '故障：' + refusal(st.fault),
  program: (st) => `程序“${st.run.name}”，第 ${st.run.step + 1} 步`,
  moving: () => '运动中',
  off: () => '电机已关闭',
  limp: () => '电机已释放，升降保持',
  partial: () => '部分电机已关闭',
  holding: () => '静止保持',
};

export const ZONES = { ok: '正常', warn: '注意', defect: '缺陷', not_matched: '图像不匹配' };
export const VERDICTS = { pass: '合格', fail: '不合格' };
// The controller's own codes (moteus register 0x00f). 32..52 are faults, 96 and up are limits in effect.
const FAULTS = {
  32: '校准故障', 33: '电机驱动器故障', 34: '过压', 35: '编码器故障',
  36: '电机未校准', 37: 'PWM 周期超限', 38: '电路板过热', 39: '在行程限位之外启动',
  40: '欠压', 41: '运行中修改了参数', 42: '无换相角', 43: '无输出位置',
  44: '驱动器未使能', 45: '命令过期', 46: '时序违规', 47: '无加速度前馈的 bemf',
  48: '行程限位无效', 49: '位置误差', 50: '速度误差', 51: '功率管过热',
  52: '电机过热',
  96: '受速度限制', 97: '受功率限制', 98: '受电压限制', 99: '受电流限制',
  100: '受电路板温度限制', 101: '受电机温度限制', 102: '受给定力矩限制',
  103: '到达行程限位', 104: '磁通制动', 105: '弱磁', 106: '受功率管温度限制',
};
export const fault = (code) => (code ? `${code} · ${FAULTS[code] || '未知代码'}` : '无');

export function refusal(error) {
  const make = REFUSALS[error.code];
  return make ? make(error.params || {}) : '拒绝：' + error.code;
}

// The line under the status: how the last motion ended, or what it is doing.
export function note(n) {
  if (!n) return '';
  if (n.kind === 'refused') return '拒绝：' + refusal(n);
  const make = NOTES[n.code];
  return make ? make(n.params || {}) : n.code;
}

export const status = (key, st) => STATUS[key](st);
