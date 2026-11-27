import bpy, sys
a=sys.argv[sys.argv.index("--")+1:]; src,dst,target=a[0],a[1],int(a[2])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
ms=[o for o in bpy.data.objects if o.type=='MESH']
tot=sum(len(o.data.polygons) for o in ms); print("FACES_IN",tot)
for o in ms:
    m=o.modifiers.new("d",'DECIMATE'); m.ratio=min(1,target/tot)
    bpy.context.view_layer.objects.active=o; bpy.ops.object.modifier_apply(modifier="d")
print("FACES_OUT",sum(len(o.data.polygons) for o in ms))
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB')
