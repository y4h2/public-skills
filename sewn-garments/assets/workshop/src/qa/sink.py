# 成品 GLB 里外套陷进裤子的点数（poke_h.py 的反面）：每段动作 20 个时刻，陷进 3 mm 以上才算。blender -b --python sink.py -- x.glb
import os,sys
src=open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"poke_h.py")).read()
a=src.index("body=[q for q in parts"); b=src.index("for a in J["); c=src.index("        V=[];F=[]"); head,loop=src[:a],src[b:c]; exec(head)
pn=[q for q in parts if q[0].startswith("Pants")]; ct=[q for q in parts if q[0].startswith("Coat")]; OUT={}
body_=loop+'''
        n=0
        for q in pn:
            X=pose(q)[0]; t=q[7]; rest=q[1][:,:3]
            if "sg" not in globals():
                fn=np.cross(rest[t[:,1]]-rest[t[:,0]],rest[t[:,2]]-rest[t[:,0]]); cc=rest[t].mean(1); k=(cc[:,1]<.8)&(cc[:,0]>0); globals()["sg"]=np.sign((fn[k][:,[0,2]]*(cc[k]-cc[k].mean(0))[:,[0,2]]).sum())
            bv=BVHTree.FromPolygons(X.tolist(),t.tolist())
            for w in ct:
                Y=pose(w)[0]; u=np.unique(w[7]); u=u[Y[u,1]<.95]
                for i in u:
                    h=bv.find_nearest(Vector(Y[i]),.06)
                    if h[0] is None: continue
                    r=Vector(Y[i])-h[0]; s=r.dot(h[1])*sg
                    if s<-.003 and -s>.6*r.length: n+=1
        R.append(n)
    print("[陷]",sys.argv[-1].split("/")[-2],a["name"],"最多",max(R),"平均 %.1f"%np.mean(R),R)
'''
exec(body_)
