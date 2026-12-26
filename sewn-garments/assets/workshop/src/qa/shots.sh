# 从编辑器里给某个版本拍下摆特写。SHOTS='[["idle",0.5,180],…]'（动作、时刻 0–1、角度）H=看的高度 D=距离  EDIT=编辑器地址  zsh shots.sh 输出.png 版本id [每行几张=5]
out=${1:a}; id=$2; col=${3:-5}; T=$(mktemp -d); cat > $T/a.js <<JS
const task=await createTaskSpace("coat shots"),page=task.page("p1");
try{
  await page.goto("${EDIT:-http://127.0.0.1:18788/}");
  await page.waitForFunction(()=>window.__done===true&&!!window.__ed.act,undefined,{timeout:60000});
  await page.evaluate(()=>{document.querySelector('#side').style.display='none';document.querySelector('#v2')&&(document.querySelector('#v2').style.display='none');document.querySelector('#bar').style.display='none';document.body.style.gridTemplateColumns='1fr 0 0';window.dispatchEvent(new Event('resize'))});
  await page.evaluate(id=>{const s=document.querySelector('#vers');window.__w=window.__ed.act;s.value=id;s.dispatchEvent(new Event('change'))},"$id");
  await page.waitForFunction(()=>window.__ed.act&&window.__ed.act!==window.__w,undefined,{timeout:30000}).catch(()=>{});
  await page.evaluate(()=>{window.__ed.tab('coat',true);window.__ed.wear(true)});
  let k=100;for(const[c,t,deg]of $SHOTS){
    await page.evaluate(([c,t,deg])=>{const e=window.__ed;e.setClip(c);const a=e.act;a.mx.timeScale=0;for(const k in a.a){a.a[k].paused=false;a.a[k].time=t*a.a[k].getClip().duration}const r=deg*Math.PI/180,h=${H:-.6},d=${D:-2.2};e.oc.target.set(0,h,0);e.cam.position.set(Math.sin(r)*d,h+.15,Math.cos(r)*d);e.oc.update();window.__n=0;setTimeout(()=>window.__n=1,700)},[c,t,deg]);
    await page.waitForFunction(()=>window.__n===1,undefined,{timeout:10000});
    await page.screenshot({path:"$T/"+(k++)+".png"});
  }
}finally{await task.finish({keep:[]})}
JS
ego-browser nodejs < $T/a.js 2>&1 | grep -i error; ffmpeg -y -loglevel error -pattern_type glob -i "$T/1*.png" -vf "crop=900:1000:(iw-900)/2:120,scale=480:-2,tile=${col}x$(( ($(ls $T/1*.png | wc -l)+col-1)/col ))" -frames:v 1 $out
