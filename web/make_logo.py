"""Builds FALA!'s logo SVGs from the Fredoka font outlines.

Playbook rules: UI-05

    python web/make_logo.py web/fredoka.ttf web      (needs: pip install fonttools)

Writes logo.svg (the oval badge: FALA! over the Dom Luís bridge, a rabelo boat, the azulejo
flower as the dot of the "!"), logotype.svg (for the navy header), submark.svg (favicon) and
pattern.svg (the background). Letters are real outlines, so they look right without the font.
"""
import sys
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen

FONT, OUT = sys.argv[1], sys.argv[2]
NAVY, ORANGE, CHAMP, COFFEE = "#1D5E84", "#FA6400", "#FFEBD0", "#27180C"
f = instantiateVariableFont(TTFont(FONT), {"wght": 700, "wdth": 100})
gs, cmap, upm = f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm

def glyph(ch):
    name = cmap[ord(ch)]
    pen = SVGPathPen(gs); gs[name].draw(pen)
    b = BoundsPen(gs); gs[name].draw(b)
    return pen.getCommands(), gs[name].width, b.bounds

def word(text, size, colors, x0=0, y0=0, rot=(0,), track=-20, dot_flower=None):
    """Letters as paths, flipped to SVG coords, each with its own colour and tilt."""
    s, x, out = size / upm, x0, []
    for i, ch in enumerate(text):
        d, adv, bounds = glyph(ch)
        cx = x + adv * s / 2
        r = rot[i % len(rot)]
        col = colors[i % len(colors)]
        out.append(f'<g transform="rotate({r} {cx:.1f} {y0 - size*0.35:.1f})"><path d="{d}" fill="{col}" '
                   f'transform="translate({x:.1f} {y0}) scale({s:.4f} {-s:.4f})"/></g>')
        x += adv * s + track * s
    return "\n".join(out), x

FLOWER = ('<g transform="translate({x} {y}) scale({k})"><path fill="{c}" d="M0-22c5 7 5 13 0 22-5-9-5-15 0-22zM0 22c-5-7-5-13 0-22 5 9 5 15 0 22zM-22 0c7-5 13-5 22 0-9 5-15 5-22 0zM22 0c-7 5-13 5-22 0 9-5 15-5 22 0z"/>'
          '<circle r="4.5" fill="{dot}"/></g>')
BOAT = ('<g transform="translate({x} {y}) scale({k})" fill="{c}"><path d="M-30 6 Q0 24 30 6 L26 2 H-26 Z"/>'
        '<rect x="-2" y="-34" width="4" height="36" rx="2"/><path d="M-20 -30 Q0 -34 20 -30 L18 -4 Q0 -8 -18 -4 Z" fill="{sail}"/></g>')
DROP = '<path transform="translate({x} {y}) rotate({r}) scale({k})" fill="{c}" d="M0-14C6-6 9 0 9 5a9 9 0 0 1-18 0c0-5 3-11 9-19z"/>'

def bridge(cx, cy, w, h, col):
    """Dom Luís I bridge: the big arch, the deck on top, the hangers between (like the globe lines of the kit)."""
    l, r = cx - w/2, cx + w/2
    lines = [f'<path d="M{l} {cy+h/2} Q{cx} {cy-h*0.95} {r} {cy+h/2}" fill="none" stroke="{col}" stroke-width="7" stroke-linecap="round"/>',
             f'<path d="M{l-10} {cy-h*0.18} H{r+10}" stroke="{col}" stroke-width="6" stroke-linecap="round"/>']
    for i in range(1, 8):
        x = l + w * i / 8
        t = (x - l) / w
        yarc = (1-t)**2*(cy+h/2) + 2*(1-t)*t*(cy-h*0.95) + t**2*(cy+h/2)
        if yarc > cy - h*0.18 + 6:
            lines.append(f'<path d="M{x:.1f} {cy-h*0.18:.1f} V{yarc:.1f}" stroke="{col}" stroke-width="4" stroke-linecap="round"/>')
    return "\n".join(lines)

# ---------------------------------------------------------------- primary logo
from fontTools.pens.recordingPen import RecordingPen, DecomposingRecordingPen

def bang_parts(size, x, y0, rot):
    """The '!' stem as a path, and the centre of its dot (which the azulejo flower replaces)."""
    s = size / upm
    rec = DecomposingRecordingPen(gs); gs[cmap[ord("!")]].draw(rec)
    contours, cur = [], []
    for op, args in rec.value:
        cur.append((op, args))
        if op in ("closePath", "endPath"):
            contours.append(cur); cur = []
    def bounds(c):
        pts = [pt for _, a in c for pt in a]
        return min(p[1] for p in pts), max(p[1] for p in pts), min(p[0] for p in pts), max(p[0] for p in pts)
    contours.sort(key=lambda c: bounds(c)[0])
    dot, stem = contours[0], contours[1:]
    pen = SVGPathPen(gs)
    for c in stem:
        for op, a in c:
            getattr(pen, op)(*a)
    y_lo, y_hi, x_lo, x_hi = bounds(dot)
    cx, cy = x + (x_lo + x_hi) / 2 * s, y0 - (y_lo + y_hi) / 2 * s
    adv = gs[cmap[ord("!")]].width * s
    path = (f'<g transform="rotate({rot} {x + adv/2:.1f} {y0 - size*0.35:.1f})"><path d="{pen.getCommands()}" fill="{ORANGE}" '
            f'transform="translate({x:.1f} {y0}) scale({s:.4f} {-s:.4f})"/>'
            + FLOWER.format(x=f"{cx:.1f}", y=f"{cy:.1f}", k=round((x_hi - x_lo) * s / 17, 2), c=NAVY, dot=ORANGE) + "</g>")
    return path, adv

W, H, SIZE = 620, 400, 150
_, wtest = word("FALA", SIZE, [NAVY], x0=0, y0=0)
bang_adv = gs[cmap[ord("!")]].width * SIZE / upm
x0 = (W - (wtest + 6 + bang_adv)) / 2
BASE = 228
letters, end = word("FALA", SIZE, [NAVY, ORANGE, NAVY, ORANGE], x0=x0, y0=BASE, rot=(-6, 4, -3, 6))
bang, _ = bang_parts(SIZE, end + 8, BASE, 3)
_, sw = word("português de Portugal", 26, [COFFEE], x0=0, y0=0, track=10)
SUB, _ = word("português de Portugal", 26, [COFFEE], x0=(W - sw) / 2, y0=356, track=10)
logo = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="FALA! português de Portugal">
<defs><clipPath id="oval"><ellipse cx="{W/2}" cy="{H/2}" rx="{W/2-8}" ry="{H/2-8}"/></clipPath></defs>
<ellipse cx="{W/2}" cy="{H/2}" rx="{W/2-8}" ry="{H/2-8}" fill="{CHAMP}"/>
<g opacity=".2" clip-path="url(#oval)">{bridge(W/2, H/2+70, W*0.86, 240, NAVY)}</g>
{letters}
{bang}
{DROP.format(x=x0-22, y=120, r=-40, k=1.3, c=ORANGE)}{DROP.format(x=x0-36, y=178, r=-80, k=1.0, c=NAVY)}
{DROP.format(x=W-x0+18, y=112, r=40, k=1.2, c=NAVY)}{DROP.format(x=W-x0+34, y=168, r=80, k=1.0, c=ORANGE)}
{BOAT.format(x=W/2, y=300, k=0.95, c=NAVY, sail=ORANGE)}
{SUB}
</svg>'''
open(f"{OUT}/logo.svg", "w").write(logo)

# ---------------------------------------------------------------- logotype for the navy header
lt, e = word("FALA", 120, [CHAMP], x0=6, y0=110, rot=(-5, 4, -3, 5))
lb, e2 = word("!", 120, [ORANGE], x0=e + 4, y0=110, rot=(8,))
open(f"{OUT}/logotype.svg", "w").write(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int(e2)+14} 130" role="img" aria-label="FALA!">
{lt}
{lb}
</svg>''')

# ---------------------------------------------------------------- submark (favicon): F with the flower
sm, e = word("F", 150, [CHAMP], x0=34, y0=150, rot=(-6,))
open(f"{OUT}/submark.svg", "w").write(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 180" role="img" aria-label="FALA!">
<rect width="180" height="180" rx="40" fill="{NAVY}"/>
{sm}
{FLOWER.format(x=128, y=128, k=1.15, c=ORANGE, dot=CHAMP)}
{DROP.format(x=146, y=50, r=35, k=1.1, c=ORANGE)}
</svg>''')

# ---------------------------------------------------------------- repeating background pattern
pf, _ = word("F", 70, [NAVY], x0=14, y0=78, rot=(-10,))
pa, _ = word("A", 70, [ORANGE], x0=118, y0=180, rot=(8,))
open(f"{OUT}/pattern.svg", "w").write(f'''<svg xmlns="http://www.w3.org/2000/svg" width="220" height="220" viewBox="0 0 220 220">
<g opacity=".07">
{pf}{pa}
{FLOWER.format(x=160, y=52, k=1.0, c=NAVY, dot=ORANGE)}
{FLOWER.format(x=48, y=168, k=0.8, c=ORANGE, dot=NAVY)}
{BOAT.format(x=190, y=118, k=0.55, c=NAVY, sail=ORANGE)}
{DROP.format(x=96, y=30, r=30, k=0.9, c=ORANGE)}{DROP.format(x=200, y=200, r=-40, k=0.8, c=NAVY)}
</g></svg>''')
print("ok")
