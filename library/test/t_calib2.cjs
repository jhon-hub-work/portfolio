const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const variants = JSON.parse(process.argv[2]);   // [{key,low,cool,pt,hemi}]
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
    await p.evaluate(v => { const S = window.__lib.S; const { kc, lc, cc, hs, hg, ...r } = v; Object.assign(S.rig, r); if (kc) S.lights.keyLight.color.set(kc); if (lc) S.lights.lowLight.color.set(lc); if (cc) S.lights.coolLight.color.set(cc); if (hs) S.lights.hemiLight.color.set(hs); if (hg) S.lights.hemiLight.groundColor.set(hg); }, v);
    await p.waitForTimeout(600);
    await p.screenshot({ path: OUT + `web_cal_${i++}.png`, clip: { x: 560, y: 120, width: 1000, height: 640 } });
  }
  await b.close();
})();
