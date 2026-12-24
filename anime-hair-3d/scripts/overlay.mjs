// 把量到的中线、编号和像素格叠回分束图，用眼睛核对：node scripts/overlay.mjs 分束图.png 中线.json 输出.png [x0 y0 x1 y1]
import {createRequire} from 'node:module'; import {existsSync, readFileSync} from 'node:fs'; import path from 'node:path';
let chromium; for (const base of [process.env.PLAYWRIGHT_DIR, process.cwd()].filter(Boolean)) for (const n of ['playwright-core', 'playwright']) try { chromium ??= createRequire(path.resolve(base) + '/')(n).chromium; } catch {}
if (!chromium) { console.error('找不到 playwright-core，设 PLAYWRIGHT_DIR'); process.exit(2); }
const executablePath = process.env.CHROME || ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium', '/opt/pw-browsers/chromium'].find(existsSync);
const [img, js, out, ...b] = process.argv.slice(2), [x0, y0, x1, y1] = b.length === 4 ? b.map(Number) : [0, 0, 1024, 1024], k = 1500 / Math.max(x1 - x0, y1 - y0), R = JSON.parse(readFileSync(js));
let s = ''; const line = (d, x, y, v) => { s += `<path d="${d}" stroke="#000" stroke-opacity=".35" stroke-width=".4"/><text x="${x}" y="${y}" font-size="8">${v}</text>`; };
for (let v = Math.ceil(x0 / 50) * 50; v < x1; v += 50) line(`M${v} ${y0}V${y1}`, v + 1, y0 + 8, v);
for (let v = Math.ceil(y0 / 50) * 50; v < y1; v += 50) line(`M${x0} ${v}H${x1}`, x0 + 1, v - 1, v);
for (const r of R) { const m = r.line[r.line.length >> 1]; s += `<polyline points="${r.line.join(' ')}" fill="none" stroke="#fff" stroke-width="1.6"/><circle cx="${r.line[0][0]}" cy="${r.line[0][1]}" r="2.4"/><text x="${m[0] - 4}" y="${m[1] + 4}" font-size="12" font-weight="bold" stroke="#fff" stroke-width="2.5" paint-order="stroke">${r.id}</text>`; }
const br = await chromium.launch({executablePath, headless: true, args: process.platform === 'darwin' ? [] : ['--no-sandbox']}), p = await br.newPage({viewport: {width: Math.round((x1 - x0) * k), height: Math.round((y1 - y0) * k)}});
await p.setContent(`<style>body{margin:0}</style><svg width="100%" height="100%" viewBox="${x0} ${y0} ${x1 - x0} ${y1 - y0}"><image href="data:image/png;base64,${readFileSync(img).toString('base64')}" width="1024" height="1024" preserveAspectRatio="none"/>${s}</svg>`);
await p.screenshot({path: out}); await Promise.race([br.close(), new Promise(ok => setTimeout(ok, 5000))]); process.exit(0);
