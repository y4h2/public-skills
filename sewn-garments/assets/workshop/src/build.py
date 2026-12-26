# X Bot + 布料骨头 -> 一个 GLB（直接拼 glTF，不经 Blender 导出）
import os,json,struct,numpy as np,base64,sys
S=sys.argv[2]+"/"; CFG=json.load(open(sys.argv[3]))
import os as _os; b=open(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),CFG.get("base",_os.environ.get("XBOT","people/f_show.glb"))),"rb").read()
n=struct.unpack("<I",b[12:16])[0]; J=json.loads(b[20:20+n]); raw=b[28+n:]
CT={5126:"<f4",5123:"<u2",5125:"<u4",5121:"<u1"}; NC={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4,"MAT4":16}
oldA,oldV=J["accessors"],J["bufferViews"]
def rd(i):
    a=oldA[i];v=oldV[a["bufferView"]];return np.frombuffer(raw,CT[a["componentType"]],a["count"]*NC[a["type"]],v.get("byteOffset",0)+a.get("byteOffset",0)).reshape(a["count"],-1)
blob=bytearray(); A=[];VW=[]
def add(x,t,target=None,mm=False,norm=False):
    x=np.ascontiguousarray(x); ct={"float32":5126,"uint16":5123,"uint32":5125,"uint8":5121}[x.dtype.name]
    while len(blob)%4: blob.append(0)
    v={"buffer":0,"byteOffset":len(blob),"byteLength":x.nbytes}; 
    if target: v["target"]=target
    VW.append(v); blob.extend(x.tobytes()); a={"bufferView":len(VW)-1,"componentType":ct,"count":len(x),"type":t}
    if norm: a["normalized"]=True
    if mm: y=x.reshape(len(x),-1); a["min"]=y.min(0).tolist(); a["max"]=y.max(0).tolist()
    A.append(a); return len(A)-1
sk=J["skins"][0]; IBM=rd(sk["inverseBindMatrices"]).reshape(-1,4,4).transpose(0,2,1).astype(float)
JN=[J["nodes"][i]["name"].split(":")[-1] for i in sk["joints"]]
def hidden(P,jo,we,arm_off=False):      # 被衣服整个盖住的身体不画（静止姿势，y 朝上，米）
    dj=np.array(JN)[jo[np.arange(len(jo)),we.argmax(1)]]; y=P[:,1]; h=CFG.get("hide",{}); k=np.zeros(len(P),bool)
    leg=np.char.find(dj.astype(str),"Leg")>=0; tor=np.isin(dj,["Spine","Spine1","Spine2","Hips"])
    if "torso" in h: k|=tor&(y>h["torso"][0])&(y<h["torso"][1])
    if "shoulder" in h: k|=np.isin(dj,["Spine2","Spine1","LeftShoulder","RightShoulder"])&(abs(P[:,0])>h["shoulder"][0])&(y>1.3)&(y<h["shoulder"][1])
    if "leg" in h: k|=(leg|tor)&(y>h["leg"][0])&(y<h["leg"][1])
    if "arm" in h and not arm_off: k|=(np.char.find(dj.astype(str),"Arm")>=0)&(abs(P[:,0])<h["arm"])
    if "arm0" in h and not arm_off: k|=(np.char.find(dj.astype(str),"Arm")>=0)&(abs(P[:,0])<h["arm0"])      # 长袖
    return k
m0={id(p):(rd(p["attributes"]["POSITION"]),rd(p["attributes"]["JOINTS_0"]),rd(p["attributes"]["WEIGHTS_0"])) for m in J["meshes"] for p in m["primitives"]}
UNDER=[]
for m in J["meshes"]:
    for p in m["primitives"]:
        for k,i in list(p["attributes"].items()): p["attributes"][k]=add(rd(i),oldA[i]["type"],34962,k=="POSITION",oldA[i].get("normalized",False))
        ix=rd(p["indices"]).reshape(-1,3); q=m0[id(p)]; kill=hidden(*q); keep=~kill[ix].all(1); print(m["name"],"身体面",len(ix),"->",int(keep.sum())); p["indices"]=add(ix[keep].reshape(-1,1),"SCALAR",34963)
        if CFG.get("under"):
            ex=(~hidden(*q,arm_off=True))[ix].any(1)&~keep
            if ex.any(): UNDER.append((m,dict(p,indices=add(ix[ex].reshape(-1,1),"SCALAR",34963))))
sk["inverseBindMatrices"]=add(IBM.transpose(0,2,1).astype(np.float32).reshape(-1,16),"MAT4")
d=np.load(S+"loops.npz"); C=np.array([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1.]]); Ci=np.linalg.inv(C)
names=list(d["bones"]); N=J["nodes"]; idx={x["name"]:i for i,x in enumerate(N)}; par={c:i for i,x in enumerate(N) for c in x.get("children",[])}
jn=sk["joints"]; restW={jn[k]:np.linalg.inv(IBM[k]) for k in range(len(jn))}
rest=d["rest"].copy(); rest[:,:3,:3]/=np.linalg.norm(rest[:,:3,:3],axis=1,keepdims=True)
Ri=np.linalg.inv(rest); armW=np.diag([.01,.01,.01,1])
def quat(M):
    m=M; q=np.empty(m.shape[:-2]+(4,)); K=np.zeros(m.shape[:-2]+(4,4)); a=lambda i,j:m[...,i,j]
    K[...,0,0]=a(0,0)-a(1,1)-a(2,2);K[...,1,1]=a(1,1)-a(0,0)-a(2,2);K[...,2,2]=a(2,2)-a(0,0)-a(1,1);K[...,3,3]=a(0,0)+a(1,1)+a(2,2)
    for i,j,v in((0,1,a(1,0)+a(0,1)),(0,2,a(2,0)+a(0,2)),(1,2,a(2,1)+a(1,2)),(0,3,a(2,1)-a(1,2)),(1,3,a(0,2)-a(2,0)),(2,3,a(1,0)-a(0,1))): K[...,i,j]=K[...,j,i]=v
    q=np.linalg.eigh(K)[1][...,-1]
    for f in range(1,len(q)):
        s=np.sign((q[f]*q[f-1]).sum(-1,keepdims=True)); s[s==0]=1; q[f]*=s
    return q
clips=("idle","walk","run"); J["animations"]=[]; an={}
for c in clips:
    P=d[c+"_pose"].copy(); P[...,:3,3]*=.01; n=len(P); tm=add((np.arange(n+1)/n*float(d[c+"_T"])).astype(np.float32),"SCALAR",None,True)
    an[c]={"name":c,"samplers":[],"channels":[],"tm":tm,"n":n}
    D=np.einsum("ij,fbjk,bkl,lm->fbim",C,P,Ri,Ci,optimize=True); W={idx[nm]:D[:,k]@restW[idx[nm]] for k,nm in enumerate(names)}
    for i,w in W.items():
        p=W[par[i]] if par[i] in W else armW[None]; L=np.linalg.inv(p)@w; sc=np.linalg.norm(L[:,:3,:3],axis=1).mean(-1); q=quat(L[:,:3,:3]/sc[:,None,None])
        chans=[("rotation",q)]+([("translation",L[:,:3,3])] if N[i]["name"].endswith("Hips") else [])
        an[c].setdefault("ch",[]).extend((i,k,v) for k,v in chans)
    an[c]["W"]=W
    if c=="idle":
        for i,k,v in an[c]["ch"]: N[i][k]=[float(x) for x in v[0]]
hips=idx["mixamorig:Hips"]; Hi=np.linalg.inv(restW[hips])
# 布的骨头挂在哪根身体骨头下面：三段动作里相对它动得最少的那根。袖子挂到上臂/前臂，切动作过渡时才跟着胳膊走（全挂胯上会露胳膊）
CAND=[hips]+[i for n_,i in idx.items() if n_ in names and n_.split(":")[-1] in("Spine","Spine1","Spine2","LeftArm","LeftForeArm","RightArm","RightForeArm") and i in restW]
JW={i:np.concatenate([an[c]["W"][i] for c in clips]) for i in CAND}
def host(G,m):                                       # G 布骨头每帧的世界矩阵，m 局部点（中心旁边几个点）
    best=None
    for i in CAND:
        q=np.einsum("fij,jk->fik",np.linalg.inv(JW[i])@G,m)[:,:3]*.01; e=np.sqrt(((q-q.mean(0))**2).sum(1).mean())*(1 if i==hips else 1.25)
        if best is None or e<best[0]: best=(e,i)
    return best[1]
PTS=np.array([[0,0,0,1],[.05,0,0,1],[0,.05,0,1],[0,0,.05,1.]]).T; HOST={}
if "base" not in CFG or CFG.get("xbot"):
    J["materials"][0]["pbrMetallicRoughness"]={"baseColorFactor":[.30,.17,.10,1],"metallicFactor":0,"roughnessFactor":.6}
    J["materials"][1]["pbrMetallicRoughness"]={"baseColorFactor":[.66,.45,.31,1],"metallicFactor":0,"roughnessFactor":.62}
    J["images"]=[];J["textures"]=[]
else:                                               # 换了角色：它自己的贴图照搬
    for im in J["images"]:
        v=oldV[im["bufferView"]]; o=v.get("byteOffset",0); x=raw[o:o+v["byteLength"]]
        while len(blob)%4: blob.append(0)
        VW.append({"buffer":0,"byteOffset":len(blob),"byteLength":len(x)}); blob.extend(x); im["bufferView"]=len(VW)-1
    for t in J["textures"]: t["sampler"]=0
J["samplers"]=[{"magFilter":9729,"minFilter":9987,"wrapS":10497,"wrapT":10497}];J.setdefault("extensionsUsed",[])
def tex(f):
    x=open(S+f,"rb").read()
    while len(blob)%4: blob.append(0)
    VW.append({"buffer":0,"byteOffset":len(blob),"byteLength":len(x)}); blob.extend(x); J["images"].append({"bufferView":len(VW)-1,"mimeType":"image/jpeg"}); J["textures"].append({"source":len(J["images"])-1,"sampler":0}); return {"index":len(J["textures"])-1}
MAT={}
for g,c in CFG["parts"].items():
    m={"name":g,"doubleSided":not c.get("single"),"pbrMetallicRoughness":{"metallicFactor":c.get("metal",0),"roughnessFactor":c.get("rough",.8)}}; p=m["pbrMetallicRoughness"]; k=c.get("tex")
    if k:
        p["baseColorTexture"]=tex(k+"_col.jpg")
        if c.get("orm"): p["metallicRoughnessTexture"]=tex(k+"_orm.jpg"); p["metallicFactor"]=p["roughnessFactor"]=1
        if c.get("nor"): m["normalTexture"]=dict(tex(k+"_nor.jpg"),scale=c["nor"])
    if "color" in c: p["baseColorFactor"]=c["color"]+[1]
    if c.get("ext"): m["extensions"]=c["ext"]; J["extensionsUsed"]=sorted(set(J["extensionsUsed"])|set(c["ext"]))
    J["materials"].append(m); MAT[g]=len(J["materials"])-1
def vnorm(X,tri):
    a,b_,c=(X[...,tri[:,k],:] for k in range(3)); fn=np.cross(b_-a,c-a); o=np.zeros_like(X)
    for k in range(3):
        for f in range(len(X)): 
            for ax in range(3): o[f,:,ax]+=np.bincount(tri[:,k],fn[f,:,ax],X.shape[1])
    return o/np.maximum(np.linalg.norm(o,axis=-1,keepdims=True),1e-12)
arm=J["scenes"][0]["nodes"][0]; vat={}; SK={}
for g in CFG["parts"]:
    z=np.load(S+f"ssdr_{g}.npz"); B=z["W"].shape[1]; W,R,T,P0,X=z["W"],z["R"],z["T"],z["P"],z["X"].astype(float); tp=dict(np.load(S+f"topo_{g}.npz")); tri=tp["tri"]
    if g=="Shirt" and "Vest" in CFG["parts"]:           # 马甲盖住的衬布不画，免得从下沿顶出来（第 0 帧，绕身体中轴按 角度×高度 看四周有没有马甲）
        V=np.load(S+"ssdr_Vest.npz")["X"][0].astype(float); c0=V[:,:2].mean(0); po=lambda p:(np.degrees(np.arctan2(p[:,1]-c0[1],p[:,0]-c0[0])),p[:,2],np.linalg.norm(p[:,:2]-c0,axis=1)); va,vz,vr=po(V); fc=X[0][tri].mean(1); fa,fz,fr=po(fc); cov=fz<vz.min()+.15
        for da in(-16,-8,0,8,16):
            for dz in((-.030,-.014,.02) if os.environ.get('WB')=='1' else (-.014,.02)):
                for s0 in range(0,len(fc),2000):
                    q=slice(s0,s0+2000); near=(abs((va[None]-fa[q,None]-da+180)%360-180)<4)&(abs(vz[None]-fz[q,None]-dz)<.012); m_=np.where(near,vr[None],0).max(1); cov[q]&=near.any(1)&(fr[q]<m_+.012)
        print("马甲底下不画的衬布面",int(cov.sum()),"/",len(cov)); tri=tri[~cov]; tp["uv"]=tp["uv"][~cov]
    nv=len(tri)                                                 # 外套盖住的上衣面也存一份（UnderShirt），脱外套时才画
    if CFG.get("under") and "utri" in tp: tri=np.concatenate([tri,tp["utri"]]); tp["uv"]=np.concatenate([tp["uv"],tp["uuv"]])
    nf=vnorm(X,tri); nr=np.zeros_like(P0)            # 法线：取转回静止姿势后的平均，跟着骨头转时误差最小
    for k in range(B): nr+=W[:,k:k+1]*np.einsum("fji,fvj->vi",R[k],nf)
    nr/=np.maximum(np.linalg.norm(nr,axis=1,keepdims=True),1e-9)
    top=np.argsort(-W,1)[:,:4]; w=np.take_along_axis(W,top,1).astype(np.float32); w/=w.sum(1,keepdims=True)
    sg=CFG['parts'][g].get('share')
    cen=(W[:,:,None]*P0[:,None]).sum(0)/np.maximum(W.sum(0)[:,None],1e-9); cj=[]; ib=[]
    for k in range(0 if sg else B):
        M=np.tile(np.eye(4),(len(X),1,1)); M[:,:3,:3]=R[k]; M[:,:3,3]=T[k]+R[k]@cen[k]      # 骨头原点放在它管的那块布中心
        G=JW[hips]@Hi@(C@M@Ci); hj=host(G,PTS); HOST[N[hj]["name"]]=HOST.get(N[hj]["name"],0)+1; L=np.linalg.inv(JW[hj])@G; s=np.linalg.norm(L[:,:3,:3],axis=1).mean(-1); q=quat(L[:,:3,:3]/s[:,None,None]); t=L[:,:3,3]
        N.append({"name":f"{g}_{k:02d}","rotation":q[0].tolist(),"translation":t[0].tolist(),"scale":[float(s[0])]*3}); i=len(N)-1; cj.append(i); N[hj].setdefault("children",[]).append(i)
        m=np.eye(4); m[:3,3]=-(C[:3,:3]@cen[k]); ib.append(m.T); o=0
        for c in clips: an[c]["ch"]+=[(i,"rotation",q[o:o+an[c]["n"]]),(i,"translation",t[o:o+an[c]["n"]])]; o+=an[c]["n"]
    if not sg: SK[g]=len(J["skins"]); J["skins"].append({"joints":cj,"inverseBindMatrices":add(np.array(ib,np.float32).reshape(-1,16),"MAT4")})
    key=np.concatenate([tri.reshape(-1,1).astype(float),np.round(tp["uv"].reshape(-1,2)*8192)],1); _,fi,inv=np.unique(key,axis=0,return_index=True,return_inverse=True)
    vi=tri.reshape(-1)[fi]; uv=tp["uv"].reshape(-1,2)[fi].astype(np.float32).copy(); uv[:,1]=1-uv[:,1]; ao=tp["ao"]; ao=(1-CFG["parts"][g].get("ao",CFG.get("ao",.75))*(1-ao))[vi]; tri2=inv.reshape(-1,1)
    y=lambda a:(a@C[:3,:3].T).astype(np.float32)
    assert len(vi)<65536; J["meshes"].append({"name":g,"primitives":[{"attributes":{"POSITION":add(y(P0[vi]),"VEC3",34962,True),"NORMAL":add(y(nr[vi]),"VEC3",34962),"TEXCOORD_0":add(uv,"VEC2",34962),"COLOR_0":add(np.repeat(ao[:,None],3,1).astype(np.float32),"VEC3",34962),"JOINTS_0":add(top[vi].astype(np.uint8),"VEC4",34962),"WEIGHTS_0":add(w[vi],"VEC4",34962)},"indices":add(tri2[:nv*3].astype(np.uint16),"SCALAR",34963),"material":MAT[g]}]})
    N.append({"name":g+"Mesh","mesh":len(J["meshes"])-1,"skin":SK[sg or g]}); N[arm]["children"].append(len(N)-1)
    if len(tri)>nv: J["meshes"].append({"name":"Under"+g,"primitives":[dict(J["meshes"][-1]["primitives"][0],indices=add(tri2[nv*3:].astype(np.uint16),"SCALAR",34963))]}); N.append({"name":"Under"+g+"Mesh","mesh":len(J["meshes"])-1,"skin":SK[sg or g]}); N[arm]["children"].append(len(N)-1)
for m,p in UNDER:
    J["meshes"].append({"name":"Under","primitives":[p]}); src=next(x for x in N if "mesh" in x and J["meshes"][x["mesh"]] is m); N.append({"name":"UnderMesh","mesh":len(J["meshes"])-1,"skin":src["skin"]}); N[arm]["children"].append(len(N)-1)
for c in clips:
    a=an[c]; o={"name":c,"samplers":[],"channels":[]}
    for i,k,v in a["ch"]:
        e=v[:1].copy()
        if k=="rotation" and (e*v[-1:]).sum()<0: e=-e
        v=np.concatenate([v,e]).astype(np.float32); o["samplers"].append({"input":a["tm"],"output":add(v,"VEC4" if k=="rotation" else "VEC3"),"interpolation":"LINEAR"}); o["channels"].append({"sampler":len(o["samplers"])-1,"target":{"node":i,"path":k}})
    J["animations"].append(o)
if CFG.get("drop"): N[arm]["translation"]=[0,-CFG["drop"],0]      # 换体型时整个人落到地面
while len(blob)%4: blob.append(0)
J["accessors"],J["bufferViews"],J["buffers"]=A,VW,[{"byteLength":len(blob)}]
js=json.dumps(J,separators=(",",":")).encode(); js+=b" "*(-len(js)%4)
open(sys.argv[1],"wb").write(struct.pack("<III",0x46546C67,2,28+len(js)+len(blob))+struct.pack("<II",len(js),0x4E4F534A)+js+struct.pack("<II",len(blob),0x004E4942)+blob)
print("GLB MB",(len(js)+len(blob))/1e6)

print("布骨头挂在",HOST)
