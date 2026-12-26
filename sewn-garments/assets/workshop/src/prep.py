# 取循环：每段动作截一圈，和前一圈交叉淡化让首尾接上；布料换到胯部坐标
import numpy as np
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import attach
S=sys.argv[1]+"/"
GN=[g for g in ("Shirt","Skirt","Sash","Belt","Band","Pants","Vest","Trim","Coat","Lining","Collar","Button") if g in np.load(S+"sim_run.npz")]; KEY="Coat" if "Coat" in GN else "Skirt" if "Skirt" in GN else "Pants"
def cubic(A,t):
    i=int(np.floor(t)); f=t-i; g=lambda k:A[min(max(k,0),len(A)-1)]
    a,b,c,d=g(i-1),g(i),g(i+1),g(i+2)
    return b+.5*f*(c-a+f*(2*a-5*b+4*c-d+f*(3*(b-c)+d-a)))
out={}
for clip,step,kc in(("idle",3,1),("walk",1,2),("run",1,2)):
    d=np.load(S+f"sim_{clip}.npz"); T=float(d["period"]); bones=list(d["bones"]); h=[b.split(":")[-1] for b in bones].index("Hips")
    rest=d["rest"].copy(); rest[:,:3,3]-=d["arm"][-1][:3,3]; hr=rest[h]; n=int(round(kc*T/step)); L=kc*T; Fl=len(d["pose"])
    M=np.einsum("ij,fjk->fik",hr,np.linalg.inv(d["pose"][:,h]))
    XX={g:np.einsum("fij,fvj->fvi",M[:,:3,:3],d[g])+M[:,None,:3,3] for g in GN}
    if clip=='idle': IDLE={g:XX[g].copy() for g in XX}
    if 'Sash' in XX: attach.belt(XX,IDLE,hr[:3,3])
    if 'Pants' in XX and os.path.exists(S+'gather.json'): import json; attach.gather(XX,IDLE,hr[:3,3],json.load(open(S+'gather.json')),S+'topo_Pants.npz')
    attach.tie(XX,S+'trim_rest.npz')
    best=min(np.arange(Fl-1,max(L+30,Fl-1-8*T) if clip!="idle" else Fl-2,-1),key=lambda e:((cubic(XX[KEY][:,::6],e)-cubic(XX[KEY][:,::6],e-L))**2).sum(-1).mean())
    t0=best-L
    for g in GN:
        X=XX[g]; o=[]
        for k in range(n):
            u=k/n; t=t0+u*L; w=np.clip((u-.6)/.4,0,1); w=w*w*(3-2*w); o.append((1-w)*cubic(X,t)+(w*cubic(X,t-L) if w>0 else 0))
        out[f"{clip}_{g}"]=np.array(o,np.float32)
        c=np.sqrt(((cubic(X,best)-cubic(X,t0))**2).sum(-1)); print(clip,g,"n",n,"end",best,"接缝差 mm mean %.1f max %.1f"%(c.mean()*1e3,c.max()*1e3),"范围",np.round(out[f"{clip}_{g}"].min((0,1)),2),np.round(out[f"{clip}_{g}"].max((0,1)),2))
    P=np.einsum("fij,fbjk->fbik",np.linalg.inv(d["arm"]),d["pose"]); o=[]
    for k in range(n):
        A=cubic(P,t0+k/n*L).copy(); U,_,Vt=np.linalg.svd(A[:,:3,:3]); A[:,:3,:3]=U@Vt; o.append(A)
    out[clip+"_pose"]=np.array(o); out[clip+"_T"]=L/24; d=dict(d); d["rest"]=rest
    out["bones"]=d["bones"]; out["parents"]=d["parents"]; out["rest"]=d["rest"]
np.savez(S+"loops.npz",**out)
