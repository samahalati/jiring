"""Draws the sunset artwork in public/art. Run: python3 scripts/make-art.py (no dependencies).
A striped sun, palms and the Milad Tower at dusk. Plain SVG so the page never ships an image library."""
import math, pathlib

ART = pathlib.Path(__file__).resolve().parent.parent / "public" / "art"
OUT = ART / "neon"
NIGHT = "#12052b"

def frond(s):  # one drooping leaf, pointing right from the crown
    return f"M0 0C{18*s:.1f} {-15*s:.1f} {42*s:.1f} {-13*s:.1f} {66*s:.1f} {9*s:.1f}C{42*s:.1f} {-3*s:.1f} {20*s:.1f} {0*s:.1f} 0 0Z"

def palm(x, base, height, lean, s=1.0, fill=NIGHT):
    cx, cy = x + lean, base - height
    t = 3.2 * s
    trunk = f"M{x-t:.1f} {base}Q{x+lean*0.15:.1f} {base-height*0.55:.1f} {cx-1.4*s:.1f} {cy}L{cx+1.4*s:.1f} {cy}Q{x+lean*0.15+t*0.6:.1f} {base-height*0.55:.1f} {x+t:.1f} {base}Z"
    leaves = []
    for a in (-82, -52, -22, 12, 40):
        leaves.append(f'<path d="{frond(s)}" transform="rotate({a})"/>')
        if a != -82:
            leaves.append(f'<path d="{frond(s)}" transform="scale(-1 1) rotate({a})"/>')
    nuts = f'<circle cx="{-3*s:.1f}" cy="{4*s:.1f}" r="{2.6*s:.1f}"/><circle cx="{3*s:.1f}" cy="{5*s:.1f}" r="{2.6*s:.1f}"/>'
    return f'<g fill="{fill}"><path d="{trunk}"/><g transform="translate({cx:.1f} {cy:.1f})">{"".join(leaves)}{nuts}</g></g>'

def sun(cx, cy, r, uid, horizon):
    slits = "".join(f'<rect x="{cx-r-2}" y="{cy+8+i*i*1.6+i*7:.1f}" width="{2*r+4}" height="{1.2+i*0.9:.1f}" fill="#000"/>' for i in range(1, 7))
    return (f'<defs><linearGradient id="g{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe45c"/><stop offset=".5" stop-color="#ff8a2b"/><stop offset="1" stop-color="#ff2f92"/></linearGradient>'
            f'<mask id="m{uid}"><rect x="{cx-r-4}" y="{cy-r-4}" width="{2*r+8}" height="{2*r+8}" fill="#fff"/>{slits}<rect x="0" y="{horizon}" width="999" height="999" fill="#000"/></mask></defs>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#g{uid})" mask="url(#m{uid})"/>')

def star(x, y, r, o=1):  # four-point sparkle
    return f'<path d="M{x} {y-r}Q{x} {y} {x+r} {y}Q{x} {y} {x} {y+r}Q{x} {y} {x-r} {y}Q{x} {y} {x} {y-r}Z" fill="#fff" opacity="{o}"/>'

def tower(x, base, h, fill=NIGHT):  # the Milad Tower: shaft, pod, mast
    w = h * 0.045
    pod_y = base - h * 0.78
    return (f'<g fill="{fill}"><path d="M{x-w*1.6:.1f} {base}L{x-w*0.55:.1f} {pod_y+h*0.06:.1f}L{x+w*0.55:.1f} {pod_y+h*0.06:.1f}L{x+w*1.6:.1f} {base}Z"/>'
            f'<path d="M{x-w*2.2:.1f} {pod_y+h*0.01:.1f}L{x-w*3.4:.1f} {pod_y-h*0.045:.1f}L{x-w*2.6:.1f} {pod_y-h*0.085:.1f}L{x+w*2.6:.1f} {pod_y-h*0.085:.1f}L{x+w*3.4:.1f} {pod_y-h*0.045:.1f}L{x+w*2.2:.1f} {pod_y+h*0.01:.1f}Z"/>'
            f'<rect x="{x-w*0.35:.1f}" y="{base-h:.1f}" width="{w*0.7:.1f}" height="{h*0.2:.1f}"/></g>')

def sea(w, y, h):
    bars = "".join(f'<rect x="{w*0.5-60+i*6}" y="{y+4+i*5.5:.1f}" width="{120-i*12}" height="{1.6+i*0.25:.1f}" rx=".8" fill="#ff6aa8" opacity="{0.75-i*0.07:.2f}"/>' for i in range(6))
    return f'<defs><linearGradient id="s{w}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{NIGHT}"/><stop offset="1" stop-color="{NIGHT}" stop-opacity=".35"/></linearGradient></defs><rect x="0" y="{y}" width="{w}" height="{h}" fill="url(#s{w})"/>{bars}'

def svg(w, h, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" fill="none">{body}</svg>'

# A corner scene for hero panels.
corner = svg(220, 170,
    sun(140, 104, 54, "c", 140) + star(60, 26, 6, .9) + star(196, 20, 4, .7) + star(24, 84, 3, .6)
    + tower(188, 140, 108) + palm(34, 148, 84, 16, 0.9) + palm(96, 148, 50, -8, 0.58) + sea(220, 140, 30))

# A wide skyline for the login and welcome pages.
wide = svg(480, 210,
    sun(240, 114, 70, "w", 168) + star(70, 34, 7, .9) + star(410, 24, 5, .8) + star(150, 16, 3.5, .7) + star(330, 54, 3, .6) + star(30, 100, 3, .6)
    + tower(372, 168, 150) + palm(52, 176, 100, 22, 1.0) + palm(124, 176, 60, -10, 0.62) + palm(446, 176, 84, -16, 0.85)
    + sea(480, 168, 42))

# A small scene for empty states, drawn for light backgrounds.
empty = svg(160, 112,
    sun(74, 74, 36, "e", 96) + palm(122, 100, 64, -10, 0.72, fill="#4c1d95") + palm(34, 100, 36, 6, 0.48, fill="#4c1d95")
    + '<rect x="8" y="96" width="144" height="2.5" rx="1.2" fill="#4c1d95" opacity=".25"/>'
    + '<rect x="40" y="103" width="80" height="2" rx="1" fill="#ff3d97" opacity=".45"/><rect x="56" y="108" width="48" height="2" rx="1" fill="#ff3d97" opacity=".3"/>')

(OUT / "sun-corner.svg").write_text(corner)
(OUT / "horizon.svg").write_text(wide)
(OUT / "empty.svg").write_text(empty)


# ---- Alborz: snow ridges, clouds, the Milad Tower and a kite, for the sky-blue theme -------------------------------
def ridge(pts, base, w, fill, snow=None):
    d = f"M0 {base}" + "".join(f"L{x} {y}" for x, y in pts) + f"L{w} {base}Z"
    caps = ""
    if snow:
        for x, y, k in snow:
            caps += f'<path d="M{x} {y}L{x-k} {y+k*1.5:.1f}L{x-k*0.4:.1f} {y+k*1.2:.1f}L{x} {y+k*1.7:.1f}L{x+k*0.5:.1f} {y+k*1.2:.1f}L{x+k} {y+k*1.5:.1f}Z" fill="#fff"/>'
    return f'<path d="{d}" fill="{fill}"/>{caps}'

def cloud(x, y, k, o=0.95):
    return (f'<g fill="#fff" opacity="{o}"><circle cx="{x}" cy="{y}" r="{10*k}"/><circle cx="{x+13*k}" cy="{y-6*k}" r="{13*k}"/>'
            f'<circle cx="{x+30*k}" cy="{y}" r="{10*k}"/><rect x="{x-10*k}" y="{y}" width="{50*k}" height="{10*k}" rx="{5*k}"/></g>')

def kite(x, y, k):
    return (f'<g transform="translate({x} {y}) rotate(18)"><path d="M0 {-14*k}L{9*k} 0L0 {18*k}L{-9*k} 0Z" fill="#ffd54a"/><path d="M0 {-14*k}V{18*k}M{-9*k} 0H{9*k}" stroke="#0b2a5b" stroke-width="{0.8*k}"/>'
            f'<path d="M0 {18*k}Q{-8*k} {30*k} {2*k} {40*k}T{-2*k} {62*k}" stroke="#fff" stroke-width="{1.2*k}" fill="none"/></g>')

def birds(*pts):
    return "".join(f'<path d="M{x-5} {y}Q{x-2.5} {y-4} {x} {y}Q{x+2.5} {y-4} {x+5} {y}" stroke="#0b2a5b" stroke-width="1.4" fill="none" stroke-linecap="round"/>' for x, y in pts)

SK = (("#9bd8fb", "#4b9be0", "#0b2a5b"))
def alborz(w, h, tower_x, th):
    far = ridge([(0, h*.62), (w*.14, h*.38), (w*.27, h*.55), (w*.42, h*.3), (w*.56, h*.52), (w*.72, h*.34), (w*.88, h*.5), (w, h*.42)], h, w, SK[0],
                [(w*.14, h*.38, 9), (w*.42, h*.3, 11), (w*.72, h*.34, 10)])
    mid = ridge([(0, h*.74), (w*.2, h*.58), (w*.38, h*.72), (w*.6, h*.6), (w*.8, h*.74), (w, h*.64)], h, w, SK[1], [(w*.2, h*.58, 7), (w*.6, h*.6, 8)])
    near = ridge([(0, h*.86), (w*.3, h*.78), (w*.55, h*.88), (w*.85, h*.8), (w, h*.86)], h, w, SK[2])
    return far + mid + tower(tower_x, h*.84, th, fill=SK[2]) + near

sky_corner = svg(220, 170, f'<circle cx="150" cy="44" r="22" fill="#fff" opacity=".85"/>' + cloud(20, 38, 1) + cloud(120, 22, .7, .8) + alborz(220, 170, 186, 112) + kite(64, 52, .8) + birds((104, 70), (118, 62)))
sky_wide = svg(480, 210, '<circle cx="110" cy="58" r="30" fill="#fff" opacity=".85"/>' + cloud(240, 44, 1.2) + cloud(380, 74, .8, .85) + cloud(24, 96, .8, .8) + alborz(480, 210, 372, 150) + kite(300, 70, 1) + birds((190, 64), (206, 54), (222, 66)))
sky_empty = svg(160, 112, '<circle cx="112" cy="30" r="14" fill="#38bdf8" opacity=".35"/>' + cloud(14, 30, .6, 1).replace("#fff", "#bfe7fc")
                + ridge([(0, 80), (36, 48), (64, 70), (100, 40), (130, 66), (160, 56)], 112, 160, "#7cc4f5", [(36, 48, 6), (100, 40, 7)])
                + ridge([(0, 96), (50, 82), (100, 98), (160, 84)], 112, 160, "#1d6fd1"))

# ---- Kashi: lapis, turquoise and gold; an eight-point khatam star and a mehrab arch --------------------------------
GOLD, TURQ, LAPIS = "#f2b632", "#19c2b6", "#072a52"
def star8(cx, cy, r, fill="none", stroke=GOLD, sw=1.6, inner=True):
    sq = lambda rot, rr: f'<rect x="{cx-rr/1.4142:.1f}" y="{cy-rr/1.4142:.1f}" width="{rr*1.4142:.1f}" height="{rr*1.4142:.1f}" transform="rotate({rot} {cx} {cy})"/>'
    g = f'<g fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round">{sq(0, r)}{sq(45, r)}'
    if inner:
        g += f'{sq(22.5, r*.55)}{sq(67.5, r*.55)}<circle cx="{cx}" cy="{cy}" r="{r*.2:.1f}" fill="{TURQ}" stroke="none"/>'
    return g + "</g>"

def band(w, y, h=14):  # a row of tile diamonds
    n = int(w // h) + 1
    return "".join(f'<path d="M{i*h+h/2} {y}L{i*h+h} {y+h/2}L{i*h+h/2} {y+h}L{i*h} {y+h/2}Z" fill="{GOLD if i%2 else TURQ}"/>' for i in range(n))

def arch(cx, top, w, h, stroke=GOLD):
    l, r = cx - w/2, cx + w/2
    return f'<path d="M{l} {top+h}V{top+h*.45}Q{l} {top+h*.12} {cx} {top}Q{r} {top+h*.12} {r} {top+h*.45}V{top+h}" stroke="{stroke}" stroke-width="2" fill="{LAPIS}" fill-opacity=".55"/>'

kashi_corner = svg(220, 170, star8(48, 138, 92, TURQ + "22", GOLD, 1.6) + star8(48, 138, 58, "none", GOLD, 1.2, False) + star8(176, 40, 20, GOLD + "33", GOLD, 1.2, False) + band(220, 156))
kashi_wide = svg(480, 210, arch(240, 20, 150, 150) + star8(240, 96, 44, TURQ + "33", GOLD, 1.8) + arch(100, 70, 70, 100) + arch(380, 70, 70, 100)
                 + star8(100, 138, 18, "none", GOLD, 1.4, False) + star8(380, 138, 18, "none", GOLD, 1.4, False)
                 + f'<rect x="0" y="170" width="480" height="40" fill="{LAPIS}" opacity=".7"/>' + band(480, 184))
kashi_empty = svg(160, 112, star8(80, 50, 38, TURQ + "55", "#072a52", 1.8) + star8(80, 50, 22, "none", "#072a52", 1.2, False) + band(160, 96, 12).replace(GOLD, "#f2b632"))

# ---- Street: a flat Tehran taxi on a yellow-black road under a block skyline -------------------------------------
Y, K = "#ffd400", "#111"
def blocks(w, base, seed, hs=1):
    out, x, i = "", 0, 0
    while x < w:
        bw = 26 + (i*17 + seed) % 22; bh = (40 + (i*37 + seed*7) % 70) * hs
        out += f'<rect x="{x}" y="{base-bh}" width="{bw}" height="{bh}" fill="{K}"/>'
        for r in range(int(bh // 14)):
            for c in range(int(bw // 10)):
                if (r*3 + c + i) % 3: out += f'<rect x="{x+4+c*10}" y="{base-bh+6+r*14}" width="5" height="6" fill="{Y}"/>'
        x += bw + 4; i += 1
    return out

def taxi(x, y, k):
    return (f'<g transform="translate({x} {y}) scale({k})"><rect x="0" y="14" width="86" height="22" rx="7" fill="{Y}" stroke="{K}" stroke-width="3"/>'
            f'<path d="M16 14L24 0H62L72 14Z" fill="{Y}" stroke="{K}" stroke-width="3" stroke-linejoin="round"/><path d="M26 12L30 4H44V12ZM48 12V4H60L66 12Z" fill="#38bdf8" stroke="{K}" stroke-width="2"/>'
            f'<rect x="34" y="-8" width="20" height="8" rx="2" fill="{K}"/><circle cx="20" cy="38" r="8" fill="{K}"/><circle cx="66" cy="38" r="8" fill="{K}"/><circle cx="20" cy="38" r="3" fill="#fff"/><circle cx="66" cy="38" r="3" fill="#fff"/></g>')

def road(w, y, h):
    return f'<rect x="0" y="{y}" width="{w}" height="{h}" fill="{K}"/>' + "".join(f'<rect x="{i*34+6}" y="{y+h/2-2}" width="18" height="4" fill="{Y}"/>' for i in range(int(w//34)+1))

street_corner = svg(220, 170, f'<circle cx="168" cy="50" r="26" fill="{Y}" stroke="{K}" stroke-width="3"/>' + blocks(220, 140, 3) + road(220, 140, 30) + taxi(24, 112, .9))
street_wide = svg(480, 210, f'<circle cx="360" cy="56" r="34" fill="{Y}" stroke="{K}" stroke-width="3"/>' + blocks(480, 170, 5) + road(480, 170, 40) + taxi(90, 134, 1.2))
street_empty = svg(160, 112, f'<circle cx="118" cy="34" r="16" fill="{Y}" stroke="{K}" stroke-width="2.5"/>' + blocks(160, 84, 2, .42) + road(160, 84, 28) + taxi(40, 66, .62))

for name, trio in {"sky": (sky_corner, sky_wide, sky_empty), "kashi": (kashi_corner, kashi_wide, kashi_empty), "street": (street_corner, street_wide, street_empty)}.items():
    d = ART / name; d.mkdir(exist_ok=True)
    for f, body in zip(("sun-corner.svg", "horizon.svg", "empty.svg"), trio):
        (d / f).write_text(body)
print("wrote", sorted(str(p.relative_to(ART)) for p in ART.rglob("*.svg")))
