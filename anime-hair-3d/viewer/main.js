// 预览页。?style=../example/style.js 换发型。看到的是导出后又读回来的 GLB，不是内存里的原件。
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {toGLB} from '../kit/hairkit.js';
import {createHairSpring} from '../kit/spring.js';
import * as checks from '../kit/checks.js';

const q = new URLSearchParams(location.search), $ = x => document.querySelector(x), BG = 0xf1ecf4;
const r = new T.WebGLRenderer({antialias: true, preserveDrawingBuffer: true}); r.setPixelRatio(q.has('shot') ? 1 : Math.min(devicePixelRatio, 2)); r.setSize(innerWidth, innerHeight); r.setClearColor(BG); document.body.prepend(r.domElement);
globalThis.HAIR_NO_BAKE = q.has('nobake'); // 只查动作时不需要烘焙明暗
const {build} = await import(new URL(q.get('style') || '../example/style.js', import.meta.url)), S = await build({breakScalp: q.has('breakScalp'), ids: q.has('ids')});
const glb = await toGLB(S.result), gltf = await new GLTFLoader().parseAsync(glb.slice(0), ''), hair = gltf.scene;
hair.traverse(o => { o.frustumCulled = false; });

const scene = new T.Scene(); scene.add(new T.HemisphereLight(0xffffff, 0xccbbcc, 2.3)); const sun = new T.DirectionalLight(0xfff4e6, 1.7); sun.position.set(1.35, 2.4, 2.25); scene.add(sun);
// 示例头没有骨骼：头网格绕 pivot 整个转。真实角色里改成把 HairRoot 挂到头骨上。
const guy = new T.Group(), neck = new T.Group(); neck.position.set(...S.pivot); S.headMesh.position.sub(neck.position); neck.add(S.headMesh); guy.add(S.bodyMesh, neck, hair); scene.add(guy);
const root = hair.getObjectByName('HairRoot'); let mesh; hair.traverse(o => { if (o.isSkinnedMesh) mesh = o; });
scene.updateMatrixWorld(true);
const spring = createHairSpring(hair, {colliders: S.colliders, groups: S.springs}), mixer = new T.AnimationMixer(hair), idle = mixer.clipAction(gltf.animations[0]), bones = new T.SkeletonHelper(root); bones.visible = false; bones.material.depthTest = false; scene.add(bones);

let mode = 'idle', time = 0, frozen = false; const e = new T.Euler(), ease = x => T.MathUtils.smootherstep(x, 0, 1);
function pose() {
  e.set(0, 0, 0); guy.position.y = 0;
  if (mode === 'turn') { const u = time % 3.2; e.y = .62 * (ease(u / .35) - 2 * ease((u - 1.2) / .4) + ease((u - 2.4) / .35)); }
  if (mode === 'nod') e.x = .24 * Math.sin(time * 4.2);
  if (mode === 'run') { e.x = .05 * Math.sin(time * 17); e.z = .04 * Math.sin(time * 8.5); guy.position.y = .028 * Math.abs(Math.sin(time * 8.5)); }
  neck.quaternion.setFromEuler(e); root.quaternion.copy(neck.quaternion);
}
function set(m) { mode = m; time = 0; idle.stop(); pose(); scene.updateMatrixWorld(true); spring.reset(); if (m === 'idle') idle.play(); document.querySelectorAll('[data-m]').forEach(b => b.setAttribute('aria-pressed', b.dataset.m === m)); }
const bodyBalls = spring.colliders.filter(c => !c.head); // 身体在动，避让球要跟着动
function tick(dt) { time += dt; pose(); scene.updateMatrixWorld(true); for (const c of bodyBalls) c.p.copy(c.start).applyMatrix4(guy.matrixWorld); if (mode === 'idle') mixer.update(dt); else if (!frozen) spring.update(dt); scene.updateMatrixWorld(true); }
const sim = {set, run(s) { for (let i = 0; i < Math.round(s * 60); i++) tick(1 / 60); }, stop() { mode = 'rest'; }, freeze(v) { frozen = v; }};

const VIEWS = {front: [0, 0, 1], q: [-1, 0, 1], side: [-1, 0, 0], sideL: [1, 0, 0], ql: [1, 0, 1], back: [0, 0, -1], bq: [-1, .1, -1], top: [-.2, 1.4, 1]}, cam = new T.OrthographicCamera(-1, 1, 1, -1, .01, 10), look = new T.Vector3(...(S.view?.look || [0, 1.42, -.04]));
function cell(x, y, w, h, view, Z = S.view?.size || .56) { cam.left = -Z / 2 * w / h; cam.right = -cam.left; cam.top = Z / 2; cam.bottom = -Z / 2; cam.updateProjectionMatrix(); cam.position.copy(look).addScaledVector(new T.Vector3(...VIEWS[view]).normalize(), 3); cam.lookAt(look); r.setScissorTest(true); r.setViewport(x, y, w, h); r.setScissor(x, y, w, h); r.setClearColor(BG); r.render(scene, cam); }
window.HAIR = {S, size(w, h) { r.setSize(w, h); }, stats: S.result.stats,
  still(views = Object.keys(VIEWS), cols = 4) { set('rest'); r.setScissorTest(false); r.clear(); const w = r.domElement.width / cols, h = r.domElement.height / Math.ceil(views.length / cols); views.forEach((v, i) => cell(i % cols * w, r.domElement.height - h * (1 + Math.floor(i / cols)), w, h, v)); },
  motion(ts = [.1, .4, .7, 1.35, 1.6, 2.6]) { const w = r.domElement.width / ts.length, h = r.domElement.height / 4; ['idle', 'turn', 'nod', 'run'].forEach((m, j) => { set(m); let t = 0; ts.forEach((x, i) => { sim.run(x - t); t = x; cell(i * w, r.domElement.height - h * (j + 1), w, h, j === 3 ? 'back' : 'q'); }); }); },
  frame(m, n, first) { if (first) { set(m); r.setScissorTest(false); r.clear(); } sim.run(n / 60); const w = innerWidth / 2; cell(0, 0, w, innerHeight, 'q'); cell(w, 0, w, innerHeight, 'bq'); return r.domElement.toDataURL('image/png'); },
  checkStatic() { set('rest'); return {scalp: checks.scalp(S.kit, S.result.group, r), weights: checks.weights(mesh), layers: S.layers ? checks.layers(S.kit, [S.kit.head, S.kit.body], r, S.layers) : undefined}; },
  checkMotion(moves) { return checks.motion(sim, mesh, spring, {head: S.headMesh, body: S.bodyMesh}, {moves, prefix: S.checkPrefix || 'Temple'}); },
  glb() { const b = new Uint8Array(glb); let o = ''; for (let i = 0; i < b.length; i += 32768) o += String.fromCharCode(...b.subarray(i, i + 32768)); return btoa(o); }};

if (q.has('shot')) { $('#bar').remove(); $('#s').remove(); } else {
  $('#s').textContent = `${S.result.stats.locks} 束，${(S.result.stats.triangles / 1e4).toFixed(1)} 万三角面，${S.result.stats.joints} 个关节`;
  const c = new T.PerspectiveCamera(24, 1, .05, 20), o = new OrbitControls(c, r.domElement); c.position.set(-1.0, 1.5, 1.25); o.target.copy(look); o.enableDamping = true;
  const fit = () => { r.setSize(innerWidth, innerHeight); c.aspect = innerWidth / innerHeight; c.fov = c.aspect < .8 ? 36 : 24; c.updateProjectionMatrix(); }; addEventListener('resize', fit); fit();
  document.querySelectorAll('[data-m]').forEach(b => { b.onclick = () => set(b.dataset.m); });
  $('#bone').onclick = x => { bones.visible = !bones.visible; x.target.setAttribute('aria-pressed', bones.visible); };
  $('#dl').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([glb])); a.download = 'hair.glb'; a.click(); };
  set('idle'); const k = new T.Clock(); r.setAnimationLoop(() => { tick(Math.min(k.getDelta(), .05)); o.update(); r.render(scene, c); });
}
window.ready = true;
