// Hill-climbs the hero light rig so the live books match poster.webp (mean RGB inside each hotspot box).
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const fs = require('fs');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const sharp = null;
(async () => {
  // poster means from python once
  const { execFileSync } = require('child_process');
  const py = (code, args = []) => execFileSync('python', ['-c', code, ...args], { maxBuffer: 1 << 26 }).toString();
  const refJson = JSON.parse(py(`
import json, numpy as np
from PIL import Image
hs = json.load(open(r'D:/Work/Claude/portfolio/assets/library/hotspots.json'))['images']['poster.webp']['boxes']
ref = np.asarray(Image.open(r'D:/Work/Claude/portfolio/assets/library/poster.webp').convert('RGB').resize((1600, 900))).astype(float)
out = {}
for k, b in hs.items():
    x0, y0, x1, y1 = [int(v) for v in (b['x0'] * 1600, b['y0'] * 900, b['x1'] * 1600, b['y1'] * 900)]
    w, h = x1 - x0, y1 - y0
    out[k] = ref[y0 + int(h * .2):y1 - int(h * .2), x0 + int(w * .2):x1 - int(w * .2)].reshape(-1, 3).mean(0).tolist()
print(json.dumps(out))
`));
  const measure = path => JSON.parse(py(`
import json, sys, numpy as np
from PIL import Image
hs = json.load(open(r'D:/Work/Claude/portfolio/assets/library/hotspots.json'))['images']['poster.webp']['boxes']
a = np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype(float)
out = {}
for k, b in hs.items():
    x0, y0, x1, y1 = [int(v) for v in (b['x0'] * 1600, b['y0'] * 900, b['x1'] * 1600, b['y1'] * 900)]
    w, h = x1 - x0, y1 - y0
    out[k] = a[y0 + int(h * .2):y1 - int(h * .2), x0 + int(w * .2):x1 - int(w * .2)].reshape(-1, 3).mean(0).tolist()
print(json.dumps(out))
`, [path]));
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1600, height: 900 } })).newPage();
  await p.goto('http://localhost:8899/index.html', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.addStyleTag({ content: '.bar,.intro,.hots,#grain,#shade{display:none!important}' });
  await p.evaluate(() => { const S = window.__lib.S; S.par.tx = S.par.ty = S.par.x = S.par.y = 0; S.hooks.frame.length = 0; S.rig.freeze = true; });
  // freeze the flicker so measurements are stable: set rig scales and fix f = 0.5
  await p.evaluate(() => { window.__fixflicker = true; });
  const apply = async P => {
    await p.evaluate(P => {
      const S = window.__lib.S;
      S.rig.key = P.k; S.rig.low = P.l; S.rig.cool = P.c; S.rig.pt = P.pt; S.rig.hemi = P.h;
      S.lights.keyLight.color.setRGB(P.kr, P.kg, P.kb);
      S.lights.hemiLight.color.setRGB(P.hr, P.hg, P.hb);
    }, P);
    await p.waitForTimeout(450);
    await p.screenshot({ path: OUT + 'web_opt.png' });
    return measure(OUT + 'web_opt.png');
  };
  const cost = m => { let s = 0; for (const k of Object.keys(refJson)) for (let c = 0; c < 3; c++) s += (m[k][c] - refJson[k][c]) ** 2; return s; };
  let P = { k: 2.2, l: 0.8, c: 0.3, pt: 2, h: 0.6, kr: 1, kg: 0.72, kb: 0.4, hr: 0.3, hg: 0.28, hb: 0.38 };
  let best = cost(await apply(P)); console.log('start', best.toFixed(0));
  let step = 0.35;
  for (let it = 0; it < 120; it++) {
    const keys = Object.keys(P); const key = keys[Math.floor(Math.random() * keys.length)];
    const Q = { ...P }; Q[key] = Math.max(0, P[key] * (1 + (Math.random() * 2 - 1) * step) + (Math.random() - 0.5) * 0.02);
    if (/^(kr|kg|kb|hr|hg|hb)$/.test(key)) Q[key] = Math.min(1.2, Q[key]);
    const c = cost(await apply(Q)); if (it < 6) console.log('try', key, Q[key].toFixed(3), c.toFixed(0));
    if (c < best) { best = c; P = Q; console.log(it, 'best', best.toFixed(0), JSON.stringify(P, (k, v) => typeof v === 'number' ? +v.toFixed(3) : v)); }
    if (it % 30 === 29) step *= 0.6;
  }
  fs.writeFileSync(OUT + 'web_opt_best.json', JSON.stringify(P));
  console.log('FINAL', JSON.stringify(P), best.toFixed(0));
  await b.close();
})();
