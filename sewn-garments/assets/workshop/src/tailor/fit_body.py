# 把 X Bot 的身材改成原画人台的比例（腰 18→25.5 cm，臀 41→36 cm）。只改躯干和大腿根的顶点，骨架、动作、手臂不动。fit_body.py xbot.glb 输出.glb
import sys,json,struct,numpy as np
b=bytearray(open(sys.argv[1],"rb").read()); n=struct.unpack("<I",b[12:16])[0]; J=json.loads(b[20:20+n]); o0=28+n
CT={5126:"<f4",5123:"<u2",5121:"<u1"}; NC={"VEC3":3,"VEC4":4}
def view(i):
    a=J["accessors"][i]; v=J["bufferViews"][a["bufferView"]]; assert "byteStride" not in v or v["byteStride"]==NC[a["type"]]*np.dtype(CT[a["componentType"]]).itemsize
    return np.frombuffer(b,CT[a["componentType"]],a["count"]*NC[a["type"]],o0+v.get("byteOffset",0)+a.get("byteOffset",0)).reshape(-1,NC[a["type"]])
nm=[J["nodes"][i]["name"].split(":")[-1] for i in J["skins"][0]["joints"]]; pr=[p for m in J["meshes"] for p in m["primitives"]]; done=set(); L=[]
for p in pr:
    a=p["attributes"]
    if a["POSITION"] in done: continue
    done.add(a["POSITION"]); P=view(a["POSITION"]); d=np.array(nm)[view(a["JOINTS_0"])[np.arange(len(P)),view(a["WEIGHTS_0"]).argmax(1)]]
    L.append((a["POSITION"],P,~np.array([any(k in x for k in("Arm","Hand","Shoulder")) for x in d])))
Q=np.concatenate([P[t] for _,P,t in L]); hs=np.arange(.60,1.42,.02); half=lambda c:np.array([np.ptp(Q[abs(Q[:,1]-h)<.014][:,c])/2 for h in hs]); wx,wz=half(0),half(2)
sm=lambda a,k=2:np.convolve(np.pad(a,k,"edge"),np.ones(2*k+1)/(2*k+1),"valid")
hx=[.60,.72,.86,.97,1.06,1.14,1.20,1.30,1.42]; tx=np.interp(hs,hx,[0,0,.166,.172,.150,.1275,.1280,.139,0]); tz=np.interp(hs,hx,[0,0,0,.127,.112,.095,.098,.112,0])
k=lambda w,t:sm(np.where(t>0,t/np.maximum(w,1e-3),1.)); kx=k(wx,tx); kz=k(wz,tz); kz=np.where(hs>1.08,np.maximum(1,kz),kz); kx[hs<.74]=1; kx=np.where(hs>1.34,1,kx); kz=np.where((hs>1.34)|(hs<.88),1,kz); kx,kz=sm(kx,1),sm(kz,1)
for i,P,t in L:
    y=P[:,1]; c=np.interp(y,hs,[np.median(Q[abs(Q[:,1]-h)<.014][:,2]) if 0 else (Q[abs(Q[:,1]-h)<.014][:,2].max()+Q[abs(Q[:,1]-h)<.014][:,2].min())/2 for h in hs])
    X=P.copy(); X[t,0]=P[t,0]*np.interp(y[t],hs,kx,1,1); X[t,2]=c[t]+(P[t,2]-c[t])*np.interp(y[t],hs,kz,1,1); P[:]=X; J["accessors"][i]["min"]=X.min(0).tolist(); J["accessors"][i]["max"]=X.max(0).tolist()
Q=np.concatenate([P[t] for _,P,t in L])
for h in(.86,.97,1.06,1.14,1.2,1.3): q=Q[abs(Q[:,1]-h)<.014]; print("高 %.2f 宽 %.3f 厚 %.3f"%(h,np.ptp(q[:,0]),np.ptp(q[:,2])))
js=json.dumps(J,separators=(",",":")).encode(); js+=b" "*(-len(js)%4); bin_=bytes(b[o0-8:]); open(sys.argv[2],"wb").write(struct.pack("<III",0x46546C67,2,20+len(js)+len(bin_))+struct.pack("<II",len(js),0x4E4F534A)+js+bin_)
