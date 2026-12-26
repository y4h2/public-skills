# 直接给 web/ 里的几个 GLB 拍同样的几张。SHOTS='[["idle",5,0],…]'（动作、第几帧、角度） zsh glb_shots.sh 输出.png 名1 名2 …   一行一个
D=${0:a:h:h}; O=${1:a}; shift; T=$(mktemp -d); A=(); for k in $@; do A+=("$k=$k"); done; /Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13 -I $D/html.py $T/p.html $A > /dev/null
S=${SHOTS:-'[["idle",5,0],["idle",5,180],["walk",20,140],["run",15,215]]'}; cat > $T/a.js <<JS
const http=await import("node:http"),fs=await import("node:fs/promises");const h=await fs.readFile("$T/p.html");const srv=http.createServer((q,r)=>{r.writeHead(200,{"content-type":"text/html; charset=utf-8"});r.end(h)});await new Promise(r=>srv.listen(0,"127.0.0.1",r));
const task=await createTaskSpace("glb shots $$"),page=task.page("p1");
try{await page.goto("http://127.0.0.1:"+srv.address().port+"/");await page.waitForFunction(()=>window.__done===true,undefined,{timeout:60000});const e=await page.evaluate(()=>window.__error||null);if(e)throw new Error(e);let i=100;
for(const l of "$*".split(" ")){await page.evaluate(async l=>{const t=window.__t;t.manual();await t.setLook(l);t.size(${WH:-480,620})},l);for(const[c,n,a]of $S){const u=await page.evaluate(([c,n,a])=>{const t=window.__t;t.setClip(c);for(let k=0;k<n+12;k++)t.shot(1/30);t.oc.target.set(0,${H:-.93},0);t.view(a,${D_:-3.3},${H:-.93}+.2);return t.rec(0)},[c,n,a]);await fs.writeFile("$T/s"+(i++)+".jpg",Buffer.from(u.split(",")[1],"base64"))}}
}finally{await task.finish({keep:[]});srv.close()}
JS
ego-browser nodejs < $T/a.js 2>&1 | grep -iE "error|timed"; n=$(ls $T/s*.jpg | wc -l); ffmpeg -y -loglevel error -pattern_type glob -i "$T/s*.jpg" -vf "tile=$((n/$#))x$#" -frames:v 1 $O; rm -rf $T
