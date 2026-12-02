"""node_clips.py : the rigged copy of a model whose source moves its rigid parts as nodes (no skin), for civ.one's 3D
map, as its roster entry's `clips` says: a special such as models-realistic-by's pumpjack, whose author animated its
beam and cranks so.

Args (after --): KEPT.glb SPEC.json OUT.glb. KEPT is the model as cut, staged with its hierarchy kept (normalise.py's
`keep`), so its parts are nodes its clips move; SPEC is {"clips": {role: [clip, first frame, last frame]}}, frames at
24 a second as Blender counts them, as the roster gives them. OUT is KEPT with only those clips, each named for its
role and starting at frame 0 (its keys before its first frame and after its last left out; a loop closed by a key a
frame after its last, as its first, so it comes round without a jump), every node they move named
(the map plays a node's clip by its name). Its meshes, materials and textures are KEPT's, untouched.
Only reads KEPT as data; no scripts from it run (Blender is started with -Y and factory settings)."""
import bpy, sys, os, json

LOOPS = {"idle", "move", "work"}  # the roles that loop, as civ.one's map plays them
args = sys.argv[sys.argv.index("--") + 1:]
kept, spec_path, out = args[:3]
spec = json.load(open(spec_path))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=kept)
if any(o.type == "ARMATURE" for o in sc.objects):
    raise RuntimeError("Error: this model has a skeleton: its clips are rigged by clips.py")

keep = {}
for role, (name, first, last) in spec["clips"].items():
    act = bpy.data.actions.get(name)
    if act is None:
        raise RuntimeError(f"Error: there's no clip {name!r}")
    if not 0 <= first < last:
        raise RuntimeError(f"Error: clip {name!r}'s frames should run forwards from 0 or after")
    keep[act] = (role, first, last)
for act in list(bpy.data.actions):  # the clips it doesn't keep, gone
    if act not in keep:
        bpy.data.actions.remove(act)

moved = set()
for o in sc.objects:
    ad = o.animation_data
    if not ad:
        continue
    acts = {ad.action} | {s.action for t in ad.nla_tracks for s in t.strips}
    if any(a in keep for a in acts if a):
        moved.add(o.name)
    for t in list(ad.nla_tracks):  # the importer's tracks, named for the old clips: the exporter takes the actions
        ad.nla_tracks.remove(t)

for act, (role, first, last) in keep.items():
    curves = [fc for layer in getattr(act, "layers", []) for strip in layer.strips
              for bag in strip.channelbags for fc in bag.fcurves] or list(getattr(act, "fcurves", []))
    for fc in curves:
        ends = (fc.evaluate(first), fc.evaluate(last))  # keyed exactly at its window's ends, whatever keys it had
        fc.keyframe_points.insert(first, ends[0], options={"FAST"}); fc.keyframe_points.insert(last, ends[1], options={"FAST"})
        for k in list(fc.keyframe_points)[::-1]:
            if not first <= k.co.x <= last:
                fc.keyframe_points.remove(k)
        for k in fc.keyframe_points:
            k.co.x -= first; k.handle_left.x -= first; k.handle_right.x -= first
        if role in LOOPS and len(fc.keyframe_points):  # a loop closes: a key a frame after its last, as its first
            fc.keyframe_points.insert(last - first + 1, fc.keyframe_points[0].co.y, options={"FAST"})
    act.name = role
sc.frame_start = 0; sc.frame_set(0)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_animations=True,
                          export_image_format="JPEG", export_jpeg_quality=88, export_yup=True)
print("NODE CLIPS", {r: [f, l] for r, f, l in keep.values()}, "nodes moved", sorted(moved))
