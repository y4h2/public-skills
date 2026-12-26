"""轮廓叠加标红：把「我们的渲染」和「同姿势的目标图」叠在一起，量出外套哪里宽了、窄了、长了。
学自 dollkit 的做法：目标图和渲染必须同机位、同姿势，不然差的是姿势不是衣服。
目标图的来源：把我们的截图交给 Codex，让它保持人物、姿势、构图不变，只把外套重画成做工好的真外套（提示词见文末）。

用法：<Blender 自带的 python> -I outline_diff.py 我们.png 目标.png 输出.png [几栏=2]      只要 numpy 和 ffmpeg
  图里横排几个视角就写几栏（正面、背面 = 2）。每一栏按人的头顶、脚底、中线把目标图对齐到我们的图。
输出：叠加图。红 = 目标有布、我们没有（这里该放出去）；蓝 = 我们有布、目标没有（这里多了）；灰 = 两边都有。
      并打印每一栏外套在各个高度的宽度（占人高的百分比）和差值。

提示词（英文出图更稳）：
  The attached image shows a front view and a back view of a 3D game character wearing <衣服>. Redraw the SAME picture as a corrected
  tailor's fitting: keep exactly the same canvas layout, camera, framing, character position and size, body proportions, pose and plain
  grey background. Only change the <coat> so it looks like a well-made real <款式> worn on this body: <要点>. Do not change the head, hands, legs or shoes.
  调用：codex exec --sandbox workspace-write --skip-git-repo-check -C <输出目录> "<提示词> Save the image to <路径>." -i 我们.png < /dev/null
"""
import sys,subprocess,numpy as np
def load(p):
    w,h=map(int,subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","csv=p=0",p],capture_output=True,text=True).stdout.strip().split(","))
    return np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",p,"-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True).stdout,np.uint8).reshape(h,w,3).astype(int)
def save(x,p): subprocess.run(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{x.shape[1]}x{x.shape[0]}","-i","-",p],input=x.astype(np.uint8).tobytes(),check=True)
def coat(x): r,g,b=x[...,0],x[...,1],x[...,2]; return (r-b>38)&(r>g)&(g>b)&(r<215)&(r+g+b<520)                 # 驼色的布：红 > 绿 > 蓝，够饱和，比皮肤暗
def person(x): bg=np.median(np.concatenate([x[:,:24],x[:,-24:]],1),1)[:,None]; d=np.abs(x-bg); return (d.sum(2)>90)|(d.max(2)>45)   # 和这一行两边背景差得多的像素（地上的影子不算）
def box(m):
    ys=np.where(m.sum(1)>6)[0]; y0,y1=ys.min(),ys.max(); xs=np.where(m[y0:y0+(y1-y0)//6].any(0))[0]; return y0,y1,(xs.min()+xs.max())/2      # 头顶、脚底、头的中线
if __name__=="__main__":
    a,b,out=sys.argv[1:4]; cols=int(sys.argv[4]) if len(sys.argv)>4 else 2; A,B=load(a),load(b); H,W=A.shape[:2]; w=W//cols; wb=B.shape[1]//cols; parts=[]
    for c in range(cols):
        sa,sb=A[:,c*w:(c+1)*w],B[:,c*wb:(c+1)*wb]; ay0,ay1,ax=box(person(sa)); by0,by1,bx=box(person(sb)); k=(by1-by0)/(ay1-ay0)
        yy=np.clip(np.round(by0+(np.arange(H)-ay0)*k).astype(int),0,sb.shape[0]-1); xx=np.clip(np.round(bx+(np.arange(w)-ax)*k).astype(int),0,sb.shape[1]-1); t=sb[yy][:,xx]     # 目标对齐到我们
        ca,cb=coat(sa),coat(t); hh=ay1-ay0; ov=(sa*.35+165).clip(0,255); ov[ca&cb]=(150,150,150); ov[cb&~ca]=(225,50,40); ov[ca&~cb]=(50,110,230); parts.append(ov)
        top=lambda m:(np.where(m.sum(1)>12)[0].min()-ay0)/hh; bot=lambda m:(np.where(m.sum(1)>12)[0].max()-ay0)/hh
        print(f"第 {c+1} 栏（目标缩放 {1/k:.2f} 倍对齐）：外套上沿 我们 {100*top(ca):.1f}% / 目标 {100*top(cb):.1f}%，下摆 {100*bot(ca):.1f}% / {100*bot(cb):.1f}%（从头顶往下，占人高）；红 {100*(cb&~ca).sum()/cb.sum():.1f}% 蓝 {100*(ca&~cb).sum()/cb.sum():.1f}%（占目标外套面积）")
        print("   高度%   连袖总宽 我们/目标/差     衣身宽 我们/目标/差   （都占人高的 %）")
        for f in np.linspace(.18,.74,15):
            y=int(ay0+f*hh); r=[]
            for m in(ca,cb):
                xs=np.where(m[y-2:y+3].any(0))[0]
                if len(xs)<8: r+=[0,0]; continue
                runs=np.split(xs,np.where(np.diff(xs)>8)[0]+1); mid=min(runs,key=lambda q:abs(q.mean()-ax)); r+=[(xs.max()-xs.min())/hh,len(mid)/hh]
            print(f"   {100*f:5.0f}   {100*r[0]:6.1f} {100*r[2]:6.1f} {100*(r[0]-r[2]):+6.1f}     {100*r[1]:6.1f} {100*r[3]:6.1f} {100*(r[1]-r[3]):+6.1f}")
    save(np.concatenate(parts,1),out); print("写了",out)
