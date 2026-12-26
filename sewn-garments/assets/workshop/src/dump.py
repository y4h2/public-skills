import bpy, numpy as np, time
import sys,json
S=sys.argv[-1]+"/"
import os
for n in os.environ.get("DROP","").split(","):
    if n in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[n])
GN=[n for n in ("Shirt","Skirt","Sash","Collar","Belt","Band","Pants","Vest","Trim") if n in bpy.data.objects]
sc=bpy.context.scene; arm=bpy.data.objects["Armature"]
for t in arm.animation_data.nla_tracks:
    for s in t.strips: print("NLA",t.name,s.name,s.action.name,s.frame_start,s.frame_end,s.action_frame_start,s.action_frame_end,s.repeat,s.scale,s.blend_type,s.use_animated_influence)
print("ACT",arm.animation_data.action, "run range",tuple(bpy.data.actions["run"].frame_range))
for n in [g for g in GN if "Cloth" in bpy.data.objects[g].modifiers]:
    o=bpy.data.objects[n]; c=[m for m in o.modifiers if m.type=="CLOTH"][0]; pc=c.point_cache
    print("CACHE",n,pc.frame_start,pc.frame_end,pc.is_baked,[(m.name,getattr(m,"levels",None),getattr(m,"render_levels",None)) for m in o.modifiers],[m.name for m in o.data.materials],[u.name for u in o.data.uv_layers])
    for m in o.modifiers:
        if m.type=="SUBSURF": m.levels=1; m.show_viewport=True
import sys
clip,F,speed=sys.argv[sys.argv.index("--")+1:][:3]; F=int(F); speed=float(speed)
act=bpy.data.actions[clip]; a0,a1=act.frame_range
for t in arm.animation_data.nla_tracks:
    for st in t.strips:
        if t.name in("apose","arm_out"): st.extrapolation="HOLD"
        if t.name=="loop":
            st.action=act
            if act.slots: st.action_slot=act.slots[0]
            st.action_frame_start=a0; st.action_frame_end=a1; st.repeat=(F+1)/(a1-a0); st.extrapolation="HOLD"
            print("LOOP",st.action.name,st.frame_start,st.frame_end,st.repeat,st.scale)
la=arm.animation_data.action
for l in la.layers:
    for sp in l.strips:
        for cb in sp.channelbags:
            for fc in cb.fcurves:
                if fc.data_path=="location":
                    k=fc.keyframe_points[-1]; k.co=(F,-speed*(F-24) if fc.array_index==1 else 0); fc.update()
sc.frame_end=F
for n in [g for g in GN if "Cloth" in bpy.data.objects[g].modifiers]: bpy.data.objects[n].modifiers["Cloth"].point_cache.frame_end=F
bones=[b.name for b in arm.data.bones]
out={"pose":[],"arm":[]}
for n in GN:
    out[n]=[]
    for m in bpy.data.objects[n].modifiers:
        if m.type=="SUBSURF": m.levels=1; m.show_viewport=True
t0=time.time()
start=1
for f in range(start,sc.frame_end+1):
    sc.frame_set(f); dg=bpy.context.evaluated_depsgraph_get()
    if f<1: continue
    ae=arm.evaluated_get(dg); M=np.array(ae.matrix_world); out["arm"].append(M)
    out["pose"].append(np.array([M@np.array(ae.pose.bones[b].matrix) for b in bones]))
    for n in GN:
        e=bpy.data.objects[n].evaluated_get(dg); me=e.to_mesh()
        v=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get("co",v)
        W=np.array(e.matrix_world); v=v.reshape(-1,3)@W[:3,:3].T+W[:3,3]
        out[n].append(v)
        e.to_mesh_clear()
print("sim",time.time()-t0,"s")
np.savez(S+"sim_"+clip+".npz",period=a1-a0,parents=np.array([b.parent.name if b.parent else "" for b in arm.data.bones]),rest=np.array([np.array(arm.matrix_world@b.matrix_local) for b in arm.data.bones]),bones=np.array(bones),**{k:np.array(v) for k,v in out.items()})
print({k:np.array(v).shape for k,v in out.items()})

if clip=="idle":
    from mathutils import Vector; from mathutils.bvhtree import BVHTree
    dg=bpy.context.evaluated_depsgraph_get(); V=[];F_=[];M={}
    for n in GN+[b for b in ("Beta_Surface","Beta_Joints") if b in bpy.data.objects]:
        e=bpy.data.objects[n].evaluated_get(dg); me=e.to_mesh(); o=len(V); V+=[e.matrix_world@v.co for v in me.vertices]; F_+=[tuple(o+i for i in p.vertices) for p in me.polygons]
        if n in GN:
            ul=me.uv_layers[0].data; q=[]; uv=[]
            for p in me.polygons:
                l=list(p.loop_indices)
                for t in ([0,1,2],[0,2,3])[:len(l)-2]:
                    q.append([me.loops[l[k]].vertex_index for k in t]); uv.append([tuple(ul[l[k]].uv) for k in t])
            nr=e.matrix_world.to_3x3().normalized(); M[n]=(o,[ (nr@v.normal).normalized() for v in me.vertices],np.array(q),np.array(uv,np.float32))
        e.to_mesh_clear()
    T=BVHTree.FromPolygons(V,F_); rng=np.random.default_rng(0); D=rng.normal(size=(40,3)); D/=np.linalg.norm(D,axis=1,keepdims=True); D=[Vector(d) for d in D]
    for n,(o,N,q,uv) in M.items():
        ao=[]
        for i,nn in enumerate(N):
            h=0;w=0;p=V[o+i]+nn*.004
            for d in D:
                c=d.dot(nn)
                if c<.08: continue
                w+=c; r=T.ray_cast(p,d,.16)
                if r[0] is not None: h+=c*(1-r[3]/.16)
            ao.append(1-h/max(w,1e-6))
        np.savez(S+"topo_"+n+".npz",tri=q,uv=uv,ao=np.array(ao,np.float32))
