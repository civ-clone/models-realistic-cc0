"""Oil in a swamp (Civ1's): an old timber derrick on a plank platform raised on piles above the water, a little engine
shed beside it, a pipe running off, dark oil stains on the planks, and reeds round it. Blender z up. Args after --:
OUT.glb"""
import bpy, sys, math, os, bmesh, mathutils
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
rng = np.random.default_rng(1859)
V = mathutils.Vector
timber = mat('timber', (0.40, 0.29, 0.18), rough=0.9)
plank = mat('plank', (0.47, 0.36, 0.24), rough=0.9)
oil = mat('oil-stain', (0.06, 0.05, 0.05), rough=0.3)
shed = mat('shed', (0.30, 0.22, 0.15), rough=0.9)
roof = mat('shed-roof', (0.25, 0.25, 0.27), rough=0.6, metal=0.4)
pipe = mat('pipe', (0.20, 0.20, 0.21), rough=0.5, metal=0.8)
reed = mat('reed', (0.42, 0.48, 0.20), rough=0.8)
reed2 = mat('reed-dry', (0.58, 0.52, 0.30), rough=0.8)
tip = mat('reed-head', (0.30, 0.20, 0.12), rough=0.8)

DECK = 0.6     # the platform's top, above the ground (the swamp's water)
W = 3.2        # the platform's width (square)
# Piles and the deck.
for x in (-1, 0, 1):
    for y in (-1, 1):
        cyl('pile', 0.09, DECK, (x * W * 0.45, y * W * 0.45, DECK / 2), timber, verts=8)
for k in range(9):  # planks across
    y = -W / 2 + (k + 0.5) * W / 9
    box('plank', (W, W / 9 - 0.03, 0.06), (0, y, DECK - 0.03), plank)
box('stain', (1.1, 0.9, 0.01), (0.15, -0.1, DECK + 0.005), oil, rot=0.4)

# The derrick: four legs leaning in to a crown block, girts and diagonal braces between them on each side.
H = 7.0; base = 1.0; top = 0.25
legs = [(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]
def at(sx, sy, z):
    w = base + (top - base) * z / H
    return V((sx * w, sy * w, DECK + z))
for sx, sy in legs:
    rod('leg', at(sx, sy, 0), at(sx, sy, H), 0.07, timber, verts=6)
levels = [0.0, 1.8, 3.5, 5.0, 6.1, H]
sides = [((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))]
for i, z in enumerate(levels[1:], 1):
    for a, b in sides:
        rod('girt', at(*a, z), at(*b, z), 0.04, timber, verts=4)
for z0, z1 in zip(levels, levels[1:]):
    for a, b in sides:
        rod('brace', at(*a, z0), at(*b, z1), 0.03, timber, verts=4)
box('crown', (0.7, 0.7, 0.3), (0, 0, DECK + H + 0.15), timber)
# The engine shed beside it, and its band wheel's housing between.
box('shed', (1.3, 1.0, 1.1), (1.0, 1.0, DECK + 0.55), shed)
bm = bmesh.new()  # its pitched roof
v = [bm.verts.new(p) for p in ((0.3, 0.45, DECK + 1.1), (1.7, 0.45, DECK + 1.1), (1.7, 1.55, DECK + 1.1),
                                (0.3, 1.55, DECK + 1.1), (0.3, 1.0, DECK + 1.5), (1.7, 1.0, DECK + 1.5))]
for f in ((0, 1, 5, 4), (3, 4, 5, 2), (0, 4, 3), (1, 2, 5)):
    bm.faces.new([v[i] for i in f])
me = bpy.data.meshes.new('roof'); bm.to_mesh(me); bm.free()
o = bpy.data.objects.new('roof', me); bpy.context.scene.collection.objects.link(o); me.materials.append(roof)
cyl('stack', 0.06, 0.9, (1.5, 1.3, DECK + 1.6), pipe, verts=8)
# The pipe off the platform, down to the ground and away.
rod('pipe', (-W / 2 + 0.2, 0.6, DECK + 0.1), (-W / 2 - 0.4, 0.6, 0.1), 0.06, pipe, verts=8)
rod('pipe', (-W / 2 - 0.4, 0.6, 0.1), (-W / 2 - 1.4, 0.9, 0.1), 0.06, pipe, verts=8)

# Reeds: clumps round the platform, each of thin blades fanning from a point, some with brown heads.
def clump(cx, cy, n):
    for k in range(n):
        a = float(rng.uniform(0, 2 * math.pi)); lean = float(rng.uniform(0.05, 0.35)); h = float(rng.uniform(0.9, 1.6))
        foot = V((cx + float(rng.normal()) * 0.08, cy + float(rng.normal()) * 0.08, 0))
        tipp = foot + V((math.cos(a) * lean * h, math.sin(a) * lean * h, h))
        bm = bmesh.new()
        side = V((-math.sin(a), math.cos(a), 0)) * 0.025
        p = [bm.verts.new(foot - side), bm.verts.new(foot + side), bm.verts.new(tipp)]
        bm.faces.new(p)
        me = bpy.data.meshes.new('reed'); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new('reed', me); bpy.context.scene.collection.objects.link(o)
        me.materials.append(reed if k % 3 else reed2)
        if k % 4 == 0:
            rod('head', tipp - V((0, 0, 0.25)), tipp - V((0, 0, 0.05)), 0.03, tip, verts=5)
for k in range(14):
    a = k / 14 * 2 * math.pi + float(rng.uniform(-0.15, 0.15)); r = W * 0.5 + float(rng.uniform(0.3, 1.1))
    clump(math.cos(a) * r, math.sin(a) * r, int(rng.integers(5, 9)))

export(out)
