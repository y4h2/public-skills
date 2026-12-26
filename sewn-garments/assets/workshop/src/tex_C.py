# 街头套（在裤子的 sewn_rest.blend 里跑）：按裁片版图合成贴图（颜色 / 法线 / 粗糙+金属）。Codex 画花纹，布纹和凹凸用代码
import bpy,json,sys,numpy as np
OUT,ART=sys.argv[sys.argv.index("--")+1:][:2]
rng=np.random.default_rng(3)
import os
_c=lambda k,d:np.array([float(x) for x in os.environ[k].split(",")]) if k in os.environ else np.array(d)
TEE=_c("SHIRT_RGB",[.93,.885,.80]); JEAN=_c("JEAN_RGB",[.215,.280,.395]); WASH=JEAN+(1-JEAN)*np.array([.363,.396,.388])      # 水洗发白处：默认牛仔蓝时 = 原来的 .50 .565 .63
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

N=2048
# ---------- 罗纹针织 T 恤 + 羽绒马甲：同一张版图
L=json.load(open(OUT+"1/layout_shirt.json")); SZ=L["size"]; px=SZ/N; Y,X=np.mgrid[0:N,0:N].astype(np.float32); X=(X+.5)*px; Y=(Y+.5)*px
sl=np.zeros((N,N),bool); y0=np.zeros((N,N),np.float32)
for nm,p in L["panels"].items():
    q=np.array([a for e in p["edges"].values() for a in e]); a,b=q.min(0)-.012,q.max(0)+.012; M=(X>a[0])&(X<b[0])&(Y>a[1])&(Y<b[1]); y0[M]=q[:,1].min()
    if nm.startswith("sl"): sl|=M
r=np.where(sl,Y,X); a=np.where(sl,X,Y); P=.0052; w=np.abs(np.sin(r/P*np.pi)); k=np.sin((a/.0030+np.abs((r/P)%1-.5)*1.6)*2*np.pi); mot=blur(rng.normal(size=(N,N)),20); mot/=mot.std()
col=TEE*(.80+.20*w**.7+.025*k*w+.012*mot)[...,None]; H=.00075*w**.7+.00010*k*w
save(col,"C_shirt_col.jpg"); save(normal(H,px,.8),"C_shirt_nor.jpg")
Q=.105; t=(Y-y0)/Q; d=np.abs(t-np.round(t))*Q; d=np.where(Y>1.01,.04,d); g=lambda n,sx: (lambda z:z/z.std())(blur(rng.normal(size=(N,N)),n))
pk=rng.normal(size=(40,N)); 
for q in (1,2,3,4): pk=(pk+np.roll(pk,q,1)+np.roll(pk,-q,1))/3
pk/=pk.std(); row=(np.floor(t)*2+(t%1>.5)).astype(int)%40; pu=pk[row,(X/px).astype(int)]; big=blur(rng.normal(size=(N,N)),60); big/=big.std()
fall=np.exp(-d/.016)*(1-np.exp(-d/.0015)); H=.0006*pu*fall+.00010*big*(d>.004)
st=(d<.0009)&((X/.0036)%1<.65); col=np.array([.86,.44,.19])*(1+.02*big[...,None])*(1-.38*np.exp(-d/.0022))[...,None]; col=col*(1+.05*(pu*fall)[...,None]); col[st]=[.80,.40,.17]
save(col,"C_vest_col.jpg"); save(normal(H,px,1.),"C_vest_nor.jpg")
# ---------- 拉链
v,u=np.mgrid[0:128,0:64]; v=v/128; u=u/64; c=np.zeros((128,64,3))+[.16,.13,.12]; te=(u>.45)&((v*12)%1<.55); c[te]=[.80,.79,.76]; c[(u>.45)&~te]=[.10,.09,.09]; save(c,"C_trim_col.jpg")
# ---------- 牛仔裤：把 3D 位置画到裁片平面上，口袋、门襟、水洗都按身上的位置定
o=bpy.data.objects["Shirt"]; me=o.data; me.calc_loop_triangles(); ul=me.uv_layers[0].data; mw=np.array(o.matrix_world); V=np.array([v.co for v in me.vertices])@mw[:3,:3].T+mw[:3,3]
lt=np.array([t.loops for t in me.loop_triangles]); vt=np.array([t.vertices for t in me.loop_triangles]); UV=np.array([d.uv for d in ul]); 
key={}; par=list(range(len(UV)))
def fd(i):
    while par[i]!=i: par[i]=par[par[i]]; i=par[i]
    return i
lv=np.array([l.vertex_index for l in me.loops])
for i in range(len(UV)):
    q=(lv[i],round(UV[i][0]*4096),round(UV[i][1]*4096)); par[fd(i)]=fd(key.setdefault(q,i))
for a in lt: par[fd(a[1])]=fd(a[0]); par[fd(a[2])]=fd(a[0])
isl=np.array([fd(i) for i in range(len(UV))]); ids=np.unique(isl); ycen={i:V[lv[isl==i],1].mean() for i in ids}; med=np.mean(list(ycen.values()))
pos=np.zeros((N,N,3),np.float32); cov=np.zeros((N,N),bool); back=np.zeros((N,N),bool)
for a,b in zip(lt,vt):
    T=UV[a]*N-.5; lo=np.maximum(0,np.floor(T.min(0)).astype(int)); hi=np.minimum(N-1,np.ceil(T.max(0)).astype(int)); yy,xx=np.mgrid[lo[1]:hi[1]+1,lo[0]:hi[0]+1]
    D=(T[1,1]-T[2,1])*(T[0,0]-T[2,0])+(T[2,0]-T[1,0])*(T[0,1]-T[2,1])
    if abs(D)<1e-9: continue
    l0=((T[1,1]-T[2,1])*(xx-T[2,0])+(T[2,0]-T[1,0])*(yy-T[2,1]))/D; l1=((T[2,1]-T[0,1])*(xx-T[2,0])+(T[0,0]-T[2,0])*(yy-T[2,1]))/D; l2=1-l0-l1; m=(l0>-.02)&(l1>-.02)&(l2>-.02)
    pos[yy[m],xx[m]]=np.stack([l0[m],l1[m],l2[m]],1)@V[b]; cov[yy[m],xx[m]]=True; back[yy[m],xx[m]]=ycen[isl[a[0]]]>med
e3=np.linalg.norm(V[vt[:,0]]-V[vt[:,1]],axis=1).sum()/np.linalg.norm(UV[lt[:,0]]-UV[lt[:,1]],axis=1).sum(); px=e3/N; print("pants px mm %.2f islands %d"%(px*1e3,len(ids)))
D=np.zeros((N,N),np.float32); c=cov.copy(); n=int(.014/px)
for i in range(n): D+=c; c=c&np.roll(c,1,0)&np.roll(c,-1,0)&np.roll(c,1,1)&np.roll(c,-1,1)
D*=px; XX,YY,Z=pos[...,0],pos[...,1],pos[...,2]; AX=np.abs(XX); zt,zb=V[:,2].max(),V[:,2].min(); r,cc=np.mgrid[0:N,0:N]
wv=np.cumsum(rng.normal(size=(N//2,N)),0)*0; sl_=rng.normal(size=(N//32+2,N)); ph=rng.integers(0,64,N); ro=np.arange(N)[:,None]+ph[None]; a_=rng.normal(size=(N//64+3,N)); q_=ro/64.; i_=q_.astype(int); f_=q_-i_; f_=f_*f_*(3-2*f_); cx_=np.arange(N)[None]; sl_=a_[i_,cx_]*(1-f_)+a_[i_+1,cx_]*f_; sl_=(sl_+.5*np.roll(sl_,1,1))/1.1; sl_/=sl_.std(); fine=rng.normal(size=(N,N)); tw=np.sin((r+cc)*2*np.pi/5.)
G=lambda x,z,sx,sz: np.exp(-(x/sx)**2-((Z-z)/sz)**2); LOW=.04 if OUT.rstrip('/').split('/')[-1][0]=='n' else 0.; crz=zt-.29+LOW; hw=lambda z:np.interp(z,[.0,.8,1.0,1.15],[.13,.10,.09,.085])
fade=np.where(back,.55*G(AX-.09,crz+.03,.065,.09)+.25*G(AX-.11,.45,.07,.16),.75*G(AX-.115,.66,.050,.17)+.35*G(AX-.125,.44,.055,.10)); bl=blur(rng.normal(size=(N,N)),40); bl/=bl.std(); fade=np.clip(fade*(1+.12*bl),0,1)
for j in range(5):                       # 胯部猫须
    zc=crz+.075-.032*j; ln=Z-zc-(AX-.03)*(.55-.18*j); fade+=~back*.20*np.exp(-(ln/.005)**2)*ss(.015,.05,AX)*(1-ss(.11,.17,AX))
base=JEAN; li=WASH; f=np.clip(fade,0,1)[...,None]; col=base*(1-f)+li*f; col=col*(1+.030*sl_+.06*fine+.05*tw)[...,None]+.010*np.clip(sl_+fine*.8,0,3)[...,None]
H=.00014*tw+.00006*sl_; OR=np.array([.78,.47,.20])
def stitch(d,s,m,w=.0008):
    global col,H
    H=H-.0004*np.exp(-(d/.0016)**2)*m; on=(np.abs(d)<max(w,px*.75))&((s/.0044)%1<.68)&m; col=np.where(on[...,None],OR,col); H=np.where(on,H+.0005,H)
def edge(d,m,h=.0010):                   # d>0 一侧高出一层，边上磨白
    global col,H
    H=H+h*ss(-.001,.001,d)*m; col=col*(1-.38*np.exp(-np.clip(-d,0,1)/.003)*(d<0)*m)[...,None]; col=col+.09*(np.exp(-((d-.001)/.0016)**2)*m)[...,None]
body=(Z>zb+.075)&cov&(Z<zt-.012)
pker=.5+.5*np.sin(Z*2*np.pi/.011+2*sl_); col=np.where((body&(D<.007))[...,None],col*(1+.10*(pker-.4))[...,None],col); dq=back&(Z>zt-.27)&(Z<zt-.11)&(AX>.022)&(AX<.15); col=np.where((cov&~dq&(D<.0016))[...,None],col*.62,col); dart=back&(Z>zt-.215)&(AX>.022)&(AX<.15); stitch(D-.0065,Z,body&~dart); 
F=cov&~back; Bk=cov&back
# 前：门襟 J 线、斜插袋
jx=.036; zl=zt-.155+LOW*.6; dj=np.where(Z>zl,XX-jx,np.hypot(XX-(jx-.036),Z-zl)-.036); mj=F&(XX>.002)&(Z>zl-.036); stitch(dj,Z+XX,mj); stitch(dj+.007,Z+XX,mj)
xo=np.array([AX[F&(np.abs(Z-(zt-.03))<.006)].max()])[0]; de=1-np.hypot((AX-xo-.012)/.082,(Z-zt)/.098); de=-de*.085; mp=F&(Z>zt-.12)&(AX>.05); edge(de,mp*ss(zt-.12,zt-.095,Z)*ss(.05,.07,AX)); stitch(de-.004,AX+Z,mp); stitch(de-.010,AX+Z,mp)
# 后：育克、贴袋
yk=Z-(zt-.052-(.12-AX)*.22); edge(yk,Bk&(Z>zt-.12)); stitch(yk-.004,AX,Bk&(Z>zt-.12)); stitch(yk-.010,AX,Bk&(Z>zt-.12))
cx=.082; pt=zt-.105; q=np.maximum(np.abs(AX-cx)-(.066-.06*(pt-Z)),Z-pt); q=np.maximum(q,(pt-.150+np.abs(AX-cx)*.42)-Z); edge(-q,Bk); mp=Bk&(q<.001); stitch(-q-.003,AX+Z,mp); stitch(-q-.009,AX+Z,mp); stitch(Z-pt+.014,AX,Bk&(q<-.003)); 
# 裤脚翻边：露出浅色的里子
cu=(zb+.058)-Z; m=cov&(cu>0); inn=(JEAN+(1-JEAN)*np.array([.490,.514,.504]))*(1+.05*fine-.06*tw+.04*sl_)[...,None]; col=np.where(m[...,None],inn,col); edge(cu,cov&(np.abs(cu)<.02),.0016); stitch(cu-.008,XX+YY,cov&(cu>0))
col=np.where(cov[...,None],col,base); 
for _ in range(6):                       # 接缝外补几圈边，免得漏底色
    for ax,s_ in((0,1),(0,-1),(1,1),(1,-1)): z_=np.roll(cov,s_,ax)&~cov; col[z_]=np.roll(col,s_,ax)[z_]; H[z_]=np.roll(H,s_,ax)[z_]; cov|=z_
save(col,"C_pants_col.jpg"); save(normal(H,px,.8),"C_pants_nor.jpg")
# ---------- 松紧腰没有裤耳；裤腰：牛仔布一圈 + 明线 + 前扣 + 裤耳
hh,ww=128,3072; v,u=np.mgrid[0:hh,0:ww]; y=v/hh*.040; x=u/ww*.62; fn=rng.normal(size=(hh,ww)); c=JEAN*(1+.07*fn+.05*np.sin((u+v)*2*np.pi/5))[...,None]; h=.0001*fn
for yy in (.0045,.0355): on=(np.abs(y-yy)<.0007)&((x/.0044)%1<.68); c[on]=OR; h=h-.0004*np.exp(-((y-yy)/.0016)**2)+.0004*on
lp=1. if OUT.endswith("CW") else np.minimum(((x/.62*7+.5)%1)*.62/7,(1-(x/.62*7+.5)%1)*.62/7); lp=np.broadcast_to(lp,x.shape); m=lp<.0055; h=h+.0013*m; c=np.where((np.abs(lp-.0062)<.0009)[...,None],c*.55,c); on=(np.abs(lp-.0038)<.0007)&((y/.0044)%1<.68); c[on]=OR
if OUT.rstrip('/').split('/')[-1][0]=='n':       # 真腰头：和裤身同一块布（同样的竖纹、斜纹、明暗），5 个裤耳左右对称，前中一颗扣
    st_=rng.normal(size=ww); st_=(st_+np.roll(st_,1)*.6)/1.17; tw_=np.sin((np.arange(ww)[None]+np.arange(hh)[:,None]*2)*2*np.pi/6); c=JEAN*.60*(1+.10*st_[None]+.07*fn+.07*tw_)[...,None]; h=.0001*tw_; X_=u/ww*.84
    c*=(1-.45*np.exp(-y/.003)-.15*np.exp(-(.040-y)/.003))[...,None]
    for yy in (.0050,.0350): on=(np.abs(y-yy)<.0006)&((X_/.0044)%1<.68); c[on]=OR*.8; h=h-.0004*np.exp(-((y-yy)/.0016)**2)+.0004*on
    for q in (.639,.861,.11,.39,.25):
        d_=np.abs(X_-q*.84); m=d_<.006; c[m]=(JEAN*.68*(1+.08*fn+.06*tw_)[...,None])[m]; h=h+.0013*m; c=np.where((np.abs(d_-.0068)<.0009)[...,None],c*.5,c); on=(np.abs(d_-.0042)<.0006)&((y/.0044)%1<.68); c[on]=OR*.8
    d_=np.hypot(X_-.75*.84,y-.020); e_=np.exp(-np.clip(d_-.0085,0,1)/.0015)*(d_>.0085); c*=(1-.5*e_)[...,None]; m=d_<.0085; c[m]=np.array([.62,.46,.26]); c[m&(np.abs(d_-.0062)<.0007)]=[.36,.25,.13]; h=h+.002*np.sqrt(np.clip(1-(d_/.0085)**2,0,1))
    m=(np.abs(X_-(.75*.84+.018))<.0008); c[m]*=.45
save(c,"C_sash_col.jpg"); save(normal(h,.62/ww,.8),"C_sash_nor.jpg"); print("tex ok")
