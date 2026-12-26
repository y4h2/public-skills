"""
brc.py — 公共小工具（后台 Blender 5.x）。每个 recipe 开头：

    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
    import brc

参数约定：命令行 `-- key=value key2=value2`，用 brc.args(defaults) 读，类型跟着默认值走。
"""
import os
import re
import sys
import math
import bpy
from mathutils import Vector

XBOT = os.environ.get("XBOT", "")          # three.js 示例里的 Xbot.glb；没设就必须自己传 glb=
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RENDERS = os.path.join(SKILL, "renders")


# ---------------------------------------------------------------- args
def args(defaults):
    """`-- key=value ...` → dict，按 defaults 的类型转换。未知 key 也收下（字符串）。"""
    raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = dict(defaults)
    for a in raw:
        if "=" not in a:
            continue
        k, v = a.split("=", 1)
        d = defaults.get(k)
        if isinstance(d, bool):
            out[k] = v.lower() in ("1", "true", "yes", "on")
        elif isinstance(d, int):
            out[k] = int(v)
        elif isinstance(d, float):
            out[k] = float(v)
        else:
            out[k] = v
    print("[args]", out)
    return out


# ---------------------------------------------------------------- scene
def reset_scene():
    """空场景（不读用户 startup 的默认立方体/灯/相机，也不碰偏好设置）。"""
    bpy.ops.wm.read_homefile(use_empty=True)
    return bpy.context.scene


def import_model(path):
    """导入 .glb/.gltf/.fbx/.obj，返回 (armature 或 None, [meshes], {动作名: action})。
    会删掉 Mixamo GLB 里多出来的无父级 Icosphere。"""
    before_o, before_a = set(bpy.data.objects), set(bpy.data.actions)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    else:
        raise ValueError("unsupported " + ext)
    new = [o for o in bpy.data.objects if o not in before_o]
    for o in list(new):
        if o.type == "MESH" and o.parent is None and o.name.startswith("Icosphere"):
            bpy.data.objects.remove(o, do_unlink=True)
            new.remove(o)
    arm = next((o for o in new if o.type == "ARMATURE"), None)
    meshes = [o for o in new if o.type == "MESH"]
    # 同一个文件导入第二次时动作会叫 run.001：按去掉 .001 后缀的名字做 key，两种名字都能查到
    acts = {}
    for a in bpy.data.actions:
        if a not in before_a:
            acts[a.name] = a
            acts.setdefault(re.sub(r"\.\d{3}$", "", a.name), a)
    return arm, meshes, acts


def fcurves(action):
    """Blender 5：动作的 fcurves 在 layers → strips → channelbags 里。"""
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    yield fc


def assign_action(obj, action):
    """把动作挂到物体上（Blender 5 还要指定 action slot）。"""
    ad = obj.animation_data or obj.animation_data_create()
    ad.action = action
    if hasattr(ad, "action_slot") and action.slots and ad.action_slot is None:
        ad.action_slot = action.slots[0]
    return ad


def loop_action_nla(obj, action, frame_start, frame_end, track="loop"):
    """用 NLA 把一个动作循环铺满 [frame_start, frame_end]。"""
    ad = obj.animation_data or obj.animation_data_create()
    ad.action = None
    t = ad.nla_tracks.new()
    t.name = track
    s = t.strips.new(action.name, frame_start, action)
    length = max(action.frame_range[1] - action.frame_range[0], 1)
    s.repeat = (frame_end - frame_start) / length + 1
    return s


def deselect_all():
    for o in bpy.context.view_layer.objects:
        o.select_set(False)


def activate(obj, select=()):
    deselect_all()
    for o in select:
        o.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def bbox_world(objs, depsgraph=True):
    """一组物体（按变形后的网格）的世界包围盒 (min, max)。"""
    dg = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for o in objs:
        if o.type != "MESH":
            continue
        ev = o.evaluated_get(dg) if depsgraph else o
        for c in ev.bound_box:
            p = ev.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, p))
            hi = Vector(map(max, hi, p))
    return lo, hi


# ---------------------------------------------------------------- materials
def simple_mat(name, rgba, rough=0.6, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = rgba
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return m


def set_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


# ---------------------------------------------------------------- render
def set_engine(sc, want):
    """want: 'EEVEE' | 'WORKBENCH' | 'CYCLES'。枚举名会变，所以挨个试。"""
    cands = {"EEVEE": ["BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"],
             "WORKBENCH": ["BLENDER_WORKBENCH"],
             "CYCLES": ["CYCLES"]}[want]
    for c in cands:
        try:
            sc.render.engine = c
            return c
        except TypeError:
            pass
    raise RuntimeError("no engine " + want)


def setup_render(sc, engine="EEVEE", res=(960, 960), samples=32, transparent=False,
                 view="Standard"):
    set_engine(sc, engine)
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    try:
        sc.view_settings.view_transform = view
    except TypeError:
        pass
    if engine == "EEVEE":
        try:
            sc.eevee.taa_render_samples = samples
        except AttributeError:
            pass
    if engine == "CYCLES":
        sc.cycles.samples = samples
        sc.cycles.device = "GPU"
    return sc


def world_color(sc, rgb=(0.05, 0.05, 0.06), strength=1.0, camera_rgb=None):
    """环境光颜色/强度。camera_rgb：相机直接看到的背景色（纯色背景），不影响打在角色上的环境光。
    做法（学自 知知呜Blender《在Blender中给模型设置纯色背景》）：
        背景(环境光) ─┐
                      混合着色器 → 世界输出
        背景(纯色)  ─┘   系数 = 光程「是摄像机射线」"""
    w = sc.world or bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_WORLD" and n.type != "BACKGROUND":
            nt.nodes.remove(n)
    bgs = [n for n in nt.nodes if n.type == "BACKGROUND"]
    for n in bgs[1:]:
        nt.nodes.remove(n)
    bg = bgs[0] if bgs else nt.nodes.new("ShaderNodeBackground")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    bg.inputs[0].default_value = (*rgb, 1)
    bg.inputs[1].default_value = strength
    if camera_rgb is None:
        nt.links.new(bg.outputs[0], out.inputs["Surface"])
        return w
    cam_bg = nt.nodes.new("ShaderNodeBackground")
    cam_bg.inputs[0].default_value = (*camera_rgb, 1)
    cam_bg.inputs[1].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg.outputs[0], mix.inputs[1])
    nt.links.new(cam_bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return w


def look_at(obj, target):
    d = (Vector(target) - obj.location)
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def camera_fit(sc, objs, direction=(0.6, -1.0, 0.25), lens=50, margin=1.15, name="Cam"):
    """相机从 direction 方向看过来，自动拉到能装下 objs 的距离。返回 (cam, center, radius)。"""
    lo, hi = bbox_world(objs)
    center = (lo + hi) / 2
    radius = (hi - lo).length / 2
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cam = bpy.data.objects.new(name, cd)
    sc.collection.objects.link(cam)
    fov = 2 * math.atan(cd.sensor_width / 2 / lens)
    aspect = sc.render.resolution_x / sc.render.resolution_y
    if aspect < 1:
        fov *= aspect
    dist = radius * margin / math.sin(fov / 2)
    d = Vector(direction).normalized()
    cam.location = center + d * dist
    look_at(cam, center)
    sc.camera = cam
    return cam, center, radius


def three_point(sc, center, radius, key=150.0, warm=(1.0, 0.92, 0.82), cool=(0.75, 0.85, 1.0),
                facing=Vector((0, -1, 0))):
    """三点布光：主光（前侧上 45°，暖，面光大）、补光（另一侧，冷，主光 1/3）、
    轮廓光（背后上方，勾出肩膀和头发边）。灯的功率按 radius² 缩放，换尺寸不用重调。
    facing = 角色朝向（Mixamo/glTF 导入后朝 -Y）。"""
    f = Vector(facing).normalized()
    side = f.cross(Vector((0, 0, 1))).normalized()
    s = (radius / 1.0) ** 2
    spec = [
        ("Key", f * 1.0 + side * -1.0 + Vector((0, 0, 1.1)), key * s, warm, 2.0),
        ("Fill", f * 1.2 + side * 1.3 + Vector((0, 0, 0.3)), key * 0.33 * s, cool, 3.0),
        ("Rim", -f * 1.4 + side * 0.4 + Vector((0, 0, 1.3)), key * 1.2 * s, (1, 1, 1), 1.0),
    ]
    out = []
    for name, d, power, col, size in spec:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = power
        ld.color = col
        ld.size = size * radius
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = center + d.normalized() * radius * 3.2
        look_at(lo, center)
        out.append(lo)
    return out


def render_still(path):
    sc = bpy.context.scene
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("[render]", path)
    return path


def render_frames(frames, pattern):
    """pattern 里用 {f:04d}；返回文件列表。"""
    sc = bpy.context.scene
    out = []
    for f in frames:
        sc.frame_set(f)
        out.append(render_still(pattern.format(f=f)))
    return out


def ground(size=20, rgba=(0.5, 0.5, 0.52, 1), z=0.0, name="Ground"):
    me = bpy.data.meshes.new(name)
    h = size / 2
    me.from_pydata([(-h, -h, z), (h, -h, z), (h, h, z), (-h, h, z)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    set_mat(ob, simple_mat(name + "Mat", rgba, rough=0.9))
    return ob
