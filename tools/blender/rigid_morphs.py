"""rigid_morphs.py : a model whose author animated rigid parts by morph targets (a vertex cache: a target a frame), made
into the same movement of nodes, which a cut keeps and civ.one's map plays: models-realistic-by's pumpjack, whose
walking beam, horsehead and pitman arms rock so.

Args (after --): GLB OUT.glb. Each mesh with shape keys is split into its loose pieces (by its points' places, welded);
each piece that moves (any point more than MOVES of the model's size from where it was at the first frame) is fitted, frame by frame over
the scene's frames, with the turn and shift that best carry its first frame's points to that frame's (least squares,
Kabsch), and becomes a node of its own keyed so, named after its mesh and its number. A piece no better fitted
than left still (its worst point off by three quarters of its furthest move or more: a thin cable that bends) is left
still, as its first frame has it. The build fails where a piece
doesn't move near enough rigidly (a point further than RIGID of the model's size from where the fit puts it). The rest of each
mesh stays as it was, without shape keys. Only reads GLB as data (Blender is started with -Y and factory settings)."""
import bpy, bmesh, sys, os, math, mathutils
import numpy as np

MOVES = 1e-3  # how far (a share of the model's size) a point must move for its piece to be moving
RIGID = 0.015  # how far a point may be from where its piece's fitted turn and shift put it (thin cables bend a little)
args = sys.argv[sys.argv.index("--") + 1:]
src, out = args[:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=src)
meshes = [o for o in sc.objects if o.type == "MESH"]
pts0 = np.array([tuple(o.matrix_world @ v.co) for o in meshes for v in o.data.vertices])
size = float(np.linalg.norm(pts0.max(0) - pts0.min(0)))
morphed = [o for o in meshes if o.data.shape_keys and o.data.shape_keys.animation_data]
if not morphed:
    raise RuntimeError("Error: nothing here moves by morph targets")
frames = range(sc.frame_start, sc.frame_end + 1)
f0 = sc.frame_start


def kabsch(a, b):
    """The turn R and shift t carrying points a onto b (least squares): b ≈ a @ R.T + t."""
    ca, cb = a.mean(0), b.mean(0)
    h = (a - ca).T @ (b - cb)
    u, _, vt = np.linalg.svd(h)
    d = np.sign(np.linalg.det(vt.T @ u.T))
    r = vt.T @ np.diag([1, 1, d]) @ u.T
    return r, cb - ca @ r.T


def evaluated(o, f):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg); m = e.to_mesh()
    p = np.array([tuple(v.co) for v in m.vertices]); e.to_mesh_clear()
    return p


made, worst, still = [], 0.0, []
for o in morphed:
    me = o.data
    # its loose pieces, by its points' places (welded), each as a list of its own point numbers
    co = np.array([tuple(v.co) for v in me.vertices])
    key = {tuple(np.round(c / (size * 1e-6)).astype(np.int64)): i for i, c in enumerate(co)}
    weld = np.array([key[tuple(np.round(c / (size * 1e-6)).astype(np.int64))] for c in co])
    parent = list(range(len(co)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for p in me.polygons:
        vs = [weld[v] for v in p.vertices]
        for v in vs[1:]:
            a, b = find(vs[0]), find(v)
            if a != b:
                parent[max(a, b)] = min(a, b)
    piece_of = np.array([find(weld[i]) for i in range(len(co))])
    track = {f: evaluated(o, f) for f in frames}
    base = track[f0]
    moving = []
    for k in sorted(set(piece_of.tolist())):
        idx = np.nonzero(piece_of == k)[0]
        if max(np.abs(track[f][idx] - base[idx]).max() for f in frames) > MOVES * size:
            moving.append(idx)
    # each moving piece split off into its own object, at its first frame's shape, keyed by its fitted turn and shift
    split = []
    for n, idx in enumerate(moving):
        fits, err_most = {}, 0.0
        for f in frames:
            r, t = kabsch(base[idx], track[f][idx])
            err = np.linalg.norm(base[idx] @ r.T + t - track[f][idx], axis=1).max()
            fits[f] = (r, t); err_most = max(err_most, err)
        moved = max(np.linalg.norm(track[f][idx] - base[idx], axis=1).max() for f in frames)
        if err_most >= 0.75 * moved:  # no better fitted than left still (a thin cable bending): left still
            still.append(f"{o.name} piece of {len(idx)} points (moves {moved / size:.4f}, fits {err_most / size:.4f})")
            continue
        if err_most > RIGID * size:
            raise RuntimeError(f"Error: a piece of {o.name} doesn't move rigidly ({err_most / size:.4f} of its size off)")
        worst = max(worst, err_most / size)
        bm = bmesh.new(); bm.from_mesh(me)  # its points as they are at the first frame, its own mesh (no shape keys)
        keep = set(idx.tolist())
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context="VERTS")
        piece = bpy.data.meshes.new(f"{o.name}_{n}"); bm.to_mesh(piece); bm.free()
        lookup = {i: j for j, i in enumerate(sorted(keep))}
        for i in keep:
            piece.vertices[lookup[i]].co = mathutils.Vector(base[i])
        node = bpy.data.objects.new(f"{o.name}_{n}", piece); sc.collection.objects.link(node)
        node.parent = o.parent; node.matrix_parent_inverse = mathutils.Matrix(); node.matrix_basis = o.matrix_basis.copy()
        # keyed in the original's own space: a turn and shift of its first frame's points
        node.rotation_mode = "QUATERNION"
        for f, (r, t) in fits.items():
            m = mathutils.Matrix(np.vstack([np.hstack([r, t[:, None]]), [0, 0, 0, 1]]).tolist())
            node.matrix_basis = o.matrix_basis @ m
            node.keyframe_insert("location", frame=f); node.keyframe_insert("rotation_quaternion", frame=f)
            node.keyframe_insert("scale", frame=f)
        made.append(node.name); split.append(idx)
    # the rest of the mesh, without the pieces split off or its shape keys
    bm = bmesh.new(); bm.from_mesh(me)
    gone = set(i for idx in split for i in idx.tolist())
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index in gone], context="VERTS")
    o.shape_key_clear()
    bm.to_mesh(me); bm.free()
sc.frame_set(f0)
print("RIGID", len(made), "pieces made nodes; worst fit", round(worst, 4), "of its size; left still:", still)
# one clip, every moving node in it: each new node's keys pushed onto an NLA track named as the author's own clip's
#  (the pumpjack's "Object_0", which moves its crank and rod), which the exporter merges into one animation
clip = next((t.name for o in sc.objects if o.animation_data for t in o.animation_data.nla_tracks), "morphs")
for o in sc.objects:
    ad = o.animation_data
    if o.name in made and ad and ad.action:
        tr = ad.nla_tracks.new(); tr.name = clip
        tr.strips.new(clip, int(ad.action.frame_range[0]), ad.action)
        ad.action = None
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_animations=True,
                          export_animation_mode="NLA_TRACKS", export_image_format="AUTO", export_yup=True)
