# 顺着每一束的截面圈填发丝，在 Blender 里渲染。发型要先用 check.mjs 导出 hair.glb。
#   blender -b --python strands.py -- hair.glb 输出.png 根色 梢色 [--head 角色.glb] [--total 42000] [--deg -35] [--save 场景.blend]
# 颜色写十六进制，如 c06030 f09860。发丝只适合出图和视频，实时预览还是用发束。
import argparse, json, math, struct, sys
import bpy, numpy as np
from mathutils import Vector

p = argparse.ArgumentParser(); p.add_argument('glb'); p.add_argument('out'); p.add_argument('root'); p.add_argument('tip')
p.add_argument('--head'); p.add_argument('--total', type=int, default=42000); p.add_argument('--deg', type=float, default=-35); p.add_argument('--save')
A = p.parse_args(sys.argv[sys.argv.index('--') + 1:])


def rings_of(path):
    """读出每一束的截面圈：[(圈数, 每圈点数, 3)]，three.js 坐标"""
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20 + n]); B = b[28 + n:]
    def acc(i):
        a = J['accessors'][i]; v = J['bufferViews'][a['bufferView']]; c = {'SCALAR': 1, 'VEC3': 3}[a['type']]
        return np.frombuffer(B, {5126: '<f4', 5125: '<u4', 5123: '<u2'}[a['componentType']], a['count'] * c, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, c)
    m = next(m['primitives'][0] for m in J['meshes'] if 'JOINTS_0' in m['primitives'][0]['attributes'])
    V = acc(m['attributes']['POSITION']).astype(float); I = acc(m['indices'])[:, 0].astype(int); out = []; k = 0
    while k < len(I):  # 每一束的三角形连着存，一圈一圈
        v0, row = I[k], I[k + 1] - I[k]; r = 0
        while k < len(I) and I[k] == v0 + r * row and I[k + 1] - I[k] == row: r += 1; k += (row - 1) * 6
        if not r: raise SystemExit('认不出截面圈：hair.glb 要用本 skill 的 check.mjs 导出')
        out.append(V[v0:v0 + (r + 1) * row].reshape(r + 1, row, 3))
    return out


def fill(rings, total, npt=16, seed=5):
    """每束按大小分到若干根；每根固定在截面上的一个位置，从根走到梢，长短错开一点"""
    rng = np.random.default_rng(seed); out = []
    size = np.array([np.linalg.norm(np.diff(R.mean(1), axis=0), axis=1).sum() * np.linalg.norm(R - R.mean(1, keepdims=True), axis=2).max() for R in rings])
    for R, w in zip(rings, size / size.sum()):
        N = max(20, int(total * w)); a = rng.random(N) * (R.shape[1] - 1); i = a.astype(int); u = (a - i)[:, None, None]; rho = (.35 + .65 * rng.random(N) ** .5)[:, None, None]
        C = R[:, :-1].mean(1); E = R[:, i].transpose(1, 0, 2) * (1 - u) + R[:, i + 1].transpose(1, 0, 2) * u; S = C[None] + (E - C[None]) * rho
        t = np.linspace(0, 1, npt)[None] * (1 - .14 * rng.random((N, 1)) ** 2) * (len(R) - 1); j = np.minimum(t.astype(int), len(R) - 2); f = (t - j)[..., None]; n = np.arange(N)[:, None]
        out.append(S[n, j] * (1 - f) + S[n, j + 1] * f)
    Q = np.concatenate(out); return np.stack([Q[..., 0], -Q[..., 2], Q[..., 1]], -1)  # 转成 Blender 坐标


def lin(h): return [*[((v / 255 + .055) / 1.055) ** 2.4 if v > 10 else v / 3294 for v in bytes.fromhex(h)], 1]


D = bpy.data; bpy.ops.wm.read_factory_settings(use_empty=True); col = bpy.context.collection
bpy.ops.import_scene.gltf(filepath=A.glb)
for o in D.objects:
    if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers): o.hide_render = True  # 发束藏起来，只留垫底帽和发圈
    elif o.type == 'MESH' and 'Cap' in o.name:
        m = D.materials.new('Cap'); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = lin(A.root); b.inputs['Roughness'].default_value = 1; o.data.materials.clear(); o.data.materials.append(m)
if A.head: bpy.ops.import_scene.gltf(filepath=A.head)

Q = fill(rings_of(A.glb), A.total); N, K, _ = Q.shape; rng = np.random.default_rng(3); t = np.linspace(0, 1, K)
Q = np.concatenate([Q] + [Q + rng.normal(0, .0009, (N, 1, 3)) * (.3 + .7 * t)[None, :, None] for _ in range(2)])  # 旁边再补两根
h = D.hair_curves.new('Strands'); h.add_curves([K] * len(Q)); h.attributes['position'].data.foreach_set('vector', Q.astype('f').ravel())
r = h.attributes.get('radius') or h.attributes.new('radius', 'FLOAT', 'POINT'); r.data.foreach_set('value', np.tile(.00016 * (1 - .75 * t ** 3), len(Q)).astype('f'))
col.objects.link(D.objects.new('Strands', h))
m = D.materials.new('Hair'); m.use_nodes = True; N_ = m.node_tree.nodes; N_.clear(); L = m.node_tree.links.new
o, b, i, c = (N_.new(x) for x in ('ShaderNodeOutputMaterial', 'ShaderNodeBsdfHairPrincipled', 'ShaderNodeHairInfo', 'ShaderNodeValToRGB'))
c.color_ramp.elements[0].color = lin(A.root); c.color_ramp.elements[1].color = lin(A.tip); c.color_ramp.elements[1].position = .75
L(i.outputs['Intercept'], c.inputs[0]); L(c.outputs[0], b.inputs['Color']); L(b.outputs[0], o.inputs['Surface'])
for k, v in (('Roughness', .32), ('Radial Roughness', .45), ('Random Roughness', .2), ('Random Color', .1)):
    if k in b.inputs: b.inputs[k].default_value = v
h.materials.append(m)

S = bpy.context.scene; S.render.engine = 'CYCLES'; S.cycles.samples = 80; S.cycles.use_denoising = True; S.render.resolution_x = S.render.resolution_y = 1000; S.view_settings.view_transform = 'Standard'
w = D.worlds.new('W'); S.world = w; w.use_nodes = True; g = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); g.inputs[0].default_value = (.93, .94, .96, 1); g.inputs[1].default_value = .75
lo, hi = Q.reshape(-1, 3).min(0), Q.reshape(-1, 3).max(0); at = Vector((lo + hi) / 2); far = float((hi - lo).max()) * 3.4
for loc, e, size in (((1.1, -1.5, 1.2), 26, .6), ((-1.5, 1.2, .8), 16, .5)):
    l = D.lights.new('A', 'AREA'); l.energy = e; l.size = size; q = D.objects.new('A', l); q.location = at + Vector(loc); q.rotation_euler = (-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); col.objects.link(q)
cam = D.objects.new('C', D.cameras.new('C')); cam.data.lens = 85; col.objects.link(cam); S.camera = cam; a = math.radians(A.deg)
cam.location = at + Vector((math.sin(a), -math.cos(a), .1)).normalized() * far; cam.rotation_euler = (at - cam.location).to_track_quat('-Z', 'Y').to_euler()
S.render.filepath = bpy.path.abspath(A.out) if A.out.startswith('/') else __import__('os').path.abspath(A.out)
if A.save: bpy.ops.wm.save_as_mainfile(filepath=__import__('os').path.abspath(A.save))
bpy.ops.render.render(write_still=True); print('发丝', len(Q), '根 ->', S.render.filepath)
