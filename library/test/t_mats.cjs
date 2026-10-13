const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  await p.goto('http://localhost:8899/index.html', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  const out = await p.evaluate(() => {
    const S = window.__lib.S; const rows = []; const seen = new Set();
    S.root.traverse(o => {
      if (!o.isMesh) return;
      (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
        if (seen.has(m)) return; seen.add(m);
        const tx = k => m[k] ? `${k}:${m[k].colorSpace || 'none'}${m[k].flipY ? '' : ''}` : null;
        rows.push({ mesh: o.name, skinned: !!o.isSkinnedMesh, mat: m.name, type: m.type, color: m.color && m.color.getHexString(), metal: m.metalness, rough: m.roughness, maps: ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap'].map(tx).filter(Boolean).join(','), same: m.roughnessMap && m.metalnessMap ? m.roughnessMap === m.metalnessMap : null, sheen: m.sheen, clearcoat: m.clearcoat, side: m.side, nScale: m.normalScale && m.normalScale.x, img: m.map && m.map.image ? (m.map.image.width + 'x' + m.map.image.height) : null });
      });
    });
    return rows;
  });
  out.forEach(r => console.log(JSON.stringify(r)));
  await b.close();
})();
