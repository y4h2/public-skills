# 量原画：正面人台 → 尺寸表（比例，和体型无关）。ruler.py 原图rgb目录 输出json
import numpy as np,json,sys
S,OUT=sys.argv[1:3]; R={}
def load(k,w,h,x0,x1):
    a=np.fromfile(f"{S}/{k}.rgb",np.uint8).reshape(h,w,3)[:,x0:x1].astype(int); bg=(a[:,:4].mean(1)+a[:,-4:].mean(1))/2; return a,abs(a-bg[:,None]).max(-1)>22
def main_run(row,cx):       # 穿过中线附近的那一段（小洞并掉）
    d=np.diff(np.r_[0,row.astype(int),0]); r=[[s,e] for s,e in zip(np.where(d==1)[0],np.where(d==-1)[0])]; o=[]
    for q in r:
        if o and q[0]-o[-1][1]<10: o[-1][1]=q[1]
        else: o.append(q)
    return min(o,key=lambda q:0 if q[0]<=cx<=q[1] else min(abs(q[0]-cx),abs(q[1]-cx)))
def skirt(k,dim,xs,belt,rows):
    a,m=load(k,*dim,*xs); r=np.where(m.sum(1)>8)[0]; top,sole=int(r[0]),int(r[-1]); cx=int(np.median(np.where(m[top+30])[0])); c=a[:,cx-30:cx-18].mean(1)
    b=[y for y in range(*rows) if belt(c[y])]; b0,b1=b[0],b[-1]; mid=(b0+b1)/2; w=lambda y:(lambda q:q[1]-q[0])(main_run(m[y],cx))
    W=np.median([w(y) for y in range(b0+3,b1-2)]); ws=[(y,w(y)) for y in range(b1+20,sole-100)]
    drop=next(y for y,q in ws if y>b1+150 and w(y+6)<.93*max(z for _,z in ws if _<=y)); hem=next(y for y in range(drop,sole) if w(y)<.45*w(drop-5)) if 0 else drop+int(.012*(sole-top))
    s=[(y,w(y)) for y in range(b1+30,drop-4,4)]; k_=np.polyfit([p[0]-b1 for p in s],[p[1]/2 for p in s],1)
    return dict(人高px=sole-top,腰带行=[b0,b1],腰宽px=float(W),裙摆行=hem,裙摆宽px=int(w(drop-3)),腰带高_比腰宽=(b1-b0+1)/W,裙长_比腰到脚底=(hem-mid)/(sole-mid),裙侧斜率=float(k_[0]),裙侧直不直_mm每米=float(np.std([p[1]/2-np.polyval(k_,p[0]-b1) for p in s])/(drop-b1)*1000),腰宽_比人高=W/(sole-top),中线=cx+xs[0],顶=top,底=sole,裙中段宽_比腰宽=w(int(b1+.3*(drop-b1)))/W,裙摆宽_比腰宽=w(drop-3)/W)
R["国风"]=skirt("A_guofeng",(1536,1024),(150,720),lambda c:c[0]-c[2]>70 and c[0]>150,(290,345))
R["学院风"]=skirt("B_preppy",(1024,1536),(0,500),lambda c:c[0]-c[2]>18 and c[0]<125,(490,550))
# 裙门：金线的位置
a,m=load("A_guofeng",1536,1024,150,720); g=R["国风"]; cx=g["中线"]-150
def gold(y):
    q=a[y-2:y+3].mean(0); f=(q[:,0]-q[:,2]>28)&(q[:,0]>85); i=np.where(f)[0]; l=i[(i<cx-25)&(i>cx-90)]; r=i[(i>cx+25)&(i<cx+90)]; return (np.median(r)-np.median(l)) if len(l) and len(r) else np.nan
g["裙门上宽_比腰宽"]=float(np.nanmedian([gold(y) for y in range(335,365)])/g["腰宽px"]); g["裙门下宽_比腰宽"]=float(np.nanmedian([gold(y) for y in range(520,560)])/g["腰宽px"])
# 袖子：肩点→袖口外角 / 肩点→手腕（肩点、手腕在图上点出来，两张图手臂占人高都是 0.27，互相印证）
def sleeve(k,sh,co,ci,wr): L=np.hypot(wr[0]-sh[0],wr[1]-sh[1]); R[k].update(袖长_比臂长=np.hypot(co[0]-sh[0],co[1]-sh[1])/L,袖口宽_比臂长=np.hypot(co[0]-ci[0],co[1]-ci[1])/L,点={"肩":sh,"袖口外":co,"袖口内":ci,"腕":wr})
sleeve("国风",(533,172),(612,322),(541,349),(650,420)); sleeve("学院风",(368,264),(445,402),(376,462),(466,645))
# 牛仔裤
a,m=load("C_street",1536,1024,80,760); r=np.where(m.sum(1)>8)[0]; cx=416-80; w=lambda y:(lambda q:q[1]-q[0])(main_run(m[y],cx)); top,sole=int(r[0]),int(r[-1]); y0=370; W=w(388); hip=max((w(y),y) for y in range(450,530)); leg=lambda y:(lambda q:q[1]-q[0])(main_run(m[y],cx+60))
R["街头"]=dict(人高px=sole-top,腰宽px=int(W),裤腰行=y0,顶=top,底=sole,中线=416,臀宽_比腰宽=hip[0]/W,臀位_比腰到脚底=(hip[1]-y0)/(sole-y0),裆位_比腰到脚底=(533-y0)/(sole-y0),腿宽上_比腰宽=leg(560)/W,腿宽膝_比腰宽=leg(730)/W,裤脚宽_比腰宽=leg(935)/W,翻边高_比腰宽=33/W,裤长_比腰到脚底=(956-y0)/(sole-y0),裤腰高_比腰宽=27/W)
sh=(505,165)
R["街头"].update(袖长_比臂长=float(np.hypot(556-505,262-165)/272))
json.dump(R,open(OUT,"w"),ensure_ascii=False,indent=1)
for k,v in R.items(): print(k,{a:(round(b,3) if isinstance(b,float) else b) for a,b in v.items()})
