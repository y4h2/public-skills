# 版型介绍视频的右半边：几段并行录。zsh lookbook.sh <网页目录> <帧目录> '<[["look",帧数,起角,止角,"walk"],…]>' <底色>
W=${1:a}; O=${2:a}; rm -rf $O; mkdir -p $O; N=$(python3 -c "import json,sys;print(len(json.loads(sys.argv[1])))" "$3")
one(){ local J=$(mktemp).js; cat > $J <<JS
const http=await import("node:http"),fs=await import("node:fs/promises");const S=$2,I=$1;let at=0;for(let k=0;k<I;k++)at+=S[k][1];const[l,n,a,b,c]=S[I];
const srv=http.createServer(async(q,r)=>{try{const p=q.url==="/"?"index.html":q.url.slice(1);const d=await fs.readFile("$W/"+p);r.writeHead(200,{"content-type":p.endsWith("html")?"text/html; charset=utf-8":"model/gltf-binary"});r.end(d)}catch{r.writeHead(404);r.end()}});await new Promise(r=>srv.listen(0,"127.0.0.1",r));
const task=await createTaskSpace("lookbook $$ "+I),page=task.page("p1");
try{await page.goto("http://127.0.0.1:"+srv.address().port+"/");await page.waitForFunction(()=>window.__done===true,undefined,{timeout:60000});await page.evaluate(async([l,c])=>{const t=window.__t;t.manual();t.size(720,900);t.setClip(c);await t.setLook(l);for(let k=0;k<30;k++)t.shot(1/30)},[l,c]);
for(let k=0;k<n;k++){const u=await page.evaluate(x=>{const t=window.__t;t.oc.target.set(0,.93,0);t.view(x,3.45,1.15);return t.rec(1/30)},a+(b-a)*k/n);await fs.writeFile("$O/f"+String(at+k).padStart(4,"0")+".jpg",Buffer.from(u.split(",")[1],"base64"))}
}finally{await task.finish({keep:[]});srv.close()}
JS
ego-browser nodejs < $J 2>&1 | grep -iE "error|timed"; rm -f $J; }
for ((i=0;i<N;i++)); do one $i "$3" & (( i%3==2 )) && wait; done; wait; ls $O | wc -l
