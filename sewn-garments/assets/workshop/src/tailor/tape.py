# 量身 + 量成品：blender -b --python tape.py -- 身体.glb 工作目录(可空) 腰高 输出json
import bpy,sys,json,os,numpy as np
from mathutils import geometry
g,W,waist,out=sys.argv[-4:]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=g)
arm=next(o for o in bpy.data.objects if o.type=="ARMATURE"); arm.data.pose_position="REST"; bpy.context.view_layer.update(); J=lambda n:np.array(arm.matrix_world@arm.data.bones["mixamorig:"+n].head_local)
P=[];T=[]
for o in arm.children:
    if o.type!="MESH": continue
    nm={x.index:x.name for x in o.vertex_groups}
    for v in o.data.vertices:
        P.append((o.matrix_world@v.co)[:]); b=nm[max(v.groups,key=lambda q:q.weight).group] if v.groups else ""; T.append(not any(k in b for k in("Arm","Hand","Shoulder")))
P=np.array(P);T=np.array(T); z0=P[:,2].min(); H=J("Hips")
def ring(Q,z,h=.012):
    q=Q[abs(Q[:,2]-z)<h][:,:2]
    if len(q)<6: return None
    i=geometry.convex_hull_2d([tuple(x) for x in q]); c=q[i]; return dict(宽=float(np.ptp(q[:,0])),厚=float(np.ptp(q[:,1])),围=float(np.linalg.norm(c-np.roll(c,1,0),axis=1).sum()))
zw=H[2]+float(waist); sh=J("LeftArm"); wr=J("LeftHand"); B=P[T]
r=dict(脚底=float(z0),腰高=float(zw),腰到脚底=float(zw-z0),颈根高=float(J("Neck")[2]),肩关节x=float(sh[0]),臂长=float(np.linalg.norm(wr-sh)),腰=ring(B,zw),臀=max((ring(B,z) for z in np.arange(zw-.25,zw,.02)),key=lambda q:q["宽"]),胸=ring(B,sh[2]-.10),裆高=float(J("LeftUpLeg")[2]))
if os.path.exists(W+"/loops.npz"):
    d=np.load(W+"/loops.npz"); G={}
    for k in("Skirt","Pants","Sash","Shirt"):
        if "idle_"+k in d: G[k]=d["idle_"+k][0]
    c={}
    if "Skirt" in G:
        X=G["Skirt"]; zt,zb=X[:,2].max(),np.percentile(X[:,2],2); ws=[(z,ring(X,z,.018)["宽"]) for z in np.linspace(zt-.05,zb+.03,14)]; s=np.polyfit([zt-a for a,_ in ws],[b/2 for _,b in ws],1)
        c.update(裙长=float(zw-zb),裙长_比腰到脚底=float((zw-zb)/(zw-z0)),裙摆宽=ws[-1][1],裙侧斜率=float(s[0]),裙侧直不直_mm每米=float(np.std([b/2-np.polyval(s,zt-a) for a,b in ws])/(zt-zb)*1000),裙中段宽=ring(X,zt-.3*(zt-zb),.018)["宽"])
    if "Sash" in G: X=G["Sash"]; c.update(腰带高=float(np.ptp(X[:,2])),腰带宽=float(np.ptp(X[:,0]))); c["腰带高_比腰宽"]=c["腰带高"]/c["腰带宽"]
    if "Pants" in G:
        X=G["Pants"]; w0=c.get("腰带宽",r["腰"]["宽"]); hz=[(ring(X,z)["宽"],z) for z in np.arange(zw-.30,zw-.04,.02)]; h=max(hz); L=X[X[:,0]>0.0]
        c.update(臀宽_比腰宽=h[0]/w0,臀位_比腰到脚底=float((zw-h[1])/(zw-z0)),**{n+"_比腰宽":ring(L,zw-f*(zw-z0),.02)["宽"]/w0 for n,f in(("腿宽上",.294),("腿宽膝",.557),("裤脚宽",.87))})
    r["成品"]=c
json.dump(r,open(out,"w"),ensure_ascii=False,indent=1); f=lambda v:{a:f(b) for a,b in v.items()} if isinstance(v,dict) else round(v,3); print("TAPE",os.path.basename(out),f(r))
