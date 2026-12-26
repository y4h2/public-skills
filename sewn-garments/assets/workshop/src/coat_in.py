# 循环做好以后：上衣、裤子跑到外套外面的点沿法线压回去（压的量先往四周扩、再抹平，不留尖）。blender -b --python coat_in.py -- <目录>
import sys,time,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
S=sys.argv[sys.argv.index("--")+1]+"/"; L=dict(np.load(S+"loops.npz")); ct=np.load(S+"topo_Lining.npz")["tri"].tolist(); t0=time.time(); import os; M=.010; DP=.035; GAP=float(os.environ.get('GAP','.018'))      # GAP：外套离裤子留多少。压成骨骼动画还有约 1 cm 误差，留少了会戳出来
# 先把陷进裤子里的外套推出来（小腿后踢顶穿下摆），推的量沿布抹平；里衬、领子、扣子跟着外套同一处走
pt=np.load(S+"topo_Pants.npz")["tri"].tolist(); lt=np.load(S+"topo_Lining.npz")["tri"]; e=np.unique(np.sort(np.concatenate([lt[:,[0,1]],lt[:,[1,2]],lt[:,[2,0]]]),1),axis=0); a,b=e.T; NV=lt.max()+1; dg=np.maximum(np.bincount(np.r_[a,b],minlength=NV),1); bi={g:np.load(S+f"bind_{g}.npz") for g in("Coat","Collar","Button")}
for c in("idle","walk","run"):
    n0=[];mxx=0
    for f in range(len(L[f"{c}_Lining"])):
        tot=np.zeros((NV,3)); P=L[f"{c}_Pants"][f].astype(float); bv=BVHTree.FromPolygons(P.tolist(),pt); q=np.array(pt); fn=np.cross(P[q[:,1]]-P[q[:,0]],P[q[:,2]]-P[q[:,0]]); k=(P[q].mean(1)[:,2]<.8)&(P[q].mean(1)[:,0]>.0) if c=="idle" and f==0 else None
        if k is not None: cc=P[q].mean(1); sp=np.sign((fn[k][:,:2]*(cc[k]-cc[k].mean(0))[:,:2]).sum())
        for it in range(3):
            X=L[f"{c}_Lining"][f]+tot; d=np.zeros((NV,3)); m=0
            for i in np.where(X[:,2]<.95)[0]:
                h=bv.find_nearest(Vector(X[i]),.10)
                if h[0] is None: continue
                nn=np.array(h[1])*sp; r=X[i]-np.array(h[0]); s=r@nn
                if s<GAP and abs(s)>.6*np.linalg.norm(r)-1e-4: d[i]=nn*(GAP-s); m+=s<0
            if it==0: n0.append(m)
            D0=d.copy()
            for _ in range(6):
                av=np.stack([np.bincount(a,d[b,x],NV)+np.bincount(b,d[a,x],NV) for x in range(3)],1)/dg[:,None]; d=.35*d+.65*av; ln=np.linalg.norm(D0,axis=1)>0; d[ln]=.5*d[ln]+.5*D0[ln]
            tot+=d
        mxx=max(mxx,np.linalg.norm(tot,axis=1).max()); L[f"{c}_Lining"][f]+=tot.astype(np.float32)
        for g,z in bi.items(): L[f"{c}_{g}"][f]+=np.einsum("vk,vkx->vx",z["w"],tot[z["i"]]).astype(np.float32)
    print("[in] 外套陷进裤子的点",c,"每帧平均 %.0f 最多 %d 推出最多 %.1f cm"%(np.mean(n0),max(n0),100*mxx),"%.0fs"%(time.time()-t0),flush=True)
for g in("Shirt","Pants"):
    t=np.load(S+f"topo_{g}.npz")["tri"]; nb=np.unique(np.sort(np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]),1),axis=0); a,b=nb.T; dg=np.maximum(np.bincount(np.r_[a,b],minlength=t.max()+1),1)
    for c in("idle","walk","run"):
        X=L[f"{c}_{g}"].astype(float); C=L[f"{c}_Lining"]; bad=[]
        if c=="idle":
            q=X[0]; k=np.ones(len(q),bool) if g=="Shirt" else (q[:,2]<.8)&(q[:,0]>0)
        for f in range(len(X)):
            p=X[f]; fn=np.cross(p[t[:,1]]-p[t[:,0]],p[t[:,2]]-p[t[:,0]]); n=np.stack([sum(np.bincount(t[:,j],fn[:,x],len(p)) for j in range(3)) for x in range(3)],1); n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
            if c=="idle" and f==0: sg=np.sign((n[k][:,:2]*(p[k]-p[k].mean(0))[:,:2]).sum())
            for _ in range(12 if g=="Shirt" else 3): n=n+np.stack([np.bincount(a,n[b,x],len(p))+np.bincount(b,n[a,x],len(p)) for x in range(3)],1)/dg[:,None]*2; n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
            n=n*sg; bv=BVHTree.FromPolygons(C[f].tolist(),ct); pu=np.zeros(len(p)); lo,hi=C[f].min(0)-.02,C[f].max(0)+.02
            for i in np.where(((p>lo)&(p<hi)).all(1))[0]:
                v=Vector(n[i]); h=bv.ray_cast(Vector(p[i]+n[i]*M),-v,(.022 if g=="Shirt" else DP)+M)
                if h[0] is not None and abs(h[1].dot(v))>.4: pu[i]=h[3]      # 压到外套里面 M
            bad.append((pu>M).sum())
            for _ in range(4): s=np.zeros_like(pu); np.maximum.at(s,a,pu[b]); np.maximum.at(s,b,pu[a]); pu=np.maximum(pu,.85*s)
            for _ in range(10 if g=="Shirt" else 5): pu=.4*pu+.6*(np.bincount(a,pu[b],len(pu))+np.bincount(b,pu[a],len(pu)))/dg
            X[f]=p-n*pu[:,None]
        L[f"{c}_{g}"]=X.astype(np.float32); print("[in]",g,c,"戳出的点 每帧平均 %.0f 最多 %d"%(np.mean(bad),max(bad)),"%.0fs"%(time.time()-t0),flush=True)
# 一直被外套盖住的上衣面不画：从 14 个方向看，任何一帧都看不到的才算
t=np.load(S+"topo_Shirt.npz"); q=t["tri"]; NP=L["idle_Shirt"].shape[1]; hit=np.zeros((NP,5)); nf=0
for c in("idle","walk","run"):                                      # 沿布的外法线和它四周 40° 看出去：三成以上的帧看得到外面才算露着（偶尔从缝里漏一下的不算）
    for f in np.linspace(0,len(L[f"{c}_Shirt"])-1,4).astype(int):
        p=L[f"{c}_Shirt"][f].astype(float); fn=np.cross(p[q[:,1]]-p[q[:,0]],p[q[:,2]]-p[q[:,0]]); n=np.stack([sum(np.bincount(q[:,j],fn[:,x],NP) for j in range(3)) for x in range(3)],1); n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
        if nf==0: sg=np.sign((n[:,:2]*(p-p.mean(0))[:,:2]).sum())
        n=n*sg; e1=np.cross(n,[0,0,1.]); e1/=np.maximum(np.linalg.norm(e1,axis=1,keepdims=True),1e-9); e2=np.cross(n,e1); bv=BVHTree.FromPolygons(L[f"{c}_Lining"][f].tolist(),ct); nf+=1
        for d,(a_,b_) in enumerate(((0,0),(.84,0),(-.84,0),(0,.84),(0,-.84))):
            v=n+a_*e1+b_*e2
            for i in range(NP): hit[i,d]+=bv.ray_cast(Vector(p[i]-n[i]*.012),Vector(v[i]).normalized(),.6)[0] is None
see=(hit/nf>=.3).any(1); nb=np.unique(np.sort(np.concatenate([q[:,[0,1]],q[:,[1,2]],q[:,[2,0]]]),1),axis=0); cnt=lambda s:np.bincount(nb[:,0],s[nb[:,1]],NP)+np.bincount(nb[:,1],s[nb[:,0]],NP)
for _ in range(3): see=see&(cnt(see)>=3)                             # 去掉零星点
lb=np.arange(NP)                                                      # 只留露着的大块（领子、胸前），小块是漏的
for _ in range(400):
    l2=lb.copy(); e=nb[see[nb].all(1)]; np.minimum.at(l2,e[:,0],lb[e[:,1]]); np.minimum.at(l2,e[:,1],lb[e[:,0]])
    if (l2==lb).all(): break
    lb=l2
sz=np.bincount(lb[see],minlength=NP); mx=np.bincount(lb[see],abs(L["idle_Shirt"][0][see,0]),NP)/np.maximum(sz,1); see&=(sz[lb]>=.5*sz.max())|((sz[lb]>=60)&(mx[lb]>.40)); print("[in] 露着的上衣点",int(see.sum()),"/",NP)
for _ in range(3): s=see.copy(); np.logical_or.at(s,nb[:,0],see[nb[:,1]]); np.logical_or.at(s,nb[:,1],see[nb[:,0]]); see=s
k=see[q].any(1); np.savez(S+"topo_Shirt.npz",tri=q[k],uv=t["uv"][k],ao=t["ao"],utri=q[~k],uuv=t["uv"][~k]); print("[in] 上衣留下的面 %d / %d"%(k.sum(),len(k)),"%.0fs"%(time.time()-t0)); np.savez(S+"loops.npz",**L)
