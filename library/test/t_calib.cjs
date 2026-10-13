const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const variants = JSON.parse(process.argv[2] || '[[0.55,1.0,0.35],[0.8,0.7,0.3],[0.9,0.5,0.25],[0.7,0.35,0.2]]');   // [env, fireScale, hemi]
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1600, height: 900 } })).newPage();
  await p.goto('http://localhost:8899/index.html', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.addStyleTag({ content: '.bar,.intro,.hots,#grain,#shade{display:none!important}' });
  await p.evaluate(() => { const S = window.__lib.S; S.par.tx = S.par.ty = S.par.x = S.par.y = 0; });
  let i = 0;
  for (const [env, fire, hemi] of variants) {
    await p.evaluate(([env, fire, hemi]) => { const S = window.__lib.S; S.scene.environmentIntensity = env; window.__fireScale = fire; S.scene.children.forEach(c => { if (c.isHemisphereLight) c.intensity = hemi; }); S.hooks.frame.length = 0; S.hooks.frame.push(() => { S.fireLight.intensity = (1.5 + 2.2 * 0.6) * window.__fireScale; }); }, [env, fire, hemi]);
    await p.waitForTimeout(700);
    await p.screenshot({ path: OUT + `web_cal_${i++}.png`, clip: { x: 560, y: 120, width: 1000, height: 640 } });
  }
  await b.close();
})();
