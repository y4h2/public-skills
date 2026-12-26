import numpy as np, sys, time
S=sys.argv[3]+"/"
g=sys.argv[1]; B=max(4,int(sys.argv[2])); d=np.load(S+"loops.npz"); t0=time.time()
clips=("idle","walk","run"); X=np.concatenate([d[f"{c}_{g}"] for c in clips]).astype(np.float64)
P=X[0].copy(); F,V,_=X.shape; rng=np.random.default_rng(0)
feat=np.concatenate([(X-X.mean(1,keepdims=True)).transpose(1,0,2).reshape(V,-1)/np.sqrt(F),P*1.0],1)
c=[feat[0]];dd=((feat-c[0])**2).sum(1)
for _ in range(B-1): i=dd.argmax(); c.append(feat[i]); dd=np.minimum(dd,((feat-c[-1])**2).sum(1))
c=np.array(c)
for _ in range(25):
    D=(feat**2).sum(1)[:,None]-2*feat@c.T+(c**2).sum(1)[None]; l=D.argmin(1)
    for b in range(B):
        if(l==b).any(): c[b]=feat[l==b].mean(0)
W=np.zeros((V,B)); W[np.arange(V),l]=1
def fit(w2,Q):   # 加权刚体拟合，Q:(F,V,3)
    s=w2.sum(); 
    if s<1e-9: return None
    pc=(w2[:,None]*P).sum(0)/s; qc=(w2[None,:,None]*Q).sum(1)/s
    H=np.einsum("v,vi,fvj->fij",w2,P-pc,Q-qc[:,None],optimize=True)
    U,_,Vt=np.linalg.svd(H); D=np.ones((F,3)); D[:,2]=np.sign(np.linalg.det(Vt.transpose(0,2,1)@U.transpose(0,2,1)))
    R=Vt.transpose(0,2,1)*D[:,None,:]@U.transpose(0,2,1); return R,qc-np.einsum("fij,j->fi",R,pc)
R=np.zeros((B,F,3,3));T=np.zeros((B,F,3))
for b in range(B):
    r=fit(W[:,b]+1e-7,X); R[b],T[b]=r
def pos(b): return P@R[b].transpose(0,2,1)+T[b][:,None]
Y=np.array([pos(b) for b in range(B)])     # B,F,V,3
def simplex(Z):
    n=Z.shape[1]; u=-np.sort(-Z,1); cs=np.cumsum(u,1)-1; k=(u-cs/np.arange(1,n+1)>0).sum(1); th=cs[np.arange(len(Z)),k-1]/k; return np.maximum(Z-th[:,None],0)
def weights():
    err=((Y-X[None])**2).sum((1,3)).T; cand=np.argsort(err,1)[:,:10]
    # 上一轮的骨头也保留
    prev=np.argsort(-W,1)[:,:4]; cand=np.concatenate([cand,prev],1)
    def solve(cd,it):
        A=np.stack([Y[cd[:,k],:,np.arange(V)] for k in range(cd.shape[1])],1).reshape(V,cd.shape[1],-1)-X.transpose(1,0,2).reshape(V,1,-1)
        G=A@A.transpose(0,2,1); lip=np.trace(G,axis1=1,axis2=2)[:,None]+1e-12
        w=np.full(cd.shape,1/cd.shape[1]); z=w; t=1
        for _ in range(it):
            n=simplex(z-(G@z[:,:,None])[:,:,0]/lip); t2=(1+np.sqrt(1+4*t*t))/2; z=n+(t-1)/t2*(n-w); w,t=n,t2
        return w
    w=solve(cand,60); full=np.zeros((V,B)); np.add.at(full,(np.arange(V)[:,None],cand),w)
    top=np.argsort(-full,1)[:,:4]; w=solve(top,60); full[:]=0; full[np.arange(V)[:,None],top]=w; return full
def err():
    r=np.einsum("bfvi,vb->fvi",Y,W,optimize=True); e=np.sqrt(((r-X)**2).sum(-1)); return r,e
for it in range(6):
    W=weights(); rec,_=err()
    for b in range(B):
        w=W[:,b]
        if w.sum()<1e-6: continue
        idx=w>0
        q=X[:,idx]-rec[:,idx]+w[idx][None,:,None]*Y[b][:,idx]     # 目标 = w*(RP+T)
        Pf=P; P=Pf[idx]; r=fit(w[idx]**2,q/w[idx][None,:,None]); P=Pf
        R[b],T[b]=r; y=pos(b); rec+=w[None,:,None]*(y-Y[b]); Y[b]=y
W=weights(); rec,e=err()
n0=0; o=[]
for c in clips:
    n=len(d[f"{c}_{g}"]); x=e[n0:n0+n]; o.append("%s 平均%.1f p99 %.1f 最大%.1f"%(c,x.mean()*1e3,np.percentile(x,99)*1e3,x.max()*1e3)); n0+=n
rg=np.sqrt(((X-P)**2).sum(-1)).mean()*1e3
print(f"{g} {B}根 (mm) | "+" | ".join(o)+f" | 不动时平均{rg:.1f} | {time.time()-t0:.0f}s",flush=True)
np.savez(S+f"ssdr_{g}.npz",W=W,R=R,T=T,P=P,rec=rec.astype(np.float32),X=X.astype(np.float32))
