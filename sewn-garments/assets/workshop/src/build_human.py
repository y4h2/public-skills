# 用 MPFB 建两个正常体型的真人（女 / 男）。先在 Blender 里装好 MPFB 扩展，再准备 CC0 的 makehuman system assets
# MPFB_ASSETS=<解开的素材目录，里面有 skins、hair、clothes…> OUT_DIR=<输出目录> blender -b --python build_human.py
import bpy,os,sys,importlib,addon_utils
from pathlib import Path
OUT=Path(os.environ["OUT_DIR"]); A=Path(os.environ["MPFB_ASSETS"]).expanduser()
MP=next((m.__name__ for m in addon_utils.modules() if m.__name__.split(".")[-1]=="mpfb"),None)
if not MP: sys.exit("没找到 MPFB 扩展：在 Blender 的 Preferences → Get Extensions 里搜 MPFB 装上")
if not (A/"skins/young_asian_female").is_dir(): sys.exit(f"{A} 里没有 skins/young_asian_female，MPFB_ASSETS 要指到素材包解开后的那一层")
addon_utils.enable(MP,default_set=True); bpy.context.preferences.addons[MP].preferences.mpfb_second_root=str(A)
svc=lambda f,c:getattr(importlib.import_module(f"{MP}.services.{f}"),c)
svc("locationservice","LocationService").update_second_root(); HumanService=svc("humanservice","HumanService"); TargetService=svc("targetservice","TargetService")
W=dict(f=(dict(gender=0.,age=.45,muscle=.5,weight=.45,height=.66,cupsize=.42,firmness=.6),'young_asian_female',['hair/ponytail01/ponytail01','eyebrows/eyebrow001/eyebrow001'],'shoes01'),
       m=(dict(gender=1.,age=.45,muscle=.55,weight=.45,height=.66),'young_asian_male',['hair/short02/short02','eyebrows/eyebrow002/eyebrow002'],'shoes03'))
for k,(mc,skin,hb,shoe) in W.items():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for c in (bpy.data.meshes,bpy.data.armatures,bpy.data.materials,bpy.data.images):
        for x in list(c):
            if x.users==0: c.remove(x)
    m=TargetService.get_default_macro_info_dict(); print("MACRO",m); m.update(mc); m['race']={'asian':.8,'caucasian':.2,'african':0.}
    body=HumanService.create_human(macro_detail_dict=m); HumanService.add_builtin_rig(body,'mixamo',import_weights=True)
    HumanService.set_character_skin(str(A/f'skins/{skin}/{skin}.mhmat'),body,skin_type='GAMEENGINE')
    for n,rel,t in [('eyes','eyes/low-poly/low-poly','Eyes'),('hair',hb[0],'Hair'),('brows',hb[1],'Eyebrows'),('shoes',f'clothes/{shoe}/{shoe}','Clothes'),('lashes','eyelashes/eyelashes01/eyelashes01','Eyelashes')]:
        o=HumanService.add_mhclo_asset(str(A/(rel+'.mhclo')),body,asset_type=t,subdiv_levels=0,material_type='GAMEENGINE'); o.name=n
    HumanService.refit(body); bpy.ops.file.pack_all() if 0 else None
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/f"h_{k}.blend")); print("BUILT",k,[(o.name,len(o.data.vertices) if o.type=='MESH' else o.type) for o in bpy.data.objects],[x.name for x in body.modifiers])
