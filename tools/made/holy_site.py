"""A Holy Site for the Religion plugin: a small shrine of pale stone, a little bigger than a hut, its dome crowned with a
gold finial and a dark doorway at its front, on a low stepped platform, in a ring of eight standing stones. It bears
no symbol of any one faith, as the plugin's players may follow any. Built chunky, to read at map scale. Blender z up;
the doorway faces -y (the export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os, bmesh
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
rng = np.random.default_rng(1711)
pale = mat('pale_stone', (0.86, 0.83, 0.75), 0.85); step = mat('step_stone', (0.72, 0.69, 0.62), 0.9)
dark = mat('doorway', (0.08, 0.07, 0.07), 0.9); gold = mat('gold', (0.85, 0.66, 0.24), 0.35, 0.9)
menhir = mat('standing_stone', (0.50, 0.49, 0.46), 0.95)


def stone(name, x, y, h, w, d, lean, turn):
    # A standing stone: a slab narrowing to its top, leaning a little, its top's corners rounded off.
    bm = bmesh.new()
    def ring(z, f, dx):
        return [bm.verts.new((dx + sx * w / 2 * f, sy * d / 2 * f, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    a = ring(0.0, 1.0, 0.0); b = ring(h * 0.8, 0.85, lean * 0.8); c = ring(h, 0.55, lean)
    for lo, hi in ((a, b), (b, c)):
        for i in range(4):
            bm.faces.new((lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]))
    bm.faces.new(c); bm.faces.new(a[::-1])
    bmesh.ops.rotate(bm, verts=bm.verts[:], cent=(0, 0, 0), matrix=mathutils.Matrix.Rotation(turn, 3, 'Z'))
    bmesh.ops.translate(bm, verts=bm.verts[:], vec=(x, y, 0))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); me.materials.append(menhir); return o


# the stepped platform: three low square steps
for i, (s, h) in enumerate(((8.4, 0.3), (7.2, 0.3), (6.0, 0.3))):
    box(f'step{i}', (s, s, h), (0, 0, 0.3 * i + h / 2), step)
Z = 0.9
# the shrine: a square cella, a cornice, an octagonal drum and the dome
box('cella', (4.4, 4.4, 2.8), (0, 0, Z + 1.4), pale)
box('cornice', (4.8, 4.8, 0.3), (0, 0, Z + 2.95), pale)
cyl('drum', 1.9, 0.6, (0, 0, Z + 3.4), pale, verts=8)
lathe('dome', [(2.0, 0), (1.95, 0.5), (1.75, 1.0), (1.35, 1.5), (0.75, 1.9), (0, 2.05)], (0, 0, Z + 3.7), pale, segs=16)
# the gold finial: a knop and a spike
lathe('finial', [(0.18, 0), (0.32, 0.2), (0.3, 0.42), (0.12, 0.6), (0.08, 1.1), (0, 1.5)], (0, 0, Z + 5.7), gold, segs=8)
# the doorway at the front, and a gold lintel over it
box('door', (1.3, 0.2, 2.0), (0, -2.15, Z + 1.0), dark)
box('lintel', (1.7, 0.25, 0.22), (0, -2.2, Z + 2.12), gold)
# the ring of eight standing stones round the platform, a gap left at the front for the steps' way in
R = 6.2
GAP = math.radians(34)  # either side of the front, so the doorway shows between the front two
for i in range(8):
    a = -math.pi / 2 + GAP + (2 * math.pi - 2 * GAP) * i / 7
    h = 2.3 + 0.5 * rng.random(); w = 0.9 + 0.25 * rng.random(); d = 0.45 + 0.1 * rng.random()
    stone(f'stone{i}', R * math.cos(a), R * math.sin(a), h, w, d, 0.12 * (rng.random() - 0.5), a + math.pi / 2)
join_all('holy_site')
export(out)
