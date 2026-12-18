// What is drawn over the arm: the working field, the camera's view cone with its frame on the
// table, and the X, Y, Z dimension lines with their labels. All from the lens pose the process
// reports and the one height the lens is at; nothing is computed from joint angles here.
import { texts } from './texts.js';

// The phone's field of view, degrees, long and short side. Approximate: docs/DEBT.md, item 8.
const FOV_LONG = 69, FOV_SHORT = 42;
const LABEL_Z = 2.6;                                   // dimension lines sit just above the table

export function createOverlay(scene, field, labels, z) {
  const T = scene.T;
  const half = (deg) => Math.tan(deg * Math.PI / 360);
  const tanLong = half(FOV_LONG), tanShort = half(FOV_SHORT);

  const board = new T.Mesh(new T.BoxGeometry(field.size, field.size, 0.6),
    scene.theme(new T.MeshStandardMaterial({ roughness: 0.8, transparent: true, opacity: 0.35 }), '--board'));
  board.position.set(field.x0 + field.size / 2, 0, -0.3);
  scene.root.add(board);

  function lines(cssVariable) {
    const geometry = new T.BufferGeometry();
    geometry.setAttribute('position', new T.BufferAttribute(new Float32Array(48), 3));
    const object = new T.LineSegments(geometry, scene.theme(new T.LineBasicMaterial({}), cssVariable));
    object.frustumCulled = false;
    scene.root.add(object);
    return geometry.attributes.position;
  }
  const cone = lines('--accent'), dims = lines('--ink');
  let anchors = null;

  function fill(attribute, segments) {
    let n = 0;
    segments.forEach(([a, b]) => { attribute.array.set(a, n); attribute.array.set(b, n + 3); n += 6; });
    attribute.needsUpdate = true;
  }

  scene.onDraw(() => labels.forEach((label, k) => {
    const at = anchors && scene.project(...anchors[k]);
    label.style.display = at ? '' : 'none';
    if (at) { label.style.left = at[0] + 'px'; label.style.top = at[1] + 'px'; }
  }));

  return {
    // pose: [x, y, yaw] of the lens. Returns the frame's size on the table, mm.
    update(pose) {
      const [x, y, yaw] = pose, psi = yaw * Math.PI / 180;
      const ahead = [Math.cos(psi), Math.sin(psi)], left = [-Math.sin(psi), Math.cos(psi)];
      const corners = [[1, 1], [1, -1], [-1, -1], [-1, 1]].map(([a, b]) => [
        x + z * (a * tanShort * ahead[0] + b * tanLong * left[0]),
        y + z * (a * tanShort * ahead[1] + b * tanLong * left[1]), 0.6]);
      const lens = [x, y, z];
      fill(cone, corners.flatMap((c, i) => [[lens, c], [c, corners[(i + 1) % 4]]]));
      const h = LABEL_Z;
      fill(dims, [
        [[0, 0, h], [x, 0, h]], [[x, 0, h], [x, y, h]],
        [[-12, 0, h], [12, 0, h]], [[0, -12, h], [0, 12, h]],
        [[x - 12, y, h], [x + 12, y, h]], [[x, y - 12, h], [x, y + 12, h]],
        [[x, y, h], [x, y, z]], [[x - 8, y, z], [x + 8, y, z]]]);
      anchors = [[x / 2, 0, h], [x, y / 2, h], [x, y, z / 2]];
      ['X ', 'Y ', 'Z '].forEach((axis, k) => { labels[k].textContent = axis + texts.mm([x, y, z][k]); });
      return [2 * z * tanLong, 2 * z * tanShort];
    },
  };
}
