"""Draws every picture in ../assets.

    pip install fonttools uharfbuzz
    python design/build.py

Text is drawn as shapes, so it looks the same on every device and needs no web font.
Every picture comes in four versions: wide and phone, moving and still.
"""
import base64
import math
import re
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
OUT = HERE.parent / "assets"

SUN, PLUM, ROSE, SKY = "#ffc533", "#2b1038", "#c92b63", "#a3c9ff"
NIGHT = "#1d0a28"


def n(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


# ---------------------------------------------------------------- type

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


class Face:
    def __init__(self, file):
        path = HERE / "fonts" / file
        self.tt = TTFont(path)
        self.upm = self.tt["head"].unitsPerEm
        self.cap = self.tt["OS/2"].sCapHeight / self.upm
        self.order, self.cmap = self.tt.getGlyphOrder(), self.tt.getBestCmap()
        self.hb = hb.Face(hb.Blob.from_file_path(str(path)))
        self.sets = {}

    def glyphs(self, **axes):
        key = tuple(sorted(axes.items()))
        if key not in self.sets:
            self.sets[key] = self.tt.getGlyphSet(location=axes)
        return self.sets[key]

    def glyph(self, name, x, y, size, **axes):
        """Path, advance, left edge and right edge of one glyph."""
        gs, k = self.glyphs(**axes), size / self.upm
        pen, box = Pen(gs, x, y, k), BoundsPen(gs)
        gs[name].draw(pen)
        gs[name].draw(box)
        x0, _, x1, _ = box.bounds or (0, 0, 0, 0)
        return "".join(pen.d), gs[name].width * k, x + x0 * k, x + x1 * k

    def shape(self, value, size, **axes):
        font = hb.Font(self.hb)
        font.set_variations(axes)
        buf = hb.Buffer()
        buf.add_str(value)
        buf.guess_segment_properties()
        hb.shape(font, buf, {"kern": True, "liga": False})
        k, x, run = size / self.upm, 0, []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            run.append((self.order[info.codepoint], x + pos.x_offset * k, -pos.y_offset * k))
            x += pos.x_advance * k
        return run, x

    def width(self, value, size, **axes):
        return self.shape(value, size, **axes)[1]

    def text(self, value, x, y, size, fill, anchor="start", **axes):
        run, width = self.shape(value, size, **axes)
        x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
        d = "".join(self.glyph(g, x + gx, y + gy, size, **axes)[0] for g, gx, gy in run)
        return f'<path fill="{fill}" d="{d}"/>'


sans, mono, arabic = Face("Archivo.ttf"), Face("MartianMono.ttf"), Face("Alexandria.ttf")


def rows(values, x, y, size, fill, lead=1.14, **kw):
    return "".join(sans.text(v, x, y + i * size * lead, size, fill, **kw) for i, v in enumerate(values))


# ---------------------------------------------------------------- motion

def anim(attr, frames, total, begin=0, ease=".45 0 .2 1", kind=None, mode="spline"):
    """One looping animation. frames is a list of (second, value)."""
    frames = list(frames)
    if frames[0][0] > 0:
        frames.insert(0, (0, frames[0][1]))
    if frames[-1][0] < total:
        frames.append((total, frames[-1][1]))
    assert all(a[0] <= b[0] for a, b in zip(frames, frames[1:])) and frames[-1][0] <= total, (attr, frames)
    times = ";".join(f"{t / total:.5f}".rstrip("0").rstrip(".") for t, _ in frames)
    values = ";".join(str(v) for _, v in frames)
    splines = f' keySplines="{";".join([ease] * (len(frames) - 1))}"' if mode == "spline" else ""
    tag = f'animateTransform type="{kind}"' if kind else "animate"
    return (
        f'<{tag} attributeName="{attr}" values="{values}" keyTimes="{times}" calcMode="{mode}"{splines} '
        f'dur="{total}s" begin="{begin}s" repeatCount="indefinite"/>'
    )


def img(name, x, y, w, h, extra=""):
    data = base64.b64encode((HERE / "img" / f"{name}.webp").read_bytes()).decode()
    return f'<image href="data:image/webp;base64,{data}" x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" {extra}/>'


def save(name, w, h, body, bg, label, css="", radius=36):
    """Writes the moving picture, and a still one for people who turned motion off."""
    def write(file, inner, style):
        style = f"<style>{style}</style>" if style else ""
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img"><title>{label}</title>{style}'
            f'<clipPath id="card"><rect width="{w}" height="{h}" rx="{radius}"/></clipPath>'
            f'<g clip-path="url(#card)"><rect width="{w}" height="{h}" fill="{bg}"/>{inner}</g></svg>'
        )
        (OUT / file).write_text(svg, encoding="utf-8")
        print(f"{file:26} {len(svg) // 1024} KB")

    write(f"{name}.svg", body, css)
    write(f"{name}-still.svg", re.sub(r"<animate[^>]*/>", "", body), "")


# ---------------------------------------------------------------- hero

NAME, HEAVY = "REWAA", 850
# Pulls the slanted letters together: after R, E, W, A.
TUCK = [-0.012, 0.0, -0.075, -0.035]


class Word:
    """REWAA on one line of a fixed width. One letter can be stretched, the others make room."""

    def __init__(self, x, y, width, size):
        self.x, self.y, self.size = x, y, size
        self.bearing = 0.05 * size
        self.room = width + self.bearing - sum(TUCK) * size

    def state(self, big=None, narrow=None):
        def widths(v):
            return [125 if i == big else v for i in range(5)]

        if narrow is None:
            lo, hi = 62, 125
            for _ in range(16):
                mid = (lo + hi) / 2
                total = sum(sans.glyphs(wdth=w, wght=HEAVY)[c].width for c, w in zip(NAME, widths(mid)))
                lo, hi = (lo, mid) if total * self.size / sans.upm > self.room else (mid, hi)
            narrow = lo
        x, out = self.x - self.bearing, []
        for i, (c, w) in enumerate(zip(NAME, widths(narrow))):
            d, adv, x0, x1 = sans.glyph(c, x, self.y, self.size, wdth=w, wght=HEAVY)
            out.append((d, x0, x1))
            x += adv + (TUCK[i] * self.size if i < 4 else 0)
        return out


def pointer(label, size=1.0):
    """A mouse pointer with a name tag, like in a design tool. Its tip is at 0, 0."""
    w = sans.width(label, 27, wdth=104, wght=750) + 34
    return (
        f'<g transform="scale({size})">'
        f'<rect x="26" y="34" width="{n(w)}" height="46" rx="12" fill="{ROSE}"/>'
        + sans.text(label, 43, 66, 27, "#fff", wdth=104, wght=750)
        + f'<path d="M0 0L10.500 37L18.500 22.500L35 18.500Z" fill="{ROSE}" stroke="#fff" stroke-width="4" stroke-linejoin="round" paint-order="stroke"/></g>'
    )


def hero(name, w, h, pad, size, top, portrait_w, text_size, text_y, left, right, zoom):
    base = top + sans.cap * size
    word = Word(pad, base, w - 2 * pad, size)
    rest, shut = word.state(), word.state(narrow=62)
    wide = [word.state(big=i) for i in range(5)]

    # The pointer walks to a letter, then drags its edge. (second, letters, selected letter)
    walk, drag, hold = 0.55, 0.95, 0.35
    t, now = 0.5, rest
    frames = [(0, rest, 0), (t, rest, 0)]
    for i in range(5):
        if i:
            t += walk
            frames.append((t, now, i))
        now = wide[i]
        t += drag
        frames.append((t, now, i))
        t += hold
        frames.append((t, now, i))
    t += 0.7
    frames.append((t, rest, 4))
    t += 0.7
    frames.append((t, rest, 0))
    total, start = round(t + 0.6, 2), 1.5

    letters = ""
    for i in range(5):
        letters += (
            f'<path d="{rest[i][0]}">'
            f'<animate attributeName="d" values="{shut[i][0]};{rest[i][0]}" dur="1.1s" calcMode="spline" keyTimes="0;1" keySplines=".2 .9 .25 1"/>'
            + anim("d", [(s, st[i][0]) for s, st, _ in frames], total, start) + "</path>"
        )

    g = 9 * zoom
    y0, y1 = top - g, base + g
    lefts = [(s, st[i][1] - g) for s, st, i in frames]
    rights = [(s, st[i][2] + g) for s, st, i in frames]
    spans = [(s, n(st[i][2] - st[i][1] + 2 * g)) for s, st, i in frames]
    k = 17 * zoom

    def handle(track, y):
        return (
            f'<rect x="{n(track[0][1] - k / 2)}" y="{n(y - k / 2)}" width="{n(k)}" height="{n(k)}" rx="{n(3 * zoom)}" fill="#fff" stroke="{ROSE}" stroke-width="{n(4 * zoom)}">'
            + anim("x", [(s, n(v - k / 2)) for s, v in track], total, start) + "</rect>"
        )

    frame = (
        f'<rect x="{n(lefts[0][1])}" y="{n(y0)}" width="{spans[0][1]}" height="{n(y1 - y0)}" fill="none" stroke="{ROSE}" stroke-width="{n(4 * zoom)}">'
        + anim("x", [(s, n(v)) for s, v in lefts], total, start) + anim("width", spans, total, start) + "</rect>"
        + "".join(handle(tr, y) for tr in (lefts, rights) for y in (y0, y1))
    )
    cursor = (
        f'<g transform="translate({n(rights[0][1])} {n(y0)})">'
        + anim("transform", [(s, f"{n(v)} {n(y0)}") for s, v in rights], total, start, kind="translate")
        + pointer("Rewaa", zoom) + "</g>"
    )

    ph = portrait_w * 970 / 1000
    cx, cy, reach = w / 2, h - ph * 0.62, max(w, h) * 1.1
    step = math.pi / 9
    rays = "".join(
        f"M{n(cx)} {n(cy)}L{n(cx + reach * math.cos(a))} {n(cy + reach * math.sin(a))}"
        f"L{n(cx + reach * math.cos(a + step / 2))} {n(cy + reach * math.sin(a + step / 2))}Z"
        for a in (i * step for i in range(18))
    )
    sun = (
        f'<path d="{rays}" fill="#ffd05a"><animateTransform attributeName="transform" type="rotate" '
        f'from="0 {n(cx)} {n(cy)}" to="360 {n(cx)} {n(cy)}" dur="150s" repeatCount="indefinite"/></path>'
    )
    words = rows(left, pad, text_y, text_size, PLUM, wdth=112, wght=750) + rows(right, w - pad, text_y, text_size, PLUM, anchor="end", wdth=112, wght=750)
    css = "@keyframes up{from{transform:translateY(34%)}}.me{animation:up 1.2s cubic-bezier(.2,.9,.25,1)}"
    # The selection shows up once the letters have settled.
    wait = '<animate attributeName="opacity" values="0;0;1" keyTimes="0;.75;1" dur="1.5s"/>'
    portrait = img("rewaa", cx - portrait_w / 2, h - ph + 2, portrait_w, ph, 'class="me"')
    save(name, w, h, f'{sun}<g fill="{PLUM}">{letters}</g>{words}<g>{wait}{frame}</g>{portrait}<g>{wait}{cursor}</g>', SUN, "Rewaa Arafa, front-end developer in Cairo", css)


# ---------------------------------------------------------------- code that builds an interface

PINK = "#ff9dbd"
CODE = [
    [("<Card", SKY), (" lang=", SUN), ('"', PINK), ("en", PINK), ('"', PINK), (">", SKY)],
    [("  <Photo />", SKY)],
    [("  <Title>", SKY), ("Hi, I'm Rewaa", "#fff"), ("</Title>", SKY)],
    [("  <Text>", SKY), ("Websites and dashboards", "#fff"), ("</Text>", SKY)],
    [("  <Button>", SKY), ("Say hello", "#fff"), ("</Button>", SKY)],
    [("</Card>", SKY)],
]


def code(name, w, h, editor, card, size, lead, title, title_at, title_size):
    axes = dict(wdth=88, wght=480)
    cw = mono.width("m", size, **axes)
    ex, ey, ew, eh = editor
    x0, y0 = ex + 34, ey + 126
    total, key = 21.0, 0.036

    # When each thing happens, in seconds. It opens finished, so nobody meets an empty card.
    to_ar, to_en, wipe, write = 2.4, 8.2, 13.2, 14.0
    lengths = [sum(len(s) for s, _ in line) for line in CODE]
    assert max(lengths) * cw < ew - 60, ("code is wider than the editor", max(lengths) * cw, ew)
    begins, t = [], write
    for length in lengths:
        begins.append(t)
        t += length * key + 0.16
    ends = [b + length * key for b, length in zip(begins, lengths)]
    lang_end = x0 + len('<Card lang="en') * cw
    row_y = [y0 + i * lead for i in range(len(CODE))]

    caret, body = [(0, lang_end, 0)], ""
    for i, line in enumerate(CODE):
        parts, col = "", 0
        for s, color in line:
            if s == "en":
                for ch, dx, on in [("e", 0, "en"), ("n", 1, "en"), ("a", 0, "ar"), ("r", 1, "ar")]:
                    leave, enter = (0.12, 0.72) if dx else (0.3, 0.54)
                    away, back = (to_ar, to_en) if on == "en" else (to_en, to_ar)
                    seen = [(0, int(on == "en"))] + sorted([(away + leave, 0), (back + enter, 1)])
                    glyph = mono.text(ch, x0 + (col + dx) * cw, row_y[i], size, color, **axes)
                    parts += f'<g opacity="{int(on == "en")}">{glyph}{anim("opacity", seen, total, mode="discrete")}</g>'
            else:
                bare = s.lstrip(" ")
                parts += mono.text(bare, x0 + (col + len(s) - len(bare)) * cw, row_y[i], size, color, **axes)
            col += len(s)
        typed = [(begins[i] + (c + 1) * key, c + 1) for c in range(lengths[i])]
        full = n(lengths[i] * cw + 4)
        steps = [(0, full), (wipe, 0)] + [(s, n(c * cw + 2)) for s, c in typed]
        caret += [(s, x0 + c * cw, i) for s, c in typed]
        body += (
            f'<clipPath id="l{i}"><rect x="{n(x0 - 2)}" y="{n(row_y[i] - size * 1.2)}" width="{full}" height="{n(size * 1.7)}">'
            f'{anim("width", steps, total, mode="discrete")}</rect></clipPath><g clip-path="url(#l{i})">{parts}</g>'
        )
    for base in (to_ar, to_en):
        caret += [(base + s, lang_end - back * cw, 0) for s, back in [(0.12, 1), (0.3, 2), (0.54, 1), (0.72, 0)]]
    caret += [(wipe, x0, 0), (ends[-1] + 0.5, lang_end, 0)]
    spots = [(s, f"{n(px)} {n(row_y[i])}") for s, px, i in sorted(caret)]
    body += (
        f'<g transform="translate({spots[0][1]})">{anim("transform", spots, total, kind="translate", mode="discrete")}'
        f'<rect x="1" y="{n(-size * 0.98)}" width="{n(size * 0.13)}" height="{n(size * 1.26)}" fill="{SUN}">'
        '<animate attributeName="opacity" values="1;0" keyTimes="0;.5" calcMode="discrete" dur="1.1s" repeatCount="indefinite"/></rect></g>'
    )
    window = (
        f'<rect x="{ex}" y="{ey}" width="{ew}" height="{eh}" rx="28" fill="{NIGHT}"/>'
        f'<path d="M{ex} {ey + 76}V{ey + 28}a28 28 0 0 1 28-28H{ex + ew - 28}a28 28 0 0 1 28 28V{ey + 76}Z" fill="#fff" opacity=".07"/>'
        + sans.text("Profile.tsx", ex + 34, ey + 49, 27, "#fff", wdth=104, wght=650)
    )

    # The interface those lines describe.
    cx, cy, cwid, chei = card
    ar, en, turn = to_ar + 0.95, to_en + 0.95, 0.75
    m, r = 32, 56
    lx, rx = cx + m, cx + cwid - m

    def flip(dx):
        """Moves something to the other side of the card while it is in Arabic."""
        there = f"{n(dx)} 0"
        return anim("transform", [(0, "0 0"), (ar, "0 0"), (ar + turn, there), (en, there), (en + turn, "0 0")], total, kind="translate")

    def appear(i, inner):
        """Shows something when line i has been typed."""
        d = ends[i]
        return (
            f'<g>{anim("opacity", [(0, 1), (wipe, 1), (wipe + 0.3, 0), (d, 0), (d + 0.25, 1)], total)}'
            f'<g>{anim("transform", [(0, "0 0"), (wipe + 0.3, "0 0"), (wipe + 0.32, "0 34"), (d, "0 34"), (d + 0.45, "0 0")], total, ease=".2 .9 .25 1", kind="translate")}{inner}</g></g>'
        )

    def both(english, other):
        half = turn / 2
        return (
            f'<g>{anim("opacity", [(0, 1), (ar, 1), (ar + half, 0), (en + half, 0), (en + turn, 1)], total)}{english}</g>'
            f'<g opacity="0">{anim("opacity", [(0, 0), (ar + half, 0), (ar + turn, 1), (en, 1), (en + half, 0)], total)}{other}</g>'
        )

    photo = (
        f'<g>{flip(cwid - 2 * m - 2 * r)}<circle cx="{lx + r}" cy="{cy + m + r}" r="{r}" fill="{SUN}"/>'
        f'<clipPath id="face"><circle cx="{lx + r}" cy="{cy + m + r}" r="{r}"/></clipPath>'
        f'<g clip-path="url(#face)">{img("rewaa", lx + r - 116, cy + m + 7, 222, 215)}</g></g>'
    )
    ty = cy + m + 2 * r + 62
    heading = both(
        sans.text("Hi, I'm Rewaa", lx, ty, 46, PLUM, wdth=108, wght=800),
        arabic.text("أهلًا، أنا رواء", rx, ty + 4, 39, PLUM, anchor="end", wght=700),
    )
    about = both(
        sans.text("Websites and dashboards", lx, ty + 46, 28, PLUM, wdth=100, wght=500),
        arabic.text("مواقع ولوحات تحكم", rx, ty + 48, 26, PLUM, anchor="end", wght=450),
    )
    bw, by = 178, ty + 74
    button = f'<g>{flip(cwid - 2 * m - bw)}<rect x="{lx}" y="{by}" width="{bw}" height="60" rx="30" fill="{ROSE}"/>' + both(
        sans.text("Say hello", lx + bw / 2, by + 39, 27, "#fff", anchor="middle", wdth=104, wght=750),
        arabic.text("راسلني", lx + bw / 2, by + 38, 25, "#fff", anchor="middle", wght=650),
    ) + "</g>"
    paper = f'<rect x="{cx}" y="{cy}" width="{cwid}" height="{chei}" rx="28" fill="#fff"/>'
    preview = appear(0, paper) + appear(1, photo) + appear(2, heading) + appear(3, about) + appear(4, button)

    save(name, w, h, rows(title, *title_at, title_size, "#fff", lead=1.12, wdth=114, wght=800) + window + body + preview, ROSE,
         "Code being typed while the card it describes builds itself, first in English, then mirrored in Arabic")


# ---------------------------------------------------------------- keyboard

DATABASE = (
    "M12 1.500C6.500 1.500 2.500 3.200 2.500 5.500v13c0 2.300 4 4 9.500 4s9.500-1.700 9.500-4v-13c0-2.300-4-4-9.500-4zm0 2c4.600 0 7.300 1.300 7.300 2S16.600 7.500 12 7.500"
    " 4.700 6.200 4.700 5.500 7.400 3.500 12 3.500zM4.700 8.300C6.400 9.100 9 9.600 12 9.600s5.600-.5 7.300-1.300V12c0 .7-2.700 2-7.300 2s-7.300-1.300-7.300-2zm0 6.500c1.700.8 4.300 1.300 7.300 1.300"
    "s5.600-.5 7.300-1.300v3.700c0 .7-2.700 2-7.300 2s-7.300-1.300-7.300-2z"
)
TOOLS = {
    "ui": [("nextdotjs", "Next.js", 1.1), ("react", "React", 1), ("tailwindcss", "Tailwind CSS", 1.45), ("redux", "Redux", 1), ("bootstrap", "Bootstrap", 1.2)],
    "language": [("typescript", "TypeScript", 1.3), ("javascript", "JavaScript", 1.25), ("html5", "HTML", 0.9), ("css", "CSS", 0.9), ("python", "Python", 1), (None, "SQL", 0.9)],
    "server": [("nodedotjs", "Node.js", 1), ("express", "Express", 1.05), ("nestjs", "NestJS", 1), ("mongodb", "MongoDB", 1.2), ("git", "Git", 0.85), ("postman", "Postman", 1.1)],
}
# top of the key, its side, the ink on it
CAPS = {"ui": (SUN, "#c98a00", PLUM), "language": ("#fff", "#b9adc4", PLUM), "server": (ROSE, "#8a1540", "#fff")}


def icon(name):
    return DATABASE if name is None else re.search(r' d="([^"]+)"', (HERE / "icons" / f"{name}.svg").read_text("utf8")).group(1)


def keyboard(name, w, h, title_at, title_size, box, lines, key_h, gap, icon_size, label_size):
    bx, by, bw, bh = box
    pad, beat = 30, 0.34
    order = [6, 1, 12, 0, 9, 14, 3, 7, 16, 2, 11, 5, 15, 4, 8, 13, 10]
    total = round(len(order) * beat, 2)
    keys, i, y = "", 0, by + pad
    for line in lines:
        unit = (bw - 2 * pad - gap * (len(line) - 1)) / sum(u for _, (_, _, u) in line)
        x = bx + pad
        for group, (file, label, u) in line:
            kw, face_h = unit * u, key_h - 20
            top, side, ink = CAPS[group]
            assert sans.width(label, label_size, wdth=100, wght=700) < kw - 26, (label, kw)
            keys += (
                f'<rect x="{n(x)}" y="{n(y)}" width="{n(kw)}" height="{key_h}" rx="20" fill="{side}"/>'
                f'<g class="k" style="animation-delay:{order.index(i) * beat:.2f}s"><rect x="{n(x + 7)}" y="{n(y + 1)}" width="{n(kw - 14)}" height="{face_h}" rx="16" fill="{top}"/>'
                f'<path transform="translate({n(x + kw / 2 - icon_size / 2)} {n(y + face_h * 0.38 - icon_size / 2)}) scale({icon_size / 24:.3f})" fill="{ink}" d="{icon(file)}"/>'
                + sans.text(label, x + kw / 2, y + face_h - label_size * 0.72, label_size, ink, anchor="middle", wdth=100, wght=700) + "</g>"
            )
            x += kw + gap
            i += 1
        y += key_h + gap
    assert abs(y - gap + pad - (by + bh)) < 1, ("the case should be this tall", y - gap + pad - by)
    case = (
        f'<rect x="{bx}" y="{by + 18}" width="{bw}" height="{bh}" rx="40" fill="#160720"/>'
        f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="40" fill="{PLUM}"/>'
    )
    css = f"@keyframes k{{0%,7%,100%{{transform:none}}2.500%,4%{{transform:translateY(12px)}}}}.k{{animation:k {total}s cubic-bezier(.3,0,.2,1) infinite}}"
    save(name, w, h, sans.text("What I build with", *title_at, title_size, PLUM, wdth=118, wght=850) + case + keys, SKY,
         "A keyboard whose keys are the tools I use", css)


# ---------------------------------------------------------------- frame for the snake (filled in by snake.py)

def snake_frame():
    w, h, size, axes = 1200, 468, 60, dict(wdth=114, wght=800)
    digits, widths = "", []
    for d in "0123456789":
        path, advance, *_ = sans.glyph(sans.cmap[ord(d)], 0, 0, size, **axes)
        digits += f'<path id="d{d}" d="{path}"/>'
        widths.append(n(advance))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img"><title>A snake eating the squares of my contribution calendar</title>'
        "<style>@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>"
        f'<defs>{digits}<g id="unit">{sans.text("days of code", 0, 0, size, SUN, **axes)}</g></defs><rect width="{w}" height="{h}" rx="36" fill="{PLUM}"/>'
        + sans.text("My year, eaten by a snake", 48, 100, size, "#fff", **axes)
        + f'<!--count x=48 y=170 gap=18 fill={SUN} widths={",".join(widths)}--><!--snake x=48 y=208 width=1104--></svg>'
    )
    (HERE / "snake-frame.svg").write_text(svg, encoding="utf-8")


# ---------------------------------------------------------------- link

def link():
    label, size = "Message me on LinkedIn", 40
    w = sans.width(label, size, wdth=108, wght=800) + 52
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n(w + 12)} 96" width="{n(w + 12)}" height="96" role="img"><title>{label}</title>'
        f'<rect x="6" y="11" width="{n(w)}" height="78" rx="39" fill="#1b0626" opacity=".22"/>'
        f'<rect x="6" y="6" width="{n(w)}" height="78" rx="39" fill="{SUN}" stroke="#fff" stroke-width="6"/>'
        + sans.text(label, 6 + w / 2, 59, size, PLUM, anchor="middle", wdth=108, wght=800) + "</svg>"
    )
    (OUT / "link-linkedin.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    left, right = ["Front-end", "developer", "in Cairo"], ["Interfaces", "that fit", "any screen"]
    hero("hero", 1200, 680, 48, 318, 66, 560, 44, 542, left, right, 1)
    hero("hero-phone", 720, 950, 36, 186, 56, 630, 42, 250, left, right, 0.9)

    title = ["Built once.", "Works in English", "and in Arabic."]
    code("code", 1200, 640, (40, 40, 650, 560), (724, 230, 436, 370), 23.5, 74, title, (724, 88), 43)
    code("code-phone", 720, 1114, (36, 214, 648, 460), (36, 706, 648, 372), 23.5, 56, ["Built once. Works in", "English and in Arabic."], (36, 92), 52)

    ui, lang, server = ([(g, t) for t in TOOLS[g]] for g in ("ui", "language", "server"))
    keyboard("keyboard", 1200, 690, (48, 116), 76, (40, 166, 1120, 474), [ui, lang, server], 128, 15, 50, 23)
    keyboard("keyboard-phone", 720, 1140, (36, 104), 62, (24, 148, 672, 940),
             [ui[:3], ui[3:], lang[:3], lang[3:], server[:3], server[3:]], 135, 14, 54, 27)
    snake_frame()
    link()
