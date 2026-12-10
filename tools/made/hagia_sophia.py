"""Hagia Sophia, as it stands in Istanbul, seen from the south: the great shallow dome on its drum ringed with windows,
carried on a square of piers whose buttresses stand out to the north and south, the two half-domes either side of it
along the nave (west and east), each with its smaller exedrae, over the aisles' lower block; the walls a pinkish
ochre, the domes lead grey; and its four minarets, one at each corner, slim and pencil-pointed. Built chunky, to read
at map scale. Blender z up; the nave runs along x, the south front faces -y (the export's +z, the front).
Args after --: OUT.glb"""
import bpy, sys, math, os, bmesh
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
wall = mat('wall', (0.80, 0.58, 0.46), 0.9); wall_dark = mat('wall_dark', (0.66, 0.46, 0.36), 0.9)
lead = mat('lead', (0.47, 0.50, 0.53), 0.55, 0.4); stone = mat('stone', (0.84, 0.82, 0.76), 0.8)
glass = mat('window', (0.12, 0.12, 0.14), 0.4); gold = mat('gold', (0.78, 0.62, 0.25), 0.4, 0.8)
court = mat('court', (0.70, 0.68, 0.62), 0.95)


def dome_part(name, c, r, h, a0, a1, m, segs=24, rings=6):
    # A dome's surface over the azimuths a0..a1 (radians, from +x), its section a quarter ellipse r across and h high,
    #  standing on c; closed across its open side by a flat wall where it's less than a whole dome.
    whole = abs((a1 - a0) - 2 * math.pi) < 1e-9
    cols = segs if whole else segs + 1
    bm = bmesh.new()
    top = bm.verts.new((c[0], c[1], c[2] + h))
    rows = []
    for k in range(rings):
        e = math.pi / 2 * k / rings
        rows.append([bm.verts.new((c[0] + r * math.cos(e) * math.cos(a0 + (a1 - a0) * j / segs),
                                   c[1] + r * math.cos(e) * math.sin(a0 + (a1 - a0) * j / segs), c[2] + h * math.sin(e)))
                     for j in range(cols)])
    for k in range(rings):
        a = rows[k]; b = rows[k + 1] if k + 1 < rings else None
        for j in range(segs):
            j1 = (j + 1) % cols
            if b is None:
                bm.faces.new((a[j], a[j1], top))
            else:
                bm.faces.new((a[j], a[j1], b[j1], b[j]))
    if not whole:  # the flat back: down its open edge's two halves, and across the bottom
        edge = [rows[k][0] for k in range(rings)] + [top] + [rows[k][-1] for k in reversed(range(rings))]
        bm.faces.new(edge[::-1])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); me.materials.append(m); return o


# a paved court for it to stand on
box('court', (108.0, 84.0, 0.6), (0, 0, 0.3), court)
Z = 0.6
# the aisles' block round the nave, with the narthex's lower block to the west
box('block', (70.0, 66.0, 22.0), (2.0, 0, Z + 11.0), wall)
box('narthex', (10.0, 60.0, 16.0), (-38.0, 0, Z + 8.0), wall)
box('exonarthex', (6.0, 56.0, 11.0), (-45.0, 0, Z + 5.5), wall_dark)
box('block_roof', (68.0, 64.0, 1.2), (2.0, 0, Z + 22.6), lead)
box('narthex_roof', (10.4, 60.4, 1.0), (-38.0, 0, Z + 16.5), lead)
# the square under the dome, its north and south walls up to the pendentives, with their great arches' tympana
box('square', (34.0, 36.0, 14.0), (0, 0, Z + 22.0 + 7.0), wall)
# the buttresses standing out north and south, two each side
for sy in (-1, 1):
    for sx in (-1, 1):
        box(f'buttress{sx}{sy}', (8.0, 12.0, 32.0), (sx * 15.0, sy * 39.0, Z + 16.0), wall_dark)
        box(f'buttress_top{sx}{sy}', (8.4, 12.4, 1.0), (sx * 15.0, sy * 39.0, Z + 32.5), lead)
        rod(f'flyer{sx}{sy}', (sx * 15.0, sy * 34.0, Z + 30.0), (sx * 15.0, sy * 18.5, Z + 35.0), 1.6, wall_dark, verts=6)
    # the tympanum's rows of windows
    for row, z in enumerate((Z + 26.0, Z + 31.0)):
        for i in range(7 if row == 0 else 5):
            n = 7 if row == 0 else 5
            box(f'tymp_win{sy}{row}{i}', (2.0, 0.4, 3.0), ((i - (n - 1) / 2) * 4.0, sy * 18.05, z), glass)
    # the aisles' windows
    for i in range(10):
        for z in (Z + 6.0, Z + 15.0):
            box(f'aisle_win{sy}{i}{z:.0f}', (1.8, 0.4, 3.2), (-27.0 + 6.4 * i, sy * 33.05, z), glass)
# the drum, ringed with forty windows between its buttresses, and the dome on it
DZ = Z + 36.0
cyl('drum', 17.0, 3.0, (0, 0, DZ + 1.5), wall, verts=40)
for i in range(20):
    a = 2 * math.pi * (i + 0.5) / 20
    box(f'drum_win{i}', (1.4, 0.6, 2.0), (17.0 * math.cos(a), 17.0 * math.sin(a), DZ + 1.5), glass, rot=a + math.pi / 2)
    a = 2 * math.pi * i / 20
    box(f'drum_rib{i}', (1.4, 1.4, 3.2), (17.4 * math.cos(a), 17.4 * math.sin(a), DZ + 1.6), wall_dark, rot=a)
dome_part('dome', (0, 0, DZ + 3.0), 16.6, 13.0, 0.0, 2 * math.pi, lead, segs=32, rings=7)
rod('finial', (0, 0, DZ + 15.8), (0, 0, DZ + 19.0), 0.35, gold, verts=6)
# the two half-domes along the nave, each with its two small exedrae, stepping down from the dome
for sx, a0 in ((-1, math.pi / 2), (1, -math.pi / 2)):
    hx = sx * 17.0
    box(f'half_wall{sx}', (2.0, 34.0, 8.0), (hx, 0, Z + 22.0 + 4.0), wall)
    dome_part(f'half_dome{sx}', (hx, 0, Z + 29.5), 16.0, 11.0, a0, a0 + math.pi, lead, segs=16, rings=6)
    for sy in (-1, 1):
        dome_part(f'exedra{sx}{sy}', (sx * 26.0, sy * 10.5, Z + 23.0), 7.0, 5.0, a0, a0 + math.pi, lead, segs=10, rings=4)
# the minarets: one at each corner, a slim shaft with a balcony or two, and a tall lead cone
for k, (x, y, h, balconies) in enumerate(((-48.0, -38.0, 56.0, 2), (-48.0, 38.0, 56.0, 2), (40.0, -38.0, 52.0, 1),
                                          (40.0, 38.0, 50.0, 1))):
    cyl(f'minaret_base{k}', 2.6, 8.0, (x, y, Z + 4.0), stone, verts=8)
    lathe(f'minaret{k}', [(1.7, 0), (1.5, h * 0.78)], (x, y, Z + 8.0), stone, segs=10)
    for b in range(balconies):
        bz = Z + 8.0 + h * (0.5 + 0.25 * b) - 3.0
        cyl(f'balcony{k}_{b}', 2.4, 0.9, (x, y, bz), stone, verts=10)
    lathe(f'minaret_cap{k}', [(1.7, 0), (0.25, h * 0.22), (0, h * 0.22 + 0.8)], (x, y, Z + 8.0 + h * 0.78), lead, segs=10)
join_all('hagia_sophia')
export(out)
