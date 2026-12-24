# 需要 numpy 和 ffmpeg。没有 numpy 时可以用 Blender 自带的 python。
# 从分束图（每束一个纯色、深色描边）量出每束的中线和宽度。用法：locks.py 图.png 输出.json   坐标按 1024 画布
import sys,json,subprocess,numpy as np
from collections import deque
src,out=sys.argv[1:3]; N=512
a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',src,'-vf',f'scale={N}:{N}:flags=area','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,check=True).stdout,np.uint8).reshape(N,N,3).astype(int)
mx,mn=a.max(2),a.min(2); ok=(mx-mn>70)&(mx>95)
lab=np.zeros((N,N),int); regs=[]
def nb(y,x):
    for dy,dx in ((0,1),(1,0),(0,-1),(-1,0)):
        v,u=y+dy,x+dx
        if 0<=v<N and 0<=u<N: yield v,u
for y in range(N):
    for x in range(N):
        if ok[y,x] and not lab[y,x]:
            i=len(regs)+1; q=deque([(y,x)]); lab[y,x]=i; px=[]
            while q:
                p=q.popleft(); px.append(p)
                for r in nb(*p):
                    if ok[r] and not lab[r] and abs(a[r]-a[p]).sum()<40: lab[r]=i; q.append(r)
            regs.append(px)
def bfs(S,s):
    d={s:0}; q=deque([s]); last=s
    while q:
        y,x=last=q.popleft()
        for dy in (-1,0,1):
            for dx in (-1,0,1):
                r=(y+dy,x+dx)
                if r in S and r not in d: d[r]=d[last]+1; q.append(r)
    return d,last
res=[]
for px in regs:
    if len(px)<60: continue
    S=set(px); _,e=bfs(S,px[0]); d,f=bfs(S,e); L=max(d.values())
    n=max(4,min(14,L//14)); bins=[[] for _ in range(n)]
    for p,v in d.items(): bins[min(n-1,v*n//(L+1))].append(p)
    mid=[np.mean(b,0) for b in bins]; line=[e]+[tuple(m) for m in mid]+[f]
    arc=sum(np.hypot(*(np.array(line[i+1])-np.array(line[i]))) for i in range(len(line)-1))
    c=np.median(a[tuple(np.array(px).T)],0).astype(int)
    seg=[np.linalg.norm(np.array(line[i+2])-np.array(line[i]))/2 for i in range(n)]
    res.append(dict(id=len(res),rgb=c.tolist(),area=len(px)*4,len=round(arc*2),line=[[round(p[1]*2),round(p[0]*2)] for p in line],w=[round(len(b)/max(1,s)*1.0) for b,s in zip(bins,seg)]))
json.dump(res,open(out,'w'))
