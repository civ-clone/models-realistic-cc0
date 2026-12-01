"""Silk: a mulberry bush, the silkworms' food, hung with their white cocoons. The bush is Poly Haven's shrub_04 (by Rico
Cilliers, CC0), two of its four plants; the cocoons are made here. Blender z up. Args after --: SHRUB.gltf OUT.glb"""
import bpy, sys, math, os, bmesh, mathutils
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from common import *
shrub, out = sys.argv[sys.argv.index('--') + 1:][:2]
reset()
bpy.ops.import_scene.gltf(filepath=shrub)
bpy.context.view_layer.update()

# The file lays its plants side by side along x: the run of them without a gap that has the most points (two, as
#  they overlap) is kept, and the rest deleted; its foot at the origin.
bush = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
bush.data.transform(bush.matrix_world); bush.matrix_world = mathutils.Matrix()
for o in [o for o in bpy.context.scene.objects if o is not bush]:
    bpy.data.objects.remove(o)
def extent(o):
    pts = [v.co for v in o.data.vertices]
    return (mathutils.Vector([min(p[i] for p in pts) for i in range(3)]),
            mathutils.Vector([max(p[i] for p in pts) for i in range(3)]))
xs = sorted(v.co.x for v in bush.data.vertices)
cuts = [(a + b) / 2 for a, b in zip(xs, xs[1:]) if b - a > 0.01]
edges = [-math.inf] + cuts + [math.inf]
plants = [(lo_, hi_) for lo_, hi_ in zip(edges, edges[1:])]
def count(span):
    return sum(1 for v in bush.data.vertices if span[0] <= v.co.x < span[1])
keep = max(plants, key=count)
bm = bmesh.new(); bm.from_mesh(bush.data)
# a face goes with the plant its middle is in
bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep[0] <= f.calc_center_median().x < keep[1]], context='FACES')
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
bm.to_mesh(bush.data); bm.free()
lo, hi = extent(bush)
bush.data.transform(mathutils.Matrix.Translation(-mathutils.Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))))
lo, hi = extent(bush)
H = hi.z


# Cocoons: white ovals, about 4 cm long on a real bush, drawn twice that so they show on the map, hung among
#  the leaves in the bush's upper two thirds, where they face out (picked from its own points, the same each run).
rng = np.random.default_rng(1758)
pts = np.array([tuple(v.co) for v in bush.data.vertices])
r = np.hypot(pts[:, 0], pts[:, 1])
outer = pts[(pts[:, 2] > H * 0.33) & (r > np.percentile(r, 55))]
picks = outer[rng.choice(len(outer), size=min(26, len(outer)), replace=False)]
white = mat('cocoon', (0.93, 0.91, 0.84), rough=0.95)
L = 0.022 * H / 0.2  # (the bush is drawn about 0.2 m tall)
for k, p in enumerate(sorted(picks.tolist())):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        v.co = mathutils.Vector((v.co.x * L * 0.32, v.co.y * L * 0.32, v.co.z * L * 0.5))
    tilt = mathutils.Matrix.Rotation(float(rng.uniform(-0.6, 0.6)), 4, 'X') @ \
        mathutils.Matrix.Rotation(float(rng.uniform(0, 2 * math.pi)), 4, 'Z')
    bmesh.ops.transform(bm, matrix=mathutils.Matrix.Translation(mathutils.Vector(p)) @ tilt, verts=bm.verts)
    me = bpy.data.meshes.new(f'cocoon{k}'); bm.to_mesh(me); bm.free()
    for f in me.polygons: f.use_smooth = True
    o = bpy.data.objects.new(f'cocoon{k}', me); bpy.context.scene.collection.objects.link(o); me.materials.append(white)

join_all('silk')
export(out)
