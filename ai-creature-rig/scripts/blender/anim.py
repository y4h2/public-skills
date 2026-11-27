"""Procedural idle + wing-flap loops for an auto-rigged (UniRig) creature.
usage: blender -b --python anim.py -- in.glb out.glb report.json
Bones are classified into chains (wing L/R, tail, neck, legs) from rest geometry,
then rotated about armature-space axes so it works regardless of bone roll."""
import bpy, sys, math, json
from mathutils import Vector, Quaternion

a = sys.argv[sys.argv.index("--") + 1:]
src, dst, rep = a[0], a[1], a[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
B = arm.data.bones

# ---- body frame from mesh bounds (armature space) ----
allm = [o for o in bpy.data.objects if o.type == 'MESH']
meshes = [o for o in allm if o.parent == arm or any(md.type == 'ARMATURE' for md in o.modifiers)]
for o in allm:
    if o not in meshes:
        print("REMOVE_UNSKINNED", o.name); bpy.data.objects.remove(o)
W = arm.matrix_world.copy(); W3i = W.to_3x3().inverted()
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
ctr = (mn + mx) / 2; size = (mx - mn).length
up = Vector((0, 0, 1))
# forward: glTF import -> model front faces -Y in Blender
fwd = Vector((0, -1, 0)); side_ax = Vector((1, 0, 0))

# ---- split into chains ----
kids = {b.name: [c.name for c in b.children] for b in B}
roots = [b.name for b in B if b.parent is None]
chains = []
def walk(start):
    ch = [start]
    while len(kids[ch[-1]]) == 1:
        ch.append(kids[ch[-1]][0])
    chains.append(ch)
    for k in kids[ch[-1]]:
        walk(k)
for r in roots:
    walk(r)

def head(n): return W @ B[n].head_local
def tail(n): return W @ B[n].tail_local
info = []
for ch in chains:
    s, e = head(ch[0]), tail(ch[-1])
    d = e - s; L = sum((tail(n) - head(n)).length for n in ch)
    info.append(dict(bones=ch, start=s, end=e, d=d, L=L))

# classify by where the chain END sits relative to body centre, and its direction
label = {}
half_w = (mx.x - mn.x) / 2
for c in info:
    e, s, d = c['end'], c['start'], c['d']
    lat = abs(e.x - ctr.x)
    if B[c['bones'][0]].parent is None:
        c['kind'] = 'body'
        for n in c['bones']: label[n] = 'body'
        continue
    behind = (ctr - e).dot(fwd)  # >0 means behind body centre
    depth_half = abs((mx - mn).dot(fwd)) / 2
    if lat > half_w * 0.45 and e.z > mn.z + (mx.z - mn.z) * 0.35 and c['L'] > 0.12 * size:
        c['kind'] = 'wing_R' if e.x > ctr.x else 'wing_L'   # Blender +X = model's left? keep sign only
    elif behind > depth_half * 0.5 and c['L'] > 0.12 * size:
        c['kind'] = 'tail'
    elif e.z < mn.z + (mx.z - mn.z) * 0.18:
        c['kind'] = 'leg'
    elif d.z > 0 and e.dot(fwd) > ctr.dot(fwd) - 0.05 * size:
        c['kind'] = 'neck'
    else:
        c['kind'] = 'body'
    for n in c['bones']:
        label[n] = c['kind']

# shoulder: the chain feeding a wing, if it runs sideways, belongs to that wing
by_end = {c['bones'][-1]: c for c in info}
for c in info:
    if not c['kind'].startswith('wing'): continue
    p = B[c['bones'][0]].parent
    pc = by_end.get(p.name) if p is not None else None
    feeds_leg = pc is not None and any(B[x['bones'][0]].parent is not None and B[x['bones'][0]].parent.name == pc['bones'][-1] and x['kind'] == 'leg' for x in info)
    if pc and not feeds_leg and B[pc['bones'][0]].parent is not None and abs(pc['d'].x) > 0.5 * pc['d'].length:
        pc['kind'] = c['kind']
        for n in pc['bones']: label[n] = c['kind']
# propagate: every chain below a wing bone is wing too (fingers/membrane)
for c in info:
    p = B[c['bones'][0]].parent
    if p is not None and label.get(p.name, '').startswith('wing') and c['kind'] not in ('leg', 'tail'):
        for n in c['bones']:
            label[n] = label[p.name]
        c['kind'] = label[p.name]

# weight check: a wing bone that mostly drives body vertices (UniRig sometimes gives the
# shoulder a big chunk of chest) must not flap, or the torso gets dragged along
skm = meshes[0] if meshes else None
if skm is not None:
    gi = {g.index: g.name for g in skm.vertex_groups}
    tot = {}; inbody = {}
    for v in skm.data.vertices:
        p = skm.matrix_world @ v.co
        isbody = abs(p.x - ctr.x) < half_w * 0.25 or p.z < mn.z + (mx.z - mn.z) * 0.3
        for g in v.groups:
            nm = gi.get(g.group)
            if g.weight > 0.3 and label.get(nm, '').startswith('wing'):
                tot[nm] = tot.get(nm, 0) + 1
                if isbody: inbody[nm] = inbody.get(nm, 0) + 1
    for nm, t in tot.items():
        if inbody.get(nm, 0) / t > 0.4:
            print("DEMOTE_WING_BONE", nm, label[nm], t, inbody.get(nm, 0))
            label[nm] = 'body'

# depth of each bone inside its chain family (for phase lag)
def depth_in(n, kinds):
    d = 0; b = B[n]
    while b.parent is not None and label.get(b.parent.name) in kinds:
        d += 1; b = b.parent
    return d

# ---- helpers ----
def rot_arm(pb, axis_arm, ang):
    """rotation about an armature-space axis, expressed in bone-local pose space"""
    m = pb.bone.matrix_local.to_3x3().inverted()
    ax = (m @ (W3i @ axis_arm)).normalized()
    return Quaternion(ax, ang)

for pb in arm.pose.bones:
    pb.rotation_mode = 'QUATERNION'

scene = bpy.context.scene
scene.render.fps = 30

def make_action(name, frames, pose_fn):
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm.animation_data_create(); arm.animation_data.action = act
    for f in range(frames + 1):
        t = f / frames  # 0..1 loop phase
        for pb in arm.pose.bones:
            pb.rotation_quaternion = Quaternion()
            pb.location = Vector()
        pose_fn(t)
        for pb in arm.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=f + 1)
            if pb.parent is None:
                pb.keyframe_insert("location", frame=f + 1)
    # every frame is keyed and export samples them, so interpolation does not matter
    return act

TAU = 2 * math.pi
roots_pb = [arm.pose.bones[r] for r in roots]

def wing_sign(n):
    return 1 if label[n] == 'wing_R' else -1

def idle(t):
    w = TAU * t
    for pb in arm.pose.bones:
        k = label.get(pb.name); n = pb.name
        if k == 'neck':
            dd = depth_in(n, {'neck'})
            q = rot_arm(pb, side_ax, math.radians(2.5) * math.sin(w + dd * 0.4)) @ \
                rot_arm(pb, up, math.radians(3) * math.sin(w * 1 + 1.3 + dd * 0.3))
            pb.rotation_quaternion = q
        elif k == 'tail':
            dd = depth_in(n, {'tail'})
            pb.rotation_quaternion = rot_arm(pb, up, math.radians(4 + dd * 0.6) * math.sin(w - dd * 0.55))
        elif k and k.startswith('wing'):
            dd = depth_in(n, {'wing_L', 'wing_R'})
            amp = math.radians(4 if dd == 0 else 2)
            pb.rotation_quaternion = rot_arm(pb, fwd, wing_sign(n) * amp * math.sin(w - dd * 0.5))
    for r in roots_pb:  # breathing bob
        r.location = r.bone.matrix_local.to_3x3().inverted() @ (W3i @ Vector((0, 0, size * 0.004 * math.sin(w))))

def flap(t):
    w = TAU * t
    for pb in arm.pose.bones:
        k = label.get(pb.name); n = pb.name
        if k and k.startswith('wing'):
            dd = depth_in(n, {'wing_L', 'wing_R'})
            amp = math.radians(38 if dd == 0 else 16 / (1 + 0.3 * dd))
            ang = amp * math.sin(w - dd * 0.45)
            # main up/down about forward axis + slight sweep back on downstroke
            q = rot_arm(pb, fwd, wing_sign(n) * ang)
            if dd == 0:
                q = q @ rot_arm(pb, up, wing_sign(n) * math.radians(8) * math.sin(w + 1.2))
            pb.rotation_quaternion = q
        elif k == 'tail':
            dd = depth_in(n, {'tail'})
            pb.rotation_quaternion = rot_arm(pb, side_ax, math.radians(3 + dd * 0.4) * math.sin(w - dd * 0.5 + math.pi))
        elif k == 'neck':
            dd = depth_in(n, {'neck'})
            pb.rotation_quaternion = rot_arm(pb, side_ax, math.radians(3) * math.sin(w + math.pi + dd * 0.3))
        elif k == 'leg':
            dd = depth_in(n, {'leg'})
            if dd == 0:  # tuck legs back a little while flying
                pb.rotation_quaternion = rot_arm(pb, side_ax, math.radians(-12))
    for r in roots_pb:  # body rises on downstroke
        r.location = r.bone.matrix_local.to_3x3().inverted() @ (W3i @ Vector((0, 0, -size * 0.02 * math.sin(w))))

make_action("idle", 90, idle)     # 3 s loop
make_action("flap", 30, flap)     # 1 s loop
arm.animation_data.action = None

counts = {}
for n, k in label.items():
    counts[k] = counts.get(k, 0) + 1
json.dump(dict(bones=len(B), chains=len(chains), counts=counts,
               chain_kinds=[(c['kind'], len(c['bones'])) for c in info]), open(rep, 'w'), ensure_ascii=False, indent=1)
print("COUNTS", counts)
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', export_animation_mode='ACTIONS',
                          export_force_sampling=True, export_frame_range=False)
print("ANIM_DONE")
