// 示例发型：侧分刘海 + 大波浪高马尾 + 两缕鬓发。换角色 = 照原画重写这个文件。
import * as T from 'three';
import {createKit, calibrate, assemble} from '../kit/hairkit.js';
import {makeHead, makeBody, face} from './head.js';

export async function build(opt = {}) {
  // 1. 头和身体：世界坐标、单位米、带 index。自己的模型用 GLTFLoader 读进来后 applyMatrix4(matrixWorld)
  const head = makeHead(), body = makeBody(), skin = new T.MeshStandardMaterial({color: 0xf3cdb2, roughness: .8});
  const headMesh = new T.Mesh(head, skin), bodyMesh = new T.Mesh(body, new T.MeshStandardMaterial({color: 0x7f9bb5, roughness: .9})); headMesh.add(face());

  // 2. 头皮参数
  const kit = createKit({head, body, center: [0, 1.5, 0], tieDir: [0, .80, -.60],
    hairline: [[0, 1.556], [35, 1.548], [60, 1.515], [80, 1.492], [105, 1.480], [130, 1.448], [180, 1.432]]});

  // 3. 原画像素 -> 米。这里没有原画，假设正面、侧面图都是 1 像素 = 1 毫米，头心在 (500, 500)
  const P = calibrate({front: {px0: 500, py0: 500, x0: 0, y0: 1.5, scale: .001}, side: {px0: 500, z0: 0, scale: .001}});

  // 4. 头顶和侧面大绺：[方位角, 仰角]，从额顶发旋散开，走 U 形收到发圈
  for (const s of [-1, 1]) {
    [[[[0, 66], [38, 62], [90, 66]], .017, .0010, .4], [[[4, 56], [42, 44], [88, 44], [132, 54]], .019, .0002, .1], [[[10, 46], [48, 32], [88, 26], [130, 36]], .018, .0008, .45],
      [[[28, 36], [62, 17], [95, 10], [134, 22]], .017, .0001, -.1], [[[52, 20], [80, 2], [108, -5], [142, 8]], .016, .0007, .3], [[[84, -2], [108, -17], [134, -16], [156, -2]], .015, .0002, 0]]
      .forEach(([path, w, lift, tint]) => kit.shellLock({path: path.map(([a, e]) => [a * s, e]), w, lift, tint, toTie: true, flip: s > 0, shade: .3}));
    [[166, -33, .015], [140, -30, .015]].forEach(([a, e, w], i) => kit.shellLock({path: [[a * s, e], [a * s, e + 26], [a * s + s * 6, e + 48]], w, lift: .0004 * i, r0: .5, tint: -.1, toTie: true, flip: s > 0, shade: .4}));
  }
  kit.shellLock({path: [[180, -34], [180, -8], [180, 18]], w: .017, lift: .0006, r0: .5, tint: .1, toTie: true, shade: .5});

  // 5. 刘海：发根压在头顶大绺下面，梢部渐细，长短错开
  [[[8, 62], [-16, 40], [-44, 20], [-58, 2], .0125, .5], [[9, 62], [-6, 40], [-30, 19], [-40, 3], .0125, .1], [[10, 62], [2, 40], [-14, 20], [-22, 6], .0115, .45], [[11, 62], [10, 41], [2, 22], [-3, 9], .0105, 0],
    [[13, 62], [22, 41], [24, 22], [20, 8], .0115, .4], [[14, 62], [32, 40], [40, 20], [40, 3], .0125, .1], [[16, 62], [42, 40], [56, 20], [62, 0], .0125, .45]]
    .forEach(([a, b, c, d, w, tint], i) => kit.shellLock({path: [a, b, c, d], w, lift: .0035 + .0012 * (i % 2), tint, flip: i > 3, group: 'fringe'}));

  // 6. 鬓发：每缕自带一条骨链
  for (const s of [-1, 1]) {
    const L = kit.lock({pts: [[72, 478, 536], [80, 505, 530], [82, 545, 528], [78, 590, 534], [82, 632, 540]].map(([x, y, z]) => P([500 + x * s, y, z])), w: .0048, k: .5, avoid: 'head', shade: .3, tint: .2, tipStart: .5, tipPow: 2, group: 'temple'});
    kit.ownChain(L, s < 0 ? 'Temple_R1' : 'Temple_L1');
  }

  // 7. 马尾：先定中线，里芯要够粗（不然股间漏底），外面几股整股朝同一方向摆
  const core = [[500, 420, 440], [500, 398, 402], [506, 418, 362], [515, 478, 346], [505, 548, 352], [490, 618, 346], [500, 688, 356], [512, 752, 350]].map(P), t = kit.tie;
  core[0].copy(t); const axis = new T.CatmullRomCurve3(core, false, 'centripetal').getSpacedPoints(120);
  const pony = kit.chain('Pony', axis, 8, 'swing'); kit.bind(kit.lock({pts: core, w: .030, k: .9, axis, ao: .4, floor: .35, tint: -.7, tipStart: .5}), pony);
  [[0, .030, 1, .5], [62, .027, .92, .1], [125, .026, 1.05, .45], [180, .026, .86, .2], [235, .026, 1.02, .5], [298, .027, .95, 0]].forEach(([deg, w, len, tint], i) => {
    const a = deg * Math.PI / 180, pts = [];
    for (let k = 0; k <= 14; k++) { const u = k / 14, p = axis[Math.round(u * 120 * Math.min(1, len))].clone(), open = .021 * T.MathUtils.smoothstep(u, 0, .28) * (1 - .55 * T.MathUtils.smoothstep(u, .7, 1)), wave = .016 * T.MathUtils.smoothstep(u, .2, .5) * Math.sin(u * 11 + i * .35);
      p.x += Math.sin(a) * open + wave; p.z += -Math.cos(a) * open + wave * .35; if (len > 1) p.y -= (len - 1) * .3 * u; pts.push(p); }
    kit.bind(kit.lock({pts, w, axis, avoid: 'body', tint, shade: .12}), pony);
  });

  // 8. 发圈等小件跟头走
  const ring = new T.Mesh(new T.TorusGeometry(.0165, .0072, 14, 40), new T.MeshStandardMaterial({color: 0xe9a13b, roughness: .75})); ring.name = 'Tie';
  ring.position.copy(t).addScaledVector(kit.tieD, .004); ring.quaternion.setFromUnitVectors(new T.Vector3(0, 0, 1), kit.tieD);

  const pivot = [0, 1.42, -.005];
  if (opt.breakScalp) kit.locks.splice(2, 2); // 只给自检用：故意拿掉两绺，露头皮检查应该报警
  return {kit, headMesh, bodyMesh, pivot, result: assemble(kit, {colors: {dark: 0x4a2a5e, base: 0x8a5aa8, light: 0xc79be0}, pivot, extras: [ring], ...(opt.breakScalp && {withCap: false})}),
    colliders: [['head', [0, 1.5, 0], .098], ['body', [0, 1.24, -.008], .10], ['body', [-.09, 1.24, -.008], .07], ['body', [.09, 1.24, -.008], .07], ['body', [0, 1.36, -.02], .036]]};
}
