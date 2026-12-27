"""Draws every picture in ../assets.

    pip install fonttools uharfbuzz
    python design/build.py

Text is drawn as shapes, so it looks the same on every device and needs no web font.
"""
import base64
import math
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
OUT = HERE.parent / "assets"
FONT = HERE / "Archivo.ttf"

SUN, PLUM, ROSE = "#ffc533", "#2b1038", "#c92b63"
LEAF, CARTLY, RISHA, WINE, SKY = "#1a6640", "#1f57e0", "#7a2591", "#8c1c43", "#a3c9ff"

tt = TTFont(FONT)
UPM = tt["head"].unitsPerEm
CAP = tt["OS/2"].sCapHeight / UPM
ORDER = tt.getGlyphOrder()
CMAP = tt.getBestCmap()
_face = hb.Face(hb.Blob.from_file_path(str(FONT)))


def n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".") if "." in f"{v:.1f}" else f"{v:.1f}"


class Pen(BasePen):
    """Always writes full M, L and Q commands, so two widths of one letter can morph."""

    def __init__(self, glyphs, x, y, scale):
        super().__init__(glyphs)
        self.d, self.x, self.y, self.s = [], x, y, scale

    def p(self, pt):
        return f"{n(self.x + pt[0] * self.s)} {n(self.y - pt[1] * self.s)}"

    def _moveTo(self, a):
        self.d.append("M" + self.p(a))

    def _lineTo(self, a):
        self.d.append("L" + self.p(a))

    def _qCurveToOne(self, a, b):
        self.d.append(f"Q{self.p(a)} {self.p(b)}")

    def _closePath(self):
        self.d.append("Z")


def glyph_path(name, x, y, size, wdth, wght):
    glyphs = tt.getGlyphSet(location={"wdth": wdth, "wght": wght})
    pen = Pen(glyphs, x, y, size / UPM)
    glyphs[name].draw(pen)
    return "".join(pen.d), glyphs[name].width * size / UPM


def shape(text, size, wdth, wght):
    font = hb.Font(_face)
    font.set_variations({"wdth": wdth, "wght": wght})
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": False})
    k, x, run = size / UPM, 0, []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        run.append((ORDER[info.codepoint], x + pos.x_offset * k))
        x += pos.x_advance * k
    return run, x


def text(value, x, y, size, fill, wdth=100, wght=600, anchor="start"):
    run, width = shape(value, size, wdth, wght)
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    d = "".join(glyph_path(g, x + gx, y, size, wdth, wght)[0] for g, gx in run)
    return f'<path fill="{fill}" d="{d}"/>'


def lines(rows, x, y, size, fill, lead=1.3, **kw):
    return "".join(text(r, x, y + i * size * lead, size, fill, **kw) for i, r in enumerate(rows))


def img(name, x, y, w, h, extra=""):
    data = base64.b64encode((HERE / "img" / f"{name}.webp").read_bytes()).decode()
    return f'<image href="data:image/webp;base64,{data}" x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" {extra}/>'


def save(name, w, h, body, css="", label="", radius=0, bg=None, shift=0, full=None):
    if css:
        css = f"<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>"
    if radius:
        body = (
            f'<clipPath id="card"><rect width="{w}" height="{h}" rx="{radius}"/></clipPath>'
            f'<g clip-path="url(#card)"><rect width="{w}" height="{h}" fill="{bg}"/>{body}</g>'
        )
    if full:
        body, w = f'<g transform="translate({shift} 0)">{body}</g>', full
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f"<title>{label}</title>{css}{body}</svg>"
    )
    (OUT / name).write_text(svg, encoding="utf-8")
    print(f"{name:22} {len(svg) // 1024} KB")


# ---------------------------------------------------------------- hero

W, H, PAD = 1200, 640, 48
NAME, HEAVY, SIZE = "REWAA", 850, 318
# Pulls the slanted letters together: after R, E, W, A.
TUCK = [-0.012, 0.0, -0.075, -0.035]


def advance(ch, wdth):
    return tt.getGlyphSet(location={"wdth": wdth, "wght": HEAVY})[CMAP[ord(ch)]].width * SIZE / UPM


def name_state(big=None, wide=125, narrow=None):
    """Five letter shapes that always fill the same line. `big` is the letter that stretches."""
    bearing = 0.05 * SIZE
    room = W - 2 * PAD + bearing - sum(TUCK) * SIZE

    def widths(v):
        return [wide if i == big else v for i in range(5)]

    if narrow is None:
        lo, hi = 62, 125
        for _ in range(18):
            mid = (lo + hi) / 2
            if sum(advance(c, w) for c, w in zip(NAME, widths(mid))) > room:
                hi = mid
            else:
                lo = mid
        narrow = lo
    x, y, out = PAD - bearing, PAD + 14 + CAP * SIZE, []
    for i, (c, w) in enumerate(zip(NAME, widths(narrow))):
        d, adv = glyph_path(CMAP[ord(c)], x, y, SIZE, w, HEAVY)
        out.append(d)
        x += adv + (TUCK[i] * SIZE if i < 4 else 0)
    return out, narrow


def hero(name, moving):
    rest, w0 = name_state()
    letters = ""
    if moving:
        shut, _ = name_state(narrow=62)
        states = [rest] + [name_state(big=i)[0] for i in range(5)] + [rest, rest]
        times = "0;.1;.23;.36;.49;.62;.74;1"
        ease = ";".join([".5 0 .2 1"] * 7)
        for i, d in enumerate(rest):
            loop = ";".join(s[i] for s in states)
            letters += (
                f'<path d="{d}">'
                f'<animate attributeName="d" values="{shut[i]};{d}" dur="1.1s" calcMode="spline" keySplines=".2 .9 .25 1" keyTimes="0;1"/>'
                f'<animate attributeName="d" values="{loop}" begin="2.2s" dur="11s" repeatCount="indefinite" calcMode="spline" keyTimes="{times}" keySplines="{ease}"/>'
                "</path>"
            )
    else:
        letters = "".join(f'<path d="{d}"/>' for d in rest)

    pw = 520
    ph = pw * 970 / 1000
    portrait = img("rewaa", 600 - pw * 0.5, H - ph + 2, pw, ph, 'class="me"')
    left = lines(["Front-end", "developer", "in Cairo"], PAD, 500, 44, PLUM, lead=1.14, wdth=112, wght=750)
    right = "".join(
        text(r, W - PAD, 500 + i * 44 * 1.14, 44, PLUM, wdth=112, wght=750, anchor="end")
        for i, r in enumerate(["Next.js", "TypeScript", "React"])
    )
    css = "@keyframes up{from{transform:translateY(34%)}}.me{animation:up 1.2s cubic-bezier(.2,.9,.25,1)}" if moving else ""
    save(name, W, H, f'<g fill="{PLUM}">{letters}</g>{left}{right}{portrait}', css,
         "Rewaa Arafa, front-end developer in Cairo", 36, SUN)
    print("  resting width", round(w0, 1))


# ---------------------------------------------------------------- project cards

SWING = "@keyframes swing{from{transform:rotate(-4deg)}to{transform:rotate(4deg)}}.swing{animation:swing 2.6s ease-in-out infinite alternate}"


def phone(name, x, y, w, tilt=0):
    """A phone showing a screenshot. x, y is its top left corner."""
    h = w * 909 / 420
    b, r = w * 0.035, w * 0.13
    return (
        f'<g transform="rotate({tilt} {n(x + w / 2)} {n(y + h / 2)})">'
        f'<rect x="{n(x - b)}" y="{n(y - b)}" width="{n(w + 2 * b)}" height="{n(h + 2 * b)}" rx="{n(r + b)}" fill="{PLUM}"/>'
        f'<clipPath id="p-{name}"><rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(r)}"/></clipPath>'
        f'{img(name, x, y, w, h, f"""clip-path="url(#p-{name})" """)}</g>'
    )


def pill(label, x, y, fill, color):
    _, w = shape(label, 27, 100, 750)
    return f'<rect x="{x}" y="{y}" width="{n(w + 48)}" height="58" rx="29" fill="{fill}"/>' + text(label, x + 24, y + 38.500, 27, color, wght=750)


def cartly():
    w, h = 1200, 520
    rail = f'<rect x="560" y="34" width="700" height="9" rx="4.500" fill="{PLUM}"/>'
    clothes = ""
    for i, (name, x) in enumerate([("sweater-sun", 590), ("hoodie-rose", 790), ("sweater-cream", 990)]):
        clothes += f'<g class="swing" style="transform-origin:{x + 85}px 38px;animation-delay:-{i * 1.1:.1f}s">{img(name, x, 24, 170, 170 * (329 if i != 1 else 311) / 240)}</g>'
    sw = 600
    shot = (
        f'<clipPath id="shot"><rect x="560" y="186" width="{sw}" height="700" rx="18"/></clipPath>'
        f'<rect x="552" y="178" width="{sw + 16}" height="716" rx="25" fill="{PLUM}"/>'
        + img("cartly-en", 560, 186, sw, sw * 1215 / 1100, 'clip-path="url(#shot)"')
    )
    body = (
        rail + clothes + shot
        + text("Cartly", 48, 158, 132, "#fff", wdth=118, wght=850)
        + lines(["Online stores for the Saudi", "market. I work on the public", "site, the merchant dashboard", "and the storefronts, in", "English and Arabic."], 52, 222, 31, "#fff", wght=500)
        + pill("Visit cartly.sa", 52, 414, "#fff", CARTLY)
    )
    save("cartly.svg", w, h, body, SWING, "Cartly", 32, CARTLY)


def half(name, shift, title, rows, bg, art, css, link, label, ink="#fff", pill_fill="#fff", pill_ink=None):
    y = 104
    head = "".join(text(t, 40, y + i * 66, 68, ink, wdth=112, wght=850) for i, t in enumerate(title))
    y += (len(title) - 1) * 66 + 58
    body = art + head + lines(rows, 42, y, 28, ink, wght=500) + pill(link, 40, 542, pill_fill, pill_ink or bg)
    save(name, 589, 640, body, css, label, 32, bg, shift, 600)


def risha():
    fall = "@keyframes fall{0%{opacity:0;transform:translate(0,226px) rotate(-24deg)}12%{opacity:1}50%{transform:translate(40px,440px) rotate(22deg)}100%{transform:translate(-8px,690px) rotate(-18deg)}}.f{animation:fall 11s linear infinite;transform-box:fill-box;transform-origin:center}"
    feathers = "".join(
        f'<g class="f" style="animation-delay:-{d}s">{img(f, x, 0, 60, 203)}</g>'
        for f, x, d in [("feather-pink", 208, 3.4), ("feather-sun", 92, 7), ("feather-ivory", 156, 10.4)]
    )
    half("risha.svg", 0, ["Risha 360"], ["Connects creators and talent", "with companies. I built its", "front end."],
         RISHA, feathers + phone("risha-home", 318, 268, 226, 6), fall, "risha360.com", "Risha 360")


def asmaa():
    spin = "@keyframes spin{to{transform:rotate(360deg)}}.s{animation:spin 40s linear infinite;transform-box:fill-box;transform-origin:center}"
    plates = f'<g class="s">{img("tart", 158, 374, 190, 190)}</g><g class="s" style="animation-direction:reverse">{img("fig", 470, 228, 150, 150)}</g>'
    half("asmaa.svg", 11, ["Diet with", "Asmaa"], ["Recipes and a meal planner.", "I built the site and the", "dashboard behind it."],
         LEAF, phone("asmaa-recipe", 330, 330, 206, -5) + plates, spin, "Visit the site", "Diet with Asmaa")


def furista():
    bob = "@keyframes bob{from{transform:translateY(-7px) rotate(-3deg)}to{transform:translateY(7px) rotate(3deg)}}.b{animation:bob 3s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:center}"
    half("furista.svg", 0, ["Furista"], ["Handmade wedding pieces and", "gifts. I built the shop, the", "admin panel and the API."],
         WINE, phone("furista-shop", 318, 392, 226, 5) + f'<g class="b">{img("crown", 300, 246, 256, 188)}</g>', bob, "furista.shop", "Furista")


def teaching():
    bob = "@keyframes hi{from{transform:rotate(-3deg)}to{transform:rotate(5deg)}}.h{animation:hi 1.7s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:50% 100%}"
    half("teaching.svg", 11, ["I teach", "coding too"], ["Online lessons for children", "and teens. I built the site", "parents book on."],
         SKY, f'<g class="h">{img("robot", 272, 312, 312, 337)}</g>', bob, "rewaa.website", "Coding lessons for children", PLUM, PLUM, "#fff")


# ---------------------------------------------------------------- stickers

def sticker(label, x, y, size, fill, ink, tilt, i, total, still=False):
    _, w = shape(label, size, 108, 800)
    w += size * 1.3
    h = size * 1.95
    cx, cy = x + w / 2, y + h / 2
    delay = f"animation-delay:{i * 0.55:.2f}s;animation-duration:{total * 0.55:.2f}s;"
    return w, (
        f'<g transform="rotate({tilt} {n(cx)} {n(cy)})"><g class="{"" if still else "k"}" style="{"" if still else delay}transform-origin:{n(cx)}px {n(cy)}px">'
        f'<rect x="{n(x)}" y="{n(y + 5)}" width="{n(w)}" height="{n(h)}" rx="{n(h / 2)}" fill="#1b0626" opacity=".22"/>'
        f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(h / 2)}" fill="{fill}" stroke="#fff" stroke-width="6"/>'
        f'{text(label, cx, cy + size * 0.35, size, ink, wdth=108, wght=800, anchor="middle")}</g></g>'
    )


def stickers():
    rows = [
        ["TypeScript", "JavaScript", "Next.js", "React"],
        ["Redux", "Tailwind CSS", "Bootstrap", "HTML"],
        ["CSS", "Node.js", "Express", "NestJS", "SQL"],
        ["Python", "MongoDB", "Git", "Postman"],
    ]
    looks = [(SUN, PLUM), (ROSE, "#fff"), (PLUM, "#fff"), (SKY, PLUM), (LEAF, "#fff"), (CARTLY, "#fff"), (RISHA, "#fff")]
    tilts = [-3, 2, -1.5, 3, -2.5, 1.5, 2.5]
    total = sum(map(len, rows))
    size, gap, i, body = 44, 22, 0, ""
    for r, row in enumerate(rows):
        width = sum(shape(t, size, 108, 800)[1] + size * 1.3 for t in row) + gap * (len(row) - 1)
        assert width < 1170, (row, width)
        x = (1200 - width) / 2
        for label in row:
            fill, ink = looks[(i * 3 + r) % len(looks)]
            w, s = sticker(label, x, 24 + r * 112, size, fill, ink, tilts[i % 7], i, total)
            body, x, i = body + s, x + w + gap, i + 1
    css = "@keyframes k{0%,9%,100%{transform:none}2.5%{transform:scale(1.12) rotate(-7deg)}5.5%{transform:scale(1.06) rotate(5deg)}}.k{animation:k 9s ease-in-out infinite}"
    save("stack.svg", 1200, 468, body, css, "Tools I use")


def links():
    for name, label, fill, ink in [("linkedin", "Message me on LinkedIn", SUN, PLUM)]:
        w, s = sticker(label, 6, 6, 40, fill, ink, 0, 0, 1, still=True)
        save(f"link-{name}.svg", math.ceil(w + 12), 96, s, "", label)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    hero("hero.svg", True)
    hero("hero-still.svg", False)
    cartly()
    risha()
    asmaa()
    furista()
    teaching()
    stickers()
    links()
