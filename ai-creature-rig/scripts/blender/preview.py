import bpy, sys, math, mathutils
argv = sys.argv[sys.argv.index("--")+1:]
src, out = argv[0], argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
arm = next(o for o in bpy.data.objects if o.type=='ARMATURE')
meshes = [o for o in bpy.data.objects if o.type=='MESH']
print("BONES", len(arm.data.bones), "MESHES", len(meshes),
      "SKINNED", sum(1 for m in meshes if any(md.type=='ARMATURE' for md in m.modifiers)))
# bounds
pts=[o.matrix_world @ mathutils.Vector(c) for o in meshes for c in o.bound_box]
mn=mathutils.Vector([min(p[i] for p in pts) for i in range(3)]); mx=mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
ctr=(mn+mx)/2; size=max(mx-mn)
scene=bpy.context.scene
scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO'; scene.display.shading.color_type='TEXTURE'
scene.render.resolution_x=900; scene.render.resolution_y=700
scene.render.film_transparent=False
w=bpy.data.worlds.new("w"); scene.world=w; w.color=(0.93,0.93,0.93)
# bone sticks
mat=bpy.data.materials.new("bone"); mat.diffuse_color=(0.1,0.35,1,1)
def sticks(tag):
    objs=[]
    for pb in arm.pose.bones:
        h=arm.matrix_world@pb.head; t=arm.matrix_world@pb.tail
        v=t-h; L=v.length
        if L<1e-6: continue
        bpy.ops.mesh.primitive_cylinder_add(radius=size*0.006, depth=L, location=(h+t)/2)
        c=bpy.context.object; c.rotation_mode='QUATERNION'; c.rotation_quaternion=v.to_track_quat('Z','Y')
        c.data.materials.append(mat); c.show_in_front=True; objs.append(c)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=size*0.011, location=h); s=bpy.context.object; s.data.materials.append(mat); objs.append(s)
    return objs
cam_data=bpy.data.cameras.new("c"); cam=bpy.data.objects.new("c",cam_data); scene.collection.objects.link(cam); scene.camera=cam
def shoot(name, az, alpha):
    for m in meshes:
        for s in m.material_slots:
            if s.material: s.material.diffuse_color[3]=alpha
    scene.display.shading.show_xray = alpha<1; scene.display.shading.xray_alpha=alpha
    d=size*1.9; cam.location=ctr+mathutils.Vector((math.sin(az)*d,-math.cos(az)*d,size*0.35))
    cam.rotation_euler=(ctr-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=f"{out}_{name}.png"; bpy.ops.render.render(write_still=True)
st=sticks("rest")
shoot("rest_bones", math.radians(35), 0.35)
for o in st: bpy.data.objects.remove(o)
shoot("rest", math.radians(35), 1.0)
# pose test: bend every bone ~18deg alternating axis
for i,pb in enumerate(arm.pose.bones):
    if pb.parent is None: continue
    pb.rotation_mode='XYZ'; pb.rotation_euler=(math.radians(18),0,math.radians(12 if i%2 else -12))
bpy.context.view_layer.update()
shoot("posed", math.radians(35), 1.0)
print("RENDER_DONE")
