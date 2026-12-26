"""面料软硬的尺子：悬臂弯曲测试。一条 8 cm 宽的布伸出桌沿 6.3 和 10.5 cm，量下垂角，换算成弯曲长度 c（厘米，Peirce 公式）。
c 越大越硬。真布的参考值（我按 FormFabric 面料表里的克重和抗弯数据换算的，其中一半面料它自己标了「暂定」）：
  针织 1.1　府绸 1.7　西装毛料 1.8　大衣呢 2.4　牛仔 3.0
用法：Blender -b --python fabric_test.py -- '[{"mass":0.4,"bend":60}]' 输出.json [网格边长=0.021]
  mass、bend 就是 Blender 布料的顶点质量和弯曲刚度；可选 ten（拉伸）、shear。网格边长要和衣服用的一样，质量是按顶点算的。
2026-12-25 量出来的对照（网格 2.1 cm）：
  质量 0.4（裤子）：bend 4 → 1.1（针织）　10 → 1.7（薄棉）　25 → 2.2（西裤料）　60 → 2.8（牛仔）　100 → 3.3
  质量 0.15（上衣）：bend 1 → 1.2（针织）　3 → 1.7（衬衫布）　10 → 2.3（厚棉）
  质量 1.8（大衣）：bend 60 → 1.8　130 → 2.3（大衣呢）　600 → 3.9　900 → 4.6
  大衣按 2.4 调（bend 130）跑起来下摆会卷成一团：真大衣里有衬和里布，我们只有一层，所以大衣留在 600。
"""
import bpy,sys,math,json,bmesh
from mathutils.geometry import delaunay_2d_cdt
a=sys.argv[sys.argv.index("--")+1:]; CFG=json.loads(a[0]); OUT=a[1]; h=float(a[2]) if len(a)>2 else .021
def strip(L,W=.08,back=.06):
    pts=[]; row=0; y=0.
    while y<=W+1e-6:
        x=-back+(0.5*(row%2))*h
        while x<=L+1e-6: pts.append((x,y)); x+=h
        row+=1; y+=.866*h
    co,_,f,_,_,_=delaunay_2d_cdt(pts,[],[],0,1e-7,True); return co,f
res=[]
for c in CFG:
    r=dict(c); cs=[]
    for L in (.063,.105):
        bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
        co,f=strip(L); me=bpy.data.meshes.new("s"); me.from_pydata([(x,y,0) for x,y in co],[],[tuple(t) for t in f]); o=bpy.data.objects.new("s",me); sc.collection.objects.link(o)
        g=o.vertex_groups.new(name="Pin"); g.add([i for i,p in enumerate(co) if p[0]<=1e-6],1.,"REPLACE")
        m=o.modifiers.new("C","CLOTH"); s=m.settings; s.quality=12; s.mass=c["mass"]; s.tension_stiffness=s.compression_stiffness=c.get("ten",15); s.shear_stiffness=c.get("shear",5); s.bending_stiffness=c["bend"]
        s.tension_damping=s.compression_damping=s.shear_damping=8; s.bending_damping=2; s.air_damping=3; s.vertex_group_mass="Pin"; s.pin_stiffness=50
        m.collision_settings.use_collision=False; m.collision_settings.use_self_collision=False; m.point_cache.frame_end=260
        dg=bpy.context.evaluated_depsgraph_get(); z=None
        for fr in range(1,261):
            sc.frame_set(fr)
            if fr in(220,260):
                e=o.evaluated_get(dg); tip=[v.co for v in e.data.vertices if co[v.index][0]>=L-.6*h]; x=sum(p.x for p in tip)/len(tip); zz=sum(p.z for p in tip)/len(tip)
                if fr==220: z=zz
        th=math.atan2(-zz,x); cc=math.hypot(x,zz)*(math.cos(th/2)/(8*math.tan(max(th,1e-3))))**(1/3) if th<1.52 else 0.
        cs.append(cc*100); r[f"th{int(L*100)}"]=round(math.degrees(th),1); r[f"drift{int(L*100)}"]=round(abs(zz-z)*1000,2)
    r["c6"],r["c10"]=(round(x,2) for x in cs); res.append(r); print("[cant]",r,flush=True)
json.dump(res,open(OUT,"w"))
