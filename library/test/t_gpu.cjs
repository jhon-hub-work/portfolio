const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
(async () => {
  for (const args of [[], ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'], ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']]) {
    const b = await chromium.launch({ channel: 'msedge', headless: true, args });
    const p = await (await b.newContext({ viewport: { width: 800, height: 500 } })).newPage();
    await p.goto('about:blank');
    const r = await p.evaluate(() => { const c = document.createElement('canvas'); const gl = c.getContext('webgl2'); if (!gl) return 'no webgl2'; const e = gl.getExtension('WEBGL_debug_renderer_info'); return e ? gl.getParameter(e.UNMASKED_RENDERER_WEBGL) : 'noinfo'; });
    console.log(JSON.stringify(args), '=>', r);
    await b.close();
  }
})();
