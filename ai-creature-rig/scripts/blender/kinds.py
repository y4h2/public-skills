import bpy,sys,math,json
from mathutils import Vector
A=sys.argv[sys.argv.index("--")+1:]; a=A
exec(open(a[0]).read().split("# ---- helpers ----")[0].replace("a = sys.argv[sys.argv.index(\"--\") + 1:]","a = [a[1], '', '']"))
cols={'wing_L':(1,.2,.2,1),'wing_R':(1,.6,0,1),'tail':(.2,.8,.2,1),'neck':(.2,.5,1,1),'leg':(.8,.2,.9,1),'body':(.5,.5,.5,1)}
mats={k:bpy.data.materials.new(k) for k in cols}
for k,m in mats.items(): m.diffuse_color=cols[k]
for o in meshes: o.hide_render=True
for b in B:
    h=W@b.head_local; t=W@b.tail_local; v=t-h
    if v.length<1e-6: continue
    bpy.ops.mesh.primitive_cylinder_add(radius=size*0.008, depth=v.length, location=(h+t)/2)
    c=bpy.context.object; c.rotation_mode='QUATERNION'; c.rotation_quaternion=v.to_track_quat('Z','Y'); c.data.materials.append(mats[label.get(b.name,'body')])
sc=bpy.context.scene; sc.render.engine='BLENDER_WORKBENCH'; sc.display.shading.color_type='MATERIAL'
sc.render.resolution_x=800; sc.render.resolution_y=600
w=bpy.data.worlds.new("w"); sc.world=w; w.color=(1,1,1)
cd=bpy.data.cameras.new("c"); cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
for nm,loc in [("front",Vector((0,-1,0.15))),("top",Vector((0,0.01,1))),("side",Vector((1,0,0.1)))]:
    cam.location=ctr+loc.normalized()*size*1.3; cam.rotation_euler=(ctr-cam.location).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=f"{A[2]}_{nm}.png"; bpy.ops.render.render(write_still=True)
