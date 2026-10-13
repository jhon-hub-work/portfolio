import struct, json, sys
def read(path):
    b = open(path,'rb').read()
    l = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20+l]); return j, b
if __name__ == '__main__':
    j, b = read(sys.argv[1])
    print('nodes', len(j['nodes']), 'meshes', len(j.get('meshes',[])), 'skins', len(j.get('skins',[])), 'mats', len(j.get('materials',[])), 'images', len(j.get('images',[])))
    for a in j.get('animations', []):
        tmax = 0
        for s in a['samplers']:
            acc = j['accessors'][s['input']]; tmax = max(tmax, acc['max'][0]); n = acc['count']
        print('ANIM', a['name'], 'channels', len(a['channels']), 'samplers', len(a['samplers']), 'duration %.3f s' % tmax, 'keys', n)
        tg = sorted(set(j['nodes'][c['target']['node']].get('name') for c in a['channels']))
        print('   targets', tg)
    print('root nodes', [j['nodes'][i]['name'] for i in j['scenes'][0]['nodes']])
    print('ext', j.get('extensionsUsed'), 'bytes', len(b))
