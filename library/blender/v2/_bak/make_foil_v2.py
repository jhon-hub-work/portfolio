"""V2 spine artwork. Run with system python (Pillow):  python -I make_foil_v2.py
Hero spines (v2/foil/<book>.png, R = gold foil, G = dark recessed label):
  two-line TITLE running along the spine (reads top to bottom), cap height as large as the spine and length allow,
  gold band rules + end rules. Same approach as ../make_foil.py, but readable at the V2 camera angle.
Filler masks (v2/foil/fill_<A..E>.png): thin gold band rules + a small label with fake title dashes.
"""
import os, sys, math
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
from b_spec import spine_geom, PX_PER_M
from v2_cfg import HERO, FOIL_DIR

FONT = os.path.join(HERE, '..', '..', 'assets_src', 'font-cinzel', 'Cinzel.ttf')
SS = 2

from v2_cfg import FILL_VARIANTS


def font(fs):
    f = ImageFont.truetype(FONT, max(4, int(fs)))
    try:
        f.set_variation_by_axes([640])
    except Exception:
        pass
    return f


def text_img(txt, fs=200, track=0.14):
    f = font(fs)
    w = int(sum(f.getlength(c) for c in txt) + track * fs * (len(txt) - 1)) + 8
    bb = f.getbbox('H')
    t = Image.new('L', (w, int(bb[3] + fs * 0.4)), 0)
    td = ImageDraw.Draw(t)
    x = 4
    for c in txt:
        td.text((x, 0), c, font=f, fill=255)
        x += f.getlength(c) + track * fs
    t = t.crop((0, bb[1], w, bb[3] + 2))
    bbox = t.getbbox()
    return t.crop((bbox[0], 0, bbox[2], t.height))


def split_title(title):
    """Two lines, balanced by length (words kept whole). 'CODE & AUTOMATION' -> CODE & / AUTOMATION."""
    w = title.split()
    best = None
    for i in range(1, len(w)):
        a, b = ' '.join(w[:i]), ' '.join(w[i:])
        sc = abs(len(a) - len(b))
        if best is None or sc < best[0]:
            best = (sc, a, b)
    return best[1], best[2]


def rules(d, W, H, mm, bands, th_main=0.5):
    Y = lambda zf: H - zf * H
    for bz in bands:
        for off, th in ((-5.6, 0.3), (-4.4, 0.5), (4.4, 0.5), (5.6, 0.3)):
            y = Y(bz) - off * mm
            d.rectangle([2.0 * mm, y - th * mm / 2, W - 2.0 * mm, y + th * mm / 2], fill=255)
    for zf in (0.014, 0.025, 0.975, 0.986):
        th = 0.5 if zf in (0.014, 0.986) else 0.3
        y = Y(zf)
        d.rectangle([2.0 * mm, y - th * mm / 2, W - 2.0 * mm, y + th * mm / 2], fill=255)


def make_hero(name, sp):
    g = spine_geom(sp['t'])
    pxm = PX_PER_M * SS
    W, H = round(g['S'] * pxm), round(sp['h'] * pxm)
    mm = pxm / 1000.0
    R = Image.new('L', (W, H), 0); G = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(R); dg = ImageDraw.Draw(G)
    rules(d, W, H, mm, sp['bands'])
    Y = lambda zf: H - zf * H
    # title panel between the inner band pairs
    z_lo, z_hi = 0.185, 0.815
    top, bot = Y(z_hi), Y(z_lo)
    left, right = 3.6 * mm, W - 3.6 * mm
    dg.rectangle([left, top, right, bot], fill=255)
    for inset, th in ((0, 0.6), (1.5, 0.3)):
        d.rectangle([left + inset * mm, top + inset * mm, right - inset * mm, bot - inset * mm],
                    outline=255, width=max(1, round(th * mm)))
    a, b = split_title(sp['title'])
    ta, tb = text_img(a), text_img(b)
    inner_len = (bot - top) - 2 * 5.0 * mm
    inner_w = (right - left) - 2 * 3.4 * mm
    # one cap height for both lines (set by the longest line length and the available width)
    cap0 = ta.height
    k_len = inner_len / max(ta.width, tb.width)
    k_w = (inner_w - 0.14 * (right - left)) / (2.45 * cap0)
    k = min(k_len, k_w)
    cap = cap0 * k
    gap = 0.45 * cap
    cx, cy = (left + right) / 2 + 0.07 * (right - left), (top + bot) / 2      # nudged towards +x: the V2 camera sees the right part of the spine best
    cols = []
    for t_ in (ta, tb):
        cols.append(t_.resize((max(2, int(t_.width * k)), max(2, int(cap))), Image.LANCZOS).rotate(-90, expand=True))
    total_w = 2 * cap + gap
    xs = [cx + total_w / 2 - cap, cx - total_w / 2]       # line 1 on the right, line 2 on the left (reads top to bottom)
    for t_, x0 in zip(cols, xs):
        R.paste(255, (int(x0), int(cy - t_.height / 2)), t_)
    im = Image.merge('RGB', (R, G, Image.new('L', (W, H), 0))).resize((W // SS, H // SS), Image.LANCZOS)
    os.makedirs(FOIL_DIR, exist_ok=True)
    out = os.path.join(FOIL_DIR, name + '.png')
    im.save(out)
    print(name, im.size, 'cap mm %.1f' % (cap / mm), 'lines', a, '/', b)
    return out


def make_fill(key, var, W=160, H=1800):
    mm = H / 300.0      # nominal 300 mm tall book
    R = Image.new('L', (W, H), 0); G = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(R); dg = ImageDraw.Draw(G)
    rules(d, W, H, mm, var['bands'])
    z0, z1 = var['label']
    top, bot = H - z1 * H, H - z0 * H
    dg.rectangle([W * 0.14, top, W * 0.86, bot], fill=255)
    for inset in (0, 2):
        d.rectangle([W * 0.14 + inset, top + inset, W * 0.86 - inset, bot - inset], outline=255, width=1)
    # fake vertical title: a column of small gold strokes (varying heights, word gaps) centred in the label
    import random
    rnd = random.Random(sum(map(ord, key)))
    n_cols = var['dashes'] - 1
    for c in range(n_cols):
        cx = W * (0.5 if n_cols == 1 else 0.40 + 0.20 * c)
        y = top + 0.12 * (bot - top)
        end = bot - 0.12 * (bot - top)
        cap = W * 0.075
        while y < end:
            if rnd.random() < 0.14:
                y += cap * 1.6; continue
            ln = rnd.uniform(0.8, 1.7) * cap
            d.rectangle([cx - cap * 0.55, y, cx + cap * 0.55, y + min(ln, end - y)], fill=255)
            y += ln + cap * 0.55
    im = Image.merge('RGB', (R, G, Image.new('L', (W, H), 0)))
    out = os.path.join(FOIL_DIR, 'fill_%s.png' % key)
    im.save(out)
    return out


if __name__ == '__main__':
    for n, sp in HERO.items():
        make_hero(n, sp)
    for k, v in FILL_VARIANTS.items():
        make_fill(k, v)
    print('foils ok ->', FOIL_DIR)
