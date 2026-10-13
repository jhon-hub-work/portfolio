// Sweeps the hero lighting params of the load-test page and prints how close the hero books come to the Cycles poster (mean RGB per book).
//   node tune.cjs "key=1,hamb=0.5,pt=6" "key=0.6,hamb=0.4,pt=6" ...
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const sharp = require('D:/Work/Claude/portfolio/library/blender/export/tools/node_modules/sharp');
const { spawn } = require('child_process');
const POSTER = 'D:/Work/Claude/portfolio/library/blender/export/work/poster_wide_1600.png';
const REG = { blue: [915, 200, 1030, 720], green: [1045, 220, 1140, 700], red: [640, 260, 800, 650], bgbooks: [1190, 180, 1540, 640] };
async function stats(buf) {
  const { data, info } = await sharp(buf).removeAlpha().raw().toBuffer({ resolveWithObject: true });
  const out = {};
  for (const [k, [x0, y0, x1, y1]] of Object.entries(REG)) {
    let r = 0, g = 0, b = 0, n = 0;
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const i = (y * info.width + x) * 3; r += data[i]; g += data[i + 1]; b += data[i + 2]; n++; }
    out[k] = [r / n, g / n, b / n].map(v => Math.round(v * 10) / 10);
  }
  return out;
}
(async () => {
  const srv = spawn('python', ['-m', 'http.server', '8977', '--bind', '127.0.0.1'], { cwd: 'D:/Work/Claude/portfolio', stdio: 'ignore' });
  await new Promise(r => setTimeout(r, 1500));
  const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist', '--enable-webgl', '--use-angle=d3d11'] });
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
  const ref = await stats(require('fs').readFileSync(POSTER));
  console.log('POSTER', JSON.stringify(ref));
  for (const q of process.argv.slice(2)) {
    await page.goto('http://127.0.0.1:8977/library/blender/export/loadtest/index.html?fire=0&' + q.replace(/,/g, '&'));
    await page.waitForFunction('window.__ready === true', null, { timeout: 120000 });
    await page.evaluate('window.shot(null, 1)');
    const st = await stats(await page.screenshot());
    console.log('TUNE', q, JSON.stringify(st));
  }
  await browser.close(); srv.kill();
})();
