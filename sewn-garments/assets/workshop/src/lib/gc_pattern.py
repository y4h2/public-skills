"""读 GarmentCode / GarmentCodeData 的版型 JSON（*_specification.json）：裁片轮廓、缝线、3D 摆放、印花用的平面 UV。纯几何，不碰场景。

单位换成米；坐标从 GarmentCode 的（Y 朝上、脸朝 +Z）换成 Blender 的（Z 朝上、脸朝 -Y）。"""
import json
import math
from mathutils import Vector, Euler


def _curve(e, a, b, n=48):
    """一条边 → 折线。曲率控制点是相对坐标：x 沿边、y 垂直于边（左侧为正），都以边长为 1。"""
    c = e.get("curvature")
    if not c:
        return [a, b]
    kind, ps = ("quadratic", [c]) if isinstance(c, list) else (c["type"], c["params"])
    d = b - a
    perp = Vector((-d.y, d.x))
    if kind == "circle":                       # [半径, 大弧?, 朝右?]
        r, large, right = ps
        L = d.length
        r = max(r, L / 2)
        h = math.sqrt(max(0.0, r * r - L * L / 4))
        sgn = 1 if bool(large) == bool(right) else -1
        ctr = (a + b) / 2 + perp.normalized() * h * sgn
        t0 = math.atan2(a.y - ctr.y, a.x - ctr.x)
        sweep = 2 * math.asin(min(1.0, L / 2 / r))
        sweep = 2 * math.pi - sweep if large else sweep
        sweep = -sweep if right else sweep
        return [a] + [ctr + r * Vector((math.cos(t0 + sweep * i / n), math.sin(t0 + sweep * i / n))) for i in range(1, n)] + [b]
    q = [a] + [a + d * p[0] + perp * p[1] for p in ps] + [b]
    k = len(q) - 1
    return [sum((math.comb(k, j) * (1 - t) ** (k - j) * t ** j * q[j] for j in range(k + 1)), Vector((0, 0)))
            for t in (i / n for i in range(n + 1))]


class Pattern:
    """panels: 名字 → {"edges": [折线…], "T", "R"}；stitches: [((片, 边), (片, 边))…]。"""

    def __init__(self, path):
        d = json.load(open(path))
        u = d["properties"].get("units_in_meter", 100)
        self.panels, self.stitches = {}, []
        self.unit = u
        for k, p in d["pattern"]["panels"].items():
            v = [Vector(x) / u for x in p["vertices"]]
            es = [_curve(e, v[e["endpoints"][0]], v[e["endpoints"][1]]) for e in p["edges"]]
            self.panels[k] = {"edges": es, "T": Vector(p["translation"]) / u, "R": [math.radians(x) for x in p["rotation"]]}
        for s in d["pattern"]["stitches"]:
            self.stitches.append(tuple((x["panel"], x["edge"]) for x in s[:2]))

    def take_sleeves(self, other):
        """把另一份版型的袖子缝到这件上（两件都是左右前后四片身 + 前后两片袖；袖山各段按顺序并成一条，对这件的袖窿）。"""
        for side in ("left", "right"):
            for fb in ("f", "b"):
                k = f"{side}_sleeve_{fb}"
                P = dict(other.panels[k])
                cap = [i for i in range(len(P["edges"])) if any(
                    (k, i) in s and any("torso" in x[0] for x in s) for s in other.stitches)]
                n = len(P["edges"])
                start = next(i for i in cap if (i - 1) % n not in cap)     # 袖山几段首尾相接，并成一条
                run = [(start + j) % n for j in range(len(cap))]
                rest = [(start + len(cap) + j) % n for j in range(n - len(cap))]
                line = P["edges"][run[0]][:]
                for i in run[1:]:
                    line += P["edges"][i][1:]
                P["edges"] = [line] + [P["edges"][i] for i in rest]
                P["remap"] = {old: j + 1 for j, old in enumerate(rest)}
                self.panels[k] = P
                body = f"{side}_{fb}torso"
                used = {e for s in self.stitches for (p, e) in s if p == body}
                hem = min(range(len(self.panels[body]["edges"])), key=lambda i: sum(q.y for q in self.panels[body]["edges"][i]) / len(self.panels[body]["edges"][i]))
                free = [i for i in range(len(self.panels[body]["edges"])) if i not in used and i != hem]
                assert len(free) == 1, (body, free, "找不到唯一一条空着的袖窿")
                self.stitches.append(((k, 0), (body, free[0])))
            f, b = f"{side}_sleeve_f", f"{side}_sleeve_b"
            for s in other.stitches:
                if {s[0][0], s[1][0]} == {f, b}:
                    self.stitches.append(tuple((p, self.panels[p]["remap"][e]) for p, e in s))

    def merge_centre(self):
        """左右两半身片在 x=0 的直中缝缝在一起时并成一整片（真 T 恤是对折裁的）：少一条硬折，胸前图案也不用跨缝。"""
        for part in ("ftorso", "btorso"):
            l, r = "left_" + part, "right_" + part
            if l not in self.panels or r not in self.panels:
                continue
            c = next((s for s in self.stitches if {s[0][0], s[1][0]} == {l, r}
                      and all(abs(q.x) < 1e-5 for p, e in s for q in self.panels[p]["edges"][e])), None)
            if not c:
                continue
            ce, mp, edges = dict(c), {}, []
            for k in (l, r):
                E = self.panels[k]["edges"]
                for j in range(1, len(E)):                 # 从中缝的下一条边开始绕一圈
                    i = (ce[k] + j) % len(E)
                    mp[(k, i)] = (part, len(edges))
                    edges.append(E[i])
            assert (edges[len(self.panels[l]["edges"]) - 2][-1] - edges[len(self.panels[l]["edges"]) - 1][0]).length < 1e-5
            self.panels[part] = {"edges": edges, "T": self.panels[l]["T"], "R": self.panels[l]["R"]}
            del self.panels[l], self.panels[r]
            self.stitches = [tuple(mp.get(x, x) for x in s) for s in self.stitches if s is not c]

    def lengthen(self, d):
        """身片只加长腋下以下那段（打版的「加长线」）：袖窿、领口、肩线不变。"""
        for k, P in self.panels.items():
            if "torso" not in k:
                if not any(w in k for w in ("sleeve", "hood")):
                    P["T"] = P["T"] - Vector((0, d, 0))     # 缝在身片下面的裙片、裤片跟着挪，不然腰缝被拉开
                continue
            xm = max(abs(q.x) for e in P["edges"] for q in e)
            ua = max(q.y for e in P["edges"] for q in e if abs(q.x) > xm - 1e-4)
            P["edges"] = [[Vector((q.x, q.y - d * (1 - q.y / ua) if q.y < ua else q.y)) for q in e] for e in P["edges"]]

    def keep(self, words):
        """只留名字里带这些词的片（比如从连身裤里只取 pant），和被丢掉的片相连的缝线也去掉，那条边就空着（变成裤腰）。"""
        self.panels = {k: v for k, v in self.panels.items() if any(w in k for w in words)}
        self.stitches = [s for s in self.stitches if all(p in self.panels for p, _ in s)]

    def crotch(self):
        """每片裤片的裆点高度（片内坐标）：和另一片裤片相缝、长度 > 片高 40% 的边里，上端最低的那条是内缝，它的上端就是裆点。"""
        out = {}
        for k, P in self.panels.items():
            if "pant" not in k:
                continue
            ys = [q.y for e in P["edges"] for q in e]
            H = max(ys) - min(ys)
            tops = [max(q.y for q in P["edges"][i]) for s in self.stitches for p, i in s
                    if p == k and any(x[0] != k and "pant" in x[0] for x in s)
                    and sum((P["edges"][i][j + 1] - P["edges"][i][j]).length for j in range(len(P["edges"][i]) - 1)) > 0.4 * H]
            out[k] = (max(ys), min(tops), min(ys))
        return out

    def rise(self, k_):
        """裆以上那段（立裆）按 k_ 倍压短或拉长，裆以下的内缝、外缝下段不动。"""
        for k, (yt, yc, yb) in self.crotch().items():
            P = self.panels[k]
            P["edges"] = [[Vector((q.x, yc + (q.y - yc) * k_)) if q.y > yc else q for q in e] for e in P["edges"]]

    def close_slits(self, part="skirt"):
        """开衩缝上：两片之间已缝的边，旁边各有一条空着、长度差不到 1 cm 的边，就把这两条也缝上（铅笔裙两侧的开衩，放摆后会散成尖角）。"""
        L = lambda k, i: sum((e[j + 1] - e[j]).length for e in [self.panels[k]["edges"][i]] for j in range(len(e) - 1))
        used = lambda: {x for s in self.stitches for x in s}
        added = True
        while added:
            added = False
            for (a, i), (b, j) in list(self.stitches):
                if a == b or part not in a or part not in b:
                    continue
                na, nb = len(self.panels[a]["edges"]), len(self.panels[b]["edges"])
                for da in (-1, 1):
                    for db in (-1, 1):
                        x, y = (a, (i + da) % na), (b, (j + db) % nb)
                        if x not in used() and y not in used() and abs(L(*x) - L(*y)) < 0.01:
                            self.stitches.append((x, y))
                            added = True

    def height(self):
        ys = [q.y + P["T"].y for P in self.panels.values() for e in P["edges"] for q in e]
        return max(ys) - min(ys)

    def cut(self, part, d, below=0.2, flare=0.0):
        """裙片 / 裤片改长短和放摆（打版的「改长线」+「放摆」）：片顶往下 below 米（臀围线）以下才动，
        越往下移得越多，下摆整体上移 d 米（负数是加长）、横向放宽 flare 倍。前后片同样改，侧缝还是一样长。"""
        for k, P in self.panels.items():
            if part not in k:
                continue
            ys = [q.y for e in P["edges"] for q in e]
            xs = [q.x for e in P["edges"] for q in e]
            yt, yb, xc = max(ys), min(ys), (max(xs) + min(xs)) / 2
            yh = yt - below
            hw = (max(xs) - min(xs)) / 2

            def mv(q):
                if q.y >= yh:
                    return q
                t = (yh - q.y) / (yh - yb)
                u = (q.x - xc) / hw                       # 放摆后下摆要成弧线：两侧往上收，不然侧缝下端支出两个尖角
                return Vector((xc + (q.x - xc) * (1 + flare * t), q.y + d * t + 0.3 * flare * hw * u * u * t))
            P["edges"] = [[mv(q) for q in e] for e in P["edges"]]

    def shoulder(self):
        """肩点的横坐标和领侧点的高度（前后身片之间最高的那条缝），自动定比例用。"""
        best = None
        if not any("torso" in k for k in self.panels):
            return None
        for (p, e), (q, _) in self.stitches:
            if "torso" in p and "torso" in q and p != q:
                L = self.panels[p]["edges"][e]
                y = (L[0].y + L[-1].y) / 2
                if abs(L[0].x - L[-1].x) > 0.01 and (best is None or y > best[0]):
                    best = (y, max(abs(L[0].x), abs(L[-1].x)), max(L[0].y, L[-1].y) + self.panels[p]["T"].y)
        return best[1], best[2]

    def scale(self, s, sz=None):
        for P in self.panels.values():
            P["edges"] = [[Vector((q.x * s, q.y * (sz or s))) for q in e] for e in P["edges"]]
            P["T"] = Vector((P["T"].x * s, P["T"].y * (sz or s), P["T"].z * s))

    def place(self, k, q):
        """片 k 上的 2D 点 → Blender 世界坐标（还没平移到角色身上）。"""
        P = self.panels[k]
        v = Euler(P["R"], "XYZ").to_matrix() @ Vector((q.x, q.y, 0)) + P["T"]
        return Vector((v.x, -v.z, v.y))

    def layout(self, gap=0.03):
        """印花平面图：同一名字去掉 left_/right_ 的片用原坐标摆在一起（中缝接上，图案能跨过去），再一组组排开。
        返回 片 → 2D 平移、总宽、总高（米）。"""
        groups = {}
        for k in self.panels:
            g = k.replace("left_", "").replace("right_", "")
            groups.setdefault(g if "torso" in g else k, []).append(k)
        off, x, y, row, W = {}, gap, gap, 0.0, 0.0
        order = sorted(groups.items(), key=lambda kv: -max(q.y for k in kv[1] for e in self.panels[k]["edges"] for q in e)
                       + min(q.y for k in kv[1] for e in self.panels[k]["edges"] for q in e))
        for _, ks in order:
            pts = [q for k in ks for e in self.panels[k]["edges"] for q in e]
            x0, x1 = min(q.x for q in pts), max(q.x for q in pts)
            y0, y1 = min(q.y for q in pts), max(q.y for q in pts)
            if x + x1 - x0 > 1.55:
                x, y, row = gap, y + row + gap, 0.0
            for k in ks:
                off[k] = Vector((x - x0, y - y0))
            x += x1 - x0 + gap
            row = max(row, y1 - y0)
            W = max(W, x)
        return off, max(W, y + row + gap)
