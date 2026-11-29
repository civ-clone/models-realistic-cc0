"""join.py : joins a group's members, each built as a model is, into one model and its rigged figure, as the roster's
`place` puts them: several people, say, and the cart they pull, its wheels turning.

Args (after --): SPEC.json STATIC.glb RIGGED.glb. SPEC gives the members' files (`files`: each member's `static` and,
where it's rigged, `rigged`), the member whose names are kept (`lead`), and the group's `place` (as the roster's). It
writes STATIC (every member placed) and, where any member is rigged, RIGGED (the same meshes, with each rigged member's
skin and every member's clips). It needs numpy, so build.py runs it in Blender's Python, as rig.py is run.

`place` names each thing placed (a node of that name, so no dots: three.js drops them), with the member it is
(`member`, or by default its own name):
- **A figure** (a member that stands, rigged or not) at `at`, [x, z] in metres (the group's front at +z, its left at
  +x), turned `turn` degrees about the upright (anticlockwise from above), its file's ground where the group's is.
- **A thing that rolls** (a cart): at `at`, or, where it `follow`s a figure's hands, wherever that puts it; grown by
  `scale` (an original's frame to the group's); tipped about its axle, the line across it through `pivot` ([y, z], as
  its file stands), by `pitch` (degrees, its front down). Where it `follow`s (`member`, its `joints`, and `offset`
  [x, y, z]: from the middle of those joints, as the group stands, to where its `grip` is held), it's placed so its
  `grip` ([x, y, z], as its file stands: the middle of what's held, say between a cart's shafts) is there as the
  member stands, and in each of that member's clips, frame by frame, tipped so its grip is as high as the joints' middle
  and the offset are (the place across and along doesn't follow: a hand moving along a shaft). The tip it has as the
  member stands is its rest: as the group stands, and at the start of each clip. A clip's `pitch` ([[time, degrees
  from its rest], ...], eased between linearly, held after the last) keys it instead, from its rest at the first key
  in a clip played once (it can't follow a figure that has let go); `ground` for the degrees is the tip at which its
  body (not its wheels) first touches the ground, its front let down.
- **A wheel** `on` a thing that rolls: a member whose file has it (and nothing else) with its hub at `from` ([x, y, z]),
  put with its hub at `hub` (as the thing's file stands), on a node of its own beside the thing's body (so tipping the
  body doesn't turn it); `mirror` (true) across its hub's upright plane, for the other side from one wheel; `round`
  (a radius, in metres as its file stands: each point's distance from its axle scaled by that over how far the wheel's
  outline reaches that way, its convex hull about the axle, so the corners of an oval or jagged rim, cut down, lie on a
  circle: it never sinks as it turns, though a long straight edge between two corners lifts it a little); and in a
  clip, turned `spin` degrees about its axle (forward for its front going down) evenly over it. A whole turn's last
  frame is its first exactly, so a loop is seamless. The mirror and the rounding are made in its points (one mesh for
  each side, sharing its material and texture); the rest is the nodes'. A thing that rolls, and each wheel on it, never
  goes below the ground in a clip, followed, keyed or turning.

A rigged member's skin is kept as rig.py wrote it, its root node (`skeleton`) renamed for its place and carrying it,
and its mesh node left at the scene's root with no transform (as three.js skins it); its joints are prefixed with its
name and an underscore, but the lead's. Its clips are merged by role: each rigged member has the lead's roles, each
as long as the lead's. A thing that rolls and its wheels are keyed in every clip, at the lead's frames. The static
model's nodes are the rigged figure's at rest, but that a rigged member's mesh node carries its place. Prints JOIN with
what it placed, for the record.
"""
import json
import math
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import glb  # noqa: E402

a = sys.argv[sys.argv.index('--') + 1:]
spec_path, static_out, rigged_out = a[:3]
spec = json.load(open(spec_path, encoding='utf-8'))
files, lead, place = spec['files'], spec['lead'], spec['place']
FPS = 24
LOOPS = {'idle', 'move', 'work'}  # (as rig.py's: the rest play once)
COMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
NP = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}


def fail(text):
    raise SystemExit(f'Error: {text}')


def array(g, b, i):
    """An accessor's values as an array (count x components)."""
    acc = g['accessors'][i]
    return np.array(glb.accessor(g, b, i), dtype=np.float64).reshape(acc['count'], COMP[acc['type']])


def quat_axis(axis, degrees):
    h = math.radians(degrees) / 2
    return [float(v) for v in (np.append(np.array(axis, float) * math.sin(h), math.cos(h)))]


def matrix_of(node):
    return np.array(glb.local_matrix(node), dtype=np.float64)


def qmat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def slerp(p, q, u):
    p, q = np.array(p, float), np.array(q, float)
    d = p @ q
    if d < 0:
        q, d = -q, -d
    if d > 0.9995:
        r = p + (q - p) * u
        return r / np.linalg.norm(r)
    th = math.acos(d)
    return (math.sin((1 - u) * th) * p + math.sin(u * th) * q) / math.sin(th)


def sample(times, values, t, rotation):
    if t <= times[0]:
        return values[0]
    if t >= times[-1]:
        return values[-1]
    k = int(np.searchsorted(times, t)) - 1
    u = (t - times[k]) / (times[k + 1] - times[k])
    return slerp(values[k], values[k + 1], u) if rotation else values[k] * (1 - u) + values[k + 1] * u


class Out:
    """The joined file, built up: its JSON and its one buffer."""

    def __init__(self, asset):
        self.g = {'asset': asset, 'scene': 0, 'scenes': [{'name': 'Scene', 'nodes': []}], 'nodes': [], 'meshes': [],
                  'materials': [], 'textures': [], 'images': [], 'samplers': [], 'accessors': [], 'bufferViews': [],
                  'buffers': [{'byteLength': 0}]}
        self.data = bytearray()
        self.mats = {}  # (a file, its material) -> the material here: one wheel placed twice shares its texture

    def view(self, raw, target=None):
        while len(self.data) % 4:
            self.data.append(0)
        v = {'buffer': 0, 'byteOffset': len(self.data), 'byteLength': len(raw)}
        if target:
            v['target'] = target
        self.data.extend(raw)
        self.g['bufferViews'].append(v)
        return len(self.g['bufferViews']) - 1

    def add(self, values, kind, ctype, target=None, minmax=False):
        values = np.ascontiguousarray(values)
        acc = {'bufferView': self.view(values.tobytes(), target), 'componentType': ctype, 'count': int(len(values)),
               'type': kind}
        if minmax:
            flat = values.reshape(len(values), -1)
            acc['min'], acc['max'] = [float(v) for v in flat.min(axis=0)], [float(v) for v in flat.max(axis=0)]
        self.g['accessors'].append(acc)
        return len(self.g['accessors']) - 1

    def copy_accessor(self, g, b, i, values=None):
        """Accessor i of (g, b) copied in, its values as they are (or `values`, of the same type)."""
        acc = dict(g['accessors'][i])
        if values is None:
            v = g['bufferViews'][acc['bufferView']]
            at = v.get('byteOffset', 0) + acc.get('byteOffset', 0)
            size = np.dtype(NP[acc['componentType']]).itemsize * COMP[acc['type']]
            if v.get('byteStride', size) != size:
                fail('an accessor with a stride of its own')
            raw = bytes(b[at:at + size * acc['count']])
        else:
            raw = np.ascontiguousarray(values.astype(NP[acc['componentType']])).tobytes()
            if 'min' in acc:
                flat = values.reshape(acc['count'], -1)
                acc['min'], acc['max'] = [float(x) for x in flat.min(axis=0)], [float(x) for x in flat.max(axis=0)]
        acc.pop('byteOffset', None)
        acc['bufferView'] = self.view(raw, g['bufferViews'][acc['bufferView']].get('target'))
        self.g['accessors'].append(acc)
        return len(self.g['accessors']) - 1

    def copy_mesh(self, g, b, mi, name, points=None):
        """Mesh mi of (g, b) copied in, with its materials, textures, images and samplers. With `points` (a function of
        positions and normals giving new ones, and whether to wind the faces back), its points are moved so."""
        mats = self.mats
        prims = []
        for p in g['meshes'][mi]['primitives']:
            q = {k: v for k, v in p.items() if k not in ('attributes', 'indices', 'material')}
            attrs = {}
            moved = None
            if points is not None:
                pos = array(g, b, p['attributes']['POSITION'])
                nor = array(g, b, p['attributes']['NORMAL'])
                moved = points(pos, nor)
            for k, i in p['attributes'].items():
                if moved is not None and k == 'POSITION':
                    attrs[k] = self.copy_accessor(g, b, i, moved[0])
                elif moved is not None and k == 'NORMAL':
                    attrs[k] = self.copy_accessor(g, b, i, moved[1])
                else:
                    attrs[k] = self.copy_accessor(g, b, i)
            q['attributes'] = attrs
            if 'indices' in p:
                if moved is not None and moved[2]:  # wound back, so the faces face out once mirrored
                    idx = array(g, b, p['indices']).reshape(-1, 3)[:, [0, 2, 1]].reshape(-1, 1)
                    q['indices'] = self.copy_accessor(g, b, p['indices'], idx)
                else:
                    q['indices'] = self.copy_accessor(g, b, p['indices'])
            elif moved is not None and moved[2]:
                fail('a mirrored primitive needs indices')
            if 'material' in p:
                if (id(g), p['material']) not in mats:
                    mats[(id(g), p['material'])] = self.copy_material(g, b, p['material'])
                q['material'] = mats[(id(g), p['material'])]
            prims.append(q)
        mesh = {'name': name, 'primitives': prims}
        if 'extras' in g['meshes'][mi]:  # (a posed figure's mark)
            mesh['extras'] = g['meshes'][mi]['extras']
        self.g['meshes'].append(mesh)
        return len(self.g['meshes']) - 1

    def copy_material(self, g, b, i):
        m = json.loads(json.dumps(g['materials'][i]))
        def tex(ref):
            t = dict(g['textures'][ref['index']])
            img = dict(g['images'][t['source']])
            v = g['bufferViews'][img['bufferView']]
            img['bufferView'] = self.view(bytes(b[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]))
            self.g['images'].append(img)
            t['source'] = len(self.g['images']) - 1
            if 'sampler' in t:
                self.g['samplers'].append(dict(g['samplers'][t['sampler']]))
                t['sampler'] = len(self.g['samplers']) - 1
            self.g['textures'].append(t)
            ref['index'] = len(self.g['textures']) - 1
        for k in ('baseColorTexture', 'metallicRoughnessTexture'):
            if k in m.get('pbrMetallicRoughness', {}):
                tex(m['pbrMetallicRoughness'][k])
        for k in ('normalTexture', 'occlusionTexture', 'emissiveTexture'):
            if k in m:
                tex(m[k])
        self.g['materials'].append(m)
        return len(self.g['materials']) - 1

    def node(self, n, root=False):
        self.g['nodes'].append(n)
        i = len(self.g['nodes']) - 1
        if root:
            self.g['scenes'][0]['nodes'].append(i)
        return i

    def write(self, path):
        g = self.g
        for k in [k for k in ('samplers', 'textures', 'images', 'materials') if not g[k]]:
            del g[k]
        while len(self.data) % 4:
            self.data.append(0)
        g['buffers'][0]['byteLength'] = len(self.data)
        js = json.dumps(g, separators=(',', ':'), ensure_ascii=False).encode()
        js += b' ' * (-len(js) % 4)
        body = struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(self.data), 0x004E4942) + bytes(
            self.data)
        out = struct.pack('<III', 0x46546C67, 2, 12 + len(body)) + body
        glb.measure(*glb.read_bytes(out))
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        open(path, 'wb').write(out)


def only_mesh(g):
    placed = glb.placed_meshes(g)
    if len(placed) != 1 or len(g['meshes']) != 1:
        fail('a member\'s file should be one mesh')
    return placed[0][0]


def turned(at, turn):
    out = {'translation': [float(at[0]), 0.0, float(at[1])]}
    if turn:
        out['rotation'] = quat_axis([0, 1, 0], turn)
    return out


# The members' files, and each thing placed: what it is.
loaded = {}
for name, f in files.items():
    loaded[name] = {k: glb.read(f[k]) for k in ('static', 'rigged') if f.get(k)}
kinds = {}
for key, p in place.items():
    if '.' in key or not key:
        fail(f'{key!r}: a place\'s name is a node\'s, so has no dots')
    m = p.get('member', key)
    if m not in files:
        fail(f'{key}: no member {m!r}')
    kinds[key] = 'wheel' if 'on' in p else 'roller' if ('pivot' in p) else 'figure'
for key in [k for k in place if kinds[k] == 'wheel']:
    if kinds.get(place[key]['on']) != 'roller':
        fail(f'{key} is on {place[key]["on"]!r}, which isn\'t a thing that rolls')
rigged_members = [m for m in files if 'rigged' in loaded[m]]
if lead not in rigged_members:
    fail(f'the lead ({lead}) should be rigged')
lead_g, lead_b = loaded[lead]['rigged']
roles = {an['name']: an for an in lead_g.get('animations', [])}


def clip_times(g, b, role):
    an = next(x for x in g['animations'] if x['name'] == role)
    return array(g, b, an['samplers'][0]['input'])[:, 0]


lengths = {role: float(clip_times(lead_g, lead_b, role)[-1]) for role in roles}
for m in rigged_members:
    g, b = loaded[m]['rigged']
    mine = {an['name'] for an in g.get('animations', [])}
    if mine != set(roles):
        fail(f'{m} has clips {sorted(mine)}, the lead {sorted(roles)}')
    for role in roles:
        if abs(float(clip_times(g, b, role)[-1]) - lengths[role]) > 1e-4:
            fail(f'{m}\'s {role} isn\'t as long as the lead\'s ({lengths[role]} s)')


class Member:
    """A rigged member's skeleton, for its joints' places as it stands and through its clips."""

    def __init__(self, name):
        self.g, self.b = loaded[name]['rigged']
        g = self.g
        self.parent = {c: i for i, n in enumerate(g['nodes']) for c in n.get('children', [])}
        self.by_name = {n.get('name'): i for i, n in enumerate(g['nodes'])}
        self.anims = {}
        for an in g['animations']:
            ch = {}
            for c in an['channels']:
                s = an['samplers'][c['sampler']]
                ch[(c['target']['node'], c['target']['path'])] = (array(g, self.b, s['input'])[:, 0],
                                                                  array(g, self.b, s['output']))
            self.anims[an['name']] = ch

    def world(self, i, role=None, t=0.0):
        ch = self.anims.get(role, {})
        n = self.g['nodes'][i]
        tr = np.array(n.get('translation', [0, 0, 0]), float)
        q = np.array(n.get('rotation', [0, 0, 0, 1]), float)
        s = np.array(n.get('scale', [1, 1, 1]), float)
        if (i, 'translation') in ch:
            tr = sample(*ch[(i, 'translation')], t, False)
        if (i, 'rotation') in ch:
            q = sample(*ch[(i, 'rotation')], t, True)
        if (i, 'scale') in ch:
            s = sample(*ch[(i, 'scale')], t, False)
        m = np.eye(4)
        m[:3, :3] = qmat(q) * s
        m[:3, 3] = tr
        return self.world(self.parent[i], role, t) @ m if i in self.parent else m


# Where each figure is, as a matrix from its file to the group.
def figure_matrix(key):
    p = place[key]
    m = np.eye(4)
    m[:3, :3] = qmat(quat_axis([0, 1, 0], p.get('turn', 0)))
    m[:3, 3] = [p['at'][0], 0, p['at'][1]]
    return m


# A thing that rolls: its scale, place and rest, and its tip frame by frame in each clip.
rollers = {}
for key in [k for k in place if kinds[k] == 'roller']:
    p = place[key]
    s = float(p.get('scale', 1))
    py, pz = p['pivot']
    info = {'scale': s, 'pitch': {}}
    if 'follow' in p:
        fo = p['follow']
        if fo['member'] not in rigged_members:
            fail(f'{key} follows {fo["member"]}, which isn\'t rigged')
        fm = Member(fo['member'])
        fig = next(k for k in place if kinds[k] == 'figure' and place[k].get('member', k) == fo['member'])
        F = figure_matrix(fig)
        joints = [fm.by_name[j] for j in fo['joints']]

        def held(role=None, t=0.0):
            mid = np.mean([(F @ fm.world(j, role, t))[:3, 3] for j in joints], axis=0)
            return mid + np.array(fo.get('offset', [0, 0, 0]), float)

        gx, gy, gz = p['grip']
        A, B = gy - py, gz - pz
        R, al = math.hypot(A, B), math.atan2(B, A)

        def tip(height):
            """The tip (degrees, front down) about the axle putting the grip at this height in the group."""
            c = height / s - py
            if abs(c) > R:
                fail(f'{key}\'s grip can\'t reach {height:.3f} m about its axle')
            return math.degrees(math.acos(c / R) - al)

        h0 = held()
        rest = tip(h0[1])
        th = math.radians(rest)
        G = np.array([gx, py + math.cos(th) * A - math.sin(th) * B, pz + math.sin(th) * A + math.cos(th) * B])
        info['at'] = [float(h0[0] - s * G[0]), float(h0[2] - s * G[2])]
        info['rest'] = rest
        for role in roles:
            if role in p.get('pitch', {}):
                continue
            times = clip_times(lead_g, lead_b, role)
            info['pitch'][role] = (times, np.array([tip(held(role, t)[1]) for t in times]))
    else:
        info['at'] = [float(v) for v in p['at']]
        info['rest'] = 0.0
    # The tip (front down) at which its body first touches the ground: its points (but its wheels') turned about its
    #  axle, grown, until the lowest is at the ground.
    g_, b_ = loaded[p.get('member', key)]['static']
    pts = np.concatenate([array(g_, b_, pr['attributes']['POSITION'])
                          for pr in g_['meshes'][only_mesh(g_)]['primitives']])

    def lowest(deg):
        th = math.radians(deg)
        return s * float((py + math.cos(th) * (pts[:, 1] - py) - math.sin(th) * (pts[:, 2] - pz)).min())
    lo_, hi_ = info['rest'], info['rest'] + 90
    if lowest(lo_) <= 0 or lowest(hi_) > 0:
        fail(f'{key}: its body should be off the ground at its rest, and reach it tipped forward')
    for _ in range(60):
        mid = (lo_ + hi_) / 2
        lo_, hi_ = (mid, hi_) if lowest(mid) > 0 else (lo_, mid)
    info['ground'] = lo_ - info['rest']
    for role, keys in p.get('pitch', {}).items():
        if role not in roles:
            fail(f'{key}: no clip {role}')
        times = clip_times(lead_g, lead_b, role)
        kt = np.array([k[0] for k in keys], float)
        kv = np.array([info['ground'] if k[1] == 'ground' else k[1] for k in keys], float)
        if kt[0] != 0 or (np.diff(kt) <= 0).any() or kt[-1] > lengths[role] + 1e-6:
            fail(f'{key}.pitch.{role}: keys in order from 0, within the clip')
        if role not in LOOPS and kv[0] != 0:
            fail(f'{key}.pitch.{role}: a clip played once starts at its rest (0), as the group stands')
        info['pitch'][role] = (times, info['rest'] + np.interp(times, kt, kv))
    for role in roles:  # a clip that neither follows nor keys it holds it at its rest
        if role not in info['pitch']:
            times = clip_times(lead_g, lead_b, role)
            info['pitch'][role] = (times, np.full(len(times), info['rest']))
    for role, (times, deg) in info['pitch'].items():  # (its body never below the ground: followed or keyed)
        low = min(lowest(d) for d in deg)
        if low < -1e-3:
            fail(f'{key} goes {-low:.3f} m below the ground in {role}: tipped past where it rests on it')
    rollers[key] = info


def hull_2d(v):
    """The convex hull of 2D points, anticlockwise (Andrew's monotone chain)."""
    pts = sorted(set(map(tuple, np.round(v, 9))))

    def half(points):
        out = []
        for q in points:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (q[1] - out[-2][1]) - \
                    (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(q)
        return out
    lower, upper = half(pts), half(pts[::-1])
    return np.array(lower[:-1] + upper[:-1], float)


def outline(hull, v):
    """How far each of the directions v (2D, from the origin, inside the hull) reaches to the hull's edge."""
    a, b = hull, np.roll(hull, -1, axis=0)
    e = b - a
    d = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)
    cross = lambda x, y: x[..., 0] * y[..., 1] - x[..., 1] * y[..., 0]
    den = cross(d[:, None, :], e[None])  # (points, edges)
    with np.errstate(divide='ignore', invalid='ignore'):
        t = cross(a, e)[None] / den
        u = cross(a[None], d[:, None, :]) / den
    t = np.where((np.abs(den) > 1e-12) & (u >= -1e-9) & (u <= 1 + 1e-9) & (t > 0), t, np.inf)
    return t.min(axis=1)


def wheel_points(p, pts):
    """A wheel's points about its hub (its file's `pts` give its outline): rounded, and mirrored where it says."""
    hub = np.array(p['from'], float)
    mir = bool(p.get('mirror'))
    hull = None
    if 'round' in p:
        hull = hull_2d(pts[:, 1:] - hub[1:])
        if not np.isfinite(outline(hull, np.array([[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0], [0.0, -1.0]]))).all():
            fail(f'a wheel\'s hub ({p["from"]}) should lie within its outline')

    def move(pos, nor):
        q = pos - hub
        if hull is not None:  # each point's distance from its axle scaled by the radius over its outline that way
            r = np.linalg.norm(q[:, 1:], axis=1)
            k = np.where(r > 1e-9, float(p['round']) / outline(hull, q[:, 1:]), 1.0)
            q[:, 1:] *= k[:, None]
        n = nor.copy()
        if mir:
            q[:, 0] *= -1
            n[:, 0] *= -1
        return q, n, mir
    return move


def build(rigged):
    first = next(iter(loaded[lead].values()))[0]
    out = Out(dict(first['asset']))
    if rigged:
        out.g['skins'] = []
        out.g['animations'] = []
    skel = out.node({'name': 'skeleton', 'children': []}, root=True)
    merged = {}  # role -> the rigged members' clips, with their nodes' new indices
    keyed = {}  # (pitch or spin, place) -> its node
    report = {}
    for key, p in place.items():
        m = p.get('member', key)
        kind = kinds[key]
        if kind == 'figure':
            if rigged and 'rigged' in loaded[m]:
                g, b = loaded[m]['rigged']
                mi = only_mesh(g)
                prefix = '' if m == lead else f'{m}_'
                old_root = next(i for i, n in enumerate(g['nodes']) if n.get('name') == 'skeleton')
                remap = {}

                def copy(i):
                    n = g['nodes'][i]
                    new = {k: v for k, v in n.items() if k not in ('children', 'mesh', 'skin')}
                    new['name'] = key if i == old_root else prefix + n['name']
                    if i == old_root:
                        new.update(turned(p['at'], p.get('turn', 0)))
                    j = out.node(new)
                    remap[i] = j
                    kids = [copy(c) for c in n.get('children', [])]
                    if kids:
                        out.g['nodes'][j]['children'] = kids
                    return j
                out.g['nodes'][skel]['children'].append(copy(old_root))
                skin = g['skins'][0]
                out.g['skins'].append({'name': key, 'joints': [remap[j] for j in skin['joints']],
                                       'inverseBindMatrices': out.copy_accessor(g, b, skin['inverseBindMatrices']),
                                       'skeleton': remap[old_root]})
                mesh = out.copy_mesh(g, b, mi, key)
                out.node({'name': f'{key}_mesh', 'mesh': mesh, 'skin': len(out.g['skins']) - 1}, root=True)
                for an in g['animations']:
                    merged.setdefault(an['name'], []).append((g, b, an, remap))
            else:
                g, b = loaded[m]['static']
                mi = only_mesh(g)
                mesh = out.copy_mesh(g, b, mi, key)
                j = out.node({'name': key, **turned(p['at'], p.get('turn', 0)), 'mesh': mesh})
                out.g['nodes'][skel]['children'].append(j)
            report[key] = {'at': p['at'], 'turn': p.get('turn', 0)}
        elif kind == 'roller':
            info = rollers[key]
            g, b = loaded[m]['static']
            mi = only_mesh(g)
            py, pz = p['pivot']
            mesh = out.copy_mesh(g, b, mi, key)
            body_mesh = out.node({'name': f'{key}_mesh', 'translation': [0.0, -float(py), -float(pz)], 'mesh': mesh})
            body = out.node({'name': f'{key}_body', 'translation': [0.0, float(py), float(pz)],
                             'rotation': quat_axis([1, 0, 0], info['rest']), 'children': [body_mesh]})
            whole = out.node({'name': key, 'translation': [info['at'][0], 0.0, info['at'][1]],
                              'scale': [info['scale']] * 3, 'children': [body]})
            out.g['nodes'][skel]['children'].append(whole)
            keyed[('pitch', key)] = body
            report[key] = {'at': [round(v, 4) for v in info['at']], 'rest': round(info['rest'], 3),
                           'ground': round(info['ground'], 3), 'scale': info['scale']}
            for wkey, wp in place.items():
                if kinds[wkey] == 'wheel' and wp['on'] == key:
                    wm = wp.get('member', wkey)
                    g, b = loaded[wm]['static']
                    mi = only_mesh(g)
                    pts_w = np.concatenate([array(g, b, pr['attributes']['POSITION'])
                                            for pr in g['meshes'][mi]['primitives']])
                    mesh = out.copy_mesh(g, b, mi, wkey, wheel_points(wp, pts_w))
                    j = out.node({'name': wkey, 'translation': [float(v) for v in wp['hub']], 'mesh': mesh})
                    out.g['nodes'][whole]['children'].append(j)
                    keyed[('spin', wkey)] = j
                    report[wkey] = {'hub': wp['hub'], 'mirror': bool(wp.get('mirror')),
                                    'round': wp.get('round')}
    if rigged:
        for role in roles:
            anim = {'name': role, 'samplers': [], 'channels': []}
            for g, b, an, remap in merged.get(role, []):
                ins = {}
                for c in an['channels']:
                    s = an['samplers'][c['sampler']]
                    if s['input'] not in ins:
                        ins[s['input']] = out.copy_accessor(g, b, s['input'])
                    anim['samplers'].append({'input': ins[s['input']], 'output': out.copy_accessor(g, b, s['output']),
                                             'interpolation': s.get('interpolation', 'LINEAR')})
                    target = {'node': remap[c['target']['node']], 'path': c['target']['path']}
                    anim['channels'].append({'sampler': len(anim['samplers']) - 1, 'target': target})
            times = clip_times(lead_g, lead_b, role)
            tin = out.add(times.astype(np.float32).reshape(-1, 1), 'SCALAR', 5126, minmax=True)
            for (what, key), node in keyed.items():
                if what == 'pitch':
                    t_, deg = rollers[key]['pitch'][role]
                    q = np.array([quat_axis([1, 0, 0], d) for d in deg])
                else:
                    turn = float(place[key].get('spin', {}).get(role, 0))
                    q = np.array([quat_axis([1, 0, 0], turn * t / lengths[role]) for t in times])
                    if turn % 360 == 0:
                        q[-1] = q[0]  # a whole turn: its last frame is its first
                anim['samplers'].append({'input': tin, 'output': out.add(q.astype(np.float32), 'VEC4', 5126),
                                         'interpolation': 'LINEAR'})
                anim['channels'].append({'sampler': len(anim['samplers']) - 1,
                                         'target': {'node': node, 'path': 'rotation'}})
            out.g['animations'].append(anim)
    return out, report


# Each wheel on the ground: never below it as it turns in any clip (nor as the group stands), its points as they're
#  placed (rounded, mirrored), turned about its axle, on its hub, grown with the thing it's on.
for wkey, wp in place.items():
    if kinds[wkey] != 'wheel':
        continue
    g, b = loaded[wp.get('member', wkey)]['static']
    prims = g['meshes'][only_mesh(g)]['primitives']
    pts_w = np.concatenate([array(g, b, pr['attributes']['POSITION']) for pr in prims])
    q = wheel_points(wp, pts_w)(pts_w.copy(), np.tile([1.0, 0.0, 0.0], (len(pts_w), 1)))[0]
    s_ = rollers[wp['on']]['scale']
    for role in [None] + list(roles):
        turn = float(wp.get('spin', {}).get(role, 0)) if role else 0.0
        times = clip_times(lead_g, lead_b, role) if role else np.array([0.0])
        for t in times:
            th = math.radians(turn * t / lengths[role]) if role else 0.0
            low = s_ * float(wp['hub'][1] + (math.cos(th) * q[:, 1] - math.sin(th) * q[:, 2]).min())
            if low < -1e-3:
                fail(f'{wkey} goes {-low:.3f} m below the ground' + (f' in {role} at {t:.3f} s' if role else '') +
                     ': its hub should be as high as its radius (round)')

static, report = build(False)
static.write(static_out)
if rigged_members:
    rigged, _ = build(True)
    rigged.write(rigged_out)
print('JOIN', json.dumps(report))
