"""读写 GLB 的小工具：给部件重新染色、把成衣的平面裁片画出来。
  PY -I glb.py tint <进.glb> <出.glb> Pants=#2b2a2c Sash=#1a1a1a shoes=#2a1c16 [Skirt=*0.8]     #色=按明暗重新染；*数=只调饱和度
  PY -I glb.py flat <进.glb> <出目录> Coat Pants …                                                每片一张透明 PNG + pieces.json（米）
"""
import sys,os,json,struct,subprocess,tempfile,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import art
class G:
    def __init__(s,f):
        b=open(f,"rb").read(); n=struct.unpack("<I",b[12:16])[0]; s.J=json.loads(b[20:20+n]); B=b[28+n:]; s.raw=[B[v.get("byteOffset",0):v.get("byteOffset",0)+v["byteLength"]] for v in s.J["bufferViews"]]
    def get(s,i):
        a=s.J["accessors"][i]; v=s.J["bufferViews"][a["bufferView"]]; dt=np.dtype({5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}[a["componentType"]]); c=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4)[a["type"]]; return np.array(np.ndarray((a["count"],c),dt,s.raw[a["bufferView"]],a.get("byteOffset",0),(v.get("byteStride",dt.itemsize*c),dt.itemsize)))
    def mat(s,m): return s.J["materials"][m["primitives"][0]["material"]]
    def img(s,t):
        v=s.J["images"][s.J["textures"][t]["source"]]["bufferView"]; p=tempfile.mktemp(); open(p,"wb").write(s.raw[v]); a=art.rd(p); os.remove(p); return a,v
    def save(s,f):
        o=b""
        for v,r in zip(s.J["bufferViews"],s.raw): o+=b"\0"*(-len(o)%4); v["byteOffset"]=len(o); v["byteLength"]=len(r); o+=r
        o+=b"\0"*(-len(o)%4); s.J["buffers"]=[dict(byteLength=len(o))]; j=json.dumps(s.J,separators=(",",":")).encode(); j+=b" "*(-len(j)%4); open(f,"wb").write(struct.pack("<III",0x46546C67,2,28+len(j)+len(o))+struct.pack("<II",len(j),0x4E4F534A)+j+struct.pack("<II",len(o),0x004E4942)+o)
def tint(a,o,*P):
    g=G(a); done=set()
    for p in P:
        k,c=p.split("=")
        for m in g.J["meshes"]:
            if k not in m["name"] and k not in g.mat(m).get("name",""): continue
            pb=g.mat(m)["pbrMetallicRoughness"]; t=pb.get("baseColorTexture",{}).get("index")
            if t is None:
                if c[0]=="#": pb["baseColorFactor"]=[(int(c[i:i+2],16)/255)**2.2 for i in(1,3,5)]+[1]
                continue
            I,v=g.img(t)
            if v in done: continue
            done.add(v); y=I@np.array([.3,.59,.11],np.float32)
            if c[0]=="*": I=y[...,None]+(I-y[...,None])*float(c[1:])
            else: I=np.clip(y/max(np.median(y),4),.25,2.1)[...,None]**.8*np.array([int(c[i:i+2],16) for i in(1,3,5)],np.float32)
            q=tempfile.mktemp(".jpg"); art.wr(I,q); g.raw[v]=open(q,"rb").read(); s=g.J["images"][g.J["textures"][t]["source"]]; s["mimeType"]="image/jpeg"; os.remove(q)
    g.save(o)
def flat(a,o,*names):
    g=G(a); os.makedirs(o,exist_ok=True); out=[]; PX=500                                      # 每米 500 像素
    for nm in names:
        m=next(m for m in g.J["meshes"] if m["name"]==nm); p=m["primitives"][0]; bt=g.mat(m)["pbrMetallicRoughness"]["baseColorTexture"]; uv=g.get(p["attributes"]["TEXCOORD_%d"%bt.get("texCoord",0)]).astype(float); X=g.get(p["attributes"]["POSITION"]).astype(float); F=g.get(p["indices"]).reshape(-1,3).astype(int); I,_=g.img(bt["index"]); h,w=I.shape[:2]; uv=uv*[w/h,1]
        U=uv[F]; e1,e2=X[F[:,1]]-X[F[:,0]],X[F[:,2]]-X[F[:,0]]; a3=np.linalg.norm(np.cross(e1,e2),axis=1)/2; d1,d2=U[:,1]-U[:,0],U[:,2]-U[:,0]; au=np.abs(d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0])/2; k=au>1e-12; S=np.sqrt(np.median(a3[k]/au[k])); F=F[k]; U=U[k]; a3=a3[k]
        det=(d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0])[k][:,None]; Du=(e1[k]*d2[k][:,1:]-e2[k]*d1[k][:,1:])/det; Dv=(e2[k]*d1[k][:,:1]-e1[k]*d2[k][:,:1])/det; S=np.array([np.average(np.linalg.norm(Du,axis=1),weights=np.abs(det[:,0])),np.average(np.linalg.norm(Dv,axis=1),weights=np.abs(det[:,0]))]) if nm=="Skirt" else np.array([S,S])      # 裙子的 UV 横竖比例不同，各按真实布长算
        _,q=np.unique(np.round(uv*4000).astype(int),axis=0,return_inverse=True); q=q.reshape(-1); par=np.arange(q.max()+1)
        def fd(i):
            while par[i]!=i: par[i]=par[par[i]]; i=par[i]
            return i
        for f in q[F]: par[fd(f[1])]=fd(f[0]); par[fd(f[2])]=fd(f[0])
        root=np.array([fd(i) for i in q[F[:,0]]]); xs=X[F].mean(1)[:,0]
        for r in np.unique(root):
            t=root==r; V=U[t]*S; lo=V.reshape(-1,2).min(0); sz=V.reshape(-1,2).max(0)-lo
            if sz[0]*sz[1]<.012: continue
            W,H=int(sz[0]*PX)+3,int(sz[1]*PX)+3; M=np.zeros((H,W),bool); P=(V-lo)*PX+1
            for T in P:
                x0,y0=np.floor(T.min(0)).astype(int); x1,y1=np.ceil(T.max(0)).astype(int)+1; yy,xx=np.mgrid[y0:y1,x0:x1]; xx=xx+.5; yy=yy+.5
                s=[(T[(i+1)%3,0]-T[i,0])*(yy-T[i,1])-(T[(i+1)%3,1]-T[i,1])*(xx-T[i,0]) for i in range(3)]; z=((s[0]>=-.4)&(s[1]>=-.4)&(s[2]>=-.4))|((s[0]<=.4)&(s[1]<=.4)&(s[2]<=.4)); M[y0:y1,x0:x1]|=z[:M[y0:y1,x0:x1].shape[0],:M[y0:y1,x0:x1].shape[1]]
            yy,xx=np.mgrid[0:H,0:W]; u=((xx-.5)/PX+lo[0])/S[0]%1; v=((yy-.5)/PX+lo[1])/S[1]%1; C=np.clip(art.samp(I,u*h if w==h else ((xx-.5)/PX+lo[0])/S[0]*h,v*h),0,255); R=np.dstack([C,M*255]).astype(np.uint8); fn=f"{nm}_{len(out)}.png"
            subprocess.run(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgba","-s",f"{W}x{H}","-i","-",f"{o}/{fn}"],input=R.tobytes(),check=True); both=(xs[t]>.02).mean()>.2 and (xs[t]<-.02).mean()>.2
            out.append(dict(file=fn,part=nm,w=W/PX,h=H/PX,area3d=float(a3[t].sum()),area=float(M.sum()/PX/PX),bothsides=bool(both)))
    json.dump(out,open(o+"/pieces.json","w"),indent=1); [print(p) for p in out]
def cut(layout,png,o):                                                                       # 大衣：直接按纸样轮廓从 Codex 的图上剪
    lay=json.load(open(layout)); P,R=art.place(lay); A=art.rd(png); h,w=A.shape[:2]; os.makedirs(o,exist_ok=True); out=[]; bad=(A[...,0]>170)&(A[...,2]>170)&(A[...,1]<120)
    for i,m in enumerate(art.masks(P,R,(w,h))):
        q=m.copy()
        for _ in range(3): q=q&np.roll(q,1,0)&np.roll(q,-1,0)&np.roll(q,1,1)&np.roll(q,-1,1)
        q&=~bad; x0,x1,y0,y1=art.box(q); a=np.dstack([A,q*255])[y0:y1,x0:x1].astype(np.uint8); subprocess.run(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgba","-s",f"{x1-x0}x{y1-y0}","-i","-",f"{o}/Coat_{i}.png"],input=a.tobytes(),check=True); out.append(dict(file=f"Coat_{i}.png",part="Coat",w=float((x1-x0)/w*art.CW),h=float((y1-y0)/h*art.CH)))
    json.dump(out,open(o+"/pieces.json","w"),indent=1); [print(p) for p in out]
if __name__=="__main__": dict(tint=tint,flat=flat,cut=cut)[sys.argv[1]](*sys.argv[2:])
