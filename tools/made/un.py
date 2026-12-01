"""The United Nations as its New York headquarters: the Secretariat's tall glass slab with its marble end walls, the
low General Assembly building beside it with its shallow dome, and a row of flagpoles in front, their flags hanging
still. Blender z up; the front faces -y (the export's +z). Args after --: OUT.glb"""
import bpy, sys, math, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
# a curtain-wall texture: blue-green glass in a grid of mullions and spandrels, one storey a row
size = 256
img = bpy.data.images.new('curtain', size, size)
y, x = np.mgrid[0:size, 0:size]
glass = np.array([0.22, 0.38, 0.4]); frame = np.array([0.7, 0.72, 0.7]); spandrel = np.array([0.16, 0.22, 0.24])
rgb = np.empty((size, size, 3)); rgb[:] = glass
rgb[(y % 16) < 3] = spandrel
rgb[(x % 8) == 0] = frame
img.pixels = np.concatenate([rgb, np.ones((size, size, 1))], 2).astype(np.float32).ravel()
img.file_format = 'PNG'; img.pack()
curtain = bpy.data.materials.new('curtain'); curtain.use_nodes = True
t = curtain.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img
p = curtain.node_tree.nodes['Principled BSDF']; p.inputs['Roughness'].default_value = 0.2; p.inputs['Metallic'].default_value = 0.3
curtain.node_tree.links.new(t.outputs['Color'], p.inputs['Base Color'])
marble = mat('marble', (0.88, 0.87, 0.83), 0.6); stone = mat('stone', (0.78, 0.76, 0.7), 0.8)
roof = mat('roof', (0.4, 0.42, 0.44), 0.7); copper = mat('dome', (0.55, 0.6, 0.58), 0.5, 0.4)
grass = mat('lawn', (0.32, 0.45, 0.25), 0.95); paving = mat('paving', (0.68, 0.66, 0.62), 0.9)
# the plaza
box('plaza', (190.0, 120.0, 1.0), (0, 0, 0.5), paving)
box('lawn', (70.0, 40.0, 0.3), (55.0, 25.0, 1.15), grass)
# the Secretariat: 87 wide, 22 deep, 154 high; glass on its long faces, marble on its ends
W, D, H = 87.0, 22.0, 154.0
cx, cy = -40.0, 25.0
bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, cy, 1.0 + H / 2))
s = bpy.context.object; s.name = 'secretariat'; s.scale = (W, D, H); bpy.ops.object.transform_apply(scale=True)
s.data.materials.append(curtain); s.data.materials.append(marble)
uv = s.data.uv_layers.active.data
for poly in s.data.polygons:
    n = poly.normal
    if abs(n.y) > 0.5:  # the long faces: the curtain, tiled storey by storey
        for li in poly.loop_indices:
            v = s.data.vertices[s.data.loops[li].vertex_index].co
            uv[li].uv = ((v.x - cx) / 8.0 * 0.5, (v.z - 1.0) / 64.0 * 1.0)
        poly.material_index = 0
    else:
        poly.material_index = 1
box('secretariat_cap', (W + 1.0, D + 1.0, 3.0), (cx, cy, 1.0 + H + 1.5), roof)
# the General Assembly: a long low building, and its shallow dome
ga_x, ga_y = 45.0, -25.0
box('assembly', (90.0, 40.0, 24.0), (ga_x, ga_y, 13.0), marble)
box('assembly_roof', (92.0, 42.0, 2.0), (ga_x, ga_y, 26.0), roof)
# the dome, a flattened half-sphere, built here: Blender's own sphere comes out in another order from one run to the next
import bmesh
bm = bmesh.new()
segs, rings, R = 24, 6, 14.0
top = bm.verts.new((ga_x, ga_y, 24.0 + R * 0.45))
rows = [[bm.verts.new((ga_x + R * math.sin(math.pi / 2 * i / rings) * math.cos(2 * math.pi * j / segs),
                       ga_y + R * math.sin(math.pi / 2 * i / rings) * math.sin(2 * math.pi * j / segs),
                       24.0 + R * 0.45 * math.cos(math.pi / 2 * i / rings))) for j in range(segs)] for i in range(1, rings + 1)]
for j in range(segs):
    bm.faces.new((top, rows[0][j], rows[0][(j + 1) % segs]))
for i in range(rings - 1):
    for j in range(segs):
        bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][(j + 1) % segs], rows[i][(j + 1) % segs]))
me = bpy.data.meshes.new('dome'); bm.to_mesh(me); bm.free()
d = bpy.data.objects.new('dome', me); bpy.context.collection.objects.link(d); me.materials.append(copper)
# the conference building: a long low block joining them by the river side
box('conference', (70.0, 18.0, 14.0), (5.0, 48.0, 8.0), stone)
# the flagpoles along the front, each flag hanging still from its pole's top, as on a day with no wind
pole = mat('pole', (0.75, 0.75, 0.75), 0.4, 0.8)
cols = [(0.8, 0.2, 0.2), (0.2, 0.35, 0.75), (0.95, 0.8, 0.2), (0.2, 0.6, 0.3), (0.95, 0.95, 0.95)]
for i in range(16):
    x = -85.0 + i * 8.5
    rod(f'pole{i}', (x, -55.0, 1.0), (x, -55.0, 16.0), 0.25, pole, verts=6)
    box(f'flag{i}', (1.2, 0.15, 3.4), (x + 0.85, -55.0, 14.2), mat(f'flag{i % 5}', cols[i % 5], 0.8))
export(out)
