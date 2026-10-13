const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const { spawn } = require('child_process');
(async () => {
  const srv = spawn('python', ['-m', 'http.server', '8977', '--bind', '127.0.0.1'], { cwd: 'D:/Work/Claude/portfolio', stdio: 'ignore' });
  await new Promise(r => setTimeout(r, 1500));
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:8977/library/blender/export/loadtest/index.html?glb=/assets/library/scene.glb&fire=0');
  for (const src of ['/assets/library/fire_loop.webm', '/assets/library/fire_loop.mp4']) {
    const r = await page.evaluate(async (src) => {
      const v = document.createElement('video'); v.src = src; v.muted = true; v.crossOrigin = 'anonymous';
      await new Promise((res, rej) => { v.addEventListener('loadeddata', res, { once: true }); v.addEventListener('error', () => rej(new Error('video error')), { once: true }); v.load(); });
      v.currentTime = 20 / 24; await new Promise(res => v.addEventListener('seeked', res, { once: true }));
      const c = document.createElement('canvas'); c.width = v.videoWidth; c.height = v.videoHeight; const g = c.getContext('2d'); g.drawImage(v, 0, 0);
      const px = (x, y) => Array.from(g.getImageData(x, y, 1, 1).data.slice(0, 3));
      let mx = 0, mn = 255; const d = g.getImageData(0, 0, c.width, c.height).data; for (let i = 0; i < d.length; i += 4) { const l = d[i] + d[i + 1] + d[i + 2]; mx = Math.max(mx, l); mn = Math.min(mn, l); }
      return { src, size: [v.videoWidth, v.videoHeight], duration: v.duration, corner: px(2, 2), topright: px(c.width - 3, 3), centre: px(c.width >> 1, c.height * 0.7 | 0), minSum: mn, maxSum: mx };
    }, src);
    console.log('VIDEO', JSON.stringify(r));
  }
  await browser.close(); srv.kill();
})().catch(e => { console.error('FAIL', e.message); process.exit(1); });
