"""clips.py : rigs a model with its source's own skeleton and clips, for civ.one's 3D map, as its roster entry's
`clips` says: an animal whose author rigged and animated it (models-realistic-by's elephant).

Args (after --): MODEL.glb KEPT.glb SPEC.json OUT.glb. MODEL is the model as build.py made it, standing as its stage
posed it; KEPT is its source, staged as the model was (normalise.py's `keep`, with the model's own staging), keeping
its skeleton, skins and clips; SPEC is {"pose": [clip, frame], "clips": {role: [clip, first frame, last frame]}},
frames at 24 a second, as the roster gives them. OUT is MODEL with a skin and the clips: its mesh, materials and
textures are MODEL's, untouched, so it stands as MODEL does until a clip moves it.

- **The skeleton** is KEPT's skin's joints, named as there, under a root node `skeleton`: no more than MAX_JOINTS of
  them, as civ.one's 3D map asks of a special's rigged copy. Whatever KEPT has above its top joints (the staging, and its
  author's own nodes) is put into them, as it stands where the model was posed: it must turn and scale them evenly (no
  stretch), and what its clips move there is left out, so each clip plays in place, as is what they move on a node
  below a joint that isn't one (a part on a node of its own moves with the joint above it); the report names the
  nodes left out, above and below (`left_out`). A node between two joints is put into the joint below it.
- **Bound where the model stands:** each joint where it is at `pose` (that clip at that frame). Each of MODEL's points
  takes the joints and weights of the points of KEPT's meshes nearest it, as they stand so (a skinned point's own, a
  point of a mesh on a node its joint's alone): the nearest's where it's within NEAR, else those of the SPREAD nearest,
  each by how near it is, keeping the four biggest weights, shared again to add up to one. The build fails where MODEL
  wasn't made from KEPT posed so: where any point is further than FAR of the model's greatest extent from its nearest,
  or half of them further than TYPICAL (a cut moves some points, but leaves most where they were, or near).
- **Fewer joints:** where KEPT's skin has more than MAX_JOINTS, joints are folded into the joint above them until it
  hasn't: a folded joint's points move with that joint instead, and the joints below it hang from it, moving as they
  did. The one folded first is the one whose points would move least off where it puts them (each point's weight times
  how far, at every STEP-th frame of the clips), so a chain (a trunk, a tail) keeps joints along its length; a joint on
  one side is folded with its twin on the other, so both sides move alike. Twins are found as its source's skin binds
  them: by name (`.L` and `.R`, `_L_` and `_R_`, and the like, as the name is or past a number an exporter ends it
  with, `jnt_L_toe_01_b_029`); then below twins, each the only joint there left to pair (down a chain an author
  misnamed); then, below each pair of twins (or a joint on the middle, within TWIN of the plane the twins share), any
  two on either side of that plane at each other's mirror image (as offsets from them), MARGIN times nearer each other
  than to any other, which overrides their names (the pheasant's author lettered its toes by where they lie, not as
  mirror images), their old twins then each other's where they're left with none; and of any left, two on either side
  of the plane at each other's mirror image across it, so clearly. A joint whose twin is a top joint, or folded
  already, folds alone, as does a joint to one side with no twin. The report says how far any of MODEL's points then
  moves, at any frame, off where it would with all of KEPT's joints (`folded_off_m`), the twins found by place
  (`twins_by_place`), and the joints to one side with no twin (`alone_off_middle`), which may fold lopsided.
- **The clips** by role (idle, move and work loop; fight, die and settle play once), each KEPT's clip of that name
  from its first frame to its last (within the clip's own keys), played from 0, sampled at each frame and keyed
  linearly, for the joints it moves (a joint's place, turn or size keyed only where it leaves where it's bound). Each
  must start where the model stands: every joint within START of where it's bound, and turned by no more than
  START_DEG (so the model is posed as its clip begins). Each plays in place: neither the joints' middle nor a top joint
  moves more than IN_PLACE across the ground at any frame. A loop's last frame is made its first: where its source's
  clip doesn't quite come back, the gap between them (no more than SEAM of the model's greatest extent) is spread
  across it, each joint's place, turn and size moved by a share of it that grows from none at the start to all of it
  at the end. KEPT's other clips are left out. The report says how far each loop's last frame was from its first
  (`seam_spread_m`), and how far the joints' middle and its top joints move (`drift_m`).
"""
import json
import math
import os
import re
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import glb  # noqa: E402

FPS = 24
FAR = 0.05  # how far a model's point may be from its source's, posed as it was posed: a share of its greatest extent
TYPICAL = 0.01  # and how far half of them may be (a rewrapped surface lies on its source's, between its points)
NEAR = 1e-4  # metres: a point this near its source's nearest is that point
SPREAD = 6  # how many of its source's nearest points share their weights with a point further than NEAR
MAX_JOINTS = 40  # as civ.one's 3D map asks of a special's rigged copy
STEP = 3  # folding joints, the frames looked at to choose which: every STEP-th
START = 1e-3  # metres: how far a joint may be, as a clip starts, from where it's bound (so, where the model stands)
START_DEG = 0.5  # and how far turned
IN_PLACE = 0.25  # metres: how far the joints' middle, or a top joint, may move across the ground in a clip
TWIN = 0.02  # how near a joint's mirror image its twin on the other side is: a share of the greatest extent
MARGIN = 3  # how many times nearer than any other a twin found by place must be
SEAM = 0.03  # how far a loop's last frame may be from its first, to be spread across it: a share of the greatest extent
LOOPS = {'idle', 'move', 'work'}
STILL = 1e-5  # a place or size that stays this near (a share of it) as it's bound through a clip isn't keyed


def fail(text):
    raise RuntimeError(f'Error: {text}')


def quat_matrix(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def matrix_quat(m):
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = [s / 4, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = [(m[0, 1] + m[1, 0]) / s, s / 4, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
    else:
        s = math.sqrt(1 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, s / 4, (m[1, 0] - m[0, 1]) / s]
    q = np.array(q)
    return q / np.linalg.norm(q)


def trs(t, r, s):
    m = np.eye(4)
    m[:3, :3] = quat_matrix(r) * np.asarray(s, dtype=np.float64)
    m[:3, 3] = t
    return m


def split(m, where):
    """A matrix as a place, turn and size: fails where it stretches or mirrors (its turn can't be a quaternion)."""
    a = m[:3, :3]
    s = np.linalg.norm(a, axis=0)
    r = a / s
    if np.linalg.det(r) < 0 or np.abs(r.T @ r - np.eye(3)).max() > 1e-4:
        fail(f'{where} is mirrored or stretched, which a joint\'s place, turn and size can\'t say')
    return m[:3, 3].copy(), matrix_quat(r), s


def local(node):
    if 'matrix' in node:
        return np.array(node['matrix'], dtype=np.float64).reshape(4, 4).T
    return trs(node.get('translation', [0, 0, 0]), node.get('rotation', [0, 0, 0, 1]), node.get('scale', [1, 1, 1]))


def node_trs(node):
    if 'matrix' in node:
        return split(local(node), f'node {node.get("name")}')
    return (np.array(node.get('translation', [0, 0, 0]), dtype=np.float64),
            np.array(node.get('rotation', [0, 0, 0, 1]), dtype=np.float64),
            np.array(node.get('scale', [1, 1, 1]), dtype=np.float64))


def quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz])


def quat_conj(q):
    return np.array([-q[0], -q[1], -q[2], q[3]])


def mirrored(name):
    """A joint's name for its twin on the other side (`.L` and `.R`, `_L_` and `_R_`, and the like); None for a name
    with no side."""
    for a, b in (('.L', '.R'), ('_L', '_R'), ('.l', '.r'), ('_l', '_r'), ('Left', 'Right')):
        if name.endswith(a):
            return name[:-len(a)] + b
        if name.endswith(b):
            return name[:-len(b)] + a
    for a, b in (('_L_', '_R_'), ('_l_', '_r_'), ('.L.', '.R.'), (' L ', ' R '), ('Left', 'Right'), ('RigL', 'RigR')):
        if a in name:
            return name.replace(a, b, 1)
        if b in name:
            return name.replace(b, a, 1)
    return None


def slerp(a, b, u):
    d = float(np.dot(a, b))
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        q = a + u * (b - a)
    else:
        th = math.acos(d)
        q = (math.sin((1 - u) * th) * a + math.sin(u * th) * b) / math.sin(th)
    return q / np.linalg.norm(q)


def sample(gltf, binary, sampler, path, t):
    """A channel's value at time t, as glTF interpolates it."""
    times = np.array([v[0] for v in glb.accessor(gltf, binary, sampler['input'])])
    vals = np.array(glb.accessor(gltf, binary, sampler['output']), dtype=np.float64)
    mode = sampler.get('interpolation', 'LINEAR')
    if mode == 'CUBICSPLINE':
        vals = vals.reshape(len(times), 3, -1)
    if t <= times[0]:
        v = vals[0][1] if mode == 'CUBICSPLINE' else vals[0]
    elif t >= times[-1]:
        v = vals[-1][1] if mode == 'CUBICSPLINE' else vals[-1]
    else:
        k = int(np.searchsorted(times, t, side='right')) - 1
        t0, t1 = times[k], times[k + 1]
        u = (t - t0) / (t1 - t0)
        if mode == 'STEP':
            v = vals[k]
        elif mode == 'CUBICSPLINE':
            dt = t1 - t0
            p0, m0 = vals[k][1], vals[k][2] * dt
            p1, m1 = vals[k + 1][1], vals[k + 1][0] * dt
            v = ((2 * u ** 3 - 3 * u ** 2 + 1) * p0 + (u ** 3 - 2 * u ** 2 + u) * m0 +
                 (-2 * u ** 3 + 3 * u ** 2) * p1 + (u ** 3 - u ** 2) * m1)
        elif path == 'rotation':
            v = slerp(vals[k], vals[k + 1], u)
        else:
            v = vals[k] + u * (vals[k + 1] - vals[k])
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v) if path == 'rotation' else v


def main():
    model_path, kept_path, spec_path, out_path = sys.argv[sys.argv.index('--') + 1:][:4]
    spec = json.load(open(spec_path, encoding='utf-8'))
    gltf, binary = glb.read(model_path)
    kept, kbin = glb.read(kept_path)
    knodes = kept['nodes']
    parent = {c: i for i, n in enumerate(knodes) for c in n.get('children', [])}
    anims = {a.get('name'): a for a in kept.get('animations', [])}
    skins = kept.get('skins', [])
    if len(skins) != 1:
        fail(f'its source should have one skin, not {len(skins)}')
    joints = skins[0]['joints']
    jset = set(joints)

    def ancestors(i):
        while i in parent:
            i = parent[i]
            yield i

    # The skeleton: the joints, and any node between two of them (none with a mesh).
    keep = set(jset)
    for j in joints:
        path = []
        for a in ancestors(j):
            if a in jset:
                keep |= set(path)
                break
            path.append(a)
    if any('mesh' in knodes[i] for i in keep):
        fail('a node between its joints has a mesh')
    tops = [j for j in joints if not any(a in keep for a in ancestors(j))]
    order = []  # parents before children

    def visit(i):
        order.append(i)
        for c in knodes[i].get('children', []):
            if c in keep:
                visit(c)

    for t in tops:
        visit(t)

    # Where every node is, posed (`pose`) or as its source stands, and where each joint is bound.
    def locals_at(anim, t):
        trs_ = {i: list(node_trs(n)) for i, n in enumerate(knodes)}
        if anim is not None:
            for ch in anim['channels']:
                tgt = ch['target']
                if tgt.get('path') in ('translation', 'rotation', 'scale') and 'node' in tgt:
                    k = ('translation', 'rotation', 'scale').index(tgt['path'])
                    trs_[tgt['node']][k] = sample(kept, kbin, anim['samplers'][ch['sampler']], tgt['path'], t)
        return trs_

    def worlds(trs_):
        w = {}

        def world(i):
            if i not in w:
                m = trs(*trs_[i])
                w[i] = m if i not in parent else world(parent[i]) @ m
            return w[i]

        for i in range(len(knodes)):
            world(i)
        return w

    ibm = np.array(glb.accessor(kept, kbin, skins[0]['inverseBindMatrices']), dtype=np.float64).reshape(-1, 4, 4) \
        .transpose(0, 2, 1) if 'inverseBindMatrices' in skins[0] else np.repeat(np.eye(4)[None], len(joints), 0)
    pose = spec.get('pose')
    if not (isinstance(pose, list) and len(pose) == 2 and pose[0] in anims):
        fail(f'the model should be posed as a clip of its source poses it, as its first clip begins (its stage\'s '
             f'pose: [clip, frame]), not {pose!r}')
    posed = locals_at(anims[pose[0]], pose[1] / FPS)
    W = worlds(posed)
    bound = {i: W[i] for i in order}

    # Its source's points as posed so, each with its joints and weights.
    pts, pj, pw = [], [], []
    for ni, n in enumerate(knodes):
        if 'mesh' not in n:
            continue
        for p in kept['meshes'][n['mesh']]['primitives']:
            v = np.array(glb.accessor(kept, kbin, p['attributes']['POSITION']), dtype=np.float64)
            vh = np.c_[v, np.ones(len(v))]
            if 'skin' in n and 'JOINTS_0' in p['attributes']:
                js = np.array(glb.accessor(kept, kbin, p['attributes']['JOINTS_0']), dtype=np.int64)
                ws = np.array(glb.accessor(kept, kbin, p['attributes']['WEIGHTS_0']), dtype=np.float64)
                ws = ws / np.maximum(ws.sum(1, keepdims=True), 1e-12)
                skin_m = np.array([bound[j] @ ibm[k] for k, j in enumerate(joints)])
                out = np.einsum('nk,nkab,nb->na', ws, skin_m[js], vh)[:, :3]
                pts.append(out)
                pj.append(js)
                pw.append(ws)
            else:  # on a node: its points move with its nearest joint above it alone
                carrier = next((a for a in ancestors(ni) if a in jset), None)
                if carrier is None:
                    fail(f'its source\'s mesh on node {n.get("name")!r} isn\'t carried by a joint')
                pts.append((vh @ W[ni].T)[:, :3])
                pj.append(np.tile([joints.index(carrier), 0, 0, 0], (len(v), 1)))
                pw.append(np.tile([1.0, 0, 0, 0], (len(v), 1)))
    if not pts:
        fail('its source has no mesh')
    pts, pj, pw = np.concatenate(pts), np.concatenate(pj), np.concatenate(pw)

    # The model's points, each given its source's nearest points' joints and weights.
    placed = glb.placed_meshes(gltf)
    meshed = [i for i, n in enumerate(gltf['nodes']) if 'mesh' in n]
    if len(placed) != 1 or len(meshed) != 1 or any(k in gltf['nodes'][meshed[0]] for k in ('matrix', 'translation', 'rotation', 'scale')):
        fail('the model should be one mesh on a node of its own with no transform')
    prims = gltf['meshes'][placed[0][0]]['primitives']
    report = {'points': 0, 'nearest_max_m': 0.0, 'nearest_mean_m': 0.0, 'spread': 0}
    skin_acc = {}
    dists = []
    every = np.concatenate([np.array(glb.accessor(gltf, binary, p['attributes']['POSITION'])) for p in prims])
    size = float((every.max(0) - every.min(0)).max())
    far, typical = FAR * size, TYPICAL * size
    for p in prims:
        pa = p['attributes']['POSITION']
        if pa in skin_acc:
            continue
        q = np.array(glb.accessor(gltf, binary, pa), dtype=np.float64)
        J = np.zeros((len(q), 4), dtype=np.int64)
        Wt = np.zeros((len(q), 4))
        nears, ds = [], []
        for s0 in range(0, len(q), 128):
            d2 = ((q[s0:s0 + 128, None, :] - pts[None, :, :]) ** 2).sum(-1)
            near = np.argsort(d2, axis=1)[:, :SPREAD]
            nears.append(near)
            ds.append(np.sqrt(np.take_along_axis(d2, near, 1)))
        nears, ds = np.concatenate(nears), np.concatenate(ds)
        dists += list(ds[:, 0])
        worst = int(ds[:, 0].argmax())
        if ds[worst, 0] > far or float(np.median(ds[:, 0])) > typical:
            fail(f'a point of the model, at {[round(float(v), 3) for v in q[worst]]}, is {ds[worst, 0]:.3f} m from its '
                 f'source\'s nearest, posed as it was (half its points within {float(np.median(ds[:, 0])):.3f} m): was '
                 'it made from this source, posed so?')
        for r, (idx, d) in enumerate(zip(nears, ds)):
            if d[0] <= NEAR:
                share = {}
                for j, w in zip(pj[idx[0]], pw[idx[0]]):
                    if w > 0:
                        share[int(j)] = share.get(int(j), 0) + float(w)
            else:
                report['spread'] += 1
                by = 1 / np.maximum(d, NEAR)
                by = by / by.sum()
                share = {}
                for b, k in zip(by, idx):
                    for j, w in zip(pj[k], pw[k]):
                        if w > 0:
                            share[int(j)] = share.get(int(j), 0) + float(b * w)
            top = sorted(share.items(), key=lambda kv: -kv[1])[:4]
            total = sum(w for _, w in top)
            for c, (j, w) in enumerate(top):
                J[r, c] = j
                Wt[r, c] = w / total
        skin_acc[pa] = (J, Wt)
        report['points'] += len(q)
    report['nearest_max_m'] = round(float(max(dists)), 5)
    report['nearest_mean_m'] = round(float(np.mean(dists)), 5)

    # The clips: each sampled at every frame from its first to its last, each node where it is in the skeleton then
    #  (the top joints carrying what's above them, as it stands where the model was posed).
    binv = {i: np.linalg.inv(bound[i]) for i in order}
    taken = {}
    for role, (name, f0, f1) in spec['clips'].items():
        if name not in anims:
            fail(f'its source has no clip {name!r} for {role}')
        anim = anims[name]
        frames = list(range(int(f0), int(f1) + 1))
        moved, left_out, span = {}, set(), [math.inf, -math.inf]
        for ch in anim['channels']:
            tgt = ch['target']
            if tgt.get('path') not in ('translation', 'rotation', 'scale') or 'node' not in tgt:
                continue
            if tgt['node'] in keep:
                sampler = anim['samplers'][ch['sampler']]
                moved.setdefault(tgt['node'], {})[tgt['path']] = sampler
                times_in = [v[0] for v in glb.accessor(kept, kbin, sampler['input'])]
                span = [min(span[0], times_in[0]), max(span[1], times_in[-1])]
            else:  # above the skeleton, or a node below a joint that isn't one
                left_out.add(knodes[tgt['node']].get('name', str(tgt['node'])))
        if not moved:
            fail(f'its clip {name!r} moves none of its joints')
        if f0 / FPS < span[0] - 1e-6 or f1 / FPS > span[1] + 1e-6:
            fail(f'its clip {name!r} runs from frame {span[0] * FPS:g} to {span[1] * FPS:g}: frames {f0} to {f1} reach '
                 'past it')
        world_f = []
        for f in frames:
            w = {}
            for i in order:
                if i in moved:
                    trs_i = list(node_trs(knodes[i]))
                    for k, path in enumerate(('translation', 'rotation', 'scale')):
                        if path in moved[i]:
                            trs_i[k] = sample(kept, kbin, moved[i][path], path, f / FPS)
                    m = trs(*trs_i)
                    w[i] = (W[parent[i]] @ m if i in parent else m) if i in tops else w[parent[i]] @ m
                else:  # where it's bound, under its parent
                    w[i] = bound[i] if i in tops else w[parent[i]] @ (binv[parent[i]] @ bound[i])
            world_f.append(w)
        start_m = max(float(np.linalg.norm(world_f[0][j][:3, 3] - bound[j][:3, 3])) for j in joints)
        start_deg = max(math.degrees(2 * math.acos(min(1.0, abs(float(np.dot(
            matrix_quat(world_f[0][j][:3, :3] / np.linalg.norm(world_f[0][j][:3, :3], axis=0)),
            matrix_quat(bound[j][:3, :3] / np.linalg.norm(bound[j][:3, :3], axis=0)))))))) for j in joints)
        if start_m > START or start_deg > START_DEG:
            fail(f'its clip {name!r} starts away from where the model stands (a joint {start_m:.3f} m off, or turned '
                 f'{start_deg:.1f} degrees): pose the model as it starts, [{name!r}, {f0}]')
        middle = np.array([np.mean([w[j][:3, 3] for j in joints], axis=0) for w in world_f])
        drift = max(float(np.hypot(*(middle[:, [0, 2]] - middle[0, [0, 2]]).T).max()),
                    max(float(np.hypot(*(np.array([w[t][:3, 3] for w in world_f])[:, [0, 2]] -
                                         world_f[0][t][:3, 3][[0, 2]]).T).max()) for t in tops))
        if drift > IN_PLACE:
            fail(f'its clip {name!r} moves {drift:.2f} m across the ground: it should play in place')
        taken[role] = (name, f0, f1, frames, world_f)
        report.setdefault('clips', {})[role] = {'from': name, 'frames': [f0, f1], 'seconds': round((f1 - f0) / FPS, 3),
                                                'drift_m': round(drift, 4),
                                                **({'left_out': sorted(left_out)} if left_out else {})}

    # Joints folded into the joint above them until MAX_JOINTS are left: each of a folded joint's points moves with
    #  that joint instead, and the joints below it hang from that joint, moving as they did. The joint folded first is
    #  the one whose points would move least off where it puts them (each point's weight times how far, at every
    #  STEP-th frame of its clips).
    alive = list(joints)
    report['joints_source'] = len(joints)
    if len(joints) > MAX_JOINTS:
        accs = list(skin_acc)
        pts_all = {pa: np.c_[np.array(glb.accessor(gltf, binary, pa), dtype=np.float64), np.ones(gltf['accessors'][pa]['count'])]
                   for pa in accs}
        skin_at = [{j: w[j] @ binv[j] for j in joints} for _, _, _, _, wf in taken.values() for w in wf[::STEP]]
        original = {pa: (skin_acc[pa][0].copy(), skin_acc[pa][1].copy()) for pa in accs}
        living = set(joints)

        def up(j):  # the living joint above it
            return next(a for a in ancestors(j) if a in living)

        def cost(j):
            worst, pj_ = 0.0, up(j)
            for pa in accs:
                J, Wt = skin_acc[pa]
                rows_, cols = np.nonzero((J == joints.index(j)) & (Wt > 0))
                if len(rows_):
                    x, w_ = pts_all[pa][rows_], Wt[rows_, cols]
                    worst = max(worst, max(float((np.linalg.norm(((f[j] - f[pj_]) @ x.T).T[:, :3], axis=1) * w_).max())
                                           for f in skin_at))
            return worst

        def fold(j):  # its points to the joint above it, its weights there added to any it has
            pj_ = up(j)
            costs.pop(pj_, None)  # it carries more points now
            for pa in accs:
                J, Wt = skin_acc[pa]
                hit = np.nonzero((J == joints.index(j)).any(1))[0]
                J[J == joints.index(j)] = joints.index(pj_)
                for r in hit:  # a joint twice on a point: its weights added together
                    for a in range(4):
                        for b in range(a + 1, 4):
                            if Wt[r, b] > 0 and J[r, b] == J[r, a]:
                                Wt[r, a] += Wt[r, b]
                                Wt[r, b] = 0
                                J[r, b] = 0
            living.discard(j)
            costs.pop(j, None)

        def group(e):  # a joint and its twin on the other side, where it has one that can fold too
            t = twins.get(e)
            return [e, t] if t is not None and t != e and t in living and t not in tops else [e]

        costs = {}  # joint -> (the joint above it then, its cost)
        # Twins, a joint and its mirror image on the other side (see the docstring): by name, then by their places in
        #  the skeleton, then by place, clearly, where that overrides a name.
        rest_at = {j: np.linalg.inv(ibm[k])[:3, 3] for k, j in enumerate(joints)}
        jname = {j: knodes[j].get('name', '') for j in joints}
        above_j = {j: next((a for a in ancestors(j) if a in jset), None) for j in joints}
        below_j = {}
        for j in joints:
            below_j.setdefault(above_j[j], []).append(j)
        twins = {}

        def pair(a, b):  # -> the twins a and b had, each left with none now
            gone = []
            for x in (a, b):
                old = twins.pop(x, None)
                if old is not None and twins.get(old) == x:
                    twins.pop(old)
                    gone.append(old)
            twins[a], twins[b] = b, a
            return [g for g in gone if g not in (a, b)]

        for strip in (False, True):  # its name mirrored as it is, then past an exporter's number on its end
            key = {j: re.sub(r'_\d+$', '', jname[j]) if strip else jname[j] for j in joints}
            for j in joints:
                other = mirrored(key[j])
                found = [k for k in joints if key[k] == other] if other else []
                back = [k for k in joints if key[k] == key[j]]
                if j not in twins and len(found) == 1 and len(back) == 1 and found[0] not in twins and found[0] != j \
                        and mirrored(other) == key[j]:
                    pair(j, found[0])
        grew = True
        while grew:  # below twins, each the only joint there left to pair
            grew = False
            for a, b in list(twins.items()):
                mine = [c for c in below_j.get(a, []) if c not in twins]
                theirs = [c for c in below_j.get(b, []) if c not in twins]
                if len(mine) == 1 and len(theirs) == 1 and mine[0] != theirs[0]:
                    pair(mine[0], theirs[0])
                    grew = True

        def clear(d):  # the mutual nearest pairs (row, column) MARGIN times nearer than any other in their row or column
            out = []
            for r in range(d.shape[0]):
                c = int(d[r].argmin())
                rest_r = np.delete(d[r], c)
                rest_c = np.delete(d[:, c], r)
                if int(d[:, c].argmin()) == r and d[r, c] < TWIN * size and \
                        (not len(rest_r) or d[r, c] * MARGIN < rest_r.min()) and \
                        (not len(rest_c) or d[r, c] * MARGIN < rest_c.min()):
                    out.append((r, c))
            return out

        def middle_x():  # the plane twins share (or the joints' middle, with none)
            paired = [j for j in joints if j in twins]
            return float(np.mean([rest_at[j][0] for j in (paired or joints)]))

        by_place = []  # the twins found by place, as pairs
        middle = middle_x()
        done = set()
        for p in order:  # below each joint and its twin (or itself, where it's on the middle), from the top down: by
            if p not in jset or p in done:  # place, as offsets from them, mirrored
                continue
            q = twins.get(p)
            if q is None:
                if abs(rest_at[p][0] - middle) > TWIN * size:  # a joint to one side with no twin: none of its are
                    continue
                q = p
            done |= {p, q}
            mine, theirs = below_j.get(p, []), below_j.get(q, [])
            if not mine or not theirs:
                continue
            m = np.array([(rest_at[c] - rest_at[p]) * [-1, 1, 1] for c in mine])
            o = np.array([rest_at[d] - rest_at[q] for d in theirs])
            for r, c in clear(np.linalg.norm(m[:, None, :] - o[None, :, :], axis=2)):
                a, b = mine[r], theirs[c]
                if a != b and twins.get(a) != b and (rest_at[a][0] - middle) * (rest_at[b][0] - middle) < 0:
                    by_place.append((a, b))
                    gone = pair(a, b)
                    if len(gone) == 2 and not set(gone) & set(twins) and \
                            (rest_at[gone[0]][0] - middle) * (rest_at[gone[1]][0] - middle) < 0:
                        by_place.append(tuple(gone))  # their old twins, crossed as theirs were, are each other's
                        pair(*gone)
        left = [j for j in joints if j not in twins]  # then any left, across the plane the twins share
        if len(left) > 1:
            middle = middle_x()
            sub = np.array([rest_at[j] for j in left])
            mirror = sub * [-1, 1, 1] + [2 * middle, 0, 0]
            for r, c in clear(np.linalg.norm(mirror[:, None, :] - sub[None, :, :], axis=2)):
                a, b = left[r], left[c]
                if r != c and a not in twins and b not in twins and \
                        (rest_at[a][0] - middle) * (rest_at[b][0] - middle) < 0:
                    by_place.append((a, b))
                    pair(a, b)
        middle = middle_x()
        alone = [j for j in joints if j not in twins and abs(rest_at[j][0] - middle) > TWIN * size]
        while len(living) > MAX_JOINTS:
            for e in living - set(tops):
                if e not in costs or costs[e][0] != up(e):
                    costs[e] = (up(e), cost(e))
            j = min(living - set(tops), key=lambda e: (max(costs[x][1] for x in group(e)), joints.index(e)))
            for g in group(j):
                fold(g)
        alive = [j for j in joints if j in living]
        skin_all = [{j: w[j] @ binv[j] for j in joints} for _, _, _, _, wf in taken.values() for w in wf]
        worst = 0.0  # how far any point moves off where it would with all of KEPT's joints, at every frame
        for pa in accs:
            x = pts_all[pa]
            for f in skin_all:
                mats = np.array([f[jj] for jj in joints])
                def at(Js, Ws):
                    return np.einsum('nk,nkab,nb->na', Ws, mats[Js], x)[:, :3]
                worst = max(worst, float(np.linalg.norm(at(*original[pa]) - at(*skin_acc[pa]), axis=1).max()))
        report['joints_folded'] = len(joints) - len(alive)
        report['folded_off_m'] = round(worst, 4)
        report['twins_by_place'] = [[jname[a], jname[b]] for a, b in by_place if twins.get(a) == b]
        report['alone_off_middle'] = [jname[j] for j in alone]  # to one side with no twin: they fold on their own
    aset = set(alive)
    above = {j: next((a for a in ancestors(j) if a in aset), None) for j in alive}  # None for a top joint
    order2 = [i for i in order if i in aset]
    tops2 = [j for j in order2 if above[j] is None]
    remap = np.array([alive.index(j) if j in aset else 0 for j in joints])

    # Writing: the model's file, with the skeleton, the skin and the clips added after it.
    data = bytearray(binary or b'')
    gltf.setdefault('bufferViews', [])
    gltf.setdefault('accessors', [])
    if not gltf.get('buffers'):
        gltf['buffers'] = [{'byteLength': 0}]

    def add(arr, kind, comp, target=None, minmax=False):
        while len(data) % 4:
            data.append(0)
        raw = np.ascontiguousarray(arr).tobytes()
        view = {'buffer': 0, 'byteOffset': len(data), 'byteLength': len(raw)}
        if target:
            view['target'] = target
        gltf['bufferViews'].append(view)
        data.extend(raw)
        acc = {'bufferView': len(gltf['bufferViews']) - 1, 'componentType': comp,
               'count': int(arr.shape[0]), 'type': kind}
        if minmax:
            flat = arr.reshape(arr.shape[0], -1)
            acc['min'] = [float(x) for x in flat.min(0)]
            acc['max'] = [float(x) for x in flat.max(0)]
        gltf['accessors'].append(acc)
        return len(gltf['accessors']) - 1

    nodes = gltf['nodes']
    first = len(nodes)
    index = {i: first + 1 + k for k, i in enumerate(order2)}  # after `skeleton`
    rest = {}  # each joint's place, turn and size as bound, under the joint above it
    nodes.append({'name': 'skeleton', 'children': [index[t] for t in tops2]})
    for i in order2:
        m = bound[i] if above[i] is None else binv[above[i]] @ bound[i]
        t, r, s_ = split(m, f'joint {knodes[i].get("name")!r} as bound')
        rest[i] = (t, r, s_)
        node = {'name': knodes[i].get('name', f'joint{i}')}
        if np.abs(t).max() > 0:
            node['translation'] = [float(x) for x in t]
        if np.abs(r - [0, 0, 0, 1]).max() > 0:
            node['rotation'] = [float(x) for x in r]
        if np.abs(s_ - 1).max() > 1e-7:
            node['scale'] = [float(x) for x in s_]
        kids = [index[c] for c in order2 if above[c] == i]
        if kids:
            node['children'] = kids
        nodes.append(node)
    gltf['scenes'][gltf.get('scene', 0)]['nodes'].append(first)
    big = len(alive) > 255
    inverse = np.array([np.linalg.inv(bound[j]) for j in alive])
    ibm_acc = add(np.ascontiguousarray(inverse.transpose(0, 2, 1)).astype(np.float32).reshape(-1, 16), 'MAT4', 5126)
    gltf['skins'] = [{'name': 'skeleton', 'joints': [index[j] for j in alive], 'inverseBindMatrices': ibm_acc,
                      'skeleton': first}]
    gltf['nodes'][meshed[0]]['skin'] = 0
    done = {}
    for p in prims:
        pa = p['attributes']['POSITION']
        if pa not in done:
            J, Wt = skin_acc[pa]
            J = np.where(Wt > 0, remap[J], 0)
            done[pa] = (add(J.astype(np.uint16 if big else np.uint8), 'VEC4', 5123 if big else 5121, 34962),
                        add(Wt.astype(np.float32), 'VEC4', 5126, 34962))
        p['attributes']['JOINTS_0'], p['attributes']['WEIGHTS_0'] = done[pa]

    gltf['animations'] = []
    for role, (name, f0, f1, frames, world_f) in taken.items():
        times = np.array([(f - f0) / FPS for f in frames], dtype=np.float32)
        out = {'name': role, 'samplers': [], 'channels': []}
        t_acc = add(times, 'SCALAR', 5126, minmax=True)
        raw_ends, ends = {}, {}
        for i in order2:
            mats = [w[i] if above[i] is None else np.linalg.inv(w[above[i]]) @ w[i] for w in world_f]
            rows = [split(m, f'joint {knodes[i].get("name")!r} in {name}') for m in mats]
            tv = np.array([r[0] for r in rows])
            rv = np.array([r[1] for r in rows])
            sv = np.array([r[2] for r in rows])
            for k in range(1, len(rv)):  # each turn the near way round from the one before
                if np.dot(rv[k], rv[k - 1]) < 0:
                    rv[k] = -rv[k]
            raw_ends[i] = [trs(tv[k], rv[k], sv[k]) for k in (0, -1)]
            if role in LOOPS:  # its last frame made its first, the gap spread across it
                u = np.linspace(0, 1, len(frames))[:, None]
                tv = tv + u * (tv[0] - tv[-1])
                sv = sv + u * (sv[0] - sv[-1])
                c = quat_mul(rv[0], quat_conj(rv[-1]))
                c = -c if c[3] < 0 else c
                rv = np.array([quat_mul(slerp(np.array([0.0, 0, 0, 1]), c, float(k)), q) for k, q in zip(u[:, 0], rv)])
                for k in range(1, len(rv)):
                    if np.dot(rv[k], rv[k - 1]) < 0:
                        rv[k] = -rv[k]
            ends[i] = [trs(tv[k], rv[k], sv[k]) for k in (0, -1)]
            for k, (path, v, kind) in enumerate((('translation', tv, 'VEC3'), ('rotation', rv, 'VEC4'),
                                                  ('scale', sv, 'VEC3'))):
                if path == 'rotation':
                    still = np.abs(v @ rest[i][1]).min() > 1 - 1e-9
                else:
                    still = np.abs(v - rest[i][k]).max() <= STILL * (1 if path == 'scale' else max(1e-3, np.abs(rest[i][k]).max()))
                if still:  # it stays as it's bound through the clip: no need to key it
                    continue
                out['samplers'].append({'input': t_acc, 'output': add(v.astype(np.float32), kind, 5126),
                                        'interpolation': 'LINEAR'})
                out['channels'].append({'sampler': len(out['samplers']) - 1, 'target': {'node': index[i], 'path': path}})
        for e_ in (raw_ends, ends):  # each joint's place in the skeleton (world) at the first frame and the last
            for i in order2:
                if above[i] is not None:
                    e_[i] = [e_[above[i]][k] @ e_[i][k] for k in (0, 1)]
        gap = {k: max(float(np.linalg.norm(a[:3, 3] - b[:3, 3])) for a, b in e_.values())
               for k, e_ in (('raw', raw_ends), ('fixed', ends))}
        if role in LOOPS and gap['raw'] > SEAM * size:
            fail(f'its clip {name!r} ends {gap["raw"]:.3f} m from where it starts, too far to spread across it as a loop')
        gltf['animations'].append(out)
        report['clips'][role] |= {**({'seam_spread_m': round(gap['raw'], 4)} if role in LOOPS else {}),
                                  'end_from_start_m': round(gap['fixed'], 5)}
    while len(data) % 4:
        data.append(0)
    gltf['buffers'][0]['byteLength'] = len(data)
    js = json.dumps(gltf, separators=(',', ':'), ensure_ascii=False).encode()
    js += b' ' * (-len(js) % 4)
    body = struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(data), 0x004E4942) + bytes(data)
    blob = struct.pack('<III', 0x46546C67, 2, 12 + len(body)) + body
    glb.measure(*glb.read_bytes(blob))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    open(out_path, 'wb').write(blob)
    report['joints'] = len(alive)
    print('CLIPS', json.dumps(report))


if __name__ == '__main__':
    main()
