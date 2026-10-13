// Renders the book pages (aged cream paper, Geist, dark ink) to PNG with Edge, then convert.py makes webp.
// Output: pages_src/out/*.png + pages_src/out/manifest.json (link + video rectangles, normalised 0..1).
// Run: node build_pages.cjs        (never Chrome: Edge only)
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');
const ROOT = 'D:/Work/Claude/portfolio/library/pages_src/';
const U = p => 'file:///' + ROOT + p;
const PW = 1024, PH = 1484;

// ------------------------------------------------------------------ shared css
const noise = enc => `url("data:image/svg+xml;utf8,${encodeURIComponent(enc)}")`;
const NOISE_FINE = noise(`<svg xmlns='http://www.w3.org/2000/svg' width='512' height='512'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' seed='4'/><feColorMatrix values='0 0 0 0 .30  0 0 0 0 .21  0 0 0 0 .10  0 0 0 .62 -.12'/></filter><rect width='512' height='512' filter='url(#n)'/></svg>`);
const NOISE_BIG = noise(`<svg xmlns='http://www.w3.org/2000/svg' width='1024' height='1484'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.0035 .006' numOctaves='5' seed='11'/><feColorMatrix values='0 0 0 0 .42  0 0 0 0 .28  0 0 0 0 .10  0 0 0 1.5 -.55'/></filter><rect width='1024' height='1484' filter='url(#n)'/></svg>`);
const FIBRE = noise(`<svg xmlns='http://www.w3.org/2000/svg' width='600' height='600'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.02 .9' numOctaves='2' seed='7'/><feColorMatrix values='0 0 0 0 .35  0 0 0 0 .25  0 0 0 0 .12  0 0 0 .5 -.18'/></filter><rect width='600' height='600' filter='url(#n)'/></svg>`);

const CSS = `
@font-face{font-family:Geist;src:url(${U('fonts/Geist-Variable.woff2')}) format('woff2');font-weight:100 900}
@font-face{font-family:'Geist Mono';src:url(${U('fonts/GeistMono-Variable.woff2')}) format('woff2');font-weight:100 900}
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:${PW}px;height:${PH}px;background:#e4d7b4}
:root{--ink:#2b2418;--muted:#76674d;--forest:#1e3a2d;--rule:rgba(43,36,24,.32)}
.pg{position:relative;width:${PW}px;height:${PH}px;overflow:hidden;background:#eee3c8;color:var(--ink);font-family:Geist,sans-serif;-webkit-font-smoothing:antialiased}
.pg .tx{position:absolute;inset:0;background-image:${NOISE_FINE};mix-blend-mode:multiply;opacity:.38;pointer-events:none}
.pg .fb{position:absolute;inset:0;background-image:${FIBRE};mix-blend-mode:multiply;opacity:.28;pointer-events:none}
.pg .st{position:absolute;inset:0;background-image:${NOISE_BIG};mix-blend-mode:multiply;opacity:.32;pointer-events:none}
.pg .fx{position:absolute;inset:0;pointer-events:none;
  background:
   radial-gradient(circle at 18% 22%,rgba(120,70,20,.13) 0,transparent 36px),
   radial-gradient(circle at 81% 71%,rgba(120,70,20,.10) 0,transparent 52px),
   radial-gradient(circle at 63% 9%,rgba(120,70,20,.09) 0,transparent 30px),
   radial-gradient(circle at 30% 88%,rgba(120,70,20,.09) 0,transparent 44px),
   radial-gradient(ellipse at 50% 50%,transparent 52%,rgba(112,74,30,.20) 100%)}
.pg.R .gt{position:absolute;inset:0 auto 0 0;width:150px;background:linear-gradient(to right,rgba(58,34,10,.38),rgba(58,34,10,.16) 28%,rgba(58,34,10,0));pointer-events:none}
.pg.L .gt{position:absolute;inset:0 0 0 auto;width:150px;background:linear-gradient(to left,rgba(58,34,10,.38),rgba(58,34,10,.16) 28%,rgba(58,34,10,0));pointer-events:none}
.pg .edge{position:absolute;inset:0;box-shadow:inset 0 0 60px rgba(100,66,26,.20);pointer-events:none}
.body{position:absolute;inset:0;display:flex;flex-direction:column;z-index:2}
.pg.L .body{padding:118px 138px 118px 100px}
.pg.R .body{padding:118px 100px 118px 138px}
.kicker{font:500 22px/1 'Geist Mono',monospace;letter-spacing:.18em;text-transform:uppercase;color:var(--muted)}
.title{font-weight:600;font-size:84px;line-height:1.0;letter-spacing:-.025em;margin-top:30px}
.rule{height:2px;background:var(--rule);margin:40px 0 38px;width:100%}
.lede{font-weight:400;font-size:37px;line-height:1.32;letter-spacing:-.005em}
ul.bul{list-style:none;margin-top:44px;display:flex;flex-direction:column;gap:26px}
ul.bul li{font-size:30px;line-height:1.38;padding-left:44px;position:relative;color:#3a3223}
ul.bul li::before{content:'';position:absolute;left:0;top:.62em;width:26px;height:2px;background:var(--forest)}
ul.bul li b{font-weight:600;color:var(--ink)}
.grow{flex:1}
.stack{margin-top:36px;padding-top:26px;border-top:2px solid var(--rule)}
.stack .k{font:500 20px/1 'Geist Mono',monospace;letter-spacing:.18em;text-transform:uppercase;color:var(--muted);margin-bottom:14px}
.stack .v{font-size:27px;line-height:1.4;color:#3a3223}
.link{display:inline-flex;align-items:center;gap:16px;margin-top:34px;align-self:flex-start;border:2.5px solid var(--forest);color:var(--forest);border-radius:999px;padding:20px 34px;font-weight:500;font-size:31px;letter-spacing:-.005em;background:rgba(30,58,45,.06)}
.link svg{width:28px;height:28px;flex:none}
.note{margin-top:34px;align-self:flex-start;border:2px dashed var(--rule);color:var(--muted);border-radius:999px;padding:18px 30px;font-size:27px}
figure{margin:0}
figure img{display:block;width:100%;border:1.5px solid rgba(43,36,24,.5);box-shadow:0 12px 26px rgba(60,38,10,.38),0 2px 3px rgba(60,38,10,.4);filter:saturate(.94) sepia(.07)}
figcaption{margin-top:14px;font:500 19px/1.35 'Geist Mono',monospace;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.row{display:flex;gap:34px;align-items:flex-start}
.center{align-items:center;text-align:center}
.tt{font-weight:600;letter-spacing:.2em;text-transform:uppercase;line-height:1.28}
.small{font:500 22px/1.4 'Geist Mono',monospace;letter-spacing:.16em;text-transform:uppercase;color:var(--muted)}
.contact{margin-top:50px;display:flex;flex-direction:column;gap:18px;align-items:flex-start}
.contact a{display:inline-flex;font-size:32px;font-weight:500;color:var(--ink);border-bottom:2.5px solid var(--forest);padding-bottom:4px}
.contents{margin-top:70px;width:100%;text-align:left}
.contents div{display:flex;gap:26px;padding:14px 0;border-top:1.5px solid var(--rule);font-size:29px}
.contents div span:first-child{font:500 20px/2.2 'Geist Mono',monospace;color:var(--muted);letter-spacing:.14em;width:44px}
.vframe{position:relative;width:560px;height:996px;margin:0 auto;border-radius:16px;overflow:hidden;box-shadow:0 16px 34px rgba(60,38,10,.5),0 0 0 2px rgba(30,20,8,.8);background:#111}
.vframe img{width:100%;height:100%;object-fit:cover;border:0;box-shadow:none;filter:none}
`;

const ARROW = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7M8 7h9v9"/></svg>';
const ARROW_R = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12h16M14 6l6 6-6 6"/></svg>';

const page = (side, body) => `<!doctype html><html><head><meta charset="utf-8"><style>${CSS}</style></head><body>
<div class="pg ${side}"><div class="st"></div><div class="tx"></div><div class="fb"></div><div class="fx"></div><div class="gt"></div><div class="edge"></div>
<div class="body">${body}</div></div></body></html>`;

const link = (href, label, text, internal) =>
  `<a class="link" data-href="${href}" data-label="${label}">${text}${internal ? ARROW_R : ARROW}</a>`;
const bullets = items => `<ul class="bul">${items.map(i => `<li>${i}</li>`).join('')}</ul>`;
const projL = p => page('L', `
  <div class="kicker">${p.kicker}</div>
  <div class="title"${p.tsize ? ` style="font-size:${p.tsize}px"` : ''}>${p.title}</div>
  <div class="rule"></div>
  <div class="lede">${p.lede}</div>
  ${bullets(p.bullets)}
  <div class="grow"></div>
  <div class="stack"><div class="k">Stack</div><div class="v">${p.stack}</div></div>
  ${p.href ? link(p.href, p.label, p.linkText) : `<div class="note">${p.note}</div>`}`);
const fig = (img, cap, style = '') => `<figure style="${style}"><img src="${U('shots/' + img)}"><figcaption>${cap}</figcaption></figure>`;
const plateR = p => page('R', `
  ${fig(p.a[0], p.a[1], 'width:100%')}
  <div class="row" style="margin-top:32px">
    ${fig(p.b[0], p.b[1], `width:${p.b[2]}px`)}
    ${fig(p.c[0], p.c[1], `width:${p.c[2]}px`)}
  </div>`);
const blank = side => page(side, '');

// ------------------------------------------------------------------ the three books
const BOOKS = {};

// ---- blue: Code & Automation
const blueProj = [
  { id: 1, kicker: '01 / Web platform', title: 'Wave3 Collective',
    lede: 'A production store and custom CMS for a Philippine streetwear brand.',
    bullets: ['<b>Custom CMS.</b> The owner runs products, pricing, content and money reporting with no code.',
              '<b>Safe inventory.</b> Stock is reserved in database transactions, so two buyers never get the last unit.',
              '<b>Payment flow.</b> Reserve, upload proof, verify, approve, with auto-expiry and restock.'],
    stack: 'Node.js &middot; Express &middot; Turso (SQLite) &middot; Render',
    href: 'https://wave3collectiveph.com', label: 'wave3collectiveph.com', linkText: 'wave3collectiveph.com',
    a: ['wave3_hero.png', 'Live storefront'], b: ['admin-dashboard.jpg', 'Admin CMS: orders, stock, income', 520], c: ['wave3_phone.png', 'On a phone', 270] },
  { id: 2, kicker: '02 / Event app', title: 'Salo',
    lede: 'A disposable camera on a phone: scan a QR, shoot a few frames, the album stays sealed until the host opens it.',
    bullets: ['<b>Offline-first.</b> Shots save to the phone and upload when the signal returns.',
              '<b>Sealed until reveal.</b> Nobody sees a photo until the host opens the album.',
              '<b>No download, no account.</b> The QR code is the whole onboarding.'],
    stack: 'Next.js &middot; Supabase &middot; Cloudflare R2 &middot; PWA &middot; TypeScript',
    href: 'https://saloph.com', label: 'saloph.com', linkText: 'saloph.com',
    a: ['salo_hero.png', 'Live site'], b: ['salo_album.png', 'Sixty angles, one album', 520], c: ['salo-guest.png', 'Guest flow', 270] },
  { id: 3, kicker: '03 / Client site', title: 'Website for a dermatology clinic client',
    lede: 'A newsletter and education site, built to stay fast and locked down.',
    bullets: ['<b>One static page.</b> No framework. The HTML went from 329 KB to 33 KB.',
              '<b>Hardened hosting.</b> Strict security headers and a content security policy, no inline handlers.',
              '<b>Plain-HTML signup.</b> The form validates names and clinic fields with no scripts at all.'],
    stack: 'HTML &middot; CSS &middot; .htaccess hardening &middot; cPanel hosting',
    note: 'Client work. No link.',
    a: ['derm_hero.png', 'Public site (identity blurred)'], b: ['derm_newsletter.png', 'Newsletter signup', 520], c: ['derm_phone.png', 'On a phone', 270] },
  { id: 4, kicker: '04 / Course platform', title: 'YTAutomationbyJhon', tsize: 68,
    lede: 'A sales page and a members-only course, built and run end to end.',
    bullets: ['<b>Two languages, two currencies.</b> English or Taglish, PHP or USD, chosen by the visitor&#39;s country.',
              '<b>Approvals and access.</b> Orders are approved from a private admin page; access lasts six months.',
              '<b>Gated lessons.</b> Content is served only to an approved, signed-in buyer, with rate limits in Postgres.'],
    stack: 'Vercel &middot; Supabase &middot; Node serverless &middot; Gmail (nodemailer)',
    href: 'https://ytautomationbyjhon.vercel.app', label: 'ytautomationbyjhon.vercel.app', linkText: 'ytautomationbyjhon.vercel.app',
    a: ['ytauto_hero.png', 'Live sales page'], b: ['ytauto_results.png', 'Results, straight from YouTube', 520], c: ['ytauto_phone.png', 'On a phone', 270] },
];

BOOKS.code = { title: 'Code & Automation', spreads: [] };
// spread 0: endpaper | title
BOOKS.code.spreads.push([
  { name: 'blank-L', html: blank('L') },
  { name: 'code-title', html: page('R', `
    <div class="center" style="display:flex;flex-direction:column;align-items:center;flex:1;justify-content:center;margin-top:-30px">
      <div class="small">Jhon Buerano</div>
      <div style="height:54px;width:2px;background:var(--rule);margin:36px 0"></div>
      <div class="tt" style="font-size:78px">Code<br>&amp;<br>Automation</div>
      <div style="height:54px;width:2px;background:var(--rule);margin:40px 0 34px"></div>
      <div style="font-size:38px;font-weight:400;letter-spacing:-.01em">Systems that run.</div>
    </div>
    <div class="contents">
      <div><span>01</span><span>Wave3 Collective</span></div>
      <div><span>02</span><span>Salo</span></div>
      <div><span>03</span><span>Website for a dermatology clinic client</span></div>
      <div><span>04</span><span>YTAutomationbyJhon</span></div>
      <div><span>05</span><span>27launch</span></div>
    </div>`) },
]);
blueProj.forEach((p, i) => BOOKS.code.spreads.push([
  { name: `code-${p.id}-L`, html: projL(p) },
  { name: `code-${p.id}-R`, html: plateR(p) },
]));

// 27launch: typographic spread (no screenshots: the phone shots contain personal data)
const phoneGrid = Array.from({ length: 24 }, (_, i) => `<i style="background:${['#27302b', '#3a3223', '#1e3a2d', '#5a4d36', '#2b2418', '#6d604a'][(i * 5 + (i >> 2)) % 6]}"></i>`).join('');
BOOKS.code.spreads.push([
  { name: 'code-5-L', html: projL({
      kicker: '05 / Android app', title: '27launch',
      lede: 'An Android home screen that leans sideways with the phone.',
      bullets: ['<b>Tilt.</b> A 120 Hz rotation sensor drives an AGSL shader; the screen re-centres on how you hold it.',
                '<b>Glass home.</b> Free-placement pages, a glass dock, a widget gallery and a searchable app library.',
                '<b>Island.</b> A pill around the camera shows what is playing, notifications and battery states.'],
      stack: 'Kotlin &middot; Android Views &middot; AGSL &middot; ML Kit &middot; Play Billing',
      note: 'Built for Android 13 and up.' }) },
  { name: 'code-5-R', html: page('R', `
    <style>
      .t27{position:absolute;left:138px;top:100px;font-weight:200;font-size:560px;line-height:.82;letter-spacing:-.07em;color:rgba(43,36,24,.09)}
      .stage{position:absolute;left:138px;right:100px;top:210px;height:900px;perspective:1700px;display:flex;align-items:center;justify-content:center}
      .phone{width:380px;height:780px;border-radius:64px;background:#14110d;padding:26px 22px;transform:rotateY(-24deg) rotateX(4deg) rotateZ(1.5deg);box-shadow:34px 40px 60px rgba(50,30,8,.45),0 0 0 3px #2a241b,inset 0 0 0 2px #3b3326;position:relative}
      .scr{width:100%;height:100%;border-radius:44px;background:linear-gradient(160deg,#cdbf9c,#8e8160 55%,#3c4a3d);padding:70px 22px 22px;position:relative;overflow:hidden}
      .isl{position:absolute;top:18px;left:50%;width:120px;height:34px;margin-left:-60px;border-radius:30px;background:#050505}
      .grid{display:grid;grid-template-columns:repeat(4,1fr);gap:22px 16px}
      .grid i{display:block;aspect-ratio:1;border-radius:20px;box-shadow:inset 0 1px 0 rgba(255,255,255,.25),0 3px 6px rgba(0,0,0,.25)}
      .dock{position:absolute;left:22px;right:22px;bottom:22px;height:92px;border-radius:34px;background:rgba(255,255,255,.22);border:1.5px solid rgba(255,255,255,.35)}
      .wm{position:absolute;left:138px;right:100px;bottom:130px}
      .wm .big{font-weight:600;font-size:92px;letter-spacing:-.03em;line-height:1}
    </style>
    <div class="t27">27</div>
    <div class="stage"><div class="phone"><div class="scr"><div class="isl"></div><div class="grid">${phoneGrid}</div><div class="dock"></div></div></div></div>
    <div class="wm"><div class="big">27launch</div><figcaption style="margin-top:18px">Home screen, redrawn for this page</figcaption></div>`) },
]);
BOOKS.code.spreads.push([
  { name: 'blank-L', html: blank('L') },
  { name: 'code-end', html: page('R', `
    <div class="kicker">The rest</div>
    <div class="title" style="font-size:70px">Full builds and case studies</div>
    <div class="rule"></div>
    <div class="lede">Every project in depth: what it does, how it is built, and what happened after launch.</div>
    ${link('/build', 'Full builds and case studies', 'Open /build', true)}
    <div class="grow"></div>
    <div class="small" style="margin-bottom:12px">Contact</div>
    <div class="contact" style="margin-top:14px">
      <a data-href="mailto:bueranojhon@gmail.com" data-label="Email">bueranojhon@gmail.com</a>
      <a data-href="https://calendly.com/bueranojhon" data-label="Book a call">Book a call</a>
      <a data-href="https://www.linkedin.com/in/jhon-mycho-buerano" data-label="LinkedIn">LinkedIn</a>
      <a data-href="https://github.com/jhon-hub-work" data-label="GitHub">GitHub</a>
    </div>`) },
]);

// ---- green: Moving Pictures
const PROC = {
  hook: '<b>Hook.</b> The first second earns the next ten.',
  cut: '<b>Cut.</b> Dead air out, pace tuned to the speaker, b-roll every three to four seconds.',
  captions: '<b>Captions.</b> Key words placed where the eye already is, never covering the face.',
  motion: '<b>Motion.</b> Diagrams and lines that draw what is being explained.',
  colour: '<b>Colour and sound.</b> A flattering grade, clean audio, effects that hit on the cut.',
};
const reels = [
  { n: 2, title: 'Wart and HPV explainer', cap: 'Animated data cards timed to the speech.', b: [PROC.cut, PROC.motion, PROC.captions] },
  { n: 3, title: 'Exercise and sleep', cap: 'Word-synced captions with pop-in illustrated cards.', b: [PROC.captions, PROC.motion, PROC.colour] },
  { n: 6, title: 'Compression stockings', cap: 'Veins and gravity drawn as animated line graphics.', b: [PROC.motion, PROC.captions, PROC.cut] },
];
const videoR = (poster, cap, src) => page('R', `
  <div style="margin-top:6px"><div class="vframe" data-video="${src}"><img src="${U('shots/' + poster)}"></div>
  <figcaption style="text-align:center;margin-top:20px">${cap}</figcaption></div>`);
BOOKS.moving = { title: 'Moving Pictures', spreads: [] };
BOOKS.moving.spreads.push([
  { name: 'blank-L', html: blank('L') },
  { name: 'moving-title', html: page('R', `
    <div class="center" style="display:flex;flex-direction:column;align-items:center;flex:1;justify-content:center;margin-top:-30px">
      <div class="small">Jhon Buerano</div>
      <div style="height:54px;width:2px;background:var(--rule);margin:36px 0"></div>
      <div class="tt" style="font-size:78px">Moving<br>Pictures</div>
      <div style="height:54px;width:2px;background:var(--rule);margin:40px 0 34px"></div>
      <div style="font-size:38px;font-weight:400;letter-spacing:-.01em">Films that land.</div>
      <div class="small" style="margin-top:80px">Short-form video editing</div>
    </div>`) },
]);
BOOKS.moving.spreads.push([
  { name: 'moving-reel-L', html: page('L', `
    <div class="kicker">Showreel</div>
    <div class="title">Thirty seconds of the work</div>
    <div class="rule"></div>
    <div class="lede">Short-form reels for a dermatology clinic client: hook, pacing, captions, motion graphics, colour and sound. One finished film a day, published by a pipeline I built myself.</div>
    <div class="grow"></div>
    <div class="note" style="margin-bottom:6px">Tap the video for sound.</div>`) },
  { name: 'moving-reel-R', html: videoR('showreel.jpg', 'Showreel, 0:35', 'assets/video/showreel.mp4'), video: { src: 'assets/video/showreel.mp4', poster: 'assets/video/showreel.jpg' } },
]);
reels.forEach((r, i) => BOOKS.moving.spreads.push([
  { name: `moving-${r.n}-L`, html: page('L', `
    <div class="kicker">Reel 0${i + 1}</div>
    <div class="title" style="font-size:76px">${r.title}</div>
    <div class="rule"></div>
    <div class="lede">${r.cap}</div>
    ${bullets(r.b)}
    <div class="grow"></div>
    <div class="note">Tap the video for sound.</div>`) },
  { name: `moving-${r.n}-R`, html: videoR(`reel-${r.n}.jpg`, r.title, `assets/video/reel-${r.n}.mp4`), video: { src: `assets/video/reel-${r.n}.mp4`, poster: `assets/video/reel-${r.n}.jpg` } },
]));
BOOKS.moving.spreads.push([
  { name: 'blank-L', html: blank('L') },
  { name: 'moving-end', html: page('R', `
    <div class="kicker">The rest</div>
    <div class="title" style="font-size:70px">All the reels, and how they are made</div>
    <div class="rule"></div>
    <div class="lede">The full set of reels, the process from hook to sound, and what I edit for clients.</div>
    ${link('/edit', 'Video editing', 'Open /edit', true)}
    <div class="grow"></div>
    <div class="small" style="margin-bottom:12px">Contact</div>
    <div class="contact" style="margin-top:14px">
      <a data-href="mailto:bueranojhon@gmail.com" data-label="Email">bueranojhon@gmail.com</a>
      <a data-href="https://calendly.com/bueranojhon" data-label="Book a call">Book a call</a>
    </div>`) },
]);

// ---- red: Untold Chapters
BOOKS.untold = { title: 'Untold Chapters', spreads: [[
  { name: 'blank-L', html: blank('L') },
  { name: 'untold-R', html: page('R', `<div style="flex:1;display:flex;align-items:center;justify-content:center;margin-top:-20px"><div style="font-size:78px;font-weight:500;letter-spacing:-.025em;text-align:center;line-height:1.08">Being<br>rewritten.</div></div>`) },
]] };

// ------------------------------------------------------------------ render
(async () => {
  fs.mkdirSync(ROOT + 'html', { recursive: true });
  fs.mkdirSync(ROOT + 'out', { recursive: true });
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const ctx = await browser.newContext({ viewport: { width: PW, height: PH }, deviceScaleFactor: 1 });
  const pg = await ctx.newPage();
  const done = new Map();            // name -> {links, video}
  const manifest = { size: [PW, PH], books: {} };
  for (const [bid, book] of Object.entries(BOOKS)) {
    manifest.books[bid] = { title: book.title, spreads: [] };
    for (const spread of book.spreads) {
      const entry = [];
      for (const p of spread) {
        if (!done.has(p.name)) {
          const file = ROOT + 'html/' + p.name + '.html';
          fs.writeFileSync(file, p.html);
          await pg.goto('file:///' + file);
          await pg.evaluate(() => document.fonts.ready);
          await pg.waitForTimeout(250);
          const meta = await pg.evaluate(() => {
            const out = { links: [], video: null };
            document.querySelectorAll('[data-href]').forEach(el => {
              const r = el.getBoundingClientRect();
              out.links.push({ x: r.x / 1024, y: r.y / 1484, w: r.width / 1024, h: r.height / 1484, href: el.dataset.href, label: el.dataset.label || '' });
            });
            const v = document.querySelector('[data-video]');
            if (v) { const r = v.getBoundingClientRect(); out.video = { x: r.x / 1024, y: r.y / 1484, w: r.width / 1024, h: r.height / 1484 }; }
            return out;
          });
          await pg.screenshot({ path: ROOT + 'out/' + p.name + '.png', clip: { x: 0, y: 0, width: PW, height: PH } });
          done.set(p.name, meta);
          console.log('page', p.name, meta.links.length, 'links', meta.video ? 'video' : '');
        }
        const meta = done.get(p.name);
        const e = { img: p.name + '.webp', links: meta.links };
        if (meta.video && p.video) e.video = { ...meta.video, src: p.video.src, poster: p.video.poster };
        entry.push(e);
      }
      manifest.books[bid].spreads.push(entry);
    }
  }
  fs.writeFileSync(ROOT + 'out/manifest.json', JSON.stringify(manifest));
  await browser.close();
  console.log('manifest written');
})();
