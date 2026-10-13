import struct, json, sys
b = open(sys.argv[1], 'rb').read()
jl = struct.unpack('<I', b[12:16])[0]
j = json.loads(b[20:20 + jl])
bv = j['bufferViews']; acc = j['accessors']
used = {}
def tag(i, name):
    used.setdefault(i, name)
for img in j['images']:
    tag(img['bufferView'], 'tex:' + img.get('name', '?'))
for m in j['meshes']:
    for p in m['primitives']:
        d = p.get('extensions', {}).get('KHR_draco_mesh_compression')
        if d: tag(d['bufferView'], 'mesh:' + m['name'])
        else:
            for a in list(p['attributes'].values()) + ([p['indices']] if 'indices' in p else []):
                tag(acc[a]['bufferView'], 'mesh:' + m['name'])
for an in j['animations']:
    for s in an['samplers']:
        for k in ('input', 'output'):
            tag(acc[s[k]]['bufferView'], 'anim:' + an['name'])
for s in j.get('skins', []):
    if 'inverseBindMatrices' in s: tag(acc[s['inverseBindMatrices']]['bufferView'], 'skin')
sizes = {}
for i, v in enumerate(bv):
    sizes[used.get(i, 'other')] = sizes.get(used.get(i, 'other'), 0) + v['byteLength']
cat = {}
for k, v in sizes.items():
    c = k.split(':')[0]; cat[c] = cat.get(c, 0) + v
print('FILE', len(b), 'bytes = %.2f MB' % (len(b) / 1048576))
for c, v in sorted(cat.items(), key=lambda x: -x[1]): print('  %-6s %8.1f KB' % (c, v / 1024))
print('--- textures'); [print('  %-34s %7.1f KB' % (k, v / 1024)) for k, v in sorted(sizes.items(), key=lambda x: -x[1]) if k.startswith('tex:')]
print('--- geometry (draco)'); [print('  %-34s %7.1f KB' % (k, v / 1024)) for k, v in sorted(sizes.items(), key=lambda x: -x[1]) if k.startswith('mesh:')]
print('--- animation'); [print('  %-34s %7.1f KB' % (k, v / 1024)) for k, v in sorted(sizes.items(), key=lambda x: -x[1]) if k.startswith('anim:')]
print('json chunk', jl, 'bytes')
