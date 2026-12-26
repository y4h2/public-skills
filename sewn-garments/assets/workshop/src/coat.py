"""
coat.py — 敞开的长外套：单独一层布，套在已经模拟好的上衣和裤子外面。
  blender -b --python coat.py -- stage=sew inner1=<上衣目录> inner2=<裤子目录> out=<目录>      缝合，存 coat_rest.blend + 验证图
  blender -b --python coat.py -- stage=sim clip=run frames=150 speed=0.06 …                      跑动作，存 coat_run.npz
里面的衣服按逐帧结果回放（Mesh Cache），当碰撞体：外套躲着它们，它们不受外套影响。
裁片：前片×2（翻折线以外的驳头另做）、后片×2（后中缝，下面开衩）、袖子前后各一片×2。左右镜像，共用 UV。
"""
import bpy,bmesh,ast,os,sys,math,json,time,struct,numpy as np
from mathutils import Vector,Matrix,Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"lib")); import brc
A=brc.args(dict(stage="sew",clip="run",frames=150,speed=0.06,inner1="",inner2="",out="",h=0.021,
  top=1.625,neck_w=0.082,neck_back=0.022,sp_x=0.232,slope=20.0,arm_depth=0.262,ua_x=0.312,waist_z=1.13,waist_in=0.012,hem_x=0.365,hem=0.52,lift=0.10,
  fx=0.022,button_z=1.16,vent=0.93,cb_in=0.010,cap_h=0.125,sleeve_len=0.565,cuff_w=0.150,apose=45.0,
  mass=0.45,bend=14.0,col=0.006,sew_frames=16,settle=70,wind=0.0,hands=1,bdamp=0.8,air=1.0,col_dir="",ratio=0.42,fric=0.6,dist=0.005,dz=0.07,dz_s=0.0,self=1,ten=25.0,pin_sh=0.5,pin_sleeve=0.03,quality=12,canvas=0.0,hold=0.0,hold_hem=0.0,close=0,pit=.075,fdx=.004,baste=.60,sh_back=.020,vent_lap=0.0,front_drop=0.0,roll_in=0.0,render=1,res=640))
src=open(os.path.join(HERE,"look.py")).read()                     # 借 look.py 里现成的裁片、缝合、蒙皮函数
want={"V2","bez","plen","resample","mesh_panel","freeze","skin_to_rest","body_weights","body_part"}
for n_ in ast.parse(src).body:
    if isinstance(n_,ast.FunctionDef) and n_.name in want: exec(compile(ast.Module([n_],[]),"look.py","exec"))
A["col_out"]=A["col"]
SEW=A["stage"]=="sew"; clip="run" if SEW else A["clip"]; F=A["settle"] if SEW else A["frames"]; P=24
bpy.ops.wm.open_mainfile(filepath=A["inner2"]+"/sewn_garment.blend"); sc=bpy.context.scene
arm=bpy.data.objects["Armature"]; body=bpy.data.objects["Beta_Surface"]; bodies=[body]
for n in("Shirt","Pants"): 
    if n in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[n])
colliders=[o for o in bpy.data.objects if "Collider" in o.name]
sc.frame_start=1; sc.frame_end=F

# ------------------------------------------------ 动作（和 dump.py 同一套）
act=bpy.data.actions[clip]; a0,a1=act.frame_range
for t in arm.animation_data.nla_tracks:
    for st in t.strips:
        if t.name in("apose","arm_out"): st.extrapolation="HOLD"
        if t.name=="loop":
            st.action=act
            if act.slots: st.action_slot=act.slots[0]
            st.action_frame_start=a0; st.action_frame_end=a1; st.repeat=(150+1)/(a1-a0) if SEW else (F+1)/(a1-a0); st.extrapolation="HOLD"
    if SEW and t.name in("loop","arm_out"): t.mute=True
if SEW: arm.animation_data.action=None; arm.location=(0,0,0)
else:
    for fc in brc.fcurves(arm.animation_data.action):
        if fc.data_path=="location": k=fc.keyframe_points[-1]; k.co=(F,-A["speed"]*(F-24) if fc.array_index==1 else 0); fc.update()

# ------------------------------------------------ 碰撞壳：身体每个点沿法线撑到里面衣服的外表面，封闭的一层（三层衣服各当各的碰撞体会互相打架，布被吸进去）
COL=A["col_dir"] or A["out"]
if A["stage"]=="col":
    X1=np.load(f"{A['inner1']}/sim_{clip}.npz")["Shirt"]; X2=np.load(f"{A['inner2']}/sim_{clip}.npz")["Shirt"]; T1=np.load(A["inner1"]+"/topo_Shirt.npz")["tri"]; T2=np.load(A["inner2"]+"/topo_Shirt.npz")["tri"]; TT=np.concatenate([T1,T2+X1.shape[1]]).tolist()
    arm.data.pose_position="REST"; bpy.context.view_layer.update(); d=body.copy(); d.data=body.data.copy(); sc.collection.objects.link(d); dg=bpy.context.evaluated_depsgraph_get(); mw=body.matrix_world; RV=np.array([mw@v.co for v in body.data.vertices]); BT=[]
    for p in body.data.polygons:
        l=list(p.vertices); BT+=[(l[0],l[i],l[i+1]) for i in range(1,len(l)-1)]
    d.modifiers.clear(); m=d.modifiers.new("D","DECIMATE"); m.ratio=A["ratio"]; dg.update(); e=d.evaluated_get(dg); me=bpy.data.meshes.new_from_object(e); bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm,faces=bm.faces); bm.to_mesh(me); DV=np.array([mw@v.co for v in me.vertices]); DT=np.array([tuple(p.vertices) for p in me.polygons]); print("[col] 壳 点 %d 面 %d"%(len(DV),len(DT)))
    tr=BVHTree.FromPolygons(RV.tolist(),BT); BI=np.zeros((len(DV),3),int); BW=np.zeros((len(DV),3))
    for i,p in enumerate(DV):
        q,_,fi,_=tr.find_nearest(Vector(p)); t=BT[fi]; a_,b_,c_=RV[list(t)]; M=np.stack([b_-a_,c_-a_],1); u=np.linalg.lstsq(M,np.array(q)-a_,rcond=None)[0]; BI[i]=t; BW[i]=[1-u.sum(),u[0],u[1]]
    arm.data.pose_position="POSE"; nb=np.concatenate([DT[:,[0,1]],DT[:,[1,2]],DT[:,[2,0]]]); nb=np.concatenate([nb,nb[:,::-1]]); deg=np.maximum(np.bincount(nb[:,0],minlength=len(DV)),1); avg=lambda x:np.stack([np.bincount(nb[:,0],x[nb[:,1],k],len(DV)) for k in range(x.shape[1])],1)/deg[:,None]
    PP=[];NN=[];OO=[]; TOR=(DV[:,2]>1.0)&(DV[:,2]<1.34)&(abs(DV[:,0])<.19)
    for f in range(1,F+1):
        sc.frame_set(f); dg=bpy.context.evaluated_depsgraph_get(); e=body.evaluated_get(dg); me=e.to_mesh(); v=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get("co",v); W=np.array(e.matrix_world); v=v.reshape(-1,3)@W[:3,:3].T+W[:3,3]; e.to_mesh_clear()
        p=(v[BI]*BW[:,:,None]).sum(1); fn=np.cross(p[DT[:,1]]-p[DT[:,0]],p[DT[:,2]]-p[DT[:,0]]); n=np.stack([sum(np.bincount(DT[:,j],fn[:,k],len(p)) for j in range(3)) for k in range(3)],1)
        for _ in range(3): n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-9); n=n+avg(n)
        n/=np.linalg.norm(n,axis=1,keepdims=True); bv=BVHTree.FromPolygons(np.concatenate([X1[f-1],X2[f-1]]).tolist(),TT); o=np.zeros(len(p))
        for i in range(len(p)):
            dv=Vector(n[i]); h=bv.ray_cast(Vector(p[i]-n[i]*.004),dv,.085)
            if h[0] is not None and abs(h[1].dot(dv))>.35: o[i]=max(0,h[3]-.004)
            if TOR[i]:                                            # 躯干：上衣堆出来的褶要取最外面那层
                b0=0.
                for _ in range(5):
                    h=bv.ray_cast(Vector(p[i]+n[i]*(b0+.0005)),dv,.12-b0)
                    if h[0] is None: break
                    b0+=h[3]+.0005; o[i]=max(o[i],b0)
        for _ in range(4): o=np.maximum(o,avg(o[:,None])[:,0])
        for _ in range(3): o=.5*o+.5*avg(o[:,None])[:,0]
        PP.append(p);NN.append(n);OO.append(o)
    OO=np.array(OO); PP=np.array(PP); ax=abs(DV[:,0]); up_=DV[:,2]>1.22; sm=np.clip((ax-.15)/.10,0,1); cap=np.where(up_,.022+(.011-.022)*sm,9.)      # 毛衣在腋下、袖子里堆的褶会被外套压扁，不该把外套撑胖
    for n_,k in(("胳膊",up_&(ax>.26)&(ax<.45)),("腋下",up_&(ax>.14)&(ax<=.24)&(DV[:,2]<1.42)),("胸背",up_&(ax<.13)&(DV[:,2]<1.5))): print("[col]",clip,n_,"里层厚 mm 中位 %.0f p90 %.0f"%(1e3*np.median(OO[:,k]),1e3*np.percentile(OO[:,k],90)))
    OO=np.minimum(OO,cap); OO=np.stack([OO[max(0,f-2):f+3].mean(0) for f in range(F)]); X=PP+np.array(NN)*OO[...,None]
    # 裤脚：沿身体法线撑不到翻边（脚踝和鞋的法线朝上朝下，逐帧平均又跟不上后踢），露在壳外的裤子点就近把壳推出去，左右腿分开算
    Z0=X2[0]; leg=[((Z0[:,2]<.60)&(Z0[:,0]*s_>0),(DV[:,2]<.62)&(DV[:,0]*s_>0)) for s_ in(1,-1)]; ex=[]
    for f in range(F):
        x=X[f]; c0=0
        for pk,dk in leg:
            tt=DT[dk[DT].all(1)]; pp=X2[f][pk]
            for it in range(4):
                bv=BVHTree.FromPolygons(x.tolist(),tt.tolist()); D_=np.zeros_like(x); L_=np.zeros(len(x)); k=0
                for q in pp:
                    h=bv.find_nearest(Vector(q),.12)
                    if h[0] is None: continue
                    r=Vector(q)-h[0]; l=r.length
                    if r.dot(h[1])<=.3*l or l<.001: continue
                    k+=1; r=r*((l+.002)/l)
                    for j in tt[h[2]]:
                        if l>L_[j]: L_[j]=l; D_[j]=r
                if it==0: c0+=k
                S_=D_.copy(); on=L_>0
                for _ in range(2): S_=.5*S_+.5*avg(S_); S_[on]=D_[on]
                S_[~dk]=0; x=x+S_
        X[f]=x; ex.append(c0)
    print("[col]",clip,"露在壳外的裤子点 每帧平均 %.0f 最多 %d"%(np.mean(ex),max(ex)))
    X=X.astype("<f4"); print("[col]",clip,"撑出 mm 平均 %.1f 最大 %.1f"%(1e3*OO.mean(),1e3*OO.max()))
    open(f"{COL}/col_{clip}.pc2","wb").write(b"POINTCACHE2\0"+struct.pack("<iiffi",1,X.shape[1],0.,1.,len(X))+X.tobytes()); np.savez(f"{COL}/col_{clip}.npz",X=X,tri=DT); sys.exit(0)
for o in colliders: bpy.data.objects.remove(o)
_z=np.load(f"{COL}/col_{clip}.npz"); CX=_z["X"]; TRI=_z["tri"]
if not A["hands"]:                                                 # 跑步时手会把前襟撩起来：手掌不当碰撞体，只留到手腕
    hd=arm.matrix_world@arm.data.bones["mixamorig:LeftHand"].head_local; T0=np.load(f"{COL}/col_run.npz")["X"][0]; wr=[arm.matrix_world@arm.pose.bones[b].head for b in("mixamorig:LeftHand","mixamorig:RightHand")] if 0 else [Vector((s_*.579,-.028,1.117)) for s_ in(1,-1)]; far=np.zeros(len(T0),bool)
    for s_,w_ in zip((1,-1),wr): far|=(((T0[:,0]*s_-abs(w_.x))-(T0[:,2]-w_.z))*.7071>.015)&(T0[:,0]*s_>.45)&(T0[:,2]>.75)
    TRI=TRI[~far[TRI].any(1)&True]; print("[coat] 碰撞壳去掉手掌面",int(far.sum()))
if SEW and A["pit"]:                                               # 缝合时腋窝那块不挡：上衣在腋下堆的褶把壳撑厚，四条缝的交点合不拢
    q=CX[0][TRI].mean(1); k=np.linalg.norm((np.stack([abs(q[:,0]),q[:,1],q[:,2]],1)-[.215,-.01,1.345])/[1,1.5,1],axis=1)<A["pit"]; TRI=TRI[~k]; print("[coat] 腋窝让开的面",int(k.sum()))
me=bpy.data.meshes.new("Shell"); me.from_pydata(CX[0].tolist(),[],TRI.tolist()); sh_=bpy.data.objects.new("Shell",me); sc.collection.objects.link(sh_); sh_.hide_render=True
if not SEW: m=sh_.modifiers.new("Cache","MESH_CACHE"); m.cache_format="PC2"; m.filepath=f"{COL}/col_{clip}.pc2"; m.frame_start=1
sh_.modifiers.new("Collision","COLLISION"); sh_.collision.thickness_outer=A["col"]; sh_.collision.cloth_friction=A["fric"]
def inner(name,d):                                                  # 只给验证图看
    X=np.load(f"{d}/sim_{clip}.npz")["Shirt"][0]; me=bpy.data.meshes.new(name); me.from_pydata(X.tolist(),[],np.load(d+"/topo_Shirt.npz")["tri"].tolist()); o=bpy.data.objects.new(name,me); sc.collection.objects.link(o); return o
IN=[inner("InShirt",A["inner1"]),inner("InPants",A["inner2"])] if SEW else []

def cloth(o,frames,pin=None):
    c=o.modifiers.new("Cloth","CLOTH"); s=c.settings; s.quality=A["quality"]; s.mass=A["mass"]; s.tension_stiffness=s.compression_stiffness=A['ten']; s.shear_stiffness=8; s.bending_stiffness=A["bend"]
    s.tension_damping=s.compression_damping=s.shear_damping=8; s.bending_damping=A['bdamp']; s.air_damping=A['air']
    if pin: s.vertex_group_mass=pin; s.pin_stiffness=30.
    k=c.collision_settings; k.collision_quality=4; k.distance_min=A['dist']; k.use_self_collision=bool(A['self']); k.self_distance_min=.006; k.self_friction=2
    c.point_cache.frame_start,c.point_cache.frame_end=1,frames; return c

SZ=1.42; BTN=(1.125,1.005,.885)                                    # 扣子高度（裁片坐标）；close = 扣上最上面几颗
if SEW:
    h=A["h"]; nw,top,sp,ua=A["neck_w"],A["top"],A["sp_x"],A["ua_x"]; zsp=top-(sp-nw)*math.tan(math.radians(A["slope"])); zua=zsp-A["arm_depth"]; zh=A["hem"]-A["lift"]; zw=A["waist_z"]
    def half(back):
        k=-.004 if back else .010; cbi=A["cb_in"]+.25*max(0,A["waist_in"]-.012); cx=(lambda z:cbi*math.exp(-((z-zw)/.13)**2)) if back else None
        side=[V2(A["hem_x"]+(ua-A["hem_x"])*t-A["waist_in"]*math.exp(-((zh+(zua-zh)*t-zw)/.12)**2),zh+(zua-zh)*t) for t in (i/40 for i in range(41))]
        e={"side":side,"arm":bez(side[-1],V2(ua-.05-k,zua),V2(sp+.002-k,zsp-.45*A["arm_depth"]),V2(sp,zsp)),"sh":[V2(sp,zsp),V2(nw,top)]}
        if back:
            e["neck"]=bez(V2(nw,top),V2(nw*.8,top-A["neck_back"]),V2(nw*.5,top-A["neck_back"]),V2(0,top-A["neck_back"]))
            e["cb"]=[V2(cx(z),z) for z in np.linspace(top-A["neck_back"],A["vent"],30)]; e["cb"][0]=e["neck"][-1]
            vl=A["vent_lap"]                                          # 后开衩搭叠：两片各多出 vent_lap 压过中线，站着时开衩是合上的（真大衣的做法）
            e["vent"]=[e["cb"][-1],V2(-vl,A["vent"]-.03),V2(-vl,zh)] if vl>0 else [e["cb"][-1],V2(0,zh)]; e["hem"]=[V2(-vl,zh),side[0]]; order=["hem","side","arm","sh","neck","cb","vent"]
        else:
            fx,bz=A["fx"],A["button_z"]
            ri=A["roll_in"]; P0_,P3_=V2(nw,top),V2(fx,bz)                # 领口收窄：翻折线从往外鼓的弧线（0）拉向领侧点到扣位的直线（1），V 字开口变窄
            e["roll"]=bez(P0_,V2(nw-.002,top-.13).lerp(P0_.lerp(P3_,1/3),ri),V2(fx+.030,bz+.14).lerp(P0_.lerp(P3_,2/3),ri),P3_); fd=A["front_drop"]                                        # 前襟加长：前中比侧缝长 front_drop，补上胸口把前片顶起来的那一段，下摆才是平的
            e["front"]=[V2(fx,bz),V2(fx,zh-fd)]; e["hem"]=[V2(fx+(side[0].x-fx)*t,zh-fd*(lambda u:1-u*u*(3-2*u))(min(1,t/.7))) for t in (i/16 for i in range(17))]; e["hem"][-1]=side[0]; order=["hem","side","arm","sh","roll","front"]
        return e,order
    (Fr,oF),(Bk,oB)=half(False),half(True); ahF,ahB=plen(Fr["arm"]),plen(Bk["arm"]); L=A["sleeve_len"]; ch=A["cap_h"]
    def sleeve(target,k):
        cap=lambda w:bez(V2(0,0),V2(0,(.45-.5*k)*w),V2(ch,(.55-k)*w),V2(ch,w)); lo,hi=.08,.45
        for _ in range(40): w=(lo+hi)/2; lo,hi=(w,hi) if plen(cap(w))<target else (lo,w)
        return {"cap":cap(w),"under":[V2(ch,w),V2(L,A["cuff_w"])],"cuff":[V2(L,A["cuff_w"]),V2(L,0)],"top":[V2(L,0),V2(0,0)]},w
    (SF,wF),(SB,wB)=sleeve(ahF+.008,.10),sleeve(ahB+.012,-.05); oS=["cap","under","cuff","top"]
    print("[coat] 胸围 %.0f 下摆 %.0f 肩宽 %.0f 前/后袖窿 %.1f/%.1f 袖肥 %.1f 袖口 %.0f 袖长 %.1f 衣长 %.0f cm"%(400*ua-200*A["fx"],400*A["hem_x"],200*sp,100*ahF,100*ahB,100*(wF+wB),200*A["cuff_w"],100*L,100*(top-A["hem"])))
    n_of=lambda *p:max(2,round(max(plen(x) for x in p)/h)); cF={k:n_of(Fr[k]) for k in oF}; cB={k:n_of(Bk[k]) for k in oB}
    for k in("side","sh"): cF[k]=cB[k]=n_of(Fr[k],Bk[k])
    na=n_of(Fr["arm"],Bk["arm"]); cF["arm"]=cB["arm"]=na; cSF={k:n_of(SF[k],SB[k]) for k in oS}; cSF["cap"]=na; cSB=dict(cSF)
    piv=arm.matrix_world@arm.data.bones["mixamorig:LeftArm"].head_local; ay=piv.y; X=np.concatenate([np.array([v.co for v in o.data.vertices]) for o in IN]); q=X[(X[:,2]>zh)&(abs(X[:,0])<.25)]; yf,yb=q[:,1].min()-.045,q[:,1].max()+.045; a=math.radians(A["apose"])
    V=[];Fc=[];Pr=[];UV=[];PID=[];EI={}
    lay={}; wx=lambda P,ks,i:max(p[i] for k in ks for p in P[k])-min(p[i] for k in ks for p in P[k]); xB=max(.42,.05+wx(Fr,oF,0)); xS=max(.83,xB+wx(Bk,oB,0)+.05); SZ=max(1.42,xS+L+.025,.04+max(wx(Fr,oF,1),wx(Bk,oB,1)))      # 贴图版面跟着裁片放大：下摆宽了也不会几片叠在一起
    def add(key,pan,cnt,order,to3d,out_y,off,sd):
        co,tr,ei=mesh_panel(pan,order,cnt); x0=min(p.x for k in order for p in pan[k]); y0=min(p.y for k in order for p in pan[k]); o=len(V); lay[key]=dict(off=(off[0]-x0,off[1]-y0),edges={k:[(p.x,p.y) for p in pan[k]] for k in order})
        V.extend(to3d(p) for p in co); UV.extend(((p.x+off[0]-x0)/SZ,(p.y+off[1]-y0)/SZ) for p in co); PID.extend([key]*len(co)); A_,B_,C_=(V[o+i] for i in tr[0]); fl=(B_-A_).cross(C_-A_).y*out_y<0
        Fc.extend(tuple(o+i for i in (t[::-1] if fl else t)) for t in tr); EI[key,sd]={k:[o+i for i in v] for k,v in ei.items()}
    for sd in(1,-1):
        add("F",Fr,cF,oF,lambda p:Vector((sd*(p.x+A['fdx']),yf-(.03*max(0,min(1,(.10-p.x)/.05)) if sd>0 else 0),p.y+A['dz'])),-1,(.02,.02),sd); add("B",Bk,cB,oB,lambda p:Vector((sd*(p.x+.002),yb+(.012*max(0,min(1,(.06-p.x)/.04))*max(0,min(1,(A["vent"]-.02-p.y)/.05)) if sd>0 and A["vent_lap"]>0 else 0),p.y+A['dz'])),1,(xB,.02),sd)
        def t3(p,y,half_w):
            u_=max(0,min(1,(p.x-ch)/(L-ch))); x,z=sd*(sp-.02+p.x),piv.z+.5*(half_w*(1-u_)+A["cuff_w"]*u_)-p.y; dx,dz=(x-piv.x*sd)*sd,z-piv.z; return Vector((sd*(piv.x+dx*math.cos(a)+dz*math.sin(a)),y,piv.z-dx*math.sin(a)+dz*math.cos(a)+A['dz_s']))
        add("SF",SF,cSF,oS,lambda p:t3(p,ay-.10,wF),-1,(xS,.02),sd); add("SB",SB,cSB,oS,lambda p:t3(p,ay+.10,wB),1,(xS,.34),sd)
        f,b,s,t=(EI[k,sd] for k in("F","B","SF","SB")); Pr+=zip(f["side"],b["side"]); Pr+=zip(f["sh"],b["sh"]); Pr+=zip(f["arm"][::-1],s["cap"]); Pr+=zip(b["arm"][::-1],t["cap"]); Pr+=zip(s["under"],t["under"]); Pr+=zip(s["top"],t["top"])
    Pr+=zip(EI["B",1]["cb"],EI["B",-1]["cb"]); Pr=list(dict.fromkeys(p for p in Pr if p[0]!=p[1])); SW=list(Pr); BP=[]
    if 1:                                                          # 扣上：左右前片在前中线上、扣子高度的点拉到一起（不焊死）。敞开穿的也先扣着缝，再松开，前襟才垂得正
        o_=lay["F"]["off"]; fv={sd:min(EI["F",sd]["hem"]) for sd in(1,-1)}; n_=PID.index("B"); loc=[(UV[i][0]*SZ-o_[0],UV[i][1]*SZ-o_[1]) for i in range(n_)]; st2=len(V)//2
        for z in BTN[:int(A["close"]) or 2]: i=min(range(n_),key=lambda i:math.hypot(loc[i][0]-max(0,A["fx"]),loc[i][1]-z)); BP.append((i,i+st2)); assert PID[i+st2]=="F" and abs(UV[i][0]-UV[i+st2][0])<1e-6
        SW+=BP; tk=[]
        for i in (set(EI["F",1]["front"]) if A["fx"]<-.005 else ()):      # 疏缝：两片的前襟边各自钉在对面那片的对应位置，叠门才平
            x_,z_=loc[i]
            if z_<A["baste"]: continue
            j=min(range(n_),key=lambda j:math.hypot(loc[j][0]+x_,loc[j][1]-z_)); tk+=[(i,j+st2),(j,i+st2)]
        if A["vent_lap"]>0:                                       # 后开衩也疏缝：每片的开衩边钉在对面那片离中线同样远的地方，缝好时就是合着的。不钉的话臀部会把它撑成八字，定型以后一直张着
            o_=lay["B"]["off"]; bi_=[i for i in range(st2) if PID[i]=="B"]; lb={i:(UV[i][0]*SZ-o_[0],UV[i][1]*SZ-o_[1]) for i in bi_}
            for i in EI["B",1]["vent"][1:]:
                x_,z_=lb[i]; j=min(bi_,key=lambda j:math.hypot(lb[j][0]+x_,lb[j][1]-z_)); tk+=[(i,j+st2),(j,i+st2)]
        SW+=tk; SW=list(dict.fromkeys(SW)); print("[coat] 疏缝",len(tk)); print("[coat] 扣上",len(BP),"颗",[tuple(round(c,3) for c in loc[i]) for i,_ in BP])
    me=bpy.data.meshes.new("CoatP"); me.from_pydata([tuple(v) for v in V],SW,Fc); ul=me.uv_layers.new(name="Pattern")
    for lp in me.loops: ul.data[lp.index].uv=UV[lp.vertex_index]
    bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.join_triangles(bm,faces=bm.faces[:],angle_face_threshold=math.radians(10),angle_shape_threshold=math.radians(50)); bm.to_mesh(me); bm.free()
    o=bpy.data.objects.new("CoatP",me); sc.collection.objects.link(o); print("[coat] 点",len(V),"缝线对",len(Pr))
    for nm,ks in(("Cuff",("cuff",)),("Neck",("neck","roll")),("Front",("front",)),("Hem",("hem",)),("Vent",("vent",))):
        g=o.vertex_groups.new(name=nm); g.add(sorted({i for e in EI.values() for k in ks if k in e for i in e[k]}),1.,"REPLACE")
    for nm,k in(("Left",0),("Right",st2)): o.vertex_groups.new(name=nm).add([i+k for i in range(n_)],1.,"REPLACE")
    c=cloth(o,F); s=c.settings; s.use_sewing_springs=True; s.sewing_force_max=0; ew=s.effector_weights
    for f,g in((1,0.),(A["sew_frames"],0.),(A["sew_frames"]+10,1.)): ew.gravity=g; ew.keyframe_insert("gravity",frame=f)
    t0=time.time(); dg=bpy.context.evaluated_depsgraph_get()
    for f in range(1,F+1):
        sc.frame_set(f)
        if f%10==0 or f==F: d=o.evaluated_get(dg).data.vertices; g=sorted(((d[i].co-d[j].co).length,i,j) for i,j in Pr); print("[coat] f%d 缝口 中位 %.1f 最大 %.1f cm"%(f,100*g[len(g)//2][0],100*g[-1][0]),np.round(d[g[-1][1]].co,2),"%.0fs"%(time.time()-t0),flush=True)
    d=o.evaluated_get(dg).data.vertices; BC=np.array([(d[i].co+d[j].co)/2 for i,j in BP]);
    c=freeze(o,"Coat",Pr); bpy.data.objects.remove(o); gi={g.name:g.index for g in c.vertex_groups}
    # 熨平叠门：两片合起来拟合一张顺的面，左片放外面、右片放里面
    o_=lay["F"]["off"]; ul=c.data.uv_layers[0].data; pq={}
    for lp in c.data.loops:
        x_,z_=ul[lp.index].uv[0]*SZ-o_[0],ul[lp.index].uv[1]*SZ-o_[1]; g={q.group for q in c.data.vertices[lp.vertex_index].groups}; k=(gi["Left"] in g)-(gi["Right"] in g)
        if k and x_<.16 and z_<1.26: pq[lp.vertex_index]=(k*x_,z_,k)
    if A["fx"]<-.005:
        ix=np.array(list(pq)); U=np.array([pq[i] for i in ix]); X0=np.array([c.data.vertices[i].co for i in ix]); sm=lambda t:(lambda t:t*t*(3-2*t))(np.clip(t,0,1))
        for i,(u_,z_,k) in zip(ix,U):
            t=float(sm((.10-abs(u_))/.05)*sm((1.21-z_)/.05))
            if t<=0: continue
            d=U[:,:2]-[u_,z_]; w=np.exp(-(d[:,0]**2+(d[:,1]*.6)**2)/(2*.022**2)); M=np.c_[np.ones(len(d)),d]; p=np.linalg.solve(M.T@(w[:,None]*M),M.T@(w[:,None]*X0))[0]; p[1]-=k*.0045*float(sm((.05-abs(u_))/.03)); v=c.data.vertices[i]; v.co=v.co.lerp(Vector(p),t)
    # 归正缝线：肩缝拉直、肩头端往后挪 sh_back；袖窿理成顺的一圈；周围的布在原来的面上跟着匀过去
    if A["sh_back"]>=0:
        from mathutils.bvhtree import BVHTree
        me=c.data; X0=np.array([v.co for v in me.vertices]); nv=len(X0); ed=np.array([e.vertices[:] for e in me.edges]); dg_=np.bincount(ed.ravel(),minlength=nv)[:,None]
        def avg(Y): o_=np.zeros_like(Y); np.add.at(o_,ed[:,0],Y[ed[:,1]]); np.add.at(o_,ed[:,1],Y[ed[:,0]]); return o_/np.maximum(dg_,1)
        lv=np.array([l.vertex_index for l in me.loops]); lu=np.array([d_.uv[:] for d_ in me.uv_layers[0].data])*SZ
        def edge(pn,k,sd):                                         # 某条缝上的点，按裁片边长排好
            E=np.array(lay[pn]["edges"][k]); p=lu-np.array(lay[pn]["off"]); a_,b_=E[:-1],E[1:]; d_=b_-a_; L_=np.r_[0,np.cumsum(np.linalg.norm(d_,axis=1))]; r_={}
            for v,q_ in zip(lv,p):
                if X0[v,0]*sd<=0 or (q_<E.min(0)-.003).any() or (q_>E.max(0)+.003).any(): continue
                t_=np.clip(((q_-a_)*d_).sum(1)/(d_*d_).sum(1),0,1); e_=np.linalg.norm(a_+t_[:,None]*d_-q_,axis=1); i=e_.argmin()
                if e_[i]<4e-4: r_[v]=L_[i]+t_[i]*(L_[i+1]-L_[i])
            i=sorted(r_,key=r_.get); return i,np.array([r_[j] for j in i])
        T_={}; seams=[]
        for sd in(1,-1):
            sh,ss_=edge("F","sh",sd); fa,_=edge("F","arm",sd); ba,_=edge("B","arm",sd); assert sh[0]==fa[-1]==ba[-1],"肩点没对上"
            ring=fa+ba[::-1][1:]; ring=ring[:-1] if ring[-1]==ring[0] else ring; Q=X0[ring]; s_=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.r_[Q,Q[:1]],axis=0),axis=1))]; u=2*np.pi*s_[:-1]/s_[-1]
            M=np.stack([np.ones_like(u)]+[g_(k*u) for k in(1,2,3) for g_ in(np.cos,np.sin)],1); Y=M@np.linalg.lstsq(M,Q,rcond=None)[0]
            top=ring.index(sh[0]); w=np.exp(-(((s_[:-1]-s_[top]+s_[-1]/2)%s_[-1]-s_[-1]/2)/.060)**2); Y[:,1]+=A["sh_back"]*w
            for v,y in zip(ring,Y): T_[v]=y
            t_=ss_/ss_[-1]; P0,P1=Y[top],X0[sh[-1]]; zc=np.polyfit(t_,X0[sh][:,2],2)
            for v,t in zip(sh[1:-1],t_[1:-1]): p=P0+(P1-P0)*t; p[2]=np.polyval(zc,t); T_[v]=p
            seams+=[(sh,"肩"),(ring,"袖窿")]
        iv=np.array(list(T_)); tv=np.array([T_[i] for i in iv]); dn=np.full(nv,9.)
        for i in iv: dn=np.minimum(dn,np.linalg.norm(X0-X0[i],axis=1))
        keep=np.zeros(nv,bool); fe={}
        for p in me.polygons:
            for k_ in p.edge_keys: fe[k_]=fe.get(k_,0)+1
        for k_,n__ in fe.items():
            if n__==1: keep[list(k_)]=True
        keep|=dn>.13; keep[iv]=False; Dp=np.zeros_like(X0); Dp[iv]=tv-X0[iv]
        for _ in range(1500): N_=avg(Dp); N_[keep]=0; N_[iv]=tv-X0[iv]; Dp=N_
        XS=X0.copy(); w=np.clip((.10-dn)/.05,0,1)[:,None]; w[keep]=0                  # 缝附近的小鼓包先抚平
        for _ in range(8): XS=XS+w*.5*(avg(XS)-XS)
        for _ in range(8): XS=XS-w*.51*(avg(XS)-XS)*.9
        bv=BVHTree.FromPolygons(XS.tolist(),[list(p.vertices) for p in me.polygons]); mv=np.linalg.norm(Dp,axis=1)
        for i in np.where((dn<.13)&~keep)[0]: me.vertices[i].co=bv.find_nearest(Vector(X0[i]+Dp[i]))[0]
        X1=np.array([v.co for v in me.vertices]); print("[coat] 归正缝线：缝上挪动 mm 中位 %.0f 最大 %.0f，肩点 y %.3f -> %.3f"%(1e3*np.median(mv[iv]),1e3*mv[iv].max(),X0[seams[0][0][0],1],X1[seams[0][0][0],1]))
    z=[v.co.z for v in c.data.vertices]; print("[coat] z %.3f..%.3f 点 %d"%(min(z),max(z),len(z)))
    np.save(A["out"]+"/button.npy",BC); np.savez(A["out"]+"/rest.npz",X=np.array([v.co for v in c.data.vertices],np.float32),tri=np.array([(l[0],l[i],l[i+1]) for l in (list(p.vertices) for p in c.data.polygons) for i in range(1,len(l)-1)]))
    json.dump(dict(size=SZ,panels=lay,A={k:v for k,v in A.items()}),open(A["out"]+"/layout_coat.json","w"))
    if not A["render"]: c.modifiers.clear(); bpy.ops.wm.save_as_mainfile(filepath=A["out"]+"/coat_rest.blend"); sys.exit(0)
    brc.set_mat(c,brc.simple_mat("Camel",(.55,.33,.16,1),rough=.9)); brc.set_mat(IN[0],brc.simple_mat("Tee",(.8,.77,.7,1),rough=.9)); brc.set_mat(IN[1],brc.simple_mat("Jean",(.05,.09,.2,1),rough=.9)); brc.set_mat(body,brc.simple_mat("Skin",(.6,.45,.36,1),rough=.6))
    m=c.modifiers.new("Sub","SUBSURF"); m.levels=m.render_levels=1
    sc.frame_set(1); brc.ground(60,z=0); brc.setup_render(sc,"EEVEE",(A["res"],A["res"]),32,view="AgX"); brc.world_color(sc,(.35,.37,.4),.8)
    for name,d in(("front",(0,-1,.1)),("side",(1,-.1,.1)),("back34",(-.6,1,.2)),("back",(0,1,.05)),("f34",(.6,-1,.3))):
        cam,cen,r=brc.camera_fit(sc,[c],direction=d,lens=45,margin=1.12,name="Cam_"+name)
        if name=="front": brc.three_point(sc,cen,r,key=90)
        sc.camera=cam; brc.render_still(f"{A['out']}/rest_{name}.png")
    bpy.ops.wm.save_as_mainfile(filepath=A["out"]+"/coat_rest.blend"); sys.exit(0)

# ------------------------------------------------ 穿着动
with bpy.data.libraries.load(A["out"]+"/coat_rest.blend") as (a_,b_): b_.objects=["Coat"]
c=b_.objects[0]; sc.collection.objects.link(c); c.modifiers.clear(); sc.frame_set(1); bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get()
R0=np.array([v.co for v in c.data.vertices]); 
def coat_weights(o):                                               # 腰以下不跟大腿走，跟胯：定型力把下摆往“挂在胯上的形状”拉
    W=body_weights(o)
    if not A["hold"]: return W
    for v,w in zip(o.data.vertices,W):
        z=(o.matrix_world@v.co).z; t=max(0,min(1,(1.12-z)/.12)); t=t*t*(3-2*t); sl=sum(x for n,x in w.items() if "Arm" in n or "Hand" in n)
        if t>0 and sl<.3:
            for n in w: w[n]*=1-t
            w["mixamorig:Hips"]=w.get("mixamorig:Hips",0)+t*1.
    return W
skin_to_rest(c,coat_weights); dg=bpy.context.evaluated_depsgraph_get(); e=c.evaluated_get(dg); R1=np.array([e.matrix_world@v.co for v in e.data.vertices]); print("[coat] 蒙皮还原误差 mm %.2f"%(1e3*abs(R1-R0).max()))
pin=c.vertex_groups.new(name="Pin"); gi={g.name:g.index for g in c.vertex_groups}; ss=lambda t:(lambda t:t*t*(3-2*t))(max(0,min(1,t))); sj=arm.matrix_world@arm.data.bones["mixamorig:LeftArm"].head_local; BC=np.load(A["out"]+"/button.npy")
for v,p in zip(c.data.vertices,R0):
    ax=abs(p[0]); w=0.
    if p[2]>1.40 and ax<.24: w=A["pin_sh"]*ss((p[2]-(1.575-.45*max(0,ax-.09)))/.045)          # 领圈和肩线：外套挂在这里
    s=((ax-sj.x)-(p[2]-sj.z))*.7071                                                              # 沿胳膊往外的距离
    if ax>.27 and s>.12: w=max(w,A["pin_sleeve"])
    if any(g.group==gi["Cuff"] and g.weight>.5 for g in v.groups): w=max(w,A["pin_sleeve"]*3)
    if A["hold"]: w=max(w,A["hold"]+(A["hold_hem"]-A["hold"])*ss((1.16-p[2])/.30))                                   # 定型：全衬把整件撑回原来的形状（Blender 里实际力度 = 权重的 4 次方）
    if A["close"] and BC is not None and any(g.group in(gi["Left"],gi["Right"]) for g in v.groups): w=max(w,.80*math.exp(-min(((p-(BC[0]+(BC[int(A["close"])-1]-BC[0])*t_))[[0,2]]**2).sum() for t_ in np.linspace(0,1,12))/.045**2))      # 扣着的扣子：两层在这里不分开
    if w>.002: pin.add([v.index],w,"REPLACE")
k=cloth(c,F,"Pin").settings
if A["canvas"]>A["bend"]:                                          # 硬衬：前襟+胸口、肩头、下摆和袖口折边比面料硬
    g=c.vertex_groups.new(name="Canvas"); near=lambda n_:np.array([[*R0[v.index]] for v in c.data.vertices if any(q.group==gi[n_] and q.weight>.5 for q in v.groups)])
    E_=[(near("Front"),.085),(near("Hem"),.05),(near("Cuff"),.05),(near("Vent"),.05),(near("Neck"),.10)]
    for v,p in zip(c.data.vertices,R0):
        w=max(1-ss((np.sqrt(((e-p)**2).sum(1)).min()-r*.6)/(r*.8)) for e,r in E_)
        if p[2]>1.47 and abs(p[0])<.29: w=1.
        elif p[1]<-.03 and p[2]>1.20 and abs(p[0])<.17: w=max(w,.8)
        g.add([v.index],w,"REPLACE")
    k.vertex_group_bending="Canvas"; k.bending_stiffness_max=A["canvas"]
m=c.modifiers.new("Sub","SUBSURF"); m.levels=m.render_levels=1
if A["wind"]:
    w=bpy.data.objects.new("Wind",None); sc.collection.objects.link(w); brc.activate(w); bpy.ops.object.forcefield_toggle(); w.field.type="WIND"; w.field.strength=A["wind"]; w.field.noise=A["wind"]*.4; w.rotation_euler=(math.radians(-90),0,0)
out=[];ar=[];t0=time.time()
for f in range(1,F+1):
    sc.frame_set(f); dg=bpy.context.evaluated_depsgraph_get(); e=c.evaluated_get(dg); me=e.to_mesh(); v=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get("co",v); W=np.array(e.matrix_world); out.append((v.reshape(-1,3)@W[:3,:3].T+W[:3,3]).astype(np.float32))
    if f==1:
        ul=me.uv_layers[0].data; q=[];uv=[]
        for p in me.polygons:
            l=list(p.loop_indices)
            for t in([0,1,2],[0,2,3])[:len(l)-2]: q.append([me.loops[l[k]].vertex_index for k in t]); uv.append([tuple(ul[l[k]].uv) for k in t])
    e.to_mesh_clear()
    if f%25==0: print("[coat]",clip,f,"%.0fs"%(time.time()-t0),"z %.2f"%out[-1][:,2].min(),flush=True)
np.savez(f"{A['out']}/coat_{clip}.npz",X=np.array(out),tri=np.array(q),uv=np.array(uv,np.float32))
