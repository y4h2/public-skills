# 垫肩：把碰撞壳的肩头垫高（跟着胸口转，不跟手臂）。 pad.py <原壳目录> <新壳目录> 垫高(米) [平肩终点x]
import sys,struct,numpy as np
I,O,h=sys.argv[1],sys.argv[2],float(sys.argv[3]); xe=float(sys.argv[4]) if len(sys.argv)>4 else .240
ss=lambda t:(lambda t:t*t*(3-2*t))(np.clip(t,0,1))
R=np.load(I+"/col_idle.npz")["X"][0].astype(float); ax=abs(R[:,0]); y=R[:,1]
w=ss((ax-.105)/(xe-.02-.105))*(1-ss((ax-xe-.004)/.055))*np.exp(-((y+.028)/.085)**4)*ss((R[:,2]-(1.60-.62*np.maximum(ax-.10,0)-.10))/.05); ch=(ax<.16)&(R[:,2]>1.22)&(R[:,2]<1.50)
for c in("idle","walk","run"):
    z=np.load(f"{I}/col_{c}.npz"); X=z["X"].astype(float); P=R[ch]-R[ch].mean(0)
    for f in range(len(X)):
        Q=X[f][ch]; U,_,V=np.linalg.svd((Q-Q.mean(0)).T@P); M=U@np.diag([1,1,np.sign(np.linalg.det(U@V))])@V
        X[f]+=(h*w)[:,None]*(np.stack([.18*np.sign(R[:,0]),0*ax,1+0*ax],1)@M.T)
    X=X.astype("<f4"); np.savez(f"{O}/col_{c}.npz",X=X,tri=z["tri"]); open(f"{O}/col_{c}.pc2","wb").write(b"POINTCACHE2\0"+struct.pack("<iiffi",1,X.shape[1],0.,1.,len(X))+X.tobytes())
print("[pad] 垫高的点",int((w>.05).sum()),"最高 mm %.0f"%(1e3*(h*w).max()))
