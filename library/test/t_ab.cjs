// A/B: live scene (no UI) at 1600x900 vs the reference still, side by side -> renders/web_ab.png
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const dir = process.argv[2] || 'standin_raw', ref = process.argv[3] || 'D:/Work/Claude/portfolio/library/renders/fire_final_hero.jpg';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1600, height: 900 } })).newPage();
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 300)));
  await p.goto(dir.startsWith('http') ? dir : 'http://localhost:8899/index.html?assets=library/test/' + dir + '/', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.addStyleTag({ content: '.bar,.intro,.hots,#grain,#shade{display:none!important}' });
  await p.evaluate(() => { const S = window.__lib.S; S.par.tx = 0; S.par.ty = 0; S.par.x = 0; S.par.y = 0; });
  await p.waitForTimeout(2500);
  await p.screenshot({ path: OUT + 'web_ab_live.png' });
  await b.close();
  const { execFileSync } = require('child_process');
  execFileSync('python', ['-c', `from PIL import Image
a=Image.open(r'${OUT}web_ab_live.png').convert('RGB'); r=Image.open(r'${ref}').convert('RGB').resize(a.size)
s=Image.new('RGB',(a.width*2,a.height)); s.paste(a,(0,0)); s.paste(r,(a.width,0)); s.resize((1920,540)).save(r'${OUT}web_ab.png',quality=90)`]);
})();
