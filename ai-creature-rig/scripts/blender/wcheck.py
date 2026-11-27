import bpy,sys,json
from mathutils import Vector
A=sys.argv[sys.argv.index("--")+1:]; a=A
exec(open(A[0]).read().split("# ---- helpers ----")[0].replace("a = sys.argv[sys.argv.index(\"--\") + 1:]","a = [A[1], '', '']"))
me=meshes[0]; mw=me.matrix_world
gi={g.index:g.name for g in me.vertex_groups}
body_half=half_w*0.25
stats={}
for side in ('wing_L','wing_R'):
    bodyw=0; n=0; wingv=0; per={}
    for v in me.data.vertices:
        w=sum(g.weight for g in v.groups if label.get(gi.get(g.group))==side)
        if w<0.05: continue
        wingv+=1
        p=mw@v.co
        if abs(p.x-ctr.x)<body_half or p.z < mn.z+(mx.z-mn.z)*0.3:
            bodyw+=1
            for g in v.groups:
                nm=gi.get(g.group)
                if label.get(nm)==side and g.weight>0.05: per[nm]=per.get(nm,0)+1
    stats[side]=dict(verts_with_wing_weight=wingv, of_which_in_body_or_low=bodyw, culprit_bones=sorted(per.items(),key=lambda x:-x[1])[:5])
# which side of image: wing_R chain end x sign
for c in info:
    if c['kind'].startswith('wing'): stats.setdefault('ends',[]).append((c['kind'],round(c['end'].x,3)))
print("WSTATS",json.dumps(stats,ensure_ascii=False))
