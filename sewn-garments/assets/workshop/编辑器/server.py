"""
衣服编辑器后台（外套 / 上衣 / 裤子）：只监听 127.0.0.1。用 Blender 自带的 Python 跑（要 numpy）。
  python3.13 -I server.py [端口=18788]
命令行（Claude 也走这里，和网页同一套参数、同一份版本记录）：
  curl -s localhost:18788/fit -H 'content-type: application/json' -d '{"mode":"full","name":"名字","p":{"coat":{"hem":100},"pants":{"pants_hemc":60},"wear":true}}'
  curl -s localhost:18788/fit -H 'content-type: application/json' -d '{"mode":"quick","g":"pants","p":{"pants":{"pants_hemc":60}}}'
  curl -s localhost:18788/state
没写的参数沿用 base（默认当前版本）。p 里是页面上看到的数（cm、°、mm）；内部换算见 params.json：显示值 = a*内部值 + b。
quick = 只把 g 这一件缝好站着试穿；full = 整身跑 待机/走/跑，出能动的成品，查穿模。wear=false 不做外套。
没改过的上衣、裤子、碰撞壳从 缓存/ 里拿，每种留最近 3 份。
"""
import sys,os,json,re,time,glob,shutil,signal,hashlib,subprocess,threading,http.server,urllib.parse,numpy as np
E=os.path.dirname(os.path.abspath(__file__)); SRC=os.path.join(os.path.dirname(E),"src"); DATA=E+"/data"; VER=E+"/版本"; RUN=E+"/.工作"; CACHE=E+"/缓存"
sys.path.insert(0,SRC); import pants_draft
PORT=int(sys.argv[1]) if len(sys.argv)>1 else 18788
B="/Applications/Blender.app/Contents/MacOS/Blender"; PY=sys.executable; CF=json.load(open(E+"/params.json")); GS=("coat","shirt","pants"); COLOR=CF["color"]
os.makedirs(VER,exist_ok=True); os.makedirs(CACHE,exist_ok=True); LOCK=threading.Lock()
ST=dict(busy=False,mode="",stage="",done=0,total=1,t0=0,error="",rest=0,restg="",cur="",id="",seam=None); PROCS=set(); STOP=False; DR={}
CLIPS=(("run",150,.06),("walk",150,.035),("idle",110,0))
SHIRT="lift=0.12 waist=0.09 hem=1.07 top=1.605 bust_dart=0.008 cuff_ratio=1.0 neck_back=0.012 collar=0.016 vest=0 panel_deg=0 pleats=11 pleat_d=0.018 skirt_mass=0.5 skirt_len=0.60 flare=24 rings=22 pin_top=0.09 sash=0.045 sash_out=0 pad_w=0.2861 pad_d=0.201 wb=1 band_off=0.0100 back_dart=0.10 front_dart=0.04 render=0".split()
PANTS="pattern=draft:straight waist=0.09 sash=0.045 wb=1 band_off=0.0100 skirt=0 leg_apose=8 settle=60 waist_shrink=0.15 cuff3d=0.05 pin_top=0.06 col_out=0.003 cinch=0 render=0".split()
class Cancel(Exception): pass
class Fail(Exception): pass
def flat(p):                                                       # 老版本里没有的参数按当时的做法补：只有外套的版本还没有定型；12-25 之前没有开衩搭叠和前襟加长，裤子是软布
    if not p: return p
    p=dict(p) if "coat" in p else dict(coat=dict(p,hold=0,hold_hem=0),wear=True); p["coat"]={"vent_lap":0,"front_drop":0,"roll_in":0,**p["coat"]}; p["pants"]={"shirt_bend":4,**p.get("pants",{})}; return p
def clean(p,base):
    o={}; base=flat(base) or {}; p=p if any(k in p for k in GS+("wear",)) else dict(coat=p)
    for g in GS:
        d={q["k"]:q["d"] for q in CF[g]}; d["color"]=COLOR[g]; d.update({k:v for k,v in base.get(g,{}).items() if k in d}); n=p.get(g) or {}
        for q in CF[g]:
            if q["k"] in n: v=float(n[q["k"]]); assert np.isfinite(v),q["k"]; d[q["k"]]=round(min(q["max"],max(q["min"],v)),4)
        if "color" in n: assert re.fullmatch(r"#[0-9a-fA-F]{6}",str(n["color"])),"color"; d["color"]=n["color"]
        o[g]=d
    c=o["coat"]; c["vent"]=max(c["vent"],162.5-c["hem"]-10+6); t=o["shirt"]; t["cuff_w"]=max(t["cuff_w"],round(20+max(0,56-t["sleeve_len"])*.55,1))      # 袖子越短，袖口要套住的胳膊越粗
    o["wear"]=bool(p.get("wear",base.get("wear",True))); return o
def inner(g,p): return {q["k"]:(p[g][q["k"]]-q["b"])/q["a"] for q in CF[g]}
def key(g,p): return g+"-"+hashlib.sha1(json.dumps({k:round(float(v),6) for k,v in inner(g,p).items() if k!="amp"},sort_keys=True).encode()).hexdigest()[:10]
rgb=lambda c:",".join("%.4f"%(int(c[i:i+2],16)/255) for i in(1,3,5))
def use(d): os.utime(d); return d
def prune():
    for g in("shirt","pants","shell"):
        for d in sorted(glob.glob(f"{CACHE}/{g}-*"),key=os.path.getmtime)[:-3]: shutil.rmtree(d)
def go(jobs):                                                       # 同时跑几件，全部成功才往下
    ps=[]
    for name,cmd,env in jobs:
        f=open(f"{RUN}/{name}.log","w"); q=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,env={**os.environ,**env},start_new_session=True,cwd="/"); PROCS.add(q); ps.append((name,q))
    bad=None
    for name,q in ps:
        q.wait(); PROCS.discard(q); t=open(f"{RUN}/{name}.log",errors="ignore").read()
        if STOP: continue
        if q.returncode or "Traceback" in t: bad=bad or (name,[l for l in t.splitlines() if "Error" in l][-1:] or [f"退出码 {q.returncode}"])
    if STOP: raise Cancel()
    if bad: raise Fail(f"{bad[0]}：{bad[1][0]}")
bl=lambda s,*a,t=5:[B,"-t",str(t),"-b","--python",f"{SRC}/{s}","--",*a]
def stage(n): ST["stage"]=n; ST["done"]+=1
def sew_job(g,p,d,quick):
    v=inner(g,p); v.pop("amp",None); a=[f"{k}={x:.5f}" for k,x in v.items()]+(["forearm=1"] if v.get("sleeve_len",0)>.26 else []); os.makedirs(d,exist_ok=True)
    return (f"sew_{g}",bl("look.py",f"glb={DATA}/m_sim.glb",*(SHIRT if g=="shirt" else PANTS),*a,"out="+d,"both="+("2" if quick else "1"),t=8),{})
def seam(log,pat):
    m=re.findall(pat,open(f"{RUN}/{log}.log").read()); return float(m[-1]) if m else None
def shell(kd,out):                                                  # 里面两件的外表面 → 外套的碰撞壳
    os.makedirs(out); go([(f"col_{c}",bl("coat.py","stage=col",f"clip={c}",f"frames={n}",f"speed={sp}","inner1="+kd["shirt"],"inner2="+kd["pants"],"out="+out),{}) for c,n,sp in CLIPS])
def draft(g,npz,p): DR[g]=npz; ST["restg"]=g; ST["restp"]=p; ST["rest"]=time.time()
def coat_sew(p,kd,sh,C):
    v=inner("coat",p); a=[f"{k}={x:.5f}" for k,x in v.items() if k not in("pad","bend","canvas","mass","bdamp","ten","hold","hold_hem","close")]; com=[f"close={round(v['close'])}","col_dir="+C,"inner1="+kd["shirt"],"inner2="+kd["pants"],"out="+C]
    go([("pad",[PY,"-I",SRC+"/pad.py",sh,C,f"{v['pad']:.4f}",f"{v['sp_x']+.006:.4f}"],{})])
    go([("sew",bl("coat.py","stage=sew",*com,"settle=60","dz=.07","render=0","mass=.5",f"bend={min(60,v['bend']):.1f}",*a,t=8),{})]); ST["seam"]=seam("sew",r"f60 缝口 中位 [\d.]+ 最大 ([\d.]+)")
    shutil.copy(C+"/rest.npz",DATA+"/draft_coat.npz"); draft("coat",DATA+"/draft_coat.npz",p); return v,com
def have(p): return {g:f"{CACHE}/{key(g,p)}" for g in("shirt","pants")}
def quick(g,p,base):
    if g!="coat":
        stage("画裁片、缝合"); d=RUN+"/q"; go([sew_job(g,p,d,True)]); ST["seam"]=seam("sew_"+g,r"seam gap median=[\d.]+cm max=([\d.]+)cm") if g=="shirt" else None; f=f"{DATA}/draft_{g}.npz"; shutil.copy(d+"/rest.npz",f); return draft(g,f,p)
    kd=have(p); sh=f"{CACHE}/shell-{key('shirt',p)[6:]}-{key('pants',p)[6:]}"
    if not os.path.isdir(sh):                                       # 里面的衣服改了但还没做：先套在上次做好的那身外面
        c=sorted(glob.glob(CACHE+"/shell-*"),key=os.path.getmtime); assert c,"还没有做好的里层，先点一次「做成能动的」"; sh=c[-1]; a,b=os.path.basename(sh).split("-")[1:]; kd=dict(shirt=f"{CACHE}/shirt-{a}",pants=f"{CACHE}/pants-{b}"); ST["note"]="里面穿的还是上次做好的那身"
    stage("垫肩、画裁片、缝合"); os.makedirs(RUN+"/c"); coat_sew(p,{g:use(d) for g,d in kd.items()},use(sh),RUN+"/c")
def full(p,name,vid):
    C,K=RUN+"/c",RUN+"/nb"; os.makedirs(C); os.makedirs(K); kd=have(p); miss=[g for g in kd if not os.path.isdir(kd[g])]; sh=f"{CACHE}/shell-{key('shirt',p)[6:]}-{key('pants',p)[6:]}"; newsh=p["wear"] and not os.path.isdir(sh); ST["total"]=2*bool(miss)+(1 if newsh else 0)+(3 if p["wear"] else 1)+2
    if miss:
        T={g:f"{RUN}/{g}" for g in miss}; stage("缝"+"、".join(dict(shirt="上衣",pants="裤子")[g] for g in miss)); go([sew_job(g,p,T[g],False) for g in miss]); ST["seam"]=seam("sew_shirt",r"seam gap median=[\d.]+cm max=([\d.]+)cm") if "shirt" in miss else None
        stage("里层：待机、走、跑"); go([(f"sim_{g}_{c}",[B,"-t","3" if len(miss)>1 else "5","-b",T[g]+"/sewn_garment.blend","--python",SRC+"/dump.py","--",c,str(n),str(sp),T[g]],{"DROP":"Skirt"}) for g in miss for c,n,sp in CLIPS])
        for g in miss: os.rename(T[g],kd[g])
    for d in kd.values(): use(d)
    if newsh: stage("算里层外形"); shell(kd,RUN+"/shell"); os.rename(RUN+"/shell",sh)
    for i,g in((1,"shirt"),(2,"pants")): os.symlink(kd[g],K+str(i))
    G=json.dumps(dict(n=16,amp=inner("pants",p)["amp"],len=.06,front=.2)); open(K+"/gather.json","w").write(G)
    tex=("tex_in",[B,"-t","3","-b",kd["pants"]+"/sewn_rest.blend","--python",SRC+"/tex_C.py","--",K,E],{"SHIRT_RGB":rgb(p["shirt"]["color"]),"JEAN_RGB":rgb(p["pants"]["color"])}); mg=("merge",[PY,"-I",SRC+"/merge_C.py",K],{}); wb={"WB":"1"}; O=K
    if p["wear"]:
        O=RUN+"/k"; os.makedirs(O); use(sh); stage("垫肩、画外套裁片、缝合"); v,com=coat_sew(p,kd,sh,C); cloth=[f"{k}={v[k]:.4f}" for k in("bend","canvas","mass","bdamp","ten","hold","hold_hem")]+["fric=0.05","hands=0"]
        stage("外套：待机、走、跑"); go([(f"sim_{c}",bl("coat.py","stage=sim",f"clip={c}",f"frames={n}",f"speed={sp}",*com,*cloth),{}) for c,n,sp in CLIPS]+[("tex",[PY,"-I",SRC+"/tex_D.py",C,O],{"COAT_RGB":rgb(p["coat"]["color"])}),tex,mg])
        for f in os.listdir(K):
            if f.startswith("C_") or f=="gather.json": shutil.copy(f"{K}/{f}",O)
        stage("装领子、扣子、里衬"); go([(f"post_{c}",bl("coat_post.py",C,K,O,c),{}) for c in("run","walk","idle")]); go([("prep",[PY,"-I",SRC+"/prep.py",O],wb)]); go([("in",bl("coat_in.py",O),{})])
    else: stage("合成一身、画贴图"); go([tex,mg]); go([("prep",[PY,"-I",SRC+"/prep.py",O],wb)])
    stage("算骨骼动画"); th={"OPENBLAS_NUM_THREADS":"3","VECLIB_MAXIMUM_THREADS":"3"}; go([("ssdr_"+g,[PY,"-I",SRC+"/ssdr.py",g,str(n),O],th) for g,n in(("Coat",120),("Pants",56),("Shirt",48),("Sash",4)) if g!="Coat" or p["wear"]])
    if p["wear"]: go([("share",[PY,"-I",SRC+"/share.py",O],{})])
    stage("打包、查穿模"); cfg=json.load(open(SRC+"/nD.json")); cfg["base"]=os.path.dirname(E)+"/people/m_show.glb"; h=cfg["hide"]; s=inner("shirt",p); h["leg"][0]=round(inner("pants",p)["pants_hem"]+.16,3)
    if p["wear"]: cfg["under"]=1
    else:
        cfg["parts"]={k:v for k,v in cfg["parts"].items() if k in("Shirt","Pants","Sash")}; cfg["parts"]["Shirt"].pop("ao",None); cfg["parts"]["Pants"].pop("ao",None); h.pop("arm")
    if s["sleeve_len"]>.30: h["arm0"]=round(s["sp_x"]+s["sleeve_len"]-.10,3)      # 长袖盖住的胳膊不画
    json.dump(cfg,open(RUN+"/cfg.json","w")); G=RUN+"/coat.glb"; go([("build",[PY,"-I",SRC+"/build.py",G,O,RUN+"/cfg.json"],wb)])
    ms=("body","coat") if p["wear"] else ("body",); go([("poke_"+m,bl("poke_h.py",G,t=4),{"MODE":m}) for m in ms]); chk={m:{c:int(n) for c,n in re.findall(r" (idle|walk|run) 最多 (\d+)",open(f"{RUN}/poke_{m}.log").read())} for m in ms}
    d=f"{VER}/{vid}"; os.makedirs(d); shutil.move(G,d+"/coat.glb"); json.dump(dict(id=vid,name=name,time=int(time.time()),p=p,check=chk,seam=ST.get("seam"),sec=round(time.time()-ST["t0"])),open(d+"/info.json","w"),ensure_ascii=False,indent=1); ST["cur"]=vid; prune()
def fit(p,mode,g,name,vid):
    global STOP
    try:
        shutil.rmtree(RUN,ignore_errors=True); os.makedirs(RUN)
        if mode=="quick": quick(g,p,None)
        else: full(p,name,vid)
    except Cancel: ST["error"]="已取消"
    except Exception as e: ST["error"]=str(e) or repr(e)
    finally: ST["busy"]=False; ST["stage"]=""; ST["sec"]=round(time.time()-ST["t0"]); STOP=False
_PM={}
def pants_pattern(q):                                               # 裤子版图：和裁片用同一个函数（pants_draft.shape），量身数据是缝合时存下来的
    if not _PM: _PM.update(np.load(DATA+"/pants_measure.npz"))
    m=_PM; w=pants_draft.V3; v={x["k"]:min(x["max"],max(x["min"],float(q[x["k"]]))) for x in CF["pants"]}; v={x["k"]:(v[x["k"]]-x["b"])/x["a"] for x in CF["pants"]}
    D=pants_draft.shape(m["P"].astype(float),w(m["k"]),w(m["a"]),w(m["hips"]),float(m["zw"]),float(m["hb"]),m["prof"],v["pants_hem"],pants_draft.table_env(float(m["z0"]),m["R"]),(v["pants_hemc"],v["pants_ease"],v["pants_thigh"],v["pants_knee"]),say=lambda *a:0); o=pants_draft.outline(D)
    at=lambda z:min(range(len(D.rows)),key=lambda i:abs(D.rows[i]-z)); ix=dict(top=0,hip=at(D.zh),crotch=D.ic,knee=at(D.k_.z),hem=len(D.rows)-1); g=lambda i:round(200*(o["F"]["w"][i]+o["B"]["w"][i]),1)
    r=lambda P:[[round(x,5),round(y,5)] for x,y in P]
    return dict(F={k:r(o["F"][k]) for k in("side","inner")},B={k:r(o["B"][k]) for k in("side","inner")},ix=ix,size=dict(臀围=g(ix["hip"]),横裆围=g(ix["crotch"])/2,膝围=g(ix["knee"])/2,脚口围=g(ix["hem"])/2,内长=round(100*(D.zc-D.rows[-1]),1)))
def versions():
    o=[]
    for d in os.listdir(VER):
        try: v=json.load(open(f"{VER}/{d}/info.json")); v["p"]=clean({},v["p"]); o.append(v)
        except OSError: pass
    return sorted(o,key=lambda x:-x["time"])
def binmesh():                                                       # 站姿草样：g 这一件是新缝的，另外两件用做好的（外套只在试外套时穿上）
    g=ST["restg"]; p=ST["restp"]; kd=have(p); c=sorted(glob.glob(CACHE+"/shell-*"),key=os.path.getmtime)[-1]; a,b=os.path.basename(c).split("-")[1:]; alt=dict(shirt=f"{CACHE}/shirt-{a}",pants=f"{CACHE}/pants-{b}"); L=[]; tt=lambda z:(z["X"],z["tri"])
    for n in("shirt","pants"):
        if n==g: L.append((n,*tt(np.load(DR[g])))); continue
        d=kd[n] if os.path.isdir(kd[n]) else alt[n]; L.append((n,*tt(np.load(d+"/rest.npz"))))
    if g=="coat": L.append(("coat",*tt(np.load(DR[g]))))
    q=np.load(c+"/col_run.npz"); X=q["X"][0]; t=q["tri"]; m=X[t].mean(1); t=t[~((m[:,2]>.12)&(m[:,2]<1.64)&(abs(m[:,0])<.33))]; L.append(("body",X,t))      # 假人只留头、手、脚，被衣服盖住的不画
    h=json.dumps([[n,len(x),len(t)] for n,x,t in L]).encode(); h+=b" "*(-len(h)%4)
    return np.uint32(len(h)).tobytes()+h+b"".join(np.stack([x[:,0],x[:,2],-x[:,1]],1).astype("<f4").tobytes()+t.astype("<u4").tobytes() for _,x,t in L)
class H(http.server.BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(s,*a): pass
    def out(s,b,t="application/json; charset=utf-8",code=200,cache="no-store"):
        if not isinstance(b,bytes): b=json.dumps(b,ensure_ascii=False).encode()
        s.send_response(code); s.send_header("content-type",t); s.send_header("content-length",str(len(b))); s.send_header("cache-control",cache); s.end_headers()
        if s.command!="HEAD": s.wfile.write(b)
    def do_GET(s):
        p=urllib.parse.unquote(urllib.parse.urlparse(s.path).path)
        try:
            if p=="/": return s.out(open(E+"/index.html","rb").read(),"text/html; charset=utf-8")
            if p=="/params": return s.out(CF)
            if p=="/state": return s.out({**{k:v for k,v in ST.items() if k!="restp"},"now":time.time(),"versions":versions()})
            if p=="/pants":
                try: return s.out(pants_pattern(dict(urllib.parse.parse_qsl(urllib.parse.urlparse(s.path).query))))
                except (KeyError,ValueError) as e: return s.out(dict(error=f"参数不对：{e}"),code=400)
            if p=="/rest.bin": return s.out(binmesh(),"application/octet-stream")
            m=re.fullmatch(r"/v/([\w-]+)\.glb",p,re.A)
            if m: return s.out(open(f"{VER}/{m[1]}/coat.glb","rb").read(),"model/gltf-binary",cache="max-age=31536000, immutable")
            m=re.fullmatch(r"/vendor/([\w.]+\.js)",p,re.A)
            if m: return s.out(open(f"{E}/vendor/{m[1]}","rb").read(),"text/javascript",cache="max-age=86400")
        except FileNotFoundError: pass
        except (BrokenPipeError,ConnectionResetError): return
        except Exception as e: return s.out(dict(error=repr(e)),code=500)
        s.out(dict(error="没有这个"),code=404)
    do_HEAD=do_GET
    def do_POST(s):
        global STOP
        n=int(s.headers.get("content-length") or 0); raw=s.rfile.read(min(n,65536))
        if "application/json" not in (s.headers.get("content-type") or ""): return s.out(dict(error="要 application/json"),code=415)   # 别的网站没法偷偷发
        try: q=json.loads(raw or b"{}"); assert isinstance(q,dict)
        except Exception: return s.out(dict(error="JSON 不对"),code=400)
        if s.path=="/cancel":
            if ST["busy"]:
                STOP=True
                for x in list(PROCS):
                    try: os.killpg(x.pid,signal.SIGTERM)
                    except ProcessLookupError: pass
            return s.out(dict(ok=True))
        if s.path!="/fit": return s.out(dict(error="没有这个"),code=404)
        with LOCK:
            if ST["busy"]: return s.out(dict(error="上一次还在跑"),code=409)
            try: V={v["id"]:v for v in versions()}; b=V.get(q.get("base") or ST["cur"]); p=clean(q.get("p") or {},b and b["p"])
            except Exception as e: return s.out(dict(error=f"参数不对：{e}"),code=400)
            mode="full" if q.get("mode")=="full" else "quick"; g=q.get("g") if q.get("g") in GS else "coat"; vid=time.strftime("%m%d-%H%M%S"); name=str(q.get("name") or "").strip()[:40] or "未命名"
            ST.update(busy=True,mode=mode,note="",seam=None,stage="准备",done=0,total=1,t0=time.time(),error="",id=vid); threading.Thread(target=fit,args=(p,mode,g,name,vid),daemon=True).start()
        s.out(dict(ok=True,id=vid,p=p))
if __name__=="__main__":
    v=versions(); ST["cur"]=v[0]["id"] if v else ""; print("衣服编辑器 http://127.0.0.1:%d/"%PORT,flush=True); http.server.ThreadingHTTPServer(("127.0.0.1",PORT),H).serve_forever()
