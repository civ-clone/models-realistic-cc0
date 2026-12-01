"""A radio telescope for SETI, after the Green Bank Telescope: a great offset dish tipped up on its elevation axle,
carried by a wheeled alidade on a ring track, its feed arm curving up over the dish to the receiver room. Built
chunky, to read at map scale. Blender z up; the dish faces -y and up (the export's +z, the front). Args after --: OUT.glb"""
import bpy, sys, math, os, bmesh, mathutils
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
white = mat('white', (0.86, 0.87, 0.88), 0.5); grey = mat('grey', (0.55, 0.56, 0.58), 0.6, 0.3)
dark = mat('dark', (0.2, 0.2, 0.22), 0.7); concrete = mat('concrete', (0.62, 0.6, 0.56), 0.9)
# the ring track and a concrete apron
cyl('apron', 46.0, 1.0, (0, 0, 0.5), concrete, verts=48)
bpy.ops.mesh.primitive_torus_add(major_radius=32.0, minor_radius=1.0, major_segments=48, minor_segments=6, location=(0, 0, 1.4))
o = bpy.context.object; o.name = 'track'; o.data.materials.append(dark)
# the alidade: two tall box-frame towers either side, braced, on wheel trucks
for sx in (-1, 1):
    x = sx * 24.0
    for sy in (-1, 1):
        box(f'truck{sx}{sy}', (8.0, 6.0, 4.0), (x, sy * 20.0, 3.5), grey)
        rod(f'leg{sx}{sy}', (x, sy * 20.0, 5.0), (x, sy * 4.0, 62.0), 2.4, white, verts=8)
    for z in (20.0, 40.0):
        f = (z - 5.0) / 57.0
        y = 20.0 - 16.0 * f
        rod(f'tie{sx}{z}', (x, -y, z), (x, y, z), 1.4, white, verts=6)
        rod(f'brace{sx}{z}', (x, -y, z), (x, y * 0.6, z + 20.0 if z < 40 else 60.0), 1.0, white, verts=6)
    box(f'bearing{sx}', (6.0, 9.0, 7.0), (x, 0.0, 64.0), grey)
rod('base_tie_front', (-24.0, -20.0, 6.0), (24.0, -20.0, 6.0), 1.6, white, verts=6)
rod('base_tie_back', (-24.0, 20.0, 6.0), (24.0, 20.0, 6.0), 1.6, white, verts=6)
# the elevation axle and the counterweight behind
rod('axle', (-26.0, 0.0, 64.0), (26.0, 0.0, 64.0), 2.2, grey, verts=10)
box('counterweight', (30.0, 10.0, 14.0), (0.0, 16.0, 50.0), grey)
# the dish: a paraboloid, 100 across, tipped up 45 degrees to the sky, its rim's middle in front of the axle
tilt = math.radians(45)
R = 50.0; f_len = 60.0
bm = bmesh.new()
rings, segs = 10, 40
# two surfaces 1.2 apart (the back one lower), joined at the rim: built here, as solidify's output comes out in another
#  order from one run to the next
def surface(dz):
    centre = bm.verts.new((0, 0, dz))
    rows = [[bm.verts.new((R * i / rings * math.cos(2 * math.pi * j / segs), R * i / rings * math.sin(2 * math.pi * j / segs),
                           (R * i / rings) ** 2 / (4 * f_len) + dz)) for j in range(segs)] for i in range(1, rings + 1)]
    return centre, rows
front, back = surface(0.0), surface(-1.2)
for (centre, rows), flip in ((front, False), (back, True)):
    for j in range(segs):
        f = (centre, rows[0][j], rows[0][(j + 1) % segs])
        bm.faces.new(f[::-1] if flip else f)
    for i in range(rings - 1):
        for j in range(segs):
            f = (rows[i][j], rows[i + 1][j], rows[i + 1][(j + 1) % segs], rows[i][(j + 1) % segs])
            bm.faces.new(f[::-1] if flip else f)
for j in range(segs):
    a, b = front[1][-1][j], front[1][-1][(j + 1) % segs]
    c, d = back[1][-1][(j + 1) % segs], back[1][-1][j]
    bm.faces.new((a, d, c, b))
me = bpy.data.meshes.new('dish'); bm.to_mesh(me); bm.free()
dish = bpy.data.objects.new('dish', me); bpy.context.collection.objects.link(dish); me.materials.append(white)
# the dish faces -y and up: its axis tilted from straight up towards -y
dish.rotation_euler = (tilt, 0, 0); dish.location = (0.0, -6.0, 64.0 + 8.0)
bpy.context.view_layer.objects.active = dish; dish.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True)
# the backing structure: a box behind the dish, and struts from the axle and its bearings to the dish's back
box('backing', (30.0, 10.0, 20.0), (0.0, 12.0, 64.0), grey, rot=0)
def on_dish(x, y):
    # a point on the dish's back, in the world: the paraboloid at (x, y), tipped up and moved as the dish is
    p = mathutils.Matrix.Rotation(tilt, 3, 'X') @ mathutils.Vector((x, y, (x * x + y * y) / (4 * f_len) - 1.0))
    return tuple(mathutils.Vector((0.0, -6.0, 72.0)) + p)
rod('strut_centre', (0.0, 12.0, 64.0), on_dish(0.0, 0.0), 2.4, grey, verts=8)
for sx in (-1, 1):
    rod(f'strut{sx}', (sx * 24.0, 0.0, 64.0), on_dish(sx * 22.0, 0.0), 1.6, grey, verts=8)
    rod(f'strut_low{sx}', (sx * 24.0, 0.0, 64.0), on_dish(sx * 14.0, 20.0), 1.4, grey, verts=8)
# the feed arm: from the dish's lower rim, curving up and over in front of the dish to the receiver room
ax = mathutils.Vector((0, -math.sin(tilt), math.cos(tilt)))  # the dish's axis
rim_low = mathutils.Vector((0.0, -6.0, 72.0)) + mathutils.Matrix.Rotation(tilt, 3, 'X') @ mathutils.Vector((0, -R, R * R / (4 * f_len)))
focus = mathutils.Vector((0.0, -6.0, 72.0)) + ax * f_len
pts = [rim_low.lerp(focus, t) + ax * 14.0 * math.sin(math.pi * t) for t in (0, 0.25, 0.5, 0.75, 1.0)]
for i in range(4):
    rod(f'arm{i}', pts[i], pts[i + 1], 2.0 - 0.3 * i, white, verts=8)
box('receiver', (6.0, 6.0, 6.0), tuple(focus), white)
export(out)
