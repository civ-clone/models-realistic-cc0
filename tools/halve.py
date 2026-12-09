"""halve.py : halves the textures of the set's models, as built, to the roster's sizes (#8).

    python3 -I tools/halve.py

Every model whose roster entry's baked texture (`cut.texture`) is over 256 px has it halved in `roster.json` (but no
smaller than 256: a group's member that small is left), and its files (the model, its rigged one where it has one, and
each extra) have each of their JPEGs over that size halved to match, and each owner's colour over half of it: a JPEG
by macOS's `sips`; the owner's colour, a PNG, here, each 2 x 2 of its pixels averaged, colour and alpha apart,
so where the owner's colour is all there is (alpha 0) the colour under it stays as light as the light it's made of. Nothing else in a file
changes: its meshes, clips and extras are as they were, its binary chunk laid out again round the smaller images. The
manifest's `sha256` of each changed file is written again. A new build from the originals bakes at the roster's size
in the first place, so this is run once: run again, it would halve them again.
"""
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glb  # noqa: E402
import imgsize  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SMALLEST = 256


def halve_jpeg(data, side):
    """A JPEG at `side` px on its longer side, from `data`."""
    with tempfile.TemporaryDirectory() as folder:
        source, made = os.path.join(folder, 'in.jpg'), os.path.join(folder, 'out.jpg')
        open(source, 'wb').write(data)
        subprocess.run(['sips', '-Z', str(side), '-s', 'format', 'jpeg', '-s', 'formatOptions', '80', source,
                        '--out', made], check=True, capture_output=True)
        return open(made, 'rb').read()


def chunk(kind, body):
    return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xFFFFFFFF)


def halve_png(data):
    """An 8-bit grey-and-alpha or RGBA PNG at half its size, each 2 x 2 of its pixels averaged, each channel alone."""
    read = imgsize.png_pixels(data)
    if read is None:
        raise SystemExit('a PNG that is not 8-bit grey and alpha, or RGBA')
    w, h, c, rows = read
    nw, nh = max(1, w // 2), max(1, h // 2)
    out = bytearray()
    for y in range(nh):
        a, b = rows[min(2 * y, h - 1)], rows[min(2 * y + 1, h - 1)]
        out.append(0)
        for x in range(nw):
            x0, x1 = min(2 * x, w - 1) * c, min(2 * x + 1, w - 1) * c
            for k in range(c):
                out.append((a[x0 + k] + a[x1 + k] + b[x0 + k] + b[x1 + k] + 2) // 4)
    head = struct.pack('>IIBBBBB', nw, nh, 8, {2: 4, 4: 6}[c], 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', head) + chunk(b'IDAT', zlib.compress(bytes(out), 9)) + \
        chunk(b'IEND', b'')


def pack(gltf, binary, images):
    """The file's bytes, with each image `i` in `images` given its new bytes, the binary chunk laid out again."""
    views = gltf['bufferViews']
    replaced = {gltf['images'][i]['bufferView']: data for i, data in images.items()}
    out = bytearray()
    for at, view in enumerate(views):
        body = replaced.get(at)
        if body is None:
            start = view.get('byteOffset', 0)
            body = binary[start:start + view['byteLength']]
        out += b'\0' * (-len(out) % 4)
        view['byteOffset'] = len(out)
        view['byteLength'] = len(body)
        out += body
    out += b'\0' * (-len(out) % 4)
    gltf['buffers'][0]['byteLength'] = len(out)
    text = json.dumps(gltf, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    text += b' ' * (-len(text) % 4)
    total = 12 + 8 + len(text) + 8 + len(out)
    return struct.pack('<III', glb.GLB_MAGIC, 2, total) + struct.pack('<II', len(text), glb.JSON_CHUNK) + text + \
        struct.pack('<II', len(out), glb.BIN_CHUNK) + bytes(out)


def halve_file(path):
    gltf, binary = glb.read(path)
    if len(gltf.get('buffers', [])) != 1:
        raise SystemExit(f'{path}: one buffer expected')
    images = {}
    for i, image in enumerate(gltf.get('images', [])):
        view = gltf['bufferViews'][image['bufferView']]
        start = view.get('byteOffset', 0)
        data = binary[start:start + view['byteLength']]
        w, h = imgsize.size(data)
        # A group's member baked at the smallest already (a cart's wheel) is left as it is, with its owner's colour.
        if image.get('mimeType') == 'image/jpeg':
            if max(w, h) > SMALLEST:
                images[i] = halve_jpeg(data, max(w, h) // 2)
        elif image.get('mimeType') == 'image/png':
            if max(w, h) > SMALLEST // 2:
                images[i] = halve_png(data)
        else:
            raise SystemExit(f'{path}: image {i} is neither a JPEG nor a PNG')
    made = pack(gltf, binary, images)
    open(path, 'wb').write(made)
    return hashlib.sha256(made).hexdigest()


def main():
    roster_path, manifest_path = os.path.join(ROOT, 'roster.json'), os.path.join(ROOT, 'manifest.json')
    roster, manifest = json.load(open(roster_path)), json.load(open(manifest_path))
    models = roster.get('models', {})
    rigged = {f'rigged/{mid}.glb' for mid in models}
    # Each file the roster bakes, with the entry whose texture it's baked at: a model's, its rigged one's, and each
    #  extra's.
    files = [(f'{mid}.glb', entry) for mid, entry in models.items()] + \
        [(rel, models[rel[len('rigged/'):-len('.glb')]]) for rel in sorted(rigged)
         if os.path.exists(os.path.join(ROOT, 'models', rel))] + \
        list(roster.get('extras', {}).items())
    # A rigged file that's also an extra (models-realistic-by's Diplomat) halved once, as the extra.
    files = list({rel: (rel, entry) for rel, entry in files}.values())
    entries = {id(entry): entry for _, entry in files}
    cuts = {key: ([me['cut'] for me in entry['members'].values()] if 'members' in entry else [entry['cut']])
            for key, entry in entries.items()}
    halving = {key for key, each in cuts.items() if max(cut['texture'] for cut in each) > SMALLEST}
    changed = {}
    for rel, entry in files:
        if id(entry) in halving:
            path = os.path.join(ROOT, 'models', rel)
            changed[os.path.relpath(path, ROOT).replace(os.sep, '/')] = halve_file(path)
    for key in halving:
        for cut in cuts[key]:
            cut['texture'] = max(SMALLEST, cut['texture'] // 2)
    # The manifest's hash of each file changed, wherever it names one.
    def rehash(node):
        if isinstance(node, dict):
            if node.get('file') in changed and 'sha256' in node:
                node['sha256'] = changed[node['file']]
            for value in node.values():
                rehash(value)
        elif isinstance(node, list):
            for value in node:
                rehash(value)
    rehash(manifest)
    open(roster_path, 'w').write(json.dumps(roster, indent=2, ensure_ascii=False) + '\n')
    open(manifest_path, 'w').write(json.dumps(manifest, indent=1, ensure_ascii=False) + '\n')
    print(f'{len(halving)} entries halved, {len(changed)} files')


if __name__ == '__main__':
    main()
