"""裤子制版：量身 → 公式 → 前后裁片 → 围成裤筒。轮廓只由版型决定：腰到臀是一段胯弧，臀到裤脚是一条直线（侧缝、内缝、前后中线都是）。
款式只差脚口：STYLE[款]=(脚口围, 臀围松量, 大腿围松量)。直筒 / 收腿 / 阔腿共用同一张版。"""
import math, numpy as np
from types import SimpleNamespace
try:
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
except ImportError: pass                                     # 编辑器后台只借 shape() 画版图，不开 Blender
V3 = lambda p: SimpleNamespace(x=float(p[0]), y=float(p[1]), z=float(p[2]))
STYLE = {"straight": (.45, .025, .07), "tapered": (.35, .025, .055), "wide": (.68, .03, .12)}
KNEE = {"straight": .055, "tapered": .075, "wide": .02}       # 膝围 = 脚口围 + 这个数：大腿收到膝，膝以下直着下去
NAME = {"straight": "直筒", "tapered": "收腿", "wide": "阔腿"}

def table_env(z0_, R_):
    """腰臀面查表：和 look.py 的 wenv 同一个插值。"""
    R_ = np.asarray(R_, float)
    def env(z, q=None):
        g = min(len(R_) - 1.001, max(0, (z0_ - z) / .01)); i = int(g); g -= i; r = R_[i] * (1 - g) + R_[i + 1] * g
        if q is None: return r
        j = int(q); return float(r[j % 96] * (1 - q + j) + r[(j + 1) % 96] * (q - j))
    return env

def shape(P, k_, a_, hips, zw, hb, prof, hem_z, env, size4, say=print):
    """身体点云 + 尺寸 → 每一行（高度）的裁片。P：以胯为 x=0 的身体点；size4 = (脚口围, 臀围松量, 大腿围松量, 膝围比脚口多)。"""
    print = say; hem_c, ease, ease_t, knee = size4; band = lambda z, w=.012: P[np.abs(P[:, 2] - z) < w]
    # ---- 量身
    top = zw + hb * .3; mid = P[(np.abs(P[:, 0]) < .012) & (P[:, 2] > .6) & (P[:, 2] < zw - .1)]; body_c = mid[:, 2].min(); zc = body_c - .015      # 裆底：身体最低点再放 1.5 cm
    zs_ = np.arange(zc + .055, zw - .08, .01); side = [np.abs(band(z)[:, 0]).max() for z in zs_]; zh = float(zs_[int(np.argmax(side))]); xh = max(side)
    seat = max(band(z)[:, 1].max() for z in zs_); bel = min(band(z)[:, 1].min() for z in zs_); e_ = ease / (2 * math.pi)
    t_ = (k_.z - hem_z) / (k_.z - a_.z); hx = abs(k_.x + (a_.x - k_.x) * t_ - hips.x); hy = k_.y + (a_.y - k_.y) * t_
    r_ = hem_c / (2 * math.pi); N = 96; pr = lambda a: prof[int(round(a / (2 * math.pi) * N)) % N]
    wx, wf, wb = pr(0) - .001, pr(1.5 * math.pi) - .001, pr(.5 * math.pi) - .001; z0 = zw - hb                       # 腰带下沿
    X1, F1, B1 = (max(xh, env(zh, 0)) + e_, max(hips.y - bel, env(zh, 72)) + e_, max(seat - hips.y, env(zh, 24)) + e_) if env else (xh + e_, hips.y - bel + e_, seat - hips.y + e_); ln = lambda a, b, z: b + (a - b) * (z - hem_z) / (zh - hem_z)      # 臀 → 脚口的直线
    def curve(w, h, z): t = min(1, max(0, (z0 - z) / (z0 - zh))); return w + (h - w) * (1 - (1 - t) ** 2)              # 腰 → 臀的胯弧
    def sec(z):
        if z >= zh and env:                                  # 真腰头：腰到臀贴着腰臀面，后腰的量由育克收掉，不往外拱
            u = min(1, max(0, (z0 - z) / (z0 - zh))); e = .0065 + (max(e_, .0065) - .0065) * u; return env(z, 0) + e, hips.y, env(z, 72) + e, env(z, 24) + e
        if z >= zh:                                          # 胯比腰带下沿宽得快时，以身体为准 + 0.9 cm
            q = band(min(z, z0 + .005), .014); k = max(0, min(1, (z0 + .012 - z) / .012)); lo = lambda a, b: a + (max(a, b) - a) * k
            return lo(curve(wx, X1, z), np.abs(q[:, 0]).max() + .005), hips.y, lo(curve(wf, F1, z), hips.y - q[:, 1].min() + .005), lo(curve(wb, B1, z), q[:, 1].max() - hips.y + .005)
        xs = ln(X1, hx + rx_, z)
        if z <= zc:                                          # 裆以下：横裆 → 脚口的直线；臀/腹比横裆凸出的部分顺着往下垂 24 cm 收完，臀下不留折台
            q = (z - hem_z) / (zc - hem_z); k = max(0, 1 - (zc - z) / .24); k = k * k * (3 - 2 * k); f = yf_h + (Yc - Dc - yf_h) * q - Xf * k; b = yb_h + (Yc + Dc - yb_h) * q + Xb * k; yl = (f + b) / 2; w = slim(z); return xs - w, yl, yl - f - w, b - yl - w
        t = (z - zc) / (zh - zc); t = t * t * (3 - 2 * t); f0, b0 = Yc - Dc - Xf, Yc + Dc + Xb; f, b = f0 + (hips.y - F1 - f0) * t, b0 + (hips.y + B1 - b0) * t; y0_ = (f0 + b0) / 2; yc = y0_ + (hips.y - y0_) * t; return xs, yc, yc - f, b - yc
    th_ = band(zc - .02); th_ = th_[th_[:, 0] > .004]; Yc = float(th_[:, 1].max() + th_[:, 1].min()) / 2; by = float(np.ptp(th_[:, 1])) / 2; bx = float(np.ptp(th_[:, 0])) / 2; body_t = 2 * math.pi * math.sqrt((bx * bx + by * by) / 2)
    ax_ = ln(X1, hx + r_, zc) / 2; Dc = max(by + .006, math.sqrt(max(1e-4, 2 * ((body_t + ease_t) / (2 * math.pi)) ** 2 - ax_ ** 2)))             # 横裆围 = 大腿围 + 松量，反推前后厚
    Xf = max(0, (Yc - Dc) - (hips.y - F1)) * .9; Xb = max(0, (hips.y + B1) - (Yc + Dc)) * .92       # 臀、腹的凸出量
    lin_k = hem_c + (body_t + ease_t - hem_c) * (k_.z - hem_z) / (zc - hem_z); DK = max(0, (lin_k - hem_c - knee) / (2 * math.pi))
    def slim(z):                                             # 膝围线：膝以下直线，膝到横裆一条缓弧
        if z >= zc: return 0.
        if z <= k_.z: return DK * (z - hem_z) / (k_.z - hem_z)
        u = (zc - z) / (zc - k_.z); return DK * u * u * (3 - 2 * u)
    yb_h, yf_h, rx_ = hy + r_, hy - r_, r_                                                     # 脚口前后缘；小腿肚 / 迎面骨顶到直线时把脚口那头挪一点，线仍是直的
    for z in np.arange(hem_z + .16, zc - .10, .02):
        q = band(z, .016); q = q[q[:, 0] > .004]
        if not len(q): continue
        t = (zc - z) / (zc - hem_z)
        yb_h = max(yb_h, Yc + Dc + (q[:, 1].max() + .010 - Yc - Dc) / t); yf_h = min(yf_h, Yc - Dc + (q[:, 1].min() - .008 - Yc + Dc) / t); u = (zh - z) / (zh - hem_z); rx_ = max(rx_, X1 + (q[:, 0].max() + .008 - X1) / u - hx)
    yb_h, yf_h, rx_ = min(yb_h, hy + r_ + .014), max(yf_h, hy - r_ - .004), min(rx_, r_ + .004); print("[pants] 脚口让位 mm 后 %.0f 前 %.0f 外 %.0f 臀凸 %.0f 腹凸 %.0f" % (1e3 * (yb_h - hy - r_), 1e3 * (hy - r_ - yf_h), 1e3 * (rx_ - r_), 1e3 * Xb, 1e3 * Xf))
    print("[pants] 量身 cm 臀宽 %.1f 大腿围 %.1f 裆高 %.1f" % (xh * 200, body_t * 100, body_c * 100))
    inner = lambda z: (hx - r_) * (zc - z) / (zc - hem_z)
    # ---- 行（高度）和列（从侧缝到前中 / 后中 / 内缝）
    Rf = .085; rows = list(np.linspace(top, zc + Rf, max(4, round((top - zc - Rf) / .017)))) + [zc + Rf * (1 - math.sin(i / 8 * math.pi / 2)) for i in range(1, 8)] + list(np.linspace(zc, hem_z, round((zc - hem_z) / .019)))
    rows = [float(z) for z in rows]; ic = min(range(len(rows)), key=lambda i: abs(rows[i] - zc)); M = 20
    def row(z, sg):                                          # sg=-1 前片 / +1 后片；返回 M+1 个点（x>=0 一侧）
        xs, yc, df, db = sec(z); d = df if sg < 0 else db
        if z > zc + 1e-6:
            h = min(1, (z - zc) / Rf); al = math.pi - math.asin(math.sqrt(max(0, 1 - (1 - h) ** 2))); rx = xs / (1 - math.cos(al)); xm = -rx * math.cos(al)
        else: xi = inner(z) + slim(z); al = math.pi; rx = (xs - xi) / 2; xm = (xs + xi) / 2
        th = np.linspace(0, al, 200); x = xm + rx * np.cos(th); y = yc + sg * d * np.sin(th)
        if env and z > zh:                                   # 整圈形状都照腰臀面，越往臀越交还给裤筒
            a = np.arctan2(y - hips.y, x) % (2 * math.pi); r = np.array([env(z, q / (2 * math.pi) * N % N) for q in a]) + .0065; k = min(1, (z - zh) / (z0 - zh)); k = k * k * (3 - 2 * k) if z < z0 else 1; r0 = np.hypot(x, y - hips.y); r = np.maximum(r0 + (r - r0) * k, r - .0005); x, y = r * np.cos(a), hips.y + r * np.sin(a)
        elif env and z > zh - .05:                           # 臀围线以下 5 cm 内让位渐渐归零，不留折线，也不碰裆
            a = np.arctan2(y - hips.y, x) % (2 * math.pi); r0 = np.hypot(x, y - hips.y); t_ = (z - zh + .05) / .05; r = r0 + np.clip(np.array([env(zh, q / (2 * math.pi) * N % N) for q in a]) + .0060 - r0, 0, .012) * t_ * t_ * (3 - 2 * t_); x, y = r * np.cos(a), hips.y + r * np.sin(a)
        elif z > z0 - .03:                                   # 腰头一段贴着腰线走
            a = np.arctan2(y - hips.y, x) % (2 * math.pi); r = np.array([prof[int(q / (2 * math.pi) * N) % N] for q in a]) - .001; k = min(1, (z - z0 + .03) / .03); r0 = np.hypot(x, y - hips.y); r = r0 + (r - r0) * k; x, y = r * np.cos(a), hips.y + r * np.sin(a)
        s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))]); q = np.linspace(0, s[-1], M + 1); return np.interp(q, s, x), np.interp(q, s, y), s[-1]
    wc = row(rows[ic], -1)[2]; xh_ = sec(zh)[0]
    return SimpleNamespace(**{k: v for k, v in locals().items() if k not in ("P", "print", "say")})

def outline(D):
    """前片、后片的轮廓（米，x 以片中线为 0，y = 高度）：侧缝一条，内缝 / 前后中线一条。"""
    o = {}
    for n, sg in (("F", -1), ("B", 1)):
        L = [D.row(z, sg)[2] for z in D.rows]; wc = L[D.ic]; off = [L[i] / 2 if i >= D.ic else wc / 2 - .5 * max(0, D.xh_ - D.sec(z)[0]) * (z > D.zh) for i, z in enumerate(D.rows)]
        o[n] = dict(side=[[off[i], z] for i, z in enumerate(D.rows)], inner=[[off[i] - L[i], z] for i, z in enumerate(D.rows)], w=L)
    return o

def draft(style, bodies, arm, hips, zw, hb, prof, hem_z, out, env=None, size4=None, envtab=None):
    size4 = size4 or STYLE[style] + (KNEE[style],); hem_c, ease, ease_t, _ = size4; dg = bpy.context.evaluated_depsgraph_get(); P = []; trees = []
    for b in bodies:
        e = b.evaluated_get(dg); m = e.to_mesh(); q = [b.matrix_world @ v.co for v in m.vertices]; P += [tuple(v) for v in q]; trees.append(BVHTree.FromPolygons(q, [tuple(f.vertices) for f in m.polygons])); e.to_mesh_clear()
    P = np.array(P); P[:, 0] -= hips.x; P = P[np.abs(P[:, 0]) < .36]
    J = lambda n: V3(arm.matrix_world @ arm.pose.bones[n].head); k_, a_, h3 = J("mixamorig:LeftLeg"), J("mixamorig:LeftFoot"), V3(hips); prof = np.asarray(prof, float)
    if envtab: np.savez(out + "/pants_measure.npz", P=P.astype(np.float32), k=[k_.x, k_.y, k_.z], a=[a_.x, a_.y, a_.z], hips=[h3.x, h3.y, h3.z], zw=zw, hb=hb, prof=prof, z0=envtab[0], R=np.array(envtab[1])); env = table_env(envtab[0], envtab[1])
    D = shape(P, k_, a_, h3, zw, hb, prof, hem_z, env, size4); band = lambda z, w=.012: P[np.abs(P[:, 2] - z) < w]
    zc, zh, z0, rows, ic, M, row, sec, top = D.zc, D.zh, D.z0, D.rows, D.ic, D.M, D.row, D.sec, D.top
    V, key, F_, UV = [], {}, [], []
    def vid(p, side_, sg, i, j):
        x, y, z = p; k = ("s", side_, i) if j == 0 else (("c", i, sg if i < ic else 0) if j == M and i <= ic else (("n", side_, i) if j == M else (side_, sg, i, j)))
        if k not in key: key[k] = len(V); V.append([side_ * x + hips.x if not (j == M and i <= ic) else hips.x, y, z])
        return key[k]
    size = 1.62; info = {}; panels = []
    for n, (sd, sg) in enumerate(((1, -1), (-1, -1), (1, 1), (-1, 1))):
        R = [row(z, sg) for z in rows]; wc = R[ic][2]; ids = [[vid((R[i][0][j], R[i][1][j], rows[i]), sd, sg, i, j) for j in range(M + 1)] for i in range(len(rows))]; xh_ = sec(zh)[0]
        def uv(i, j):
            L = R[i][2]; s = L * j / M; off = L / 2 if i >= ic else wc / 2 - .5 * max(0, xh_ - sec(rows[i])[0]) * (rows[i] > zh); return ((.2 + n * .40 + sd * (off - s)) / size, (rows[i] - hem_z + .04) / size)
        info["前" if sg < 0 else "后"] = [r[2] for r in R]; panels.append([uv(i, 0) for i in range(len(rows))] + [uv(i, M) for i in range(len(rows) - 1, -1, -1)])
        for i in range(len(rows) - 1):
            for j in range(M):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]; q = q if sd * sg < 0 else q[::-1]; f = [ids[a][b] for a, b in q]
                if len(set(f)) < 4: continue
                F_.append(f); UV.append([uv(a, b) for a, b in q])
    me = bpy.data.meshes.new("Shirt"); me.from_pydata(V, [], F_); ul = me.uv_layers.new(name="Pattern"); k = 0
    for f in UV:
        for c in f: ul.data[k].uv = c; k += 1
    import bmesh; bm = bmesh.new(); bm.from_mesh(me)                                    # 裆底那道横折磨圆（上下 6 cm）
    for _ in range(14):
        new = {v: v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges), .5 * max(0, 1 - abs(v.co.z - zc) / .06)) for v in bm.verts if abs(v.co.z - zc) < .06 and abs(v.co.x - hips.x) < .13}
        for v, c in new.items(): v.co = c
    bm.to_mesh(me); bm.free()
    push = 0; nin = 0                                                                 # 只保证不进身体，不改轮廓
    for v in me.vertices:
        if v.co.z > z0 + .006: continue
        h = min((t.find_nearest(v.co) for t in trees), key=lambda q: q[3]); g = (v.co - h[0]).dot(h[1])
        if g < .006: push = max(push, .006 - g); nin += 1; v.co += h[1] * (.006 - g)
    bm = bmesh.new(); bm.from_mesh(me)                                                # 推出来的小凸点磨掉，再保证在身体外 4 mm
    for it in range(5):
        new = {v: v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges), .5) for v in bm.verts if hem_z + .06 < v.co.z < z0 - .02}
        for v, c in new.items(): v.co = c
        for v in new:
            h = min((t.find_nearest(v.co) for t in trees), key=lambda q: q[3]); g = (v.co - h[0]).dot(h[1])
            if g < .004: v.co += h[1] * (.004 - g)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.update(); o = bpy.data.objects.new("Shirt", me); bpy.context.scene.collection.objects.link(o); [o.vertex_groups.new(name=g) for g in ("Hood", "Cuff")]
    at = lambda z: 2 * (info["前"][min(range(len(rows)), key=lambda i: abs(rows[i] - z))] + info["后"][min(range(len(rows)), key=lambda i: abs(rows[i] - z))]); cm = lambda x: round(float(x) * 100, 1)
    T = {"款": NAME[style], "腰围": cm(at(z0)), "臀围": cm(at(zh)), "立裆": cm(top - zc), "内长": cm(zc - hem_z), "横裆围": cm(at(zc) / 2), "膝围": cm(at(k_.z) / 2), "脚口围": cm(at(hem_z) / 2)}
    print("[pants] 尺寸表 cm", T, "顶出身体 %d 点 最大 %.1f mm" % (nin, push * 1e3), "verts", len(V)); q_ = band(zh); import mathutils; h_ = [q_[i, :2] for i in mathutils.geometry.convex_hull_2d([tuple(c) for c in q_[:, :2]])]; print("[pants] 身体臀围 cm %.1f" % (100 * sum(np.linalg.norm(h_[i] - h_[i - 1]) for i in range(len(h_)))))
    import json; json.dump({"尺寸": T, "裁片": [[(u * size, w * size) for u, w in p] for p in panels]}, open(out + "/pants_pattern.json", "w"), ensure_ascii=False)
    return o
