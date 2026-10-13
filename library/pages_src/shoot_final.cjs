// Final screenshots for the book pages -> library/pages_src/shots/*.png  (Edge, never Chrome)
// dryoungedit.com is masked in the DOM before the shot: brand/doctor text, logo marks, every photo are blurred.
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/pages_src/shots/';
const DESK = { width: 1440, height: 900 }, PHONE = { width: 390, height: 844 };

async function newPage(browser, vp, mobile) {
  const ctx = await browser.newContext({ viewport: vp, deviceScaleFactor: mobile ? 2 : 1, isMobile: mobile, hasTouch: mobile });
  return ctx.newPage();
}
async function go(page, url, wait = 3500) {
  try { await page.goto(url, { waitUntil: 'networkidle', timeout: 45000 }); } catch (e) { console.log('warn', url, e.message.slice(0, 60)); }
  await page.waitForTimeout(wait);
}
async function hideBottomFixed(page) {   // cookie banner, chat bubble, floating pills near the bottom of the viewport
  await page.evaluate(() => {
    document.querySelectorAll('*').forEach(el => {
      const cs = getComputedStyle(el);
      if (cs.position === 'fixed') {
        const r = el.getBoundingClientRect();
        if (r.top > innerHeight * 0.55) el.style.setProperty('display', 'none', 'important');
      }
    });
  });
}
async function scrollShot(page, y, file) {
  await page.evaluate(v => window.scrollTo(0, v), y);
  await page.waitForTimeout(1500);
  await page.screenshot({ path: OUT + file });
  console.log('shot', file);
}
const MASK = () => {
  const style = document.createElement('style');
  style.textContent = `.__bl{filter:blur(11px)!important} .__bl2{filter:blur(30px)!important}
    .hero > .__veil{position:absolute;inset:0;z-index:1;backdrop-filter:blur(34px);-webkit-backdrop-filter:blur(34px);pointer-events:none}`;
  document.head.appendChild(style);
  const re = /young|lauren|dryoungedit|skin edit|dr y|mohs|brisbane|australasian|dermatolog|surgeon/i;
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const hits = new Set();
  while (w.nextNode()) { const n = w.currentNode; if (re.test(n.nodeValue) && n.parentElement) hits.add(n.parentElement); }
  hits.forEach(el => el.classList.add('__bl'));
  document.querySelectorAll('img, picture, video, canvas, header svg, nav svg, footer svg, .logo, [class*=logo], [class*=brand]').forEach(el => el.classList.add('__bl2'));
  document.querySelectorAll('a[href*="instagram"], a[href*="mailto"], [class*=handle]').forEach(el => el.classList.add('__bl'));
  const hero = document.querySelector('.hero');
  if (hero) { hero.style.position = 'relative'; const v = document.createElement('div'); v.className = '__veil'; hero.prepend(v); [...hero.children].forEach(c => { if (c !== v) { c.style.position = c.style.position || 'relative'; c.style.zIndex = 2; } }); }
  // make sure text hits inside the hero are blurred too
  return hits.size;
};

(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true });
  let p;

  // Wave3 (live)
  p = await newPage(b, DESK); await go(p, 'https://wave3collectiveph.com');
  await scrollShot(p, 0, 'wave3_hero.png'); await scrollShot(p, 900, 'wave3_shop.png'); await p.context().close();
  p = await newPage(b, PHONE, true); await go(p, 'https://wave3collectiveph.com'); await p.screenshot({ path: OUT + 'wave3_phone.png' }); await p.context().close();

  // Salo (live): hide cookie banner + chat bubble
  p = await newPage(b, DESK); await go(p, 'https://saloph.com', 5000); await hideBottomFixed(p);
  await scrollShot(p, 0, 'salo_hero.png'); await scrollShot(p, 5400, 'salo_album.png'); await p.context().close();

  // YTAutomationbyJhon (live)
  p = await newPage(b, DESK); await go(p, 'https://ytautomationbyjhon.vercel.app');
  await scrollShot(p, 0, 'ytauto_hero.png'); await scrollShot(p, 5400, 'ytauto_results.png'); await p.context().close();
  p = await newPage(b, PHONE, true); await go(p, 'https://ytautomationbyjhon.vercel.app'); await p.screenshot({ path: OUT + 'ytauto_phone.png' }); await p.context().close();

  // Website for a dermatology clinic client: masked
  p = await newPage(b, DESK); await go(p, 'https://dryoungedit.com');
  console.log('masked text nodes', await p.evaluate(MASK)); await p.waitForTimeout(1000);
  await scrollShot(p, 0, 'derm_hero.png'); await scrollShot(p, 900, 'derm_newsletter.png'); await scrollShot(p, 1800, 'derm_topics.png'); await p.context().close();
  p = await newPage(b, PHONE, true); await go(p, 'https://dryoungedit.com');
  console.log('masked text nodes (phone)', await p.evaluate(MASK)); await p.waitForTimeout(1000);
  await p.screenshot({ path: OUT + 'derm_phone.png' }); await p.context().close();
  await b.close();
})();
