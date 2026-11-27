"""Render an animation clip of a GLB to PNG frames (for GIF).
usage: blender -b --python gif_frames.py -- in.glb clip_name out_dir [loops=2] [az_deg=35] [elev=0.35]"""
import bpy, sys, math
from mathutils import Vector
a=sys.argv[sys.argv.index("--")+1:]
src,clip,out=a[0],a[1],a[2]; loops=int(a[3]) if len(a)>3 else 2
az=math.radians(float(a[4])) if len(a)>4 else math.radians(35); el=float(a[5]) if len(a)>5 else 0.35
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
arm=next(o for o in bpy.data.objects if o.type=='ARMATURE')
act=next(x for x in bpy.data.actions if x.name.startswith(clip))
arm.animation_data_create()
for t in list(arm.animation_data.nla_tracks): arm.animation_data.nla_tracks.remove(t)
arm.animation_data.action=act
if hasattr(arm.animation_data,'action_slot') and act.slots: arm.animation_data.action_slot=act.slots[0]
f0,f1=[int(x) for x in act.frame_range]
ms=[o for o in bpy.data.objects if o.type=='MESH' and (o.parent==arm or any(m.type=='ARMATURE' for m in o.modifiers))]
for o in bpy.data.objects:
    if o.type=='MESH' and o not in ms: o.hide_render=True
sc=bpy.context.scene; sc.frame_set(f0)
pts=[o.matrix_world@Vector(c) for o in ms for c in o.bound_box]
mn=Vector([min(p[i] for p in pts) for i in range(3)]); mx=Vector([max(p[i] for p in pts) for i in range(3)])
ctr=(mn+mx)/2; size=(mx-mn).length
sc.render.engine='BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_WORKBENCH'
if sc.render.engine=='BLENDER_WORKBENCH':
    sc.display.shading.light='STUDIO'; sc.display.shading.color_type='TEXTURE'
sc.render.resolution_x=720; sc.render.resolution_y=540
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True
bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(0.16,0.17,0.2,1); bg.inputs[1].default_value=1.0
for loc,e in [((3,-4,5),3.0),((-4,-2,3),1.2),((0,5,4),2.0)]:
    ld=bpy.data.lights.new("l",'SUN'); ld.energy=e; lo=bpy.data.objects.new("l",ld); sc.collection.objects.link(lo)
    lo.rotation_euler=(ctr-(ctr+Vector(loc))).to_track_quat('-Z','Y').to_euler()
cd=bpy.data.cameras.new("c"); cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
d=size*1.35; cam.location=ctr+Vector((math.sin(az)*d,-math.cos(az)*d,size*el))
cam.rotation_euler=(ctr-cam.location).to_track_quat('-Z','Y').to_euler()
i=0
for L in range(loops):
    for f in range(f0,f1):
        sc.frame_set(f); sc.render.filepath=f"{out}/f{i:04d}.png"; bpy.ops.render.render(write_still=True); i+=1
print("FRAMES",i,"engine",sc.render.engine)
