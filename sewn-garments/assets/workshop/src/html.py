import base64,sys
import os;D=os.path.dirname(os.path.abspath(sys.argv[0]))+"/";LK=dict(x.split("=") for x in sys.argv[2:]);N=D+"../编辑器/vendor/"
b=lambda p:base64.b64encode(open(p,"rb").read()).decode()
u=lambda s:"data:text/javascript;base64,"+base64.b64encode(s.encode()).decode()
g=open(N+"GLTFLoader.js").read().replace("'./BufferGeometryUtils.js'","'bgu'")
import json
im=json.dumps({"imports":{"three":"data:text/javascript;base64,"+b(N+"three.module.min.js"),"bgu":u(open(N+"BufferGeometryUtils.js").read()),"gltfloader":u(g),"roomenv":u(open(N+"RoomEnvironment.js").read()),"orbit":u(open(N+"OrbitControls.js").read())}})
open(sys.argv[1],"w").write(f'''<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>衣服网页预览</title>
<style>html,body{{margin:0;height:100%;overflow:hidden;background:#d9dde2;font:15px -apple-system,"PingFang SC",sans-serif}}canvas{{display:block;touch-action:none}}
#top{{position:fixed;top:max(14px,env(safe-area-inset-top));left:0;right:0;display:flex;gap:8px;justify-content:center;flex-wrap:wrap}}#bar{{position:fixed;left:0;right:0;bottom:max(16px,env(safe-area-inset-bottom));display:flex;gap:8px;justify-content:center;flex-wrap:wrap;padding:0 12px}}
button{{font:inherit;border:0;border-radius:10px;padding:10px 16px;background:#fff;color:#222;cursor:pointer}}button.on{{background:#22324a;color:#fff}}button:disabled{{opacity:.4;cursor:default}}
</style></head><body{(' data-studio="'+os.environ['STUDIO']+'"') if os.environ.get('STUDIO') else ''}>
<div id="top">{"".join(f'<button data-l="{k}">{v}</button>' for k,v in LK.items())}</div>
<div id="bar"><button data-c="idle">待机</button><button data-c="walk">走</button><button data-c="run">跑</button><button id="pp">暂停</button></div>
<script type="application/json" id="looks">{json.dumps(LK)}</script>{"".join(f'<script type="application/octet-stream" id="glb-{k}">{b(D+"../web/"+k+".glb")}</script>' for k in LK if not os.environ.get("EXT"))}
<script type="importmap">{im}</script><script type="module">{open(D+"app.js").read()}</script></body></html>''')
