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
def lathe(name, profile, at, m, segs=16, cap=True, uv_v=None):
    # A solid turned about z from a profile of (radius, height) from the bottom up, built here (in the same order each
    #  run), with texture coordinates: u round it, v up it (or as uv_v gives, one per profile point). Closed at the
    #  top where its last radius is over 0, and at the bottom (cap).
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap')
    rows = []
    for r, z in profile:
        if r <= 0:
            rows.append([bm.verts.new((at[0], at[1], at[2] + z))])
        else:
            rows.append([bm.verts.new((at[0] + r * math.cos(2 * math.pi * j / segs), at[1] + r * math.sin(2 * math.pi * j / segs),
                                       at[2] + z)) for j in range(segs)])
    vs = uv_v or [k / max(1, len(profile) - 1) for k in range(len(profile))]
    def face(vs_, uvs):
        f = bm.faces.new(vs_)
        for l, t in zip(f.loops, uvs):
            l[uv].uv = t
    for k in range(len(rows) - 1):
        a, b = rows[k], rows[k + 1]
        for j in range(segs):
            u0, u1 = j / segs, (j + 1) / segs
            if len(a) == 1:
                face((a[0], b[j], b[(j + 1) % segs]), ((u0, vs[k]), (u0, vs[k + 1]), (u1, vs[k + 1])))
            elif len(b) == 1:
                face((a[j], a[(j + 1) % segs], b[0]), ((u0, vs[k]), (u1, vs[k]), (u0, vs[k + 1])))
            else:
                face((a[j], a[(j + 1) % segs], b[(j + 1) % segs], b[j]), ((u0, vs[k]), (u1, vs[k]), (u1, vs[k + 1]), (u0, vs[k + 1])))
    if len(rows[-1]) > 1:
        face(rows[-1], [(0.5 + 0.5 * math.cos(2 * math.pi * j / segs), 0.5 + 0.5 * math.sin(2 * math.pi * j / segs)) for j in range(segs)])
    if cap and len(rows[0]) > 1:
        face(rows[0][::-1], [(0.5 + 0.5 * math.cos(-2 * math.pi * j / segs), 0.5 + 0.5 * math.sin(-2 * math.pi * j / segs)) for j in range(segs)])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); me.materials.append(m); return o
def planar_uv(o, scale):
    # Texture coordinates projected flat on each face from the axis it faces most, `scale` metres to the texture,
    #  so a tiled texture keeps its size on every face.
    me = o.data
    if not me.uv_layers:
        me.uv_layers.new(name='UVMap')
    uv = me.uv_layers.active.data
    for p in me.polygons:
        n = p.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            uv[li].uv = (v[a] / scale, v[b] / scale)
def noise_image(name, size, base, spread, rng, cells=(4, 8, 16, 32), streaks=0.0):
    # A tiling texture of smooth value noise round a colour (several scales of random cells, each taken between its
    #  points smoothly and wrapping round), and, with streaks, darker runs down it, as rain leaves on a mud wall.
    import numpy as np
    acc = np.zeros((size, size))
    for k, c in enumerate(cells):
        g = rng.random((c, c))
        t = np.arange(size) * c / size; i = np.floor(t).astype(int); f = t - i; f = f * f * (3 - 2 * f)
        rows = g[i] * (1 - f)[:, None] + g[(i + 1) % c] * f[:, None]
        acc += (rows[:, i] * (1 - f)[None, :] + rows[:, (i + 1) % c] * f[None, :]) / (k + 1)
    acc = (acc - acc.mean()) / (acc.std() + 1e-9)
    if streaks:
        acc -= streaks * np.repeat(rng.random((1, size)) ** 4, size, 0) * 3
    rgb = np.clip(np.array(base)[None, None, :] * (1 + spread * acc[:, :, None]), 0, 1)
    img = bpy.data.images.new(name, size, size)
    img.pixels = np.concatenate([rgb, np.ones((size, size, 1))], 2).astype(np.float32).ravel()
    img.file_format = 'PNG'; img.pack(); return img
def tex_mat(name, img, rough=0.9):
    m = bpy.data.materials.new(name); m.use_nodes = True
    t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img
    p = m.node_tree.nodes['Principled BSDF']; p.inputs['Roughness'].default_value = rough
    m.node_tree.links.new(t.outputs['Color'], p.inputs['Base Color']); return m
