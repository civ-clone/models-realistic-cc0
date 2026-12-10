"""The Great Mosque of Djenné, as it stands in Mali: the mud-brick mosque on its raised plinth, the qibla wall to the
front with its three tall towers, each ribbed with pilasters that rise into cones, the middle one's crowned with an
ostrich egg; rows of buttress pilasters along every wall, each rising above the parapet to a rounded cone; and the
torons, the palm-wood beams left sticking out of the walls in rows. The prayer hall is at the front, its courtyard
behind, walled. Built chunky, to read at map scale. Blender z up; the qibla wall faces -y (the export's +z, the
front). Args after --: OUT.glb"""
import bpy, sys, math, os, bmesh
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
rng = np.random.default_rng(1907)
MUD = 12.0  # metres of wall to the mud texture's width
mud = tex_mat('mud', noise_image('mud', 256, (0.74, 0.56, 0.38), 0.07, rng, cells=(2, 4, 8), streaks=0.06))
plinth_mud = tex_mat('plinth', noise_image('plinth', 256, (0.78, 0.62, 0.44), 0.06, rng, cells=(2, 4, 8)))
court = tex_mat('court', noise_image('court', 256, (0.82, 0.68, 0.50), 0.05, rng, cells=(2, 4, 8)))
wood = mat('toron', (0.26, 0.18, 0.11), 0.9)
egg = mat('egg', (0.93, 0.91, 0.86), 0.5)
G = 3.0  # the plinth's height: the mosque stands on it


def mudbox(name, size, at, m=mud):
    o = box(name, size, at, m); planar_uv(o, MUD); return o


def frustum(name, w0, d0, w1, d1, z0, z1, x, y, m=mud):
    # A box narrowing as it rises, as mud walls are built: w0 x d0 at z0 to w1 x d1 at z1, its back face upright at y
    #  (it leans back only at its front and sides).
    bm = bmesh.new()
    def ring(w, d, z, front):
        return [bm.verts.new(p) for p in ((x - w / 2, front, z), (x + w / 2, front, z), (x + w / 2, y, z), (x - w / 2, y, z))]
    a = ring(w0, d0, z0, y - d0); b = ring(w1, d1, z1, y - d1)
    for i in range(4):
        bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    bm.faces.new(b); bm.faces.new(a[::-1])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); me.materials.append(m)
    planar_uv(o, MUD); return o


def pinnacle(name, x, y, z, r, rise, tip, segs=6):
    # A pilaster's head above the parapet: a round shaft, then a rounded cone.
    return lathe(name, [(r, 0), (r, rise), (r * 0.8, rise + tip * 0.45), (r * 0.45, rise + tip * 0.8), (0, rise + tip)],
                 (x, y, z), mud, segs=segs)


def toron(name, x, y, z, along):
    # A palm beam sticking out of the wall, 1.1 m out, along (x or y) the way it points, -1 or 1.
    dx, dy = along
    return box(name, (0.22 + abs(dx) * 1.1, 0.22 + abs(dy) * 1.1, 0.22), (x + dx * 0.55, y + dy * 0.55, z), wood)


# the plinth, with stairs up it at the front and the sides
mudbox('plinth', (84.0, 64.0, G), (0, 0, G / 2), plinth_mud)
for k, x in enumerate((-30.0, 30.0)):
    for s in range(3):
        mudbox(f'stair{k}_{s}', (7.0, 1.2, G * (3 - s) / 3), (x, -32.0 - 0.6 - 1.2 * s, G * (3 - s) / 6), plinth_mud)
for k, sx in enumerate((-1, 1)):
    for s in range(3):
        mudbox(f'side_stair{k}_{s}', (1.2, 7.0, G * (3 - s) / 3), (sx * (42.0 + 0.6 + 1.2 * s), -6.0, G * (3 - s) / 6), plinth_mud)
# the courtyard's floor, a little above the plinth's
mudbox('court', (70.0, 22.0, 0.2), (0, 17.0, G + 0.1), court)

# the prayer hall: its walls 9 m to the roof, 1 m of parapet above
W, Y0, Y1, H = 72.0, -26.0, 6.0, 10.0
mudbox('hall', (W, Y1 - Y0, H), (0, (Y0 + Y1) / 2, G + H / 2))
# the courtyard's walls behind it, lower
CW, CH = 1.4, 6.5
mudbox('court_back', (W, CW, CH), (0, 28.0 - CW / 2, G + CH / 2))
for sx in (-1, 1):
    mudbox(f'court_side{sx}', (CW, 28.0 - Y1, CH), (sx * (W / 2 - CW / 2), (Y1 + 28.0) / 2, G + CH / 2))
# a gate in the back wall, with a tower of its own
frustum('gate', 7.0, 3.0, 5.6, 2.2, G, G + 11.0, 0.0, 28.0 + 3.0)

# the qibla wall's three towers, standing out from it, ribbed with pilasters that rise into cones
TOWERS = (-21.0, 0.0, 21.0)
for t, x in enumerate(TOWERS):
    big = x == 0.0
    w, d, h = (9.0, 5.5, 20.0) if big else (7.5, 4.6, 17.0)
    frustum(f'tower{t}', w, d, w * 0.8, d * 0.75, G, G + h, x, Y0)
    top = G + h
    # its ribs: pilasters up the tower's face, standing proud of it, each running up past its top into a cone
    for r, dx in enumerate((-0.3, 0.0, 0.3)):
        rx = x + dx * w * 0.8
        frustum(f'tower{t}_rib{r}', 1.1, 0.7, 0.9, 0.6, G + 1.0, top, rx, Y0 - d * 0.75 + 0.05)
        tall = 5.0 if (r == 1) else 3.5
        if big and r == 1:
            tall = 6.5
        pinnacle(f'tower{t}_cone{r}', rx, Y0 - d * 0.75 - 0.3, top, 0.9 if r == 1 else 0.7, 0.6, tall)
        if r == 1:
            egg_o = lathe(f'tower{t}_egg', [(0, 0), (0.5, 0.15), (0.65, 0.55), (0.55, 1.0), (0.3, 1.3), (0, 1.4)],
                          (rx, Y0 - d * 0.75 - 0.3, top + 0.6 + tall - 0.05), egg, segs=8)
    # the back of its crown: a row of smaller cones along its top
    for k in (-1, 1):
        pinnacle(f'tower{t}_back{k}', x + k * w * 0.32, Y0 - 0.8, top, 0.5, 0.4, 2.2)
    # its torons, in rows up its face, between the ribs
    rows = int(h / 1.9)
    for row in range(rows):
        z = G + 2.0 + row * 1.9
        f = (z - G) / h  # the face leans back as it rises
        front = Y0 - d + (d - d * 0.75) * f
        for c, dx in enumerate((-0.15, 0.15)):
            toron(f'tower{t}_toron{row}_{c}', x + dx * w * 0.8, front, z, (0, -1))
        for sx in (-1, 1):  # and out of its sides
            ww = w + (w * 0.8 - w) * f
            toron(f'tower{t}_side{row}_{sx}', x + sx * ww / 2, Y0 - d * 0.5, z, (sx, 0))

# the buttress pilasters along the qibla wall between the towers, and along the hall's sides and back, rising above
#  the parapet into rounded cones; torons in rows between them
TOP = G + H
spans = []
for a, b in ((-W / 2, TOWERS[0] - 4.2), (TOWERS[0] + 4.2, TOWERS[1] - 5.0), (TOWERS[1] + 5.0, TOWERS[2] - 4.2), (TOWERS[2] + 4.2, W / 2)):
    n = max(1, int(round((b - a) / 2.7)))
    spans += [a + (b - a) * (i + 0.5) / n for i in range(n)]
for i, x in enumerate(spans):
    mudbox(f'front_pil{i}', (1.0, 1.0, H - 0.5), (x, Y0 - 0.5, G + (H - 0.5) / 2))
    pinnacle(f'front_pil{i}_cone', x, Y0 - 0.5, TOP - 0.5, 0.5, 0.9, 1.6)
for i in range(len(spans) - 1):
    a, b = spans[i], spans[i + 1]
    if b - a > 4.0:
        continue  # a tower between
    for z in (G + 3.2, G + 6.0, G + 8.6):
        toron(f'front_toron{i}_{z:.0f}', (a + b) / 2, Y0, z, (0, -1))
for sx in (-1, 1):
    n = 11
    for i in range(n):
        y = Y0 + 1.5 + (Y1 - Y0 - 3.0) * i / (n - 1)
        mudbox(f'side_pil{sx}_{i}', (1.0, 1.0, H - 0.5), (sx * (W / 2 + 0.5), y, G + (H - 0.5) / 2))
        pinnacle(f'side_pil{sx}_{i}_cone', sx * (W / 2 + 0.5), y, TOP - 0.5, 0.5, 0.9, 1.6)
        if i < n - 1:
            for z in (G + 4.0, G + 7.5):
                toron(f'side_toron{sx}_{i}_{z:.0f}', sx * W / 2, y + (Y1 - Y0 - 3.0) / (n - 1) / 2, z, (sx, 0))
    # the courtyard's side walls: lower pilasters
    for i in range(7):
        y = Y1 + 2.0 + (28.0 - Y1 - 4.0) * i / 6
        mudbox(f'court_pil{sx}_{i}', (0.9, 0.9, CH - 0.3), (sx * (W / 2 + 0.45), y, G + (CH - 0.3) / 2))
        pinnacle(f'court_pil{sx}_{i}_cone', sx * (W / 2 + 0.45), y, G + CH - 0.3, 0.45, 0.7, 1.3)
for i in range(16):
    x = -W / 2 + 2.0 + (W - 4.0) * i / 15
    if abs(x) < 4.5:
        continue  # the gate
    mudbox(f'back_pil{i}', (0.9, 0.9, CH - 0.3), (x, 28.0 + 0.45, G + (CH - 0.3) / 2))
    pinnacle(f'back_pil{i}_cone', x, 28.0 + 0.45, G + CH - 0.3, 0.45, 0.7, 1.3)
# the roof's parapet round the hall: a low wall at its edges, standing up from the roof
for name, size, at in (('parapet_front', (W, 0.8, 1.2), (0, Y0 + 0.4, TOP + 0.6)),
                       ('parapet_back', (W, 0.8, 1.2), (0, Y1 - 0.4, TOP + 0.6)),
                       ('parapet_l', (0.8, Y1 - Y0, 1.2), (-W / 2 + 0.4, (Y0 + Y1) / 2, TOP + 0.6)),
                       ('parapet_r', (0.8, Y1 - Y0, 1.2), (W / 2 - 0.4, (Y0 + Y1) / 2, TOP + 0.6))):
    mudbox(name, size, at)
# the roof's vents, little pots of fired clay in rows, as the real roof has: here a few low mud boxes
for i in range(5):
    for j in range(3):
        mudbox(f'vent{i}_{j}', (0.8, 0.8, 0.6), (-28.0 + 14.0 * i, Y0 + 7.0 + 9.0 * j, TOP + 0.3))
join_all('djenne')
export(out)
