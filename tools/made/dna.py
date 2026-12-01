"""A double helix monument for the Cure for Cancer: a stepped stone plinth, the helix a bronze and a silver
backbone, and coloured base pairs. Blender z up; the export turns it to glTF's y up. Args after --: OUT.glb"""
import bpy, sys, math, os
sys.path.insert(0, os.path.dirname(__file__)); from common import *
out = sys.argv[sys.argv.index('--') + 1]
reset()
stone = mat('stone', (0.62, 0.6, 0.56)); dark = mat('stone_dark', (0.42, 0.41, 0.38))
for i, (w, d, h) in enumerate(((7.0, 5.4, 0.5), (5.6, 4.2, 0.5), (3.2, 3.2, 1.2))):
    z = sum(x[2] for x in ((7.0, 5.4, 0.5), (5.6, 4.2, 0.5), (3.2, 3.2, 1.2))[:i])
    box(f'plinth{i}', (w, d, h), (0, 0, z + h / 2), stone if i < 2 else dark)
base = 2.2; height = 7.5; turns = 1.75; R = 1.1; steps = 64
bronze = mat('bronze', (0.55, 0.38, 0.18), 0.4, 0.8); silver = mat('silver', (0.75, 0.76, 0.78), 0.35, 0.8)
pairs = [mat('base_a', (0.78, 0.16, 0.12), 0.5), mat('base_t', (0.15, 0.3, 0.75), 0.5), mat('base_g', (0.2, 0.6, 0.25), 0.5), mat('base_c', (0.9, 0.75, 0.15), 0.5)]
def at(t, phase):
    a = 2 * math.pi * turns * t + phase
    return (R * math.cos(a), R * math.sin(a), base + height * t)
for s, (phase, m) in enumerate(((0.0, bronze), (math.pi * 0.8, silver))):
    pts = [at(i / steps, phase) for i in range(steps + 1)]
    for i in range(steps):
        rod(f'strand{s}_{i}', pts[i], pts[i + 1], 0.2, m, verts=8)
rungs = 14
for i in range(rungs):
    t = (i + 0.5) / rungs
    a, b = at(t, 0.0), at(t, math.pi * 0.8)
    mid = tuple((x + y) / 2 for x, y in zip(a, b))
    rod(f'rung{i}a', a, mid, 0.09, pairs[i % 4], verts=6); rod(f'rung{i}b', mid, b, 0.09, pairs[(i + 1) % 4], verts=6)
export(out)
