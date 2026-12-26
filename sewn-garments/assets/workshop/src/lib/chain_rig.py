"""
chain_rig.py — 可复用的「挂件骨骼链」工具（猫耳 / 尾巴 / 马尾 / 呆毛 …）

在后台 Blender 里 import 这个模块即可（Blender 5.x）：

    import sys; sys.path.insert(0, "<这个文件夹>")
    import chain_rig as cr

主要函数
--------
surface_point(meshes, origin, direction)      往角色身上打射线，找表面点和法线
make_tapered_mesh(name, base, axis, side, ...) 生成一根直的锥形/扁锥形网格（耳朵、发片）
bezier / resample / make_tube_along           沿曲线生成渐细的管子（下垂的尾巴、马尾），骨骼链按同一条曲线等分
add_bone_chain(arm, parent, names, points)    在已有骨架里加一条骨骼链，根骨父级指定的骨头
bind_auto_weights(mesh, arm, bone_names)      只对这条链做自动权重（其它骨头暂时关掉 deform）
setup_damped_track(arm, chain, ...)           方案 A：阻尼追踪约束（无需烘焙，实时）
bake_spring(arm, chains, frames, ...)         方案 B：自己算弹簧骨骼，烘焙成关键帧
bake_for_export(arm, frames)                  把 NLA+约束+关键帧 视觉烘焙成一条动作，供 GLB 导出

坐标约定：所有输入点都用世界坐标，函数内部换算到骨架空间（Mixamo 骨架缩放 0.01 也没问题）。
"""
import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion


# ---------------------------------------------------------------- helpers
def _deselect_all():
    for o in bpy.context.view_layer.objects:
        o.select_set(False)


def _activate(obj):
    _deselect_all()
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def ensure_object_mode():
    o = bpy.context.view_layer.objects.active
    if o and o.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def mirror_x(v, cx=0.0):
    return Vector((2 * cx - v.x, v.y, v.z))


def surface_point(meshes, origin, direction):
    """射线打到 meshes（取变形后的网格）上，返回 (世界坐标点, 世界法线) 或 None。"""
    dg = bpy.context.evaluated_depsgraph_get()
    best = None
    for m in meshes:
        inv = m.matrix_world.inverted()
        o = inv @ origin
        d = (inv.to_3x3() @ direction).normalized()
        ok, loc, nor, _ = m.ray_cast(o, d, depsgraph=dg)
        if not ok:
            continue
        w = m.matrix_world @ loc
        n = (inv.transposed().to_3x3() @ nor).normalized()
        dist = (w - origin).length
        if best is None or dist < best[0]:
            best = (dist, w, n)
    return None if best is None else (best[1], best[2])


# ---------------------------------------------------------------- mesh
def make_tapered_mesh(name, base, axis, side, length, width, depth,
                      segments=4, ring_verts=10, sink=0.0, taper_pow=0.85,
                      cup=0.45, tip_bend=0.0, materials=None, inner_mat_index=None):
    """扁锥形网格：底面在 base，沿 axis 长 length，宽 width（沿 side）、厚 depth。
    segments 段数（建议 ≥ 骨骼数+1，方便弯）；sink 让底部往里多埋一截，防止和身体之间露缝；
    cup 让正面凹进去一点（猫耳内侧）；tip_bend 让尖端往后弯一点（弧度）。
    inner_mat_index：正面（朝 front 方向）的面用这个材质槽。返回 Object。"""
    z = axis.normalized()
    x = (side - z * side.dot(z)).normalized()
    y = x.cross(z)                       # y = 正面方向（x=右, z=上 时 y 朝前 -Y；猫耳内侧）
    bm = bmesh.new()
    rings = []
    ts = [-sink / length] + [k / segments for k in range(segments)]
    for t in ts:
        tt = max(t, 0.0)
        s = (1.0 - tt) ** taper_pow
        c = base + z * (length * t) - y * (tip_bend * length * tt * tt)
        ring = []
        for i in range(ring_verts):
            a = 2 * math.pi * i / ring_verts
            px = math.cos(a) * width * 0.5 * s
            py = math.sin(a) * depth * 0.5 * s
            if py > 0:                     # 正面压扁，像凹进去的耳廓
                py *= (1.0 - cup)
            ring.append(bm.verts.new(c + x * px + y * py))
        rings.append(ring)
    tip = bm.verts.new(base + z * length - y * (tip_bend * length))
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(ring_verts):
            j = (i + 1) % ring_verts
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    last = rings[-1]
    for i in range(ring_verts):
        bm.faces.new((last[i], last[(i + 1) % ring_verts], tip))
    bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    if materials:
        for m in materials:
            me.materials.append(m)
        if inner_mat_index is not None:
            for p in me.polygons:
                if p.normal.dot(y) > 0.55:
                    p.material_index = inner_mat_index
    return obj


def bezier(p0, p1, p2, p3, n=64):
    """三次贝塞尔曲线上的 n+1 个点（世界坐标）。"""
    out = []
    for i in range(n + 1):
        t = i / n
        a = 1 - t
        out.append(p0 * a ** 3 + p1 * 3 * a * a * t + p2 * 3 * a * t * t + p3 * t ** 3)
    return out


def resample(path, n):
    """把折线按弧长等分成 n 段，返回 n+1 个点。骨骼链和网格环都用它，保证骨头贴着网格中心线。"""
    seg = [(path[i + 1] - path[i]).length for i in range(len(path) - 1)]
    total = sum(seg)
    out, acc, k = [path[0].copy()], 0.0, 0
    for i in range(1, n):
        target = total * i / n
        while acc + seg[k] < target:
            acc += seg[k]
            k += 1
        out.append(path[k].lerp(path[k + 1], (target - acc) / seg[k]))
    out.append(path[-1].copy())
    return out


def make_tube_along(name, path, side, width, depth, rings=16, ring_verts=10, sink=0.0,
                    taper_pow=0.6, tip_scale=0.18, materials=None):
    """沿一条曲线（path：世界坐标点列）生成渐细的管子：尾巴、马尾、触手。
    side 决定截面的“宽度”方向；tip_scale 让尖端留一点粗细（圆头，不是针尖）。"""
    pts = resample(path, rings)
    t0 = (pts[1] - pts[0]).normalized()
    pts = [pts[0] - t0 * sink] + pts
    us = [0.0] + [i / rings for i in range(rings + 1)]
    bm = bmesh.new()
    rings_v = []
    for i, (c, u) in enumerate(zip(pts, us)):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        x = (side - t * side.dot(t)).normalized()
        y = t.cross(x)
        sc = max(tip_scale, (1.0 - u) ** taper_pow)
        ring = []
        for k in range(ring_verts):
            a = 2 * math.pi * k / ring_verts
            ring.append(bm.verts.new(c + x * math.cos(a) * width * 0.5 * sc + y * math.sin(a) * depth * 0.5 * sc))
        rings_v.append(ring)
    t_end = (pts[-1] - pts[-2]).normalized()
    tip = bm.verts.new(pts[-1] + t_end * width * 0.5 * tip_scale)
    for r0, r1 in zip(rings_v, rings_v[1:]):
        for k in range(ring_verts):
            j = (k + 1) % ring_verts
            bm.faces.new((r0[k], r0[j], r1[j], r1[k]))
    last = rings_v[-1]
    for k in range(ring_verts):
        bm.faces.new((last[k], last[(k + 1) % ring_verts], tip))
    bm.faces.new(list(reversed(rings_v[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    for m in materials or []:
        me.materials.append(m)
    return obj


# ---------------------------------------------------------------- bones
def add_bone_chain(arm, parent_name, names, points_world, roll_up_world=Vector((0, 0, 1))):
    """在骨架 arm 里加一条链：len(points)=len(names)+1，第 i 根骨头从 points[i] 到 points[i+1]。
    第一根的父级是 parent_name（不相连，保留偏移），后面依次相连。"""
    ensure_object_mode()
    _activate(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    inv = arm.matrix_world.inverted()
    up = (inv.to_3x3() @ roll_up_world).normalized()
    eb = arm.data.edit_bones
    prev = eb[parent_name]
    for i, n in enumerate(names):
        b = eb.new(n)
        b.head = inv @ points_world[i]
        b.tail = inv @ points_world[i + 1]
        b.align_roll(up)
        b.parent = prev
        b.use_connect = i > 0
        b.use_deform = True
        prev = b
    bpy.ops.object.mode_set(mode="OBJECT")


def subdivide_points(a, b, n):
    return [a.lerp(b, i / n) for i in range(n + 1)]


def bind_auto_weights(mesh, arm, bone_names):
    """自动权重，只考虑 bone_names 里的骨头。失败时退回按距离算的权重。"""
    ensure_object_mode()
    saved = {b.name: b.use_deform for b in arm.data.bones}
    for b in arm.data.bones:
        b.use_deform = b.name in bone_names
    _deselect_all()
    mesh.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    ok = True
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    except RuntimeError as e:
        print("auto weights failed:", e)
        ok = False
    for b in arm.data.bones:
        b.use_deform = saved.get(b.name, b.use_deform) if b.name not in bone_names else True
    # 检查：每个顶点都要有权重
    unweighted = [v.index for v in mesh.data.vertices
                  if sum(g.weight for g in v.groups) < 1e-4]
    if not ok or unweighted:
        print(f"{mesh.name}: {len(unweighted)} verts unweighted -> distance weights")
        _distance_weights(mesh, arm, bone_names)
        if mesh.parent != arm:
            mw = mesh.matrix_world.copy()
            mesh.parent = arm
            mesh.matrix_world = mw
        if not any(m.type == "ARMATURE" for m in mesh.modifiers):
            mod = mesh.modifiers.new("Armature", "ARMATURE")
            mod.object = arm
    return ok and not unweighted


def _distance_weights(mesh, arm, bone_names, falloff=1.5):
    segs = []
    for n in bone_names:
        b = arm.data.bones[n]
        segs.append((n, arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local))
    for n, _, _ in segs:
        vg = mesh.vertex_groups.get(n) or mesh.vertex_groups.new(name=n)
        vg.remove(range(len(mesh.data.vertices)))
    for v in mesh.data.vertices:
        p = mesh.matrix_world @ v.co
        ws = []
        for n, a, b in segs:
            ab = b - a
            t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
            d = (a + ab * t - p).length + 1e-5
            ws.append(1.0 / d ** falloff)
        s = sum(ws)
        for (n, _, _), w in zip(segs, ws):
            mesh.vertex_groups[n].add([v.index], w / s, "REPLACE")


# ---------------------------------------------------------------- variant A: damped track
def setup_damped_track(arm, chain, follow_bone, tip_world, lag=0.6,
                       influences=(0.35, 0.8, 1.0), target_name=None, bind_frame=None):
    """方案 A（视频做法的思路）：给链上每根骨头加 Damped Track，指向一个目标骨。
    目标骨有两份：
      <tgt>.follow  —— 父级 follow_bone（头），永远在耳尖正上方；
      <tgt>         —— 不挂父级（只跟着整个骨架物体走），用 Copy Location 以 (1-lag) 的力度跟随 .follow。
    于是头上下颠、左右转的时候，目标只跟过去一部分，耳朵就会「往回指」一点，看起来像被甩在后面。
    bind_frame：在这一帧的姿势下让两个目标重合（否则动作的待机姿势和 T-pose 不一样，耳朵会一直歪着）。
    注意：约束是逐帧无状态的，所以只有「同相位的滞后」，没有惯性回弹。"""
    ensure_object_mode()
    tgt = target_name or (chain[0].rsplit(".", 1)[0] + ".tgt")
    inv = arm.matrix_world.inverted()
    tip_rest = inv @ tip_world
    anchor = tip_rest
    if bind_frame is not None:
        bpy.context.scene.frame_set(bind_frame)
        bpy.context.view_layer.update()
        hb = arm.data.bones[follow_bone]
        anchor = arm.pose.bones[follow_bone].matrix @ hb.matrix_local.inverted() @ tip_rest
    _activate(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    up = Vector((0, 0, 1)) * (eb[chain[-1]].length * 0.4)
    for nm, parent, pos in ((tgt + ".follow", eb[follow_bone], tip_rest), (tgt, None, anchor)):
        b = eb.new(nm)
        b.head = pos
        b.tail = pos + up
        b.parent = parent
        b.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    pb_t = arm.pose.bones[tgt]
    c = pb_t.constraints.new("COPY_LOCATION")
    c.target = arm
    c.subtarget = tgt + ".follow"
    c.influence = 1.0 - lag
    for name, inf in zip(chain, influences):
        c = arm.pose.bones[name].constraints.new("DAMPED_TRACK")
        c.target = arm
        c.subtarget = tgt
        c.track_axis = "TRACK_Y"
        c.influence = inf
    return tgt


# ---------------------------------------------------------------- variant B: spring bones
class SpringChain:
    """一条弹簧链的参数。stiffness 每个关节一个（0~1，越大越硬、越贴回原形）。"""

    def __init__(self, bones, stiffness=(0.35, 0.18, 0.10), damping=0.12,
                 gravity=0.0, collider_bone=None, collider_center=None, collider_radius=None,
                 max_angle=None, side_give=1.0, capsules=None, collision_absorb=0.0):
        self.bones = list(bones)
        self.stiffness = list(stiffness)
        self.damping = damping
        self.gravity = gravity                  # m/s²（往 -Z），耳朵一般 0~2，尾巴/头发 5~9.8
        self.collider_bone = collider_bone      # 用哪根骨头带着碰撞球（一般就是头）
        self.collider_center = collider_center  # 碰撞球心（世界坐标，静止姿势下）
        self.collider_radius = collider_radius  # None = 自动：比所有关节离球心最近的距离小一点
        self.max_angle = max_angle              # 每个关节最多弯多少度（相对上一节 / 根节相对静止方向），None=不限
        self.side_give = side_give              # 沿骨头 X 轴（扁耳朵的宽度方向）的偏移保留多少：1=各向同性，
                                                # 0.3=主要前后弯、少左右扭，扁平的耳朵/发片更自然
        self.collision_absorb = collision_absorb  # 0=碰撞推开时带速度（会被弹开），1=只挪开不给速度
        self.capsules = capsules or []          # [(骨头名, 半径米)]：沿这根骨头（head→tail）的胶囊碰撞体，
                                                # 比如尾巴要躲开往后踢的小腿和脚


def bake_spring(arm, chains, frame_start, frame_end, substeps=4, warmup=30):
    """方案 B：Verlet 弹簧骨骼。每帧：
       1) 关节的「目标位置」= 父骨（链根的父级）当前姿势 × 静止时的相对位置
       2) 粒子带惯性（verlet）+ 弹簧拉回目标 + 阻尼 + 重力
       3) 保持骨长 + 推出碰撞球
       4) 把关节位置换成骨骼旋转，插关键帧（rotation_quaternion）
    结果是普通关键帧，可以直接导出 GLB。"""
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    dt = 1.0 / fps / substeps
    mw = arm.matrix_world
    states = []
    sc.frame_set(frame_start)
    bpy.context.view_layer.update()
    for ch in chains:
        for n in ch.bones:
            pb = arm.pose.bones[n]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion()
        root = arm.data.bones[ch.bones[0]]
        parent = root.parent.name
        par_rest = root.parent.matrix_local
        # 静止时各关节在父骨空间的位置
        joints_arm = [root.head_local] + [arm.data.bones[n].tail_local for n in ch.bones]
        local = [par_rest.inverted() @ j for j in joints_arm]
        col = None
        if ch.collider_center is not None:
            cb = ch.collider_bone or parent
            cb_rest = arm.data.bones[cb].matrix_local
            c_local = cb_rest.inverted() @ (mw.inverted() @ ch.collider_center)
            r = ch.collider_radius
            if r is None:
                c_arm = mw.inverted() @ ch.collider_center
                r = min((j - c_arm).length for j in joints_arm[1:]) * 0.97
            else:
                r = r / mw.to_scale()[0]
            col = (cb, c_local, r)
        x_local = (par_rest.inverted().to_3x3() @ root.matrix_local.to_3x3().col[0]).normalized()
        states.append(dict(ch=ch, parent=parent, local=local, col=col, pos=None, prev=None,
                           x_local=x_local))

    def targets(st):
        pm = arm.pose.bones[st["parent"]].matrix
        return [pm @ p for p in st["local"]]

    scale = mw.to_scale()[0]
    g_arm = Vector((0, 0, -1)) * (1.0 / scale)    # 重力换算到骨架空间单位

    def push_out_capsules(ch, p0, p):
        """把线段 p0→p（p0 是上一个关节，当作不动）推出胶囊：沿线段取几个点，
        哪个点钻进胶囊，就按杠杆比例把 p 往外推。返回新的 p。"""
        for bn, r in ch.capsules:
            pb = arm.pose.bones[bn]
            a, b = pb.head, pb.tail
            ab = b - a
            rr = r / scale
            for s_ in (0.25, 0.5, 0.75, 1.0):
                x = p0.lerp(p, s_)
                t = max(0.0, min(1.0, (x - a).dot(ab) / ab.length_squared))
                q = a + ab * t
                off = x - q
                if off.length < rr:
                    n = off.normalized() if off.length > 1e-9 else Vector((0, 1, 0))
                    p = p + n * ((rr - off.length) * min(1.0 / s_, 2.0))
        return p

    def step(st):
        ch = st["ch"]
        T = targets(st)
        if st["pos"] is None:
            st["pos"] = [t.copy() for t in T]
            st["prev"] = [t.copy() for t in T]
        lengths = [(T[i + 1] - T[i]).length for i in range(len(T) - 1)]
        # 父骨在这一帧的位移按子步插值，避免一帧跳太远
        T0_old = st.get("T_prev") or T
        st["T_prev"] = [t.copy() for t in T]
        for s in range(1, substeps + 1):
            a = s / substeps
            Ts = [t0.lerp(t1, a) for t0, t1 in zip(T0_old, T)]
            pos, prev = st["pos"], st["prev"]
            pos[0] = Ts[0].copy()
            prev[0] = Ts[0].copy()
            for i in range(1, len(pos)):
                v = (pos[i] - prev[i]) * (1.0 - ch.damping)
                prev[i] = pos[i].copy()
                k = ch.stiffness[min(i - 1, len(ch.stiffness) - 1)]
                pos[i] = pos[i] + v + (Ts[i] - pos[i]) * k + g_arm * ch.gravity * dt * dt
            if ch.side_give < 1.0:
                xa = (arm.pose.bones[st["parent"]].matrix.to_3x3() @ st["x_local"]).normalized()
                for i in range(1, len(pos)):
                    dev = pos[i] - Ts[i]
                    pos[i] -= xa * dev.dot(xa) * (1.0 - ch.side_give)
            for i in range(1, len(pos)):
                d = pos[i] - pos[i - 1]
                if ch.max_angle:
                    ref = (Ts[1] - Ts[0]) if i == 1 else (pos[i - 1] - pos[i - 2])
                    lim = math.radians(ch.max_angle[min(i - 1, len(ch.max_angle) - 1)])
                    q = ref.normalized().rotation_difference(d.normalized())
                    if q.angle > lim:
                        d = Quaternion(q.axis, lim) @ ref.normalized()
                pos[i] = pos[i - 1] + d.normalized() * lengths[i - 1]
                if ch.capsules:
                    before = pos[i].copy()
                    pos[i] = push_out_capsules(ch, pos[i - 1], pos[i])
                    d = pos[i] - pos[i - 1]
                    pos[i] = pos[i - 1] + d.normalized() * lengths[i - 1]
                    # 推开的位移同步加到上一帧位置上：只“挪开”，不给速度，避免被脚踢飞
                    prev[i] += (pos[i] - before) * ch.collision_absorb
                if st["col"]:
                    cb, c_local, r = st["col"]
                    c = arm.pose.bones[cb].matrix @ c_local
                    off = pos[i] - c
                    if off.length < r:
                        pos[i] = c + off.normalized() * r
                        d = pos[i] - pos[i - 1]
                        pos[i] = pos[i - 1] + d.normalized() * lengths[i - 1]

    def apply(st, f):
        bpy.context.view_layer.update()
        for i, n in enumerate(st["ch"].bones):
            pb = arm.pose.bones[n]
            pb.rotation_quaternion = Quaternion()
            bpy.context.view_layer.update()
            M = pb.matrix.copy()
            head = M.translation
            cur = M.col[1].xyz.normalized()
            want = (st["pos"][i + 1] - head).normalized()
            q = cur.rotation_difference(want)
            R = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head)
            pb.matrix = R @ M
            pb.keyframe_insert("rotation_quaternion", frame=f, group=n)

    # 预热：在第一帧原地跑几步，让重力下垂先稳定
    for _ in range(warmup):
        for st in states:
            st["T_prev"] = None
            step(st)
    for f in range(frame_start, frame_end + 1):
        sc.frame_set(f)
        for st in states:
            step(st)
            apply(st, f)
    sc.frame_set(frame_start)


# ---------------------------------------------------------------- export
def bake_for_export(arm, frame_start, frame_end, action_name="baked"):
    """把 NLA 叠加 + 约束 + 关键帧，按帧视觉烘焙成一条新动作，然后清掉 NLA 和约束。"""
    ensure_object_mode()
    _activate(arm)
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:          # Blender 5：选择状态在 PoseBone 上
        if hasattr(pb, "select"):
            pb.select = True
        else:
            pb.bone.select = True
    bpy.ops.nla.bake(frame_start=frame_start, frame_end=frame_end, step=1,
                     only_selected=False, visual_keying=True, clear_constraints=True,
                     clear_parents=False, use_current_action=False,
                     bake_types={"POSE", "OBJECT"})
    bpy.ops.object.mode_set(mode="OBJECT")
    ad = arm.animation_data
    act = ad.action
    act.name = action_name
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    return act
