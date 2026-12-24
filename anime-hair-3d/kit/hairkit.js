// 动漫头发工具包：描点曲线 -> 封闭锥形束 -> 骨链 -> 带骨骼的 GLB
// 单位：米。Y 向上，Z 朝角色正前方，X 正方向是角色自己的左手边。
import * as T from 'three';
import {MeshBVH} from '../vendor/bvh.js';

const V = (x, y, z) => new T.Vector3(x, y, z);
const {lerp, clamp} = T.MathUtils;
const smooth = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
const RAD = Math.PI / 180;

/** 原画像素 -> 米。front/side: {px0, py0, x0|z0, y0, scale}，scale = 米/像素。描点写 [正面横, 纵, 侧面横]。 */
export function calibrate({front, side}) {
  return ([fx, y, sx]) => V(
    front.x0 + (fx - front.px0) * front.scale,
    front.y0 - (y - front.py0) * front.scale,
    side.z0 + (sx - side.px0) * side.scale,
  );
}

/** 四视图标定。每个视角给「某个像素对应某个米」：F 正面、R 角色右侧（脸朝右）、L 角色左侧（脸朝左）、B 背面。
 * k：这个视角的横向再乘多少，原画的头比模型的头浅或窄时用 */
export function makeViews(scale, {F, R, L, B}) {
  const V2 = (o, sx) => (px, py) => [o.m + sx * (px - o.px) * scale * (o.k || 1), o.y - (py - o.py) * scale], out = {};
  if (F) out.F = {at: V2(F, 1), axis: 'z+'}; if (B) out.B = {at: V2(B, -1), axis: 'z-'}; if (R) out.R = {at: V2(R, 1), axis: 'x-'}; if (L) out.L = {at: V2(L, -1), axis: 'x+'}; return out;
}

/**
 * head、body：世界坐标下的 BufferGeometry（带 index）。
 * center：头颅中心；hairline：[[方位角(度,0=正前,180=正后), 高度(米)], ...]
 * tieDir：发圈在头上的方向（不扎发就不写）；tieLift：发圈离头皮多高；crownLift：头顶蓬度；ears：把耳朵从头皮半径里抹掉
 * silhouette：头发离头皮很远的发型（波波头、蓬松短发）用。从原画量的外轮廓，从上到下 [[高度, 右边x(负), 左边x(正), 后z, 前z], ...]
 */
export function createKit({head, body, center, hairline, tieDir = null, tieLift = .012, crownLift = .012, ears = true, silhouette = null, roundness = 2.2}) {
  const C = V(...center), headB = new MeshBVH(head), bodyB = new MeshBVH(body);
  const NA = 144, NE = 72, rad = new Float32Array(NA * (NE + 1)), ray = new T.Ray();
  /** 方位角、仰角（度）-> 方向 */
  const dir = (az, el) => V(Math.sin(az * RAD) * Math.cos(el * RAD), Math.sin(el * RAD), Math.cos(az * RAD) * Math.cos(el * RAD));

  for (let j = 0; j <= NE; j++) for (let i = 0; i < NA; i++) {
    ray.origin.copy(C); ray.direction.copy(dir(i / NA * 360 - 180, (j / NE - .5) * 179.6));
    const h = headB.raycast(ray, T.DoubleSide);
    rad[j * NA + i] = h.length ? Math.max(...h.map(q => q.distance)) : .1;
  }
  if (ears) for (const s of [-1, 1]) for (let j = 0; j <= NE; j++) {
    const e = (j / NE - .5) * Math.PI; if (e > .12 || e < -.95) continue;
    const col = d => Math.round((d + 180) / 360 * NA), i0 = col(s * 70), i1 = col(s * 122), n = Math.abs(i1 - i0);
    for (let k = 1; k < n; k++) {
      const i = i0 + Math.sign(i1 - i0) * k, q = lerp(rad[j * NA + i0], rad[j * NA + i1], k / n);
      if (rad[j * NA + i] > q + .007) rad[j * NA + i] = q + .004;
    }
  }
  const sample = (tab, d) => {
    const a = (Math.atan2(d.x, d.z) + Math.PI) / (2 * Math.PI) * NA, e = (Math.asin(clamp(d.y, -1, 1)) / (Math.PI * .998) + .5) * NE;
    const i = Math.floor(a), j = clamp(Math.floor(e), 0, NE - 1), u = a - i, v = clamp(e - j, 0, 1), g = (x, y) => tab[y * NA + ((x % NA) + NA) % NA];
    return lerp(lerp(g(i, j), g(i + 1, j), u), lerp(g(i, j + 1), g(i + 1, j + 1), u), v);
  };
  const skullR = d => sample(rad, d);
  const onSkull = (d, o = 0) => C.clone().addScaledVector(d, skullR(d) + o);
  const hairlineY = az => {
    const x = Math.abs(az);
    for (let i = 1; i < hairline.length; i++) if (x <= hairline[i][0]) {
      const [a, b] = hairline[i - 1], [c, d] = hairline[i]; return lerp(b, d, smooth(0, 1, (x - a) / (c - a)));
    }
    return hairline.at(-1)[1];
  };
  /** 某个方位、某个高度对应的头皮方向。要解方程，不能从头心径向投影。 */
  const dirAt = (az, y) => {
    let lo = -75, hi = 86;
    for (let k = 0; k < 30; k++) { const m = (lo + hi) / 2; onSkull(dir(az, m)).y < y ? lo = m : hi = m; }
    return dir(az, (lo + hi) / 2);
  };

  const tieD = tieDir && V(...tieDir).normalize(), tieR = tieD ? skullR(tieD) + tieLift : 0, tie = tieD && C.clone().addScaledVector(tieD, tieR);
  // 轮廓外壳：每个高度是一个四角圆润的椭圆，换算成以头心为原点的半径表
  let hull = null;
  if (silhouette) {
    const rows = [...silhouette].sort((a, b) => b[0] - a[0]), at = y => {
      if (y >= rows[0][0] || y <= rows.at(-1)[0]) return null;
      let i = 1; while (rows[i][0] > y) i++; const a = rows[i - 1], b = rows[i], u = (a[0] - y) / (a[0] - b[0]); return a.map((v, k) => lerp(v, b[k], u));
    };
    const inside = p => { const w = at(p.y); if (!w) return false; const hx = Math.abs((p.x < C.x ? w[1] : w[2]) - C.x), hz = Math.abs((p.z < C.z ? w[3] : w[4]) - C.z); return (Math.abs(p.x - C.x) / Math.max(hx, 1e-4)) ** roundness + (Math.abs(p.z - C.z) / Math.max(hz, 1e-4)) ** roundness < 1; };
    hull = new Float32Array(NA * (NE + 1));
    for (let j = 0; j <= NE; j++) for (let i = 0; i < NA; i++) { const d = dir(i / NA * 360 - 180, (j / NE - .5) * 179.6); let lo = 0, hi = .4; for (let k = 0; k < 22; k++) { const m = (lo + hi) / 2; inside(C.clone().addScaledVector(d, m)) ? lo = m : hi = m; } hull[j * NA + i] = lo; }
  }
  /** 头发外壳：头皮 + 蓬度，发际线处收平，发圈处并拢。头顶所有大绺都贴着它，按 lift 分层就不会互相穿。 */
  const shellR = (d, o = 0) => {
    if (hull) return Math.max(sample(hull, d) + o, skullR(d) + .002);
    const az = Math.atan2(d.x, d.z) / RAD, r0 = skullR(d), y = C.y + d.y * r0;
    const up = smooth(-.004, .05, y - hairlineY(az)), k = tieD ? smooth(.965, .997, d.dot(tieD)) : 0;
    return lerp(r0 + .0012 + crownLift * (.45 + .55 * smooth(.2, .8, d.y)) * up, tieR - .002, k) + o;
  };
  /** hug：0 = 在外壳上，1 = 贴回头皮（发缝、发际线、鬓角处用） */
  const hugR = (d, hug = 0, o = 0) => hug ? lerp(shellR(d, o), skullR(d) + .0045 + o * .3, hug) : shellR(d, o);
  const onShell = (d, o = 0) => C.clone().addScaledVector(d, shellR(d, o));

  /** 把点推到网格表面之外至少 m 米 */
  const pushOut = (p, m, which = 'body') => {
    const B = which === 'head' ? headB : bodyB, geo = which === 'head' ? head : body, t = {};
    B.closestPointToPoint(p, t);
    const ix = geo.index, pa = geo.attributes.position, f = t.faceIndex * 3, [a, b, c] = [0, 1, 2].map(k => V().fromBufferAttribute(pa, ix.getX(f + k)));
    const n = b.sub(a).cross(c.sub(a)).normalize(), d = p.clone().sub(t.point).dot(n) < 0 ? -t.distance : t.distance;
    if (d < m && t.distance < .09) p.addScaledVector(n, m - d);
    return p;
  };

  const locks = [], chains = [];

  /**
   * 照原画某个视角描的点 -> 外壳上的方向。视角写 D 时两个数是方位角、仰角，用来定发缝和发旋（从图上取点会落到头的另一侧）。
   * pts：[[视角, 像素x, 像素y, hug], ...]（hug 可省，0 在外壳上、1 贴头皮），一条线可以从正面接到侧面再接到背面
   * views：{F: {at(px,py) -> [米, 米], axis: 'z+'}, ...}，见 makeViews
   */
  function trace(pts, views) {
    return pts.map(([v, px, py, hug = 0]) => {
      if (v === 'D') { const d = dir(px, py); d.hug = hug; return d; }
      const {at, axis} = views[v], [u, y] = at(px, py), z = axis[0] === 'z', s = axis[1] === '+' ? 1 : -1, P = w => z ? V(u, y, C.z + s * w) : V(C.x + s * w, y, u);
      const out = w => { const p = P(w).sub(C), r = p.length(); return r > hugR(p.normalize(), hug); };
      // 从外往里走到第一次碰到外壳；擦边没碰到就取最靠近的一点
      let best = 0, gap = 1e9; for (let w = .3; w > 0; w -= .004) { if (!out(w)) { let a = w, b = w + .004; for (let k = 0; k < 12; k++) { const m = (a + b) / 2; out(m) ? b = m : a = m; } best = a; gap = -1; break; } const p = P(w).sub(C), g = p.length() - hugR(p.normalize(), hug); if (g < gap) { gap = g; best = w; } }
      const d = P(best).sub(C).normalize(); d.hug = hug; return d;
    });
  }

  /** 左右镜像一条描好的线 */
  const mirror = ds => ds.map(d => { const q = V(-d.x, d.y, d.z); q.hug = d.hug; return q; });

  /** 封闭锥形束。curve(t)->点；w/h(t) 半宽、半厚；out(p,t) 朝外方向；wrap(t) 有值时截面贴外壳 */
  function tube(curve, o) {
    const N = o.seg, M = o.sides, pos = [], nor = [], shade = [], uv = [], along = [], gleam = [], idx = [], line = []; let prev = null;
    for (let i = 0; i <= N; i++) {
      const t = i / N, p = curve(t), tan = curve(Math.min(1, t + .01)).sub(curve(Math.max(0, t - .01))).normalize();
      let n = o.out(p, t).clone(); n.addScaledVector(tan, -n.dot(tan)).normalize();
      if (prev) { if (n.dot(prev) < -.2) n.copy(prev); n.lerp(prev, .5).addScaledVector(tan, -n.dot(tan)).normalize(); }
      prev = n; line.push(p);
      const S = tan.clone().cross(n).normalize(), W = o.w(t), H = o.h(t);
      for (let j = 0; j <= M; j++) {
        const a = j / M * 2 * Math.PI, ca = Math.cos(a), sa = Math.sin(a), wob = 1 + .035 * Math.cos(a * 3 + 1 + t * 2);
        let q = p.clone().addScaledVector(S, ca * W * wob);
        if (o.wrap) { const d = q.sub(C).normalize(); q = C.clone().addScaledVector(d, (o.hug ? hugR(d, o.hug(t), o.wrap(t) + sa * H + (o.tilt || 0) * smooth(0, .3, t) * ca) : shellR(d, o.wrap(t) + sa * H + (o.tilt || 0) * smooth(0, .3, t) * ca))); } else q.addScaledVector(n, sa * H * wob);
        const m = S.clone().multiplyScalar(ca * H).addScaledVector(n, sa * W).normalize().lerp(n, o.round ? 0 : .35).normalize();
        pos.push(q.x, q.y, q.z); nor.push(m.x, m.y, m.z); uv.push(j / M * (o.streaks ?? 2) + (o.uvShift ?? 0), t * .9); along.push(o.along ? o.along(t) : 0); gleam.push(o.gleam ? smooth(.3, .7, Math.max(1e-6, o.gleam(t)) ** (1 / (.08 + 1.1 * Math.max(0, sa) ** 2))) : 0);
        // 背面压暗 + 固定一侧的连续暗面：分股靠它，不靠画黑缝
        shade.push(o.ao * lerp(.45, 1, smooth(-.25, .1, sa)) * lerp(1, o.shade, smooth(o.shadeAt, o.shadeAt + .12, o.flip ? -ca : ca)));
        if (i < N && j < M) { const b = i * (M + 1) + j, c = b + M + 1; idx.push(b, c, b + 1, b + 1, c, c + 1); }
      }
    }
    const L = {pos, nor, shade, uv, along, gleam, idx, row: M + 1, line, tint: o.tint, floor: o.floor, group: o.group, chain: null};
    locks.push(L); return L;
  }

  /** 贴头的大绺（头顶、侧面、后脑、刘海）。path：[[方位角, 仰角], ...]；toTie：末端并到发圈 */
  function shellLock({path, dirs, hug, clear, w, along, uvShift, streaks, lift = 0, h = .0034, toTie = false, tint = 0, shade = .2, flip = false, r0 = .15, tip = .03, tipStart = .45, tipPow = 1.15, leaf = false, tilt = 0, flick = 0, seg = 44, sides = 18, shadeAt = .52, round = 0, gleam, group = 'crown'}) {
    const ds = dirs ? dirs.map(d => d.clone()) : path.map(([a, e]) => dir(a, e)), W = typeof w === 'function' ? w : () => w;
    if (!hug && ds.some((_, i) => dirs?.[i].hug)) { const hs = dirs.map(d => d.hug || 0); hug = t => { const x = clamp(t, 0, 1) * (hs.length - 1), i = Math.min(hs.length - 2, Math.floor(x)); return hs[i] > hs[i + 1] ? lerp(hs[i + 1], hs[i], (1 - x + i) ** 2.6) : lerp(hs[i], hs[i + 1], x - i); }; }
    if (toTie && !tieD) throw Error('toTie 需要 tieDir');
    if (toTie) { ds.push(tieD.clone().add(ds.at(-1).clone().sub(tieD).multiplyScalar(.35)).normalize()); tip = Math.max(tip, .3); tipStart = Math.max(tipStart, .55); }
    const c = new T.CatmullRomCurve3(ds.map((d, i) => C.clone().addScaledVector(d, hugR(d, hug ? hug(i / (ds.length - 1)) : 0, lift))), false, 'centripetal');
    // leaf：叶片形收尾，宽度一路收到一个尖；默认的平滑收尾在梢部会拖出一段细针
    // clear：离身体至少多远。沿径向往外让，让多少先取邻近最大值再抹平，免得搭在肩上时一截一截地跳
    let give = () => 0;
    if (clear !== undefined) {
      const n = 44, q = {}, g = Array.from({length: n + 1}, (_, i) => { const p0 = c.getPoint(i / n), d = p0.clone().sub(C).normalize(); let e = 0; for (; e < .07; e += .003) { const p = p0.clone().addScaledVector(d, e); if (pushOut(p.clone(), clear + h).distanceTo(p) < 1e-5) break; } return e; });
      let m = g.map((_, i) => Math.max(...g.slice(Math.max(0, i - 3), i + 4))); for (let k = 0; k < 6; k++) m = m.map((v, i) => (m[Math.max(0, i - 1)] + v * 2 + m[Math.min(n, i + 1)]) / 4);
      give = t => { const x = clamp(t, 0, 1) * n, i = Math.min(n - 1, Math.floor(x)); return lerp(m[i], m[i + 1], x - i); };
    }
    const lock = tube(t => c.getPoint(clamp(t, 0, 1)), {seg, sides, tilt, hug, wrap: t => lerp(Math.min(-.0015, lift - .003), lift, smooth(0, .22, t)) + flick * smooth(.55, 1, t) + give(t), out: p => p.clone().sub(C).normalize(),
      along, uvShift, streaks,
      w: t => W(t) * lerp(r0, 1, smooth(0, .3, t)) * (leaf ? 1 - (1 - tip) * clamp((t - tipStart) / (1 - tipStart), 0, 1) ** tipPow : lerp(1, tip, Math.pow(smooth(tipStart, 1, t), tipPow))), h: t => h * lerp(.4, 1, smooth(0, .2, t)) * (toTie ? 1 : lerp(1, .15, smooth(.6, 1, t))),
      ao: 1, shade, shadeAt, round, gleam, flip, tint, floor: .62, group});
    if (clear !== undefined) {
      // wrap 会重新投到外壳上。以最终截面为准，整圈同移，保留用于绑定的原始导线。
      const {pos, row} = lock, p = V(), margin = clear + .009;
      const sign = Math.sign(lock.line.at(-1).z - C.z) || -1;
      const bounds = bodyB.getBoundingBox(new T.Box3()), outside = sign > 0 ? bounds.max.z + margin : bounds.min.z - margin;
      // 以头心下方的颈部为过渡区，肩部以下全量让位。身体包围盒可能包含高于肩部的部位。
      const weight = y => smooth(.1, .14, C.y - y);
      const shift = lock.line.map((_, i) => {
        let need = 0;
        for (let j = 0; j < row; j++) {
          p.fromArray(pos, 3 * (i * row + j));
          if (!weight(p.y) || p.y > bounds.max.y) continue;
          // 同圈移动会带动原本在体外的另一侧顶点，因此每个顶点都要对外层表面求界。
          ray.origin.set(p.x, p.y, outside); ray.direction.set(0, 0, -sign);
          const hit = bodyB.raycastFirst(ray, T.DoubleSide);
          if (hit) need = Math.max(need, sign * (hit.point.z - p.z) + margin);
        }
        return need;
      });
      // 平滑只向相邻截面扩散，不能削掉必需的净空。
      let m = shift;
      for (let k = 0; k < 8; k++) m = m.map((v, i) => Math.max(shift[i], ((m[i-1] ?? v) + 2*v + (m[i+1] ?? v)) / 4));
      m.forEach((d, i) => {
        for (let j = 0; j < row; j++) {
          const k = 3 * (i * row + j);
          pos[k+2] += sign * d * weight(pos[k+1]);
        }
      });
    }
    return lock;
  }

  /** 垂下来的束（马尾、鬓发）。pts：Vector3 数组；axis：这一束围着哪条中线（决定朝外方向） */
  function lock({pts, w, along, uvShift, streaks, k = .7, axis = null, avoid = null, tint = 0, shade = .2, shadeAt = .74, flip, r0 = .34, tipStart = .62, tipPow = 1.5, ao = 1, floor = .6, gleam, group = 'pony'}) {
    const wm = typeof w === 'function' ? Math.max(...Array.from({length: 21}, (_, i) => w(i / 20))) : w, wide = typeof w === 'function' ? w : t => w * prof(t);
    const c0 = new T.CatmullRomCurve3(pts, false, 'centripetal'), n = Math.max(24, Math.round(c0.getLength() / .008)), raw = c0.getSpacedPoints(n);
    if (avoid) {
      raw.forEach((p, i) => { if (i > n * .12) pushOut(p, .004 + wm * .5 * (1 - i / n), avoid); });
      for (let s = 0; s < 4; s++) for (let i = 1; i < n; i++) raw[i].lerp(raw[i - 1].clone().add(raw[i + 1]).multiplyScalar(.5), .4);
    }
    const c = new T.CatmullRomCurve3(raw, false, 'centripetal'), g = t => c.getPoint(clamp(t, 0, 1));
    const out = p => {
      if (!axis) return V(p.x - C.x, (p.y - C.y) * .5, p.z - C.z).normalize();
      let m = 1e9, q = axis[0]; for (const a of axis) { const d = a.distanceToSquared(p); if (d < m) { m = d; q = a; } }
      const d = p.clone().sub(q); return d.lengthSq() < 1e-7 ? V(0, .1, -1).normalize() : d.normalize();
    };
    if (flip === undefined) flip = g(.47).sub(g(.43)).normalize().cross(out(g(.45))).dot(V(.35, -.2, 1)) < 0;
    const prof = t => lerp(r0, 1, smooth(0, .24, t)) * lerp(1, .03, Math.pow(smooth(tipStart, 1, t), tipPow));
    return tube(g, {seg: Math.round(n * 1.6), sides: wm > .012 ? 24 : 10, out, flip, w: wide, h: t => wide(t) * k, along, gleam, uvShift, streaks, ao, shade, shadeAt, tint, floor, group});
  }

  /**
   * 一家子大绺：给几条相邻的引导线，中间插出 n 绺。宽度按相邻两绺的间距自动算，所以不会漏缝；
   * 奇偶绺一高一低、一明一暗，长短有随机。along(t, e)：沿长度的明暗，e 是每绺自己的随机数（-1 到 1），用来错开高光。guides：方向数组的数组（trace 的结果），要按顺序排，方向一致（根 -> 梢）
   */
  function family({guides, n, lift = 0, step = .0016, tint = 0, contrast = .5, overlap = 1.25, minW = .003, maxW = .022, jitter = .1, len: full = 1, vary = .45, drift = 0, seed = 1, along, ...rest}) {
    let s = seed * 7919 | 0; const R = () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
    // 相邻引导线不能互相穿过，否则会搭成格子。常见原因：同一处在侧面图和背面图各描了一条，前后顺序反了
    guides.slice(1).forEach((g, i) => { const p = guides[i], az = d => Math.atan2(d.x, d.z) / RAD, wrap = x => ((x + 540) % 360) - 180, s = k => wrap(az(g[Math.round(k * (g.length - 1))]) - az(p[Math.round(k * (p.length - 1))])); const a = s(.5), b = s(.8), c = s(1); if (Math.min(a, b, c) < -4 && Math.max(a, b, c) > 4) kit.warnings.push(`引导线 ${i + 1} 和 ${i + 2} 交叉：中段差 ${a.toFixed(0)} 度，梢部差 ${c.toFixed(0)} 度`); });
    const K = 16, G = guides.map(g => { // 每条引导线等距取样，hug 当第四个分量一起插值
      const pts = g.map(d => C.clone().addScaledVector(d, hugR(d, d.hug))), c = new T.CatmullRomCurve3(pts, false, 'centripetal');
      return Array.from({length: K + 1}, (_, k) => { const t = c.getUtoTmapping(k / K), x = t * (g.length - 1), i = Math.min(g.length - 2, Math.floor(x)), p = c.getPoint(t); const a = g[i].hug || 0, b = g[i + 1].hug || 0; p.hug = a > b ? lerp(b, a, (1 - x + i) ** 2.6) : lerp(a, b, x - i); return p; }); // 离开发缝后很快蓬起来
    });
    const row = u => { const x = clamp(u, 0, 1) * (G.length - 1); const i = Math.min(G.length - 2, Math.floor(x)); return Array.from({length: K + 1}, (_, k) => { const p = new T.CatmullRomCurve3(G.map(g => g[k]), false, 'centripetal').getPoint(x / (G.length - 1)); p.hug = lerp(G[i][k].hug, G[i + 1][k].hug, x - i); return p; }); };
    const at = [0]; for (let i = 1; i < n; i++) at.push(at[i - 1] + 1 + vary * (R() * 2 - 1)); // 粗细不一
    const L = at.map((a, i) => { const u = n > 1 ? a / at[n - 1] : .5; if (!drift) return row(u); const e = (R() * 2 - 1) * drift, rs = Array.from({length: 5}, (_, k) => row(u + e * (k / 4) ** 2)); // drift：往梢部慢慢斜出去，和下面一层交错
      return Array.from({length: K + 1}, (_, k) => { const x = k / K * 4, j = Math.min(3, Math.floor(x)), p = rs[j][k].clone().lerp(rs[j + 1][k], x - j); p.hug = lerp(rs[j][k].hug, rs[j + 1][k].hug, x - j); return p; }); }), made = [];
    L.forEach((pts, i) => {
      const a = L[Math.max(0, i - 1)], b = L[Math.min(n - 1, i + 1)], span = i && i < n - 1 ? 2 : 1, gap = pts.map((_, k) => clamp(a[k].distanceTo(b[k]) / span * .5 * overlap, minW, maxW));
      const len = full * (1 - jitter * R()), c = new T.CatmullRomCurve3(pts, false, 'centripetal'), dirs = Array.from({length: 13}, (_, k) => c.getPoint(k / 12 * len).sub(C).normalize()), odd = i % 2;
      const hug = pts.some(p => p.hug) ? t => { const x = t * len * K, k = Math.min(K - 1, Math.floor(x)); return lerp(pts[k].hug, pts[k + 1].hug, x - k); } : undefined;
      made.push(shellLock({dirs, hug, w: t => { const x = t * len * K, k = Math.min(K - 1, Math.floor(x)); return lerp(gap[k], gap[k + 1], x - k); }, lift: lift + (odd ? 0 : step) + R() * step * .4, tint: tint + (odd ? -contrast : contrast) * (.6 + .4 * R()), along: along && (e => t => along(t, e))(R() * 2 - 1), uvShift: R(), ...rest}));
    });
    return made;
  }

  /** 新骨链。axis：Vector3 数组（从根到梢，等距更好）；n：骨骼节数 */
  function chain(name, axis, n, idle = 'soft') { const c = new T.CatmullRomCurve3(axis, false, 'centripetal').getSpacedPoints(240); chains.push({name, axis: c, n, idle}); return chains.length - 1; }
  /** 一束挂到骨链上：每圈顶点用同一组权重，并且沿束只增不减，弯的时候不会压扁或串到别的弯上 */
  function bind(L, id) {
    const A = chains[id].axis; let k0 = 0;
    L.chain = L.line.map((p, i) => { let m = 1e9, b = k0; for (let k = k0; k <= Math.min(240, k0 + (i ? 22 : 240)); k++) { const d = A[k].distanceToSquared(p); if (d < m) { m = d; b = k; } } k0 = b; return 2 * id + b / 240; });
  }
  /** 单束自带骨链（鬓发）：发根 rootHold 比例压在别的头发下面，跟头走 */
  function ownChain(L, name, n = 4, rootHold = .18) {
    const c = new T.CatmullRomCurve3(L.line, false, 'centripetal').getSpacedPoints(100), from = Math.round(rootHold * 100), id = chain(name, c.slice(from), n);
    const d = [0]; for (let i = 1; i < L.line.length; i++) d.push(d[i - 1] + L.line[i].distanceTo(L.line[i - 1]));
    L.chain = d.map(x => 2 * id + clamp((x / d.at(-1) - rootHold) / (1 - rootHold), 0, 1));
  }

  /** 底帽：垫在大绺下面，防止露头皮 */
  function cap(lift = -.0024, U = 120, W = 22) {
    const pole = tieD || V(0, 1, -.15).normalize(), at = tieD ? onShell : (d, o) => onSkull(d, .0022 + o * .3); // 不扎发：贴着头皮收向头顶
    const pos = [], nor = [], idx = [];
    for (let i = 0; i <= U; i++) {
      const az = (i / U * 2 - 1) * 179.999, d0 = dirAt(az, hairlineY(az) - .002);
      for (let j = 0; j <= W; j++) {
        const t = j / W, an = d0.angleTo(pole), d = d0.clone().multiplyScalar(Math.sin((1 - t) * an)).addScaledVector(pole, Math.sin(t * an)).normalize();
        const p = at(d, lerp(-.0008, lift, smooth(0, .3, t))); pos.push(p.x, p.y, p.z); nor.push(d.x, d.y, d.z);
        if (i < U && j < W) { const a = i * (W + 1) + j, b = a + W + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); }
      }
    }
    return {pos, nor, idx};
  }
  /**
   * 上层压在下层上的投影：每个顶点朝光的方向打一小束线，被别的束挡住就压暗。所有束放完、assemble 之前调一次。
   * light：光从哪来（会和朝外方向混合）；reach：影子最长多少米；dark：最暗乘多少
   */
  function dropShadow({light = [0, 1, .25], reach = .022, dark = .3, spread = .34, rays = 15, blur = 5} = {}) {
    const n = locks.reduce((s, L) => s + L.pos.length / 3, 0), P = new Float32Array(n * 3), ix = []; let v = 0;
    for (const L of locks) { P.set(L.pos, v * 3); for (const i of L.idx) ix.push(i + v); v += L.pos.length / 3; }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(P, 3)); g.setIndex(ix);
    const B = new MeshBVH(g), l = V(...light).normalize(), p = V(), out = V(), a = V(), b = V();
    for (const L of locks) { const N = L.pos.length / 3, M = L.row, rows = N / M; let f = new Float32Array(N); for (let j = 0; j < N; j++) {
      p.fromArray(L.pos, j * 3); out.copy(p).sub(C).normalize(); ray.origin.copy(p).addScaledVector(out, .0012);
      a.crossVectors(out, l).normalize(); let hit = 0;
      for (let r = 0; r < rays; r++) { b.copy(l).addScaledVector(out, .75).normalize().addScaledVector(a, (r / (rays - 1) - .5) * 2 * spread).addScaledVector(out, (r % 3 - 1) * spread * .6).normalize(); ray.direction.copy(b); const q = B.raycastFirst(ray, T.DoubleSide); if (q && q.distance < reach) hit++; }
      f[j] = hit / rays;
    }
    // 沿束和绕束各抹五遍，再卡一道窄过渡：边缘干净，不出锯齿
    for (let k = 0; k < blur; k++) f = f.map((q, j) => { const i = Math.floor(j / M), c = j % M, at = (a, b) => f[clamp(a, 0, rows - 1) * M + (b + M - 1) % (M - 1)]; return (q * 2 + at(i - 1, c) + at(i + 1, c) + at(i, c - 1) + at(i, c + 1)) / 6; });
    f.forEach((q, j) => { L.shade[j] *= lerp(1, dark, smooth(.18, .72, q)); }); }
  }

  const kit = {dropShadow, C, tie, tieD, dir, dirAt, onSkull, onShell, hairlineY, pushOut, trace, mirror, shellLock, family, lock, chain, bind, ownChain, cap, locks, chains, head, body, warnings: []};
  return kit;
}

/** 按身体网格自动填避让球，给弹簧用。长发、低马尾要用它，手放几个球挡不住肩膀。返回 [['body',[x,y,z],r], ...] */
export function fitBalls(geo, {yMin, yMax, xMax = .24, step = .014, count = 60, minR = .022} = {}) {
  const g = new T.BufferGeometry(); g.setAttribute('position', geo.attributes.position.clone()); g.setIndex(geo.index.clone()); g.computeBoundingBox();
  const b = new MeshBVH(g), B = g.boundingBox, pts = [], thin = [], ray = new T.Ray(), hit = {}, dirs = [V(.05, 1, .03), V(1, .07, .04), V(-1, .05, .06)].map(d => d.normalize());
  for (let y = Math.max(B.min.y, yMin ?? -9); y <= Math.min(B.max.y, yMax ?? 9); y += step) for (let x = Math.max(B.min.x, -xMax); x <= Math.min(B.max.x, xMax); x += step) for (let z = B.min.z; z <= B.max.z; z += step) {
    const p = V(x, y, z); ray.origin.copy(p); let n = 0; for (const d of dirs) { ray.direction.copy(d); n += b.raycast(ray, T.DoubleSide).length & 1; } if (n < 2) continue;
    b.closestPointToPoint(p, hit); if (hit.distance > minR) pts.push({p, r: hit.distance});
    else if (hit.distance > minR * .5) thin.push({p, r: minR});
  }
  // 每次补上覆盖最差的表面区域，避免大球集中在胸腔，漏掉肩峰。
  const out = [], samples = new Map(), P = g.attributes.position;
  for (let i = 0; i < P.count; i++) {
    const p = V().fromBufferAttribute(P, i);
    if (Math.abs(p.x) > xMax || p.y < yMin || p.y > yMax) continue;
    samples.set(p.toArray().map(v => Math.round(v / (step * .5))).join(), {p, gap: Infinity});
  }
  let best = pts.reduce((a, q) => !a || q.r > a.r ? q : a, null);
  while (best && out.length < count) {
    const ball = best;
    out.push(['body', ball.p.toArray().map(v => +v.toFixed(4)), +(ball.r + step * .65).toFixed(4)]);
    let worst = 0; best = null;
    for (const s of samples.values()) {
      s.gap = Math.min(s.gap, s.p.distanceTo(ball.p) - ball.r);
      if (s.gap <= worst) continue;
      if (!s.nearest) {
        let score = Infinity;
        for (const q of pts) {
          const d = s.p.distanceTo(q.p) - q.r - .12 * q.r;
          if (d < score) { score = d; s.nearest = q; }
        }
        // 手臂等窄截面可能容不下完整的内切球，只有覆盖不到时才启用这些候选。
        if (score > step * .5) for (const q of thin) {
          const d = s.p.distanceTo(q.p) - q.r;
          if (d < score) { score = d; s.nearest = q; }
        }
        s.floor = s.p.distanceTo(s.nearest.p) - s.nearest.r;
      }
      const gain = s.gap - s.floor;
      if (gain > worst) { worst = gain; best = s.nearest; }
    }
  }
  return out;
}

// ---------- 上色：遮蔽 + 明暗两段写进顶点色，网页和 GLB 看到的是同一份 ----------
const SUN = V(.45, .8, .75).normalize();
function bakeOcclusion(geo, others, rays = 20, dist = .07) {
  const bvh = [geo, ...others].map(g => { const q = new T.BufferGeometry(); q.setAttribute('position', g.attributes.position.clone()); q.setIndex(g.index.clone()); return new MeshBVH(q); });
  const dirs = Array.from({length: rays}, (_, i) => { const y = 1 - 2 * (i + .5) / rays, a = i * 2.39996, r = Math.sqrt(1 - y * y); return V(r * Math.cos(a), y, r * Math.sin(a)); });
  const P = geo.attributes.position, N = geo.attributes.normal, out = new Float32Array(P.count), ray = new T.Ray(), p = V(), n = V();
  for (let i = 0; i < P.count; i++) {
    p.fromBufferAttribute(P, i); n.fromBufferAttribute(N, i); ray.origin.copy(p).addScaledVector(n, .003); let s = 0, w = 0;
    for (const d of dirs) { const c = d.dot(n); if (c < 0) continue; const k = c + .15 + Math.max(0, d.y) * .35; w += k; ray.direction.copy(d); let hit = 0; for (const b of bvh) { const h = b.raycastFirst(ray, T.DoubleSide); if (h && h.distance < dist) hit = Math.max(hit, 1 - h.distance / dist); } s += k * (1 - hit); }
    out[i] = w ? s / w : 1;
  }
  return out;
}
function geometryOf(parts) {
  const pos = [], nor = [], uv = [], shade = [], tint = [], floor = [], gleam = [], chain = [], idx = [];
  for (const L of parts) {
    const b = pos.length / 3, n = L.pos.length / 3; for (const x of L.pos) pos.push(x); for (const x of L.nor) nor.push(x); for (const i of L.idx) idx.push(b + i);
    for (let i = 0; i < n; i++) { shade.push(L.shade ? L.shade[i] : .85); tint.push((L.tint ?? -.1) + (L.along ? L.along[i] : 0)); uv.push(L.uv ? L.uv[i * 2] : 0, L.uv ? L.uv[i * 2 + 1] : 0); floor.push(L.floor ?? .45); gleam.push(L.gleam ? L.gleam[i] : 0); chain.push(L.chain ? L.chain[Math.floor(i / L.row)] : -1); }
  }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2)); g.setIndex(idx);
  return {g, shade, tint, floor, gleam, chain};
}
function paint({g, shade, tint, floor, gleam}, occ, colors) {
  const [dk, bs, lt] = [colors.dark, colors.base, colors.light].map(c => new T.Color(c)), gl = colors.gloss !== undefined && new T.Color(colors.gloss), n = new T.Vector3(), col = new Float32Array(shade.length * 3);
  for (let i = 0; i < shade.length; i++) {
    n.fromBufferAttribute(g.attributes.normal, i); const oc = smooth(.1, .8, Math.max(floor[i], occ[i])), k = (n.dot(SUN) * .5 + .5) * .3 - .03 + (oc * .34 + .32) * shade[i] + tint[i] * .09 + (colors.exposure || 0);
    const dk0 = dk.clone().lerp(bs, smooth(.22, .46, k)).lerp(lt, smooth(.62, .84, k) * (colors.lightMix ?? .5)); if (gl) dk0.lerp(gl, gleam[i] * smooth(.25, .6, shade[i] * oc)); dk0.toArray(col, i * 3);
  }
  g.setAttribute('color', new T.BufferAttribute(col, 3));
}

/** 发丝纹：竖向明暗条，乘在顶点色上。strength 0 = 不要 */
function strandTexture(strength, W = 256, H = 64) {
  let s = 11; const R = () => (s = s * 16807 % 2147483647) / 2147483647, col = new Float32Array(W).fill(0);
  for (let i = 0; i < 90; i++) { const c = R() * W, w = .6 + R() * R() * 9, a = (R() - .55) * .9; for (let x = -24; x <= 24; x++) col[((Math.round(c + x) % W) + W) % W] += a * Math.exp(-((x / w) ** 2)); }
  const d = new Uint8Array(W * H * 4); for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const v = 255 * clamp(1 - strength * clamp(.45 - col[x] * .5, 0, 1), 0, 1), k = (y * W + x) * 4; d[k] = d[k + 1] = d[k + 2] = v; d[k + 3] = 255; }
  const t = new T.DataTexture(d, W, H, T.RGBAFormat); t.colorSpace = T.SRGBColorSpace; t.wrapS = t.wrapT = T.RepeatWrapping; t.minFilter = T.LinearMipmapLinearFilter; t.magFilter = T.LinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.flipY = false; t.needsUpdate = true; return t;
}

// ---------- 骨骼 ----------
function buildRig(kit, pivot) {
  const root = new T.Bone(); root.name = 'HairRoot'; root.position.set(...pivot); const bones = [], chains = [];
  for (const {name, axis, n, idle} of kit.chains) {
    const base = bones.length + 1; let par = root, pw = root.position.clone();
    for (let i = 0; i <= n; i++) { const b = new T.Bone(), p = axis[Math.round(i / n * 240)]; b.name = `${name}_${i < n ? '0' + (i + 1) : 'End'}`; b.position.copy(p).sub(pw); par.add(b); bones.push(b); par = b; pw = p.clone(); }
    chains.push({name, n, idle, base, bones: bones.slice(base - 1)});
  }
  return {root, bones, chains};
}
function skin(g, chain, rig) {
  const N = chain.length, J = new Uint16Array(N * 4), W = new Float32Array(N * 4);
  for (let i = 0; i < N; i++) {
    if (chain[i] < 0) { W[i * 4] = 1; continue; } // -1 = 只跟头
    const id = Math.floor(chain[i] / 2), s = chain[i] - 2 * id, {n, base} = rig.chains[id], x = s * n - .5, k = clamp(Math.floor(x), 0, n - 1), u = clamp(x - k, 0, 1), r = 1 - smooth(0, .07, s), last = k === n - 1;
    J.set([0, base + k, last ? 0 : base + k + 1, 0], i * 4); W.set(last ? [r, 1 - r, 0, 0] : [r, (1 - r) * (1 - u), (1 - r) * u, 0], i * 4);
  }
  g.setAttribute('skinIndex', new T.BufferAttribute(J, 4)); g.setAttribute('skinWeight', new T.BufferAttribute(W, 4));
}
/** 循环待机轻摆：越往梢越大、越滞后。swing（马尾、长发）前后左右都摆；soft（鬓发、短发）幅度小，只往外侧偏，不往脸上压 */
function idleClip(rig, D = 4, K = 32) {
  const t = Float32Array.from({length: K + 1}, (_, i) => i / K * D), tracks = [], e = new T.Euler(), q = new T.Quaternion();
  rig.chains.forEach((c, j) => { const out = Math.sign(c.bones[0].position.x) || 1; c.bones.slice(0, c.n).forEach((b, i) => {
    const v = []; for (const x of t) { const w = x / D * 2 * Math.PI;
      if (c.idle === 'swing') { const a = .012 + .0055 * i; e.set(a * .55 * Math.sin(w - i * .45 + .8), 0, a * Math.sin(w - i * .45) + a * .35 * Math.sin(2 * w - i * .6)); }
      else { const a = .010 + .008 * i, p = w - i * .5 - j * .7; e.set(a * Math.sin(p), 0, out * a * .4 * (1 + Math.sin(p + .9))); }
      q.setFromEuler(e); v.push(q.x, q.y, q.z, q.w); }
    tracks.push(new T.QuaternionKeyframeTrack(b.name + '.quaternion', t, v)); }); });
  return new T.AnimationClip('Hair_Idle', D, tracks);
}

/** 汇总成可导出的场景。pivot：头和脖子的转轴（接角色头骨的位置）；extras：跟头走的发圈、发夹等网格 */
export function assemble(kit, {bake = !globalThis.HAIR_NO_BAKE, colors, pivot, extras = [], withCap = true, strands = .35, roughness = .72}) {
  const map = strands ? strandTexture(strands) : null, mat = (name, map = null) => new T.MeshStandardMaterial({name, map, vertexColors: true, roughness, metalness: 0, side: T.DoubleSide});
  const hair = geometryOf(kit.locks), cap = geometryOf(withCap ? [kit.cap()] : []), rig = buildRig(kit, pivot), group = new T.Group(); group.name = 'Hair';
  paint(hair, bake ? bakeOcclusion(hair.g, [kit.head, kit.body]) : new Float32Array(hair.shade.length).fill(.6), colors); if (withCap) paint(cap, new Float32Array(cap.shade.length).fill(kit.tieD ? .45 : .2), colors);
  skin(hair.g, hair.chain, rig);
  const mesh = new T.SkinnedMesh(hair.g, mat('Hair', map)); mesh.name = 'HairLocks'; group.add(rig.root, mesh);
  const capMesh = new T.Mesh(cap.g, mat('HairCap')); capMesh.name = 'HairCap';
  for (const m of [...(withCap ? [capMesh] : []), ...extras]) { m.position.sub(rig.root.position); rig.root.add(m); }
  group.updateMatrixWorld(true); mesh.bind(new T.Skeleton([rig.root, ...rig.bones]), new T.Matrix4());
  return {group, clip: idleClip(rig), stats: {locks: kit.locks.length, triangles: (hair.g.index.count + (withCap ? cap.g.index.count : 0)) / 3, joints: rig.bones.length + 1}};
}
export async function toGLB({group, clip}) { const {GLTFExporter} = await import('three/addons/exporters/GLTFExporter.js'); return new GLTFExporter().parseAsync(group, {binary: true, animations: [clip]}); }
