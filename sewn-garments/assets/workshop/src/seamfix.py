# 理顺缝线：加密后的网格上，袖窿、肩缝、侧缝会左右抖几毫米。每条缝按裁片边长做局部二次拟合（每帧同一套系数），周围 5 cm 的布匀着跟过去。
import numpy as np
def fix(X,tri,uv,lay,R=.05):
    SZ=lay["size"]; PN=lay["panels"]; vi=tri.reshape(-1); q=uv.reshape(-1,2)*SZ; nv=X.shape[1]; X0=X[0]
    def edge(pn,k,sd):
        E=np.array(PN[pn]["edges"][k]); p=q-np.array(PN[pn]["off"]); m=((p>E.min(0)-.003)&(p<E.max(0)+.003)).all(1)&(X0[vi,0]*sd>0); a,b=E[:-1],E[1:]; d=b-a; L=np.r_[0,np.cumsum(np.linalg.norm(d,axis=1))]; r={}
        for v,z in zip(vi[m],p[m]):
            t=np.clip(((z-a)*d).sum(1)/(d*d).sum(1),0,1); e=np.linalg.norm(a+t[:,None]*d-z,axis=1); i=e.argmin()
            if e[i]<1.2e-3: r[v]=L[i]+t[i]*(L[i+1]-L[i])
        i=sorted(r,key=r.get); return i,np.array([r[j] for j in i]),L[-1]
    def op(s,sg,per=None):                                          # 局部二次拟合的系数矩阵
        d=s[None]-s[:,None]
        if per: d=(d+per/2)%per-per/2
        A=np.zeros_like(d)
        for j in range(len(s)):
            w=np.exp(-(d[j]/sg)**2/2); M=np.c_[np.ones(len(s)),d[j],d[j]**2]; A[j]=np.linalg.solve(M.T@(w[:,None]*M)+1e-12*np.eye(3),(w[:,None]*M).T)[0]
        return A
    Y={}                                                             # 点 -> 每帧新位置
    get=lambda i:np.stack([Y.get(v,X[:,v]) for v in i],1)
    for sd in(1,-1):
        fa,sf,Lf=edge("F","arm",sd); ba,sb,Lb=edge("B","arm",sd); assert fa[-1]==ba[-1] and fa[0]==ba[0],"袖窿没接上"
        ring=fa+ba[::-1][1:-1]; s=np.r_[sf,Lf+(Lb-sb[::-1][1:-1])]; N=np.einsum("ij,fjk->fik",op(s,.042,Lf+Lb),X[:,ring])
        for j,v in enumerate(ring): Y[v]=N[:,j]
        for pn,k,sg in(("F","sh",.06),("F","side",.06)):
            i,s,_=edge(pn,k,sd); Q=get(i); t=(s-s[0])/(s[-1]-s[0]); N=np.einsum("ij,fjk->fik",op(s,sg),Q); N+=(Q[:,:1]-N[:,:1])*(1-t)[None,:,None]+(Q[:,-1:]-N[:,-1:])*t[None,:,None]      # 两端不动
            for j,v in enumerate(i): Y.setdefault(v,N[:,j])
    iv=np.array(list(Y)); D=np.stack([Y[v] for v in iv],1)-X[:,iv]; dn=np.full(nv,9.)
    for v in iv: dn=np.minimum(dn,np.linalg.norm(X0-X0[v],axis=1))
    e=np.unique(np.sort(np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]]),1),axis=0); fr=dn<R; fr[iv]=False; E3=np.sort(np.concatenate([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]]),1); _,c=np.unique(E3,axis=0,return_counts=True); fr[e[c==1].ravel()]=False
    u=np.where(fr)[0]; pu=np.full(nv,-1); pu[u]=np.arange(len(u)); ps=np.full(nv,-1); ps[iv]=np.arange(len(iv)); H=np.zeros((len(u),len(u)),np.float32); B=np.zeros((len(u),len(iv)),np.float32)
    for a,b in((e[:,0],e[:,1]),(e[:,1],e[:,0])):
        m=pu[a]>=0; a,b=a[m],b[m]; np.add.at(H,(pu[a],pu[a]),1); k=pu[b]>=0; H[pu[a[k]],pu[b[k]]]-=1; k=ps[b]>=0; B[pu[a[k]],ps[b[k]]]+=1
    W=np.linalg.solve(H,B); X=X.copy(); X[:,u]+=np.einsum("ij,fjk->fik",W,D); X[:,iv]+=D; n=1e3*np.linalg.norm(D,axis=2); print("[seamfix] 缝上的点 %d 跟着动的 %d，挪动 mm 中位 %.1f p99 %.1f 最大 %.1f"%(len(iv),len(u),np.median(n),np.percentile(n,99),n.max())); return X
