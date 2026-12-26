import * as THREE from 'three';
import { GLTFLoader } from 'gltfloader';
import { OrbitControls } from 'orbit';
import { RoomEnvironment } from 'roomenv';
const b64=id=>Uint8Array.from(atob(document.getElementById(id).textContent.trim()),c=>c.charCodeAt(0)).buffer;
const R=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});R.setPixelRatio(Math.min(devicePixelRatio,2));R.shadowMap.enabled=true;R.shadowMap.type=THREE.PCFSoftShadowMap;R.toneMapping=THREE.ACESFilmicToneMapping;R.toneMappingExposure=1.05;document.body.prepend(R.domElement);
const sc=new THREE.Scene();sc.background=new THREE.Color(0xd9dde2);sc.fog=new THREE.Fog(0xd9dde2,7,16);
sc.environment=new THREE.PMREMGenerator(R).fromScene(new RoomEnvironment(),.04).texture;sc.environmentIntensity=.55;
const cam=new THREE.PerspectiveCamera(32,1,.1,50),oc=new OrbitControls(cam,R.domElement);oc.target.set(0,.95,0);oc.enableDamping=true;oc.minDistance=.6;oc.maxDistance=8;oc.maxPolarAngle=1.65;
sc.add(new THREE.HemisphereLight(0xffffff,0x9a948c,.55));const key=new THREE.DirectionalLight(0xfff3e4,2.6);key.position.set(2.2,3.6,2.6);key.castShadow=true;key.shadow.mapSize.set(2048,2048);Object.assign(key.shadow.camera,{left:-2,right:2,top:2.4,bottom:-1.2,near:.5,far:9});key.shadow.normalBias=.012;key.shadow.radius=4;sc.add(key);
const rim=new THREE.DirectionalLight(0xcfe0ff,1.6);rim.position.set(-2.5,2.2,-3);sc.add(rim);
const cv=document.createElement('canvas');cv.width=cv.height=256;const g=cv.getContext('2d');g.fillStyle='#c9ced4';g.fillRect(0,0,256,256);g.fillStyle='#bfc5cc';g.fillRect(0,0,128,128);g.fillRect(128,128,128,128);
const tex=new THREE.CanvasTexture(cv);tex.wrapS=tex.wrapT=THREE.RepeatWrapping;tex.repeat.set(20,20);tex.colorSpace=THREE.SRGBColorSpace;tex.anisotropy=8;
const fl=new THREE.Mesh(new THREE.PlaneGeometry(40,40),new THREE.MeshStandardMaterial({map:tex,roughness:1}));fl.rotation.x=-Math.PI/2;fl.receiveShadow=true;sc.add(fl);
if(document.body.dataset.studio){const bg=new THREE.Color(document.body.dataset.studio);sc.background=bg;sc.fog=new THREE.Fog(bg,6,11);R.toneMapping=THREE.AgXToneMapping;R.toneMappingExposure=1.12;sc.environmentIntensity=.62;Object.assign(key.shadow.camera,{left:-3.2,right:3.2,top:3,bottom:-3,far:12});key.shadow.camera.updateProjectionMatrix();
 fl.material=new THREE.ShadowMaterial({opacity:.2,color:0x2a2018});key.color.set(0xfff1e0);key.intensity=3.4;key.position.set(-2.4,3.4,2.4);key.shadow.radius=9;rim.color.set(0xffffff);rim.intensity=2.2;rim.position.set(2.6,2.6,-2.6)}
const SPEED={idle:0,walk:.84,run:1.44},FADE=.35;
const names=JSON.parse(document.getElementById('looks').textContent),cache={};
const load=k=>document.getElementById('glb-'+k)?new Promise((ok,no)=>new GLTFLoader().parse(b64('glb-'+k),'',ok,no)):new GLTFLoader().loadAsync(k+'.glb');
// 动作切换时裙子和腿是分别混合的，会对不上：混合期间把腿的深度往后让，裙面盖住腿（只改深度，不改形状）
const uLeg={value:0};
function legBack(o){const nm=o.skeleton.bones.map(b=>/Leg$/.test(b.name)?1:0),I=o.geometry.attributes.skinIndex,W=o.geometry.attributes.skinWeight,a=new Float32Array(I.count);let any=0;
 const B=o.skeleton.bones,inv=o.skeleton.boneInverses,P=o.geometry.attributes.position,v=new THREE.Vector3(),org=b=>new THREE.Vector3().applyMatrix4(inv[b].clone().invert());
 const F=['Left','Right'].map(d=>[B.findIndex(b=>b.name.endsWith(d+'Foot')),B.findIndex(b=>b.name.endsWith(d+'Leg')&&!b.name.endsWith('UpLeg'))]).filter(f=>f[0]>=0&&f[1]>=0).map(([f,k])=>{const c=org(f);return[c,c.distanceTo(org(k))]});
 const low=i=>{v.fromBufferAttribute(P,i);let q=1;for(const[c,l]of F)q=Math.min(q,Math.max(0,(v.distanceTo(c)/l-.35)/.35));return q}; // 靠近脚踝的地方不让，免得露出关节球
 for(let i=0;i<I.count;i++){for(let j=0;j<4;j++)a[i]+=nm[I.getComponent(i,j)]*W.getComponent(i,j);a[i]*=low(i);any=Math.max(any,a[i])}
 if(!any)return;o.geometry.setAttribute('aLeg',new THREE.BufferAttribute(a,1));o.material=o.material.clone();
 o.material.onBeforeCompile=m=>{m.uniforms.uLeg=uLeg;m.vertexShader='attribute float aLeg;uniform float uLeg;\n'+m.vertexShader.replace('#include <project_vertex>','#include <project_vertex>\nif(uLeg>0.){vec4 pb=projectionMatrix*(mvPosition-vec4(0.,0.,uLeg*aLeg,0.));gl_Position.z=pb.z/pb.w*gl_Position.w;}')}}
class Actor{constructor(gl){this.root=gl.scene;this.root.traverse(o=>{if(o.isMesh){if(/^Under/.test(o.name)){o.visible=false;return}o.castShadow=o.receiveShadow=true;if(o.isSkinnedMesh)legBack(o);o.frustumCulled=false;for(const k of ['map','normalMap','roughnessMap'])if(o.material[k])o.material[k].anisotropy=8}});this.mx=new THREE.AnimationMixer(this.root);this.a={};for(const c of gl.animations){const a=this.mx.clipAction(c);a.play();a.setEffectiveWeight(0);this.a[c.name]=a}this.w={idle:0,walk:0,run:0}}
 apply(t){for(const k in this.a)this.a[k].setEffectiveWeight(this.w[k]);this.mx.update(t)}}
let cur='walk',look='',playing=true,scroll=0,A;
async function setLook(k){const n=cache[k]||(cache[k]=new Actor(await load(k)));if(A){sc.remove(A.root);n.w={...A.w};for(const c in A.a)n.a[c].time=A.a[c].time/A.a[c].getClip().duration*n.a[c].getClip().duration}else n.w[cur]=1;A=n;look=k;sc.add(A.root);A.apply(0);ui()}
try{await setLook(Object.keys(names)[0])}catch(e){window.__error=String(e.stack||e);window.__done=true;throw e}
function step(dt){for(const k in A.w){const to=k===cur?1:0,d=dt/FADE;A.w[k]+=Math.max(-d,Math.min(d,to-A.w[k]))}
 uLeg.value=.15*Math.min(1,8*(1-Math.max(...Object.values(A.w))));let s=0;for(const k in A.w)s+=A.w[k]*SPEED[k];scroll+=s*dt;tex.offset.y=-(scroll/2)%1;A.apply(dt);}
function setClip(c){if(c===cur)return;const o=cur;cur=c;if(c!=='idle'&&o!=='idle')A.a[c].time=A.a[o].time/A.a[o].getClip().duration*A.a[c].getClip().duration;ui()}
function ui(){document.querySelectorAll('[data-c]').forEach(b=>b.classList.toggle('on',b.dataset.c===cur));document.querySelectorAll('[data-l]').forEach(b=>b.classList.toggle('on',b.dataset.l===look));document.getElementById('pp').textContent=playing?'暂停':'播放'}
function view(deg,dist,h=1.15){const r=deg*Math.PI/180;cam.position.set(Math.sin(r)*dist,h,Math.cos(r)*dist);oc.update()}
function size(w=innerWidth,h=innerHeight){R.setSize(w,h);cam.aspect=w/h;const need=.75;cam.fov=Math.max(32,2*Math.atan(need/4.2/cam.aspect)*180/Math.PI);cam.updateProjectionMatrix()}
document.querySelectorAll('[data-c]').forEach(b=>b.onclick=()=>setClip(b.dataset.c));document.querySelectorAll('[data-l]').forEach(b=>b.onclick=()=>setLook(b.dataset.l));document.getElementById('pp').onclick=()=>{playing=!playing;ui()};
addEventListener('resize',()=>size());view(35,4.2);size();ui();
const ck=new THREE.Clock();let auto=true;(function loop(){requestAnimationFrame(loop);const dt=Math.min(ck.getDelta(),.05);if(!auto)return;if(playing)step(dt);oc.update();R.render(sc,cam);})();
window.__t={setClip,setLook,oc,view,size,cam,R,manual(){auto=false;oc.enableDamping=false;R.setPixelRatio(1)},shot(dt){step(dt);R.render(sc,cam);return R.domElement.toDataURL('image/png')},rec(dt){step(dt);R.render(sc,cam);return R.domElement.toDataURL('image/jpeg',.93)},bench(n){const t=performance.now();for(let i=0;i<n;i++){step(1/60);sc.updateMatrixWorld()}return (performance.now()-t)/n}};window.__done=true;
