"""The Manhattan Project as the Trinity test site after the shot: a square of desert scorched round ground zero (glassy
green-black at the middle, ash, then sand), the shot tower's four footings and the black obelisk at ground zero,
two earth-banked concrete bunkers and sheds, and two observation towers. Blender z up. Args after --: OUT.glb"""
import bpy, sys, math, os, bmesh
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
W, D = 60.0, 46.0
# the ground: a slab, its top painted about ground zero (a little off-centre, so the buildings have room): glassy
#  green-black at the middle, ash, scorch, then sand, with a little noise so the rings aren't drawn with a compass
gz = (-6.0, 2.0)
import numpy as np
size = 512
ys, xs = np.mgrid[0:size, 0:size]
x = (xs + 0.5) / size * W - W / 2 - gz[0]; y = (ys + 0.5) / size * D - D / 2 - gz[1]
rng = np.random.default_rng(1945)
def smooth(k):
    # noise on a grid k px apart, taken between its points smoothly, so it has no blocks to show as a checker
    g = rng.random((size // k + 2, size // k + 2))
    fy, fx = ys / k, xs / k
    iy, ix = fy.astype(int), fx.astype(int)
    ty, tx = fy - iy, fx - ix
    ty, tx = ty * ty * (3 - 2 * ty), tx * tx * (3 - 2 * tx)
    top = g[iy, ix] * (1 - tx) + g[iy, ix + 1] * tx
    bottom = g[iy + 1, ix] * (1 - tx) + g[iy + 1, ix + 1] * tx
    return top * (1 - ty) + bottom * ty
noise = sum(smooth(k) / (i + 1) for i, k in enumerate((64, 32, 16, 8, 4)))
noise = (noise - noise.mean()) / noise.std()
a = np.arctan2(y, x)
r = np.hypot(x, y) + 1.6 * np.sin(7 * a) + 1.2 * noise
stops = [(0.0, (0.2, 0.42, 0.24)), (6.0, (0.16, 0.32, 0.18)), (9.5, (0.1, 0.12, 0.09)), (15.0, (0.26, 0.23, 0.19)),
         (22.0, (0.43, 0.35, 0.26)), (28.0, (0.72, 0.6, 0.44))]
rgb = np.zeros((size, size, 3))
for k in range(3):
    rgb[..., k] = np.interp(r, [s_[0] for s_ in stops], [s_[1][k] for s_ in stops])
rgb *= (1 + 0.06 * noise)[..., None]
img = bpy.data.images.new('ground', size, size)
img.pixels = np.concatenate([np.clip(rgb, 0, 1), np.ones((size, size, 1))], 2).astype(np.float32).ravel()
img.file_format = 'PNG'; img.pack()
ground = bpy.data.materials.new('ground'); ground.use_nodes = True
tex = ground.node_tree.nodes.new('ShaderNodeTexImage'); tex.image = img
p_ = ground.node_tree.nodes['Principled BSDF']; p_.inputs['Roughness'].default_value = 0.95
ground.node_tree.links.new(tex.outputs['Color'], p_.inputs['Base Color'])
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.5))
g = bpy.context.object; g.name = 'ground'; g.scale = (W, D, 1); bpy.ops.object.transform_apply(scale=True)
g.data.materials.append(ground)
sand = mat('sand', (0.72, 0.6, 0.44), 0.95)
box('ground_side', (W, D, 0.4), (0, 0, 0.2), sand)
# ground zero: the four footings of the 100 ft shot tower, and the obelisk
concrete = mat('concrete', (0.6, 0.58, 0.54), 0.9); lava = mat('lava_rock', (0.1, 0.09, 0.09), 0.9)
for sx in (-1, 1):
    for sy in (-1, 1):
        box(f'footing{sx}{sy}', (0.9, 0.9, 0.7), (gz[0] + sx * 2.2, gz[1] + sy * 2.2, 0.75), concrete)
cyl('obelisk_base', 2.0, 0.8, (gz[0] + 4.5, gz[1] - 3.5, 0.9), lava, verts=10)
bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=1.4, radius2=0.6, depth=7.0, location=(gz[0] + 4.5, gz[1] - 3.5, 4.8),
                                rotation=(0, 0, math.pi / 4))
o = bpy.context.object; bpy.ops.object.transform_apply(rotation=True); o.data.materials.append(lava)
# two earth-banked bunkers, their slit windows facing ground zero
earth = mat('earth', (0.55, 0.44, 0.32), 0.95); slit = mat('slit', (0.05, 0.05, 0.05), 0.9)
for k, (x, y) in enumerate(((19.0, 13.0), (18.0, -14.0))):
    a = math.atan2(gz[1] - y, gz[0] - x)
    box(f'bunker{k}', (7.0, 5.0, 2.6), (x, y, 1.7), concrete, rot=a)
    box(f'berm{k}', (9.5, 7.5, 1.6), (x, y, 1.2), earth, rot=a)
    box(f'slit{k}', (0.3, 3.0, 0.35), (x + 3.55 * math.cos(a), y + 3.55 * math.sin(a), 2.6), slit, rot=a)
# sheds: wooden, with dark roofs
wood = mat('wood', (0.5, 0.38, 0.25), 0.9); roof = mat('roof', (0.25, 0.25, 0.27), 0.7)
for k, (x, y, w, d) in enumerate(((22.0, -1.0, 6.0, 4.0), (25.0, 5.5, 4.0, 3.5), (-23.0, -16.0, 5.0, 3.5))):
    box(f'shed{k}', (w, d, 2.8), (x, y, 1.8), wood); box(f'roof{k}', (w + 0.4, d + 0.4, 0.3), (x, y, 3.35), roof)
# two observation towers: four thick legs, braces, a platform and a hut
steel = mat('steel', (0.45, 0.45, 0.47), 0.5, 0.6)
for k, (x, y, h) in enumerate(((-22.0, 15.0, 9.0), (8.0, -17.0, 8.0))):
    s = 1.6
    for sx in (-1, 1):
        for sy in (-1, 1):
            rod(f'tower{k}leg{sx}{sy}', (x + sx * s, y + sy * s, 0.4), (x + sx * s * 0.6, y + sy * s * 0.6, h), 0.22, steel, verts=6)
    for z0, z1 in ((0.4, h / 2), (h / 2, h)):
        f0, f1 = 1 - 0.4 * (z0 - 0.4) / (h - 0.4), 1 - 0.4 * (z1 - 0.4) / (h - 0.4)
        for (ax, ay), (bx, by) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            rod(f'tower{k}brace{z0}{ax}{ay}', (x + ax * s * f0, y + ay * s * f0, z0), (x + bx * s * f1, y + by * s * f1, z1), 0.12, steel, verts=5)
    box(f'tower{k}deck', (3.0, 3.0, 0.3), (x, y, h + 0.15), wood)
    box(f'tower{k}hut', (2.0, 2.0, 1.8), (x, y, h + 1.2), wood); box(f'tower{k}roof', (2.4, 2.4, 0.25), (x, y, h + 2.2), roof)
export(out)
