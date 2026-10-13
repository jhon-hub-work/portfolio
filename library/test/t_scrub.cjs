// Scrubs the grab clips to fixed frames (hero camera, no UI) -> renders/web_scrub_<key>_<frame>.png and a sheet
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const FR = process.argv[2] ? JSON.parse(process.argv[2]) : [94, 132, 151, 'end'];
const KEYS = process.argv[3] ? JSON.parse(process.argv[3]) : ['blue', 'green', 'red'];
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1600, height: 900 } })).newPage();
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 300)));
  await p.goto('http://localhost:8899/index.html', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.addStyleTag({ content: '.bar,.intro,.hots,#grain,#shade,.skip-links{display:none!important}' });
  await p.evaluate(() => { const S = window.__lib.S; S.par.tx = S.par.ty = S.par.x = S.par.y = 0; });
  await p.waitForTimeout(800);
  for (const key of KEYS) for (const f of FR) {
    await p.evaluate(([key, f]) => {
      const S = window.__lib.S; S.stop(); S.handRig.visible = true;
      for (const a of Object.values(S.actions)) a.stop();
      const a = S.actions['grab_' + key]; a.reset(); a.play(); a.paused = true;
      const fr = f === 'end' ? S.info[key].end : f; a.time = Math.min(a.getClip().duration, (fr - 1) / 24); S.mixer.update(0);
      S.rig.freeze = true; S.renderOnce();
    }, [key, f]);
    await p.waitForTimeout(250);
    await p.evaluate(() => window.__lib.S.renderOnce());
    await p.screenshot({ path: OUT + `web_scrub_${key}_${f}.png` });
  }
  await b.close();
})();
