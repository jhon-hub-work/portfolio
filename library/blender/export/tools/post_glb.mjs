// scene_raw.glb (Blender export) -> scene.glb: rest-pose fix, animation resample, WebP textures (KTX2 needs toktx, absent here), Draco geometry.
//   node post_glb.mjs <in.glb> <out.glb> [--tol 0.0002] [--no-draco] [--q-atlas 78 --q-base 82 --q-nrm 85 --q-orm 80]
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { resample, prune, dedup, textureCompress, draco } from '@gltf-transform/functions';
import draco3d from 'draco3dgltf';
import sharp from 'sharp';
import fs from 'fs';

const args = process.argv.slice(2);
const [inp, outp] = args;
const opt = (k, d) => { const i = args.indexOf('--' + k); return i >= 0 ? Number(args[i + 1]) : d; };
const tol = opt('tol', 0.0002);
const qa = opt('q-atlas', 78), qb = opt('q-base', 82), qn = opt('q-nrm', 85), qo = opt('q-orm', 80);

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'draco3d.decoder': await draco3d.createDecoderModule(),
  'draco3d.encoder': await draco3d.createEncoderModule(),
});
const doc = await io.read(inp);
const root = doc.getRoot();

// 1. rest pose of the three books = frame 1 of the green clip (Blender exports whichever clip it sampled last)
const clip = JSON.parse(fs.readFileSync(new URL('../work/clip_green.json', import.meta.url)));
for (const n of root.listNodes()) {
  const rows = clip.books[n.getName() + '_pages'];
  if (!rows) continue;
  const [l, q] = rows[0];
  n.setTranslation([l[0], l[2], -l[1]]);
  n.setRotation([q[1], q[3], -q[2], q[0]]);       // Blender (w,x,y,z), Z-up -> glTF (x,y,z,w), Y-up
  console.log('rest fixed', n.getName());
}

// 2. animation: drop redundant keys
await doc.transform(resample({ tolerance: tol }), prune({ keepLeaves: true }), dedup());

// 3. textures -> WebP, quality by role
const jobs = [[/_nrm/i, qn], [/_orm/i, qo], [/atlas|lit_/i, qa], [/./, qb]];
const done = new Set();
for (const [pat, q] of jobs) {
  const tex = root.listTextures().filter((t) => !done.has(t) && pat.test(t.getName() || t.getURI() || ''));
  for (const t of tex) done.add(t);
  if (!tex.length) continue;
  await doc.transform(textureCompress({ encoder: sharp, targetFormat: 'webp', quality: q, effort: 6,
                                        pattern: new RegExp(tex.map((t) => (t.getName() || t.getURI()).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')) }));
}
// 4. geometry: Draco
if (!args.includes('--no-draco')) {
  await doc.transform(draco({ method: 'edgebreaker', quantizePosition: 14, quantizeNormal: 10, quantizeTexcoord: 13, quantizeColor: 8, quantizeGeneric: 12 }));
}
root.getAsset().generator = 'Blender 5.2.2 -> gltf-transform (library web export)';
await io.write(outp, doc);
console.log('wrote', outp, (fs.statSync(outp).size / 1024).toFixed(1), 'KB');
