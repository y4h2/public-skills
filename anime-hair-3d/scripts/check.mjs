// 出图、导出 GLB、跑全部检查。任何一项不过，退出码 1。
//   node scripts/check.mjs [--style example/style.js] [--out out] [--frames 目录] [--break-scalp]
//   node scripts/check.mjs --style 我的发型.js --serve 8800   只起网页，自己转着看
// 需要 Node 20+、Chrome 或 Chromium、playwright-core（装在别处就设 PLAYWRIGHT_DIR，浏览器路径设 CHROME）
import {createServer} from 'node:http'; import {readFile, mkdir, writeFile} from 'node:fs/promises'; import {existsSync} from 'node:fs'; import {createRequire} from 'node:module'; import path from 'node:path'; import {fileURLToPath} from 'node:url'; import {parseArgs} from 'node:util';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const {values: a} = parseArgs({options: {style: {type: 'string', default: 'example/style.js'}, out: {type: 'string', default: 'out'}, frames: {type: 'string'}, serve: {type: 'string'}, maxDepth: {type: 'string'}, 'break-scalp': {type: 'boolean', default: false}}});
let chromium; for (const base of [process.env.PLAYWRIGHT_DIR, process.cwd(), root].filter(Boolean)) for (const n of ['playwright-core', 'playwright']) try { chromium ??= createRequire(path.resolve(base) + '/')(n).chromium; } catch {}
if (!chromium) { console.error('找不到 playwright-core：npm i --prefix /某个临时目录 playwright-core，再设 PLAYWRIGHT_DIR=/某个临时目录'); process.exit(2); }
const chrome = process.env.CHROME || ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium', '/opt/pw-browsers/chromium'].find(existsSync);
const style = existsSync(a.style) ? path.resolve(a.style) : path.join(root, a.style), styleDir = path.dirname(style); // 发型文件可以放在任何项目里：它所在的目录挂到 /style/，里面写 import '../kit/hairkit.js' 就行
const MIME = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.png': 'image/png'};
const srv = createServer(async (q, s) => { const u = decodeURIComponent(new URL(q.url, 'http://x').pathname), base = u.startsWith('/style/') ? styleDir : root, f = path.join(base, u.startsWith('/style/') ? u.slice(6) : u); if (!f.startsWith(base + path.sep)) return s.writeHead(403).end(); try { s.writeHead(200, {'content-type': MIME[path.extname(f)] || 'application/octet-stream'}).end(await readFile(f)); } catch { s.writeHead(404).end(); } }).listen(a.serve ? +a.serve : 0, '127.0.0.1');
await new Promise(ok => srv.once('listening', ok)); const url = `http://127.0.0.1:${srv.address().port}/viewer/index.html?shot&style=/style/${encodeURIComponent(path.basename(style))}${a['break-scalp'] ? '&breakScalp' : ''}`;
if (a.serve) { console.log(url.replace('shot&', '')); await new Promise(() => {}); }
const b = await chromium.launch({executablePath: chrome, headless: true, args: process.platform === 'darwin' ? ['--use-angle=metal'] : ['--no-sandbox', '--enable-unsafe-swiftshader']}), errors = [];
const page = async (w, h, more = '') => { const p = await b.newPage({viewport: {width: w, height: h}}); p.on('pageerror', e => errors.push(e.message)); p.on('requestfailed', x => errors.push(x.url())); await p.goto(url + more); await p.waitForFunction('window.ready', null, {timeout: 60000}).catch(() => { throw Error('页面没加载出来：' + errors.join('; ')); }); return p; };
let code = 1; try {
  await mkdir(a.out, {recursive: true});
  // 互不依赖的部分并行跑
  const [st, ...mo] = await Promise.all([
    (async () => { const p = await page(2000, 1000), stats = await p.evaluate('({...HAIR.stats, warnings: HAIR.S.kit.warnings})');
      const shot = async (name, w, h, js) => writeFile(path.join(a.out, name), Buffer.from((await p.evaluate(`HAIR.size(${w}, ${h}); ${js}; document.querySelector('canvas').toDataURL('image/png')`)).split(',')[1], 'base64'));
      await writeFile(path.join(a.out, 'hair.glb'), Buffer.from(await p.evaluate('HAIR.glb()'), 'base64')); await shot('still.png', 2000, 1000, 'HAIR.still()');
      await shot('match.png', 4096, 1024, "HAIR.still(['front', 'side', 'sideL', 'back'])"); // 正、右、左、背四格，每格 1024 像素，方便和原画逐像素对照
      await shot('motion.png', 1500, 1000, 'HAIR.motion()'); return {stats, ...await p.evaluate('HAIR.checkStatic()')}; })(),
    // 发型写了 L.layer 就多出一张按层上色的四视图，和分束图并排看
    (async () => { const p = await page(300, 300, '&nobake&ids'); if (await p.evaluate('!!HAIR.S.layers')) await writeFile(path.join(a.out, 'layers.png'), Buffer.from((await p.evaluate(`HAIR.size(4096, 1024); HAIR.still(['front', 'side', 'sideL', 'back']); document.querySelector('canvas').toDataURL('image/png')`)).split(',')[1], 'base64')); return {}; })(),
    ...['turn', 'nod', 'run'].map(async m => (await page(300, 300, '&nobake')).evaluate(m => HAIR.checkMotion([m]), m)),
    (async () => { if (a.frames) { await mkdir(a.frames, {recursive: true}); const p = await page(800, 400); let k = 0; for (const m of ['idle', 'turn', 'run']) for (let i = 0; i < 48; i++) await writeFile(path.join(a.frames, String(k++).padStart(4, '0') + '.png'), Buffer.from((await p.evaluate(([m, f]) => HAIR.frame(m, 4, f), [m, i === 0])).split(',')[1], 'base64')); } return {}; })()]);
  const motion = Object.assign({}, ...mo), fail = [...errors];
  fail.push(...st.stats.warnings); if (st.scalp.px > 5) fail.push(`露头皮 ${st.scalp.px} 像素`); if (st.layers) { if (st.layers.exposedPct > 4) fail.push(`垫层外露 ${st.layers.exposedPct}%`); for (const k in st.layers.piercedPct) if (st.layers.piercedPct[k] > 8) fail.push(`${k} 层被下层顶穿 ${st.layers.piercedPct[k]}%`); } if (st.weights.worstSumError > .001) fail.push('权重之和不是 1');
  for (const k in motion.restMm) if (motion.restMm[k] > 6) fail.push(`静止时就埋进 ${k} ${motion.restMm[k]} 毫米`);
  for (const m of ['turn', 'nod', 'run']) { const x = motion[m]; if (x.nan) fail.push(m + '：出现 NaN'); if (x.settleMm > 1) fail.push(`${m}：停下后差 ${x.settleMm} 毫米没归位`); for (const k in x.deeperMm) if (x.deeperMm[k] > Math.min(Math.max(1, x.controlMm[k] + 1), a.maxDepth ? +a.maxDepth : 10)) // 不比锁死更糟还不够，另有绝对上限
     fail.push(`${m}：发梢扎进 ${k} ${x.deeperMm[k]} 毫米（锁死时 ${x.controlMm[k]}）`); }
  console.log(JSON.stringify({...st, motion, fail}, null, 1)); code = fail.length ? 1 : 0;
} catch (e) { console.error(e.message); } finally { await Promise.race([b.close(), new Promise(ok => setTimeout(ok, 5000))]); srv.close(); } process.exit(code); // 浏览器偶尔关不掉，不等它
