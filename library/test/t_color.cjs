// Compares the live hero shot (no UI, parallax 0) with poster.webp per book (mean RGB over the hotspot boxes) for light-rig variants.
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const { execFileSync } = require('child_process');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const variants = JSON.parse(process.argv[2]);
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1600, height: 900 } })).newPage();
  await p.goto('http://localhost:8899/index.html', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.addStyleTag({ content: '.bar,.intro,.hots,#grain,#shade{display:none!important}' });
  await p.evaluate(() => { const S = window.__lib.S; S.par.tx = S.par.ty = S.par.x = S.par.y = 0; });
  let i = 0;
  for (const v of variants) {
    await p.evaluate(v => {
      const S = window.__lib.S, T = S.THREE; const { kc, lc, cc, hs, hg, tm, exp, ...r } = v; Object.assign(S.rig, r);
      if (kc) S.lights.keyLight.color.set(kc); if (lc) S.lights.lowLight.color.set(lc); if (cc) S.lights.coolLight.color.set(cc); if (hs) S.lights.hemiLight.color.set(hs); if (hg) S.lights.hemiLight.groundColor.set(hg);
      if (tm) { S.renderer.toneMapping = { none: T.NoToneMapping, aces: T.ACESFilmicToneMapping, agx: T.AgXToneMapping, neutral: T.NeutralToneMapping }[tm]; S.scene.traverse(o => { if (o.material) (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => m.needsUpdate = true); }); }
      if (exp) S.renderer.toneMappingExposure = exp;
    }, v);
    await p.waitForTimeout(700);
    await p.screenshot({ path: OUT + `web_col_${i++}.png` });
  }
  await b.close();
  const py = `
import json, numpy as np
from PIL import Image
hs = json.load(open(r'D:/Work/Claude/portfolio/assets/library/hotspots.json'))['images']['poster.webp']['boxes']
ref = np.asarray(Image.open(r'D:/Work/Claude/portfolio/assets/library/poster.webp').convert('RGB').resize((1600, 900))).astype(float)
def mean(a, b):
    x0, y0, x1, y1 = [int(v) for v in (b['x0'] * 1600, b['y0'] * 900, b['x1'] * 1600, b['y1'] * 900)]
    # inner 60% to avoid edges and background
    w, h = x1 - x0, y1 - y0
    r = a[y0 + int(h * .2):y1 - int(h * .2), x0 + int(w * .2):x1 - int(w * .2)]
    return r.reshape(-1, 3).mean(0)
print('poster', {k: [round(c) for c in mean(ref, v)] for k, v in hs.items()})
for n in range(${variants.length}):
    a = np.asarray(Image.open(r'${OUT}web_col_%d.png' % n if False else r'${OUT}web_col_${'{n}'}.png'.replace('{n}', str(n))).convert('RGB')).astype(float)
    row = {k: [round(c) for c in mean(a, v)] for k, v in hs.items()}
    err = np.mean([np.abs(mean(a, v) - mean(ref, v)).mean() for v in hs.values()])
    print(n, row, 'mean abs err', round(err, 1))
`;
  require('fs').writeFileSync('D:/Temp/claude/D--Work-Claude/bcecf7ea-d079-4eb3-b4f8-501e66b96b48/scratchpad/color_cmp.py', py);
  console.log(execFileSync('python', ['D:/Temp/claude/D--Work-Claude/bcecf7ea-d079-4eb3-b4f8-501e66b96b48/scratchpad/color_cmp.py']).toString());
})();
