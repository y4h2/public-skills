// 检查：露头皮、权重、动作里的 NaN / 归位 / 扎进头和身体
import * as T from 'three';
import {MeshBVH} from '../vendor/bvh.js';

/** 25 个视角数露出来的头皮像素。发际线以上 margin 米的头皮涂品红，其余头和头发挡住它 */
export function scalp(kit, hairScene, renderer, {size = 480, span = .42, margin = .006, ignore = () => false} = {}) {
  const s = new T.Scene(), g = kit.head.clone(), p = g.attributes.position, a = new Float32Array(p.count), v = new T.Vector3();
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const az = Math.atan2(v.x - kit.C.x, v.z - kit.C.z) * 180 / Math.PI; a[i] = v.y > kit.hairlineY(az) + margin && !ignore(v) ? 1 : 0; }
  g.setAttribute('sc', new T.BufferAttribute(a, 1));
  // 只算头皮朝外的一面：眼眶、嘴是洞的头，从正面能看穿到后脑内壁。先用体积正负判断三角面朝向
  let vol = 0; { const A = new T.Vector3(), B = new T.Vector3(), D = new T.Vector3(), ix = g.index; for (let i = 0; i < ix.count; i += 3) { A.fromBufferAttribute(p, ix.getX(i)).sub(kit.C); B.fromBufferAttribute(p, ix.getX(i + 1)).sub(kit.C); D.fromBufferAttribute(p, ix.getX(i + 2)).sub(kit.C); vol += A.dot(B.cross(D)); } }
  s.add(new T.Mesh(g, new T.ShaderMaterial({side: T.DoubleSide, vertexShader: 'attribute float sc;varying float k;void main(){k=sc;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: `varying float k;void main(){gl_FragColor=k>.99&&gl_FrontFacing==${vol > 0}?vec4(1.,0.,1.,1.):vec4(0.,0.,1.,1.);}`})));
  const green = new T.MeshBasicMaterial({color: 0x00ff00, side: T.DoubleSide}); hairScene.updateMatrixWorld(true);
  hairScene.traverse(o => { if (o.isMesh) { const m = new T.Mesh(o.geometry, green); m.matrixAutoUpdate = false; if (!o.isSkinnedMesh) m.matrix.copy(o.matrixWorld); s.add(m); } });
  const rt = new T.WebGLRenderTarget(size, size), c = new T.OrthographicCamera(-span / 2, span / 2, span / 2, -span / 2, .01, 5), b = new Uint8Array(size * size * 4), bad = []; let total = 0;
  const views = [...Array.from({length: 12}, (_, i) => [i * 30, 0]), ...Array.from({length: 8}, (_, i) => [i * 45, 40]), ...[120, 150, 180, 210, 240].map(x => [x, -20])];
  renderer.setScissorTest(false);
  for (const [az, el] of views) {
    c.position.copy(kit.C).addScaledVector(kit.dir(az, el), 2); c.lookAt(kit.C); renderer.setRenderTarget(rt); renderer.setClearColor(0); renderer.clear(); renderer.render(s, c); renderer.readRenderTargetPixels(rt, 0, 0, size, size, b);
    let n = 0; for (let i = 0; i < b.length; i += 4) if (b[i] > 200 && b[i + 2] > 200) n++; total += n; if (n) bad.push({az, el, px: n, at: where(b, size, span)});
  }
  renderer.setRenderTarget(null); return {views: views.length, px: total, bad};
}

/**
 * 分层检查。发型给每束写 L.layer（层名）和可选的 L.id，再给 layers：几组从里到外的层名，如 [['under', 'skull', 'bangs'], ['core', 'ribbon']]，每组第一层是垫层。
 * 每束一个编号颜色，20 个视角。exposed：垫层露出的像素占全部头发的百分比；pierced：上层被同组更低的层挡住的百分比，只算正对镜头的束、每束中间六成（两头本来就要收进别的束底下）；hidden：哪个角度都看不见的束
 */
export function layers(kit, solids, renderer, groups, {size = 512, span = .62, look = kit.C} = {}) {
  const rank = new Map(); groups.forEach((g, j) => g.forEach((n, i) => rank.set(n, [j, i]))); const L = kit.locks, of = L.map(l => rank.get(l.layer)); if (of.some(x => !x)) throw Error('有发束没写 layer，或层名不在 layers 里');
  const mid = L.map(l => { const c = new T.Vector3(); for (const p of l.line) c.add(p); return c.divideScalar(l.line.length); }), out = L.map((l, i) => { let q = kit.C; const ch = l.chain && kit.chains[Math.floor(l.chain[0] / 2)]; if (ch && of[i][0]) { let m = 1e9; for (const p of ch.axis) { const d = p.distanceToSquared(mid[i]); if (d < m) { m = d; q = p; } } } return mid[i].clone().sub(q).normalize(); });
  const mesh = pick => { const pos = [], col = [], idx = []; L.forEach((l, i) => { if (!pick(i)) return; const b = pos.length / 3; for (const x of l.pos) pos.push(x); for (let k = 0; k < l.pos.length / 3; k++) col.push(((i + 1) & 255) / 255, ((i + 1) >> 8) / 255, Math.abs(Math.floor(k / l.row) / (l.pos.length / 3 / l.row - 1) - .5) > .3 ? 1 : 0); for (const x of l.idx) idx.push(b + x); });
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('c', new T.Float32BufferAttribute(col, 3)); g.setIndex(idx); return new T.Mesh(g, mat); };
  const mat = new T.ShaderMaterial({side: T.DoubleSide, vertexShader: 'attribute vec3 c;varying vec3 k;void main(){k=c;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'varying vec3 k;void main(){gl_FragColor=vec4(k,1.);}'}), black = new T.MeshBasicMaterial({color: 0, side: T.DoubleSide});
  const s = new T.Scene(); for (const g of solids) s.add(new T.Mesh(g, black)); const full = mesh(() => true), subs = []; s.add(full); groups.forEach((g, j) => g.forEach((n, i) => { if (i) { const m = mesh(k => of[k][0] === j && of[k][1] >= i); m.userData = [j, i, n]; m.visible = false; s.add(m); subs.push(m); } }));
  const rt = new T.WebGLRenderTarget(size, size), c = new T.OrthographicCamera(-span / 2, span / 2, span / 2, -span / 2, .01, 5), shot = () => { const b = new Uint8Array(size * size * 4); renderer.setRenderTarget(rt); renderer.setClearColor(0); renderer.clear(); renderer.render(s, c); renderer.readRenderTargetPixels(rt, 0, 0, size, size, b); return b; }, id = (b, i) => b[i] + b[i + 1] * 256 - 1;
  const seen = L.map(() => 0), pierced = {}; let all = 0, under = 0; const worst = {az: 0, el: 0, pct: 0}; renderer.setScissorTest(false);
  for (const [az, el] of [...Array.from({length: 12}, (_, i) => [i * 30, 0]), ...Array.from({length: 8}, (_, i) => [i * 45, 35])]) {
    const v = kit.dir(az, el); c.position.copy(look).addScaledVector(v, 2); c.lookAt(look); full.visible = true; const f = shot(); let a = 0, u = 0;
    for (let i = 0; i < f.length; i += 4) { const k = id(f, i); if (k >= 0) { seen[k]++; a++; if (!of[k][1]) u++; } } all += a; under += u; if (u / a > worst.pct) Object.assign(worst, {az, el, pct: u / a});
    full.visible = false; for (const m of subs) { m.visible = true; const b = shot(), [j, i, n] = m.userData, q = pierced[n] ??= {px: 0, bad: 0}; m.visible = false;
      for (let t = 0; t < b.length; t += 4) { const k = id(b, t); if (k < 0 || b[t + 2] > 127 || of[k][1] !== i || out[k].dot(v) < .75) continue; q.px++; const w = id(f, t); if (w >= 0 && of[w][0] === j && of[w][1] < i) q.bad++; } }
  }
  renderer.setRenderTarget(null); const pct = x => +(x * 100).toFixed(1);
  return {exposedPct: pct(under / all), worst: {...worst, pct: pct(worst.pct)}, piercedPct: Object.fromEntries(Object.entries(pierced).map(([n, q]) => [n, pct(q.bad / Math.max(1, q.px))])), hidden: L.flatMap((l, i) => seen[i] < 12 ? [l.id || l.layer] : [])};
}

/** 露出来的那片在画面里的中心（相对头心，厘米：右、上），方便找是哪儿 */
function where(b, size, span) { let x = 0, y = 0, n = 0; for (let i = 0; i < b.length; i += 4) if (b[i] > 200 && b[i + 2] > 200) { const k = i / 4; x += k % size; y += Math.floor(k / size); n++; } return [x / n, y / n].map(v => +((v / size - .5) * span * 100).toFixed(1)); }

/** 开口网格的边：最近点落在开口边上时，判不出里外，不算穿插 */
function openEdges(g) {
  const p = g.attributes.position, id = new Map(), key = i => { const k = [p.getX(i), p.getY(i), p.getZ(i)].map(v => Math.round(v * 1e5)).join(); if (!id.has(k)) id.set(k, id.size); return id.get(k); }, n = new Map(), ix = g.index, e = [];
  for (let i = 0; i < ix.count; i += 3) for (let k = 0; k < 3; k++) { const a = key(ix.getX(i + k)), b = key(ix.getX(i + (k + 1) % 3)), q = a < b ? a + '_' + b : b + '_' + a; e.push(q); n.set(q, (n.get(q) || 0) + 1); }
  return Uint8Array.from(e, q => n.get(q) === 1 ? 1 : 0);
}

export function weights(mesh) {
  const W = mesh.geometry.attributes.skinWeight; let worst = 0; for (let i = 0; i < W.count; i++) worst = Math.max(worst, Math.abs(1 - W.getX(i) - W.getY(i) - W.getZ(i) - W.getW(i))); return {joints: mesh.skeleton.bones.length, worstSumError: +worst.toFixed(5)};
}

/**
 * sim: {set(动作名), run(秒), stop()}；solids: {head: Mesh, body: Mesh}；prefix：查哪些骨链上的顶点，多组用竖线隔开，如 'Temple|Pony'
 * 深度是「比静止时多扎进去多少毫米」。controlMm：把头发锁死、只跟头走时的深度，用来分清是弹簧还是动作本身造成的
 */
export function motion(sim, mesh, spring, solids, {prefix = 'Temple', moves = ['turn', 'nod', 'run'], seconds = 20} = {}) {
  const J = mesh.geometry.attributes.skinIndex, W = mesh.geometry.attributes.skinWeight, names = mesh.skeleton.bones.map(b => b.name), pick = [], who = new RegExp('^(' + prefix + ')');
  for (let i = 0; i < J.count; i += 3) { let t = 0; for (let k = 0; k < 4; k++) if (who.test(names[J.getComponent(i, k)])) t += W.getComponent(i, k); if (t > .02) pick.push(i); }
  const S = Object.entries(solids).map(([name, m]) => { const g = new T.BufferGeometry(); g.setAttribute('position', m.geometry.attributes.position.clone()); g.setIndex(m.geometry.index.clone()); const bvh = new MeshBVH(g); return {name, m, g, bvh, open: openEdges(g)}; }); // BVH 会重排三角面，先建它再找开口边
  // 最近点落在耳朵这类薄片或尖棱上时，单看法线会判错里外，再用五条射线投票
  const ray = new T.Ray(), votes = [[.1, 1, .05], [1, .2, .05], [-1, .2, .05], [.1, .3, 1], [.1, .3, -1]].map(d => new T.Vector3(...d).normalize()), inside = (bvh, p) => { let k = 0; ray.origin.copy(p); for (const d of votes) { ray.direction.copy(d); k += bvh.raycast(ray, T.DoubleSide).length & 1; } return k >= 3; };
  const a = new T.Vector3(), l = new T.Vector3(), e = [0, 1, 2].map(() => new T.Vector3()), n = new T.Vector3(), hit = {};
  const depth = () => { mesh.skeleton.update(); return Object.fromEntries(S.map(({name, m, g, bvh, open}) => { const inv = m.matrixWorld.clone().invert(), sc = m.getWorldScale(new T.Vector3()).x;
    return [name, pick.map(i => { mesh.getVertexPosition(i, a).applyMatrix4(mesh.matrixWorld); l.copy(a).applyMatrix4(inv); bvh.closestPointToPoint(l, hit); if (hit.distance * sc > .15) return 0;
      for (let k = 0; k < 3; k++) e[k].fromBufferAttribute(g.attributes.position, g.index.getX(hit.faceIndex * 3 + k)); for (let k = 0; k < 3; k++) if (open[hit.faceIndex * 3 + k] && new T.Line3(e[k], e[(k + 1) % 3]).closestPointToPoint(hit.point, true, n).distanceTo(hit.point) < 2e-4) return 0;
      n.subVectors(e[1], e[0]).cross(e[2].clone().sub(e[0])); return a.copy(l).sub(hit.point).dot(n) < 0 && (hit.distance * sc < .001 || inside(bvh, l)) ? hit.distance * sc * 1000 : 0; })]; })); };
  const ends = spring.chains.map(c => c.bones.at(-1)), local = () => ends.map(b => spring.root.worldToLocal(b.getWorldPosition(new T.Vector3())));
  sim.set(moves[0]); const rest = depth(), out = {vertices: pick.length, restMm: Object.fromEntries(Object.entries(rest).map(([k, v]) => [k, +v.reduce((a, b) => Math.max(a, b), 0).toFixed(1)]))};
  const pass = move => { const worst = {}; sim.set(move); const p0 = local(), far = ends.map(() => 0), deep = {}; let nan = 0;
    for (let f = 0; f < seconds * 5; f++) { for (let k = 0; k < 4; k++) { sim.run(.05); local().forEach((p, i) => { const d = p.distanceTo(p0[i]); if (!isFinite(d)) nan++; far[i] = Math.max(far[i], d); }); } const d = depth(); for (const k in d) d[k].forEach((v, i) => { const x = v - rest[k][i]; if (x > (deep[k] || 0)) { deep[k] = x; mesh.getVertexPosition(pick[i], a); worst[k] = {at: a.toArray().map(q => +q.toFixed(3)), now: +v.toFixed(1), rest: +rest[k][i].toFixed(1), t: f * .2}; } else deep[k] ??= 0; }); }
    sim.stop(); sim.run(5); return {nan, worst, tipMoveCm: Object.fromEntries(spring.chains.map((c, i) => [c.name, +(far[i] * 100).toFixed(1)])), deeperMm: Object.fromEntries(Object.entries(deep).map(([k, v]) => [k, +v.toFixed(1)])), settleMm: +Math.max(...local().map((p, i) => p.distanceTo(p0[i]) * 1000)).toFixed(2)}; };
  for (const m of moves) out[m] = pass(m);
  sim.freeze(true); for (const m of moves) out[m].controlMm = pass(m).deeperMm; sim.freeze(false); return out;
}
