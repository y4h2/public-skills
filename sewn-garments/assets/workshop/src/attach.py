# 模拟之后、绑骨之前的两道收尾（胯部坐标里逐帧做）：
#  belt()  腰带下面 5 cm 的布跟着腰带走，任何一帧都压在腰带里面，不会鼓出来盖住腰带边
#  tie()   领带、扣子每一段跟着底下那一小块衬衫走，并且始终在衬衫外面（Blender 的 Surface Deform 遇到凹多边形会绑定失败）
import numpy as np, os
ss=lambda t:(lambda t:t*t*(3-2*t))(np.clip(t,0,1))
def belt(XX, idle, c, D=.05):
    wb="Band" in XX or os.environ.get("WB")=="1"; s=XX.get("Band",XX["Sash"])[0]; zb,zt=s[:,2].min(),s[:,2].max(); th=np.arctan2(s[:,1]-c[1],s[:,0]-c[0]); r=np.hypot(s[:,0]-c[0],s[:,1]-c[1]); N=144; b=((th/(2*np.pi)*N).round().astype(int))%N
    low=s[:,2]<zb+.35*(zt-zb); R=np.array([r[low&((b==k)|(b==(k+1)%N)|(b==(k-1)%N))].max() for k in range(N)]); R=sum(np.roll(R,j) for j in range(-2,3))/5
    def lim(x,y): t=(np.arctan2(y,x)/(2*np.pi)*N)%N; i=t.astype(int); f=t-i; return R[i%N]*(1-f)+R[(i+1)%N]*f
    hi=s[:,2]>zt-.35*(zt-zb); Rt=np.array([r[hi&((b==k)|(b==(k+1)%N)|(b==(k-1)%N))].max() for k in range(N)]); Rt=sum(np.roll(Rt,j) for j in range(-2,3))/5; tp=np.minimum(Rt-R,0)
    def taper(x,y): t=(np.arctan2(y,x)/(2*np.pi)*N)%N; i=t.astype(int); f=t-i; return tp[i%N]*(1-f)+tp[(i+1)%N]*f      # 带子上沿比下沿细多少
    for g in("Skirt","Pants"):
        if g not in XX: continue
        X=XX[g]; m=idle[g].mean(0); u=zb-m[:,2]; w=1-ss(u/D)
        def clamp(P,u):                                    # 贴带子下沿时在带子里 5 mm，往下按坡度放开
            x,y=P[...,0]-c[0],P[...,1]-c[1]; rr=np.hypot(x,y); L=lim(x,y)-(.0015 if wb else .005)+np.maximum(0,zb-P[...,2])*1.3
            if wb: v_=np.clip((P[...,2]-zb)/(zt-zb),0,1.3); L=L+taper(x,y)*v_-.0100*ss(v_/.35)     # 带子里的布跟着带子一起变细
            k=np.where((u<(.10 if wb else .07))&(rr>L),L/np.maximum(rr,1e-6),1)
            if wb: k=1+(k-1)*(1-ss((u-.02)/.08))      # 越往下管得越松，不留台阶
            if wb: lo=lim(x,y)-.0025; k=np.where((u>-.004)&(u<.045)&(rr<lo),1+(lo/np.maximum(rr,1e-6)-1)*(1-ss((u-.01)/.035)),k)      # 带子下沿不许比布翘出来
            Q=P.copy(); Q[...,0]=c[0]+x*k; Q[...,1]=c[1]+y*k; return Q
        ref=clamp(m,u); Y=X*(1-w)[None,:,None]+ref[None]*w[None,:,None]
        cap=zb-.35*u; k=(u>0)&(u<(.14 if wb else .08)); fz=1-ss((u[k]-.04)/.10) if wb else 1.; Y[:,k,2]+=(np.minimum(Y[:,k,2],cap[k])-Y[:,k,2])*fz; XX[g]=clamp(Y,u[None]).astype(np.float32)
        print("腰带压布",g,"改动 mm 平均 %.1f 最大 %.1f"%(1e3*np.linalg.norm(XX[g]-X,axis=-1)[:,u<D].mean(),1e3*np.linalg.norm(XX[g]-X,axis=-1).max()))
def gather(XX, idle, c, G, topo=None):
    """收腰的碎褶：裁片的腰比身体大，被皮带（褶少而深，前面少）或松紧（一圈细褶）收进去。褶从带子下沿长出来，往下 5–11 cm 散开。"""
    rng=np.random.default_rng(7); n=G["n"]; ed=np.cumsum(rng.uniform(.6,1.4,n)); ed=np.concatenate([[0],ed/ed[-1]]); ln=rng.uniform(.6,1.25,n)*G["len"]; am=rng.uniform(.55,1.2,n)*G["amp"]; zb=XX["Sash"][0][:,2].min()
    m=idle["Pants"].mean(0); th=(np.arctan2(m[:,1]-c[1],m[:,0]-c[0])/(2*np.pi))%1; k=np.clip(np.searchsorted(ed,th,"right")-1,0,n-1); t=(th-ed[k])/(ed[k+1]-ed[k]); u=zb-m[:,2]
    f=.45-1.45*np.abs(np.cos(np.pi*t))**5; front=1-(1-G["front"])*np.exp(-((th-.75)/.07)**2)          # 褶谷窄、褶峰圆
    d=am[k]*f*front*ss((u+.004)/.012)*(1-ss((u-.012)/ln[k])); a=2*np.pi*th; XX["Pants"][...,0]+=(np.cos(a)*d).astype(np.float32); XX["Pants"][...,1]+=(np.sin(a)*d).astype(np.float32)
    if topo:                                                # 褶谷压暗
        T=dict(np.load(topo)); T.setdefault("ao0",T["ao"]); sh=am[k]/G["amp"]*front*ss((u+.004)/.012)*(1-ss((u-.012)/ln[k])); T["ao"]=(T["ao0"]*(1-.75*np.clip(sh*np.abs(np.cos(np.pi*t))**4,0,1))).astype(np.float32); np.savez(topo,**T)
    if "Shirt" in XX:                                      # 塞在裤腰里的上衣往里收 1.6 cm，不从褶谷里戳出来
        X=XX["Shirt"]; zt=XX["Sash"][0][:,2].max(); q=ss((zt-.010-X[...,2])/.015)*.016; r=np.hypot(X[...,0]-c[0],X[...,1]-c[1]); X[...,0]-=(X[...,0]-c[0])/r*q; X[...,1]-=(X[...,1]-c[1])/r*q
    if G.get("sash"):
        s=XX["Sash"]; q=np.arctan2(s[0][:,1]-c[1],s[0][:,0]-c[0]); w=G["sash"]*np.abs(np.sin(q*n*.5))**.7-G["sash"]*.5; s[...,0]+=(np.cos(q)*w).astype(np.float32); s[...,1]+=(np.sin(q)*w).astype(np.float32)
    r=np.hypot(*(m[:,:2]-c[:2]).T); b=np.linspace(0,1,2400,endpoint=False); kb=np.clip(np.searchsorted(ed,b,"right")-1,0,n-1); tb=(b-ed[kb])/(ed[kb+1]-ed[kb]); R=np.median(r[np.abs(u-.02)<.01]); fb=(1-(1-G["front"])*np.exp(-((b-.75)/.07)**2)); rr=R+am[kb]*(.45-1.45*np.abs(np.cos(np.pi*tb))**5)*fb; x,y=rr*np.cos(2*np.pi*b),rr*np.sin(2*np.pi*b); L=np.hypot(np.diff(x,append=x[0]),np.diff(y,append=y[0])).sum()
    print("收腰碎褶 %d 道，裁片腰比腰带多 %.1f cm"%(n,100*(L-2*np.pi*R)))
def tie(XX, path):
    if "Trim" not in XX or not os.path.exists(path): return
    d=np.load(path); T,H=d["trim"],d["shirt"]; F=len(XX["Shirt"]); A=XX["Shirt"][:,:len(H)]; zs=np.unique(np.round(T[:,2],4)); out=np.zeros((F,len(T),3),np.float32); rows=[np.where(np.abs(T[:,2]-z)<1e-3)[0] for z in zs]; n=int(d["tie_n"]); fr=[]
    ncl=lambda z:H[np.argmin(np.hypot(H[:,0],H[:,2]-z)+(H[:,1]>-.02)*9)]
    done=np.zeros(len(T),bool); groups=[]
    for i in range(0,n,10): groups.append(np.arange(i,min(i+10,n)))
    for i in range(n,len(T),48): groups.append(np.arange(i,min(i+48,len(T))))
    push=np.zeros((F,len(groups))); pos=[]
    for gi,g in enumerate(groups):
        z=T[g,2].mean(); q=ncl(z); w=np.exp(-((H-q)**2).sum(1)/(2*.028**2))*(H[:,1]<q[1]+.05); k=w>.02; w=w[k]/w[k].sum(); P=H[k]; p0=(w[:,None]*P).sum(0); Q=A[:,k]; q0=np.einsum("v,fvi->fi",w,Q)
        C=np.einsum("v,fvi,vj->fij",w,Q-q0[:,None],P-p0); U,_,V=np.linalg.svd(C); s=np.ones((F,3)); s[:,2]=np.sign(np.linalg.det(U@V)); Ro=np.einsum("fij,fj,fjk->fik",U,s,V)
        L=np.einsum("fji,fvj->fvi",Ro,A-q0[:,None])+p0; x=T[g]; hw=np.abs(x[:,0]).max(); near=(np.abs(L[...,0])<hw+.006)&(np.abs(L[...,2]-z)<.012)&(L[...,1]<q[1]+.04)
        mn=np.where(near,L[...,1],9).min(1); push[:,gi]=np.where(mn<5,np.maximum(0,x[:,1].max()-(mn-.0025)),0) if g[0]<n else 0; pos.append((Ro,q0,p0))
    nt=n//10; p=push[:,:nt]; p=np.maximum(p,np.maximum(np.roll(p,1,1),np.roll(p,-1,1))) if nt>2 else p; pp=np.pad(p,((0,0),(2,2)),"edge"); p=np.maximum(p*.0+sum(pp[:,j:j+nt] for j in range(5))/5,push[:,:nt]); push[:,:nt]=p
    for gi,g in enumerate(groups):
        Ro,q0,p0=pos[gi]; x=np.repeat(T[g][None],F,0)-p0; x[...,1]-=push[:,gi,None]; out[:,g]=np.einsum("fij,fvj->fvi",Ro,x)+q0[:,None]
    print("领带 跟衣服：外推 mm 平均 %.1f 最大 %.1f"%(push.mean()*1e3,push.max()*1e3)); XX["Trim"]=out
