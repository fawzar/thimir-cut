#!/usr/bin/env python3
"""Build Thimir Cut Light, Regular and Bold from sources/.

Each weight has two source files:

    sources/ThimirCut-<Weight>.ufo          outlines and advance widths (edit in
                                            FontForge, Fontra, Glyphs, RoboFont...)
    sources/ThimirCut-<Weight>.layout.ttx   character map and OpenType layout

Redraw, move or resize any glyph and change its width, but keep glyph names and
Unicode values as they are: the Tamil shaping rules refer to glyphs by name.

For each weight this script
- adds the accented letters of the Google Fonts Latin Core set, drawing each
  accent from the font's own marks (taken from letters such as á, š, å, ç and i)
  so it matches the weight and chisel-cut style;
- adds combining accents with mark positioning for Latin and the dotted circle;
- attaches the dotted circle to the Tamil vowel signs;
- sets the names, metrics and rendering tables and writes the TTF and WOFF2.

    python scripts/build.py
"""
from pathlib import Path
import math
import unicodedata

import pathops
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import ttProgram, otTables as ot
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.basePen import BasePen
from fontTools.otlLib import builder as otl
from fontTools.ufoLib import UFOReader
from fontTools.pens.ttGlyphPen import TTGlyphPointPen
from fontTools.misc.roundTools import otRound
from types import SimpleNamespace
import copy

ROOT = Path(__file__).resolve().parents[1]
FAMILY = "Thimir Cut"
VERSION = "5.000"
REPO = "https://github.com/fawzar/thimir-cut"
COPYRIGHT = (f"Copyright 2026 The Thimir Cut Project Authors ({REPO}), "
             "Copyright 2015-2018 Google Inc. and Google LLC. All Rights Reserved.")
WEIGHTS = {"Light": 300, "Regular": 400, "Bold": 700}
ASCENT, DESCENT = 1140, -480
BUILD_DATE = 3_880_915_200  # 2026-12-18, fixed for reproducible builds
CW = dict(clockwise=True)


# ------------------------------------------------------------------ sources
def load(style):
    """Join the UFO outlines and the layout tables into one font."""
    font = TTFont(recalcTimestamp=False)
    font.importXML(ROOT / f"sources/ThimirCut-{style}.layout.ttx")
    order = font.getGlyphOrder()
    cmap = {}
    for cp, name in font.getBestCmap().items():
        cmap.setdefault(name, []).append(cp)
    glyf = newTable("glyf"); glyf.glyphOrder = order; glyf.glyphs = {}
    hmtx = newTable("hmtx"); hmtx.metrics = {}
    with UFOReader(ROOT / f"sources/ThimirCut-{style}.ufo") as reader:
        layer = reader.getGlyphSet()
        missing = set(order) - set(layer.keys())
        assert not missing, f"glyphs missing from the UFO: {sorted(missing)[:10]}"
        names = dict.fromkeys(order)
        for name in order:
            info = SimpleNamespace(unicodes=[], width=0)
            pen = TTGlyphPointPen(glyphSet=names)
            layer.readGlyph(name, info, pen)
            assert sorted(info.unicodes or []) == sorted(cmap.get(name, [])), \
                f"{name}: Unicode values changed in the UFO; keep them as they are"
            glyf.glyphs[name] = pen.glyph()
            hmtx.metrics[name] = (otRound(info.width or 0), 0)
    font["glyf"], font["hmtx"], font["loca"] = glyf, hmtx, newTable("loca")
    for name in order:
        g = glyf[name]
        g.recalcBounds(glyf)
        # A glyph made of one component with the same width takes its metrics from it.
        if g.isComposite() and len(g.components) == 1 and \
                hmtx.metrics[g.components[0].glyphName][0] == hmtx.metrics[name][0]:
            g.components[0].flags |= 0x200  # USE_MY_METRICS
        hmtx.metrics[name] = (hmtx.metrics[name][0], getattr(g, "xMin", 0) if g.numberOfContours else 0)
    return font


# ------------------------------------------------------------------ paths
def gpath(font, name):
    p = pathops.Path()
    font.getGlyphSet()[name].draw(p.getPen())
    return p


def xf(path, t):
    """Apply an affine transform (xx, xy, yx, yy, dx, dy)."""
    q = pathops.Path()
    path.draw(TransformPen(q.getPen(), t))
    return q


def move(path, dx, dy):
    return xf(path, (1, 0, 0, 1, dx, dy))


def punion(paths):
    out = pathops.Path()
    pathops.union(list(paths), out.getPen(), **CW)
    return out


def union(*paths):
    return punion(p for p in paths if p is not None)


def diff(a, b):
    return pathops.op(a, b, pathops.PathOp.DIFFERENCE, **CW)


def contours(path):
    rec = RecordingPen()
    path.draw(rec)
    out, cur = [], None
    for op, args in rec.value:
        if op == "moveTo":
            cur = pathops.Path(); pen = cur.getPen(); pen.moveTo(*args)
        elif op in ("closePath", "endPath"):
            pen.closePath(); out.append(cur)
        else:
            getattr(pen, op)(*args)
    return out


def keep(path, test):
    return punion(c for c in contours(path) if test(c.bounds) and abs(c.area) > 300)


def rect(x0, y0, x1, y1, slant=0.0, ymid=0.0):
    p = pathops.Path(); pen = p.getPen()
    s = lambda x, y: (x + (y - ymid) * slant, y)
    for i, pt in enumerate([(x0, y0), (x0, y1), (x1, y1), (x1, y0)]):
        (pen.moveTo if i == 0 else pen.lineTo)(s(*pt))
    pen.closePath()
    return p


def points(path):
    rec = RecordingPen(); path.draw(rec)
    return [pt for _, args in rec.value for pt in args]


def band(path, top=True, h=110):
    """x-range of the outline within h units of its top (or bottom)."""
    x0, y0, x1, y1 = path.bounds
    xs = [x for x, y in points(path) if (y >= y1 - h if top else y <= y0 + h)]
    return min(xs), max(xs)


def centre(path, top=True):
    a, b = band(path, top)
    return (a + b) / 2


def to_glyph(path):
    pen = TTGlyphPen(None)
    pathops.simplify(path, **CW).draw(Cu2QuPen(pen, 1.0))
    return pen.glyph()


# ------------------------------------------------------------------ glyphs
def add_glyph(font, name, cp, path, advance):
    glyf, hmtx = font["glyf"], font["hmtx"]
    g = to_glyph(path) if path is not None else TTGlyphPen(None).glyph()
    if name not in font.getGlyphOrder():
        font.setGlyphOrder(font.getGlyphOrder() + [name])
    glyf[name] = g
    g.recalcBounds(glyf)
    hmtx[name] = (round(advance), getattr(g, "xMin", 0))
    if cp is not None:
        for t in font["cmap"].tables:
            if t.isUnicode() and (cp <= 0xFFFF or t.format in (12, 13)):
                t.cmap[cp] = name


class _Flatten(BasePen):
    def __init__(self):
        super().__init__(None); self.contours, self.cur = [], []
    def _moveTo(self, p): self.cur = [p]
    def _lineTo(self, p): self.cur.append(p)
    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for i in range(1, 9):
            t = i / 8; m = 1 - t
            self.cur.append(tuple(m ** 3 * p0[k] + 3 * m * m * t * p1[k] + 3 * m * t * t * p2[k] + t ** 3 * p3[k] for k in (0, 1)))
    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for i in range(1, 9):
            t = i / 8; m = 1 - t
            self.cur.append(tuple(m * m * p0[k] + 2 * m * t * p1[k] + t * t * p2[k] for k in (0, 1)))
    def _closePath(self):
        if len(self.cur) > 2: self.contours.append(self.cur)
        self.cur = []
    _endPath = _closePath


def _rdp(pts, tol):
    keep = [False] * len(pts); keep[0] = keep[-1] = True; stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop(); (x1, y1), (x2, y2) = pts[a], pts[b]; best, idx = 0, None
        L = math.hypot(x2 - x1, y2 - y1) or 1
        for i in range(a + 1, b):
            x, y = pts[i]
            d = abs((y2 - y1) * x - (x2 - x1) * y + x2 * y1 - y2 * x1) / L
            if d > best: best, idx = d, i
        if idx is not None and best > tol:
            keep[idx] = True; stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]


def facet(path, tol=5.0):
    """Redraw a smooth outline as straight cuts, to match the chisel style."""
    fp = _Flatten(); path.draw(fp)
    out = pathops.Path(); pen = out.getPen()
    for cur in fp.contours:
        far = max(range(len(cur)), key=lambda i: (cur[i][0] - cur[0][0]) ** 2 + (cur[i][1] - cur[0][1]) ** 2)
        pts = _rdp(cur[:far + 1], tol)[:-1] + _rdp(cur[far:] + [cur[0]], tol)[:-1]
        if len(pts) > 2:
            pen.moveTo(pts[0]); [pen.lineTo(q) for q in pts[1:]]; pen.closePath()
    return pathops.simplify(out, **CW)


def stroked(draw, width):
    p = pathops.Path(); draw(p.getPen())
    p.stroke(width, pathops.LineCap.BUTT_CAP, pathops.LineJoin.ROUND_JOIN, 4)
    p.convertConicsToQuads()
    return facet(pathops.simplify(p, **CW))


class Latin:
    def __init__(self, font):
        self.f = font
        self.cmap = font.getBestCmap()
        p = lambda ch: gpath(font, self.cmap[ord(ch)])
        self.p = p
        l = p("l")
        (_, y0, _, y1) = l.bounds
        top, bot = band(l, True, 60), band(l, False, 60)
        self.slant = ((top[0] + top[1]) / 2 - (bot[0] + bot[1]) / 2) / (y1 - y0 - 60)
        self.xh = p("x").bounds[3]
        self.cap = p("H").bounds[3]
        s = self.slant
        g = lambda n: gpath(font, n)
        acute, grave = g(self.cmap[0xB4]), g(self.cmap[0x60])
        macron, cedilla = g(self.cmap[0xAF]), g(self.cmap[0xB8])
        dieresis = g(self.cmap[0xA8])
        ah = acute.bounds[3] - acute.bounds[1]
        aw = acute.bounds[2] - acute.bounds[0]
        t = (macron.bounds[3] - macron.bounds[1]) * 0.85          # accent stroke thickness
        mw = macron.bounds[2] - macron.bounds[0]
        def fit(path, w=None, h=None):
            x0, y0, x1, y1 = path.bounds
            k = min(w / (x1 - x0) if w else 9, h / (y1 - y0) if h else 9)
            return xf(path, (k, 0, 0, k, 0, 0))
        cw = aw * 0.62
        chh = max(ah * 0.5 - t * 0.65, ah * 0.2)
        def chevron_pen(pen):
            pen.moveTo((-cw, -chh)); pen.lineTo((0, chh)); pen.lineTo((cw, -chh)); pen.endPath()
        def chevron():
            q = pathops.Path(); chevron_pen(q.getPen())
            q.stroke(t * 0.95, pathops.LineCap.BUTT_CAP, pathops.LineJoin.MITER_JOIN, 1.4)
            q.convertConicsToQuads()
            return pathops.simplify(q, **CW)
        circ = xf(chevron(), (1, 0, s, 1, 0, 0))
        caron = xf(chevron(), (1, 0, s, -1, 0, 0))
        tilde = fit(p("~"), w=mw * 0.95)
        i, dotless = p("i"), p("ı")
        dot = keep(i, lambda b: b[1] > self.xh * 0.9)
        r = ah * 0.42
        def ring_pen(pen):
            k = 0.5523 * r
            pen.moveTo((0, r)); pen.curveTo((k, r), (r, k), (r, 0)); pen.curveTo((r, -k), (k, -r), (0, -r))
            pen.curveTo((-k, -r), (-r, -k), (-r, 0)); pen.curveTo((-r, k), (-k, r), (0, r)); pen.closePath()
        ring = stroked(ring_pen, t * 0.8)
        bw, bd = mw * 0.42, ah * 0.62
        def breve_pen(pen):
            pen.moveTo((-bw, bd)); pen.curveTo((-bw, -bd * 0.35), (bw, -bd * 0.35), (bw, bd)); pen.endPath()
        breve = stroked(breve_pen, t * 0.85)
        k = self.xh / 560
        def ogonek_pen(pen):
            pen.moveTo((0, 30 * k)); pen.curveTo((-80 * k, -40 * k), (-130 * k, -150 * k), (-40 * k, -205 * k))
            pen.lineTo((25 * k, -215 * k)); pen.endPath()
        ogonek = stroked(ogonek_pen, t * 0.95)
        a2 = xf(acute, (0.8, 0, 0, 1, 0, 0))
        dbl = union(move(a2, -aw * 0.33, 0), move(a2, aw * 0.33, 0))
        shear = lambda path: xf(path, (1, 0, s, 1, 0, 0))
        self.shapes = {"acute": acute, "grave": grave, "macron": macron, "dieresis": dieresis,
                       "circumflex": circ, "caron": caron, "tilde": tilde, "dot": dot,
                       "ring": shear(ring), "breve": shear(breve), "hungarumlaut": dbl}
        self.cedilla, self.ogonek = cedilla, shear(ogonek)
        # Where accents sit: the top of á / Á, measured from the top of a / A.
        self.acc_top = {"lc": p("á").bounds[3] - p("a").bounds[3], "uc": p("Á").bounds[3] - p("A").bounds[3]}
        self.acc_mid = {c: v - ah / 2 for c, v in self.acc_top.items()}
        self.ced_bottom = {"lc": p("ç").bounds[1], "uc": p("Ç").bounds[1]}

    def mark_at(self, kind, x, base_top, case):
        """Accent `kind` centred on x (at the base top), vertically on the accent line."""
        m = self.shapes[kind]
        x0, y0, x1, y1 = m.bounds
        cy = base_top + self.acc_mid[case]
        if kind == "dot" or kind == "dieresis":
            cy = base_top + self.acc_mid[case] + 0  # same line
        dy = cy - (y0 + y1) / 2
        dx = x + (cy - base_top) * self.slant - (x0 + x1) / 2
        return move(m, dx, dy)

    def compose(self, base_ch, kind):
        B = self.p(base_ch)
        if kind == "cedilla":
            return union(B, self.cedilla_at(centre(B, False), "uc" if base_ch.isupper() else "lc"))
        if kind == "ogonek":
            return union(B, self.ogonek_at(band(B, False)[1]))
        case = "uc" if base_ch.isupper() else "lc"
        return union(B, self.mark_at(kind, centre(B), B.bounds[3], case))

    def cedilla_at(self, x, case):
        c = self.cedilla
        return move(c, x - centre(c, True), self.ced_bottom[case] - c.bounds[1])

    def ogonek_at(self, x):
        return move(self.ogonek, x - 45 * self.xh / 560, 0)

    def comma_below(self, base_ch):
        p, s = self.p, self.slant
        B, c = p(base_ch), xf(p(","), (0.8, 0, 0, 0.8, 0, 0))
        cx0, cy0, cx1, cy1 = c.bounds
        dy = -70 - cy1
        dx = centre(p(base_ch), False) - centre(c, True) + dy * s * 0
        return union(B, move(c, dx, dy))

    def turned_comma_above(self, base_ch):
        p = self.p
        B = p(base_ch)
        c = xf(p(","), (-0.8, 0, 0, -0.8, 0, 0))
        cx0, cy0, cx1, cy1 = c.bounds
        dy = B.bounds[3] + 60 - cy0
        dx = centre(B) - centre(c, False)
        return union(B, move(c, dx, dy))

    def apostrophe(self, base_ch):
        p = self.p
        B = p(base_ch)
        q = xf(p("’"), (0.85, 0, 0, 0.85, 0, 0))
        qx0, qy0, qx1, qy1 = q.bounds
        bx0, by0, bx1, by1 = B.bounds
        top = max(by1, self.cap) if base_ch.isupper() else max(by1, self.xh + 230)
        dy = top - qy1
        dx = band(B, True)[1] + 45 - band(q, True)[0]
        if base_ch in "tL":
            dx = band(B, True, 400)[1] + 40 - band(q, True)[0] if base_ch == "L" else dx
        out = union(B, move(q, dx, dy))
        return out, max(self.f["hmtx"][self.cmap[ord(base_ch)]][0], out.bounds[2] + 30)

    def bar(self, base_ch, upper):
        p, s = self.p, self.slant
        B = p(base_ch)
        t = p("-").bounds
        th = (t[3] - t[1]) * 0.8
        bx0, by0, bx1, by1 = B.bounds
        if upper:
            y = self.cap * 0.76
            a, b = band(B, True, 120)
            x0, x1 = a - 70, b + 70
        else:
            y = self.xh + (by1 - self.xh) * 0.45
            a, b = band(B, True, 80)
            sc = (a + b) / 2
            x0, x1 = (sc - 150, sc + 70) if base_ch == "d" else (sc - 110, sc + 130)
        shift = (y - by1) * s
        return union(B, rect(x0 + shift, y - th / 2, x1 + shift, y + th / 2, s, y))

    def dotless_j(self):
        j = self.p("j")
        return keep(j, lambda b: b[1] < self.xh * 0.8)

    def low_quote(self, ch):
        p = self.p
        q, c = p(ch), p(",")
        dy = c.bounds[3] - q.bounds[3]
        dx = dy * self.slant
        return move(q, dx, dy)


TOP = {"Ă": ("A", "breve"), "ă": ("a", "breve"), "Ć": ("C", "acute"), "ć": ("c", "acute"),
       "Ċ": ("C", "dot"), "ċ": ("c", "dot"), "Č": ("C", "caron"), "č": ("c", "caron"),
       "Ď": ("D", "caron"), "Ė": ("E", "dot"), "ė": ("e", "dot"), "Ě": ("E", "caron"), "ě": ("e", "caron"),
       "Ğ": ("G", "breve"), "ğ": ("g", "breve"), "Ġ": ("G", "dot"), "ġ": ("g", "dot"),
       "Ĺ": ("L", "acute"), "ĺ": ("l", "acute"), "Ń": ("N", "acute"), "ń": ("n", "acute"),
       "Ň": ("N", "caron"), "ň": ("n", "caron"), "Ő": ("O", "hungarumlaut"), "ő": ("o", "hungarumlaut"),
       "Ŕ": ("R", "acute"), "ŕ": ("r", "acute"), "Ř": ("R", "caron"), "ř": ("r", "caron"),
       "Ś": ("S", "acute"), "ś": ("s", "acute"), "Ť": ("T", "caron"), "Ů": ("U", "ring"), "ů": ("u", "ring"),
       "Ű": ("U", "hungarumlaut"), "ű": ("u", "hungarumlaut"), "Ŵ": ("W", "circumflex"),
       "ŵ": ("w", "circumflex"), "Ŷ": ("Y", "circumflex"), "ŷ": ("y", "circumflex"),
       "Ź": ("Z", "acute"), "ź": ("z", "acute"), "Ż": ("Z", "dot"), "ż": ("z", "dot"),
       "Ẁ": ("W", "grave"), "ẁ": ("w", "grave"), "Ẃ": ("W", "acute"), "ẃ": ("w", "acute"),
       "Ẅ": ("W", "dieresis"), "ẅ": ("w", "dieresis"), "Ỳ": ("Y", "grave"), "ỳ": ("y", "grave")}
BELOW = {"Ą": ("A", "ogonek"), "ą": ("a", "ogonek"), "Ę": ("E", "ogonek"), "ę": ("e", "ogonek"),
         "Į": ("I", "ogonek"), "į": ("i", "ogonek"), "Ų": ("U", "ogonek"), "ų": ("u", "ogonek"),
         "Ş": ("S", "cedilla"), "ş": ("s", "cedilla")}
COMMA = {"Ģ": "G", "Ķ": "K", "ķ": "k", "Ļ": "L", "ļ": "l", "Ņ": "N", "ņ": "n", "Ŗ": "R", "ŗ": "r",
         "Ș": "S", "ș": "s", "Ț": "T", "ț": "t"}
SPACING = {0x02C6: "circumflex", 0x02C7: "caron", 0x02D8: "breve", 0x02D9: "dot", 0x02DA: "ring",
           0x02DB: "ogonek", 0x02DC: "tilde", 0x02DD: "hungarumlaut"}
COMBINING = {0x0300: "grave", 0x0301: "acute", 0x0302: "circumflex", 0x0303: "tilde", 0x0304: "macron",
             0x0306: "breve", 0x0307: "dot", 0x0308: "dieresis", 0x030A: "ring", 0x030B: "hungarumlaut",
             0x030C: "caron", 0x0326: "commaaccent", 0x0327: "cedilla", 0x0328: "ogonek"}


def gname(ch):
    return f"uni{ord(ch):04X}"


def add_latin(font):
    L = Latin(font)
    hmtx, cmap = font["hmtx"], L.cmap
    adv = lambda ch: hmtx[cmap[ord(ch)]][0]
    new = {}
    for ch, (base, kind) in TOP.items():
        new[ch] = (L.compose(base, kind), adv(base))
    for ch, (base, kind) in BELOW.items():
        new[ch] = (L.compose(base, kind), adv(base))
    for ch, base in COMMA.items():
        new[ch] = (L.comma_below(base), adv(base))
    new["ģ"] = (L.turned_comma_above("g"), adv("g"))
    for ch, base in {"ď": "d", "ľ": "l", "ť": "t", "Ľ": "L"}.items():
        new[ch] = L.apostrophe(base)
    new["Ť"] = (L.compose("T", "caron"), adv("T"))
    new["Đ"] = (L.p("Ð"), adv("Ð"))
    new["đ"] = (L.bar("d", False), adv("d"))
    new["ħ"] = (L.bar("h", False), adv("h"))
    new["Ħ"] = (L.bar("H", True), adv("H"))
    new["ȷ"] = (L.dotless_j(), adv("j"))
    new["‚"] = (L.low_quote("’"), adv("’"))
    new["„"] = (L.low_quote("”"), adv("”"))
    for ch, (path, a) in new.items():
        if ord(ch) not in cmap:
            add_glyph(font, gname(ch), ord(ch), path, a)
    # Spacing accents.
    atop = L.p("a").bounds[3]
    for cp, kind in SPACING.items():
        if cp in cmap:
            continue
        m = L.ogonek_at(0) if kind == "ogonek" else L.mark_at(kind, 0, atop, "lc")
        x0, y0, x1, y1 = m.bounds
        add_glyph(font, gname(chr(cp)), cp, move(m, 60 - x0, 0), x1 - x0 + 120)
    add_combining(font, L)
    return len(new)


CLASSES = {"top": 0, "bottom": 1, "ogonek": 2}


def add_combining(font, L):
    """Zero-width combining accents positioned with a mark-to-base lookup."""
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    w = hmtx[cmap[ord("o")]][0]
    marks, comb = {}, []
    atop = L.p("a").bounds[3]
    for cp, kind in COMBINING.items():
        if kind == "commaaccent":
            c = xf(L.p(","), (0.8, 0, 0, 0.8, 0, 0))
            mark, cls = move(c, -centre(c, True), -70 - c.bounds[3]), "bottom"
            ax, ay = 0, 0
        elif kind == "cedilla":
            mark, cls, ax, ay = L.cedilla_at(0, "lc"), "bottom", 0, 0
        elif kind == "ogonek":
            mark, cls, ax, ay = L.ogonek_at(0), "ogonek", 0, 0
        else:
            mark, cls, ax, ay = L.mark_at(kind, 0, atop, "lc"), "top", 0, atop
        # Draw the accent over the preceding letter's position, then zero the width.
        dx = -w / 2 - ax
        name = gname(chr(cp))
        add_glyph(font, name, cp, move(mark, dx, 0), 0)
        marks[name] = (CLASSES[cls], otl.buildAnchor(round(ax + dx), round(ay)))
        comb.append(name)
    bases = {}
    cmap = font.getBestCmap()
    letters = [c for c in cmap if c < 0x250 and unicodedata.category(chr(c)).startswith("L")] + [0x25CC]
    for c in letters:
        g = cmap[c]
        P = gpath(font, g)
        if P.bounds[2] - P.bounds[0] <= 0:
            continue
        bases[g] = {0: otl.buildAnchor(round(centre(P)), round(P.bounds[3])),
                    1: otl.buildAnchor(round(centre(P, False)), 0),
                    2: otl.buildAnchor(round(band(P, False)[1]), 0)}
    gmap = font.getReverseGlyphMap()
    subtables = [otl.buildMarkBasePosSubtable(marks, bases, gmap)]
    gpos = font["GPOS"].table
    lookup = otl.buildLookup(subtables)
    gpos.LookupList.Lookup.append(lookup)
    gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
    li = len(gpos.LookupList.Lookup) - 1
    add_feature(gpos, "mark", [li])
    gdef = font["GDEF"].table
    for n in comb:
        gdef.GlyphClassDef.classDefs[n] = 3
    for n in bases:
        gdef.GlyphClassDef.classDefs.setdefault(n, 1)


def add_feature(table, tag, lookups):
    fl = table.FeatureList
    rec = ot.FeatureRecord(); rec.FeatureTag = tag
    rec.Feature = ot.Feature(); rec.Feature.LookupListIndex = lookups; rec.Feature.LookupCount = len(lookups)
    old = fl.FeatureRecord
    order = sorted(range(len(old) + 1), key=lambda i: (old + [rec])[i].FeatureTag)
    remap = {o: n for n, o in enumerate(order)}
    fl.FeatureRecord = [(old + [rec])[i] for i in order]
    fl.FeatureCount = len(fl.FeatureRecord)
    new_index = remap[len(old)]
    kern = [remap[i] for i, r in enumerate(old) if r.FeatureTag == "kern"]
    for sr in table.ScriptList.ScriptRecord:
        for ls in [sr.Script.DefaultLangSys] + [r.LangSys for r in sr.Script.LangSysRecord]:
            if ls is None:
                continue
            ls.FeatureIndex = sorted(remap[i] for i in ls.FeatureIndex) + [new_index]
            ls.FeatureCount = len(ls.FeatureIndex)
    # Latin text runs under DFLT/latn: give them kerning and mark positioning.
    have = {sr.ScriptTag for sr in table.ScriptList.ScriptRecord}
    for tag2 in ("DFLT", "latn"):
        if tag2 in have:
            continue
        sr = ot.ScriptRecord(); sr.ScriptTag = tag2; sr.Script = ot.Script()
        ls = ot.LangSys(); ls.LookupOrder = None; ls.ReqFeatureIndex = 0xFFFF
        ls.FeatureIndex = sorted(kern + [new_index]); ls.FeatureCount = len(ls.FeatureIndex)
        sr.Script.DefaultLangSys = ls; sr.Script.LangSysRecord = []; sr.Script.LangSysCount = 0
        table.ScriptList.ScriptRecord.append(sr)
    table.ScriptList.ScriptRecord.sort(key=lambda r: r.ScriptTag)
    table.ScriptList.ScriptCount = len(table.ScriptList.ScriptRecord)


# ------------------------------------------------------------------ tamil
def mark_subtables(font):
    subs = []
    for lk in font["GPOS"].table.LookupList.Lookup:
        for st in lk.SubTable:
            if lk.LookupType == 9:
                st = st.ExtSubTable
            if st.LookupType == 4:
                subs.append(st)
    return subs


def add_base(font, st, glyph, ref):
    bases = st.BaseCoverage.glyphs
    if glyph in bases or ref not in bases:
        return
    hmtx = font["hmtx"]
    rec = copy.deepcopy(st.BaseArray.BaseRecord[bases.index(ref)])
    dx = (hmtx[glyph][0] - hmtx[ref][0]) // 2
    for a in rec.BaseAnchor:
        if a is None:
            continue
        a.XCoordinate += dx
        if getattr(a, "Format", 1) == 2:
            a.Format = 1; del a.AnchorPoint
    pairs = sorted(zip(bases + [glyph], st.BaseArray.BaseRecord + [rec]), key=lambda p: font.getGlyphID(p[0]))
    st.BaseCoverage.glyphs = [p[0] for p in pairs]
    st.BaseArray.BaseRecord = [p[1] for p in pairs]; st.BaseArray.BaseCount = len(pairs)


def attach_dotted_circle(font):
    cmap = font.getBestCmap()
    dc = cmap[0x25CC]
    for st in mark_subtables(font):
        bases = st.BaseCoverage.glyphs
        ref = cmap.get(0xB95) if cmap.get(0xB95) in bases else bases[0]
        add_base(font, st, dc, ref)


# ------------------------------------------------------------------ finish
def finish(font, style, weight):
    ps = f"ThimirCut-{style}"
    ribbi = style in ("Regular", "Bold")
    name = font["name"]
    name.names = []
    values = {
        0: COPYRIGHT,
        1: FAMILY if ribbi else f"{FAMILY} {style}",
        2: style if ribbi else "Regular",
        3: f"{VERSION};UKWN;{ps}",
        4: f"{FAMILY} {style}",
        5: f"Version {VERSION}",
        6: ps,
        8: "The Thimir Cut Project Authors",
        9: "Fawzar; based on Noto Sans Tamil, Noto Sans, Noto Sans Math and Noto Sans Symbols 2",
        10: "Thimir Cut is a slanted, chisel-cut Tamil and Latin display typeface in three weights.",
        11: REPO,
        12: "https://github.com/fawzar",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1. "
            "This license is available with a FAQ at: https://openfontlicense.org",
        14: "https://openfontlicense.org",
    }
    if not ribbi:
        values[16], values[17] = FAMILY, style
    for nid, value in values.items():
        name.setName(value, nid, 3, 1, 0x409)
    head, hhea, os2, glyf = font["head"], font["hhea"], font["OS/2"], font["glyf"]
    head.fontRevision = float(VERSION)
    head.macStyle = 0x01 if style == "Bold" else 0
    head.created = head.modified = BUILD_DATE
    os2.usWeightClass, os2.achVendID, os2.fsType = weight, "UKWN", 0
    os2.fsSelection = (os2.fsSelection & ~(0x01 | 0x20 | 0x40 | 0x200)) | 0x80 | (0x20 if style == "Bold" else 0x40)
    order = font.getGlyphOrder()
    ymax = max(getattr(glyf[n], "yMax", 0) for n in order)
    ymin = min(getattr(glyf[n], "yMin", 0) for n in order)
    hhea.ascent, hhea.descent, hhea.lineGap = ASCENT, DESCENT, 0
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = ASCENT, DESCENT, 0
    os2.usWinAscent, os2.usWinDescent = max(ASCENT, ymax), max(-DESCENT, -ymin)
    # Non-breaking space as wide as the space.
    cmap = font.getBestCmap()
    font["hmtx"][cmap[0xA0]] = font["hmtx"][cmap[0x20]]
    os2.recalcUnicodeRanges(font); os2.recalcCodePageRanges(font); os2.recalcAvgCharWidth(font)
    for tag in ("DSIG", "fpgm", "prep", "cvt ", "gasp", "hdmx", "LTSH", "VDMX"):
        if tag in font:
            del font[tag]
    gasp = newTable("gasp"); gasp.version = 1; gasp.gaspRange = {0xFFFF: 0x000F}; font["gasp"] = gasp
    prep = newTable("prep"); prep.program = ttProgram.Program()
    prep.program.fromAssembly(["PUSHW[ ]", "511", "SCANCTRL[ ]", "PUSHB[ ]", "4", "SCANTYPE[ ]"])
    font["prep"] = prep
    meta = newTable("meta"); meta.data = {"dlng": "Taml, Latn", "slng": "Taml, Latn"}; font["meta"] = meta
    return ps


def main():
    for style, weight in WEIGHTS.items():
        font = load(style)
        n = add_latin(font)
        attach_dotted_circle(font)
        ps = finish(font, style, weight)
        out = ROOT / f"fonts/ttf/{ps}.ttf"
        out.parent.mkdir(parents=True, exist_ok=True)
        font.save(out)
        web = TTFont(out, recalcTimestamp=False)
        web.flavor = "woff2"
        (ROOT / "fonts/webfonts").mkdir(parents=True, exist_ok=True)
        web.save(ROOT / f"fonts/webfonts/{ps}.woff2")
        print(f"{out.relative_to(ROOT)}: {len(font.getGlyphOrder())} glyphs, "
              f"{len(font.getBestCmap())} characters, {n} accented letters added")


if __name__ == "__main__":
    main()
