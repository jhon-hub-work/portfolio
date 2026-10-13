"""Spine artwork masks. Run with system python (needs Pillow). Output: blender/foil/<book>.png (RGB)
   R = gold foil (rules, stripes, title, foot text)   G = dark recessed title label fill.
Style follows the master reference: dark label with a double gold border and serif caps, gold vertical stripe
ruling down both sides of the spine, horizontal rules at the bands, small gold text at the foot."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from b_spec import BOOKS, spine_geom, PX_PER_M

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, '..', 'assets_src', 'font-cinzel', 'Cinzel.ttf')
SS = 2  # supersample
COND = 0.80


def font(fs):
    f = ImageFont.truetype(FONT, max(4, int(fs)))
    try:
        f.set_variation_by_axes([640])
    except Exception:
        pass
    return f


def text_img(txt, fs, track=0.10):
    f = font(fs)
    w = int(sum(f.getlength(c) for c in txt) + track * fs * (len(txt) - 1)) + 8
    bb = f.getbbox('H')
    h = int(bb[3] + fs * 0.4)
    t = Image.new('L', (w, h), 0)
    td = ImageDraw.Draw(t)
    x = 4
    for c in txt:
        td.text((x, 0), c, font=f, fill=255)
        x += f.getlength(c) + track * fs
    return t.crop((0, bb[1], w, bb[3] + 2))          # tight to cap height


def make(name, sp):
    g = spine_geom(sp['t'])
    pxm = PX_PER_M * SS
    W, H = round(g['S'] * pxm), round(sp['h'] * pxm)
    R = Image.new('L', (W, H), 0)
    G = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(R)
    dg = ImageDraw.Draw(G)
    mm = pxm / 1000.0
    cx = W / 2
    Y = lambda zf: H - zf * H

    def hline(zf, th, margin=2.0, dz=0):
        y = Y(zf) - dz * mm
        d.rectangle([margin * mm, y - th * mm / 2, W - margin * mm, y + th * mm / 2], fill=255)

    # horizontal rules (double/triple) at every band
    for bz in sp['bands']:
        for off, th in ((-6.4, 0.3), (-5.2, 0.5), (-4.0, 0.3), (4.0, 0.3), (5.2, 0.5), (6.4, 0.3)):
            hline(bz, th, dz=off)
    # vertical stripe ruling down both sides, full height (grid like the master)
    for xmm, th in ((3.0, 0.6), (4.6, 0.35)):
        for sx in (xmm * mm, W - xmm * mm):
            d.rectangle([sx - th * mm / 2, 0.015 * H, sx + th * mm / 2, 0.985 * H], fill=255)
    for z in (0.015, 0.985):
        hline(z, 0.5, 2.0); hline(z + (0.011 if z < 0.5 else -0.011), 0.3, 2.0)

    if sp.get('orient') == 'v':                       # red book: title runs along the spine
        t = text_img(sp['title_v'], 100)
        target_len = 0.62 * H
        sc = target_len / t.width
        capw = 0.34 * W                               # cap height ~ a third of the spine width
        sc_h = capw / t.height
        t = t.resize((int(t.width * sc), int(t.height * sc_h)), Image.LANCZOS)
        t = t.rotate(-90, expand=True)                # reads top to bottom
        R.paste(255, (int(cx - t.width / 2), int(Y(0.50) - t.height / 2)), t)
        for zf in (0.15, 0.85):
            hline(zf, 0.5, 5.0, 0)
    elif sp.get('title'):
        zc = sp['label_z']
        lines = sp['title']
        inner_w = W - 2 * 8.5 * mm
        ts = []
        for ln in lines:
            t = text_img(ln, 100)
            ts.append(t)
        # one scale for all lines (set by the longest), condensed horizontally
        sc = inner_w / (max(t.width for t in ts) * COND)
        sc = min(sc, 13.0 * mm / ts[0].height)
        gap = 0.62 * ts[0].height * sc
        hs = [t.height * sc for t in ts]
        total = sum(hs) + gap * (len(ts) - 1)
        cyc = Y(zc)
        pad = 6.0 * mm
        top, bot = cyc - total / 2 - pad, cyc + total / 2 + pad
        left, right = 3.4 * mm, W - 3.4 * mm
        dg.rectangle([left, top, right, bot], fill=255)                    # recessed dark label
        for inset, th in ((0, 0.6), (1.6, 0.3)):
            d.rectangle([left + inset * mm, top + inset * mm, right - inset * mm, bot - inset * mm],
                        outline=255, width=max(1, round(th * mm)))
        y = cyc - total / 2
        for t, h_ in zip(ts, hs):
            tt = t.resize((int(t.width * sc * COND), int(h_)), Image.LANCZOS)
            R.paste(255, (int(cx - tt.width / 2), int(y)), tt)
            y += h_ + gap
        # mark above the label
        my = Y(sp['mark_z'])
        d.ellipse([cx - 7.4 * mm, my - 7.4 * mm, cx + 7.4 * mm, my + 7.4 * mm], outline=255, width=max(1, round(0.5 * mm)))
        lw = max(1, round(0.9 * mm))
        P = lambda x, y_: (cx + x * mm, my + y_ * mm)
        if sp['mark'] == 'code':
            d.line([P(-1.7, -2.4), P(-4.9, 0), P(-1.7, 2.4)], fill=255, width=lw, joint='curve')
            d.line([P(1.7, -2.4), P(4.9, 0), P(1.7, 2.4)], fill=255, width=lw, joint='curve')
            d.line([P(-0.8, 3.1), P(0.8, -3.1)], fill=255, width=lw)
        elif sp['mark'] == 'play':
            d.polygon([P(-2.4, -3.5), P(-2.4, 3.5), P(3.8, 0)], outline=255, width=lw)
            d.polygon([P(-1.2, -1.8), P(-1.2, 1.8), P(1.8, 0)], fill=255)
    # small gold foot text
    if sp.get('foot'):
        t = text_img(sp['foot'], 100, 0.18)
        sc = min((W - 14 * mm) / t.width, 2.6 * mm / t.height * 1.0)
        tt = t.resize((max(2, int(t.width * sc)), max(2, int(t.height * sc * 1.6))), Image.LANCZOS)
        R.paste(255, (int(cx - tt.width / 2), int(Y(0.068))), tt)
    im = Image.merge('RGB', (R, G, Image.new('L', (W, H), 0))).resize((W // SS, H // SS), Image.LANCZOS)
    os.makedirs(os.path.join(HERE, 'foil'), exist_ok=True)
    out = os.path.join(HERE, 'foil', name + '.png')
    im.save(out)
    return out, im.size


if __name__ == '__main__':
    for n, sp in BOOKS.items():
        print(make(n, sp))
