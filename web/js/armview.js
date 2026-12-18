// The arm in the scene, built from meshes.json: a solid arm that shows where the arm is, and a
// translucent ghost that shows where it is commanded. Both are the same tree of groups, posed by
// joint angles alone; no kinematics is computed here.
import { barsAngle } from './logic.js';

const rad = (d) => d * Math.PI / 180;

function bytes(b64) {
  const s = atob(b64), a = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i);
  return a.buffer;
}

const kindOf = (r) => (r.printed ? 'print' : /bolt|brg|bearing|stop|magnet/.test(r.name) ? 'hardware' : 'bought');

export function createArm(scene, data) {
  const T = scene.T, m = data[0].meta, records = data.slice(1);
  const geometries = records.map((r) => {
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.BufferAttribute(new Float32Array(bytes(r.v)), 3));
    g.setIndex(new T.BufferAttribute(new Uint32Array(bytes(r.i)), 1));
    g.computeVertexNormals();
    return g;
  });
  const edgeMaterial = scene.theme(new T.LineBasicMaterial({ transparent: true, opacity: 0.4 }), '--ink');
  // The links turn in one plane, so the ghost's faces lie exactly in the solid arm's faces where
  // the two overlap. Without the depth offset those faces fight for every pixel and flicker.
  const ghostMaterial = scene.theme(new T.MeshBasicMaterial({
    transparent: true, opacity: 0.22, depthWrite: false,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8 }), '--accent');

  // One tree: base, link 1, link 2, the lift module on the head-turn axis, its two bars and the head.
  function build(ghost) {
    const g = {};
    ['all', 'base', 'g1', 'g2', 'g3', 'mod', 'drive', 'follow', 'head'].forEach((k) => { g[k] = new T.Group(); });
    g.all.add(g.base, g.g1);
    g.g1.add(g.g2); g.g2.add(g.g3); g.g3.add(g.mod); g.mod.add(g.drive, g.follow, g.head);
    g.g2.position.set(m.L1, 0, 0);
    g.g3.position.set(m.L2, 0, 0);
    g.mod.position.set(0, 0, m.Z_POST);
    g.drive.position.set(0, 0, m.ZA);
    g.follow.position.set(0, 0, m.ZA + m.SP);
    g.items = [];
    records.forEach((r, k) => {
      const moving = r.group !== 'base';
      if (ghost && !(moving && (r.printed || r.name === 'j4_phone'))) return;     // the ghost: moving printed parts and the phone
      const holder = new T.Group();
      if (ghost) {
        const mesh = new T.Mesh(geometries[k], ghostMaterial);
        mesh.renderOrder = 5;
        holder.add(mesh);
      } else {
        holder.add(new T.Mesh(geometries[k], new T.MeshStandardMaterial({
          color: r.color, roughness: 0.6, metalness: r.printed ? 0.05 : 0.3 })));
        if (r.printed) holder.add(new T.LineSegments(new T.EdgesGeometry(geometries[k], 30), edgeMaterial));
      }
      if (r.group === 'drive') holder.position.set(0, 0, -m.ZA);                 // bar meshes are given in the module's frame
      if (r.group === 'follow') holder.position.set(0, 0, -(m.ZA + m.SP));
      (r.group === 'g3' ? g.mod : g[r.group]).add(holder);
      g.items.push({ holder, kind: kindOf(r) });
    });
    scene.root.add(g.all);
    return g;
  }

  let zero = [0, 0, 0];                                // what each joint's zero is from the straight arm
  let lift = 0;                                        // the bars' angle: fixed, the lens does not go up or down

  function pose(g, q) {
    g.g1.rotation.z = rad(q[0] + zero[0]);
    g.g2.rotation.z = rad(q[1] + zero[1]);
    g.g3.rotation.z = rad(q[2] + zero[2]);
    g.drive.rotation.y = -lift;
    g.follow.rotation.y = -lift;
    g.head.position.set(m.LP * (Math.cos(lift) - 1), 0, m.LP * Math.sin(lift));  // the head stays level on the bars
  }

  const solid = build(false), ghost = build(true);
  ghost.all.visible = false;

  return {
    pose: (q) => pose(solid, q),
    // The zero pose from the settings (geometry.zero_pose), told once the process has answered.
    zero: (angles) => { zero = angles || zero; },
    // The height the lens is fixed at: the model's bars are drawn at the angle that puts it there.
    height: (mm) => { lift = barsAngle(m, mm); },
    // Joint angles for the ghost, or null to hide it.
    ghost: (q) => { ghost.all.visible = !!q; if (q) pose(ghost, q); },
    show: (bought, hardware) => solid.items.forEach((it) => {
      it.holder.visible = it.kind === 'print' || (it.kind === 'bought' ? bought : hardware);
    }),
  };
}
