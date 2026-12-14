// The 3D view: renderer, camera with orbit and zoom, the view cube, the floor grid, colours.
// Everything in the CAD frame (X along the arm, Y sideways, Z up) hangs under `root`.
const T = window.THREE;
const HOME = { az: 0.6, el: 0.42, dist: 1700 };
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

const SMALL = 420;                                   // a stage lower than this many pixels is the small view

export function createScene(canvas, stage, cubeEl, faces) {
  const renderer = new T.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const scene = new T.Scene();
  const camera = new T.PerspectiveCamera(36, 1, 10, 20000);
  scene.add(new T.HemisphereLight(0xffffff, 0x80858a, 0.9));
  const sun = new T.DirectionalLight(0xffffff, 0.7);
  sun.position.set(500, 1200, 800);
  scene.add(sun);
  const root = new T.Group();
  root.rotation.x = -Math.PI / 2;                      // CAD Z is up on the screen
  scene.add(root);

  const view = { az: HOME.az, el: HOME.el, dist: HOME.dist, target: new T.Vector3(300, 110, 0) };
  const themed = [];                                   // [material or setter, css variable]
  const afterDraw = [];
  let grid = null;
  let pending = false;

  const css = (name) => new T.Color(getComputedStyle(document.documentElement).getPropertyValue(name).trim() || '#888');

  function applyTheme() {
    renderer.setClearColor(css('--bg'), 1);
    themed.forEach(([material, name]) => material.color.copy(css(name)));
    if (grid) { scene.remove(grid); grid.geometry.dispose(); grid.material.dispose(); }
    grid = new T.GridHelper(1600, 16, css('--grid-major'), css('--grid'));
    scene.add(grid);
  }

  function draw() {
    const c = Math.cos(view.el);
    camera.position.set(view.target.x + view.dist * c * Math.sin(view.az),
      view.target.y + view.dist * Math.sin(view.el), view.target.z + view.dist * c * Math.cos(view.az));
    camera.lookAt(view.target);
    renderer.render(scene, camera);
    cubeEl.style.transform = `rotateX(${-view.el}rad) rotateY(${-view.az}rad)`;
    afterDraw.forEach((fn) => fn());
  }

  // Ask for a redraw; several requests in one frame draw once.
  function redraw() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => { pending = false; draw(); });
  }

  function resize() {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.fov = h < SMALL ? 21 : 36;                  // a small view frames the arm closer
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    draw();
  }

  // A CAD point -> pixel position on the stage, or null when it is behind the camera.
  function project(x, y, z) {
    const v = new T.Vector3(x, z, -y).project(camera);
    if (v.z > 1) return null;
    return [(v.x + 1) / 2 * stage.clientWidth, (1 - v.y) / 2 * stage.clientHeight];
  }

  let timer = 0;
  function goView(az, el, dist) {
    const a0 = view.az, e0 = view.el, d0 = view.dist, t0 = Date.now();
    const da = Math.atan2(Math.sin(az - a0), Math.cos(az - a0));
    clearInterval(timer);
    timer = setInterval(() => {
      const f = Math.min(1, (Date.now() - t0) / 400), e = (1 - Math.cos(Math.PI * f)) / 2;
      view.az = a0 + da * e; view.el = e0 + (el - e0) * e; view.dist = d0 + (dist - d0) * e;
      draw();
      if (f >= 1) clearInterval(timer);
    }, 16);
  }

  const pointers = {};
  let pinch = 0;
  const count = () => Object.keys(pointers).length;
  const spread = () => { const k = Object.keys(pointers); return Math.hypot(pointers[k[0]].x - pointers[k[1]].x, pointers[k[0]].y - pointers[k[1]].y); };
  canvas.addEventListener('pointerdown', (ev) => {
    pointers[ev.pointerId] = { x: ev.clientX, y: ev.clientY };
    canvas.setPointerCapture(ev.pointerId);
    if (count() === 2) pinch = spread();
  });
  canvas.addEventListener('pointermove', (ev) => {
    const p = pointers[ev.pointerId];
    if (!p) return;
    const dx = ev.clientX - p.x, dy = ev.clientY - p.y;
    p.x = ev.clientX; p.y = ev.clientY;
    if (count() === 1) { view.az -= dx * 0.008; view.el = clamp(view.el + dy * 0.008, -1.56, 1.56); }
    else if (count() === 2) { const s = spread(); if (pinch > 0 && s > 0) view.dist = clamp(view.dist * pinch / s, 250, 4500); pinch = s; }
    draw();
  });
  const release = (ev) => { delete pointers[ev.pointerId]; pinch = 0; };
  canvas.addEventListener('pointerup', release);
  canvas.addEventListener('pointercancel', release);
  canvas.addEventListener('wheel', (ev) => {
    ev.preventDefault();
    view.dist = clamp(view.dist * Math.exp(ev.deltaY * 0.001), 250, 4500);
    draw();
  }, { passive: false });
  // The view cube's faces: [azimuth, elevation, how the face is put on the cube]; faces: their names.
  // front, back, right, left, top, bottom
  [[0, 0, ''], [180, 0, 'rotateY(180deg)'], [90, 0, 'rotateY(90deg)'],
    [-90, 0, 'rotateY(-90deg)'], [0, 89.4, 'rotateX(90deg)'], [0, -89.4, 'rotateX(-90deg)']]
    .forEach(([az, el, turn], face) => {
      const b = cubeEl.appendChild(document.createElement('button'));
      b.type = 'button';
      b.textContent = faces[face];
      b.style.transform = turn + ' translateZ(28px)';
      b.addEventListener('click', () => goView(az * Math.PI / 180, el * Math.PI / 180, view.dist));
    });

  new ResizeObserver(resize).observe(stage);
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { applyTheme(); draw(); });

  return {
    T, root, redraw, project,
    // A material that takes its colour from a CSS variable, now and whenever the theme changes.
    theme: (material, cssVariable) => { themed.push([material, cssVariable]); material.color.copy(css(cssVariable)); return material; },
    onDraw: (fn) => afterDraw.push(fn),
    home: () => goView(HOME.az, HOME.el, HOME.dist),
    start: () => { applyTheme(); resize(); },
  };
}
