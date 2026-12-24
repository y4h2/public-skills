// 示例头：纯代码生成的替身，不是任何角色。换成自己的模型时，这个文件用不上。
import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
const only = g => { const q = new T.BufferGeometry(); q.setAttribute('position', g.attributes.position); q.setAttribute('normal', g.attributes.normal); q.setIndex(g.index); return q; };
const {smoothstep: ss} = T.MathUtils;
export function makeHead() {
  const g = new T.SphereGeometry(1, 96, 72), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { let x = p.getX(i), y = p.getY(i), z = p.getZ(i); const low = ss(-y, .1, 1), front = ss(z, -.2, .9);
    x *= .076 * (1 - .42 * low * (.4 + .6 * front)); z = z * .092 * (1 - .20 * low * (z < 0 ? 1.6 : .35)) + .006; y *= y > 0 ? .104 : .112; p.setXYZ(i, x, y + 1.5, z); }
  g.computeVertexNormals();
  const ears = [-1, 1].map(s => { const e = new T.SphereGeometry(1, 20, 16); e.scale(.008, .026, .015); e.translate(s * .076, 1.478, -.004); return only(e); });
  return mergeGeometries([only(g), ...ears]);
}
export function makeBody() {
  const pts = [[.001, 1.43], [.030, 1.43], [.031, 1.36], [.040, 1.335], [.085, 1.315], [.125, 1.285], [.135, 1.22], [.125, 1.10], [.001, 1.10]].map(q => new T.Vector2(...q)).reverse();
  const g = new T.LatheGeometry(pts, 64); g.scale(1.15, 1, .62); g.translate(0, 0, -.008); g.computeVertexNormals(); return only(g);
}
export function face() { // 只是为了看得出哪边是正面
  const grp = new T.Group(), dark = new T.MeshStandardMaterial({color: 0x5b3a2a, roughness: .5});
  for (const s of [-1, 1]) { const e = new T.Mesh(new T.SphereGeometry(1, 24, 16), dark); e.scale.set(.0095, .0135, .004); e.position.set(s * .031, 1.488, .0885); e.rotation.y = s * .32; grp.add(e); }
  return grp;
}
