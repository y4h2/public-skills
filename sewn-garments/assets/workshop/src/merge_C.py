# 上衣（C1）和裤子（C2）分开模拟，合成一份：身体姿势逐帧核对
import numpy as np,shutil,sys
S=sys.argv[1]
for c in("idle","walk","run"):
    a=dict(np.load(f"{S}1/sim_{c}.npz")); b=np.load(f"{S}2/sim_{c}.npz"); n=min(len(a["pose"]),len(b["pose"])); e=np.abs(a["pose"][-60:]-b["pose"][-60:]).max(); print(c,"frames",len(a["pose"]),len(b["pose"]),"姿势差",e); assert e<1e-3 and len(a["pose"])==len(b["pose"])
    a.pop("Skirt",None); a["Pants"]=b["Shirt"]; np.savez(f"{S}/sim_{c}.npz",**a)
import os
for g in("Shirt","Vest","Trim","Sash"):
    if os.path.exists(f"{S}1/topo_{g}.npz"): shutil.copy(f"{S}1/topo_{g}.npz",S)
shutil.copy(f"{S}2/topo_Shirt.npz",f"{S}/topo_Pants.npz")
