"""Wine: a grapevine trained along a wire between two stakes, as in a vineyard's row: a gnarled trunk, two arms along
the wire, lobed leaves on the shoots growing up from them and purple bunches of grapes hanging beneath. Blender z up, its row along
x. Args after --: OUT.glb"""
import bpy, sys, math, os, bmesh, mathutils
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
rng = np.random.default_rng(1855)
V = mathutils.Vector
ROW = 1.0       # half the row's length between the stakes, metres
WIRE = 0.95     # the wire's height
wood = mat('stake', (0.42, 0.31, 0.20), rough=0.9)
bark = mat('vine-bark', (0.33, 0.24, 0.17), rough=0.95)
leafm = mat('vine-leaf', (0.24, 0.45, 0.14), rough=0.7)
leaf2 = mat('vine-leaf-pale', (0.38, 0.52, 0.18), rough=0.7)
shootm = mat('vine-shoot', (0.36, 0.42, 0.18), rough=0.8)
grape = mat('grape', (0.27, 0.08, 0.22), rough=0.35)
wire = mat('wire', (0.55, 0.55, 0.55), rough=0.4, metal=1.0)

# Stakes at each end, and the wire between them.
for x in (-ROW, ROW):
    box('stake', (0.06, 0.06, WIRE + 0.15), (x, 0, (WIRE + 0.15) / 2), wood)
rod('wire', (-ROW, 0, WIRE), (ROW, 0, WIRE), 0.006, wire, verts=4)

# The trunk, from the ground to the wire, bending a little; then the two arms along the wire.
def bent(a, b, n, wobble, seed):
    a, b = V(a), V(b); pts = []
    for i in range(n + 1):
        t = i / n; p = a.lerp(b, t)
        if 0 < i < n:
            p += V((float(rng.normal()) * wobble, float(rng.normal()) * wobble, float(rng.normal()) * wobble * 0.3))
        pts.append(p)
    return pts
def limb(pts, r0, r1, m):
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        rod('limb', a, b, r0 + (r1 - r0) * i / (len(pts) - 1), m, verts=6)
trunk = bent((0.02, 0, 0), (0, 0, WIRE - 0.04), 5, 0.035, 1)
limb(trunk, 0.045, 0.03, bark)
arms = [bent(trunk[-1], (s * (ROW - 0.08), 0, WIRE - 0.02), 6, 0.02, 2 + s) for s in (-1, 1)]
for a in arms:
    limb(a, 0.025, 0.012, bark)

# A leaf: five lobes round its stalk's end, flat, as a fan of triangles (a vine leaf's outline from above).
def leaf(at, size, facing, tilt, m):
    bm = bmesh.new()
    lobes = [(-1.15, 0.55), (-0.6, 0.85), (0, 1.0), (0.6, 0.85), (1.15, 0.55)]
    c = bm.verts.new((0, 0, 0)); ring = []
    for k, (ang, rad) in enumerate(lobes):
        for d, rr in ((-0.22, 0.6), (0, 1.0), (0.22, 0.6)):
            a = ang + d
            ring.append(bm.verts.new((math.sin(a) * rad * rr * size, math.cos(a) * rad * rr * size, 0)))
    for p, q in zip(ring, ring[1:]):
        bm.faces.new((c, p, q))
    M = mathutils.Matrix.Translation(V(at)) @ mathutils.Matrix.Rotation(facing, 4, 'Z') @ \
        mathutils.Matrix.Rotation(tilt, 4, 'X')
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    me = bpy.data.meshes.new('leaf'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('leaf', me); bpy.context.scene.collection.objects.link(o); me.materials.append(m)

# A bunch of grapes: one lumpy cone, widest at the top, its berries bumps on its surface (one shape, so a cut keeps it).
def bunch(top, length):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        t = (1 - v.co.z) / 2  # 0 at its top, 1 at its tip
        r = (1 - 0.75 * t) * length * 0.3
        bump = 1 + 0.18 * math.sin(v.co.x * 17) * math.sin(v.co.y * 19) * math.sin(v.co.z * 13)
        v.co = V((v.co.x * r * bump, v.co.y * r * bump, -t * length)) + V(top)
    me = bpy.data.meshes.new('grapes'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('grapes', me); bpy.context.scene.collection.objects.link(o); me.materials.append(grape)
    for f in me.polygons: f.use_smooth = True

# Leaves in clusters along the arms and above the wire (shoots trained up), bunches beneath the wire.
for a in arms:
    for i in range(1, len(a)):
        p = a[i]
        shoot = p + V((float(rng.uniform(-0.08, 0.08)), float(rng.uniform(-0.08, 0.08)), 0.3))
        rod('shoot', p, shoot, 0.007, shootm, verts=4)
        for j in range(9):
            t = float(rng.uniform(0, 1))
            at = p.lerp(shoot, t) + V((float(rng.uniform(-0.12, 0.12)), float(rng.uniform(-0.12, 0.12)), 0.0))
            leaf(at, float(rng.uniform(0.13, 0.19)), float(rng.uniform(0, 2 * math.pi)), float(rng.uniform(-0.4, 0.4)),
                 leafm if (i + j) % 3 else leaf2)
        if i % 2 == 0:  # a bunch on a short stalk from the arm, hanging out beside the wire
            hang = p + V((float(rng.uniform(-0.05, 0.05)), float(rng.choice([-0.17, 0.17])), -0.05))
            rod('stalk', p, hang, 0.006, shootm, verts=4)
            bunch(hang, float(rng.uniform(0.16, 0.22)))

join_all('wine')
export(out)
