"""
coat_post.py — 模拟之后给外套加零件，并合进整套： blender -b --python coat_post.py -- <外套目录> <里面整套目录 nC> <输出目录 nD> <clip>
  Coat 外层 / Lining 里衬（往里 4 mm，带边）/ Collar 翻领+驳头+袋盖 / Button 扣子。零件全按裁片坐标定位，逐帧跟着底下那块布走。
  里面的衣服压回外套里面：见 coat_in.py。
"""
import sys,json,time,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
C,I,O,clip=sys.argv[sys.argv.index("--")+1:][:4]; t0=time.time(); Z=np.load(f"{C}/coat_{clip}.npz"); X=Z["X"].astype(np.float64); tri=Z["tri"]; uv=Z["uv"].astype(float); lay=json.load(open(C+"/layout_coat.json")); SZ=lay["size"]; PN=lay["panels"]; A=lay["A"]; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from seamfix import fix; X=fix(X,tri,uv,lay); F,N=X.shape[:2]; R=X[0]; TH=.0040
def vn(X,tri):
    a,b,c=(X[:,tri[:,k]] for k in range(3)); fn=np.cross(b-a,c-a); o=np.zeros_like(X)
    for f in range(len(X)):
        for k in range(3):
            for ax in range(3): o[f,:,ax]+=np.bincount(tri[:,k],fn[f,:,ax],X.shape[1])
    return o/np.maximum(np.linalg.norm(o,axis=-1,keepdims=True),1e-12)
VN=vn(X,tri)
if (VN[0][:,1]*(R[:,1]-R[:,1].mean())).sum()<0: tri=tri[:,::-1]; uv=uv[:,::-1]; VN=-VN      # 法线朝外
# ---- 三角属于哪片、哪边
cu=uv.mean(1)*SZ; own=np.full(len(tri),"",object)
def pip(P,q): 
    P=np.array(P); x,y=q[:,0:1],q[:,1:2]; a,b=P,np.roll(P,-1,0); c=((a[:,1]>y)!=(b[:,1]>y))&(x<(b[:,0]-a[:,0])*(y-a[:,1])/np.where(b[:,1]==a[:,1],1e-12,b[:,1]-a[:,1])+a[:,0]); return c.sum(1)%2==1
for k,p in PN.items(): own[pip([q for e in p["edges"].values() for q in e[:-1]],cu-np.array(p["off"]))&(own=="")]=k
sx=np.sign(R[tri].mean(1)[:,0])
ids=np.where(own=="F")[0]; par={}                                 # 叠门会越过中线：左右前片按连通分，不按 x 正负分
def rt(i):
    while par.setdefault(i,i)!=i: par[i]=par[par[i]]; i=par[i]
    return i
for t in tri[ids]: a,b,c=(rt(int(i)) for i in t); par[b]=a; par[rt(c)]=a
lab=np.array([rt(int(t[0])) for t in tri[ids]])
for l in np.unique(lab): m=ids[lab==l]; sx[m]=np.sign(R[tri[m]].mean((0,1))[0])
def bind(panel,sd,q):          # 裁片坐标 -> (三角, 重心)
    ids=np.where((own==panel)&(sx==sd))[0]; T=uv[ids]*SZ-np.array(PN[panel]["off"]); a,b,c=T[:,0],T[:,1],T[:,2]; D=(b[:,1]-c[:,1])*(a[:,0]-c[:,0])+(c[:,0]-b[:,0])*(a[:,1]-c[:,1]); D=np.where(abs(D)<1e-12,1e-12,D); ti=[];w=[]
    for x,y in q:
        l0=((b[:,1]-c[:,1])*(x-c[:,0])+(c[:,0]-b[:,0])*(y-c[:,1]))/D; l1=((c[:,1]-a[:,1])*(x-c[:,0])+(a[:,0]-c[:,0])*(y-c[:,1]))/D; m=np.minimum(np.minimum(l0,l1),1-l0-l1); j=m.argmax(); u=np.clip([l0[j],l1[j],1-l0[j]-l1[j]],0,1); ti.append(ids[j]); w.append(u/u.sum())
    return np.array(ti),np.array(w)
# ---- 零件：每个点 = 底布上的点 + 沿布法线的偏移 a + 跟着附近一小块布转的偏移 o
P_t=[];P_w=[];P_a=[];P_o=[];P_g=[];GRP=[]; CT=[];CU=[]
def verts(panel,sd,q,a,o=None,g=None):
    t,w=bind(panel,sd,q); n0=sum(len(x) for x in P_t); P_t.append(t);P_w.append(w);P_a.append(np.broadcast_to(np.asarray(a,float),(len(q),)).copy());P_o.append(np.zeros((len(q),3)) if o is None else np.asarray(o,float)); P_g.append(np.full(len(q),-1) if g is None else np.asarray(g)); return np.arange(n0,n0+len(q))
def group(p): GRP.append(p); return len(GRP)-1
def base(t,w,f=0): return (X[f][tri[t]]*w[:,:,None]).sum(1)
def grid(id_,uvw,flip):         # id_: 行×列 顶点号
    r,c=id_.shape
    for i in range(r-1):
        for j in range(c-1):
            q=[(i,j),(i,j+1),(i+1,j+1),(i+1,j)]; q=q[::-1] if flip else q
            for t in((0,1,2),(0,2,3)): CT.append([id_[q[k]] for k in t]); CU.append([uvw[q[k]] for k in t])
def shell(rows,flip,sd,up=None,th=.0045,lo=.0030,tile=.35,panel="F",pillow=.0015):
    """rows: 行 × 列 × 2 的裁片坐标（列从翻折线到外沿）；up: 每行 (组号, 翻折线处抬高向量)。做成有厚度的闭合片。"""
    r,c=rows.shape[:2]; d=np.zeros((r,c)); d[:,1:]=np.cumsum(np.linalg.norm(np.diff(rows,axis=1),axis=2),1); s=np.zeros((r,c)); s[1:]=np.cumsum(np.linalg.norm(np.diff(rows,axis=0),axis=2).mean(1))[:,None]; U=np.stack([d/tile,s/tile],2)
    pan=np.broadcast_to(np.array(panel,object).reshape(-1,1),(r,c)) if not isinstance(panel,str) else np.full((r,c),panel,object); ids=[]
    for a_ in(lo,lo+th):
        id_=np.zeros((r,c),int)
        for pk in np.unique(pan.astype(str)):
            m=pan==pk; q=rows[m]; e_=np.zeros((r,c)); 
            if a_>lo: e_[:]=pillow; e_[0]=e_[-1]=0; e_[:,-1]=0
            ov=gv=None
            if up is not None: ov=np.array([up[i][1]*max(0,1-t)**1.8 for i,j in zip(*np.where(m)) for t in [j/(c-1)]]); gv=np.array([up[i][0] for i,j in zip(*np.where(m))])
            id_[m]=verts(pk,sd,q,a_+e_[m],ov,gv)
        ids.append(id_)
    grid(ids[1],U,flip); grid(ids[0],U,not flip); b,t=ids
    for (ia,ib,ua,fl) in((b[-1],t[-1],U[-1],flip),(b[0],t[0],U[0],not flip),(b[:,-1],t[:,-1],U[:,-1],not flip),(b[:,0],t[:,0],U[:,0],flip)): grid(np.stack([ia,ib]),np.stack([ua,ua+.01]),not fl)
    return ids
f_=PN["F"]["edges"]; b_=PN["B"]["edges"]; roll=np.array(f_["roll"]); nk=np.array(b_["neck"])           # roll：领侧点 → 扣位
def along(P,t): P=np.asarray(P,float); l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; t=np.asarray(t)*l[-1]; return np.stack([np.interp(t,l,P[:,k]) for k in(0,1)],1)
rolx=lambda z:np.interp(z,roll[::-1,1],roll[::-1,0]); bz=lambda p,n:np.array([(1-t)**3*np.array(p[0])+3*(1-t)**2*t*np.array(p[1])+3*(1-t)*t*t*np.array(p[2])+t**3*np.array(p[3]) for t in np.linspace(0,1,n)])
zG=1.545; Gp=np.array([rolx(zG),zG]); Np=Gp+[.056,-.043]; Tp=Np+[.048,.010]; Cp=Np+[.030,.036]; Bp=roll[-1]; nw,top=roll[0]; sh=np.array(f_["sh"]); shd=(sh[0]-sh[-1]); shd/=np.linalg.norm(shd); Sf=roll[0]+shd*.054; bS=np.array(b_["sh"]); bS=bS[-1]+(bS[0]-bS[-1])/np.linalg.norm(bS[0]-bS[-1])*.054; bC=np.array([0,nk[-1][1]-.036])
_c=np.load(f"{C}/col_{clip}.npz"); _i=np.load(f"{I}/sim_{clip}.npz")["Shirt"][0]; _t=np.load(f"{I}/topo_Shirt.npz")["tri"]; NKV=np.concatenate([_c["X"][0],_i]); NKT=np.concatenate([_c["tri"],_t+len(_c["X"][0])]); NK=BVHTree.FromPolygons(NKV.tolist(),NKT.tolist())
def lean(p,h):                                                     # 从翻折线高度往脖子中轴看，最近的东西有多远
    q=np.array([0,NECK[1],p[2]+h]); v=q-(p+[0,0,h]); v[2]=0; v/=np.linalg.norm(v)+1e-9; o=[]
    for dz in(-.012,0,.010):
        k=NK.ray_cast(Vector(p+[0,0,h+dz]-v*.01),Vector(v),.12)
        if k[0] is not None: o.append(k[3]-.01)
    return v,float(np.clip((min(o) if o else .02)-.004,0,.034))
_n=_c["X"][0]; _n=_n[(abs(_n[:,2]-1.63)<.02)&(abs(_n[:,0])<.10)&(_n[:,1]>-.12)]; NECK=_n.mean(0)
ENDS=[]; nc=11; tt=np.linspace(0,1,nc)[None,:,None]; lin=lambda a,b:a[:,None]*(1-tt)+b[:,None]*tt
for sd in(1,-1):
    fl=sd<0
    # 驳头
    out=np.r_[bz((Bp,Bp+[.030,.075],Tp+[-.012,-.130],Tp),30),along([Tp,Np],np.linspace(0,1,8))[1:]]; zi=np.r_[np.linspace(Bp[1],1.52,30),np.linspace(1.52,zG,8)[1:]]; inn=np.stack([rolx(zi),zi],1); inn[-1]=Gp
    shell(lin(inn,out),fl,sd,pillow=.002)
    # 翻领：前段在前片上，过了肩缝到后片
    o1=np.r_[along([Np,Cp],np.linspace(0,1,6)),bz((Cp,Cp+[.004,.022],Sf+[.010,-.020],Sf),14)[1:]]; z1=np.linspace(zG,top,len(o1)); i1=np.stack([rolx(z1),z1],1); i1[-1]=roll[0]
    n2=16; i2=along(nk,np.linspace(0,1,n2)); o2=bz((bS,bS+[-.030,-.012],bC+[.055,0],bC),n2); rows=np.concatenate([lin(i1,o1),lin(i2,o2)[1:]]); pan=np.array(["F"]*len(i1)+["B"]*(n2-1),object); up=[]
    for i,(row,pk) in enumerate(zip(rows,pan)):
        t,w=bind(pk,sd,row[:1]); p=base(t,w)[0]; g=group(p); k=np.clip(i/(len(rows)-1)/.62,0,1); k=k*k*(3-2*k); h_=.022+.005*k; v_,l_=lean(p,h_); up.append([g,v_,l_,h_,k])
    l_=np.array([u[2] for u in up])
    for _ in range(6): l_=np.r_[l_[0],(l_[:-2]+2*l_[1:-1]+l_[2:])/4,l_[-1]]
    up=[(u[0],(np.array([0,0,1.])*u[3]+u[1]*l)*u[4]) for u,l in zip(up,l_)]; print("[post] 领子往里靠 cm",np.round(100*l_[::5],1))
    ids=shell(rows,fl,sd,up=up,panel=pan,pillow=.002); ENDS.append([ids[0][-1],ids[1][-1]])
    # 领座：翻折线往下接回领圈
    r=len(rows); qs=rows[:,0]; a_=np.zeros((r,4),int); a_[:,0]=ids[0][:,0]
    for j,h_ in((1,.6),(2,.25),(3,0.)):
        for pk in("F","B"):
            m=pan==pk; a_[m,j]=verts(pk,sd,qs[m],-.001,np.array([up[i][1]*h_ for i in np.where(m)[0]]),np.array([up[i][0] for i in np.where(m)[0]]))
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(qs,axis=0),axis=1))]; grid(a_,np.stack([np.broadcast_to(np.linspace(0,.03,4)[None],(r,4)),np.broadcast_to(s[:,None],(r,4))],2)/.35,not fl)
    # 斜插袋的袋板
    a=np.array([.120,.985]); d_=np.array([.150,-.022]); w_=np.array([.0035,.024]); rw=np.array([[a+d_*u+w_*v for v in np.linspace(0,1,5)] for u in np.linspace(0,1,20)]); shell(rw,not fl,sd,th=.003,lo=.0026,pillow=.0008)
nC=sum(len(x) for x in P_t); colT=np.array(CT); colU=np.array(CU); CT=[];CU=[]
def button(panel,sd,q,r):
    t,w=bind(panel,sd,[q]); p=base(t,w)[0]; g=group(p); n=(VN[0][tri[t[0]]]*w[0][:,None]).sum(0); n/=np.linalg.norm(n); e1=np.cross(n,[0,0,1.]); e1/=np.linalg.norm(e1); e2=np.cross(n,e1); prof=[(1.,.000),(1.,.0028),(.88,.0040),(.72,.0032),(0.,.0030)]; S_=20; ids=[]
    for rr,h_ in prof: off=np.array([(e1*np.cos(2*np.pi*k/S_)+e2*np.sin(2*np.pi*k/S_))*rr*r+n*(h_*r/.0115+TH/2+.0005) for k in range(S_)]); ids.append(verts(panel,sd,np.repeat([q],S_,0),0.,off,np.full(S_,g)))
    U=np.array([[(.5+.5*rr*np.cos(2*np.pi*k/S_),.5+.5*rr*np.sin(2*np.pi*k/S_)) for k in range(S_)] for rr,_ in prof]); st=len(CT); ii=np.array(ids); ii=np.c_[ii,ii[:,:1]]; UU=np.concatenate([U,U[:,:1]],1); grid(ii,UU,False)
CL=int(A.get("close",0)); BZ=(1.125,1.005,.885)
for i,z in enumerate(BZ): button("F",1 if i<CL else -1,(A["fx"]+.024,z),.0125)      # 扣着的扣子从左片的扣眼里露出来
Ls=A["sleeve_len"]
for sd in(1,-1):
    for i in range(3): button("SB",sd,(Ls-.030-.021*i,.048),.0080)
btT=np.array(CT); btU=np.array(CU)
T_=np.concatenate(P_t);W_=np.concatenate(P_w);a_=np.concatenate(P_a);o_=np.concatenate(P_o);g_=np.concatenate(P_g); GR=np.array(GRP)
# 每组附近 4 cm 的布做刚体拟合
Rg=np.zeros((F,len(GR),3,3))
for g,p in enumerate(GR):
    d2=((R-p)**2).sum(1); k=np.where(d2<.055**2)[0][::2]; w=np.exp(-d2[k]/(2*.025**2)); w/=w.sum(); P0=R[k]-(w[:,None]*R[k]).sum(0); Q=X[:,k]; Q=Q-np.einsum("v,fvi->fi",w,Q)[:,None]; H=np.einsum("v,fvi,vj->fij",w,Q,P0); U,_,V=np.linalg.svd(H); s=np.ones((F,3)); s[:,2]=np.sign(np.linalg.det(U@V)); Rg[:,g]=np.einsum("fij,fj,fjk->fik",U,s,V)
n_b=0
ncol=g_[:nC].max()+1; m=ncol//2                                   # 翻领各行的转动沿领子方向抹平，领子不抖
for a0,b0 in((0,m),(m,ncol)):
    q=Rg[:,a0:b0]; 
    for _ in range(4): q=np.concatenate([q[:,:1],(q[:,:-2]+2*q[:,1:-1]+q[:,2:])/4,q[:,-1:]],1)
    U,_,V=np.linalg.svd(q); Rg[:,a0:b0]=U@V
B=np.einsum("fvki,vk->fvi",X[:,tri[T_]],W_); NN=np.einsum("fvki,vk->fvi",VN[:,tri[T_]],W_); NN/=np.linalg.norm(NN,axis=-1,keepdims=True); PX=B+NN*a_[None,:,None]+np.einsum("fvij,vj->fvi",Rg[:,np.maximum(g_,0)],np.where(g_[:,None]>=0,o_,0))
Col=PX[:,:nC]; Btn=PX[:,nC:]; btT=btT-nC
# 驳头轻轻抹平：底布上的小褶不印到驳头上
nb=np.unique(np.sort(np.concatenate([colT[:,[0,1]],colT[:,[1,2]],colT[:,[2,0]]]),1),axis=0); nb=np.concatenate([nb,nb[:,::-1]]); dg=np.maximum(np.bincount(nb[:,0],minlength=nC),1)
D=Col-B[:,:nC]
def lap(Y): o=np.zeros_like(Y); [np.add.at(o[f],nb[:,0],Y[f][nb[:,1]]) for f in range(F)]; return o/dg[None,:,None]
Y=Col.copy(); E=Col-lap(Col)
for _ in range(3): Y=Y+.5*(lap(Y)-Y)+.5*np.broadcast_to(E[:1],E.shape)*0+.5*E
Col=Y
for i,j in zip(*(np.concatenate(e) for e in ENDS)): Col[:,i]=Col[:,j]=(Col[:,i]+Col[:,j])/2      # 翻领后中两半对齐
# ---- 有厚度的外套：外层 +、里衬 −，自由边缝一圈
ed=np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]]); eu=np.concatenate([uv[:,[0,1]],uv[:,[1,2]],uv[:,[2,0]]]); key=np.sort(ed,1); _,ix,ct=np.unique(key,axis=0,return_index=True,return_counts=True); bd=ix[ct==1]; e=ed[bd]; ue=eu[bd]
Out=X+VN*TH/2; In=X-VN*TH/2; rim=np.concatenate([np.stack([e[:,1],e[:,0],e[:,0]+N],1),np.stack([e[:,1],e[:,0]+N,e[:,1]+N],1)]); ru=np.concatenate([np.stack([ue[:,1],ue[:,0],ue[:,0]],1),np.stack([ue[:,1],ue[:,0],ue[:,1]],1)])
used=np.unique(e); mp=np.zeros(2*N,int); mp[:N]=np.arange(N); mp[used+N]=N+np.arange(len(used)); coT=np.concatenate([tri,mp[rim]]); coU=np.concatenate([uv,ru]); Coat=np.concatenate([Out,In[:,used]],1); LiT=tri[:,::-1]; LiU=uv[:,::-1]
D=dict(np.load(f"{I}/sim_{clip}.npz")); [D.pop(k,None) for k in("Vest","Trim")]; SG={}      # 里面的衣服在循环做好以后再压（coat_in.py）
z=np.load(f"{I}/topo_Shirt.npz")["tri"]; q=D["Shirt"][:1].astype(float); SG["Shirt"]=np.sign((vn(q,z)[0]*(q[0]-q[0].mean(0))).sum())
D.update(Coat=Coat.astype(np.float32),Lining=In.astype(np.float32),Collar=Col.astype(np.float32),Button=Btn.astype(np.float32)); np.savez(f"{O}/sim_{clip}.npz",**D)
if clip=="idle":
    import shutil; shutil.copy(f"{I}/topo_Sash.npz",O); bi={}      # 共用外套的骨头：每个点 = 外套三个点的权重混合
    ti=tri[T_[:nC]]; tw=W_[:nC].copy(); bi["Collar"]=(ti,tw,np.concatenate(ENDS[0]),np.concatenate(ENDS[1])); bi["Button"]=(tri[T_[nC:]],W_[nC:]); one=np.array([1.,0,0]); q=np.arange(N); bi["Lining"]=(np.repeat(q[:,None],3,1),np.tile(one,(N,1))); q=np.r_[q,used]; bi["Coat"]=(np.repeat(q[:,None],3,1),np.tile(one,(len(q),1)))
    for g,b in bi.items(): np.savez(f"{O}/bind_{g}.npz",i=b[0],w=b[1],ea=b[2] if len(b)>2 else [],eb=b[3] if len(b)>2 else [])
    if CL:                                                         # 扣着时，压在左片底下的那条右片不画：压成骨骼动画后两层会互相戳
        def under(p,sd): return (sd<0)&(p[:,0]<-np.where(p[:,1]>Bp[1],rolx(p[:,1]),Bp[0])-.012)&(p[:,1]>BZ[CL-1]-.01)
        Fo=np.array(PN["F"]["off"]); isF=own=="F"; k=np.zeros(len(tri),bool); k[isF]=under(cu[isF]-Fo,sx[isF]); vk=np.zeros(N,bool); vk[tri[k]]=True; vq=np.ones(N,bool); vq[tri[~k]]=False; rk=vq[e].any(1)
        ck=np.r_[k,rk,rk]; bp=np.einsum("vki,vk->vi",uv[T_[:nC]]*SZ,W_[:nC])-Fo; cv=(own[T_[:nC]]=="F")&under(bp,sx[T_[:nC]]); lk=cv[colT].all(1); print("[post] 叠门底下不画的面",int(ck.sum()),int(lk.sum()))
        KEEP={"Coat":~ck,"Lining":~k,"Collar":~lk}
    else: KEEP={}
    f=F-1; sh=np.load(f"{C}/col_{clip}.npz"); V=[];Fc=[]
    PT={"Coat":(Coat,coT,coU),"Lining":(In,LiT,LiU),"Collar":(Col,colT,colU),"Button":(Btn,btT,btU)}
    for g in("Shirt","Pants"): z=np.load(f"{I}/topo_{g}.npz"); PT[g]=(D[g],z["tri"],z["uv"])
    for Y,t in [(q[0],q[1]) for g_,q in PT.items() if g_!="Shirt"]+[(sh["X"],sh["tri"])]: Fc+=(t+len(V)).tolist(); V+=Y[f].tolist()
    ns=len(sh["tri"]); bv=BVHTree.FromPolygons(V,Fc); b2=BVHTree.FromPolygons(V[:-sh["X"].shape[1]],Fc[:-ns]); rng=np.random.default_rng(0); d=rng.normal(size=(32,3)); d/=np.linalg.norm(d,axis=1,keepdims=True)
    for g,(Y,t,u) in PT.items():
        if g=="Pants": shutil.copy(f"{I}/topo_Pants.npz",O); continue
        n=vn(Y[f:f+1].astype(float),t)[0]; bb=b2 if g=="Shirt" else bv; n=n*(SG[g] if g in SG else 1); ao=np.ones(len(n))
        for i,(p,nn) in enumerate(zip(Y[f],n)):
            c=d@nn; k=c>.08; h=0
            for dd,cc in zip(d[k],c[k]):
                r=bb.ray_cast(Vector(p+nn*.004),Vector(dd),.16)
                if r[0] is not None: h+=cc*(1-r[3]/.16)
            ao[i]=1-h/max(c[k].sum(),1e-6)
        if g=="Shirt":
            e=np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]); e=np.concatenate([e,e[:,::-1]]); dq=np.maximum(np.bincount(e[:,0],minlength=len(ao)),1)
            for _ in range(14): ao=.4*ao+.6*np.bincount(e[:,0],ao[e[:,1]],len(ao))/dq
        kp=KEEP.get(g,slice(None)); np.savez(f"{O}/topo_{g}.npz",tri=t[kp],uv=u[kp].astype(np.float32),ao=ao.astype(np.float32)); print("[post]",g,"点",Y.shape[1],"面",len(t),"AO %.2f"%ao.mean())
print("[post]",clip,"完 %.0fs"%(time.time()-t0))
