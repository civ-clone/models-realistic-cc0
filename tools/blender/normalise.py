"""Normalise cut models for civ.one's 3D map: front facing glTF +Z (Blender -Y), up +Y, base on the ground, centred,
real-world size in metres, JPEG textures. Static models are flattened into one mesh; models listed with "keep" keep
their hierarchy, skeleton and animations under a root node; "pose" freezes a rigged model in a clip's frame.

Args (after --): STAGE.json OUTDIR [key ...]
Each stage entry: src, measure ("height" or "along"), size (metres), turn (degrees about up, counter-clockwise from
above), optional mirror (true: its left and right swapped, across x, before it's turned, so a turn turns the mirrored
figure; for a figure made the wrong way round; not with keep), draught (metres: its origin at the waterline, this far
above its lowest point, as a ship floats), centre (true: its origin at its middle, as a fish swims, rather than on the
ground), tint (a list of changes to its texture's colour, each a turn of hue `h` in degrees and factors `s` and `v` of
saturation and value, made to the texels of the faces whose middles are in one of its `within` boxes, in metres in the
file's axes as it's staged, or to all of them; not with keep), keep (bool), pose ([action name, frame]), out (file name,
default <key>.glb), clip (a share of its height, over 0 and under 1: all of it below that height above its lowest point,
as it's turned, cut away before it's measured, so a building on a hill or slab stands cut flat at its walls' foot; not
with keep, matrix, draught or centre), and matrix (4x4, in Blender's axes): the staging to use as it is instead of the
one its own box gives, as split.py hands on for a body whose piece reached past it.
Writes OUTDIR/<out> and OUTDIR/<key>.json (extent in glTF axes, triangles, sha256, and the staging matrix it used, for
build.py to stage the model's source the same way where it keeps its skeleton and clips)."""
import bpy, sys, os, json, math, hashlib, mathutils
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:]
stage_path, outdir = args[0], args[1]
only = set(args[2:])
os.makedirs(outdir, exist_ok=True)
stage = json.load(open(stage_path))


def tint(mesh, changes):
    """Changes the colour of the texture mesh draws with (its first image), as the stage's tint says, before it's
    exported: each change to the texels of the faces whose middles are in one of its boxes (in the file's axes: x
    across, y up, z along), carried a few texels past their edges into the bake's margin, or to all of them."""
    images = [n.image for m in mesh.data.materials if m and m.use_nodes for n in m.node_tree.nodes
              if n.type == "TEX_IMAGE" and n.image]
    if not images:
        raise RuntimeError("Error: a tint needs a texture to change")
    img = images[0]
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)  # rows from the bottom, as Blender keeps them, and as its UVs count
    me = mesh.data
    me.calc_loop_triangles()
    uv = me.uv_layers.active.data
    tris = [(lt.polygon_index, [uv[k].uv[:] for k in lt.loops]) for lt in me.loop_triangles]

    def cover(faces):
        """The texels whose middles the faces' UV triangles cover."""
        out = np.zeros((h, w), dtype=bool)
        for f, t in tris:
            if faces is not None and f not in faces:
                continue
            t = np.array(t) * (w, h)
            x0, y0 = np.maximum(np.floor(t.min(axis=0)).astype(int), 0)
            x1, y1 = np.minimum(np.ceil(t.max(axis=0)).astype(int), (w - 1, h - 1))
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            (ax, ay), (bx, by), (cx, cy) = t
            d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(d) < 1e-12:
                continue
            l1 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / d
            l2 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / d
            out[y0:y1 + 1, x0:x1 + 1] |= (l1 >= 0) & (l2 >= 0) & (1 - l1 - l2 >= 0)
        return out

    everywhere = cover(None)
    for c in changes:
        if c.get("within"):
            faces = set()
            for p in me.polygons:
                m = (p.center.x, p.center.z, -p.center.y)  # the file's axes
                if any(all(b[a][0] <= m[k] <= b[a][1] for k, a in enumerate("xyz") if a in b) for b in c["within"]):
                    faces.add(p.index)
            if not faces:
                raise RuntimeError(f"Error: a tint's boxes hold no face's middle: {c['within']}")
            mask = cover(faces)
            for _ in range(3):  # into the bake's margin round them, which no face covers
                grow = mask.copy()
                grow[1:] |= mask[:-1]; grow[:-1] |= mask[1:]; grow[:, 1:] |= mask[:, :-1]; grow[:, :-1] |= mask[:, 1:]
                mask |= grow & ~everywhere
        else:
            mask = np.ones((h, w), dtype=bool)
        rgb = px[..., :3][mask]
        v = rgb.max(axis=1); lo = rgb.min(axis=1); span = v - lo
        s = np.where(v > 0, span / np.maximum(v, 1e-9), 0)
        r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
        safe = np.maximum(span, 1e-9)
        hue = np.where(v == r, ((g - b) / safe) % 6, np.where(v == g, (b - r) / safe + 2, (r - g) / safe + 4)) * 60
        hue = (hue + c.get("h", 0)) % 360
        s = np.clip(s * c.get("s", 1), 0, 1); v = np.clip(v * c.get("v", 1), 0, 1)
        k = lambda n: (n + hue / 60) % 6  # noqa: E731
        f = lambda n: v - v * s * np.clip(np.minimum(k(n), 4 - k(n)), 0, 1)  # noqa: E731
        px[..., :3][mask] = np.stack([f(5), f(3), f(1)], axis=1)
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.pack()  # so the export writes the changed pixels, not the file it was read from
    print("TINTED", img.name, w, h)


def world_points(objs):
    dg = bpy.context.evaluated_depsgraph_get(); pts = []
    for o in objs:
        e = o.evaluated_get(dg); m = e.to_mesh()
        pts += [o.matrix_world @ v.co for v in m.vertices]
        e.to_mesh_clear()
    return pts


for key, v in stage.items():
    if only and key not in only:
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=v["src"])
    junk = bpy.data.collections.get("glTF_not_exported")
    if junk:  # the importer's bone-display shapes
        for o in list(junk.objects):
            bpy.data.objects.remove(o)
    arms = [o for o in sc.objects if o.type == "ARMATURE"]
    if v.get("pose") and arms:
        name, frame = v["pose"]
        act = bpy.data.actions[name]
        ad = arms[0].animation_data or arms[0].animation_data_create()
        ad.action = act
        if getattr(ad, "action_slot", None) is None and getattr(act, "slots", None):
            ad.action_slot = act.slots[0]
        sc.frame_set(int(frame))
    else:
        # (one without a skeleton, its parts moved as nodes, stands as its pose's frame has them)
        sc.frame_set(int(v["pose"][1]) if v.get("pose") and not arms else 0)
        for a in arms:
            a.data.pose_position = "REST" if not v.get("keep") else "POSE"
    bpy.context.view_layer.update()
    meshes = [o for o in sc.objects if o.type == "MESH"]

    if v.get("keep"):
        root = bpy.data.objects.new("root", None); sc.collection.objects.link(root)
        for o in list(sc.objects):
            if o is not root and o.parent is None:
                o.parent = root
        target = root
    else:
        dg = bpy.context.evaluated_depsgraph_get()
        flat = []
        for o in meshes:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world)
            n = bpy.data.objects.new(o.name, me); sc.collection.objects.link(n); flat.append(n)
        for o in list(sc.objects):
            if o not in flat:
                bpy.data.objects.remove(o)
        for a in list(bpy.data.actions):
            bpy.data.actions.remove(a)
        for x in sc.objects: x.select_set(False)
        for o in flat: o.select_set(True)
        bpy.context.view_layer.objects.active = flat[0]
        if len(flat) > 1:
            bpy.ops.object.join()
        target = bpy.context.view_layer.objects.active
        target.name = key
        meshes = [target]

    if v.get("clip"):  # cut flat: all below this share of its height cut away, before it's measured
        if v.get("keep") or v.get("matrix") or "draught" in v or v.get("centre"):
            raise RuntimeError("Error: clip isn't for a model that keeps its hierarchy, is staged by matrix, or floats")
        import bmesh
        zs = [p.z for p in world_points(meshes)]
        z = min(zs) + float(v["clip"]) * (max(zs) - min(zs))
        bm = bmesh.new(); bm.from_mesh(target.data)  # (its mesh in world space: flattened above)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=(0, 0, z),
                               plane_no=(0, 0, 1), clear_inner=True)
        bm.to_mesh(target.data); bm.free(); target.data.update()

    # turn about the vertical, then scale and place
    bpy.context.view_layer.update()
    pts = world_points(meshes)
    mn = mathutils.Vector([min(p[i] for p in pts) for i in range(3)]); mx = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    centre = mathutils.Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
    turn = mathutils.Matrix.Rotation(math.radians(v.get("turn", 0)), 4, "Z")
    if v.get("mirror") and v.get("keep"):
        raise RuntimeError("Error: a model that keeps its hierarchy can't be mirrored (its root would be scaled by -1)")
    if v.get("mirror"):  # its left and right swapped, across its middle, before it's turned
        turn = turn @ mathutils.Matrix.Scale(-1, 4, (1, 0, 0))
    m1 = turn @ mathutils.Matrix.Translation(-centre)
    pts1 = [m1 @ p for p in pts]
    ext = {ax: max(p[i] for p in pts1) - min(p[i] for p in pts1) for i, ax in enumerate("xyz")}
    measured = ext["z"] if v["measure"] == "height" else ext["y"]
    s = v["size"] / measured
    m2 = mathutils.Matrix.Scale(s, 4) @ m1
    pts2 = [m2 @ p for p in pts]
    mn2 = mathutils.Vector([min(p[i] for p in pts2) for i in range(3)]); mx2 = mathutils.Vector([max(p[i] for p in pts2) for i in range(3)])
    draught = float(v.get("draught", 0))  # ships: the origin at the waterline, this far above the keel
    if v.get("centre"):  # fish: the origin at its middle
        draught = (mx2.z - mn2.z) / 2
    fix = mathutils.Matrix.Translation(mathutils.Vector((-(mn2.x + mx2.x) / 2, -(mn2.y + mx2.y) / 2, -mn2.z - draught)))
    M = fix @ m2
    if v.get("matrix"):  # staged as the original it was split from was (see split.py)
        M = mathutils.Matrix(v["matrix"]); s = M.to_3x3().median_scale
    if v.get("keep"):
        target.matrix_world = M @ target.matrix_world
    else:
        target.data.transform(M)
        if M.determinant() < 0:  # mirrored: its faces wound back the right way round, so they face out
            target.data.flip_normals()
        target.data.update()
    if v.get("tint"):
        if v.get("keep"):
            raise RuntimeError("Error: a model that keeps its hierarchy can't be tinted")
        tint(target, v["tint"])
    bpy.context.view_layer.update()
    pts3 = world_points(meshes)
    mn3 = mathutils.Vector([min(p[i] for p in pts3) for i in range(3)]); mx3 = mathutils.Vector([max(p[i] for p in pts3) for i in range(3)])
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)

    out = os.path.join(outdir, v.get("out", key + ".glb")); os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_animations=bool(v.get("keep")),
                              export_image_format="JPEG", export_jpeg_quality=88, export_yup=True)
    sha = hashlib.sha256(open(out, "rb").read()).hexdigest()
    # glTF axes: x = across, z = along (Blender -y), y = height (Blender z)
    info = {"file": os.path.basename(out), "sha256": sha, "triangles": tris, "bytes": os.path.getsize(out),
            "extent": {"across": [round(mn3.x, 3), round(mx3.x, 3)], "along": [round(-mx3.y, 3), round(-mn3.y, 3)],
                       "height": round(mx3.z, 3), **({"draught": round(-mn3.z, 3)} if draught else {})},
            "turn": v.get("turn", 0), "scaleApplied": s, "keep": bool(v.get("keep")), "pose": v.get("pose"),
            "matrix": [list(r) for r in M]}
    json.dump(info, open(os.path.join(outdir, key + ".json"), "w"), indent=1)
    print("NORMALISED", key, tris, info["extent"], round(os.path.getsize(out) / 1e6, 2), "MB")
