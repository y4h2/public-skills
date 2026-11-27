import bpy, sys
from mathutils import Vector
a=sys.argv[sys.argv.index("--")+1:]; src,dst=a[0],a[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
arm=next(o for o in bpy.data.objects if o.type=='ARMATURE')
for o in [o for o in bpy.data.objects if o.type=='MESH']:
    if not (o.parent==arm or any(m.type=='ARMATURE' for m in o.modifiers)): bpy.data.objects.remove(o)
me=next(o for o in bpy.data.objects if o.type=='MESH')
mw=me.matrix_world.copy()
dims=max(me.dimensions)*max(mw.to_scale())
# proxy: copy, apply transform, voxel remesh
proxy=me.copy(); proxy.data=me.data.copy(); bpy.context.collection.objects.link(proxy)
for m in list(proxy.modifiers): proxy.modifiers.remove(m)
proxy.vertex_groups.clear(); proxy.parent=None; proxy.matrix_world=mw
bpy.ops.object.select_all(action='DESELECT'); proxy.select_set(True); bpy.context.view_layer.objects.active=proxy
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
r=proxy.modifiers.new("vr",'REMESH'); r.mode='VOXEL'; r.voxel_size=dims/180; r.use_smooth_shade=True
bpy.ops.object.modifier_apply(modifier="vr")
print("PROXY_VERTS",len(proxy.data.vertices))
S=100.0
arm_m=arm.matrix_world.copy()
from mathutils import Matrix
up=Matrix.Scale(S,4)
arm.matrix_world=up@arm_m; proxy.matrix_world=up@proxy.matrix_world
bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT'); proxy.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active=arm
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
arm.matrix_world=arm_m; bpy.context.view_layer.update()
nz=sum(1 for v in proxy.data.vertices if not any(g.weight>1e-4 for g in v.groups))
print("PROXY_UNWEIGHTED",nz)
# transfer to original
me.vertex_groups.clear()
for g in proxy.vertex_groups: me.vertex_groups.new(name=g.name)
bpy.ops.object.select_all(action='DESELECT'); me.select_set(True); bpy.context.view_layer.objects.active=me
dt=me.modifiers.new("dt",'DATA_TRANSFER'); dt.object=proxy; dt.use_vert_data=True
dt.data_types_verts={'VGROUP_WEIGHTS'}; dt.vert_mapping='POLYINTERP_NEAREST'
dt.layers_vgroup_select_src='ALL'; dt.layers_vgroup_select_dst='NAME'
# move data transfer before armature modifier
while me.modifiers[0].name!="dt": bpy.ops.object.modifier_move_up(modifier="dt")
bpy.ops.object.modifier_apply(modifier="dt")
bpy.ops.object.vertex_group_normalize_all(lock_active=False)
nz=sum(1 for v in me.data.vertices if not any(g.weight>1e-4 for g in v.groups))
print("ORIG_UNWEIGHTED",nz,"of",len(me.data.vertices))
bpy.data.objects.remove(proxy)
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB')
print("REWEIGHT_DONE")
