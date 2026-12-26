# 学院套：按裁片版图合成贴图（颜色 / 法线 / 粗糙+金属）。Codex 画花纹，布纹和凹凸用代码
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

# ---------- 衬衫：府绸 + 门襟、口袋、育克、明线
L=json.load(open(OUT+"/layout_shirt.json")); SZ=L["size"]; N=2048; px=SZ/N
Y,X=np.mgrid[0:N,0:N].astype(np.float32); X=(X+.5)*px; Y=(Y+.5)*px
th=.0010; w=np.abs(np.sin(X/th*np.pi)*np.sin(Y/th*np.pi)); mot=blur(rng.normal(size=(N,N)),30); mot/=mot.std()
col=np.array([.90,.87,.80])*(1+.03*(w[...,None]-.4)+.010*mot[...,None]); H=.00005*w; rough=np.full((N,N),.86); metal=np.zeros((N,N))
def stitch(d,s,m=True,off=0.):       # 沿线的针脚；d 到线的距离，s 沿线长度
    global col,H
    on=(np.abs(d-off)<.0007)&((s/.0034)%1<.68)&m; H=np.where(on,H+.0003,H); col=np.where(on[...,None],col*.90,col); g=np.exp(-((d-off)/.0012)**2)*m; H=H-.00018*g; col=col*(1-.05*g[...,None])
def seam(d,m,h=.0008):               # d>0 一侧高出一层布
    global col,H
    H=H+h*ss(-.0008,.0008,d)*m; sh=np.exp(-np.clip(-d,0,1)/.0025)*(d<0)*m; col=col*(1-.20*sh[...,None])
def seg(a,b):
    a,b=np.array(a),np.array(b); t=b-a; l=np.linalg.norm(t); t/=l; return t[0]*(Y-a[1])-t[1]*(X-a[0]),(X-a[0])*t[0]+(Y-a[1])*t[1],l
for nm,p in L["panels"].items():
    pts=[q for e in p["edges"].values() for q in e]; x0,y0=np.min(pts,0)-.012; x1,y1=np.max(pts,0)+.012; M=(X>x0)&(X<x1)&(Y>y0)&(Y<y1)
    if nm.startswith("sl"):
        a=p["edges"]["cuff"][0][0]; seam(X-(a-.024),M); stitch(X-(a-.024),Y,M,.003)
    if nm=="front":
        nk=np.array(p["edges"]["neck"]); c=nk[np.argmin(nk[:,1])]; hw=.016; d=np.abs(X-c[0]); seam(hw-d,M); stitch(hw-d,Y,M,.003)
        cx,cy,W_,Hp=c[0]+.105,c[1]-.085,.046,.108          # 左胸口袋（角色左侧）
        q=np.maximum(np.abs(X-cx)-W_,Y-cy); bot=cy-Hp; q=np.maximum(q,(bot+np.abs(X-cx)*.42)-Y); seam(-q,M); stitch(-q,X+Y,M,.003); stitch(Y-(cy-.018),X,M&(q<-.003))
    if nm=="back":
        ar=np.array(p["edges"]["arm_R"]); y_=ar[:,1].max()-.085; seam(Y-y_,M); stitch(Y-y_,X,M,.003)
        c=(x0+x1)/2
    for e in("side_R","side_L"):
        pass
M=(Y>1.01)&(Y<1.12); v=(Y-1.02)/.09; stitch((.965-v)*.09,X,M); stitch(X-.018,Y,M&(v>.4))
save(col,"B_shirt_col.jpg"); save(normal(H,px,.9),"B_shirt_nor.jpg"); save(np.stack([np.ones_like(rough),rough,metal],-1),"B_shirt_orm.jpg")
# ---------- 格纹毛呢：按真格子布织法，经线纬线各一套色条，2/2 斜纹交织
K=json.load(open(OUT+"/layout_skirt.json")); W,Hh=4096,1024; lh,ln=K["hem"],K["length"]; v,u=np.mgrid[0:Hh,0:W].astype(np.float32); x=(u+.5)/W*lh; y=(v+.5)/Hh*ln
G,Nv,Cr,Mu=np.array([.055,.165,.105]),np.array([.040,.060,.125]),np.array([.82,.76,.62]),np.array([.74,.50,.13])
sett=[(Nv,20),(G,5),(Nv,3),(G,18),(Mu,2),(G,14),(Nv,3),(Cr,3),(Nv,2),(Cr,2),(Nv,10)]; tot=sum(n for _,n in sett); lut=np.concatenate([np.tile(c,(n*8,1)) for c,n in sett]); rep=lh/round(lh/.165)
pick=lambda t:lut[((t/rep%1)*len(lut)).astype(int)%len(lut)]
A_,B_=pick(x),pick(y); f=.0016; tw=(((x/f+y/f)%1)<.5)[...,None]; col=np.where(tw,A_,B_); fz=rng.normal(size=(Hh,W)); fz=(fz+blur(fz,2)*3); col=col*(1+.10*fz[...,None])+.006*fz[...,None]
hem=(y<.028)&(y>.0266); col=np.where(hem[...,None],col*.7,col); H=.00018*np.sin((x/f+y/f)*2*np.pi)+.00006*fz
save(np.clip(col,0,1)**.86,"B_skirt_col.jpg"); save(normal(H,lh/W,.8),"B_skirt_nor.jpg")
# ---------- 皮带：棕皮，压线
v,u=np.mgrid[0:128,0:2048]; v=v/128; u=u/2048; n=blur(rng.normal(size=(128,2048)),4); n/=n.std(); c=np.array([.27,.135,.07])*(1+.10*n[...,None]); e=np.minimum(v,1-v); st=(np.abs(e-.13)<.018)&((u*220)%1<.62); c[st]=[.62,.45,.27]; c*=(.72+.28*ss(0,.09,e))[...,None]
save(c,"B_sash_col.jpg"); save(normal(.0004*n*.12+.0006*ss(0,.08,e)+.0003*st,.0004,.8),"B_sash_nor.jpg")
# ---------- 领带（x<0.75）+ 扣子
v,u=np.mgrid[0:512,0:256]; v=v/512; u=u/256; c=np.zeros((512,256,3))+[.045,.07,.16]; d=((v*7+u*1.2)%1); c[(d>.46)&(d<.54)]=[.55,.42,.16]; c*=1+.10*np.sin((v*400+u*200)*np.pi)[...,None]; c[:,205:]=[.87,.82,.70]; save(c,"B_trim_col.jpg")
print("tex ok")
