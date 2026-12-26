# 版型介绍版面：PY -I panel.py <输出.html> <底色> "目录|标题|小字" …     每个一屏 720x900，裁片同一比例（1 米 = 350 px）
import sys,json,base64
K=350; h=f"<meta charset=utf-8><style>body{{margin:0;background:{sys.argv[2]}}}section{{width:720px;height:900px;position:relative;display:flex;flex-direction:column;justify-content:center;gap:26px;overflow:hidden;padding-top:70px;box-sizing:border-box}}.r{{display:flex;justify-content:center;gap:12px;align-items:flex-start}}img{{filter:drop-shadow(0 3px 5px #2a201838);display:block}}h1{{position:absolute;left:44px;top:38px;margin:0;font:400 38px 'Didot','Bodoni 72',Georgia,serif;color:#2a2420}}p{{position:absolute;left:46px;top:92px;margin:0;font:400 18px 'Avenir Next',sans-serif;letter-spacing:.02em;color:#6b6055}}</style>"
for a in sys.argv[3:]:
    d,t,s=a.split("|"); P=json.load(open(d+"/pieces.json")); b=lambda p:f"<img style='width:{p['w']*K:.0f}px;height:{p['h']*K:.0f}px' src='data:image/png;base64,{base64.b64encode(open(d+'/'+p['file'],'rb').read()).decode()}'>"
    big=[p for p in P if p["part"]=="Skirt" or (p["part"]=="Coat" and p["h"]*1.0>.6)]; big=P[:3] if P[0]["part"]=="Coat" else big; rest=[p for p in P if p not in big]; rest.sort(key=lambda p:-p["h"]*p["w"]); rows=[big] if big else []
    if P[0]["part"]=="Pants": rows=[rest]
    elif rest: rows.append(rest) if sum(p["w"] for p in rest)*K<660 else rows.extend([rest[:2],rest[2:]])
    h+=f"<section><h1>{t}</h1><p>{s}</p>"+"".join("<div class=r>"+"".join(map(b,r))+"</div>" for r in rows)+"</section>"
open(sys.argv[1],"w").write(h)
