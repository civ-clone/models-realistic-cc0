"""The Apollo Program as a Saturn V on its pad: NASA's Saturn V (from NASA's 3D Resources, free of copyright), its
first stage's navy band repainted white as the real rocket's is, on a Mobile Launcher beside its red Launch Umbilical
Tower with swing arms and a hammerhead crane, the whole on a concrete pad. Blender z up; the front faces -y (the
export's +z). Args after --: OUT.glb SATURN_V.glb"""
import bpy, sys, math, os, mathutils
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out, saturn = sys.argv[sys.argv.index('--') + 1:][:2]
reset()
bpy.ops.import_scene.gltf(filepath=saturn)
rocket = [o for o in bpy.context.scene.objects if o.type == 'MESH']
# the navy band: its texture's dark blue made white, keeping its flags and lettering
for im in bpy.data.images:
    if im.size[0] == 0:
        continue
    px = np.array(im.pixels[:], dtype=np.float32).reshape(-1, 4)
    navy = (px[:, 2] > 0.25) & (px[:, 2] > px[:, 0] * 2.0) & (px[:, 2] > px[:, 1] * 2.0) & (px[:, 0] < 0.15)
    if navy.mean() > 0.5:  # the band's own texture: navy all over but for its flags
        px[navy, :3] = 0.92
        im.pixels = px.ravel(); im.pack()
# the rocket cut down here to about 6,000 triangles (7,400 with the rest), so the build's cut, which cuts every part by one ratio, leaves the
#  launcher, tower and pad (a dozen triangles a box) whole. Only its heavy parts are cut (the five engines' bells, at
#  6,000 triangles each), so its body, fins and small parts stay whole.
count = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
heavy = [o for o in rocket if count(o) > 3000]
light = sum(count(o) for o in rocket if o not in heavy)
for o in heavy:
    bpy.context.view_layer.objects.active = o
    d = o.modifiers.new('cut', 'DECIMATE'); d.decimate_type = 'COLLAPSE'
    d.ratio = max(0.02, (6000 - light) / sum(count(h) for h in heavy))
    d.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier='cut')
# its size: 110.6 m from its engines to its escape tower's tip, its middle over the launcher's hole
pts = np.array([tuple(o.matrix_world @ v.co) for o in rocket for v in o.data.vertices])
lo, hi = pts.min(0), pts.max(0)
k = 110.6 / (hi[2] - lo[2])
deck = 2.0 + 7.6
for o in rocket:
    o.matrix_world = mathutils.Matrix.Translation((0, 0, deck)) @ mathutils.Matrix.Scale(k, 4) @ \
        mathutils.Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])) @ o.matrix_world
# its placing baked into its meshes: NASA's parts carry a scale of their own, and a cut lays out each part's texture
#  in its own units, so left scaled the rocket would get some 70 times fewer texels a square metre than the pad
for o in rocket:
    if o.data.users > 1:
        o.data = o.data.copy()
    o.data.transform(o.matrix_world); o.matrix_world = mathutils.Matrix.Identity(4)
# the pad and the Mobile Launcher, 49 by 41 and 7.6 high, a flame hole under the rocket
concrete = mat('concrete', (0.64, 0.62, 0.58), 0.9); grey = mat('launcher', (0.5, 0.51, 0.53), 0.6, 0.3)
dark = mat('trench', (0.12, 0.11, 0.1), 0.95); red = mat('tower_red', (0.62, 0.16, 0.12), 0.6, 0.3)
redd = mat('tower_dark', (0.35, 0.09, 0.07), 0.7, 0.3); steel = mat('steel', (0.6, 0.6, 0.62), 0.5, 0.6)
box('pad', (110.0, 90.0, 2.0), (0, 8.0, 1.0), concrete)
box('trench', (16.0, 60.0, 0.2), (0, 8.0, 2.05), dark)
box('launcher', (49.0, 41.0, 7.6), (0, 6.0, 2.0 + 3.8), grey)
box('hole', (14.0, 14.0, 0.2), (0, 0, deck + 0.05), dark)
# the Launch Umbilical Tower: 12 m square, 116 m above the deck, behind the rocket (+y), red with dark bands
tx, ty, side = 0.0, 18.0, 12.0
th = 116.0
box('tower', (side, side, th), (tx, ty, deck + th / 2), red)
for i in range(1, 12):
    box(f'band{i}', (side + 0.6, side + 0.6, 1.2), (tx, ty, deck + i * th / 12), redd)
# its eight swing arms to the rocket (the ninth, the escape tower's, was a damper, not an arm), each reaching the rocket's side where it is at its height (it narrows above the S-II)
from mathutils.bvhtree import BVHTree
bm_ = bmesh.new()
for o in rocket:
    m_ = o.data.copy(); m_.transform(o.matrix_world); bm_.from_mesh(m_); bpy.data.meshes.remove(m_)
tree = BVHTree.FromBMesh(bm_)
def reach(z):
    """Where the rocket's skin is, looking from the tower (+y) along its middle at height z."""
    hit = tree.ray_cast(mathutils.Vector((tx, ty, z)), mathutils.Vector((0, -1, 0)))[0]
    return hit.y if hit else 5.0
for z in (20.0, 32.0, 44.0, 56.0, 66.0, 76.0, 86.0, 96.0):  # (none to the escape tower)
    y0 = reach(deck + z)
    box(f'arm{z}', (3.0, ty - side / 2 - y0, 2.4), (tx, (ty - side / 2 + y0) / 2, deck + z), redd)
# the hammerhead crane on top
box('crane_mast', (4.0, 4.0, 10.0), (tx, ty, deck + th + 5.0), red)
box('crane_jib', (4.0, 34.0, 3.0), (tx, ty - 6.0, deck + th + 11.5), red)
rod('lightning_mast', (tx, ty + 4.0, deck + th + 10.0), (tx, ty + 4.0, deck + th + 24.0), 0.6, steel, verts=6)
# the boxes' undersides, never seen, taken off, so the bake gives the rocket more of its texture
for o in bpy.context.scene.objects:
    if o.type == 'MESH' and o not in rocket:
        bm = bmesh.new(); bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.99], context='FACES')
        bm.to_mesh(o.data); bm.free()
export(out)
