# 把某个编辑器版本换成试看页，并录转圈视频（待机→走→跑→近看）。zsh video.sh 版本id [名字=试看]   → 名字/index.html（单文件网页）、名字.mp4
cd ${0:a:h}/../..; L=$PWD; N=${2:-试看}; T=$(mktemp -d); mkdir -p $N web; cp "编辑器/版本/$1/coat.glb" web/nD.glb
/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13 -I "$L/src/html.py" $T/page.html nD=$N | tail -1
cat > $T/v.js <<JS
const http=await import("node:http"),fs=await import("node:fs/promises"),S="$T/";
const srv=http.createServer(async(q,r)=>{r.writeHead(200,{"content-type":"text/html; charset=utf-8"});r.end(await fs.readFile(S+"page.html"))});await new Promise(r=>srv.listen(0,"127.0.0.1",r));
const task=await createTaskSpace("coat video"),page=task.page("p1");
try{await page.goto("http://127.0.0.1:"+srv.address().port+"/");await page.waitForFunction(()=>window.__done===true,undefined,{timeout:60000});
const err=await page.evaluate(()=>window.__error||null);if(err)throw new Error(err);
await page.evaluate(async()=>{const t=window.__t;t.manual();await t.setLook("nD");t.size(720,900)});let i=0;
const run=async(clip,n,a0,a1,r,h,ty)=>{for(let k=0;k<n;k++){const u=await page.evaluate(({clip,k,n,a0,a1,r,h,ty})=>{const t=window.__t;if(k==0)t.setClip(clip);t.oc.target.set(0,ty,0);t.view(a0+(a1-a0)*k/n,r,h);return t.rec(1/30)},{clip,k,n,a0,a1,r,h,ty});await fs.writeFile(S+"f"+String(i++).padStart(4,"0")+".jpg",Buffer.from(u.split(",")[1],"base64"))}};
await run("idle",60,120,200,3.3,1.15,.93);await run("walk",80,200,320,3.3,1.15,.93);await run("run",90,100,240,3.3,1.15,.93);await run("idle",40,330,390,1.9,1.3,1.15);
}finally{await task.finish({keep:[]});srv.close()}
JS
ego-browser nodejs < $T/v.js 2>&1 | grep -i error; ffmpeg -y -loglevel error -framerate 30 -i $T/f%04d.jpg -c:v libx264 -pix_fmt yuv420p -crf 20 -movflags +faststart $T/v.mp4 && cp $T/v.mp4 $N.mp4 && cp $T/page.html $N/index.html; echo "视频帧 $(ls $T/f*.jpg | wc -l)"
