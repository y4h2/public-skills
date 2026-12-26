# MPFB 真人 → 能穿衣服的底模。先把真人摆成 X Bot 的静止姿势（每一段手脚方向一致），再把 X Bot 骨架的关节挪到真人关节上，动作就能原样用。
# blender -b h_f.blend --python make_human.py -- xbot.glb 输出前缀 身高m   → 前缀_sim.glb（身体+动作） 前缀_show.glb（带皮肤头发鞋） 前缀_pants.glb（同 sim）
import bpy,sys,os,json,numpy as np
from mathutils import Vector,Matrix
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"lib")); import brc
XB,OUT,HT=sys.argv[-3],sys.argv[-2],float(sys.argv[-1]); sc=bpy.context.scene; up=lambda:bpy.context.view_layer.update()
rig=next(o for o in bpy.data.objects if o.type=="ARMATURE"); body=bpy.data.objects["Human"]; parts=[o for o in bpy.data.objects if o.type=="MESH"]
before=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=XB); arm=next(o for o in set(bpy.data.objects)-before if o.type=="ARMATURE")
for o in [c for c in bpy.data.objects if c not in before and c is not arm]: bpy.data.objects.remove(o)
arm.animation_data_clear() if 0 else None
XJ={b.name:arm.matrix_world@b.head_local for b in arm.data.bones}; m="mixamorig:"; rig.data.pose_position="POSE"
if rig.animation_data: rig.animation_data_clear()
for pb in rig.pose.bones: pb.matrix_basis=Matrix()
up(); H=lambda n:rig.matrix_world@rig.pose.bones[m+n].head; have=lambda n:(m+n) in rig.pose.bones and (m+n) in XJ
def turn(n,R):
    pb=rig.pose.bones[m+n]; h=H(n); M=Matrix.Translation(h)@R.to_matrix().to_4x4()@Matrix.Translation(-h); pb.matrix=rig.matrix_world.inverted()@M@rig.matrix_world@pb.matrix; up()
def aim(n,c):
    if have(n) and have(c): turn(n,(H(c)-H(n)).rotation_difference(XJ[m+c]-XJ[m+n]))
print("REST before",[ (n,tuple(round(x,3) for x in H(n))) for n in("Hips","Spine2","Neck","Head","LeftArm","LeftForeArm","LeftHand","LeftUpLeg","LeftLeg","LeftFoot","LeftToeBase")])
print("X Bot      ",[ (n,tuple(round(x,3) for x in XJ[m+n])) for n in("Hips","Spine2","Neck","Head","LeftArm","LeftForeArm","LeftHand","LeftUpLeg","LeftLeg","LeftFoot","LeftToeBase")])
from mathutils import Quaternion
FT0={s:H(s+"ToeBase")-H(s+"Foot") for s in("Left","Right")}
for s in("Left","Right"):
    aim(s+"Arm",s+"ForeArm"); aim(s+"ForeArm",s+"Hand"); ax=(H(s+"Hand")-H(s+"ForeArm")).normalized()
    def flat(v): return (v-ax*v.dot(ax)).normalized()
    a=flat(H(s+"HandPinky1")-H(s+"HandIndex1")); b=flat(XJ[m+s+"HandPinky1"]-XJ[m+s+"HandIndex1"]); ang=a.angle(b)*(1 if a.cross(b).dot(ax)>0 else -1); print(s,"前臂扭",round(np.degrees(ang),1))
    turn(s+"ForeArm",Quaternion(ax,ang*.5)); turn(s+"Hand",Quaternion(ax,ang*.5)); aim(s+"Hand",s+"HandMiddle1")
    for f in("Thumb","Index","Middle","Ring","Pinky"):
        for i in(1,2,3): aim(f"{s}Hand{f}{i}",f"{s}Hand{f}{i+1}")
    aim(s+"UpLeg",s+"Leg"); aim(s+"Leg",s+"Foot")
    v=H(s+"ToeBase")-H(s+"Foot"); turn(s+"Foot",v.rotation_difference(FT0[s]))      # 脚保持平放
# ---- 取出摆好姿势的网格（世界坐标），权重按骨头名照抄
def grab(o,hide):
    ms=[]
    for x in o.modifiers:
        x.show_viewport=x.type=="ARMATURE" or (x.type=="MASK" and (hide or "helper" in x.name.lower())); x.show_render=x.show_viewport
    up(); e=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me=bpy.data.meshes.new_from_object(e,preserve_all_data_layers=True,depsgraph=bpy.context.evaluated_depsgraph_get()); me.transform(o.matrix_world)
    n=bpy.data.objects.new(o.name+"_g",me); sc.collection.objects.link(n)
    for g in o.vertex_groups: n.vertex_groups.new(name=g.name)
    return n
sim=grab(body,False); show=[grab(o,True) for o in parts]
S=HT/ (max((v.co.z for v in sim.data.vertices))-min(v.co.z for v in sim.data.vertices)); z0=min(v.co.z for o in show for v in o.data.vertices); hx=H("Hips")
T=lambda p:Vector(((p[0]-hx.x)*S,(p[1]-hx.y)*S+XJ[m+"Hips"].y,(p[2]-z0)*S)); J={b.name:T(rig.matrix_world@b.head) for b in rig.pose.bones}; print("放大",round(S,3))
bones={b.name for b in arm.data.bones}; par={b.name:b.parent.name if b.parent else None for b in rig.data.bones}
def tidy(o):
    for v in o.data.vertices: v.co=T(v.co)
    names={g.index:g.name for g in o.vertex_groups}; W=[]
    for v in o.data.vertices:
        w={}
        for g in v.groups:
            n=names[g.group]
            if not n.startswith(m) or g.weight<1e-4: continue
            while n and n not in bones: n=par.get(n)
            if n: w[n]=w.get(n,0)+g.weight
        W.append(dict(sorted(w.items(),key=lambda q:-q[1])[:4]) or {m+"Head":1.})
    o.vertex_groups.clear()
    for i,w in enumerate(W):
        s=sum(w.values())
        for n,x in w.items(): (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).add([i],x/s,"REPLACE")
    for k in list(o.data.attributes): pass
    if o.data.shape_keys: o.shape_key_clear()
    for p in o.data.polygons: p.use_smooth=True
    return W
for o in show:                                            # 眉头抬一点、眉尾放一点：默认眉形看着像生气
    if o.name.startswith("brows"):
        xs=[abs(v.co.x-hx.x) for v in o.data.vertices]; a_,b_=min(xs),max(xs)
        for v in o.data.vertices: u=(abs(v.co.x-hx.x)-a_)/(b_-a_); v.co.z+=(.0020*(1-u)**1.5-.0012*u)/S
Wsim=tidy(sim); Wshow=[tidy(o) for o in show]; sim.name=sim.data.name="Beta_Surface"
# ---- X Bot 骨架搬到真人关节
brc.activate(arm); bpy.ops.object.mode_set(mode="EDIT"); mi=arm.matrix_world.inverted(); eb=arm.data.edit_bones; old={b.name:b.head.copy() for b in eb}; mats={b.name:b.matrix.copy() for b in eb}; new={}
for b in eb: b.use_connect=False
def walk(b,sh):
    if b.name in J: sh=mi@J[b.name]-old[b.name]
    new[b.name]=sh; [walk(c,sh) for c in b.children]
for b in eb:
    if not b.parent: walk(b,Vector())
for b in eb: M=mats[b.name].copy(); M.translation=old[b.name]+new[b.name]; b.matrix=M
bpy.ops.object.mode_set(mode="OBJECT"); leg=(J[m+"LeftUpLeg"].z-J[m+"LeftFoot"].z)/(XJ[m+"LeftUpLeg"].z-XJ[m+"LeftFoot"].z); print("腿长比",round(leg,3))
for a in list(bpy.data.actions):
    if a.name.split(".")[0] not in("idle","walk","run"): bpy.data.actions.remove(a); continue
    for fc in brc.fcurves(a):
        if fc.data_path.endswith("location"):
            if "Hips" not in fc.data_path: continue
            r=arm.data.bones[m+"Hips"]
            for k in fc.keyframe_points:
                for h in(k.co,k.handle_left,k.handle_right): h.y*=leg
# ---- 打底衣（短裤 + 背心）：裙子飞起来时下面是运动短裤
def base_layer(o):
    import bmesh
    mt=bpy.data.materials.new("Underlayer"); mt.use_nodes=True; b=next(n for n in mt.node_tree.nodes if n.type=="BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value=(.035,.038,.045,1); b.inputs["Roughness"].default_value=.75; o.data.materials.append(mt); k=len(o.data.materials)-1
    lo=J[m+"LeftUpLeg"].z-.21*S; top=J[m+"Neck"].z-.075*S; arm_z=J[m+"LeftArm"].z-.085*S; sx=abs(J[m+"LeftArm"].x)-.045*S; ax=abs(J[m+"LeftArm"].x)+.03*S
    bm=bmesh.new(); bm.from_mesh(o.data)
    for co,no,f in((Vector((0,0,lo)),Vector((0,0,1)),lambda v:abs(v.co.x)<.3*S),(Vector((0,0,top)),Vector((0,0,1)),lambda v:abs(v.co.x)<ax),(Vector((sx,0,0)),Vector((1,0,0)),lambda v:v.co.z>arm_z),(Vector((-sx,0,0)),Vector((1,0,0)),lambda v:v.co.z>arm_z)):
        g=[x for x in bm.verts if f(x)]; gs=set(g); ge=[e for e in bm.edges if all(v in gs for v in e.verts)]; gf=[q for q in bm.faces if all(v in gs for v in q.verts)]; bmesh.ops.bisect_plane(bm,geom=g+ge+gf,plane_co=co,plane_no=no,dist=1e-5)
    seen=set()
    for q in bm.faces:
        c=q.calc_center_median()
        if lo<c.z<top and (abs(c.x)<sx if c.z>arm_z else abs(c.x)<.24*S and not (abs(c.x)>ax and c.z>J[m+"LeftUpLeg"].z+.25*S)): q.material_index=k; seen.update(q.verts)
    bm.normal_update(); mv={v:v.normal.copy() for v in seen}
    for v,n in mv.items(): v.co+=n*.002
    bm.to_mesh(o.data); bm.free()
hum=show[parts.index(body)]; hum.name="Skin"; base_layer(hum)
mt=bpy.data.materials.new("sim"); sim.data.materials.clear(); sim.data.materials.append(mt)
for p in sim.data.polygons: p.material_index=0
for o in list(before): bpy.data.objects.remove(o)
up()
for o in [sim]+show:
    brc.activate(arm,select=[o]); bpy.ops.object.parent_set(type="OBJECT",keep_transform=True); q=o.modifiers.new("Armature","ARMATURE"); q.object=arm
# ---- 待机站姿收拢：X Bot 站得太开，大腿往里收 6.5°，脚掌反向转回来保持平放
arm.data.pose_position="POSE"; arm.animation_data_create()
for t in list(arm.animation_data.nla_tracks): arm.animation_data.nla_tracks.remove(t)
for a in bpy.data.actions:
    if not a.name.startswith("idle"): continue
    arm.animation_data.action=a; arm.animation_data.action_slot=a.slots[0]; fs=sorted({k.co.x for f in brc.fcurves(a) if "LeftUpLeg" in f.data_path for k in f.keyframe_points}); rec=[]
    for f in fs:
        sc.frame_set(int(f),subframe=f%1); r={}
        for s_,sg in(("Left",1),("Right",-1)):
            for n,g in((s_+"UpLeg",sg),(s_+"Foot",-sg)):
                pb=arm.pose.bones[m+n]; h=arm.matrix_world@pb.head; M=Matrix.Translation(h)@Matrix.Rotation(np.radians(6.5)*g,4,"Y")@Matrix.Translation(-h); pb.matrix=arm.matrix_world.inverted()@M@arm.matrix_world@pb.matrix; up(); r[n]=pb.matrix_basis.to_quaternion()
        rec.append(r)
    for n in rec[0]:
        for f in brc.fcurves(a):
            if f.data_path=='pose.bones["%s"].rotation_quaternion'%(m+n):
                pv=None
                for k,r in zip(f.keyframe_points,rec): k.co.y=r[n][f.array_index]; k.interpolation="LINEAR"
    print("待机收腿 关键帧",len(fs))
# ---- 每一帧鞋底落地：最低点对齐地面（走路跑步只抬不压，腾空要保留）
arm.data.pose_position="POSE"; arm.animation_data_create(); shoe=next(o for o in show if o.name.startswith("shoes"))
for t in list(arm.animation_data.nla_tracks): arm.animation_data.nla_tracks.remove(t)
for a in bpy.data.actions:
    arm.animation_data.action=a; arm.animation_data.action_slot=a.slots[0]; fc=next(f for f in brc.fcurves(a) if f.data_path.endswith('Hips"].location') and f.array_index==1); lo=[]
    for k in fc.keyframe_points:
        sc.frame_set(int(k.co.x),subframe=k.co.x%1); e=shoe.evaluated_get(bpy.context.evaluated_depsgraph_get()); M_=e.matrix_world; lo.append(min((M_@v.co).z for v in e.data.vertices))
    lo=np.array(lo); n=len(lo); print(a.name,"鞋底 cm 最低 %.1f 最高 %.1f"%(lo.min()*100,lo.max()*100))
    u=-lo if a.name.startswith("walk") else (np.full(n,-lo.min()) if a.name.startswith("run") else np.full(n,-np.median(lo)))
    u=(np.roll(u,1)+2*u+np.roll(u,-1))/4
    for k,d in zip(fc.keyframe_points,u): d/=arm.matrix_world.to_scale()[0]; k.co.y+=d; k.handle_left.y+=d; k.handle_right.y+=d
arm.animation_data.action=None
for pb in arm.pose.bones: pb.matrix_basis=Matrix()
for o in show:                                            # 贴图：不透明的去掉透明通道
    cut=any(k in o.name for k in("hair","brows","lashes"))
    for mt in o.data.materials:
        if not mt or not mt.use_nodes: continue
        for nd in mt.node_tree.nodes:
            if nd.type=="BSDF_PRINCIPLED" and not cut:
                for l in list(nd.inputs["Alpha"].links): mt.node_tree.links.remove(l)
                nd.inputs["Alpha"].default_value=1
            if nd.type=="BSDF_PRINCIPLED": nd.inputs["Metallic"].default_value=0
        mt.name=("cut_" if cut else "sol_")+mt.name
for o in show:                                            # 发色：把浅色发贴图压成深棕
    if o.name.startswith("hair"):
        for mt in o.data.materials:
            for im in {n.image for n in mt.node_tree.nodes if n.type=="TEX_IMAGE" and n.image}:
                a=np.empty(len(im.pixels),np.float32); im.pixels.foreach_get(a); a=a.reshape(-1,4); l=a[:,:3].mean(1); k=a[:,3]>.3; l=l/max(1e-3,np.percentile(l[k],98)); a[:,:3]=np.clip(l,0,1.2)[:,None]**1.3*np.array([.30,.205,.155]); im.pixels.foreach_set(a.ravel()); im.update(); im.pack()
for im in bpy.data.images:
    if im.size[0]>1024: im.scale(1024,1024)
def exp(f,objs,anim):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in objs+[arm]]; bpy.context.view_layer.objects.active=arm
    bpy.ops.export_scene.gltf(filepath=f,export_format="GLB",use_selection=True,export_animations=anim,export_animation_mode="ACTIONS",export_image_format="AUTO",export_skins=True,export_def_bones=False,export_rest_position_armature=True,export_force_sampling=True,export_morph=False)
sh2=shoe.copy(); sh2.data=shoe.data.copy(); sc.collection.objects.link(sh2); sh2.name=sh2.data.name="SimShoes"; exp(OUT+"_sim.glb",[sim,sh2],True); bpy.data.objects.remove(sh2); exp(OUT+"_show.glb",show,False)
json.dump({k:list(v) for k,v in J.items()},open(OUT+"_joints.json","w")); print("OK",[(o.name,len(o.data.vertices)) for o in show])
