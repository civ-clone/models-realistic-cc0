"""Shared by the natural wonders' scripts: a landform built as a height field over one map square, its faces coloured
by what lies there (snow, rock, forest, sand...), each from a tiling noise texture. Each wonder is built on a square
SQUARE metres across, centred on the origin, z up, so the map can fit any of them to its square the same way; heights
are made up to read at map scale (a real mountain on a square that size would be a low bump), not measured."""
import bpy, bmesh, math
import numpy as np
from common import *

SQUARE = 100.0  # metres across the square each natural wonder is built on
HALF = SQUARE / 2


def noise(x, y, cells, seed, span=SQUARE):
    """Smooth value noise at the points x, y (arrays, metres), about -1 to 1: random values on a grid `cells` across
    the span, taken between them smoothly. The same seed gives the same noise each run."""
    g = np.random.default_rng(seed).random((cells + 2, cells + 2)) * 2 - 1
    u = (np.asarray(x) / span + 0.5) * cells; v = (np.asarray(y) / span + 0.5) * cells
    u = np.clip(u, 0, cells + 0.999); v = np.clip(v, 0, cells + 0.999)
    i = np.floor(u).astype(int); j = np.floor(v).astype(int); fu = u - i; fv = v - j
    fu = fu * fu * (3 - 2 * fu); fv = fv * fv * (3 - 2 * fv)
    a = g[i, j] * (1 - fu) + g[i + 1, j] * fu; b = g[i, j + 1] * (1 - fu) + g[i + 1, j + 1] * fu
    return a * (1 - fv) + b * fv


def fbm(x, y, seed, cells=(4, 8, 16, 32), fall=0.5):
    """Several scales of noise added, each `fall` times the last, about -1 to 1."""
    acc = 0; w = 1.0; tot = 0
    for k, c in enumerate(cells):
        acc = acc + w * noise(x, y, c, seed + 101 * k); tot += w; w *= fall
    return acc / tot


def surface(name, height, paint, mats, n=96, half=HALF, floor=0.0, uv=20.0):
    """A height field over the square `half` metres each way from the origin, n cells across: height(X, Y) gives each
    point's height (arrays). Only the cells reaching above `floor` are made, so its edge comes down to the floor (the
    ground, or the sea bed under a draught) where the map's own terrain meets it, with no walls or base. paint(x, y, z,
    slope) gives each face's material, an index into mats, from its middle (arrays; slope 0 flat to 1 upright). Each
    quad is cut along its shorter diagonal so ridges keep their line. Texture coordinates are projected flat, uv metres
    to the texture."""
    xs = np.linspace(-half, half, n + 1)
    X, Y = np.meshgrid(xs, xs, indexing='ij')
    Z = np.maximum(height(X, Y), floor)
    keep = np.zeros((n, n), bool)
    for di in (0, 1):
        for dj in (0, 1):
            keep |= Z[di:n + di, dj:n + dj] > floor + 1e-6
    bm = bmesh.new(); verts = {}

    def v(i, j):
        if (i, j) not in verts:
            verts[(i, j)] = bm.verts.new((X[i, j], Y[i, j], Z[i, j]))
        return verts[(i, j)]
    tris = []
    for i in range(n):
        for j in range(n):
            if not keep[i, j]:
                continue
            a, b, c, d = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
            if abs(Z[a] - Z[c]) <= abs(Z[b] - Z[d]):
                tris += [(a, b, c), (a, c, d)]
            else:
                tris += [(a, b, d), (b, c, d)]
    faces = [bm.faces.new([v(*p) for p in t]) for t in tris]
    bm.normal_update()
    mid = np.array([[sum(Z[p] for p in t) / 3 for t in tris]])
    cx = np.array([sum(X[p] for p in t) / 3 for t in tris]); cy = np.array([sum(Y[p] for p in t) / 3 for t in tris])
    slope = np.array([1 - abs(f.normal.z) for f in faces])
    idx = paint(cx, cy, mid[0], slope)
    for f, k in zip(faces, idx):
        f.material_index = int(k)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    for m in mats:
        me.materials.append(m)
    planar_uv(o, uv)
    return o


def solid(name, verts_fn, m, segs=12, rings=8, uv=10.0):
    """A closed lumpy blob (a cloud of steam or smoke, a coral head): a UV sphere whose points verts_fn(theta, phi)
    moves (unit direction in, point out), with flat texture coordinates."""
    bm = bmesh.new()
    rows = [[bm.verts.new(verts_fn(2 * math.pi * j / segs, math.pi * k / rings)) for j in range(segs)]
            for k in range(1, rings)]
    top = bm.verts.new(verts_fn(0.0, 0.0)); bot = bm.verts.new(verts_fn(0.0, math.pi))
    for j in range(segs):
        bm.faces.new((top, rows[0][(j + 1) % segs], rows[0][j]))
        bm.faces.new((bot, rows[-1][j], rows[-1][(j + 1) % segs]))
        for k in range(len(rows) - 1):
            bm.faces.new((rows[k][j], rows[k][(j + 1) % segs], rows[k + 1][(j + 1) % segs], rows[k + 1][j]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); me.materials.append(m)
    planar_uv(o, uv); return o


def puff(name, at, r, m, seed, lump=0.25, squash=1.0, segs=12, rings=8):
    """A rounded puff of cloud (steam, smoke, a bush): a sphere of radius r at `at`, its surface lumped by noise,
    squashed in height by `squash`."""
    rng = np.random.default_rng(seed); ph = rng.random(6) * 2 * math.pi

    def p(t, f):
        d = (math.sin(f) * math.cos(t), math.sin(f) * math.sin(t), math.cos(f))
        k = 1 + lump * (math.sin(3 * t + ph[0]) * math.sin(2 * f + ph[1]) * 0.6 + math.sin(5 * t + ph[2]) * math.sin(
            4 * f + ph[3]) * 0.4)
        return (at[0] + r * k * d[0], at[1] + r * k * d[1], at[2] + r * k * d[2] * squash)
    return solid(name, p, m, segs, rings)


def texture(name, rgb, spread, seed, size=128, cells=(2, 4, 8), streaks=0.0):
    """A material with a tiling noise texture round a colour (common.noise_image), seeded."""
    return tex_mat(name, noise_image(name, size, rgb, spread, np.random.default_rng(seed), cells=cells, streaks=streaks))


def ridged(x, y, seed, cells=(4, 8, 16), fall=0.5):
    """Noise with sharp crests (1 less the size of smooth noise), about 0 to 1: craggy ridges."""
    acc = 0; w = 1.0; tot = 0
    for k, c in enumerate(cells):
        acc = acc + w * (1 - np.abs(noise(x, y, c, seed + 101 * k))); tot += w; w *= fall
    return acc / tot


def smax(a, b, k=0.6):
    """The higher of two heights, joined smoothly where they meet (within about 1/k metres)."""
    return np.logaddexp(k * a, k * b) / k


def conifer(name, x, y, h, m_trunk, m_leaf, z=0.0):
    """A conifer, h tall: a short trunk and a cone of foliage in two tiers."""
    lathe(f'{name}_trunk', [(0.08 * h, 0), (0.06 * h, 0.2 * h), (0, 0.22 * h)], (x, y, z), m_trunk, segs=5)
    lathe(f'{name}_low', [(0.26 * h, 0), (0.12 * h, 0.45 * h), (0, 0.55 * h)], (x, y, z + 0.15 * h), m_leaf, segs=7)
    lathe(f'{name}_top', [(0.18 * h, 0), (0, 0.45 * h)], (x, y, z + 0.55 * h), m_leaf, segs=7)
