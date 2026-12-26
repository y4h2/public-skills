# 大衣贴图：按裁片版图画（驼色粗花呢绒面 + 缝线凹痕 + 里衬 + 角质扣）。 python -I tex_D.py <外套目录 layout_coat.json> <输出目录>
import sys,json,numpy as np,subprocess,struct,zlib,os
C,O=sys.argv[1:3]; lay=json.load(open(C+"/layout_coat.json")); SZ=lay["size"]; rng=np.random.default_rng(5)
def save(a,n):                                                       # 行 0 = 图的底边
    a=(np.clip(a,0,1)*255+.5).astype(np.uint8)[::-1]; h,w=a.shape[:2]; raw=b"".join(b"\0"+a[i].tobytes() for i in range(h)); ch=lambda t,d:struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)); p=f"{O}/{n}.png"
    open(p,"wb").write(b"\x89PNG\r\n\x1a\n"+ch(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+ch(b"IDAT",zlib.compress(raw,1))+ch(b"IEND",b"")); subprocess.run(["sips","-s","format","jpeg","-s","formatOptions","88",p,"--out",f"{O}/{n}.jpg"],capture_output=True); os.remove(p)
def blur(a,n):                                                       # 周期性的方框模糊两遍
    for _ in range(2):
        for ax in(0,1): c=np.cumsum(np.concatenate([a[-n:] if ax==0 else a[:,-n:],a,a[:n+1] if ax==0 else a[:,:n+1]],ax),ax); k=a.shape[ax]; t=lambda s:np.take(c,np.arange(s,s+k),ax); a=(t(2*n)-t(0)+0)/(2*n)
    return a
nz=lambda n,b:(lambda q:q/q.std())(blur(rng.normal(size=(n,n)).astype(np.float32),b))
def normal(H,px,k=1.): gx=(np.roll(H,-1,1)-np.roll(H,1,1))/(2*px)*k; gy=(np.roll(H,-1,0)-np.roll(H,1,0))/(2*px)*k; n=np.stack([-gx,-gy,np.ones_like(H)],2); n/=np.linalg.norm(n,axis=2,keepdims=True); return n*.5+.5
CAM=np.array([float(v) for v in os.environ.get("COAT_RGB",".500,.388,.300").split(",")])
def wool(n,px):                                                      # 呢子：短绒 + 顺毛方向的细丝 + 大块深浅
    fib=np.zeros((n,n),np.float32); q=rng.normal(size=(n,n)).astype(np.float32)
    for k in range(9): fib+=np.roll(q,(k,k//3),(0,1))
    fib/=fib.std(); a,b,c=nz(n,2),nz(n,9),nz(n,60); v=.050*fib+.040*a+.014*b+.010*c; col=CAM*(1+v)[...,None]; lt=np.clip(fib-1.2,0,2)[...,None]; col=col+lt*np.array([.05,.042,.03]); return col,(.00010*fib+.00012*a+.00010*b)
N=4096; px=SZ/N; col,H=wool(N,px); yy,xx=np.mgrid[0:N,0:N].astype(np.float32); xx=(xx+.5)*px; yy=(yy+.5)*px
def dist(P,lim=.03):                                                 # 到折线的距离，只算附近
    P=np.array(P,float); D=np.full((N,N),1.,np.float32)
    for a,b in zip(P[:-1],P[1:]):
        lo=np.maximum(((np.minimum(a,b)-lim)/px).astype(int),0); hi=np.minimum(((np.maximum(a,b)+lim)/px).astype(int)+1,N); s=np.s_[lo[1]:hi[1],lo[0]:hi[0]]; X,Y=xx[s]-a[0],yy[s]-a[1]; d=b-a; t=np.clip((X*d[0]+Y*d[1])/max(d@d,1e-12),0,1); D[s]=np.minimum(D[s],np.hypot(X-t*d[0],Y-t*d[1]))
    return D
g=lambda d,s:np.exp(-(d/s)**2)
for k,p in lay["panels"].items():
    off=np.array(p["off"])
    for e,q in p["edges"].items():
        d=dist(np.array(q)+off)
        if e in("side","sh","arm","cb","cap","under","top"):
            if e=="top": col*=(1-.05*g(d,.004))[...,None]; H-=.0004*g(d,.003); continue      # 袖中线：真大衣没有这条缝，几乎不画
            soft=e in("sh","arm","cap"); col*=(1-(.24 if soft else .42)*g(d,.0013)-.08*g(d,.006))[...,None]; H-=.0014*g(d,.0022); H+=.0004*g(d-.007,.004)
        elif e in("hem","front","cuff","vent","roll"): s_=.0060; col*=(1-.16*g(d-s_,.0010))[...,None]; H-=.0005*g(d-s_,.0016); col*=(1+.05*g(d,.002))[...,None]
# 扣眼（左前片也会有，和扣子同高）和袋口阴影
F=lay["panels"]["F"]; fo=np.array(F["off"]); fx=lay["A"]["fx"]
for z in(1.125,1.005,.885): d=dist([fo+[fx+.012,z],fo+[fx+.034,z]]); col*=(1-.55*g(d,.0010)-.18*g(d,.0032))[...,None]; H+=.0005*g(d-.0022,.0010)
d=dist([fo+[.120,.985],fo+[.270,.963]]); col*=(1-.45*g(d,.004))[...,None]
save(col,"D_coat_col"); save(normal(H,px,.9),"D_coat_nor")
n=1024; col,H=wool(n,.35/n); save(col,"D_wool_col"); save(normal(H,.35/n,.9),"D_wool_nor")
# 里衬：同一张版图；前襟、袖口、下摆往里一段是呢子贴边，再往里是深棕缎子
n=2048; px=SZ/n; N=n; yy,xx=np.mgrid[0:n,0:n].astype(np.float32); xx=(xx+.5)*px; yy=(yy+.5)*px; w,H=wool(n,px); sat=np.array([.150,.090,.072])*(1+.05*nz(n,3)+.05*np.sin((xx+yy)*2*np.pi/.0022))[...,None]; m=np.zeros((n,n),np.float32); ed=np.zeros((n,n),np.float32)
for k,p in lay["panels"].items():
    off=np.array(p["off"])
    for e,wd in(("roll",.085),("front",.085),("hem",.045),("cuff",.050),("vent",.045),("neck",.030)):
        if e in p["edges"]: d=dist(np.array(p["edges"][e])+off,.12); m=np.maximum(m,np.clip((wd-d)/px,0,1)); ed=np.maximum(ed,g(d-wd,.0015))
col=sat*(1-m[...,None])+w*m[...,None]; col*=(1-.4*ed*(1-0*m))[...,None]
for k,p in lay["panels"].items():
    for e in("side","sh","arm","cb","cap","under"):
        if e in p["edges"]: col*=(1-.3*g(dist(np.array(p["edges"][e])+np.array(p["off"])),.0016))[...,None]
save(col,"D_lining_col")
# 角质扣：深棕晕纹 + 四孔
n=256; y,x=np.mgrid[0:n,0:n]/n-.498; r=np.hypot(x,y); b=nz(n,14)+.6*nz(n,5); c=np.array([.20,.125,.075])[None,None]*(1+.38*b)[...,None]; c=np.clip(c,.03,.6); c*=(1-.35*g(r-.39,.02))[...,None]
for a in(-.075,.075):
    for d_ in(-.075,.075): h=np.hypot(x-a,y-d_); c[h<.034]=[.03,.02,.015]
c=np.where(((abs(abs(x)-.075)<.012)&(abs(y)<.075))[...,None],np.array([.42,.29,.17]),c); save(c,"D_button_col"); print("tex_D ok")
