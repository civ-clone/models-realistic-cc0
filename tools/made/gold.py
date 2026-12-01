"""Gold as it's found: three weathered rocks breaking through the ground, a vein of white quartz running through them
all, flecked and streaked with gold, and a few nuggets washed out at their foot. Blender z up. Args after --: OUT.glb"""
import bpy, sys, math, os, bmesh
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
rng = np.random.default_rng(1848)

# Smooth noise in 3D: values on a lattice, taken between its points smoothly (a cubic step), summed over octaves.
LATTICE = rng.random((32, 32, 32))
def noise(p):
    p = np.asarray(p, dtype=float) % 31
    i = np.floor(p).astype(int); t = p - i; t = t * t * (3 - 2 * t)
    v = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (t[..., 0] if dx else 1 - t[..., 0]) * (t[..., 1] if dy else 1 - t[..., 1]) * \
                    (t[..., 2] if dz else 1 - t[..., 2])
                v = v + w * LATTICE[(i[..., 0] + dx) % 32, (i[..., 1] + dy) % 32, (i[..., 2] + dz) % 32]
    return v
def fbm(p, octaves=4):
    p = np.asarray(p, dtype=float)
    return sum(noise(p * 2 ** k + 7.3 * k) / 2 ** k for k in range(octaves)) / (2 - 2 ** (1 - octaves)) - 0.5

# The vein: a slab of quartz, steep, along the outcrop through all three rocks (a plane through VEIN_AT, its normal VEIN_N), wandering
#  in thickness; gold where a second noise runs high within it, and thinly along its edges.
VEIN_AT = np.array([0.0, -0.08, 0.5]); VEIN_N = np.array([0.40, 0.88, 0.25]); VEIN_N = VEIN_N / np.linalg.norm(VEIN_N)
ROCK = np.array([0.56, 0.51, 0.45]); ROCK_DARK = np.array([0.30, 0.27, 0.24]); LICHEN = np.array([0.46, 0.47, 0.36])
QUARTZ = np.array([0.90, 0.88, 0.84]); GOLD = np.array([0.93, 0.70, 0.18]); GOLD_DARK = np.array([0.62, 0.42, 0.08])
def colour(p):
    """The colour at points p (n×3, metres): rock, darker in its cracks, a little lichen on top; the vein's quartz,
    and the gold in it."""
    n = fbm(p * 2.2); fine = fbm(p * 9 + 3.1, 3)
    c = ROCK[None] * (1 + 0.5 * n[:, None]) + (ROCK_DARK - ROCK)[None] * np.clip(-fine * 3, 0, 1)[:, None]
    top = np.clip((p[:, 2] - 0.5) * 1.5 + fbm(p * 4 + 11) * 2, 0, 1) * 0.5
    c = c * (1 - top[:, None]) + LICHEN[None] * top[:, None]
    d = np.abs((p - VEIN_AT[None]) @ VEIN_N); width = 0.2 + 0.1 * fbm(p * 3 + 5)
    quartz = np.clip((width - d) / 0.025, 0, 1)
    c = c * (1 - quartz[:, None]) + (QUARTZ[None] * (1 + 0.12 * fine[:, None])) * quartz[:, None]
    g = fbm(p * 6 + 19, 3) + 0.25 * fbm(p * 22 + 41, 2)
    edge = np.clip(1 - np.abs(d - width * 0.8) / 0.03, 0, 1)
    gold = np.clip((g - 0.02) / 0.06, 0, 1) * quartz + edge * np.clip((g + 0.05) / 0.08, 0, 1) * 0.8
    gc = GOLD[None] * (1 + 0.3 * fine[:, None]) + (GOLD_DARK - GOLD)[None] * np.clip(-fine * 2, 0, 1)[:, None]
    c = c * (1 - gold[:, None]) + gc * gold[:, None]
    return np.clip(c, 0, 1)

NLAT, NLON, TEX = 18, 36, 256
def rock(name, centre, radii, seed, sink):
    """A rock: a sphere of NLAT × NLON quads, pushed in and out by noise, as wide as radii, its lowest sink of it
    below the ground; its own texture, each texel the colour where its place on the sphere lands."""
    centre = np.array(centre); radii = np.array(radii)
    def surface(lat, lon):
        d = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1)
        r = 1 + 0.3 * fbm(d * 1.6 + seed) - 0.22 * np.abs(fbm(d * 3.5 + seed + 2, 3)) + 0.06 * fbm(d * 8 + seed + 4, 2)
        p = centre + d * radii * r[..., None]
        p[..., 2] = np.maximum(p[..., 2], -sink)  # its foot flat in the ground
        return p
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap')
    lat = np.linspace(-math.pi / 2, math.pi / 2, NLAT + 1); lon = np.linspace(0, 2 * math.pi, NLON + 1)
    LA, LO = np.meshgrid(lat, lon, indexing='ij')
    P = surface(LA, LO)
    verts = [[bm.verts.new(tuple(P[i, j])) for j in range(NLON + 1)] for i in range(NLAT + 1)]
    for i in range(NLAT):
        for j in range(NLON):
            f = bm.faces.new((verts[i][j], verts[i][j + 1], verts[i + 1][j + 1], verts[i + 1][j]))
            for l, (a, b) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                l[uv].uv = (b / NLON, a / NLAT)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)  # the poles' rings, each one point
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    # the texture: each texel's place on the surface, coloured
    v, u = np.mgrid[0:TEX, 0:TEX]
    tp = surface(-math.pi / 2 + (v + 0.5) / TEX * math.pi, (u + 0.5) / TEX * 2 * math.pi).reshape(-1, 3)
    rgb = colour(tp).reshape(TEX, TEX, 3)
    img = bpy.data.images.new(name, TEX, TEX)
    img.pixels.foreach_set(np.concatenate([rgb, np.ones((TEX, TEX, 1))], -1).astype(np.float32).ravel())
    img.pack()
    m = bpy.data.materials.new(name); m.use_nodes = True
    t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img
    b = m.node_tree.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.75
    m.node_tree.links.new(t.outputs['Color'], b.inputs['Base Color'])
    me.materials.append(m)
    return o

rock('rock-big', (0.0, 0.0, 0.45), (0.85, 0.65, 0.75), 3.0, 0.05)
rock('rock-left', (-0.95, 0.35, 0.25), (0.5, 0.45, 0.42), 9.0, 0.05)
rock('rock-right', (0.8, -0.45, 0.2), (0.45, 0.4, 0.35), 17.0, 0.05)

# Nuggets washed out at the rocks' foot: small lumps, all gold.
gold = mat('nugget', tuple(GOLD), rough=0.35, metal=1.0)
for k, (x, y, s) in enumerate(((0.55, 0.6, 0.09), (0.3, 0.8, 0.07), (-0.5, -0.5, 0.08), (1.05, 0.25, 0.06),
                               (-0.15, -0.75, 0.07), (0.75, 0.75, 0.05), (-1.3, 0.0, 0.06))):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s)
    for i, vv in enumerate(bm.verts):
        vv.co *= 0.75 + 0.5 * float(fbm(np.array(vv.co) * 30 + k * 5))
        vv.co.z *= 0.6
        vv.co += mathutils.Vector((x, y, s * 0.3))
    me = bpy.data.meshes.new(f'nugget{k}'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(f'nugget{k}', me); bpy.context.scene.collection.objects.link(o); me.materials.append(gold)

join_all('gold')
export(out)
