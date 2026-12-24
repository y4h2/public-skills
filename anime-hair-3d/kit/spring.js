// 弹簧骨骼（three.js）。每帧先更新角色动画，再 hair.update(dt)。和 GLB 里的 Hair_Idle 二选一，不要同时播。
//   const hair = createHairSpring(gltf.scene, {
//     groups: {Pony: {stiffness: 900}, Temple: {maxAngle: 18}},   // 按骨链名开头匹配
//     colliders: [['head', [0, 1.5, 0], .1], ['body', [0, 1.25, 0], .11]],
//   });
// HairRoot 要先挂到角色头骨上。body 避让球固定在世界里，角色会走动时要自己更新 hair.colliders[i].p。
import * as T from 'three';

export const GROUPS = {
  Pony: {stiffness: 700, tipStiffness: 1, drag: 40, maxAngle: 24, radius: .03},
  // faceGuard：在头的坐标里，不许比静止位置更靠近脸（米）。只用避让球时，快速转头会扎进脸。
  Temple: {stiffness: 520, tipStiffness: .8, drag: 32, maxAngle: 22, radius: .004, faceGuard: .0008},
  // 短发下摆：硬、幅度小，只许往外飘
  Bob: {stiffness: 1300, tipStiffness: .8, drag: 46, maxAngle: 7, radius: .004, faceGuard: .001, guardAxis: 'radial'},
  // 短发翘起来的发尖
  Tuft: {stiffness: 1300, tipStiffness: .8, drag: 46, maxAngle: 8, radius: .003, faceGuard: .001, guardAxis: 'radial'},
  // 披肩长发：几条链各算各的，太软会甩裂成几片
  Long: {stiffness: 800, tipStiffness: .8, drag: 42, maxAngle: 14, radius: .012},
};
const V = () => new T.Vector3(), Q = () => new T.Quaternion(), H = 1 / 120;

// 将蒙皮顶点按主影响骨和空间格聚成小球，保留偏心、宽边和伸出末骨的发尖。
function skinBounds(scene) {
  const bins = new Map(), p = V();
  scene.traverse(mesh => {
    if (!mesh.isSkinnedMesh) return;
    const {skinIndex: J, skinWeight: W, position: P} = mesh.geometry.attributes;
    for (let i = 0; i < P.count; i++) {
      let k = 0;
      for (let j = 1; j < 4; j++) if (W.getComponent(i,j) > W.getComponent(i,k)) k = j;
      const bone = mesh.skeleton.bones[J.getComponent(i,k)];
      if (!bone?.parent?.isBone) continue;
      p.fromBufferAttribute(P, i).applyMatrix4(mesh.matrixWorld);
      if (!bins.has(bone)) bins.set(bone, new Map());
      const cells = bins.get(bone), key = p.toArray().map(x => Math.floor(x / .024)).join();
      if (!cells.has(key)) cells.set(key, new T.Box3());
      cells.get(key).expandByPoint(p);
    }
  });
  return bins;
}

function makeChain(root, first, o, colliders, bins, sheet) {
  const bones = []; for (let b = first; b; b = b.children.find(c => c.isBone)) bones.push(b);
  const n = bones.length - 1, rest = bones.map(b => b.quaternion.clone()), off = bones.map(b => b.position.clone()), start = bones.map(b => b.getWorldPosition(V()));
  const cur = start.map(p => p.clone()), prev = start.map(p => p.clone()), inv = root.matrixWorld.clone().invert();
  const home = start.map(p => p.clone().applyMatrix4(inv)), side = o.guardAxis === 'radial' ? V().set(home.at(-1).x, 0, home.at(-1).z).normalize() : V().set(Math.sign(home[0].x) || 1, 0, 0);
  const rot = start.map(() => Q()), raw = start.map(() => V()), centers = colliders.map(() => V());
  const last = colliders.map(c => c.p.clone()), absolute = V(), swing = Q();
  const segments = bones.slice(0, n).map((bone, i) => {
    const cells = [...(bins.get(bone)?.values() || [])].map(box => {
      const p = box.getCenter(V()), r = box.getSize(V()).length() * .5 + .004;
      return {offset: p.clone().sub(start[i]), p: V(), limit: colliders.map(c => Math.min(c.r + r, p.distanceTo(c.start)))};
    });
    const edge = V().subVectors(start[i+1], start[i]), length = edge.length();
    const limit = colliders.map(c => {
      const t = T.MathUtils.clamp(V().subVectors(c.start, start[i]).dot(edge) / (length*length || 1), 0, 1);
      return Math.min(c.r + o.radius, start[i].clone().addScaledVector(edge, t).distanceTo(c.start));
    });
    const reach = cells.reduce((m, cell) => Math.max(m, cell.offset.length() + .027), length + o.radius);
    return {cells, limit, reach};
  });
  const axis = V(), point = V(), normal = V(), lever = V(), edge = V(), delta = V(), correction = Q();
  // 定长和限角后再求接触。绕上游关节转动整个下游，既能让开骨段中部，也不会拉长骨头。
  function resolve() {
    for (let pass = 0; pass < 8; pass++) {
      let worst = .00001, pivot = 0, angle = 0;
      for (let i = 0; i < n; i++) {
        const {cells, limit, reach} = segments[i], a = cur[i];
        edge.subVectors(cur[i+1], a);
        const len2 = edge.lengthSq() || 1;
        let ready = false;
        for (let j = 0; j < centers.length; j++) {
          const c = colliders[j], center = centers[j];
          if (a.distanceToSquared(center) > (reach + c.r) ** 2) continue;
          const t = T.MathUtils.clamp(delta.subVectors(center, a).dot(edge) / len2, 0, 1);
          contact(point.copy(a).addScaledVector(edge, t), center, limit[j], i);
          if (c.head) continue;
          if (!ready) {
            for (const cell of cells) cell.p.copy(cell.offset).applyQuaternion(rot[i]).add(a);
            ready = true;
          }
          for (const cell of cells) contact(cell.p, center, cell.limit[j], i);
        }
      }
      if (!angle) break;
      correction.setFromAxisAngle(axis, angle);
      for (let k = pivot; k < n; k++) {
        rot[k].premultiply(correction);
        cur[k+1].sub(cur[pivot]).applyQuaternion(correction).add(cur[pivot]);
      }
      function contact(p, center, radius, i) {
        const d2 = p.distanceToSquared(center);
        if (radius <= worst || d2 >= (radius - worst) ** 2) return;
        const d = Math.sqrt(d2);
        normal.subVectors(p, center).normalize();
        const base = sheet ? 0 : Math.max(0, i - 3);
        delta.crossVectors(lever.subVectors(p, cur[base]), normal);
        const arm = delta.length();
        if (arm < 1e-7) return;
        worst = radius - d; pivot = base; axis.copy(delta).divideScalar(arm);
        // 长排骨链共用根部以上的运动趋势。短力臂不能放大浅接触，
        // 每轮只消掉部分深度，给下一轮重新选择接触面的机会。
        angle = sheet ? Math.min(.006, .36 * worst * arm / (arm * arm + .07 ** 2)) : Math.min(.12, worst / arm);
      }
    }
  }
  const q = Q(), par = Q(), tmp = V(), iq = Q(), p0 = V(), q0 = Q(), p1 = V(), q1 = Q(); let acc = 0;
  const maxStep = o.maxAngle * Math.PI / 180 / Math.sqrt(n) * 1.3;

  // 用身体球相对头部的位移判断绑定姿态是否可用，同时保留近期运动的惯性。
  const bindPos = root.getWorldPosition(V()), relative = V();
  // 密排骨链先让自由质点跟随各自的绑定位置，再把切向滞后转换成摆角。
  // 这样沿链方向的压缩不会经逐段定长、限角放大成梢部横向速度。
  const free = sheet && start.map(p => p.clone()), velocity = sheet && start.map(V);
  const prior = Q(), follow = Q(), target = V();
  function stepSheet(rp, rootDelta) {
    follow.copy(rootDelta).multiply(prior.invert());
    prior.copy(rootDelta);
    let arc = 0;
    for (let i = 1; i <= n; i++) {
      const k = (i - 1) / Math.max(1, n - 1);
      target.subVectors(start[i], bindPos).applyQuaternion(rootDelta).add(rp);
      velocity[i].multiplyScalar(Math.exp(-o.drag * H)).addScaledVector(
        delta.subVectors(target, free[i]), o.stiffness * T.MathUtils.lerp(1, o.tipStiffness, k) * H * H);
      free[i].add(velocity[i]);
      edge.subVectors(start[i], start[i-1]);
      const len = edge.length();
      arc += len;
      absolute.copy(edge).applyQuaternion(rootDelta).normalize();
      delta.subVectors(free[i], target);
      delta.addScaledVector(absolute, -delta.dot(absolute)).multiplyScalar(1.6 / Math.max(.16, arc));
      delta.clampLength(0, Math.tan(Math.min(1.4, o.maxAngle * Math.PI / 180)));
      q.setFromUnitVectors(absolute, delta.add(absolute).normalize()).multiply(rootDelta);
      rot[i-1].premultiply(follow).slerp(q, 1 - Math.exp(-12 * H));
      cur[i].copy(cur[i-1]).add(edge.applyQuaternion(rot[i-1]));
    }
    resolve();
  }
  let motion = 0;
  function step(f) {
    const rp = p0.clone().lerp(p1, f), rq = q0.clone().slerp(q1, f); par.copy(rq); cur[0].copy(off[0]).applyQuaternion(rq).add(rp);
    const rootDelta = rq.clone().multiply(iq.copy(bindRoot).invert());
    for (let j = 0; j < colliders.length; j++) {
      const c = colliders[j];
      if (c.head) centers[j].copy(c.p).applyQuaternion(rq).add(rp);
      else centers[j].lerpVectors(last[j], c.p, f);
    }
    if (sheet) return stepSheet(rp, rootDelta);
    let excursion = 0;
    for (let j = 0; j < colliders.length; j++) {
      const c = colliders[j];
      if (c.head) continue;
      relative.subVectors(c.start, bindPos).applyQuaternion(rootDelta).add(rp);
      excursion = Math.max(excursion, relative.distanceToSquared(centers[j]));
    }
    const travel = p1.distanceTo(p0) + .15 * q0.angleTo(q1);
    motion = Math.max(Math.sqrt(excursion), travel, motion * Math.exp(-2.5 * H));
    const guard = i => {
      if (o.faceGuard === undefined) return; const l = tmp.copy(cur[i]).sub(rp).applyQuaternion(iq.copy(rq).invert()), d = (l.x - home[i].x) * side.x + (l.z - home[i].z) * side.z + o.faceGuard;
      if (d < 0) { l.addScaledVector(side, -d); cur[i].copy(l.applyQuaternion(rq).add(rp)); }
    };
    for (let i = 1; i <= n; i++) {
      const k = (i - 1) / Math.max(1, n - 1), len = off[i].length();
      absolute.subVectors(start[i], start[i-1]).applyQuaternion(rootDelta);
      const want = V().subVectors(start[i], start[i-1]).applyQuaternion(i === 1 ? rootDelta : rot[i-2]);
      const goal = cur[i-1].clone().add(o.faceGuard === undefined ? absolute : want);
      const vel = cur[i].clone().sub(prev[i]).multiplyScalar(Math.exp(-o.drag * H)); prev[i].copy(cur[i]);
      cur[i].add(vel).addScaledVector(goal.sub(cur[i]), Math.min(1, o.stiffness * T.MathUtils.lerp(1, o.tipStiffness, k) * H * H));
      guard(i);
      const dir = cur[i].clone().sub(cur[i - 1]).normalize(), w = want.normalize(); q.setFromUnitVectors(w, dir);
      const an = 2 * Math.acos(Math.min(1, Math.abs(q.w))); if (an > maxStep) { q.copy(Q().slerp(q.clone(), maxStep / an)); dir.copy(w).applyQuaternion(q); }
      cur[i].copy(cur[i - 1]).addScaledVector(dir, len);
      if (o.faceGuard !== undefined) { for (let r = 0; r < 3; r++) { guard(i); dir.subVectors(cur[i], cur[i - 1]).normalize(); cur[i].copy(cur[i - 1]).addScaledVector(dir, len); } q.setFromUnitVectors(w, dir); }
      rot[i-1].copy(i === 1 ? rootDelta : rot[i-2]).premultiply(q);
      raw[i].copy(cur[i]);
    }
    resolve();
    // 多个接触可能把链困在另一侧。只有身体和头都回到相对绑定姿态且运动衰减后，
    // 才逐渐回到已知可行的绑定旋转。按骨段重建位置，保留长度并同步消除残余速度。
    const recover = 1 - T.MathUtils.smoothstep(motion, 0, .002);
    if (recover > 0) for (let i = 0; i < n; i++) {
      rot[i].slerp(rootDelta, recover);
      edge.subVectors(start[i+1], start[i]).applyQuaternion(rot[i]);
      cur[i+1].copy(cur[i]).add(edge);
    }
    for (let i = 1; i <= n; i++) {
      // 接触位移不注入 Verlet 速度，消掉指向接触面的速度分量。
      delta.subVectors(cur[i], raw[i]);
      const d2 = delta.lengthSq();
      if (d2 > 1e-16) {
        const v = tmp.subVectors(raw[i], prev[i]).dot(delta);
        prev[i].addScaledVector(delta, 1 + Math.min(0, v / d2));
      }
      if (recover > 0) prev[i].lerp(cur[i], recover);
    }
  }
  const readRoot = (p, r) => { root.getWorldPosition(p); root.getWorldQuaternion(r); };
  readRoot(p0, q0);
  const bindRoot = q0.clone(), bindWorld = bones.map(b => b.getWorldQuaternion(Q()));
  return {name: first.name.replace(/_01$/, ''), bones, options: o,
    reset() {
      if (sheet) {
        prior.identity();
        rot.forEach(r => r.identity());
        velocity.forEach(v => v.set(0, 0, 0));
      }
      bones.forEach((b, i) => b.quaternion.copy(rest[i])); root.updateWorldMatrix(true, true); bones.forEach((b, i) => { b.getWorldPosition(cur[i]); prev[i].copy(cur[i]); if (sheet) free[i].copy(cur[i]); }); readRoot(p0, q0); last.forEach((p,j) => p.copy(colliders[j].p)); motion = 0; acc = 0; },
    update(dt) {
      root.updateWorldMatrix(true, false); readRoot(p1, q1); acc = Math.min(acc + dt, .1); const N = Math.floor(acc / H + 1e-6); if (!N) return; acc = Math.max(0, acc - N * H);
      for (let i = 1; i <= N; i++) step(i / N); p0.copy(p1); q0.copy(q1); par.copy(q1); last.forEach((p,j) => p.copy(colliders[j].p));
      for (let i = 0; i < n; i++) { // 把模拟结果写回骨骼
        const world = swing.copy(rot[i]).multiply(bindWorld[i]); bones[i].quaternion.copy(par).invert().multiply(world); par.copy(world);
      }
    }};
}

export function createHairSpring(scene, {groups = {}, colliders = []} = {}) {
  const root = scene.getObjectByName('HairRoot'); scene.updateWorldMatrix(true, true); const inv = root.matrixWorld.clone().invert();
  const cols = colliders.map(([who, p, r]) => { const s = V().fromArray(p); return {head: who === 'head', start: s, p: who === 'head' ? s.clone().applyMatrix4(inv) : s.clone(), r}; });
  const bins = skinBounds(scene);
  const roots = root.children.filter(b => b.isBone);
  const family = b => b.name.replace(/_01$/, '').replace(/_\d+$/, '');
  const chains = roots.map(b => {
    const key = Object.keys({...GROUPS, ...groups}).find(k => b.name.startsWith(k)) || 'Pony';
    const options = {...GROUPS.Pony, ...GROUPS[key], ...groups[key]};
    const sheet = options.faceGuard === undefined && roots.filter(a => family(a) === family(b)).length >= 4;
    return makeChain(root, b, options, cols, bins, sheet);
  });
  return {root, chains, colliders: cols, reset() { chains.forEach(c => c.reset()); }, update(dt) { chains.forEach(c => c.update(dt)); root.updateWorldMatrix(false, true); }};
}
