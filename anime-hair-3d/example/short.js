// 示例二：偏分短碎发，每片头发照「分束图」一片片放，不用公式排。数字是 1024 画布上的像素（F 正面、R 右侧、L 左侧、B 背面，D 是方位角,仰角）。
// 从里到外：垫层 → 后颈 → 下层 → 中层 → 刘海 → 上层
import * as T from 'three';
import {createKit, makeViews, assemble} from '../kit/hairkit.js';
import {makeHead, makeBody, face} from './head.js';
const S = .284e-3, y0 = {y: 1.379, py: 848}, ss = T.MathUtils.smoothstep, X = .003, K = 1.12;
const VIEWS = makeViews(S, {F: {px: 511, m: X, ...y0}, B: {px: 514, m: X, ...y0}, R: {px: 823, m: .113, k: K, ...y0}, L: {px: 190, m: .113, k: K, ...y0}});
const SIL = [[28, 465, 495, 440, 480], [60, 370, 600, 330, 630], [100, 310, 665, 285, 695], [150, 265, 725, 250, 745], [200, 230, 775, 215, 780], [260, 200, 810, 198, 812], [320, 180, 835, 180, 828], [400, 170, 842, 172, 830], [470, 178, 835, 178, 822], [530, 200, 815, 196, 800], [590, 235, 785, 218, 790], [650, 272, 748, 245, 790], [710, 300, 720, 270, 790], [770, 325, 695, 290, 780], [900, 345, 680, 320, 750]]
  .map(([p, a, b, c, d]) => [1.379 - (p - 848) * S, X + (a - 511) * S, X + (b - 511) * S, .113 + (c - 823) * S * K, .113 + (d - 823) * S * K]);
const P = s => s.trim().split(/\s+/).map(q => [q[0], ...q.slice(1).split(',').map(Number)]);
const IDS = {under: [.02, .05, .5], nape: [.9, .05, .5], low: [.45, .1, .9], mid: [.1, .75, .1], fringe: [1, .35, .03], top: [.05, .5, .95]};
export async function build({ids = false, breakScalp = false} = {}) {
  const head = makeHead(), body = makeBody(), mat = c => new T.MeshStandardMaterial({color: c, roughness: .85}), headMesh = new T.Mesh(head, mat(0xf3cdb2)), bodyMesh = new T.Mesh(body, mat(0x8fa7bd)), PIVOT = [0, 1.42, -.005]; headMesh.add(face());
  const M = {head, body, headMesh, bodyMesh}, kit = createKit({head: M.head, body: M.body, center: [X, 1.50, -.004], silhouette: SIL,
    hairline: [[0, 1.558], [22, 1.552], [40, 1.542], [52, 1.530], [62, 1.508], [80, 1.488], [105, 1.480], [130, 1.448], [180, 1.432]]});
  const tr = a => a.map(s => kit.trace(P(s), VIEWS));
  const around = tr(['D30,45,1 R690,230 R575,330 R505,430 R510,590,.6', 'D33,50,1 R650,190 R490,300 R415,400 R385,490 R395,680,.6', 'D38,55,1 R600,150 R430,240 R345,370 R325,520 R360,735,.6', 'D60,64,1 B530,130 B670,220 B745,350 B730,500 B640,735,.6', 'D85,66,1 B480,170 B580,290 B630,430 B610,600 B570,775,.6', 'D110,66,1 B425,220 B470,350 B505,500 B515,650 B514,805,.6',
    'D125,64,1 B385,220 B385,350 B410,500 B440,650 B460,795,.6', 'D120,60,1 B350,190 B300,300 B300,450 B340,600 B395,765,.6', 'D80,62,1 L650,180 L725,300 L745,430 L690,580 L650,730,.6', 'D50,58,1 L600,210 L680,330 L700,450 L665,560 L635,700,.6', 'D38,50,1 L540,260 L610,370 L635,480 L625,680,.7', 'D30,44,1 L470,290 L520,380 L535,470 L540,550,.6']);
  kit.family({guides: around, n: 22, lift: -.0135, step: 0, tint: -.6, contrast: .1, overlap: 2.2, maxW: .034, jitter: 0, len: .9, r0: .9, tip: .5, tipStart: .8}).forEach(L => { L.layer = 'under'; });
  // 刘海根部的垫层，从发际线托到眉上，免得从侧面看进去是空的
  const pad = tr(['D-62,44,1 R690,330,.5 R610,400,.2', 'D-40,46,1 F400,300,.4 F330,390,.2', 'D-15,48,1 F500,300,.4 F450,400,.2', 'D8,50,1 F600,270,.6 F600,320,.4', 'D22,50,1 F650,270,.8 F660,310,.8', 'D48,46,1 F725,300,.6 F750,410,.4', 'D66,42,1 L460,340,.5 L480,470,.2']);
  kit.family({guides: pad, n: 14, lift: -.009, step: 0, tint: -.8, contrast: .1, overlap: 2.2, maxW: .02, jitter: 0, r0: .9, tip: .5, tipStart: .8}).forEach(L => { L.layer = 'under'; });
  if (breakScalp) kit.locks.length = 0; // 只给自检用：拿掉垫层和底帽，检查应该报警
  // 三视图合起来定点：正面横坐标、纵坐标、右侧面横坐标
  const V3 = (fx, y, rx) => { const d = new T.Vector3((fx - 511) * S, 1.379 - (y - 848) * S - 1.50, .113 + (rx - 823) * S * K + .004).normalize(); d.hug = 0; return d; };
  const wide = w => t => { const x = T.MathUtils.clamp(t, 0, 1) * (w.length - 1), i = Math.min(w.length - 2, Math.floor(x)), k = x - i, e = i === w.length - 2 ? k ** 1.5 : k * k * (3 - 2 * k); return T.MathUtils.lerp(w[i], w[i + 1], e) * S; };
  const LIFT = {nape: -.012, low: -.0085, mid: -.005, fringe: -.004, top: -.001}, FAT = {nape: 1.15, low: 1.25, mid: 1.25, fringe: 1.1, top: 1.25}; let n = 0, b = 0;
  const leaf = (layer, id, path, w, o = {}) => { const L = kit.shellLock({dirs: typeof path === 'string' ? tr([path])[0] : path.map(q => V3(...q)), w: wide(w.map((v, i) => i === w.length - 1 ? v : v * FAT[layer])), lift: LIFT[layer] + (o.up || 0), h: .0055, r0: 1, tip: 1, seg: 60, sides: 26, shade: layer === 'fringe' ? .32 : .65, shadeAt: layer === 'fringe' ? .52 : .66, flick: o.flick ?? {top: .008, mid: .006, low: .004, nape: .003, fringe: .005}[layer], flip: o.flip ?? false, tint: (n++ % 3 - 1) * (layer === 'fringe' ? .3 : .14) + (o.tint || 0)}); L.layer = layer; L.id = id; if (o.bone) kit.ownChain(L, 'Tuft_' + ++b, 2, .55); };
  // 后颈
  leaf('nape', 'B9', 'B512,590,.2 B512,720 B512,832', [70, 60, 3]); leaf('nape', 'B10', 'B700,620,.3 B640,720 B580,800', [30, 32, 3]); leaf('nape', 'B11', 'B320,620,.3 B380,720 B445,803', [30, 32, 3]);
  leaf('nape', 'R19', 'R365,600,.4 R345,690 R340,772', [24, 24, 3]); leaf('nape', 'L20', 'L735,490 L725,620 L668,700 L660,792', [25, 38, 34, 3]);
  leaf('nape', 'R20', 'R455,545,.7 R440,640,.8 R405,735,.8', [24, 30, 3], {flick: 0}); leaf('nape', 'L21', 'L560,545,.7 L578,640,.8 L615,735,.8', [24, 30, 3], {flick: 0});
  // 下层
  leaf('low', 'B6', 'B410,410 B450,520 B490,610 B513,742', [35, 85, 70, 3], {up: .001}); leaf('low', 'B7', 'B640,430 B690,520 B650,640 B575,745', [35, 62, 48, 3]); leaf('low', 'B8', 'B385,450 B345,550 B390,650 B445,752', [35, 60, 48, 3], {flip: true});
  leaf('low', 'R16', 'R260,460 R255,560 R292,660 R305,748', [30, 34, 26, 3]); leaf('low', 'R17', 'R315,470 R300,560 R325,640 R322,735', [28, 38, 34, 3], {up: .001}); leaf('low', 'R14', 'R425,445 R372,520,.2 R385,600,.3 R380,688,.3', [28, 34, 30, 3], {up: .002}); leaf('low', 'R18', 'R240,470 R212,560 R242,625', [25, 24, 3]); 
  leaf('low', 'L19', 'L640,490,.2 L665,580,.2 L608,728,.2', [30, 40, 3]); leaf('low', 'L18', 'L700,450 L762,550 L742,675', [28, 32, 3]); leaf('low', 'L12', 'L620,290 L725,370 L775,470 L792,605', [25, 48, 40, 3], {up: .001});
  // 中层
  leaf('mid', 'B4', 'B375,280 B330,400 B265,470 B218,562', [30, 70, 52, 3], {flip: true}); leaf('mid', 'B5', 'B630,300 B705,390 B760,470 B802,562', [30, 72, 52, 3]);
  leaf('mid', 'R15', 'R330,430 R345,520 R340,597', [30, 32, 3]); leaf('mid', 'R10', 'R560,370 R440,412 R322,447', [22, 32, 3], {up: -.001}); leaf('mid', 'R8', 'R490,335 R390,370 R300,405 R193,462', [28, 42, 34, 3], {up: .001, bone: 1}); 
  leaf('mid', 'R9', 'R650,335 R560,410 R530,500 R565,617', [28, 40, 32, 3], {flip: true}); leaf('mid', 'R9b', 'R600,360 R520,420 R495,490 R520,585', [22, 26, 22, 3]);
  leaf('mid', 'L13', 'L500,370 L595,420 L672,500 L707,588', [28, 45, 38, 3]); leaf('mid', 'L13b', 'L490,370 L530,460 L533,562', [26, 28, 3]);
  // 刘海：中间两片最前，往两边一片片退后
  leaf('fringe', 'F18', 'F330,370 F272,460 F282,530 F324,603', [28, 34, 28, 3], {up: -.004}); leaf('fringe', 'F12', 'F380,280 F285,350 F230,410 F182,460', [28, 42, 34, 3], {up: -.003}); leaf('fringe', 'F16', 'F450,360 F395,430 F346,492', [22, 24, 3], {up: -.002}); leaf('fringe', 'F14', 'F520,320 F455,400 F401,497', [26, 32, 3], {up: 0});
  leaf('fringe', 'F7b', 'F628,215 F606,340 F578,440 F536,538', [14, 40, 34, 3], {up: .001}); leaf('fringe', 'F7', 'F622,215 F580,320 F515,420 F460,565', [14, 50, 48, 3], {up: .003, tint: .2});
  leaf('fringe', 'F10', 'F638,235 F650,310 F668,385', [10, 20, 3], {up: -.003}); leaf('fringe', 'F9b', 'F650,235 F682,350 F682,440 F676,508', [12, 32, 24, 3], {up: -.001}); leaf('fringe', 'F9', 'F645,225 F692,310 F738,410 F742,505 F700,614', [14, 48, 48, 34, 3], {up: .001, tint: .15}); leaf('fringe', 'L11', 'L428,280 L462,350 L492,460 L478,622', [14, 44, 46, 3], {up: 0}); leaf('fringe', 'F17', 'F760,370 F815,450 F838,542', [26, 32, 3], {up: -.003});
  // 上层：从发缝往两边盖
  leaf('top', 'F4', 'F624,205 F560,205 F470,290 F385,365 F325,440 F302,528', [10, 42, 52, 48, 34, 3], {up: -.003, flip: true, bone: 1});
  leaf('top', 'R3', 'R768,206 R700,215 R610,285 R520,345 R433,378', [10, 40, 52, 34, 3], {up: -.002, tint: .1, bone: 1}); leaf('top', 'R2', 'R755,185 R680,165 R570,200 R440,280 R300,335', [12, 45, 66, 48, 3], {bone: 1});
  leaf('top', 'F6', 'F638,218 F715,250 F795,335 F845,415 F870,478', [12, 46, 50, 36, 3], {up: -.0015, bone: 1}); leaf('top', 'L7', 'L425,272 L500,285 L585,335 L665,400 L748,455', [12, 52, 58, 38, 3], {up: -.001, bone: 1}); leaf('top', 'F5', 'F638,205 F700,182 F775,232 F830,300 F860,372', [12, 40, 46, 34, 3], {up: 0, bone: 1}); leaf('top', 'L5', 'L500,220 L600,222 L700,275 L770,328 L838,380', [12, 52, 60, 42, 3], {up: .0005, tint: .1, bone: 1}); 
  leaf('top', 'B3', 'B415,172 B450,250 B500,370 B560,480 B616,567', [16, 85, 108, 70, 3], {up: .001, tint: .1, bone: 1}); leaf('top', 'B2', 'B400,172 B320,205 B270,300 B212,400 B200,495', [16, 62, 62, 42, 3], {flip: true, bone: 1}); leaf('top', 'B0', 'B405,165 B520,130 B650,190 B745,275 B810,370 B853,465', [16, 70, 90, 72, 42, 3], {up: .001, bone: 1});
  leaf('top', 'F2', 'F630,190 F540,145 F420,160 F320,230 F172,330', [14, 50, 72, 64, 3], {up: 0, flip: true, bone: 1}); leaf('top', 'R1b', 'R690,150 R560,122 R420,145 R300,215 R235,265 R205,325', [14, 48, 70, 62, 42, 3], {up: .001, bone: 1}); leaf('top', 'B0b', 'B430,150 B550,105 B680,140 B780,200 B852,217', [16, 48, 56, 36, 3], {up: .0015, tint: .15, bone: 1}); 
  leaf('top', 'L2', 'L625,150 L540,115 L440,112 L350,150', [30, 66, 62, 20], {up: -.004, flick: 0}); leaf('top', 'L2b', 'L640,120 L600,190 L560,215', [40, 60, 30], {up: -.005, flick: 0});
  leaf('mid', 'R7b', 'R420,300 R330,350 R250,400', [40, 55, 20], {up: -.002, flick: 0});
  // 头顶正上方，四视图都看不到，用方位角、仰角放
  leaf('top', 'C1', 'D60,62 D90,80 D-150,82 D-160,66', [40, 80, 85, 40], {up: -.003, flick: 0}); leaf('top', 'C2', 'D40,66 D110,72 D145,64 D155,52', [30, 62, 66, 30], {up: -.004, flick: 0});
  leaf('top', 'R2c', 'R740,160 R640,112 R530,105 R430,140', [30, 62, 62, 20], {up: -.004, flick: 0});
  leaf('top', 'L1', 'L590,170 L650,115 L700,100', [20, 45, 25], {up: 0}); leaf('top', 'F0', 'F638,190 F600,118 F510,72 F400,78 F282,135', [16, 52, 66, 46, 3], {up: 0, bone: 1});
  kit.dropShadow({dark: .2, reach: .026});
  const ret = {layers: [['under', 'nape', 'low', 'mid', 'fringe', 'top']], kit, ...M, pivot: PIVOT, colliders: [['head', [0, 1.5, 0], .092], ['body', [0, 1.24, -.008], .10], ['body', [0, 1.36, -.02], .036]], view: {size: .3, look: [.003, 1.4744, .006]}, checkPrefix: 'Tuft', result: assemble(kit, {colors: {dark: 0x123238, base: 0x2f7f86, light: 0x6fb9b8, lightMix: .6, exposure: .02}, pivot: PIVOT, strands: .03, ...(breakScalp && {withCap: false})})};
  if (ids) { let mesh; ret.result.group.traverse(o => { if (o.isSkinnedMesh) mesh = o; }); const c = mesh.geometry.attributes.color; let v = 0; mesh.material.map = null;
    kit.locks.forEach((L, i) => { const k = .6 + .4 * (i * .618 % 1); for (let j = 0; j < L.pos.length / 3; j++) c.setXYZ(v++, ...IDS[L.layer].map(x => x * k)); }); }
  return ret;
}
