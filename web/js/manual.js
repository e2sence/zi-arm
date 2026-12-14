// The "Manual" tab: the lens over the table (X, Y, Z) and the raw joint angles.
// With the motors on, a slider previews while dragged and commands on release. With the motors
// released, the arm is led by hand: on the simulated arm the sliders are the hand.
import { $, el, numberInput } from './dom.js';
import { latestOnly } from './link.js';
import { isLimp, releaseOf, sliderPose, typed } from './logic.js';
import { texts } from './texts.js';

export function createManual(app) {
  const S = app.S;
  const cart = ['cx', 'cy', 'cz'].map($), cartOut = ['cx-out', 'cy-out', 'cz-out'].map($);
  const rows = [], numbers = [];
  let generation = 0;                                  // previews asked before the last release are ignored
  const limp = () => !!S.st && isLimp(S.st.target);

  // A number field beside a slider: a typed value acts as dragging the slider there and releasing it.
  function numberFor(slider, label) {
    const field = numberInput('', label, () => {
      const v = typed(field.value, slider.min, slider.max);
      if (v === null || slider.disabled) return;
      slider.value = v;
      slider.dispatchEvent(new Event('input'));
      slider.dispatchEvent(new Event('change'));
    });
    numbers.push({ field, slider });
    return field;
  }

  const preview = latestOnly(
    (arg) => app.link.command({ op: 'plan', x: arg.x, y: arg.y, z: arg.z }).then((r) => ({ r, arg })),
    ({ r, arg }) => {
      if (arg.generation !== generation) return;
      S.refused = r.ok ? '' : texts.refusal(r.error);
      if (r.ok && arg.push) app.link.command({ op: 'push', q: [r.q[0], r.q[1], r.q[2], null] });
      else S.edit = r.ok ? r.q : null;
      app.render();
    });

  cart.forEach((slider, axis) => {
    slider.before(numberFor(slider, texts.axisLabel('XYZ'[axis], 'mm')));
    slider.addEventListener('input', () => {
      S.drag = { x: +cart[0].value, y: +cart[1].value, z: +cart[2].value };
      const byHand = limp();
      if (!byHand || (S.sim && axis < 2)) preview({ ...S.drag, generation, push: byHand });
      app.render();
    });
    slider.addEventListener('change', () => {
      const d = { x: +cart[0].value, y: +cart[1].value, z: +cart[2].value };
      generation += 1;                                 // previews of this drag still on their way are dropped
      const release = releaseOf(limp(), S.sim, axis, d);
      if (release.send) app.send(release.send);
      if (release.push) preview({ ...release.push, generation, push: true });
      S.drag = null; S.edit = null;
      app.render();
    });
  });

  texts.JOINTS.forEach((name, i) => {
    const row = el('div', 'joint');
    const label = el('label', 'nm', name); label.htmlFor = 'rng-' + i;
    const out = el('output'); out.htmlFor = 'rng-' + i;
    const slider = el('input'); slider.type = 'range'; slider.id = 'rng-' + i; slider.step = 1;
    const line = el('div', 'tgt'), commanded = el('span'), mode = el('span');
    line.append(commanded, mode);
    slider.addEventListener('input', () => {
      const st = S.st;
      if (!S.edit) S.edit = st.target.map((v, k) => (v === null ? st.q[k] : v));
      S.edit[i] = +slider.value;
      if (st.target[i] === null) {                     // this joint's motor is off: the slider is the hand
        if (S.sim) app.link.command({ op: 'push', q: S.edit.map((v, k) => (k === i ? v : null)) });
        S.edit = null;
      }
      app.render();
    });
    slider.addEventListener('change', () => {
      if (S.edit) app.send({ op: 'joints', q: S.edit.map((v, k) => (S.st.target[k] === null ? null : v)) });
      S.edit = null;
      app.render();
    });
    row.append(el('span', 'id', 'J' + (i + 1)), label, out, numberFor(slider, texts.axisLabel('J' + (i + 1), 'deg')), slider, line);
    $('joints').appendChild(row);
    rows.push({ slider, out, commanded, mode });
  });

  return {
    // Limits never change while the process runs: set once from /api/hello.
    limits(hello) {
      hello.joints.forEach((j, i) => { rows[i].slider.min = j.min; rows[i].slider.max = j.max; });
      cart[0].min = hello.field.x0; cart[0].max = hello.field.x0 + hello.field.size;
      cart[1].min = -hello.field.size / 2; cart[1].max = hello.field.size / 2;
      cart[2].min = Math.ceil(hello.z[0]); cart[2].max = Math.floor(hello.z[1]);
    },
    render() {
      const st = S.st, live = S.live && !!st, byHand = limp();
      const goal = sliderPose(S.drag, st);
      cart.forEach((slider, k) => {
        slider.disabled = !live || (byHand && !S.sim && k < 2);     // a real arm is led by hand, not from the page
        if (goal && !S.drag) slider.value = Math.round(goal[k]);
        cartOut[k].textContent = st ? texts.mm(st.pose[k]) : '';
      });
      rows.forEach((r, i) => {
        const off = live && st.target[i] === null;
        r.slider.disabled = !live || (off && !S.sim);
        if (!live) return;
        const shown = S.edit ? S.edit[i] : (off ? st.q[i] : st.target[i]);
        if (document.activeElement !== r.slider || !S.edit) r.slider.value = Math.round(shown);
        r.out.textContent = texts.degrees(st.q[i]);
        r.commanded.textContent = texts.commanded(off ? null : st.target[i]);
        r.mode.textContent = texts.jointLine(st.joints[i]);
      });
      numbers.forEach(({ field, slider }) => {
        field.disabled = slider.disabled; field.min = slider.min; field.max = slider.max;
        if (document.activeElement !== field) field.value = slider.disabled ? '' : slider.value;
      });
    },
  };
}
