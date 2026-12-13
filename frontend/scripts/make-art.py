"""Draws the sunset artwork in public/art. Run: python3 scripts/make-art.py (no dependencies).
A striped sun, palms and the Milad Tower at dusk. Plain SVG so the page never ships an image library."""
import math, pathlib

OUT = pathlib.Path(__file__).resolve().parent.parent / "public" / "art"
NIGHT = "#1d0719"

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
    cx = w / 2
    rays = "".join(f'<path d="M{cx} {y}L{cx + k * w * 0.16:.1f} {y+h}" stroke="#ff6aa8" stroke-width="1" opacity=".55"/>' for k in range(-7, 8))
    rows = "".join(f'<path d="M0 {y + h * (i/5) ** 1.7:.1f}H{w}" stroke="#ff6aa8" stroke-width="1" opacity="{0.2 + i*0.1:.2f}"/>' for i in range(1, 6))
    return f'<defs><linearGradient id="s{w}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{NIGHT}"/><stop offset="1" stop-color="{NIGHT}" stop-opacity=".5"/></linearGradient></defs><rect x="0" y="{y}" width="{w}" height="{h}" fill="url(#s{w})"/>{rays}{rows}'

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
print("wrote", [p.name for p in OUT.glob("*.svg")], len(corner), len(wide))
