"""
sewn_garment.py — 裁片缝合做衣服（Marvelous Designer 的思路，全用 Blender 自带布料），T 恤塞进圆裙里，穿着跑步。

    B=/Applications/Blender.app/Contents/MacOS/Blender
    $B -b --python sewn_garment.py -- anim=run frames=96 gif=1 views=front,side,back out=/abs/dir
    $B -b --python sewn_garment.py -- stage=1 out=/abs/dir      # 只缝合，出 A 字姿势验证图
    调试：rframes=1,24,60 只渲这几帧；close=1 镜头只框 T 恤；hide_skirt=1 不渲裙子

网上的版型（GarmentCode JSON，MIT，样例在 assets/garmentcode/；GarmentCodeData 的 11.5 万件是同一格式，CC BY 4.0 要署名，没试过）：
    … -- pattern=hoody_mean sleeves=shirt_mean skirt=0 lengthen=0.17 hood_z=0.8 shirt_bend=1 settle=90 \\
         print=/abs/图案.png print_w=0.30 print_top=0.05 cloth_color=0.03,0.05,0.10 close=1 gif=1 gif_step=2 views=front,back   # 印花连帽衫
    … -- pattern=shirt_mean skirt=0 lengthen=0.18 shirt_bend=6 settle=90 stripes=0.035 cloth_color=0.80,0.74,0.62 accent=0.03,0.10,0.22  # 条纹 T 恤
  读取在 lib/gc_pattern.py：比例按肩点对 sp_x 自动算（fit= 手动）；lengthen 只加长腋下以下；左右身片的直中缝自动并成一整片；
  sleeves= 从另一份版型借袖子（两边袖窿差几毫米到 1 cm，缝的时候自动吃掉）；hood_z 压矮帽子。UV = 裁片平面，
  输出 pattern_print.png（贴图）和 pattern_template.svg（带裁片轮廓的画图模板）。
  坑：没塞进裙子的上衣，跑步时身体摩擦要小（run_fric=0.1），摩擦 1 下摆会卡在腰上越缩越高；有帽子要开自碰撞；
      hood_z 太小（0.65）帽子会掉进衣服里；gif_step=2 时文件夹里会混进四个检查帧，拼动图前去掉。
  裤子 / 半裙（片名带 pant / skirt 的片按各自盖住的那段身体前后摆）：
    … -- pattern=js_mean_all keep=pant skirt=0 leg_apose=8 settle=60 waist_shrink=0.15 pants_top=1.02 pants_crotch=0.83   # 从连身裤取裤子
    … -- pattern=dress_pencil keep=skirt skirt=0 settle=80 waist_shrink=0.15 pants_top=1.03 fit=1.0 fit_z=1.0 shirt_bend=2 \
         cut=skirt cut_up=0.12 cut_flare=0.8                                                                               # 铅笔裙改 A 字半裙
    keep= 只留这些片（被丢掉的片相连的缝线去掉，那条边变成裤腰）；没有身片时裤腰对到 pants_top；
    裤子自动改立裆：裆以下对 X Bot 的裆到脚踝（pants_crotch→pants_hem），裆以上压到 pants_top−pants_crotch（GarmentCode 的立裆 34 cm，X Bot 只要 19）；
    waist_shrink 松紧腰（腰上 5 cm 缝的时候收紧）；leg_apose 缝的时候腿往外张，内缝才过得去；
    cut=片名 cut_up=下摆上移（米，负数加长） cut_flare=放摆倍数（臀围线以下才动，下摆两侧自动往上收成弧线）；close_slits=1 缝上侧开衩。
  坑（实测）：立裆太长，裤裆往下坠，把前腰拽成 U 形；松紧只管腰口不管这个。铅笔裙放摆不缝开衩 → 两侧散成尖角；
      平面裁片侧缝是一道折，布太硬（bend 10）下摆两侧支出翅膀，半裙用 shirt_bend=2。lengthen 改身片长度时，缝在下面的裙片 / 裤片要跟着挪（已自动），
      不然腰缝拉开 17 cm，整件被拽下去。
  连衣裙（dress_pencil 整件）没做成：无袖上身的肩带在 X Bot 上挂不住，缝的前 8 帧（还没开重力）整件就往下缩 15 cm，原因没查清。

做法：
  姿势   缝合在 A 字姿势（上臂往下 apose°）下做：先把所有骨头清回静止姿势（导入后骨头上留着动作某一帧），再转两根上臂。
  打版   按 X Bot 量的尺寸画 2D 轮廓（shirt_pattern）：身片 = 领口弧 + 肩线（领侧点到肩点 sp_x，斜 shoulder_slope°）
         + 袖窿弧（肩点到腋下点 ua_x，深 arm_depth）+ 侧缝 + 下摆；袖片 = 钟形袖山（定袖山高 cap_h，二分法解袖宽，
         使袖山弧长 = 袖窿 + cap_ease；cap_h=0 时反过来定 bicep 解袖山高）+ 袖底线 + 袖口（cuff_ratio × 袖宽）+ 袖中线。打印「pattern:」一行看肩宽、袖窿、袖山高、胸围、下摆。
  网格   轮廓边按弧长等分，内部铺交错网格点，约束 Delaunay（mathutils.geometry.delaunay_2d_cdt）剖成三角，
         再 join_triangles 并成四边形为主。缝线两边点数一样，一一配对成松散边。
  T 恤   前身片、后身片 + 4 片半袖（左右袖各前后两片，按 A 字转下去顺着胳膊摆），网格间距 2 cm。
         缝线：侧缝、肩线、袖窿↔袖山、袖中线、袖底线；下摆、袖口、领口不缝。开「缝合弹簧」，前 sew_frames 帧关重力。
  裙子   单片圆裙（flare° 圆台）。裙腰按每个方位角量的腰形（身体 + T 恤）+ 0.8 cm，不是圆环；往下加 lobes 个
         波浪（幅度 godet，往下变大）给褶起个头；压缩刚度 skirt_comp=2（布受压就该起褶，不该撑着）。
  顺序   tuck=1（默认，塞进去）：A 字缝 T 恤 → 回 T 字姿势，裙腰按 T 恤量、T 恤当碰撞体垂裙子 → 再回 A 字。
         tuck=0（盖在外面）：T 字垂裙子 → A 字在裙子外面缝 T 恤。
  焊接   缝线连起来的顶点（可能一串，用并查集）挪到平均位置焊成一个，删松散边。
  蒙皮   每个顶点在 A 字姿势身体上找最近面插值权重、沿衣服边平滑 3 次、留 4 根骨头；再逆蒙皮换回 T 字静止姿势坐标，
         挂骨架修改器后在 A 字姿势下正好还原缝好的形状。塞进裙子的那截（腰线以下）改成只跟 Hips 并钉住。
  第二段 NLA 下层是 A 字姿势轨道（K 两根上臂四元数），中间跑步片段影响力 0→1，最上层合并模式上臂外张 arm_out°；钉住领口/肩线一条 + 袖口一圈 + 塞进去的那截。

坑（实测，X Bot）：
  - 【最大的坑】在 T 字姿势缝、袖子和身片连成一片（和服袖）：胳膊一放下，腋下和后背全是多余的布，跑起来后背堆成一坨。
    要 A 字姿势 + 单独的袖片缝进袖窿（真 T 恤的裁法）。改参数（布更硬、少钉）都救不回来。
  - 按骨骼权重钉（Spine2/肩/上臂 = 1）：后背松出来的布抄到上臂权重被钉死，胳膊一动就拽皱。只按位置钉领口一条和袖口。
  - 塞进裙子不夹住：大腿一抬把下摆顶出裙腰，出来就被裙腰（碰撞体）挡在外面回不去，T 恤整件缩短 12 cm、露腰。
    塞进去那截跟 Hips 走并钉住（只夹一圈的话下面那截会翻到裙腰外面）；那截别太长（9 cm 会从裙子后面透出来，4 cm 正好）。
  - 盖在裙子外面：下摆搭在裙摆的斜面上，加长也下不去，只会堆在裙腰上。
  - 【版型的坑】身片用矩形：肩线一直缝到 x=0.26，比肩点（0.19）宽 7 cm，肩头支出两个尖（像垫肩）；袖窿是竖直线、
    袖片是矩形没有袖山，袖子像翅膀支着，后背从肩到腋下一道道斜拉痕。要按真 T 恤打版（肩线只到肩点、弧形袖窿、钟形袖山）。
  - 【衣服贴身】布太软（bend 1、质量 0.15 像薄针织）+ 松量太小（胸围只比身体大 11 cm）：衣服顺着胸、细腰、后背每个
    凹凸贴上去，像紧身衣。shirt_bend=10（棉 T 恤的挺度）+ 胸围 106 cm（比身体大 19 cm）：从胸口直着垂下去、跨过凹处。
  - 泡泡袖：定袖宽 38 cm 去解袖山高，解出 17.9 cm，袖山比肩头需要的长，多出来的布在肩头鼓一个包。
    A 字姿势、手臂往下的 T 恤要矮袖山：定 cap_h=0.11，袖宽解出来 49 cm（宽松 T 恤袖），肩线顺着滑进袖子。
  - 全三角网格在 Blender 布料里皱得像揉过的纸；CDT 之后并成四边形就平了。
  - 袖窿太浅（20 cm）：A 字姿势上臂内侧贴着躯干，腋下的缝过不去，缝完还张着 6 cm。24 cm 合上。
  - 布变硬、变宽后 T 恤垂得更长，塞进去的那截从裙子后面透出来：lift 跟着调，看打印的 shirt z 范围对 hem。
  - 下摆比胯窄会被胯顶上去（X Bot 腰关节是个大球）；收腰的 T 恤会卡在细腰上。T 恤做直筒（hem_x ≥ ua_x）。
  - 前后片要翻过肩膀才缝得上，会吃掉长度：裁片往下加长 lift，脚本打印 shirt z 范围，对着 hem 调。
  - 裙子要在 T 字姿势下垂：A 字姿势的手会把裙摆撑成桌布。
  - 圆裙 flare 50°（下摆周长 3 m）跑起来横着飞，35° + 质量 0.5 比较像。
  - 手穿进裙子：小臂和手单独做一个碰撞体（hand_col=1），摩擦 0（摩擦 1 会抓着裙摆往上带）；只在第二段加
    （缝合、垂裙时就有的话，裙子会垂短 4 cm）。光加碰撞还不够：Mixamo 跑步手在胯前甩、正好扫过裙子，
    碰撞会把前片整片掀起来；所以加一层合并模式的 NLA 把上臂往外张 arm_out=15°（穿裙子的人跑步手也会让开）。
    实测 96 帧裙子顶点在手里面：不碰撞 196 → 加碰撞 60（但裙子被掀）→ 再外张 15° 0。

参数：
    glb anim frames preroll speed  apose sew_frames settle skirt_settle gap h
    hem top lift neck_w neck_front neck_back sp_x shoulder_slope ua_x arm_depth hem_x cap_h bicep cuff_ratio sleeve_len cap_ease
    skirt_len flare godet lobes skirt_comp waist segs rings
    tuck hand_col arm_out cuff_pin skirt_col pin_top shirt_bend  stage views rframes close hide_skirt gif res out render
"""
import os
import sys
import math
import time
import bpy
import bmesh
from mathutils import Quaternion, Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
import json
sys.path.insert(0, os.path.join(HERE, "lib"))
sys.path.insert(0, HERE)
import brc
import chain_rig as cr

A = brc.args(dict(both=0, forearm=0, pants_hemc=0.0, pants_ease=0.025, pants_thigh=0.07, pants_knee=0.055, yoke=0.0, wb=0, band_off=0.0115, belt_h=0.0, back_dart=0.0, front_dart=0.0, cuff_w=0.0, col_out=0.011, shirt_mass=0.15, pad_w=0.0, pad_d=0.0, panel_top=0.0, vneck=0, collar=0.035, panel_deg=40.0, pleats=13, pleat_d=0.016, skirt_bend=3.0, skirt_mass=0.4, sash=0.045, sash_out=0.010, shirt_collar=0, stand_h=0.032, fall_w=0.050, point_l=0.068, bust_dart=0.0, hip_ease=0.0, stitch=0.0, door=0.0, belt=0, tie=0, cinch=1, vest=0, cuff3d=0.0, glb=brc.XBOT, anim="run", frames=96, preroll=24, speed=0.06,
                  apose=45.0, sew_frames=14, settle=50, skirt_settle=40, gap=0.035, h=0.02,
                  hem=1.03, top=1.50, lift=0.09, neck_w=0.075, neck_front=0.085, neck_back=0.02, sp_x=0.19, shoulder_slope=8.0,
                  ua_x=0.265, arm_depth=0.24, hem_x=0.27, cap_h=0.11, bicep=0.19, cuff_ratio=0.85, sleeve_len=0.17, cap_ease=0.01,
                  skirt_len=0.46, flare=35.0, godet=0.02, lobes=9, skirt_comp=2.0, waist=0.06, segs=96, rings=16,
                  tuck=1, hand_col=1, arm_out=15.0, cuff_pin=1.0, skirt_col=1, pin_top=0.035, shirt_bend=10.0,
                  pattern="", sleeves="", fit=0.0, fit_z=0.0, hood_z=1.0, lengthen=0.0, run_fric=0.1, skirt=1, print="", print_w=0.26, print_top=0.10,
                  keep="", cut="", cut_up=0.0, cut_flare=0.0, cut_below=0.2, pants_top=1.03, pants_crotch=0.80, pants_hem=0.08, leg_apose=0.0, waist_shrink=0.0, close_slits=1,
                  cloth_color="0.12,0.32,0.7", accent="0.95,0.9,0.8", stripes=0.0, tex=2048,
                  rframes="", close=0, hide_skirt=0, stage=2, views="side,front", gif=False, gif_step=1, res=480,
                  out=os.path.join(brc.RENDERS, "sewn_garment"), render=True))
F = A["frames"]
if A["pattern"]:
    A["tuck"] = 1 if A["skirt"] else 0
sc = brc.reset_scene()
sc.render.fps = 24
os.makedirs(A["out"], exist_ok=True)

arm, bodies, acts = brc.import_model(A["glb"])
body = next((b for b in bodies if "Surface" in b.name), max(bodies, key=lambda b: len(b.data.vertices)))
arm.data.pose_position = "REST"
bpy.context.view_layer.update()
hips = arm.matrix_world @ arm.data.bones["mixamorig:Hips"].head_local



# ---------------------------------------------------------------- 裁片（按 X Bot 量的尺寸打版）
# T 恤 = 前身片、后身片 + 4 片半袖（左右袖各前后两片）。每片是一圈 2D 轮廓（几条有名字的边），
# 边按弧长等分，内部铺交错网格点，约束 Delaunay 三角剖分成网格。缝线两边点数相同，一一对上。
#   身片：领口（弧）→ 肩线（领侧点 SNP 到肩点 SP，斜 shoulder_slope°，只到肩点）→ 袖窿（弧，SP 到腋下点 UA）
#         → 侧缝（UA 到下摆）→ 下摆。左右对称。
#   袖片：袖山（钟形弧，山顶到腋下，长度解出来等于袖窿 + cap_ease）→ 袖底线 → 袖口 → 袖中线（前后片在这条缝）。
from mathutils.geometry import delaunay_2d_cdt


def V2(x, y):
    return Vector((x, y))


def bez(p0, p1, p2, p3, n=48):
    return [(1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3
            for t in (i / n for i in range(n + 1))]


def plen(pts):
    return sum((pts[i] - pts[i - 1]).length for i in range(1, len(pts)))


def resample(pts, n):
    """折线按弧长等分成 n 段，返回 n+1 个点（含两端）。"""
    cum = [0.0]
    for i in range(1, len(pts)):
        cum.append(cum[-1] + (pts[i] - pts[i - 1]).length)
    out, j = [], 0
    for k in range(n + 1):
        s = cum[-1] * k / n
        while j < len(cum) - 2 and cum[j + 1] < s:
            j += 1
        seg = cum[j + 1] - cum[j]
        out.append(pts[j].lerp(pts[j + 1], 0.0 if seg == 0 else (s - cum[j]) / seg))
    return out


def mesh_panel(edges, order, counts):
    """edges: 名字 → 2D 折线（按 order 首尾相接围一圈）。返回 (2D 点, 三角形, 名字 → 沿边的顶点下标)。"""
    h = A["h"]
    pts, eidx = [], {}
    for name in order:
        seg = resample(edges[name], counts[name])
        eidx[name] = []
        for p in seg[:-1]:
            eidx[name].append(len(pts))
            pts.append(p)
    for a, name in enumerate(order):                       # 每条边的末点 = 下一条边的起点
        eidx[name].append(eidx[order[(a + 1) % len(order)]][0])
    nb = len(pts)
    poly = pts[:]
    xs, ys = [p.x for p in poly], [p.y for p in poly]

    def inside(q):
        c = False
        for i in range(nb):
            a, b = poly[i], poly[i - 1]
            if (a.y > q.y) != (b.y > q.y) and q.x < (b.x - a.x) * (q.y - a.y) / (b.y - a.y) + a.x:
                c = not c
        return c

    def dist(q):
        best = 9.0
        for i in range(nb):
            a, b = poly[i - 1], poly[i]
            ab = b - a
            t = max(0.0, min(1.0, (q - a).dot(ab) / max(ab.length_squared, 1e-12)))
            best = min(best, (a + ab * t - q).length)
        return best
    row, y = 0, min(ys) + 0.5 * h
    while y < max(ys):
        x = min(xs) + (0.5 + 0.5 * (row % 2)) * h
        while x < max(xs):
            q = V2(x, y)
            if inside(q) and dist(q) > 0.6 * h:
                pts.append(q)
            x += h
        row += 1
        y += 0.866 * h
    co, _, faces, orig, _, _ = delaunay_2d_cdt([tuple(p) for p in pts], [], [list(range(nb))], 1, 1e-7, True)
    remap = {}
    for i, o in enumerate(orig):
        for j in o:
            remap[j] = i
    return [V2(*c) for c in co], faces, {k: [remap[i] for i in v] for k, v in eidx.items()}


def shirt_pattern():
    """身片、袖片的 2D 轮廓（单位米；身片 x 横、y = 世界高度；袖片 x 沿胳膊从山顶往外、y 横跨袖宽）。"""
    nw, sp, ua, hx = A["neck_w"], A["sp_x"], A["ua_x"], A["hem_x"]
    top = A["top"]
    zsp = top - (sp - nw) * math.tan(math.radians(A["shoulder_slope"]))
    zua = zsp - A["arm_depth"]
    zh = A["hem"] - A["lift"]

    def bodice(nd, k=0.0, drop=0.0):
        e = {}
        e["hem"] = [V2(hx * math.sin(math.pi / 2 * (i / 12 - 1)), zh - drop * math.cos(math.pi / 2 * (i / 12 - 1)) ** 2) for i in range(25)] if drop else [V2(-hx, zh), V2(hx, zh)]
        e["side_R"] = [V2(hx, zh), V2(ua, zua)]
        e["arm_R"] = bez(V2(ua, zua), V2(ua - 0.045 - k, zua), V2(sp + 0.004 - k, zsp - 0.45 * A["arm_depth"]), V2(sp, zsp))
        e["sh_R"] = [V2(sp, zsp), V2(nw, top)]
        e["neck"] = ([V2(nw, top), V2(nw*0.93, top-0.03), V2(0.0, top - nd), V2(-nw*0.93, top-0.03), V2(-nw, top)] if A["vneck"] and nd > 0.05 else [V2(nw * math.cos(t), top - nd * math.sin(t)) for t in (math.pi * i / 32 for i in range(33))])
        e["sh_L"] = [V2(-nw, top), V2(-sp, zsp)]
        e["arm_L"] = [V2(-p.x, p.y) for p in reversed(e["arm_R"])]
        e["side_L"] = [V2(-ua, zua), V2(-hx, zh)]
        return e
    bd = A["bust_dart"]
    front, back = bodice(A["neck_front"], 0.010 if bd else 0, bd), bodice(A["neck_back"], -0.004 if bd else 0)
    ah = plen(front["arm_R"]); ahb = plen(back["arm_R"])
    L = A["sleeve_len"]

    def cap(ch, w, k=0.0):                                  # k>0 前袖山：下半段挖得更深；k<0 后袖山：更鼓
        return bez(V2(0, 0), V2(0, (0.45 - .5 * k) * w), V2(ch, (0.55 - k) * w), V2(ch, w))
    kc = 0.10 if bd else 0.0
    target = ah + A["cap_ease"]
    if A["cap_h"] > 0:
        # 定袖山高，解袖宽：袖山越矮袖子越宽松，肩头不鼓（袖山高了多出来的布堆在肩头 = 泡泡袖）
        ch, lo, hi = A["cap_h"], 0.05, 0.5
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if plen(cap(ch, mid, kc)) < target else (lo, mid)
        w = 0.5 * (lo + hi)
    else:
        w, lo, hi = A["bicep"], 0.0, 0.3                   # 定袖宽，解袖山高
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if plen(cap(mid, w)) < target else (lo, mid)
        ch = 0.5 * (lo + hi)
    wc = A["cuff_w"] or w * A["cuff_ratio"]
    wb, lo, hi = w, 0.05, 0.5
    if bd:                                                 # 后袖片单独按后袖窿解袖宽
        for _ in range(40):
            wb = 0.5 * (lo + hi); lo, hi = (wb, hi) if plen(cap(ch, wb, -kc * .6)) < ahb + A["cap_ease"] else (lo, wb)
    piece = lambda c, w_: {"cap": c, "under": [V2(ch, w_), V2(L, wc)], "cuff": [V2(L, wc), V2(L, 0)], "top": [V2(L, 0), V2(0, 0)]}
    sl = piece(cap(ch, w, kc), w); sl["back"] = piece(cap(ch, wb, -kc * .6), wb)
    print(f"[look] 前袖窿 {ah*100:.1f} 后袖窿 {ahb*100:.1f} 前袖肥 {w*100:.1f} 后袖肥 {wb*100:.1f} 领圈弧长 {100*(plen(front['neck'])+plen(back['neck'])):.1f}")
    print(f"[sewn] pattern: shoulder {(V2(sp, zsp) - V2(nw, top)).length*100:.1f}cm  armhole {ah*100:.1f}cm  "
          f"cap height {ch*100:.1f}cm  bicep {2*w*100:.0f}cm  chest {4*ua*100:.0f}cm  hem {4*hx*100:.0f}cm")
    return front, back, sl


BODICE_ORDER = ["hem", "side_R", "arm_R", "sh_R", "neck", "sh_L", "arm_L", "side_L"]
SLEEVE_ORDER = ["cap", "under", "cuff", "top"]


def build_shirt_panels(around):
    """身片摆在 around（身体 + 已垂好的裙子）前后各 gap 处，袖片按 A 字姿势摆在胳膊前后；返回带缝线（松散边）的物体和缝线顶点对。"""
    h = A["h"]
    front, back, sl = shirt_pattern()
    zlo, ztop = A["hem"] - A["lift"], A["top"]
    ys = [(o.matrix_world @ v.co).y for o in around for v in o.data.vertices
          if zlo < (o.matrix_world @ v.co).z < ztop and abs((o.matrix_world @ v.co).x) < A["hem_x"] + 0.05]
    y_front, y_back = min(ys) - A["gap"], max(ys) + A["gap"]
    ay = (arm.matrix_world @ arm.data.bones["mixamorig:LeftArm"].head_local).y
    print(f"[sewn] body panels at y {y_front:.3f} / {y_back:.3f}, sleeves at {ay - 0.06 - A['gap']:.3f} / {ay + 0.06 + A['gap']:.3f}")

    def n_of(*polys):
        return max(2, round(max(plen(p) for p in polys) / h))
    cb = {k: n_of(front[k], back[k]) for k in BODICE_ORDER}
    cb["arm_R"] = cb["arm_L"] = n_of(front["arm_R"], back["arm_R"], sl["cap"])
    slb = sl["back"]; cs = {k: n_of(sl[k], slb[k]) for k in SLEEVE_ORDER}
    cs["cap"] = cb["arm_R"]
    allv, allf, pairs, cuff = [], [], [], []
    uvs, lay = [], {}
    SZ = 1.24
    def put(name, edges, order, ox, oy):
        x0 = min(p.x for k in order for p in edges[k]); y0 = min(p.y for k in order for p in edges[k])
        lay[name] = dict(off=(ox - x0, oy - y0), edges={k: [((p.x - x0 + ox), (p.y - y0 + oy)) for p in edges[k]] for k in order})
        return lay[name]["off"]

    def add(edges, order, counts, to3d, outward_y, name="", ox=0, oy=0):
        co, tris, eidx = mesh_panel(edges, order, counts)
        o2 = put(name, edges, order, ox, oy)
        uvs.extend(((p.x + o2[0]) / SZ, (p.y + o2[1]) / SZ) for p in co)
        off = len(allv)
        allv.extend(to3d(p) for p in co)
        a, b, c = (allv[off + i] for i in tris[0])
        flip = ((b - a).cross(c - a)).y * outward_y < 0
        allf.extend(tuple(off + i for i in (t[::-1] if flip else t)) for t in tris)
        return {k: [off + i for i in v] for k, v in eidx.items()}

    def pair(ea, eb, rev=False):
        assert len(ea) == len(eb), (len(ea), len(eb))
        pairs.extend(zip(ea, eb[::-1] if rev else eb))
    F_ = add(front, BODICE_ORDER, cb, lambda p: Vector((p.x, y_front, p.y)), -1, "front", 0.02, 0.02)
    B_ = add(back, BODICE_ORDER, cb, lambda p: Vector((p.x, y_back, p.y)), 1, "back", 0.64, 0.02)
    for k in ("side_R", "side_L", "sh_R", "sh_L"):
        pair(F_[k], B_[k])
    a = math.radians(A["apose"]); sv_ = .71 if A["wb"] else .66      # 身片加长后，版图上袖子要往上让
    for side in (1, -1):
        piv = arm.matrix_world @ arm.data.bones["mixamorig:LeftArm" if side > 0 else "mixamorig:RightArm"].head_local

        def to3d(p, y, side=side, piv=piv):
            x, z = side * (A["sp_x"] + p.x), piv.z + 0.5 * A["bicep"] - p.y     # 先按 T 字摆，再绕肩关节转 apose°
            dx, dz = (x - piv.x) * side, z - piv.z
            rx, rz = dx * math.cos(a) + dz * math.sin(a), -dx * math.sin(a) + dz * math.cos(a)
            return Vector((piv.x + side * rx, y, piv.z + rz))
        SF = add(sl, SLEEVE_ORDER, cs, lambda p: to3d(p, ay - 0.06 - A["gap"]), -1, "slF%d" % side, 0.01 if side > 0 else 0.32, sv_)
        SB = add(slb, SLEEVE_ORDER, cs, lambda p: to3d(p, ay + 0.06 + A["gap"]), 1, "slB%d" % side, 0.63 if side > 0 else 0.93, sv_)
        arm_k = "arm_R" if side > 0 else "arm_L"
        rev = side > 0                                     # arm_R 是腋下→肩点，arm_L 是肩点→腋下；袖山是山顶→腋下
        pair(F_[arm_k], SF["cap"], rev)
        pair(B_[arm_k], SB["cap"], rev)
        pair(SF["under"], SB["under"])
        pair(SF["top"], SB["top"])
        cuff += SF["cuff"] + SB["cuff"]
    # 去掉重复对（同一个角点在两条缝上）
    pairs[:] = list(dict.fromkeys(tuple(p) for p in pairs if p[0] != p[1]))
    print(f"[sewn] shirt panel verts={len(allv)} tris={len(allf)} seam pairs={len(pairs)}")
    sme = bpy.data.meshes.new("ShirtPanels")
    sme.from_pydata([tuple(v) for v in allv], pairs, allf)
    ul = sme.uv_layers.new(name="Pattern")
    for lp in sme.loops:
        ul.data[lp.index].uv = uvs[lp.vertex_index]
    json.dump(dict(size=SZ, panels=lay), open(os.path.join(A["out"], "layout_shirt.json"), "w"))
    bm = bmesh.new()                                       # 三角并成四边形（全三角的布在 Blender 里皱得像纸）
    bm.from_mesh(sme)
    bmesh.ops.join_triangles(bm, faces=bm.faces[:], angle_face_threshold=math.radians(10),
                             angle_shape_threshold=math.radians(50))
    bm.to_mesh(sme)
    bm.free()
    print(f"[sewn] after quad join: faces={len(sme.polygons)} quads={sum(len(p.vertices) == 4 for p in sme.polygons)}")
    shirt0 = bpy.data.objects.new("ShirtPanels", sme)
    sc.collection.objects.link(shirt0)
    cg = shirt0.vertex_groups.new(name="Cuff")            # 袖口一圈，第二段钉住
    cg.add(cuff, 1.0, "REPLACE")
    return shirt0, pairs


# 圆裙：腰围量出来（量的是身体 + 已缝好的 T 恤，T 恤下摆塞在裙子里），圆环外张 flare°
def waist_radius(z, objs):
    rs = []
    for k in range(32):
        a = 2 * math.pi * k / 32
        d = Vector((math.cos(a), math.sin(a), 0))
        hit = cr.surface_point(objs, Vector((hips.x, hips.y, z)) + d * 1.0, -d)
        if hit:
            rs.append((hit[0] - Vector((hips.x, hips.y, z))).xy.length)
    assert rs, "腰线高度射线没打到身体：调 waist="
    return max(rs)                       # 取 max：小了 T 恤会从裙腰里戳出来；T 恤腰线收窄了，不会像灯罩


def waist_profile(z, objs, S):
    """每个方位角量一次腰的半径（身体 + T 恤），先取邻域最大再平滑，加 0.8 cm 松量：裙腰贴着腰形，不是一个大圆环。"""
    c = Vector((hips.x, hips.y, z))
    rs = []
    for k in range(S):
        a = 2 * math.pi * k / S
        d = Vector((math.cos(a), math.sin(a), 0))
        hit = cr.surface_point(objs, c + d * 0.27, -d)
        rs.append((hit[0] - c).xy.length if hit else None)
    good = [r for r in rs if r]
    assert good, "腰线高度射线没打到身体：调 waist="
    rs = [r or max(good) for r in rs]
    rs = [max(rs[(k + j) % S] for j in range(-3, 4)) for k in range(S)]
    rs = [sum(rs[(k + j) % S] for j in range(-3, 4)) / 7 for k in range(S)]
    return [r + 0.008 for r in rs]


_PROF = []
_ENV = []


def wenv(z, q=None):
    """腰臀面：身体每个高度量一圈（凸包 = 软尺），再沿高度绷直（凹进去的后腰被布绷过去，不陷进去）。
    裙子、裤子、腰头、腰带、塞进去的衬衫都从这张面往外加厚度，层和层之间不会一处鼓一处陷。返回 96 个半径，或角度 q（0..96）处的半径。"""
    if not _ENV:
        from mathutils.geometry import convex_hull_2d
        zw = hips.z + A["waist"]; zs = [zw + .08 - .01 * i for i in range(34)]; P = [b_.matrix_world @ v.co for b_ in bodies for v in b_.data.vertices]; P = [p for p in P if abs(p.x - hips.x) < .27 and zs[-1] - .02 < p.z < zs[0] + .02]; R_ = []
        for z_ in zs:
            c = [Vector((p.x - hips.x, p.y - hips.y)) for p in P if abs(p.z - z_) < .009]; c = [c[i] for i in convex_hull_2d(c)]; r = []
            for k in range(96):
                d = Vector((math.cos(k * math.pi / 48), math.sin(k * math.pi / 48))); m_ = 0
                for i in range(len(c)):
                    e = c[i] - c[i - 1]; den = d.x * e.y - d.y * e.x
                    if abs(den) < 1e-9: continue
                    u = (c[i - 1].x * d.y - c[i - 1].y * d.x) / den; w = (c[i - 1].x * e.y - c[i - 1].y * e.x) / den
                    if -1e-6 <= u <= 1 + 1e-6 and w > m_: m_ = w
                r.append(m_)
            R_.append([sum(r[(k + j) % 96] for j in range(-2, 3)) / 5 for k in range(96)])
        girth = lambda r: sum(math.dist((r[k] * math.cos(k * math.pi / 48), r[k] * math.sin(k * math.pi / 48)), (r[k - 1] * math.cos((k - 1) * math.pi / 48), r[k - 1] * math.sin((k - 1) * math.pi / 48))) for k in range(96))
        i0 = min(range(len(zs)), key=lambda i: abs(zs[i] - zw - .02)); cand = [i for i in range(len(zs)) if .12 < zw - zs[i] < .235 and zs[i] > hips.z - .10]; i1 = max(cand, key=lambda i: girth(R_[i]))
        for k in range(96):                                  # 腰 → 臀：上凸包络
            st = []
            for i in range(i0, i1 + 1):
                y_ = R_[i][k]
                while len(st) > 1 and (st[-1][1] - st[-2][1]) * (i - st[-1][0]) <= (y_ - st[-1][1]) * (st[-1][0] - st[-2][0]): st.pop()
                st.append((i, y_))
            for (a_, u_), (b_, v_) in zip(st, st[1:]):
                for i in range(a_, b_ + 1): R_[i][k] = u_ + (v_ - u_) * (i - a_) / (b_ - a_)
        _ENV.extend((zs[0], zs[i1], R_)); print("[waist] 腰围 %.1f 臀围 %.1f cm 臀在腰下 %.0f cm；要收掉 %.1f cm" % (girth(R_[8]) * 100, girth(R_[i1]) * 100, (zw - zs[i1]) * 100, (girth(R_[i1]) - girth(R_[8])) * 100))
        bk = lambda i: R_[i][24]; print("[waist] 后中半径 cm", [round(bk(i) * 100, 1) for i in range(4, i1 + 1, 2)], "侧", [round(R_[i][0] * 100, 1) for i in range(4, i1 + 1, 2)], "前", [round(R_[i][72] * 100, 1) for i in range(4, i1 + 1, 2)])
    z0_, _, R_ = _ENV; g = min(len(R_) - 1.001, max(0, (z0_ - z) / .01)); i = int(g); g -= i; row = lambda k: R_[i][k] * (1 - g) + R_[i + 1][k] * g
    if q is None: return [row(k) for k in range(96)]
    j = int(q); return row(j % 96) * (1 - q + j) + row((j + 1) % 96) * (q - j)


def ang96(d): return (math.degrees(math.atan2(d.y, d.x)) % 360) / 360 * 96


def waist_line(S=96):
    if A["wb"] and not _PROF: _PROF.extend(r + .009 for r in wenv(hips.z + A["waist"]))
    if not _PROF: 
        q_ = waist_profile(hips.z + A["waist"], bodies, 96); w_, d_ = A["pad_w"] / 2, A["pad_d"] / 2      # 垫腰：假人腰太细，垫到原画人台的腰臀比
        ys = [q_[24], q_[72]]; yc = (ys[0] - ys[1]) / 2
        for k_ in range(96):
            a_ = 2 * math.pi * k_ / 96
            if w_: r_ = w_ * d_ / math.hypot(d_ * math.cos(a_), w_ * math.sin(a_)); q_[k_] = max(q_[k_], r_ + yc * math.sin(a_))
        _PROF.extend(sum(q_[(k_ + j_) % 96] for j_ in range(-4, 5)) / 9 for k_ in range(96))
    return [_PROF[int(k * 96 / S)] + (_PROF[(int(k * 96 / S) + 1) % 96] - _PROF[int(k * 96 / S)]) * (k * 96 / S % 1) for k in range(S)]


_DOOR = {}


def hip_block(ts):
    """裙原型：腰 → 臀围线贴着胯弧走，臀围 = 身体 + hip_ease，过了臀围线才往外放 flare。返回每圈 (z, 96 个半径, 沿裙长的位置)。"""
    zw = hips.z + A["waist"]; L, fl = A["skirt_len"], math.radians(A["flare"]); rw = waist_line(); smooth = lambda q: [sum(q[(k + j) % 96] for j in range(-7, 8)) / 15 for k in range(96)]
    girth = lambda q: sum(math.dist((q[k] * math.cos(k * math.pi / 48), q[k] * math.sin(k * math.pi / 48)), (q[k - 1] * math.cos((k - 1) * math.pi / 48), q[k - 1] * math.sin((k - 1) * math.pi / 48))) for k in range(96))
    from mathutils.geometry import convex_hull_2d
    pts = [b_.matrix_world @ v.co for b_ in bodies for v in b_.data.vertices]; pts = [p for p in pts if abs(p.x - hips.x) < .27 and zw - .34 < p.z < zw]
    def hull(z):                                             # 软尺绕一圈：凸包，不陷进凹处
        q = [Vector((p.x - hips.x, p.y - hips.y)) for p in pts if abs(p.z - z) < .011]; q = [q[i] for i in convex_hull_2d(q)]; r = []
        for k in range(96):
            d = Vector((math.cos(k * math.pi / 48), math.sin(k * math.pi / 48))); m_ = 0
            for i in range(len(q)):
                e = q[i] - q[i - 1]; den = d.x * e.y - d.y * e.x
                if abs(den) < 1e-9: continue
                u = (q[i - 1].x * d.y - q[i - 1].y * d.x) / den; w = (q[i - 1].x * e.y - q[i - 1].y * e.x) / den
                if -1e-6 <= u <= 1 + 1e-6 and w > m_: m_ = w
            r.append(m_)
        return r
    zz = [zw - .13 - .01 * i for i in range(12)]; P_ = {z: hull(z) for z in zz}; zh = max(zz, key=lambda z: girth(P_[z])); e_ = A["hip_ease"] / (2 * math.pi)
    rh = [r + e_ for r in smooth(P_[zh])]; dh = zw - zh; out = {}
    for t in ts:
        d = L * t; line = [a + d * math.sin(fl) for a in rw]
        if d <= dh:
            u = d / dh; loc = hull(zw - d) if d > .02 else [0] * 96; q = [a + (b - a) * (1 - (1 - u) ** 1.7) if A["stitch"] else c for a, b, c in zip(rw, rh, line)]; q = [max(x, c + e_ * min(1, d / .08)) for x, c in zip(q, loc)]; out[t] = (zw - d * (1 if A["stitch"] else math.cos(fl)), smooth(q) if d > .03 else q)
        elif A["stitch"]: out[t] = (zh - (d - dh) * math.cos(fl), [r + (d - dh) * math.sin(fl) for r in rh])
        else: out[t] = (zw - d * math.cos(fl), smooth([max(a, b) for a, b in zip(line, rh)]))
    if A["wb"]:                                            # 真腰头：从腰到臀贴着腰臀面走，余量从 6 mm 慢慢放到 hip_ease；过了臀围线才外张
        zh = _ENV[1] if _ENV else (wenv(zw), _ENV[1])[1]; dh = zw - zh; rh = [r + e_ for r in wenv(zh)]
        for t in ts:
            d = L * t; k_ = .5 * max(0, d - dh * .75) if d < dh * 1.25 else d - dh           # 臀围线上不折角
            k_ = 0 if d < dh * .75 else ((d - dh * .75) ** 2 / dh if d < dh * 1.25 else d - dh)
            z_ = max(zw - d, zh); u = min(1, d / dh); b_ = [r + .006 + (e_ - .006) * u * u for r in wenv(z_)]
            out[t] = (zw - d if d < dh else zh - (d - dh) * math.cos(fl), [r + k_ * math.sin(fl) for r in b_])
    g = {t: girth(v[1]) for t, v in out.items()}
    if A["door"]:
        for t in ts: _DOOR[t] = min(76, math.degrees(A["door"] / 2 / (g[t] / (2 * math.pi))))
        A["panel_deg"] = 2 * _DOOR[ts[-1]]
    print(f"[look] 裙原型 cm：腰 {girth(rw)*100:.1f} 臀 {girth(rh)*100:.1f}（身体 {girth(P_.get(zh) or wenv(zh))*100:.1f}，腰下 {dh*100:.0f}） 下摆 {g[ts[-1]]*100:.0f} 裙门角 腰 {_DOOR.get(ts[0],0)*2:.0f} 摆 {A['panel_deg']:.0f}")
    return out


def panel_ang(ang, t):
    """裙门上下角度不同：腰上占得宽（panel_top），往下收到 panel_deg，多出来的摆量全放进两侧的褶。"""
    if not (A["panel_top"] or _DOOR) or not A["panel_deg"]: return ang
    p1 = A["panel_deg"] / 2; p = _DOOR[t] if _DOOR else A["panel_top"] / 2 + (p1 - A["panel_top"] / 2) * min(1, t * 1.15)
    f = ang + 90; c = 0 if f < 90 or f >= 270 else 180; f2 = (f - c + 180) % 360 - 180; m = abs(f2)
    n = m * p / p1 if m <= p1 else p + (m - p1) * (90 - p) / (90 - p1)
    return c + math.copysign(n, f2) - 90


def make_skirt(objs):
    """百褶裙：前后各一块平的裙门（panel_deg，0 = 一圈都是褶），两侧刀褶往后倒。折线加折痕，布的静止形状就带褶。
    UV：横向 = 展开后的下摆弧长，纵向 = 沿裙长；layout_skirt.json 记下裙门在哪一段。"""
    zw = hips.z + A["waist"]
    RR, L, fl = A["rings"], A["skirt_len"], math.radians(A["flare"]); t1 = (A["sash"] / 2 + .004) / L
    ring_t = lambda i: 0. if i == 0 else t1 + (1 - t1) * (i - 1) / (RR - 1)          # 第 1 圈正好在腰带下沿
    prof = waist_line(); hb_ = hip_block([ring_t(i) for i in range(RR + 1)]) if A["hip_ease"] else None
    pd, n = A["panel_deg"], A["pleats"]
    cols, seg = [], []                                     # (角度, 径向偏移系数, 折线?)
    def side(a0, a1, sign):
        w = (a1 - a0) / n
        for i in range(n):
            b0 = a0 + i * w
            pts = [(0, -1, 1), (.26, -.45, 0), (.52, .1, 0), (.80, 1, 1)] if sign > 0 else [(0, 1, 1), (.20, -1, 1), (.48, -.1, 0), (.74, .45, 0)]
            for t, r, c in pts:
                cols.append((b0 + t * w, r, c))
    def flat(c0, name):
        k0 = len(cols)
        for i in range(8):
            cols.append((c0 - pd / 2 + pd * i / 8, 1.15, i == 0))
        seg.append((name, k0, k0 + 8))
    if pd > 0:
        flat(-90, "front"); side(-90 + pd / 2, 90 - pd / 2, 1); flat(90, "back"); side(90 + pd / 2, 270 - pd / 2, -1)
    else:
        n *= 2; side(-90, 270, 1)
    S = len(cols)
    verts, faces = [], []
    for i in range(RR + 1):
        t = ring_t(i)
        for ang, r, c in cols:
            ang = panel_ang(ang, t); a = math.radians(ang); q = (ang % 360) / 360 * 96
            j = int(q); rw = prof[j % 96] * (1 - q + j) + prof[(j + 1) % 96] * (q - j)
            if hb_:                                        # 褶从腰到 stitch 压死，往下才张开
                zr, pr_ = hb_[t]; s0 = max(A["stitch"], A["sash"] / 2) / L; rr = pr_[j % 96] * (1 - q + j) + pr_[(j + 1) % 96] * (q - j) + .003 + r * (.0014 + (A["pleat_d"] - .0014) * max(0, (t - s0) / (1 - s0)) ** .8)
                verts.append((hips.x + rr * math.cos(a), hips.y + rr * math.sin(a), zr)); continue
            rr = rw + 0.003 + max(0, L * t - A['sash'] / 2 - .004) * math.sin(fl) + r * (0.0012 + (A["pleat_d"] - 0.0012) * max(0, t - A["sash"] / 2 / L) ** 0.8)
            verts.append((hips.x + rr * math.cos(a), hips.y + rr * math.sin(a), zw - L * t * math.cos(fl)))
    for i in range(RR):
        for k in range(S):
            a, b = i * S + k, i * S + (k + 1) % S
            faces.append((a, b, b + S, a + S))
    hemv = [Vector(verts[RR * S + k]) for k in range(S)]
    cum = [0.0]
    for k in range(S):
        cum.append(cum[-1] + (hemv[(k + 1) % S] - hemv[k]).length)
    tot = cum[-1]
    kme = bpy.data.meshes.new("SkirtPanel")
    kme.from_pydata(verts, [], faces)
    ul = kme.uv_layers.new(name="Pattern")
    for i in range(RR):
        for k in range(S):
            p = kme.polygons[i * S + k]
            for lp, (kk, ii) in zip(p.loop_indices, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                ul.data[lp].uv = (cum[kk] / tot, 1 - ring_t(ii))
    cr_ = kme.attributes.new("crease_edge", "FLOAT", "EDGE")
    for e in kme.edges:
        x, y = e.vertices
        if x % S == y % S and cols[x % S][2]:
            cr_.data[e.index].value = 0.75
    json.dump(dict(hem=tot, length=L, panels={nm: (cum[a] / tot, cum[b] / tot) for nm, a, b in seg}, folds=[cum[k] / tot for k in range(S) if cols[k][2]]), open(os.path.join(A["out"], "layout_skirt.json"), "w"))
    print(f"[look] skirt cols={S} verts={len(verts)} hem unfolded={tot:.2f}m")
    o = bpy.data.objects.new("SkirtPanel", kme)
    sc.collection.objects.link(o)
    o.vertex_groups.new(name="Pin").add(list(range(S)), 1.0, "REPLACE")
    return o


def add_collar(o):
    """领口边缘往上长一圈立领（后面和两侧高，往 V 尖收到 0）；UV 放在上衣图的最上面一条。"""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    be = [e for e in bm.edges if len(e.link_faces) == 1]
    nbr = {}
    for e in be:
        for v in e.verts: nbr.setdefault(v, []).append(e.other_vert(v))
    st = max(nbr, key=lambda v: v.co.z); loop = [st]; prev = None
    while True:
        nx = [v for v in nbr[loop[-1]] if v is not prev]
        prev = loop[-1]
        if nx[0] is st: break
        loop.append(nx[0])
        assert len(loop) < 2000
    bk = max(range(len(loop)), key=lambda i: loop[i].co.y)     # 从后中开始
    loop = loop[bk:] + loop[:bk]
    ztop = max(v.co.z for v in loop); zlow = min(v.co.z for v in loop)
    print(f"[look] neck loop {len(loop)} z {zlow:.3f}..{ztop:.3f}")
    cen = Vector((0, sum(v.co.y for v in loop if v.co.z > ztop - .03) / max(1, sum(v.co.z > ztop - .03 for v in loop)), 0))
    uvl = bm.loops.layers.uv.active
    rows = [loop]
    for r in (0.5, 1.0):
        row = []
        for v in loop:
            t = min(1, max(0, (v.co.z - (ztop - .11)) / .09)); t = t * t * (3 - 2 * t)
            h = 0.003 + A["collar"] * t
            inn = Vector((cen.x - v.co.x, cen.y - v.co.y, 0)).normalized()
            row.append(bm.verts.new(v.co + Vector((0, 0, h * r)) + inn * (0.010 * r * t)))
        rows.append(row)
    n = len(loop); cum = [0.0]
    for row, base in ((rows[1], loop), (rows[2], loop)):       # 领子上沿抹顺，领尖不起毛刺
        for _ in range(6):
            q = [(row[i - 1].co + row[i].co * 2 + row[(i + 1) % n].co) / 4 for i in range(n)]
            for v, c in zip(row, q): v.co = c
    for i in range(n): cum.append(cum[-1] + (loop[(i + 1) % n].co - loop[i].co).length)
    dl = bm.verts.layers.deform.active
    for r in range(2):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((rows[r][i], rows[r][j], rows[r + 1][j], rows[r + 1][i])); f.smooth = True
            for lp, (ii, rr) in zip(f.loops, ((i, r), (i + 1, r), (i + 1, r + 1), (i, r + 1))):
                lp[uvl].uv = ((0.01 + cum[ii]) / 1.24, (1.02 + 0.045 * rr / 2) / 1.24)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data); bm.free()


def cinch(o):
    """塞进裙子之前把上衣腰部往里收到贴身 1 cm，往上 9 cm 过渡（像被裙腰勒住，上面自然鼓出来）。"""
    zw = hips.z + A["waist"]; prof = waist_line(); k = 0; hb = A['sash'] / 2; slv = sleeve_verts(o)
    for v in o.data.vertices:
        if v.index in slv: continue
        t = 1 - max(0, v.co.z - zw - hb) / .07
        if t <= 0: continue
        t = min(1, t); t = t * t * (3 - 2 * t)
        d = Vector((v.co.x - hips.x, v.co.y - hips.y)); r = d.length; q = (math.degrees(math.atan2(d.y, d.x)) % 360) / 360 * 96; j = int(q)
        tr = prof[j % 96] * (1 - q + j) + prof[(j + 1) % 96] * (q - j)
        if A["wb"]: tr = wenv(v.co.z, q) + .004 + min(.014, max(0, v.co.z - zw - hb + .003) * 1.4)     # 出了腰头马上松开，微微搭在腰头上
        if r > tr or abs(v.co.z - zw) < hb + .006:
            n = r + (tr - r) * t; v.co.x = hips.x + d.x / r * n; v.co.y = hips.y + d.y / r * n; k += 1
    print(f"[look] cinch {k} verts, waist r {min(prof):.3f}..{max(prof):.3f}")


def add_shirt_collar(o):
    """衬衫领 = 领座 + 领面（照裁片做法）。领座：下口 = 领圈，贴着脖子立起 stand_h，前面矮 5 mm；
    领面：从翻折线往下折，后中宽 fall_w（盖住领座缝线），领尖长 point_l，沿肩和胸口铺下去，长度不变。"""
    import numpy as np
    bm = bmesh.new(); bm.from_mesh(o.data); nbr = {}
    for e in bm.edges:
        if len(e.link_faces) == 1:
            for v in e.verts: nbr.setdefault(v, []).append(e.other_vert(v))
    st = max(nbr, key=lambda v: v.co.z); loop = [st]; prev = None
    while True:
        nx = [v for v in nbr[loop[-1]] if v is not prev]; prev = loop[-1]
        if nx[0] is st: break
        loop.append(nx[0]); assert len(loop) < 2000
    dg_ = bpy.context.evaluated_depsgraph_get(); bt = BVHTree.FromObject(body, dg_); mw = body.matrix_world; mi = mw.inverted()
    def to_w(b_):                                          # 身体碰撞树用世界坐标
        e = b_.evaluated_get(dg_); m = e.to_mesh(); t = BVHTree.FromPolygons([b_.matrix_world @ v.co for v in m.vertices], [tuple(p.vertices) for p in m.polygons]); e.to_mesh_clear(); return t
    bt = to_w(body); J = lambda n: np.array(arm.matrix_world @ arm.pose.bones["mixamorig:" + n].head); nk, hd = J("Neck"), J("Head")
    axis = lambda z: nk + (hd - nk) * np.clip((z - nk[2]) / (hd[2] - nk[2]), -.6, 1.2)
    def skin(t, z):                                        # 脖子半径：从中轴往外打射线
        c_ = axis(z); h = bt.ray_cast(Vector((c_[0], c_[1], z)), Vector((math.sin(t), math.cos(t), 0)), .3); return h[3] if h[0] else .2
    P = np.array([v.co for v in loop]); C = np.array([axis(p[2]) for p in P]); an = np.arctan2(P[:, 0] - C[:, 0], P[:, 1] - C[:, 1]); rad = np.hypot(P[:, 0] - C[:, 0], P[:, 1] - C[:, 1])      # 0 = 后中，±π = 前中
    B = lambda t, K: np.stack([np.ones_like(t)] + [f(k * t) for k in range(1, K + 1) for f in (np.cos, np.sin)], 1)
    fit = lambda t, y, K: np.linalg.solve(B(t, K).T @ B(t, K) + 1e-3 * np.eye(2 * K + 1), B(t, K).T @ y)
    G = np.linspace(-np.pi, np.pi, 145)[:-1]; kz = fit(an, P[:, 2], 3); zF = float((B(np.array([np.pi]), 3) @ kz)[0]) - .006; zB = nk[2] + .024; ZF = lambda t: zF + (zB - zF) * (1 - (1 - (1 + np.cos(t)) / 2) ** 3); zf = ZF(G); sk = np.array([skin(t, z) for t, z in zip(G, zf)]); rs = np.interp(G, np.sort(an), rad[np.argsort(an)], period=2 * np.pi)
    rb = np.clip(rs, sk + .005, sk + .011); kr = fit(G, rb, 4); print("[look] 领圈 z 后 %.3f 侧 %.3f 前 %.3f；离脖子 mm 原来 %.0f..%.0f" % (zf[72], zf[108], zf[0], 1e3 * (rs - sk).min(), 1e3 * (rs - sk).max()))
    def ring(t, z, r): c_ = np.array([axis(q) for q in z]); return np.stack([c_[:, 0] + np.sin(t) * r, c_[:, 1] + np.cos(t) * r, z], 1)
    new = ring(an, ZF(an), B(an, 4) @ kr)            # 衣服领圈收到脖子根；邻近五圈跟着挪
    mv = {v: Vector(n - p) for v, n, p in zip(loop, new, P)}
    for fall in (.85, .8, .7, .6, .45, .3):
        rg = {}
        for v in mv:
            for e in v.link_edges:
                w = e.other_vert(v)
                if w not in mv: rg.setdefault(w, []).append(mv[v])
        mv.update({w: sum(l, Vector()) / len(l) * fall for w, l in rg.items()})
    ls = set(loop)
    for v, d in mv.items():
        v.co += d
        if v in ls: continue
        h = bt.find_nearest(v.co); g = (v.co - h[0]).dot(h[1])
        if g < .005: v.co += h[1] * (.005 - g)
    bm.normal_update(); tree = BVHTree.FromBMesh(bm)
    M = 112; th = np.linspace(-1, 1, M + 1) * np.pi * .9985; zb = ZF(th); r0 = B(th, 4) @ kr; base = ring(th, zb, r0); out = np.stack([np.sin(th), np.cos(th), 0 * th], 1)
    fr = np.clip((np.abs(th) / np.pi - .50) / .47, 0, 1); fr = fr * fr * (3 - 2 * fr); up = np.array([0, 0, 1.]); H_ = A["stand_h"] - .005 * fr
    zt = zb + H_; rt = np.maximum(np.array([skin(t, z) for t, z in zip(th, zt)]) + .006, r0 - .017); rt = np.minimum(B(th, 3) @ fit(th, rt, 3), r0 + .004); top = ring(th, zt, rt)
    # 两端（前中）略圆：领座上口在最前面 1.2 cm 收低
    rows = [base + out * .001, base * .5 + top * .5, top, top + out * .0025 + up * .0022]
    th = th * .957; zb = ZF(th); r0 = B(th, 4) @ kr; out = np.stack([np.sin(th), np.cos(th), 0 * th], 1); fr = np.clip((np.abs(th) / np.pi - .50) / .47, 0, 1); fr = fr * fr * (3 - 2 * fr); H_ = A["stand_h"] - .005 * fr; rt = np.interp(th, np.linspace(-1, 1, M + 1) * np.pi * .9985, rt); top = ring(th, zb + H_, rt)
    m = 10; xl = np.clip((np.abs(th) / np.pi - .45) / .522, 0, 1); L_ = A["fall_w"] + (A["point_l"] - A["fall_w"]) * xl ** 1.6; p = top + out * .0055 + up * .0010; rows.append(p.copy()); side = np.zeros_like(out); side[:, 0] = np.sign(th)
    d0 = out * (.46 - .2 * fr)[:, None] - up + side * (.62 * fr)[:, None]; d0 /= np.linalg.norm(d0, axis=1, keepdims=True); ker = np.exp(-(np.arange(-6, 7) / 2.6) ** 2); ker /= ker.sum()
    def push(q):
        for i in range(len(q)):
            for tr, gp in ((tree, .0065), (bt, .011)):
                v_ = Vector(q[i]); loc, n, _, _ = tr.find_nearest(v_); n = n if n.dot(v_ - Vector(axis(q[i][2]))) > 0 else -n; g = (v_ - loc).dot(n)
                if g < gp and (v_ - loc).length < .05: q[i] += np.array(n) * (gp - g)
            if q[i][2] > zb[i]:                            # 领面在领座外面
                u = min(1, (q[i][2] - zb[i]) / H_[i]); c_ = axis(q[i][2]); v2 = q[i][:2] - c_[:2]; r_ = np.linalg.norm(v2); need = r0[i] + (rt[i] - r0[i]) * u + .0055
                if r_ < need: q[i][:2] = c_[:2] + v2 / r_ * need
        return q
    for k in range(m):
        q = push(p + d0 * (L_ / m)[:, None]); q = np.stack([np.convolve(np.pad(q[:, a_] - p[:, a_], 6, mode="edge"), ker, "valid") for a_ in range(3)], 1); q = p + q / np.linalg.norm(q, axis=1, keepdims=True) * (L_ / m)[:, None]; q = push(q)
        nd = q - p; nd /= np.linalg.norm(nd, axis=1, keepdims=True); d0 = .55 * nd + .45 * (-up + side * (.62 * fr)[:, None]); d0 /= np.linalg.norm(d0, axis=1, keepdims=True); p = q; rows.append(p.copy())
    fl_ = np.array(rows[4:])                                 # 领面整体抹顺：沿领长和沿领宽各抹一遍，再轻推一次，领尖不起波纹
    for _ in range(3):
        g_ = np.pad(fl_, ((0, 0), (6, 6), (0, 0)), mode="reflect", reflect_type="odd"); fl_ = np.apply_along_axis(lambda q: np.convolve(q, ker, "valid"), 1, g_); fl_[0] = rows[4]
        g_ = np.pad(fl_, ((1, 1), (0, 0), (0, 0)), mode="reflect", reflect_type="odd"); fl_[1:] = ((g_[:-2] + 2 * g_[1:-1] + g_[2:]) / 4)[1:]
    for i_ in range(1, len(fl_)): rows[4 + i_] = fl_[i_]
    e_ = np.array(rows[-1]); d_ = push(e_.copy()) - e_; d_ = np.stack([np.convolve(np.pad(d_[:, a_], 6, mode="edge"), ker, "valid") for a_ in range(3)], 1)
    for i_ in range(1, len(fl_)): rows[4 + i_] = rows[4 + i_] + d_ * i_ / (len(fl_) - 1)
    flat = rows[-1] - rows[-2]; rows.append(rows[-1] - out * .0018 - flat * .10)      # 边缘折进去一点，看着有厚度
    cov = zb - rows[-2][:, 2]; ln = lambda q: 100 * np.linalg.norm(np.diff(q, axis=0), axis=1).sum(); print("[look] 领子 cm：领座下口 %.1f 上口 %.1f 高 %.1f/%.1f 领面外口 %.1f 后中盖过缝线 %.1f 领尖长 %.1f" % (ln(base), ln(top), 100 * H_[M // 2], 100 * H_[0], ln(rows[-2]), 100 * cov[M // 2], 100 * L_[0]))
    uvl = bm.loops.layers.uv.active; V_ = [[bm.verts.new(p_) for p_ in r] for r in rows]; nr = len(rows) - 1; cum = 0
    for i in range(M):
        w = float(np.linalg.norm(base[i + 1] - base[i]))
        for r in range(nr):
            f = bm.faces.new((V_[r][i], V_[r][i + 1], V_[r + 1][i + 1], V_[r + 1][i])); f.smooth = True
            for lp, (x, y) in zip(f.loops, ((cum, r), (cum + w, r), (cum + w, r + 1), (cum, r + 1))): lp[uvl].uv = ((.01 + x) / 1.24, (1.02 + .09 * y / nr) / 1.24)
        cum += w
    o["n_collar"] = (nr + 1) * (M + 1)
    bm.to_mesh(o.data); bm.free()


def make_trim(shirt):
    """领带 + 扣子：做成贴着前片的小件，用表面变形跟着上衣走（不单独模拟）。UV：领带 x<0.75，扣子 x>0.8。"""
    tree = BVHTree.FromObject(shirt, bpy.context.evaluated_depsgraph_get()); zw = hips.z + A["waist"]
    V_, F_, U_ = [], [], []
    def front(x, z):
        h = tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0))); return (h[0], h[1] if h[1].y < 0 else -h[1]) if h[0] and h[0].y < -.03 else (None, None)
    zt = max((front(0, z / 1000)[0].z for z in range(1300, 1560, 4) if front(0, z / 1000)[0]), default=1.45) - .004
    def tube(prof, seg=10):                                # prof: (z, 半宽, 厚, 离衣服)
        o_ = len(V_)
        for z, hw, th, off in prof:
            p0, _ = front(0, min(z, zt))
            for k in range(seg):
                a = 2 * math.pi * k / seg; x = math.cos(a); y = math.sin(a); x = math.copysign(abs(x) ** .5, x) * hw; p, n = front(x, z); p = p if p else p0
                yy = min([q_.y for q_ in (front(x_ * hw, z)[0] for x_ in (-1, -.5, 0, .5, 1)) if q_] or [p.y]); V_.append(Vector((x, yy - off - .004 - th * (.5 + .5 * y), z)))
        for i in range(len(prof) - 1):
            for k in range(seg):
                F_.append((o_ + i * seg + k, o_ + i * seg + (k + 1) % seg, o_ + (i + 1) * seg + (k + 1) % seg, o_ + (i + 1) * seg + k)); U_.append([(.02 + .7 * abs(2 * kk / seg - 1), 1 - ii / (len(prof) - 1)) for kk, ii in ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))])
        F_.append(tuple(o_ + (len(prof) - 1) * seg + k for k in range(seg))); U_.append([(.3, .02)] * seg)
    if A["tie"]:
        L_ = zt - zw - .075; tube([(zt + .012, .019, .010, .006), (zt + .002, .021, .015, .005), (zt - .018, .017, .015, .004), (zt - .032, .012, .009, .004)])
        tube([(zt - .030, .011, .006, .003)] + [(zt - .034 - (L_ - .07) * i / 14, .013 + .024 * (i / 14) ** .8, .005, .003) for i in range(15)] + [(zt - .034 - L_ + .055, .026, .005, .003), (zt - .034 - L_ + .035, .001, .004, .003)])
    z = zt - .045
    while z > zw + .03:
        p, n = front(0, z)
        if p:
            o_ = len(V_); e1 = Vector((1, 0, 0)); e2 = n.cross(e1).normalized()
            for r, h in ((.0062, .0005), (.0062, .0026), (.0045, .0030), (.0036, .0022)):
                for k in range(12): a = 2 * math.pi * k / 12; V_.append(p + (e1 * math.cos(a) + e2 * math.sin(a)) * r + n * h)
            for i in range(3):
                for k in range(12): F_.append((o_ + i * 12 + k, o_ + i * 12 + (k + 1) % 12, o_ + (i + 1) * 12 + (k + 1) % 12, o_ + (i + 1) * 12 + k)); U_.append([(.9, .5)] * 4)
            F_.append(tuple(o_ + 36 + k for k in range(12))); U_.append([(.9, .5)] * 12)
        z -= .075
    me = bpy.data.meshes.new("Trim"); me.from_pydata([tuple(v) for v in V_], [], F_); ul = me.uv_layers.new(name="Pattern")
    for f, u in zip(me.polygons, U_):
        f.use_smooth = True
        for lp, q in zip(f.loop_indices, u): ul.data[lp].uv = q
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("Trim", me); sc.collection.objects.link(o); return o


def make_vest(shirt):
    """羽绒马甲：拷贝缝好的上衣身片 → 切掉袖子、开前襟、裁短 → 按绗缝格往外鼓（边缘收回来）→ 鼓领子；拉链是另一条小件。
    不单独模拟，用表面变形跟着里面的 T 恤走。"""
    import json as js
    from mathutils.kdtree import KDTree
    L = js.load(open(os.path.join(A["out"], "layout_shirt.json"))); SZ = L["size"]; bb = {}
    for k in ("front", "back"):
        q = [p for e in L["panels"][k]["edges"].values() for p in e]; bb[k] = (min(a for a, b in q), max(a for a, b in q), min(b for a, b in q), max(b for a, b in q))
    zw = hips.z + A["waist"]; bm = bmesh.new(); bm.from_mesh(shirt.data); uvl = bm.loops.layers.uv.active
    P0 = [v.co.copy() for v in bm.verts]; ztop = max(p.z for p in P0)
    nb = {}
    for e in bm.edges:
        if len(e.link_faces) == 1 and min(v.co.z for v in e.verts) > 1.38 and max(abs(v.co.x) for v in e.verts) < .16:
            for v in e.verts: nb[v] = v.co.copy()
    neck = list(nb.values()); nc = sum(neck, Vector()) / len(neck)
    def which(f):
        u = sum((l[uvl].uv.x for l in f.loops)) / len(f.loops) * SZ; v = sum((l[uvl].uv.y for l in f.loops)) / len(f.loops) * SZ
        return next((k for k, b in bb.items() if b[0] <= u <= b[1] and b[2] <= v <= b[3]), None)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not which(f)], context="FACES")
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zw + .035), plane_no=(0, 0, 1), clear_inner=True)
    W = .042
    for sx in (-1, 1):
        ff = [f for f in bm.faces if which(f) == "front"]
        bmesh.ops.bisect_plane(bm, geom=list({v for f in ff for v in f.verts}) + list({e for f in ff for e in f.edges}) + ff, plane_co=(sx * W, 0, 0), plane_no=(1, 0, 0))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if which(f) == "front" and abs(f.calc_center_median().x) < W], context="FACES")
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    bd = {v for e in bm.edges if len(e.link_faces) == 1 for v in e.verts}
    tee = BVHTree.FromObject(shirt, bpy.context.evaluated_depsgraph_get()); be = {}
    for e in bm.edges:
        if len(e.link_faces) == 1:
            for v in e.verts: be.setdefault(v, []).append(e.other_vert(v))
    zset = {v: (1 if v.co.x > 0 else -1) for v in be if v.co.y < nc.y and abs(abs(v.co.x) - W) < .0015}
    corner = {v for v, n in be.items() if len(n) == 2 and (n[0].co - v.co).normalized().dot((n[1].co - v.co).normalized()) > -.35}
    for r_ in range(4):                                    # 外壳抹顺（边沿着边抹，里面整体抹），再从 T 恤里推出来
        for _ in range(12):
            q = {v: (v.co * 2 + n[0].co + n[1].co) / 4 for v, n in be.items() if len(n) == 2 and v not in corner}
            for v, c in q.items(): v.co = c
            bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if v not in bd], factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        if r_ < 3:
            for v in bm.verts:
                loc, n, _, _ = tee.find_nearest(v.co); o_ = Vector((v.co.x, v.co.y - nc.y, max(0, v.co.z - 1.42) * 2)); n = n if n.dot(o_) > 0 else -n
                g = (v.co - loc).dot(n)
                if g < .003: v.co += n * min(.02, .003 - g)
    zh = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        t = max(0, 1 - (v.co.z - zh) / .13); t = t * t * (3 - 2 * t); k_ = 1 - .20 * t
        v.co.x = hips.x + (v.co.x - hips.x) * (k_ if abs(v.co.x) > W + .01 else 1); v.co.y = hips.y + (v.co.y - hips.y) * k_
        if A["wb"] and t > 0:                               # 下摆收口不许收进里面的 T 恤
            d = Vector((v.co.x - hips.x, v.co.y - hips.y)); r = d.length; lo_ = wenv(v.co.z, ang96(d)) + .024
            if r < lo_: k_ = 1 + (lo_ / r - 1) * min(1, t * 3); v.co.x = hips.x + d.x * k_; v.co.y = hips.y + d.y * k_
    bm.normal_update(); kd = KDTree(len(bd))
    for i, v in enumerate(bd): kd.insert(v.co, i)
    kd.balance(); mv = {}; zips = {-1: [], 1: []}
    nn = {v: (v.normal if v.normal.dot(v.co - Vector((0, nc.y, v.co.z))) > 0 else -v.normal).copy() for v in bm.verts}
    for _ in range(6): nn = {v: (n + sum((nn[e.other_vert(v)] for e in v.link_edges), Vector()) / max(1, len(v.link_edges))).normalized() for v, n in nn.items()}
    for v in bm.verts:
        t = [(l[uvl].uv.y * SZ - bb[which(l.face) or "front"][2]) / .105 for l in v.link_loops]; t = sum(t) / len(t)
        d = kd.find(v.co)[2]; e = min(1, d / .026); e = math.sqrt(1 - (1 - e) ** 2)
        mv[v] = v.co + nn[v] * (.008 + e * (.008 + .026 * abs(math.sin(math.pi * t)) ** .6))
        if v in zset: zips[zset[v]].append(v.co + nn[v] * .0095)
    for v, c in mv.items(): v.co = c
    # 领子：一圈鼓起来的筒
    import numpy as np
    N_ = np.array(neck); c = N_.mean(0); an = np.arctan2(N_[:, 0] - c[0], N_[:, 1] - c[1])
    B = lambda t: np.stack([np.ones_like(t)] + [f(k * t) for k in (1, 2, 3) for f in (np.cos, np.sin)], 1); kb = np.linalg.solve(B(an).T @ B(an) + 1e-3 * np.eye(7), B(an).T @ N_)
    M, K = 80, 14; th = np.linspace(-1, 1, M + 1) * np.pi * .84; base = B(th) @ kb; prev = None; cum = 0
    for i, (t, b) in enumerate(zip(th, base)):
        o = Vector((math.sin(t), math.cos(t), 0)); e = min(i, M - i) / 5; e = math.sqrt(max(.04, 1 - (1 - min(1, e)) ** 2)); ring = []
        for k in range(K):
            a = 2 * math.pi * k / K; hh = .034 * math.sin(a); pin = 1 - .30 * math.exp(-(hh / .006) ** 2)
            ring.append(bm.verts.new(Vector(b) + o * (.015 + .013 * math.cos(a) * e * pin + .10 * (hh + .034)) + Vector((0, 0, .024 + hh * (.75 + .25 * e)))))
        if prev:
            w = float(np.linalg.norm(b - base[i - 1]))
            for k in range(K):
                f = bm.faces.new((prev[k], ring[k], ring[(k + 1) % K], prev[(k + 1) % K]))
                for lp, (x, y) in zip(f.loops, ((cum, k), (cum + w, k), (cum + w, k + 1), (cum, k + 1))): lp[uvl].uv = ((.01 + x) / SZ, (1.02 + .09 * y / K) / SZ)
            cum += w
        if i in (0, M): bm.faces.new(ring if i else ring[::-1])
        prev = ring
    for f in bm.faces: f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Vest"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("Vest", me); sc.collection.objects.link(o)
    V_, F_, U_ = [], [], []
    for sx, pts in zips.items():
        pts.sort(key=lambda p: p.z); cum = 0
        for i, p in enumerate(pts):
            V_ += [p + Vector((sx * .004, 0, 0)), p - Vector((sx * .008, 0, 0))]
            if i:
                n = len(V_); w = (p - pts[i - 1]).length; F_.append((n - 4, n - 3, n - 1, n - 2)); U_.append([(0, cum / .05), (1, cum / .05), (1, (cum + w) / .05), (0, (cum + w) / .05)]); cum += w
    mz = bpy.data.meshes.new("Trim"); mz.from_pydata([tuple(v) for v in V_], [], F_); ul = mz.uv_layers.new(name="Pattern")
    for f, u in zip(mz.polygons, U_):
        for lp, q in zip(f.loop_indices, u): ul.data[lp].uv = q
    z = bpy.data.objects.new("Trim", mz); sc.collection.objects.link(z)
    print(f"[look] vest verts {len(me.vertices)} zip pts {[len(v) for v in zips.values()]}"); return o, z


def turn_up(o):
    """裤脚翻边：最下面一段往外撑出一层厚度。"""
    zm = min(v.co.z for v in o.data.vertices)
    for sx in (-1, 1):
        vs = [v for v in o.data.vertices if v.co.z < zm + A["cuff3d"] + .012 and v.co.x * sx > 0]; c = sum((v.co for v in vs), Vector()) / len(vs)
        for v in vs:
            d = Vector((v.co.x - c.x, v.co.y - c.y, 0)).normalized(); v.co += d * .008


def make_buckle(sash):
    z0 = hips.z + A["waist"] - .003; y = min(v.co.y for v in sash.data.vertices if abs(v.co.x) < .03) - .003; V_, F_ = [], []
    def bar(x0, x1, za, zb, d=.004):
        o_ = len(V_); V_.extend([(x, y - q, z) for q in (0, d) for z in (za, zb) for x in (x0, x1)]); F_.extend([tuple(o_ + i for i in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))])
    W, H, t = .025, (A['belt_h'] / 2 + .003 if A['belt_h'] else A['sash'] / 2 + .004), .0055
    if A['wb']: z0 += .003
    bar(-W, W, z0 + H - t, z0 + H); bar(-W, W, z0 - H, z0 - H + t); bar(-W, -W + t, z0 - H, z0 + H); bar(W - t, W, z0 - H, z0 + H); bar(-W, W - .002, z0 - .002, z0 + .002, .006)
    me = bpy.data.meshes.new("Belt"); me.from_pydata(V_, [], F_); me.uv_layers.new(name="Pattern"); o = bpy.data.objects.new("Belt", me); sc.collection.objects.link(o)
    bv = o.modifiers.new("Bevel", "BEVEL"); bv.width = .0012; bv.segments = 2; return o


def make_sash(objs):
    z0 = hips.z + A["waist"]; H = A["sash"]; S = 72
    p = waist_line(S)
    V_, F_, U_ = [], [], []
    rows = [(-.5, -.006), (-.5, 0), (-.17, .0015), (.17, .0015), (.46, -.0005), (.5, -.004), (.47, -.011)]
    if A["wb"]:
        S = 96; H = A["belt_h"] or H; o_ = A["band_off"] + (.0030 if A["belt_h"] else 0)
        rows = [(-.5, -.0025), (-.49, -.0004), (-.40, .0004), (0, .0006), (.40, .0004), (.49, -.0004), (.5, -.0025), (.47, -.007)]
    for t, d in rows:
        for k in range(S):
            a = 2 * math.pi * k / S; r = (wenv(z0 + t * H, k * 96 / S) + o_ if A["wb"] else p[k] + A["sash_out"] + .004) + d
            if A["wb"]: V_.append((hips.x + r * math.cos(a), hips.y + r * math.sin(a), z0 + t * H)); continue
            V_.append((hips.x + r * math.cos(a), hips.y + r * math.sin(a), z0 - .003 + t * H))
    for i in range(len(rows) - 1):
        for k in range(S):
            F_.append((i * S + k, i * S + (k + 1) % S, (i + 1) * S + (k + 1) % S, (i + 1) * S + k)); U_.append((k, i))
    me = bpy.data.meshes.new("Sash"); me.from_pydata(V_, [], F_); ul = me.uv_layers.new(name="Pattern")
    for f, (k, i) in zip(me.polygons, U_):
        f.use_smooth = True
        for lp, (kk, ii) in zip(f.loop_indices, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
            ul.data[lp].uv = (kk / S, (rows[ii][0] + .5))
    o = bpy.data.objects.new("Sash", me); sc.collection.objects.link(o); return o


def make_band():
    """裙腰头：和裙子同一块布的一条腰头，下口压着裙片上沿，5 个裤耳把皮带穿住。"""
    z0 = hips.z + A["waist"]; H = A["sash"]; S = 144; o_ = A["band_off"]; J = json.load(open(os.path.join(A["out"], "layout_skirt.json"))); V_, F_, U_ = [], [], []
    rows = [(-.5, -.0025), (-.49, -.0003), (-.42, .0003), (-.1, 0), (.42, .0003), (.49, -.0003), (.5, -.0025), (.46, -.007)]
    P = lambda a, z, off: (hips.x + (wenv(z, a / (2 * math.pi) * 96 % 96) + o_ + off) * math.cos(a), hips.y + (wenv(z, a / (2 * math.pi) * 96 % 96) + o_ + off) * math.sin(a), z)
    for t, d in rows:
        for k in range(S): V_.append(P(2 * math.pi * k / S, z0 + t * H, d))
    rep = J["hem"] / round(J["hem"] / .165); vc = (3 + 5 / 82) * rep / J["length"]      # 腰头裁在格子的藏青段，不带白条
    uv = lambda k, t: (k / S * .84 / J["hem"], vc + t * H / J["length"])
    for i in range(len(rows) - 1):
        for k in range(S):
            F_.append((i * S + k, i * S + (k + 1) % S, (i + 1) * S + (k + 1) % S, (i + 1) * S + k)); U_.append([uv(k, rows[i][0]), uv(k + 1, rows[i][0]), uv(k + 1, rows[i + 1][0]), uv(k, rows[i + 1][0])])
    for deg in (-90 + 40, -90 - 40, 8, 172, 90):            # 裤耳：贴腰头 → 鼓过皮带 → 贴腰头
        a = math.radians(deg); w = .0045 / .14; L_ = [(-.47, .0008), (-.42, .0050), (0, .0056), (.42, .0050), (.47, .0008)]; b = len(V_)
        for t, d in L_:
            for x, e in ((-1, 0), (-.8, .0009), (.8, .0009), (1, 0)): V_.append(P(a + x * w, z0 + t * H, d + e))
        for i in range(4):
            for k in range(3): F_.append((b + i * 4 + k, b + i * 4 + k + 1, b + i * 4 + k + 5, b + i * 4 + k + 4)); U_.append([(.012 + .01 * kk / J["hem"], vc + L_[ii][0] * H / J["length"]) for kk, ii in ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))])
    me = bpy.data.meshes.new("Band"); me.from_pydata(V_, [], F_); ul = me.uv_layers.new(name="Pattern")
    for f, u in zip(me.polygons, U_):
        f.use_smooth = True
        for lp, q in zip(f.loop_indices, u): ul.data[lp].uv = q
    o = bpy.data.objects.new("Band", me); sc.collection.objects.link(o); return o


# ---------------------------------------------------------------- 碰撞体：身体（摩擦 1）+ 小臂和手（摩擦 0，hand_col=0 不要）
def body_part(b, keep_hand):
    """复制一份身体网格，只留（keep_hand=True）或去掉小臂和手（按最大权重的骨头分）。"""
    px = b.copy()
    px.data = b.data.copy()
    px.name = b.name + ("_HandCollider" if keep_hand else "_Collider")
    sc.collection.objects.link(px)
    pbm = bmesh.new()
    pbm.from_mesh(px.data)
    dl = pbm.verts.layers.deform.active
    names = {g.index: g.name for g in b.vertex_groups}
    kill = []
    for v in pbm.verts:
        w = v[dl]
        main = names.get(max(w.items(), key=lambda kv: kv[1])[0], "") if w else ""
        if any(k in main for k in (("Hand",) if A["forearm"] else ("ForeArm", "Hand"))) != keep_hand:
            kill.append(v)
    bmesh.ops.delete(pbm, geom=kill, context="VERTS")
    pbm.to_mesh(px.data)
    pbm.free()
    px.hide_render = True
    if not px.data.vertices:
        bpy.data.objects.remove(px)
        return None
    px.modifiers.new("Collision", "COLLISION")
    px.collision.thickness_outer = A['col_out']
    px.collision.cloth_friction = 0.0 if keep_hand else 1.0
    return px


def make_colliders():
    return [o for o in (body_part(b, False) for b in bodies) if o]


colliders = make_colliders()


def add_cloth(obj, mass, bend, frames, pin=None):
    cl = obj.modifiers.new("Cloth", "CLOTH")
    s = cl.settings
    s.quality = 10
    s.mass = mass
    s.tension_stiffness = s.compression_stiffness = 15
    s.shear_stiffness = 5
    s.bending_stiffness = bend
    s.tension_damping = s.compression_damping = s.shear_damping = 5
    s.air_damping = 1.0
    if pin:
        s.vertex_group_mass = pin
        s.pin_stiffness = 20.0
    c = cl.collision_settings
    c.collision_quality = 4
    c.distance_min = 0.006
    c.use_self_collision = True
    c.self_distance_min = 0.004
    cl.point_cache.frame_start, cl.point_cache.frame_end = 1, frames
    return cl



# ---------------------------------------------------------------- A 字姿势（缝合在这个姿势下做）
# T 字姿势缝出来的衣服，胳膊一放下腋下和后背全是多余的布，跑起来堆成一坨；Marvelous Designer 的人台也是 A 字姿势。
def set_apose(deg):
    ad_ = arm.animation_data or arm.animation_data_create()
    ad_.action = None
    arm.data.pose_position = "POSE"
    for pb in arm.pose.bones:                 # 导入后骨头上还留着动作某一帧的姿势，先清回静止姿势
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    for side, bn in ((1, "mixamorig:LeftArm"), (-1, "mixamorig:RightArm")):
        pb = arm.pose.bones[bn]
        bpy.context.view_layer.update()
        head = arm.matrix_world @ pb.head
        R = Matrix.Translation(head) @ Matrix.Rotation(math.radians(deg) * side, 4, "Y") @ Matrix.Translation(-head)
        pb.matrix = arm.matrix_world.inverted() @ R @ arm.matrix_world @ pb.matrix
    for side, bn in ((1, "mixamorig:LeftUpLeg"), (-1, "mixamorig:RightUpLeg")):     # 腿也往外张一点，裤子的内缝才过得去
        if not A["leg_apose"]:
            break
        pb = arm.pose.bones[bn]
        bpy.context.view_layer.update()
        head = arm.matrix_world @ pb.head
        R = Matrix.Translation(head) @ Matrix.Rotation(-math.radians(A["leg_apose"]) * side, 4, "Y") @ Matrix.Translation(-head)
        pb.matrix = arm.matrix_world.inverted() @ R @ arm.matrix_world @ pb.matrix
    bpy.context.view_layer.update()


# ---------------------------------------------------------------- 第一段 a：裙子先垂好
dg = bpy.context.evaluated_depsgraph_get()
def freeze(obj, name, weld_pairs=()):
    """取当前帧模拟结果做成新物体（世界坐标）；缝线连起来的顶点（可能一串）挪到平均位置焊成一个，删松散边。"""
    ev = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    par = {}

    def root(i):
        while par.get(i, i) != i:
            i = par[i]
        return i
    for i, j in weld_pairs:
        ri, rj = root(i), root(j)
        if ri != rj:
            par[rj] = ri
    groups = {}
    for i in set(par) | set(par.values()):
        groups.setdefault(root(i), []).append(i)
    tmap = {}
    for r, mem in groups.items():
        mid = sum((bm.verts[i].co for i in mem), Vector()) / len(mem)
        for i in mem:
            bm.verts[i].co = mid
            if i != r:
                tmap[bm.verts[i]] = bm.verts[r]
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
    if tmap:
        bmesh.ops.weld_verts(bm, targetmap=tmap)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.transform(obj.matrix_world)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    for g in obj.vertex_groups:                           # 顶点组数据跟着网格走，名字要重建
        o.vertex_groups.new(name=g.name)
    return o


def drape_skirt(around):
    skirt0 = make_skirt(around)
    n = A["skirt_settle"]
    sc.frame_start, sc.frame_end = 1, n
    add_cloth(skirt0, A["skirt_mass"], A["skirt_bend"], n, pin="Pin").settings.compression_stiffness = A["skirt_comp"]
    for f in range(1, n + 1):
        sc.frame_set(f)
    o = freeze(skirt0, "Skirt")
    zw = hips.z + A["waist"]; hb = A["sash"] / 2 + .004; pl = waist_line()        # 裙腰从腰带底下出来，不许鼓到腰带外面
    lv_ = [waist_profile(zw - hb - .01 * i, bodies, 96) for i in range(8)]          # 身体在各高度的半径：裙子不许收进胯里
    if A["wb"]:                                            # 腰头以下 8 cm：不高出腰臀面太多，也不陷进去
        for v in o.data.vertices:
            dz = zw - A["sash"] / 2 - v.co.z
            if dz > .08: continue
            d = Vector((v.co.x - hips.x, v.co.y - hips.y)); r = d.length; w_ = wenv(v.co.z, ang96(d)); hi = w_ + .0105 + max(0, dz) * .10 + max(0, dz - .05) * 1.5; n = max(w_ + .0065, min(r, hi)); v.co.x = hips.x + d.x / r * n; v.co.y = hips.y + d.y / r * n
        bpy.data.objects.remove(skirt0); return o
    for v in o.data.vertices:
        dz = zw - hb - v.co.z
        if dz > .06: continue
        d = Vector((v.co.x - hips.x, v.co.y - hips.y)); r = d.length; j = int((math.degrees(math.atan2(d.y, d.x)) % 360) / 360 * 96) % 96
        n = pl[j] + .002 if dz <= .003 else min(r, pl[j] + .004 + dz * .5 + max(0, dz - .04) * 1.5)
        if dz > .003: g_ = min(6.999, dz / .01); i_ = int(g_); n = max(n, lv_[i_][j] * (1 - g_ + i_) + lv_[i_ + 1][j] * (g_ - i_) + .004)
        v.co.x = hips.x + d.x / r * n; v.co.y = hips.y + d.y / r * n
    bpy.data.objects.remove(skirt0)
    return o


GC = {}


def build_pattern_panels(around):
    """网上的版型（GarmentCode JSON）→ 和 build_shirt_panels 一样的带缝线物体。
    比例：肩点对到 sp_x；高度：领侧点对到 top；前后身片、袖子、帽子按名字挪到 X Bot 身边。UV = 裁片平面坐标，印花直接画在平面上。"""
    import gc_pattern
    lib = os.path.join(HERE, "..", "assets", "garmentcode")

    def path(x):
        return x if os.path.exists(x) else os.path.join(lib, x + "_specification.json")
    P = gc_pattern.Pattern(path(A["pattern"]))
    if A["keep"]:
        P.keep(A["keep"].split(","))
    if A["sleeves"]:
        P.take_sleeves(gc_pattern.Pattern(path(A["sleeves"])))
    top_anchor = P.shoulder() is not None                  # 有身片：肩点对齐；只有裤子 / 半裙：裤腰对到 pants_top
    if top_anchor:
        s = A["fit"] or A["sp_x"] / P.shoulder()[0]
        P.scale(s, A["fit_z"] or None)
    else:
        s = A["fit"] or 1.0                                # GarmentCode 的平均人台和 X Bot 臀围差不多
        cr = P.crotch()
        if cr:                                             # 裤子：裆以下对 X Bot 的裆到脚踝，立裆再单独压到裆到裤腰
            yt, yc, yb = max(cr.values(), key=lambda t: t[1])
            sz = A["fit_z"] or (A["pants_crotch"] - A["pants_hem"]) / (yc - yb)
            P.scale(s, sz)
            P.rise((A["pants_top"] - A["pants_crotch"]) / ((yt - yc) * sz))
            print(f"[sewn] pants: rise {(yt-yc)*sz*100:.0f} -> {(A['pants_top']-A['pants_crotch'])*100:.0f}cm  inseam {(yc-yb)*sz*100:.0f}cm")
        else:
            P.scale(s, A["fit_z"] or (A["pants_top"] - A["pants_hem"]) / P.height())
    P.lengthen(A["lengthen"])
    if A["close_slits"]:
        P.close_slits()
    if A["cut"]:
        P.cut(A["cut"], A["cut_up"], A["cut_below"], A["cut_flare"])
    P.merge_centre()
    for k, p in P.panels.items():
        if "hood" in k and A["hood_z"] != 1.0:             # 帽子只压矮领口以上的部分，领口弧长不变
            p["edges"] = [[Vector((q.x, q.y * A["hood_z"] if q.y > 0 else q.y)) for q in e] for e in p["edges"]]
    if top_anchor:
        dz = A["top"] - P.shoulder()[1]
    else:
        dz = A["pants_top"] - max(P.place(k, q).z for k, p in P.panels.items() for e in p["edges"] for q in e)
    BV = [o.matrix_world @ v.co for o in around for v in o.data.vertices]

    def body_y(x0, x1, z0, z1):
        """身体在这块范围里的前后范围；裤片、裙片按自己盖住的那段身体摆，前片在最前面再往前 gap。"""
        ys = [v.y for v in BV if x0 < v.x < x1 and z0 < v.z < z1]
        return (min(ys) - A["gap"], max(ys) + A["gap"]) if ys else None
    if top_anchor:
        zs_ = [P.place(k, q).z + dz for k, p in P.panels.items() if "torso" in k for e in p["edges"] for q in e]
        xs_ = max(abs(P.place(k, q).x) for k, p in P.panels.items() if "torso" in k for e in p["edges"] for q in e)
        yf, yb = body_y(-xs_, xs_, min(zs_), A["top"])
    ay = (arm.matrix_world @ arm.data.bones["mixamorig:LeftArm"].head_local).y
    head = [o.matrix_world @ v.co for o in around for v in o.data.vertices if (o.matrix_world @ v.co).z > A["top"] + 0.12]
    hx, hy0, hy1 = max(abs(v.x) for v in head), min(v.y for v in head), max(v.y for v in head)
    zall = [P.place(k, q).z + dz for k, p in P.panels.items() for e in p["edges"] for q in e]
    print(f"[sewn] pattern {os.path.basename(A['pattern'])} scale {s:.3f} z {min(zall):.3f}..{max(zall):.3f}  chest {2*sum(max(abs(q.x) for e in P.panels[k]['edges'] for q in e) for k in P.panels if 'torso' in k)*100:.0f}cm"
          f"  head x±{hx:.3f} y {hy0:.3f}..{hy1:.3f} top {max(v.z for v in head):.3f}")
    count = {}
    for a_, b_ in P.stitches:                              # 缝在一起的两条边点数一样
        n = max(1, round(max(plen(P.panels[k]["edges"][i]) for k, i in (a_, b_)) / A["h"]))
        count[a_] = count[b_] = n
    off2, size = P.layout()
    GC.update(P=P, off=off2, size=size)
    allv, allf, uv, eidx, groups = [], [], [], {}, {"Cuff": [], "Hood": [], "Torso": []}
    for k, p in P.panels.items():
        names = list(range(len(p["edges"])))
        edges = dict(enumerate(p["edges"]))
        cnt = {i: count.get((k, i)) or max(1, round(plen(edges[i]) / A["h"])) for i in names}
        co, tris, ei = mesh_panel(edges, names, cnt)
        side = 1 if "left" in k else -1
        W = [P.place(k, q) + Vector((0, 0, dz)) for q in co]
        front = P.place(k, co[0]).y < 0
        out = Vector((0, -1 if front else 1, 0))
        if "sleeve" in k:
            capv = max((W[i] for i in range(len(co))), key=lambda v: v.z)                     # 袖山顶 → 肩点外 1 cm
            y = ay + (-1 if k.endswith("_f") else 1) * (0.06 + A["gap"])
            zsp = A["top"] - (A["sp_x"] - A["neck_w"]) * math.tan(math.radians(A["shoulder_slope"]))
            mv = Vector((side * (A["sp_x"] + 0.012) - capv.x, 0, zsp + 0.01 - capv.z))
            W = [Vector((v.x + mv.x, y, v.z + mv.z)) for v in W]
            out = Vector((0, -1 if k.endswith("_f") else 1, 0))
            groups["Cuff"] += [len(allv) + j for i in names if (k, i) not in count for j in ei[i]]
        elif "hood" in k:
            ym = 0.5 * (min(v.y for v in W) + max(v.y for v in W))
            W = [Vector((side * max(abs(v.x), hx + 0.03), v.y - ym + 0.5 * (hy0 + hy1) + 0.01, v.z)) for v in W]
            out = Vector((side, 0, 0))
            groups["Hood"] += range(len(allv), len(allv) + len(co))
        elif "torso" in k:
            W = [Vector((v.x, yf if front else yb, v.z)) for v in W]
            groups["Torso"] += range(len(allv), len(allv) + len(co))
        else:                                              # 裤片、裙片
            r = body_y(min(v.x for v in W), max(v.x for v in W), min(v.z for v in W), max(v.z for v in W))
            W = [Vector((v.x, r[0] if front else r[1], v.z)) for v in W]
        print(f"[sewn]   panel {k:14s} x {min(v.x for v in W):.2f}..{max(v.x for v in W):.2f} y {min(v.y for v in W):.2f}..{max(v.y for v in W):.2f} z {min(v.z for v in W):.2f}..{max(v.z for v in W):.2f}")
        o_ = len(allv)
        allv += W
        uv += [(q + off2[k]) / size for q in co]
        a, b, c = (W[i] for i in tris[0])
        flip = (b - a).cross(c - a).dot(out) < 0
        allf += [tuple(o_ + i for i in (t[::-1] if flip else t)) for t in tris]
        for i in names:
            eidx[(k, i)] = [o_ + j for j in ei[i]]
    pairs = []
    for a_, b_ in P.stitches:                              # 方向：两端离得近的那种接法
        ea, eb = eidx[a_], eidx[b_]
        d0 = (allv[ea[0]] - allv[eb[0]]).length + (allv[ea[-1]] - allv[eb[-1]]).length
        d1 = (allv[ea[0]] - allv[eb[-1]]).length + (allv[ea[-1]] - allv[eb[0]]).length
        la, lb = plen(P.panels[a_[0]]["edges"][a_[1]]), plen(P.panels[b_[0]]["edges"][b_[1]])
        print(f"[sewn]   seam {a_[0]}:{a_[1]} - {b_[0]}:{b_[1]}  {la*100:.1f} / {lb*100:.1f} cm" + ("  <-- 长度差大" if abs(la - lb) > 0.02 else ""))
        pairs += zip(ea, eb if d0 <= d1 else eb[::-1])
    pairs = list(dict.fromkeys(tuple(p) for p in pairs if p[0] != p[1]))
    me = bpy.data.meshes.new("PatternPanels")
    me.from_pydata([tuple(v) for v in allv], pairs, allf)
    ul = me.uv_layers.new(name="Pattern")
    for lp in me.loops:
        ul.data[lp.index].uv = uv[lp.vertex_index]
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.join_triangles(bm, faces=bm.faces[:], angle_face_threshold=math.radians(10), angle_shape_threshold=math.radians(50))
    bm.to_mesh(me)
    bm.free()
    print(f"[sewn] pattern panels={len(P.panels)} verts={len(allv)} faces={len(me.polygons)} seam pairs={len(pairs)} layout {size:.2f}m")
    o = bpy.data.objects.new("PatternPanels", me)
    sc.collection.objects.link(o)
    for g, ids in groups.items():
        o.vertex_groups.new(name=g).add(ids, 1.0, "REPLACE")
    if A["waist_shrink"] and not top_anchor:                # 松紧裤腰：腰上 5 cm 缝的时候收紧（布料 shrink），收好的形状就是第二段的静止形状
        zt = max(v.z for v in allv)
        wg = o.vertex_groups.new(name="Waist")
        for i, v in enumerate(allv):
            w = 1 - (zt - v.z) / 0.05
            if w > 0:
                wg.add([i], min(1.0, w), "REPLACE")
    return o, pairs


def print_texture():
    """在裁片平面图上画布：底色、条纹（stripes=条宽，米，按裁片直丝）、胸前图案（print=图片，前身片中线，离领侧点 print_top）。
    另存一张带裁片轮廓的模板 pattern_template.svg，图案师照着画就行。"""
    import numpy as np
    P, off, size, N = GC["P"], GC["off"], GC["size"], A["tex"]
    lin = lambda c: np.array([float(x) for x in c.split(",")], dtype=np.float32)
    srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-6), 1 / 2.4) - 0.055)
    img = np.ones((N, N, 4), dtype=np.float32)
    img[..., :3] = srgb(lin(A["cloth_color"]))
    if A["stripes"] > 0:
        yy = (np.arange(N) + 0.5) / N * size
        for k, p in P.panels.items():                      # 每片按自己在身上的高度对条：侧缝两边同高，条纹接得上
            pts = [q + off[k] for e in p["edges"] for q in e]
            x0, x1 = (int(f(q.x for q in pts) / size * N) for f in (min, max))
            y0, y1 = (int(f(q.y for q in pts) / size * N) for f in (min, max))
            on = np.floor((yy[y0:y1 + 1] - off[k].y) / A["stripes"]) % 2 == 0
            img[y0:y1 + 1, x0:x1 + 1][on, :, :3] = srgb(lin(A["accent"]))
    if A["print"]:
        src = bpy.data.images.load(os.path.abspath(A["print"]))
        w, h = src.size
        a = np.array(src.pixels[:], dtype=np.float32).reshape(h, w, 4)
        fk = "ftorso" if "ftorso" in P.panels else "left_ftorso"
        o = off[fk]
        tw = int(A["print_w"] / size * N)
        th = int(tw * h / w)
        cx = o.x / size * N
        top = max(q.y for e in P.panels[fk]["edges"] for q in e if abs(q.x) < 1e-4)      # 前中领口点
        x0, y1 = int(cx - tw / 2), int((o.y + top - A["print_top"]) / size * N)
        iy = (np.arange(th) * h // th)[:, None]
        ix = (np.arange(tw) * w // tw)[None, :]
        # 缩小时取块平均，边缘不锯齿
        f = max(1, w // tw)
        b = a[:h // f * f, :w // f * f].reshape(h // f, f, w // f, f, 4).mean((1, 3)) if f > 1 else a
        dec = b[np.minimum(iy * b.shape[0] // h, b.shape[0] - 1), np.minimum(ix * b.shape[1] // w, b.shape[1] - 1)]
        reg = img[y1 - th:y1, x0:x0 + tw]
        reg[..., :3] = reg[..., :3] * (1 - dec[..., 3:]) + dec[..., :3] * dec[..., 3:]
    im = bpy.data.images.new("PatternPrint", N, N)
    im.pixels.foreach_set(img.ravel())
    im.filepath_raw = os.path.join(A["out"], "pattern_print.png")
    im.file_format = "PNG"
    im.save()
    im.pack()
    with open(os.path.join(A["out"], "pattern_template.svg"), "w") as fh:
        fh.write(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {size*1000:.0f} {size*1000:.0f}">'
                 f'<image xlink:href="pattern_print.png" href="pattern_print.png" width="{size*1000:.0f}" height="{size*1000:.0f}"/>')
        for k, p in P.panels.items():
            d = " ".join(f"{(q.x+off[k].x)*1000:.1f},{(size-q.y-off[k].y)*1000:.1f}" for e in p["edges"] for q in e[:-1])
            fh.write(f'<polygon points="{d}" fill="none" stroke="#111" stroke-width="2"/>')
        fh.write("</svg>")
    m = bpy.data.materials.new("PrintedCloth")
    m.use_nodes = True
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = im
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.9
    return m


def snap_pants(o):
    """裤腰并到同一条腰线；腰到臀之间多出来的鼓包收到「臀形 + 1.2 cm」以内（不然像马裤）。"""
    zw = hips.z + A["waist"]; hb = A["sash"] / 2; D = .17; p0 = waist_line(); p1 = waist_profile(zw - D, bodies, 96); lv = [waist_profile(zw - hb - D * i / 8, bodies, 96) for i in range(9)]
    bm = bmesh.new(); bm.from_mesh(o.data)                 # 上沿拉平到腰线，裤腰底下不露缝
    for v in bm.verts:
        if v.co.z > zw - .09 and any(len(e.link_faces) == 1 for e in v.link_edges): v.co.z = zw + hb * .3
    bm.to_mesh(o.data); bm.free()
    for v in o.data.vertices:
        dz = zw - hb - v.co.z
        if dz > D: continue
        s = min(1, max(0, dz / D)); s = s * s * (3 - 2 * s); d = Vector((v.co.x - hips.x, v.co.y - hips.y)); r = d.length; j = int((math.degrees(math.atan2(d.y, d.x)) % 360) / 360 * 96) % 96
        tr = p0[j] - .001 + (max(p1[j] + .006, p0[j]) - p0[j]) * s
        if dz > 0: g_ = dz / D * 8; i_ = min(7, int(g_)); tr = max(tr, (lv[i_][j] * (1 - g_ + i_) + lv[i_ + 1][j] * (g_ - i_)) + .007)
        if dz <= 0 or r > tr or r < tr - .03 * (.2 + s): v.co.x = hips.x + d.x / r * tr; v.co.y = hips.y + d.y / r * tr
    z1, z2 = zw - hb - D, zw - .62                         # 臀到膝拉一条直线：外侧和后面鼓的收回来、凹的撑出去（牛仔布挺，不会贴着大腿凹进去）
    for ax, sg, c0 in ((0, -1, .09), (0, 1, .09)):
        h_ = hips.x if ax == 0 else hips.y; zs = [z1 + (z2 - z1) * i / 24 for i in range(25)]
        ws = [max([sg * (v.co[ax] - h_) for v in o.data.vertices if abs(v.co.z - z) < .012] or [0]) for z in zs]; print("[look] 裤侧", ax, sg, [round(w_, 3) for w_ in ws[::4]])
        for v in o.data.vertices:
            g_ = (z1 - v.co.z) / (z1 - z2) * 24; x = sg * (v.co[ax] - h_)
            if not 0 <= g_ < 24 or x < c0: continue
            i_ = int(g_); m = ws[i_] * (1 - g_ + i_) + ws[i_ + 1] * (g_ - i_); lim = ws[0] + (ws[24] - ws[0]) * g_ / 24
            v.co[ax] = h_ + sg * (c0 + (x - c0) * max(.6, min(1.5, (lim - c0) / (m - c0))))
    bm = bmesh.new(); bm.from_mesh(o.data)                 # 臀下的深褶坑磨平（只磨臀到膝上这一段，两头渐变）
    dg_ = bpy.context.evaluated_depsgraph_get(); tr_ = []
    for b_ in bodies:
        e_ = b_.evaluated_get(dg_); m_ = e_.to_mesh(); tr_.append(BVHTree.FromPolygons([b_.matrix_world @ q_.co for q_ in m_.vertices], [tuple(f_.vertices) for f_ in m_.polygons])); e_.to_mesh_clear()
    for it in range(44):
        new = {}
        if it >= 20:                                       # 磨的同时保持在身体外 0.9 cm
            for v in bm.verts:
                if not .50 < v.co.z < z1 + .05: continue
                h_ = min((t_.find_nearest(v.co) for t_ in tr_), key=lambda q_: q_[3]); g_ = (v.co - h_[0]).dot(h_[1])
                if g_ < .009: v.co += h_[1] * (.009 - g_)
        if it >= 42: continue
        for v in bm.verts:
            k_ = min(1, max(0, (z1 + .04 - v.co.z) / .06)) * min(1, max(0, (v.co.z - .52) / .12))
            if k_ > 0 and v.link_edges: new[v] = v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges), .5 * k_)
        for v, c_ in new.items(): v.co = c_
    bm.to_mesh(o.data); bm.free()


def sleeve_verts(o):
    """整圈都落在版图袖片上的点（袖片在版图上半截）。"""
    me = o.data; ul = me.uv_layers.get("Pattern"); lo = {}
    if not ul or not A["tuck"]: return set()
    for lp in me.loops: lo[lp.vertex_index] = min(lo.get(lp.vertex_index, 9), ul.data[lp.index].uv.y * 1.24)
    return {i for i, y in lo.items() if y > .70}


def sew_shirt(around):
    if A["pattern"].startswith("draft"):
        import importlib.util as iu; sp_ = iu.spec_from_file_location("pants_draft", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pants_draft.py")); m_ = iu.module_from_spec(sp_); sp_.loader.exec_module(m_)
        return m_.draft(A["pattern"].split(":")[1], bodies, arm, hips, hips.z + A["waist"], A["sash"] / 2, waist_line(), A["pants_hem"], A["out"], wenv if A["wb"] else None, (A["pants_hemc"], A["pants_ease"], A["pants_thigh"], A["pants_knee"]) if A["pants_hemc"] else None, (wenv(1) and (_ENV[0], _ENV[2])) if A["wb"] else None)
    shirt0, pairs = (build_pattern_panels if A["pattern"] else build_shirt_panels)(around)
    n = A["settle"]
    sc.frame_start, sc.frame_end = 1, n
    c1 = add_cloth(shirt0, 0.15, A["shirt_bend"], n)
    s1 = c1.settings
    s1.use_sewing_springs = True
    s1.sewing_force_max = 0.0            # 0 = 不限
    s1.shrink_min = 0.0
    if A["back_dart"] and not A["pattern"]:
        g_ = shirt0.vertex_groups.new(name="Waist"); zw_ = hips.z + A["waist"] + A["lift"]; m_ = max(A["back_dart"], A["front_dart"]); mid = [v.co.y for v in shirt0.data.vertices]; mid = (min(mid) + max(mid)) / 2; n_ = 0; slv_ = sleeve_verts(shirt0)
        for v in shirt0.data.vertices:
            u = v.co.z - zw_; k = max(0, 1 - max(0, u - .02) / .15) * (1 if u > -.05 else .6); k = k * k * (3 - 2 * k) * (A["back_dart"] if v.co.y > mid else A["front_dart"]) / m_
            if k > .01 and abs(v.co.x - hips.x) < .30 and v.index not in slv_: g_.add([v.index], k, "REPLACE"); n_ += 1
        A["waist_shrink"] = m_; print("[waist] 衬衫收省", n_, "点")
    if "Waist" in shirt0.vertex_groups:
        s1.vertex_group_shrink = "Waist"
        s1.shrink_max = A["waist_shrink"]
    ew = s1.effector_weights               # 缝好以前关重力，不然几片先掉下去
    for f, g in ((1, 0.0), (A["sew_frames"], 0.0), (A["sew_frames"] + 8, 1.0)):
        ew.gravity = g
        ew.keyframe_insert("gravity", frame=f)
    t0 = time.time()
    for f in range(1, n + 1):
        sc.frame_set(f)
        if f % 10 == 0 or f == n:
            ev = shirt0.evaluated_get(dg)
            gaps = sorted((ev.data.vertices[i].co - ev.data.vertices[j].co).length for i, j in pairs)
            print(f"[sewn] sew f{f} seam gap median={gaps[len(gaps)//2]*100:.1f}cm max={gaps[-1]*100:.1f}cm")
            if f == n:
                worst = sorted(pairs, key=lambda p: -(ev.data.vertices[p[0]].co - ev.data.vertices[p[1]].co).length)[:6]
                for i, j in worst:
                    a, b = ev.data.vertices[i].co, ev.data.vertices[j].co
                    print(f"[sewn]   open seam {(a-b).length*100:.1f}cm at ({a.x:.2f},{a.y:.2f},{a.z:.2f}) <-> ({b.x:.2f},{b.y:.2f},{b.z:.2f})")
    print(f"[sewn] sewing sim {time.time() - t0:.1f}s")
    o = freeze(shirt0, "Shirt", pairs)
    bpy.data.objects.remove(shirt0)
    return o


def as_collider(o, on):
    if on:
        o.modifiers.new("Collision", "COLLISION")
        o.collision.thickness_outer = 0.004
    else:
        o.modifiers.remove(o.modifiers["Collision"])


if A["tuck"]:
    # 塞进去：A 字姿势先缝 T 恤；再回 T 字姿势（A 字的手会把裙摆撑成桌布），裙腰按 T 恤量，T 恤当碰撞体垂裙子
    set_apose(A["apose"])
    sash = belt = trim = vest = band = None
    shirt = sew_shirt(bodies)
    if A["vest"]:
        vest, trim = make_vest(shirt)
    if A["cinch"]:
        cinch(shirt)
    if A["shirt_collar"]:
        add_shirt_collar(shirt)
    elif A["collar"]:
        add_collar(shirt)
    trim = make_trim(shirt) if A["tie"] else trim
    as_collider(shirt, True)
    arm.data.pose_position = "REST"
    skirt = drape_skirt(bodies + [shirt])
    as_collider(shirt, False)
    sash = make_sash(bodies + [shirt, skirt]) if A["sash"] else None
    band = make_band() if A["belt_h"] else None
    belt = make_buckle(sash) if A["belt"] else None
    set_apose(A["apose"])
elif not A["skirt"]:
    set_apose(A["apose"])
    shirt, skirt = sew_shirt(bodies), None
    sash = belt = trim = vest = band = None
    if A["cuff3d"]:
        turn_up(shirt)
        if not A['pattern'].startswith('draft'): snap_pants(shirt)
else:
    # 盖在外面：T 字姿势先垂裙子，再 A 字姿势在裙子外面缝 T 恤（下摆会搭在裙摆的斜面上，加长也下不去）
    skirt = drape_skirt(bodies)
    as_collider(skirt, True)
    set_apose(A["apose"])
    shirt = sew_shirt(bodies + [skirt])
    as_collider(skirt, False)
if not A["skirt"]:
    for o in colliders:                                    # 下摆没塞进裙子：身体摩擦大了布会卡在腰上，下摆越跑越高
        o.collision.cloth_friction = A["run_fric"]
if A["hand_col"]:
    # 小臂和手只在第二段（跑步）加：缝合、垂裙时加上，裙子会垂短 4 cm（手的碰撞体在姿势切换时把裙子顶上去）
    colliders += [o for o in (body_part(b, True) for b in bodies) if o]
zs = [v.co.z for v in shirt.data.vertices]
print(f"[sewn] shirt welded verts={len(shirt.data.vertices)} z {min(zs):.3f}..{max(zs):.3f} (target hem {A['hem']:.2f}) skirt verts={len(skirt.data.vertices) if skirt else 0}")
garments = [o for o in (shirt, skirt, sash, belt, trim, vest, band) if o]


brc.set_mat(shirt, print_texture() if A["pattern"] and not A["pattern"].startswith("draft") else brc.simple_mat("ShirtBlue", (0.12, 0.32, 0.7, 1), rough=0.85))
if skirt:
    brc.set_mat(skirt, brc.simple_mat("SkirtPink", (0.85, 0.35, 0.5, 1), rough=0.8))
for b in bodies:
    brc.set_mat(b, brc.simple_mat("BodyGrey", (0.7, 0.72, 0.76, 1), rough=0.5))
for o in garments:
    sub = o.modifiers.new("Subdiv", "SUBSURF")
    sub.show_viewport = False

if A["both"]:                                            # 编辑器：不渲图，存下站姿的网格和给贴图用的 blend，接着做第二段
    import numpy as np
    bpy.context.view_layer.update(); _T = [t for p in shirt.data.polygons for t in ([p.vertices[0], p.vertices[i], p.vertices[i + 1]] for i in range(1, len(p.vertices) - 1))]
    np.savez(os.path.join(A["out"], "rest.npz"), X=np.array([shirt.matrix_world @ v.co for v in shirt.data.vertices], np.float32), tri=np.array(_T))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(A["out"], "sewn_rest.blend"))
    if A["both"] == 2: sys.exit(0)
elif A["stage"] == 1:
    sc.frame_set(1)
    brc.ground(60, z=0)
    brc.setup_render(sc, "EEVEE", (A["res"], A["res"]), 32, view="AgX")
    brc.world_color(sc, (0.18, 0.2, 0.24), 0.6)
    for name, d in (("front", (0.0, -1.0, 0.1)), ("side", (1.0, 0.0, 0.1)), ("back34", (-0.6, 1.0, 0.2)), ("back", (0.0, 1.0, 0.05))):
        cam, center, r = brc.camera_fit(sc, garments, direction=d, lens=45, margin=1.3, name="Cam_" + name)
        if name == "front":
            brc.three_point(sc, center, r, key=120)
        sc.camera = cam
        brc.render_still(os.path.join(A["out"], f"sewn_rest_{name}.png"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(A["out"], "sewn_rest.blend"))
    sys.exit(0)

# ---------------------------------------------------------------- 第二段：穿着跑
sc.frame_start, sc.frame_end = 1, F


def skin_to_rest(obj, weights_fn):
    """obj 网格是 A 字姿势下的世界坐标。按 weights_fn 给每个顶点骨骼权重，再用逆蒙皮换回静止姿势（T 字）的坐标，
    挂骨架修改器后在 A 字姿势下正好还原缝好的形状。"""
    bpy.context.view_layer.update()
    mw, mwi = arm.matrix_world, arm.matrix_world.inverted()
    skin = {pb.name: mw @ pb.matrix @ pb.bone.matrix_local.inverted() @ mwi for pb in arm.pose.bones}
    W = weights_fn(obj)
    names = sorted({n for w in W for n in w})
    gi = {}
    for n in names:
        gi[n] = (obj.vertex_groups.get(n) or obj.vertex_groups.new(name=n))
    for v, w in zip(obj.data.vertices, W):
        M = Matrix(((0,) * 4,) * 4)
        for n, x in w.items():
            M += skin[n] * x
            gi[n].add([v.index], x, "REPLACE")
        v.co = M.inverted() @ v.co
    obj.data.update()
    arm_rest = arm.data.pose_position
    brc.activate(arm, select=[obj])
    bpy.ops.object.parent_set(type="OBJECT", keep_transform=True)
    m = obj.modifiers.new("Armature", "ARMATURE")
    m.object = arm
    obj.modifiers.move(obj.modifiers.find(m.name), 0)


def body_weights(obj):
    """每个顶点：A 字姿势身体上最近的面，按面上顶点的距离插值身体的权重；沿衣服的边平滑 3 次；每点留 4 根骨头。"""
    dgl = bpy.context.evaluated_depsgraph_get()
    be = body.evaluated_get(dgl)
    bme = be.to_mesh()
    tree = BVHTree.FromPolygons([v.co.copy() for v in bme.vertices], [tuple(p.vertices) for p in bme.polygons])
    polys = [tuple(p.vertices) for p in bme.polygons]
    co = [v.co.copy() for v in bme.vertices]
    be.to_mesh_clear()
    bi = body.matrix_world.inverted()
    gname = {g.index: g.name for g in body.vertex_groups}
    bw = [{gname[g.group]: g.weight for g in v.groups if g.weight > 1e-3} for v in body.data.vertices]
    W = []
    for v in obj.data.vertices:
        q = bi @ (obj.matrix_world @ v.co)
        loc, nor, fi, dist = tree.find_nearest(q)
        acc = {}
        ids = polys[fi]
        ds = [1.0 / max(1e-6, (co[i] - loc).length) for i in ids]
        for i, d in zip(ids, ds):
            for n, x in bw[i].items():
                acc[n] = acc.get(n, 0.0) + x * d
        W.append(acc)
    nb = [[] for _ in obj.data.vertices]
    for e in obj.data.edges:
        a_, b_ = e.vertices
        nb[a_].append(b_)
        nb[b_].append(a_)
    for _ in range(3):
        new = []
        for i, w in enumerate(W):
            acc = dict(w)
            for j in nb[i]:
                for n, x in W[j].items():
                    acc[n] = acc.get(n, 0.0) + x
            new.append(acc)
        W = new
    out = []
    for w in W:
        top4 = sorted(w.items(), key=lambda kv: -kv[1])[:4]
        t = sum(x for _, x in top4) or 1.0
        out.append({n: x / t for n, x in top4})
    return out


def shirt_weights(obj):
    """塞进裙子时，裙腰压住的那一圈 T 恤（腰线上下几厘米）改成和裙腰一样只跟 Hips，第二段也钉住：
    不夹住的话大腿一抬就把下摆顶出裙腰，出来就被裙腰挡在外面回不去，越堆越高。"""
    W = body_weights(obj)
    if not A["tuck"]:
        return W
    wz = hips.z + A["waist"]
    for v, w in zip(obj.data.vertices, W):
        t = clamp_band(v.co.z, wz) if v.index not in SLV else 0           # 长袖垂到腰线以下的不算下摆
        if t > 0:
            for n in list(w):
                w[n] *= (1 - t)
            w["mixamorig:Hips"] = w.get("mixamorig:Hips", 0.0) + t
    return W


SLV = sleeve_verts(shirt); print("[sewn] 袖片点", len(SLV))


def clamp_band(z, wz):
    """腰线 wz 上 0.5 cm 往下全 1（塞在裙子里的部分整段跟 Hips：只夹一圈的话下面那截会翻到裙腰外面），往上 3 cm 渐变到 0。"""
    b_ = A['sash'] / 2 + .004
    if z <= wz + b_:
        return 1.0
    return max(0.0, 1 - (z - wz - b_) / 0.03)


skin_to_rest(shirt, shirt_weights)
if skirt:
    skin_to_rest(skirt, lambda o: [{"mixamorig:Hips": 1.0} for _ in o.data.vertices])
if sash:
    skin_to_rest(sash, lambda o: [{"mixamorig:Hips": 1.0} for _ in o.data.vertices])
if band:
    skin_to_rest(band, lambda o: [{"mixamorig:Hips": 1.0} for _ in o.data.vertices])
if belt:
    skin_to_rest(belt, lambda o: [{"mixamorig:Hips": 1.0} for _ in o.data.vertices])
def vest_weights(o):
    """马甲硬挺：借身体权重再抹 14 遍，上臂的份额大半还给肩和上胸，不跟着胳膊折。"""
    W = body_weights(o); me = o.data; nb = [[] for _ in me.vertices]
    for e in me.edges: a, b = e.vertices; nb[a].append(b); nb[b].append(a)
    for w in W:
        for sd_ in ("Left", "Right"):
            m_ = sum(w.pop(k) for k in list(w) if k.startswith("mixamorig:" + sd_) and "Arm" in k or k.startswith("mixamorig:" + sd_ + "Hand"))
            if m_: w["mixamorig:" + sd_ + "Arm"] = m_ * .25; w["mixamorig:" + sd_ + "Shoulder"] = w.get("mixamorig:" + sd_ + "Shoulder", 0) + m_ * .25; w["mixamorig:Spine2"] = w.get("mixamorig:Spine2", 0) + m_ * .5
    for _ in range(14):
        N = []
        for i, w in enumerate(W):
            d = {k: x * .5 for k, x in w.items()}
            for j in nb[i]:
                for k, x in W[j].items(): d[k] = d.get(k, 0) + x * .5 / len(nb[i])
            N.append(d)
        W = N
    return W


if vest:
    from mathutils.kdtree import KDTree
    vw = vest_weights(vest); kz = KDTree(len(vw))
    for v in vest.data.vertices: kz.insert(v.co, v.index)
    kz.balance(); tw = [vw[kz.find(v.co)[1]] for v in trim.data.vertices]
    skin_to_rest(vest, lambda o: vw); skin_to_rest(trim, lambda o: tw)
for t_ in (trim,):
    if not t_ or vest:
        continue
    [t_.modifiers.remove(m) for m in list(t_.modifiers) if m.type == "SUBSURF"]
    brc.activate(arm, select=[t_]); bpy.ops.object.parent_set(type="OBJECT", keep_transform=True)
    sd = t_.modifiers.new("SD", "SURFACE_DEFORM"); sd.target = vest or shirt; bpy.context.view_layer.update()
    brc.activate(t_); print("[look]", t_.name, "bind", bpy.ops.object.surfacedeform_bind(modifier="SD"), sd.is_bound)
print(f"[sewn] skinned to rest pose")

# 钉住：领口/肩线一条（静止姿势最高处往下 pin_top，渐变 4 cm）+ 袖口一圈（缝合前标好的 Cuff 组）
pin = shirt.vertex_groups.new(name="Pin")
hgi = shirt.vertex_groups["Hood"].index if A["pattern"] else -1      # 帽子不参加「最高处」，不然只钉住帽顶
zmax = max(v.co.z for v in shirt.data.vertices if not any(g.group == hgi for g in v.groups))
cgi = shirt.vertex_groups["Cuff"].index
for v in shirt.data.vertices:
    wt = min(1.0, max(0.0, 1 - (zmax - A["pin_top"] - v.co.z) / 0.04))
    if any(g.group == hgi for g in v.groups) and v.co.z > zmax + 0.01:
        wt = 0.0
    wc = A["cuff_pin"] * max((g.weight for g in v.groups if g.group == cgi), default=0.0)
    wb = clamp_band(v.co.z, hips.z + A["waist"]) if A["tuck"] and v.index not in SLV else 0.0   # 静止姿势下 Hips 不动，腰线高度不变
    w = max(wt, wc, wb)
    if v.index >= len(shirt.data.vertices) - shirt.get("n_collar", 0): w = 1.0
    if w > 0.01:
        pin.add([v.index], w, "REPLACE")
print(f"[sewn] shirt pinned verts={sum(1 for v in shirt.data.vertices if any(g.group == pin.index and g.weight > 0.5 for g in v.groups))}")
if skirt:
    zt = max(v.co.z for v in skirt.data.vertices)
    spin = skirt.vertex_groups.get("Pin") or skirt.vertex_groups.new(name="Pin")
    spin.add([v.index for v in skirt.data.vertices if v.co.z > zt - A['sash'] / 2 - .006], 1.0, "REPLACE")
    if A["yoke"]:                                           # 裙育克：腰头往下这一段合着胯走，越往下越松
        zb_ = zt - A['sash'] / 2 - .006
        for v in skirt.data.vertices:
            t_ = (zb_ - v.co.z) / A["yoke"]
            if 0 <= t_ < 1: spin.add([v.index], max(.02, (1 - t_) ** 1.5), "REPLACE")

sh = add_cloth(shirt, A["shirt_mass"], A["shirt_bend"], F, pin="Pin")
sh.settings.pin_stiffness = 50.0
sh.collision_settings.use_self_collision = bool(A["pattern"])     # 有帽子时要开，不然帽子穿进后背
if skirt:
    add_cloth(skirt, A["skirt_mass"], A["skirt_bend"], F, pin="Pin").settings.compression_stiffness = A["skirt_comp"]
    if A["yoke"]: next(m for m in skirt.modifiers if m.type == "CLOTH").settings.pin_stiffness = 30.0
if skirt and A["skirt_col"]:
    col = skirt.modifiers.new("Collision", "COLLISION")
    skirt.collision.thickness_outer = 0.004
for o in garments:                      # Subdiv 放到最后
    if "Subdiv" not in o.modifiers:
        continue
    m = o.modifiers["Subdiv"]
    o.modifiers.move(o.modifiers.find(m.name), len(o.modifiers) - 1)

P = A["preroll"]
act = acts.get(A["anim"]) or next(iter(acts.values()))
# 下层轨道：A 字姿势（只 K 两根上臂的四元数），上层跑步片段影响力 0→1
ad_ = arm.animation_data
ad_.action = None
set_apose(A["apose"])
for bn in ("mixamorig:LeftArm", "mixamorig:RightArm") + (("mixamorig:LeftUpLeg", "mixamorig:RightUpLeg") if A["leg_apose"] else ()):
    pb = arm.pose.bones[bn]
    pb.rotation_mode = "QUATERNION"
    for f in (1, F):
        pb.keyframe_insert("rotation_quaternion", frame=f)
apose_act = ad_.action
apose_act.name = "APose"
ad_.action = None
tr = ad_.nla_tracks.new()
tr.name = "apose"
tr.strips.new("APose", 1, apose_act)
st = brc.loop_action_nla(arm, act, 1, F)
st.use_animated_influence = True
for f, v in ((1, 0.0), (P // 3, 0.0), (P, 1.0)):
    st.influence = v
    st.keyframe_insert("influence", frame=f)
if A["arm_out"]:
    # 最上层（合并模式）：两根上臂往外张 arm_out°。Mixamo 跑步手在胯前面甩，正好扫过裙子，碰撞时会把裙摆整片掀起来；
    # 穿裙子的人手会往外让一点。旋转轴 = 世界前后轴（Y）换到骨头静止局部坐标，和 A 字姿势同一个轴、方向相反
    ad_.action = None
    for side, bn in ((1, "mixamorig:LeftArm"), (-1, "mixamorig:RightArm")):
        pb = arm.pose.bones[bn]
        M = (arm.matrix_world.to_3x3() @ pb.bone.matrix_local.to_3x3()).normalized()
        ax = (M.inverted() @ Vector((0, 1, 0))).normalized()
        pb.rotation_quaternion = Quaternion(ax, -math.radians(A["arm_out"]) * side)
        for f in (1, F):
            pb.keyframe_insert("rotation_quaternion", frame=f)
    out_act = ad_.action
    out_act.name = "ArmOut"
    ad_.action = None
    tro = ad_.nla_tracks.new()
    tro.name = "arm_out"
    so = tro.strips.new("ArmOut", 1, out_act)
    so.blend_type = "COMBINE"
    so.use_animated_influence = True
    for f, v in ((1, 0.0), (P // 3, 0.0), (P, 1.0)):
        so.influence = v
        so.keyframe_insert("influence", frame=f)
if A["speed"] > 0:
    arm.location = (0, 0, 0)
    arm.keyframe_insert("location", frame=P)
    arm.location = (0, -A["speed"] * (F - P), 0)
    arm.keyframe_insert("location", frame=F)
    for fc in brc.fcurves(arm.animation_data.action):
        for kpt in fc.keyframe_points:
            kpt.interpolation = "LINEAR"
            if abs(kpt.co.x - P) < 0.5:
                kpt.interpolation, kpt.easing = "QUAD", "EASE_IN"
sc.frame_set(1)

cams = []
render_at = set()
if A["render"]:
    render_at = {P + int((F - P) * q) for q in (0.25, 0.5, 0.75, 1.0)}
    if A["gif"]:
        render_at |= set(range(P + 1, F + 1, A["gif_step"]))
    if A["rframes"]:
        render_at = {int(x) for x in str(A["rframes"]).split(",")}
    brc.ground(60, z=0)
    brc.setup_render(sc, "EEVEE", (A["res"], A["res"]), 32, view="AgX")
    brc.world_color(sc, (0.18, 0.2, 0.24), 0.6)
    rig = []
    VIEWS = {"side": (1.0, 0.35, 0.22), "front": (0.55, -1.0, 0.18), "back": (-0.45, 1.0, 0.2)}
    for name in A["views"].split(","):
        fit = [shirt] if A["close"] else bodies
        cam, center, r = brc.camera_fit(sc, fit, direction=VIEWS[name], lens=45, margin=1.15, name="Cam_" + name)
        cams.append((name, cam))
        rig.append(cam)
    rig += brc.three_point(sc, center, r, key=120)
    brc.activate(arm, select=rig)
    bpy.ops.object.parent_set(type="OBJECT", keep_transform=True)

if skirt:
    skirt.hide_render = bool(A["hide_skirt"])
t0 = time.time()
dg = bpy.context.evaluated_depsgraph_get()
worst = 0
for f in range(1, 2):
    sc.frame_set(f)
    if f % 12 == 0 and f > P:
        sp = arm.matrix_world @ arm.pose.bones["mixamorig:Spine1"].head
        far = 0
        for o in garments:
            ev = o.evaluated_get(dg)
            far = max(far, max((ev.matrix_world @ v.co - sp).length for v in ev.data.vertices))
        worst = max(worst, far)
        print(f"[sewn] f{f} far={far:.2f}m")
    if f in render_at:
        for name, cam in cams:
            sc.camera = cam
            d = os.path.join(A["out"], name)
            os.makedirs(d, exist_ok=True)
            brc.render_still(os.path.join(d, f"f{f:04d}.png"))
print(f"[sewn] sim+render {time.time() - t0:.1f}s worst={worst:.2f}m", "EXPLODED?" if worst > 1.5 else "ok")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(A["out"], "sewn_garment.blend"))
