"""Borobudur, as it stands in Java: a stepped pyramid of grey andesite, its five square terraces each walled with a
balustrade of little niches and stupas, their corners stepped in, a stair up the middle of each side through gates;
above them three round terraces carrying 72 bell-shaped stupas (32, 24 and 16; latticed in stone, here solid), round
the great stupa at the top. Built chunky, to read at map scale: its terraces half as tall again as they are, and its
stupas bigger, or at the map's size it would be a flat grey square. Blender z up; the east stair faces -y (the
export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
stone = mat('andesite', (0.46, 0.45, 0.42), 0.95); dark = mat('andesite_dark', (0.33, 0.33, 0.31), 0.95)
moss = mat('moss', (0.40, 0.42, 0.36), 0.95)
grass = mat('grass', (0.32, 0.46, 0.22), 1.0)


def stepped(name, half, h, z, m, step=0.12):
    # A square terrace `half` metres from its middle to each side, its corners stepped in twice (the plan's indented
    #  corners): a cross of two boxes and a square between them, a little smaller.
    box(f'{name}_a', (2 * half, 2 * half * (1 - 2 * step), h), (0, 0, z + h / 2), m)
    box(f'{name}_b', (2 * half * (1 - 2 * step), 2 * half, h), (0, 0, z + h / 2), m)
    box(f'{name}_c', (2 * half * (1 - step), 2 * half * (1 - step), h), (0, 0, z + h / 2), m)


def bell(name, x, y, z, r, m, spire=True, segs=10):
    # A stupa: a lotus cushion, the bell, a square box on top (the harmika) and its spire.
    lathe(name, [(r * 1.08, 0), (r * 1.08, r * 0.2), (r, r * 0.75), (r * 0.72, r * 1.2), (0, r * 1.44)], (x, y, z), m,
          segs=segs)
    if spire:
        box(f'{name}_harmika', (r * 0.5, r * 0.5, r * 0.3), (x, y, z + r * 1.5), m)
        lathe(f'{name}_spire', [(r * 0.16, 0), (0, r * 0.9)], (x, y, z + r * 1.62), m, segs=6)


box('lawn', (132.0, 132.0, 0.4), (0, 0, 0.2), grass)
Z = 0.4
# the five square terraces: the base (its hidden foot) and four galleries, each with its balustrade
TERR = ((61.5, 6.0), (55.0, 5.4), (49.5, 5.1), (44.0, 5.1), (38.5, 5.1))
z = Z
for k, (half, h) in enumerate(TERR):
    stepped(f'terrace{k}', half, h, z, stone if k % 2 == 0 else dark)
    z += h
    # the balustrade: a low wall a little in from the edge, with a row of small stupas on it
    bh = 1.6
    inner = half - 1.4
    for s, (sx, sy) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
        if sx:
            box(f'bal{k}_{s}', (0.9, 2 * inner * (1 - 0.24), bh), (sx * inner, 0, z + bh / 2), stone)
        else:
            box(f'bal{k}_{s}', (2 * inner * (1 - 0.24), 0.9, bh), (0, sy * inner, z + bh / 2), stone)
        n = 7
        for i in range(n):
            t = (i - (n - 1) / 2) / ((n - 1) / 2) * inner * (1 - 0.3)
            if abs(t) < 4.0:
                continue  # the gate
            x, y = (sx * inner, t) if sx else (t, sy * inner)
            lathe(f'bal{k}_{s}_{i}', [(0.6, 0), (0.4, 0.6), (0, 1.3)], (x, y, z + bh), stone, segs=5)
        # the gate over the stair
        x, y = sx * inner, sy * inner
        box(f'gate{k}_{s}', (4.5 if sy else 1.6, 4.5 if sx else 1.6, 3.4), (x, y, z + 1.7), dark)
        lathe(f'gate{k}_{s}_top', [(1.4, 0), (0, 1.6)], (x, y, z + 3.4), dark, segs=6)
# the stairs: up the middle of each side, from the lawn to the round terraces
top_sq = z
for s, (sx, sy) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
    steps = 7
    for i in range(steps):
        d = 61.5 + 3.0 - (61.5 + 3.0 - 26.0) * i / steps
        h = (top_sq - Z) * (i + 1) / steps
        dx = (61.5 + 3.0 - 26.0) / steps
        if sx:
            box(f'stair{s}_{i}', (dx, 3.2, h), (sx * (d - dx / 2), 0, Z + h / 2), dark)
        else:
            box(f'stair{s}_{i}', (3.2, dx, h), (0, sy * (d - dx / 2), Z + h / 2), dark)
# the three round terraces, each a low drum, and their latticed stupas
ROUND = ((27.0, 2.2, 32, 24.2), (21.0, 2.2, 24, 18.4), (15.0, 2.2, 16, 12.6))
for k, (r, h, n, ring) in enumerate(ROUND):
    cyl(f'round{k}', r, h, (0, 0, z + h / 2), stone, verts=32)
    z += h
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        bell(f'stupa{k}_{i}', ring * math.cos(a), ring * math.sin(a), z, 2.1, moss if i % 3 == 0 else dark, segs=8)
# the great stupa at the top
bell('great', 0, 0, z, 8.0, stone, segs=16)
join_all('borobudur')
export(out)
