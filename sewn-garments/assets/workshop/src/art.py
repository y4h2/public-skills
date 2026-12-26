"""同一件大衣换图案：版型和动作都不动，只换贴图，不用重新缝、重新模拟。
  PY -I art.py template <layout_coat.json> <模板.png>                         出裁片排版图，交给 Codex 照着画
  PY -I art.py apply <layout_coat.json> <画好的.png> <原 coat.glb> <输出.glb> <底色 #rrggbb>
排版：左起 右前片、左前片、整片后背（两半在后中拼好）、左袖、右袖（各自前后片沿袖中线拼好）。都是从衣服外面看的样子，字不会反。
画回来的图每一片按外轮廓单独对齐（Codex 会挪动几个像素），边上往外扩色，缝线处不露底。领子、贴边、里衬用底色重新染。
贴图画在第二套 UV 上，原来那套 UV 留给法线图（呢子纹理、缝线凹痕）。
"""
import sys,os,json,struct,subprocess,tempfile,numpy as np
D=os.path.dirname(os.path.abspath(__file__)); CW,CH=2.25,1.50; GAP=.045; KEY=np.array([255,0,255])
def rd(p):
    w,h=map(int,subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","csv=p=0",p],capture_output=True,text=True).stdout.strip().split(",")[:2])
    return np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",p,"-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True).stdout,np.uint8).reshape(h,w,3).astype(np.float32)
def wr(a,p): a=np.clip(a+.5,0,255).astype(np.uint8); subprocess.run(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{a.shape[1]}x{a.shape[0]}","-i","-","-q:v","2",p],input=a.tobytes(),check=True)
def outline(p):                                                     # 首尾相接，串成一圈
    E=[np.array(q,float) for q in p["edges"].values()]; L=list(E.pop(0))
    while E:
        i,r,_=min(((i,r,np.hypot(*(L[-1]-(e[-1] if r else e[0])))) for i,e in enumerate(E) for r in(0,1)),key=lambda t:t[2]); e=E.pop(i); L+=list(e[::-1] if r else e)
    return np.array(L)
DG=lambda d:np.array([[d,0.],[0,1]])
def place(lay):
    global CW,CH; CW,CH=2.25,1.50
    while True:
        try: return place_(lay)
        except AssertionError:
            CW*=1.04; CH*=1.04; assert CW<4
def place_(lay):                                                     # 每半片：名字、哪一边(+1=穿的人的左边)、2x2 变换、平移、第几张
    P={k:outline(v) for k,v in lay["panels"].items()}; bb=lambda k:(P[k].min(0),P[k].max(0)); R=[]; x=GAP
    a,b=bb("F"); top=max(bb("F")[1][1],bb("B")[1][1]); y0=(CH-(top-min(bb("F")[0][1],bb("B")[0][1])))/2-min(bb("F")[0][1],bb("B")[0][1])
    R.append(("F",-1,DG(-1),(x+b[0],y0),0)); x+=b[0]-a[0]+GAP; R.append(("F",1,DG(1),(x-a[0],y0),1)); x+=b[0]-a[0]+GAP
    a,b=bb("B"); w=max(abs(b[0]),abs(a[0])); c=x+w; R+=[("B",1,DG(-1),(c,y0),2),("B",-1,DG(1),(c,y0),2)]; x=c+w+GAP
    W=max(P[k][:,1].max() for k in("SF","SB")); h=max(np.ptp(P[k][:,0]) for k in("SF","SB")); m=(CH-2*h)/3      # 袖片原来横放（x 是从肩到袖口，y=0 是袖中线），转成竖的
    for j,s in enumerate((1,-1)):                                   # 左袖在上：前片在看的人左手边；右袖反过来
        for k in("SF","SB"): R.append((k,s,np.array([[0,(-1. if k=="SF" else 1.)*s],[-1.,0]]),(x+W,(2*m+2*h if j==0 else m+h)),3+j))
    assert x+2*W<CW,(x+2*W,CW); return P,R
def fill(poly,N):                                                   # 多边形填色（奇偶规则），行 0 = 图的顶边
    w,h=N; X=(np.arange(w)+.5)*CW/w; M=np.zeros((h,w),bool)
    for i in range(h):
        y=CH-(i+.5)*CH/h; a=poly; b=np.roll(poly,-1,0); k=(a[:,1]>y)!=(b[:,1]>y); c=np.sort(a[k,0]+(y-a[k,1])*(b[k,0]-a[k,0])/(b[k,1]-a[k,1]))
        for u,v in zip(c[::2],c[1::2]): M[i]|=(X>=u)&(X<v)
    return M
def masks(P,R,N):
    o=[np.zeros(N[::-1],bool) for _ in range(5)]
    for k,s,d,t,g in R: o[g]|=fill(P[k]@d.T+t,N)
    b=o[2]; b|=np.maximum.accumulate(b,1)&np.maximum.accumulate(b[:,::-1],1)[:,::-1]      # 后中的收腰细口子补上
    return o
def comps(m):                                                       # 连通块（小图上做）
    L=np.zeros(m.shape,int); n=0
    for y,x in zip(*np.nonzero(m)):
        if L[y,x]: continue
        n+=1; L[y,x]=n; st=[(y,x)]
        while st:
            a,b=st.pop()
            for c,e in((a+1,b),(a-1,b),(a,b+1),(a,b-1)):
                if 0<=c<m.shape[0] and 0<=e<m.shape[1] and m[c,e] and not L[c,e]: L[c,e]=n; st.append((c,e))
    return L,n
box=lambda m:(lambda y,x:(x.min(),x.max()+1,y.min(),y.max()+1))(*np.nonzero(m))
def template(lay,out):
    N=(1536,1024); P,R=place(lay); I=np.empty((N[1],N[0],3),np.float32); I[:]=KEY
    for m in masks(P,R,N):
        q=m.copy(); 
        for _ in range(2): q=q&np.roll(q,1,0)&np.roll(q,-1,0)&np.roll(q,1,1)&np.roll(q,-1,1)
        I[m]=60; I[q]=225
    wr(I,out)
def grow(I,m,n):                                                    # 往外扩色
    I=I.copy(); m=m.copy()
    for _ in range(n):
        s=np.zeros_like(I); c=np.zeros(m.shape,np.float32)
        for sh,ax in((1,0),(-1,0),(1,1),(-1,1)): r=np.roll(m,sh,ax); s+=np.roll(I,sh,ax)*r[...,None]; c+=r
        k=~m&(c>0); I[k]=s[k]/c[k][:,None]; m|=k
    return I
def samp(I,x,y):
    h,w=I.shape[:2]; x=np.clip(x-.5,0,w-1.001); y=np.clip(y-.5,0,h-1.001); a=x.astype(int); b=y.astype(int); u=(x-a)[...,None]; v=(y-b)[...,None]
    return (I[b,a]*(1-u)+I[b,a+1]*u)*(1-v)+(I[b+1,a]*(1-u)+I[b+1,a+1]*u)*v
def apply(lay,art,glb,out,rgb):
    P,R=place(lay); A=rd(art); h,w=A.shape[:2]; bg=(A[...,0]>180)&(A[...,2]>180)&(A[...,1]<110); S=max(1,w//768); fg=~bg; L,n=comps(fg[::S,::S]); T=masks(P,R,(w,h)); N=(4096,round(4096*CH/CW)); C=np.empty((N[1],N[0],3),np.float32)
    base=np.array([int(rgb[i:i+2],16) for i in(1,3,5)],np.float32); C[:]=base; ys,xs=np.mgrid[0:N[1],0:N[0]].astype(np.float32); X=(xs+.5)*w/N[0]; Y=(ys+.5)*h/N[1]
    size=[(L==i).sum() for i in range(n+1)]
    for g,t in enumerate(T):
        q=t[::S,::S]; i=np.bincount(L[q],minlength=n+1); i[0]=0; i=int(i.argmax()); a=box(q); b=box(L==i); iou=(q&(L==i)).sum()/(q|(L==i)).sum(); fx,fy=(b[1]-b[0])/(a[1]-a[0]),(b[3]-b[2])/(a[3]-a[2]); print(f"[art] 第{g}片 重合 {iou:.3f} 缩放 {fx:.3f},{fy:.3f} 挪 {(b[0]-a[0])*S},{(b[2]-a[2])*S} px"); assert iou>.75 and .85<fx<1.18 and .85<fy<1.18,"这一片画走样了，重画"
        m=np.repeat(np.repeat(L==i,S,0),S,1)[:h,:w]; m=np.pad(m,((0,h-m.shape[0]),(0,w-m.shape[1])))&fg
        for _ in range(max(4,w//300)): m=m&np.roll(m,1,0)&np.roll(m,-1,0)&np.roll(m,1,1)&np.roll(m,-1,1)          # 去掉描边和洋红毛边
        G=grow(A,m,max(14,w//70)); near=t.copy()
        for _ in range(8): near=near|np.roll(near,1,0)|np.roll(near,-1,0)|np.roll(near,1,1)|np.roll(near,-1,1)
        k=near[np.clip(Y.astype(int),0,h-1),np.clip(X.astype(int),0,w-1)]; C[k]=samp(G,(X[k]-a[0]*S)*fx+b[0]*S,(Y[k]-a[2]*S)*fy+b[2]*S)
    tmp=tempfile.mkdtemp(); lin=base/255; json.dump(lay,open(tmp+"/layout_coat.json","w")); subprocess.run([sys.executable,"-I",D+"/tex_D.py",tmp,tmp],env={**os.environ,"COAT_RGB":",".join("%.4f"%v for v in lin)},check=True,stdout=subprocess.DEVNULL)
    W=rd(tmp+"/D_coat_col.jpg")/np.maximum(base,8); SZ=lay["size"]; H=W.shape[0]; cx=(xs+.5)*CW/N[0]; cy=CH-(ys+.5)*CH/N[1]                                    # 呢子的深浅、缝线、扣眼叠上去
    for k,s,d,t,g in R:
        m=fill(P[k]@d.T+t,N); o=lay["panels"][k]["off"]; q=np.stack([cx[m]-t[0],cy[m]-t[1]],1)@d+o; u=q[:,0]/SZ*H; v=(1-q[:,1]/SZ)*H; q=samp(W,u,v).mean(-1,keepdims=True); C[m]*=np.clip(q,.35,1.35)
    wr(C,tmp+"/art.jpg")
    # ---- 写回 GLB：大衣左右分开，加第二套 UV
    b=open(glb,"rb").read(); n0=struct.unpack("<I",b[12:16])[0]; J=json.loads(b[20:20+n0]); B=b[28+n0:]; bv=J["bufferViews"]; raw=[B[v.get("byteOffset",0):v.get("byteOffset",0)+v["byteLength"]] for v in bv]
    ty={5120:"i1",5121:"u1",5122:"<i2",5123:"<u2",5125:"<u4",5126:"<f4"}; nc=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4,MAT4=16)
    def get(i):
        a=J["accessors"][i]; dt=np.dtype(ty[a["componentType"]]); c=nc[a["type"]]; v=bv[a["bufferView"]]; st=v.get("byteStride",dt.itemsize*c); r=raw[a["bufferView"]][a.get("byteOffset",0):]; return np.stack([np.frombuffer(r,dt,a["count"],0)]) .T if c==1 and st==dt.itemsize else np.array(np.ndarray((a["count"],c),dt,r,0,(st,dt.itemsize)))
    def put(x,like=None,**kw):
        x=np.ascontiguousarray(x); raw.append(x.tobytes()); bv.append(dict(buffer=0,byteLength=len(raw[-1]))); a=dict(like or {}); a.update(bufferView=len(bv)-1,count=len(x),**kw); a.pop("byteOffset",None); J["accessors"].append(a); return len(J["accessors"])-1
    pr=next(m for m in J["meshes"] if m["name"]=="Coat")["primitives"][0]; at=pr["attributes"]; V={k:get(i) for k,i in at.items()}; F=get(pr["indices"]).reshape(-1,3).astype(int); uv=V["TEXCOORD_0"].astype(float)
    if uv.dtype!=float or uv.max()>2: raise SystemExit("UV 格式没见过")
    pt=np.stack([uv[:,0],1-uv[:,1]],1)*SZ; ks=list(lay["panels"]); bx={k:(P[k].min(0)+lay["panels"][k]["off"],P[k].max(0)+lay["panels"][k]["off"]) for k in ks}; fc=pt[F].mean(1); pan=np.full(len(F),-1)
    for i,k in enumerate(ks): lo,hi=bx[k]; pan[((fc>=lo-.004)&(fc<=hi+.004)).all(1)]=i
    print("[art] 三角",len(F),"没归到裁片的",(pan<0).sum()); assert (pan>=0).all()
    pos=V["POSITION"].astype(float); cb=np.array(lay["panels"]["B"]["edges"]["cb"],float)+lay["panels"]["B"]["off"]
    def d2(p,L): a,c=L[:-1],L[1:]; e=c-a; t=np.clip(((p[:,None]-a)*e).sum(-1)/np.maximum((e*e).sum(-1),1e-12),0,1); return np.linalg.norm(p[:,None]-a-t[...,None]*e,axis=-1).min(1)
    onc=d2(pt,cb)<.0012; key={}; par=np.arange(len(F))
    def fd(i):
        while par[i]!=i: par[i]=par[par[i]]; i=par[i]
        return i
    for i,f in enumerate(F):
        for a_,c_ in((0,1),(1,2),(2,0)):
            a1,c1=sorted((f[a_],f[c_]))
            if pan[i]==ks.index("B") and onc[a1] and onc[c1]: continue
            j=key.setdefault((a1,c1,pan[i]),i); par[fd(i)]=fd(j)
    root=np.array([fd(i) for i in range(len(F))]); side=np.zeros(len(F),int); xm=pos[F][...,0].mean(1)
    for r in np.unique(root): k=root==r; side[k]=1 if xm[k].mean()>0 else -1
    print("[art] 块",len(np.unique(root)),"左右",(side>0).sum(),(side<0).sum())
    tr={(k,s):(d,t) for k,s,d,t,g in R}; c=pan*2+(side>0); corner=np.stack([F.reshape(-1),np.repeat(c,3)],1); U,inv=np.unique(corner,axis=0,return_inverse=True); inv=inv.reshape(-1); uv1=np.zeros((len(U),2),np.float32)
    for i,k in enumerate(ks):
        for s in(-1,1):
            m=U[:,1]==i*2+(s>0); d,t=tr[(k,s)]; q=(pt[U[m,0]]-lay["panels"][k]["off"])@d.T+t; uv1[m]=np.stack([q[:,0]/CW,1-q[:,1]/CH],1)
    na={k:put(V[k][U[:,0]],J["accessors"][at[k]]) for k in at}; na["TEXCOORD_1"]=put(uv1,componentType=5126,type="VEC2"); pr["attributes"]=na; ia=J["accessors"][pr["indices"]]; pr["indices"]=put(inv.astype("<u4").reshape(-1,1),ia,componentType=5125)
    def img(p): raw.append(open(p,"rb").read()); bv.append(dict(buffer=0,byteLength=len(raw[-1]))); J["images"].append(dict(mimeType="image/jpeg",bufferView=len(bv)-1)); J["textures"].append(dict(source=len(J["images"])-1,sampler=0)); return len(J["textures"])-1
    M=J["materials"]; mat=lambda n:M[next(m for m in J["meshes"] if m["name"]==n)["primitives"][0]["material"]]
    dead=[J["textures"][mat(n)["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"] for n in("Coat","Lining","Collar")]
    mat("Coat")["pbrMetallicRoughness"]["baseColorTexture"]=dict(index=img(tmp+"/art.jpg"),texCoord=1); mat("Lining")["pbrMetallicRoughness"]["baseColorTexture"]["index"]=img(tmp+"/D_lining_col.jpg"); mat("Collar")["pbrMetallicRoughness"]["baseColorTexture"]["index"]=img(tmp+"/D_wool_col.jpg")
    for i in dead: raw[J["images"][i]["bufferView"]]=raw[J["images"][-1]["bufferView"]][:0] or open(tmp+"/D_button_col.jpg","rb").read()                          # 旧贴图换成一张小图占位，省体积
    o=b""; 
    for v,r in zip(bv,raw): o+=b"\0"*(-len(o)%4); v["byteOffset"]=len(o); v["byteLength"]=len(r); o+=r
    o+=b"\0"*(-len(o)%4); J["buffers"]=[dict(byteLength=len(o))]; js=json.dumps(J,separators=(",",":")).encode(); js+=b" "*(-len(js)%4); open(out,"wb").write(struct.pack("<III",0x46546C67,2,28+len(js)+len(o))+struct.pack("<II",len(js),0x4E4F534A)+js+struct.pack("<II",len(o),0x004E4942)+o); print("[art] 写好",out,round(os.path.getsize(out)/1e6,1),"MB")
if __name__=="__main__":
    a=sys.argv[2:]; lay=json.load(open(a[0])); template(lay,a[1]) if sys.argv[1]=="template" else apply(lay,*a[1:])
