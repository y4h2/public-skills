# 里衬、领子、扣子共用外套的骨头和权重：不会各走各的，内外层不互相穿
import numpy as np,sys
S=sys.argv[1]+"/"; z=np.load(S+"ssdr_Coat.npz"); L=np.load(S+"loops.npz"); W=z["W"]; N=int(np.load(S+"bind_Lining.npz")["i"].max())+1; W=W[:N]
for g in("Lining","Collar","Button","Coat"):
    b=np.load(S+f"bind_{g}.npz"); w=np.einsum("vk,vkb->vb",b["w"],W[b["i"]]); 
    if len(b["ea"]): m=(w[b["ea"]]+w[b["eb"]])/2; w[b["ea"]]=m; w[b["eb"]]=m
    t=np.sort(w,1)[:,-4][:,None]; w=np.where(w>=t,w,0); w/=w.sum(1,keepdims=True); X=np.concatenate([L[f"{c}_{g}"] for c in("idle","walk","run")]).astype(np.float32)
    P=X[0].astype(float); np.savez(S+f"ssdr_{g}.npz",W=w,R=z["R"],T=z["T"],P=P,X=X); Y=np.zeros_like(X)
    for k in range(w.shape[1]):
        m=w[:,k]>0
        if m.any(): Y[:,m]+=(w[m,k][None,:,None]*(P[m]@z["R"][k].transpose(0,2,1)+z["T"][k][:,None])).astype(np.float32)
    e=np.linalg.norm(Y-X,axis=-1)*1e3; print("共用骨头",g,"误差 mm 平均 %.1f p99 %.1f"%(e.mean(),np.percentile(e,99)))
