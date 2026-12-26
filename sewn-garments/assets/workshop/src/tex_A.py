# 国风套：按裁片版图合成贴图（颜色 / 法线 / 粗糙+金属）。Codex 画花纹，布纹和凹凸用代码
import bpy,json,sys,numpy as np
OUT,ART=sys.argv[sys.argv.index("--")+1:][:2]
rng=np.random.default_rng(3)
def load(p):
    im=bpy.data.images.load(p); im.colorspace_settings.name="Non-Color"; w,h=im.size; a=np.empty(w*h*4,np.float32); im.pixels.foreach_get(a); return a.reshape(h,w,4)[...,:3]      # 行 0 = 图的底边
def save(a,n):
    h,w=a.shape[:2]; im=bpy.data.images.new(n,w,h); im.colorspace_settings.name="Non-Color"; b=np.ones((h,w,4),np.float32); b[...,:3]=np.clip(a,0,1); im.pixels.foreach_set(b.ravel()); im.filepath_raw=f"{OUT}/{n}"; im.file_format="JPEG"; bpy.context.scene.render.image_settings.quality=90; im.save()
def samp(im,u,v,wrap=True):   # u,v 0..1，双线性
    h,w=im.shape[:2]; x=u*w-.5; y=np.clip(v*h-.5,0,h-1.001); x0=np.floor(x).astype(int); y0=np.floor(y).astype(int); fx=(x-x0)[...,None]; fy=(y-y0)[...,None]
    X=(lambda q:q%w) if wrap else (lambda q:np.clip(q,0,w-1)); y1=np.minimum(y0+1,h-1)
    return (im[y0,X(x0)]*(1-fx)+im[y0,X(x0+1)]*fx)*(1-fy)+(im[y1,X(x0)]*(1-fx)+im[y1,X(x0+1)]*fx)*fy
def blur(a,n):
    for _ in range(n): a=(a+np.roll(a,1,0)+np.roll(a,-1,0)+np.roll(a,1,1)+np.roll(a,-1,1))/5
    return a
def normal(h,px,k=1.):    # h 米, px 米
    gx=(np.roll(h,-1,1)-np.roll(h,1,1))/(2*px)*k; gy=(np.roll(h,-1,0)-np.roll(h,1,0))/(2*px)*k; n=np.stack([-gx,-gy,np.ones_like(h)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True); return n*.5+.5
def gold(c):   # 金线：偏黄且亮
    r,g,b=c[...,0],c[...,1],c[...,2]; return np.clip((r-b-.18)*4,0,1)*np.clip((g-b-.10)*6,0,1)*np.clip((r-.35)*4,0,1)
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
trim=load(ART+"/trim.png"); trim=trim[trim.shape[0]//3:2*trim.shape[0]//3]
panel=load(ART+"/panel.png"); border=load(ART+"/border.png")
# ---------- 上衣 2048
L=json.load(open(OUT+"/layout_shirt.json")); SZ=L["size"]; N=2048; px=SZ/N
Y,X=np.mgrid[0:N,0:N].astype(np.float32); X=(X+.5)*px; Y=(Y+.5)*px
th=.00125; nx,ny=np.random.default_rng(1).random((2,N)); slx=blur(rng.random((N,N)),1)
warp=np.sin(X/th*np.pi); weft=np.sin(Y/th*np.pi); w=np.where(((np.floor(X/th)+np.floor(Y/th))%2)==0,abs(warp),abs(weft))
def streak(ax):
    a=rng.normal(size=(N//3+1,N//16+2)); a=np.repeat(np.repeat(a,3,0),16,1)[:N,:N]; 
    for q in(1,2,4,8,16,16,8,4): a=(a+np.roll(a,q,1)+np.roll(a,-q,1))/3
    a=a/a.std()*.6
    return a if ax==0 else a.T
slub=streak(0)+streak(1)
col=np.array([.86,.80,.69])*(1+.034*slub[...,None]+.05*(w[...,None]-.6)); H=.00012*w+.00005*slub; rough=np.full((N,N),.93); metal=np.zeros((N,N))
def band(d,s,half,scale,mask,flip=1):
    """d 到带子中线的有符号距离；s 沿带子长度。"""
    global col,H,rough,metal
    m=(abs(d)<half)&mask; v=np.clip(d*flip/half*.5+.5,0,1); u=s/(2*half*scale)
    c=samp(trim,u%1,v); sh=ss(half+.010,half,abs(d))*mask*(~m); col=col*(1-.32*sh[...,None]); col=np.where(m[...,None],c,col)
    lum=c.mean(-1); g=gold(c); emb=np.clip(np.abs(c-np.array([.02,.22,.23])).sum(-1)*1.2,0,1)
    H=np.where(m,.0011*ss(half,half-.0025,abs(d))+.0005*emb+.00025*lum,H); rough=np.where(m,.62-.22*g,rough); metal=np.where(m,.75*g,metal)
def poly(pts,half,scale,mask,flip=1):
    P=np.array(pts); s0=0; best=np.full(X.shape,9.,np.float32); D=np.zeros_like(best); Sg=np.zeros_like(best)
    for a,b in zip(P[:-1],P[1:]):
        t=b-a; l=np.linalg.norm(t)
        if l<1e-6: continue
        t/=l; s=np.clip((X-a[0])*t[0]+(Y-a[1])*t[1],0,l); dx=X-a[0]-s*t[0]; dy=Y-a[1]-s*t[1]; r=np.hypot(dx,dy); k=r<best; best=np.where(k,r,best); D=np.where(k,np.sign(t[0]*dy-t[1]*dx)*r,D); Sg=np.where(k,s0+s,Sg); s0+=l
    band(D,Sg,half,scale,mask,flip)
asp=trim.shape[1]/trim.shape[0]
for nm,p in L["panels"].items():
    pts=[q for e in p["edges"].values() for q in e]; x0,y0=np.min(pts,0)-.012; x1,y1=np.max(pts,0)+.012; M=(X>x0)&(X<x1)&(Y>y0)&(Y<y1)
    if nm.startswith("sl"):
        a,b=np.array(p["edges"]["cuff"][0]),np.array(p["edges"]["cuff"][-1]); hw=.023
        band(X-(a[0]-hw+.001),Y,hw,asp,M,1)
        d=X-(a[0]-2*hw-.004)
    if nm=="front":
        # 先画下层襟（穿衣人右肩下来），再画上层襟（左领 → 右腰），右衽
        nk=np.array(p["edges"]["neck"]); c=nk[np.argmin(nk[:,1])]; l=nk[np.argmin(nk[:,0])]; r=nk[np.argmax(nk[:,0])]; hw=.021
        # front 片 x 正向 = 角色左侧
        off=lambda q,s:np.array([q[0]+s*hw*.95,q[1]])
        poly([l+[-.004,.02],off(l,-.55),c+[-.006,.002]],hw,asp,M,-1)
        sx=min(q[0] for q in p["edges"]["side_L"]); poly([r+[.004,.02],off(r,.55),c+[-.012,-.022],[c[0]-.115,c[1]-.15],[sx+.045,c[1]-.30],[sx-.01,c[1]-.40]],hw,asp,M,1)
    if nm=="back":
        nk=np.array(p["edges"]["neck"]); k=np.argsort(nk[:,0]); poly(nk[k]-[0,.004],.010,asp,M)
M=(Y>1.0)&(Y<1.09); v0=1.02+.0225; band(Y-v0,X,.0235,asp,M)      # 立领
save(col,"A_shirt_col.jpg"); save(normal(H,px,.9),"A_shirt_nor.jpg"); save(np.stack([np.ones_like(rough),rough,metal],-1),"A_shirt_orm.jpg")
# ---------- 裙子 4096x1024：横 = 展开下摆弧长，纵 = 裙长
K=json.load(open(OUT+"/layout_skirt.json")); W,Hh=4096,1024; lh,ln=K["hem"],K["length"]; v,u=np.mgrid[0:Hh,0:W].astype(np.float32); u=(u+.5)/W; v=(v+.5)/Hh
teal=np.array([.062,.262,.270]); col=np.zeros((Hh,W,3))+teal
# 横向：两侧各一段，花边整数次重复
P=K["panels"]; f0,f1=P["front"]; b0,b1=P["back"]
for a,b in((f1,b0),(b1,1.0)):
    m=(u>=a)&(u<b); wid=(b-a)*lh; hgt=.30; rep=max(1,round(wid/(hgt*border.shape[1]/border.shape[0]))); c=samp(border,((u-a)/(b-a)*rep)%1,np.clip(v*ln/hgt,0,1)); w_=ss(1.,.80,v*ln/hgt)[...,None]; c=c*w_+teal*(1-w_); col=np.where(m[...,None],c,col)
for a,b in((f0,f1),(b0,b1)):
    m=(u>=a)&(u<b); q=(u-a)/(b-a); wid=(b-a)*lh; full=wid*panel.shape[0]/panel.shape[1]; vv=v*ln/full; c=samp(panel,np.clip(q,.002,.998),np.clip(vv,0,1),False)
    c=np.where(((vv>.97)|((vv>.55)&(np.abs(c-np.array([.02,.21,.21])).sum(-1)<.16)))[...,None]&(q>.05)[...,None]&(q<.95)[...,None],c*(1-ss(.55,.95,vv))[...,None]+teal*ss(.55,.95,vv)[...,None],c)
    k=ss(.0,1.,vv)[...,None]*0; col=np.where(m[...,None],c,col)
g=gold(col); emb=np.clip(np.abs(col-teal).sum(-1)*1.3-.15,0,1); lum=col.mean(-1); H=.0006*blur(emb,1)+.0003*lum; pxs=lh/W; tw=np.sin((u*lh+v*ln)/.0011*np.pi*2); H+=.00001*tw
save(col,"A_skirt_col.jpg"); save(normal(H,pxs,.9),"A_skirt_nor.jpg"); r=.52+.22*emb*(1-g)-.04*g; save(np.stack([np.ones_like(r),r,.8*g],-1),"A_skirt_orm.jpg")
# ---------- 腰封 1024x64 珊瑚色缎
v,u=np.mgrid[0:64,0:1024]/np.array([64,1024])[:,None,None]; c=np.zeros((64,1024,3))+[.80,.36,.27]; e=(abs(v-.5)>.40)&(abs(v-.5)<.46); c[e]=[.80,.63,.33]; c*=1+.04*np.sin(v*np.pi*2*16)[...,None]; save(c,"A_sash_col.jpg")
print("tex ok",f"hem {lh:.2f} panel {(f1-f0)*lh:.2f}")
