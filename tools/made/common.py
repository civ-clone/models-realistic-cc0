import bpy, bmesh, math, mathutils
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name, rgb, rough=0.8, metal=0.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*rgb, 1); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    return m
def box(name, size, at, m, rot=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at, rotation=(0, 0, rot))
    o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    o.data.materials.append(m); return o
def cyl(name, r, depth, at, m, verts=12, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=verts, location=at, rotation=rot)
    o = bpy.context.object; o.name = name; bpy.ops.object.transform_apply(rotation=True); o.data.materials.append(m); return o
def rod(name, a, b, r, m, verts=8):
    a, b = mathutils.Vector(a), mathutils.Vector(b); d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, vertices=verts, location=(a + b) / 2)
    o = bpy.context.object; o.name = name
    o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); bpy.ops.object.transform_apply(rotation=True)
    o.data.materials.append(m); return o
def join_all(name):
    # Every mesh joined into one object (its materials kept), so a part-by-part cut takes it as one part: cut to a
    #  share of its triangles each, a small piece (a cocoon, a nugget) left as its own part would keep too few for its
    #  bake's rays to find it.
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    for o in bpy.context.scene.objects: o.select_set(o in meshes)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join(); bpy.context.view_layer.objects.active.name = name
def export(path):
    # Every mesh triangulated here, the same way each run: left to the exporter, an n-gon's (a sphere's caps') triangles
    #  can come out in another order from one run to the next, and the file with them.
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            bm = bmesh.new(); bm.from_mesh(o.data)
            bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='FIXED', ngon_method='EAR_CLIP')
            bm.to_mesh(o.data); bm.free()
    for o in bpy.context.scene.objects: o.select_set(o.type == 'MESH')
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=True)
    n = sum(len(p.vertices) - 2 for o in bpy.context.scene.objects if o.type == 'MESH' for p in o.data.polygons)
    print('EXPORTED', path, 'triangles', n)
