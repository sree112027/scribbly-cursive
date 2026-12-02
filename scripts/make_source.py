"""Build the editable UFO source for Scribbly Cursive.

Base letters/digits/punctuation come from the traced handwriting (previous TTF).
Accents, symbols and extra Latin letters are drawn here as pencil-like strokes
(same stroke weight as the traced letters), and accented letters are composed
from base letter + accent components, following the GF Latin Core glyph set.
"""
import json, math, random, unicodedata, sys
import ufoLib2
from fontTools.ttLib import TTFont
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.agl import UV2AGL
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.geometry.polygon import orient
from glyphsLib import glyphdata

SRC_TTF = sys.argv[1]
OUT_UFO = sys.argv[2]
LATIN = json.load(open(sys.argv[3]))          # [(name, unicode|None)]
PEN_R = 26                                    # half stroke width (matches traced letters)
SB = 27                                       # side bearing
XH, CAP, ASC = 394, 700, 640
GAP = 55                                      # gap between letter and accent

tt = TTFont(SRC_TTF)
gs = tt.getGlyphSet(); cmap = tt.getBestCmap()

def nice(u):
    g = glyphdata.get_glyph(None, unicodes=['%04X' % u]) if False else None
    for n, uu in LATIN:
        if uu == u: return n
    return UV2AGL.get(u, 'uni%04X' % u)

ufo = ufoLib2.Font()
info = ufo.info
info.familyName = 'Scribbly Cursive'; info.styleName = 'Regular'
info.unitsPerEm = 1000; info.ascender = 880; info.descender = -320
info.capHeight = CAP; info.xHeight = XH
info.versionMajor = 1; info.versionMinor = 100
info.copyright = 'Copyright 2026 The Scribbly Cursive Project Authors (https://github.com/sree112027/scribbly-cursive)'
info.openTypeNameLicense = ('This Font Software is licensed under the SIL Open Font License, Version 1.1. '
                            'This license is available with a FAQ at: https://openfontlicense.org')
info.openTypeNameLicenseURL = 'https://openfontlicense.org'
info.openTypeOS2VendorID = 'NONE'
info.openTypeOS2WeightClass = 400
info.openTypeOS2Type = []
info.postscriptUnderlinePosition = -150; info.postscriptUnderlineThickness = 50
info.openTypeHheaAscender = 1000; info.openTypeHheaDescender = -400; info.openTypeHheaLineGap = 0
info.openTypeOS2TypoAscender = 1000; info.openTypeOS2TypoDescender = -400; info.openTypeOS2TypoLineGap = 0
info.openTypeOS2WinAscent = 1000; info.openTypeOS2WinDescent = 400
info.openTypeOS2Selection = [7]  # USE_TYPO_METRICS

order = []
def new(name, u=None, width=0):
    g = ufo.newGlyph(name); g.width = int(round(width))
    if u is not None: g.unicodes = [u]
    order.append(name); return g

def bounds(name):
    bp = BoundsPen(ufo); ufo[name].draw(bp); return bp.bounds

# ---------- 1. copy traced glyphs from the TTF ----------
REN = {}
for u, gn in sorted(cmap.items()):
    if u in (0x2018, 0x2019, 0x201C, 0x201D, 0x2013): continue
    REN[gn] = nice(u)
nd = new('.notdef', width=500)
rp = RecordingPen(); gs['.notdef'].draw(rp); rp.replay(ReverseContourPen(nd.getPen()))
new('space', 0x20, gs['space'].width)
for gn, n in REN.items():
    if n == 'space': continue
    u = [k for k, v in cmap.items() if v == gn and k not in (0x2018, 0x2019, 0x201C, 0x201D, 0x2013)][0]
    g = new(n, u, gs[gn].width)
    gs[gn].draw(ReverseContourPen(g.getPen()))
ufo['quotesingle'].unicodes = [0x27]
# curly quotes / en dash as their own glyphs (components of the straight ones)
for n, u, src in [('quoteleft', 0x2018, 'quotesingle'), ('quoteright', 0x2019, 'quotesingle'),
                  ('quotedblleft', 0x201C, 'quotedbl'), ('quotedblright', 0x201D, 'quotedbl'),
                  ('endash', 0x2013, 'hyphen')]:
    g = new(n, u, ufo[src].width); g.getPen().addComponent(src, (1, 0, 0, 1, 0, 0))

# ---------- stroke drawing helpers ----------
def chaikin(pts, it=2):
    for _ in range(it):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        out.append(pts[-1]); pts = out
    return pts

def stroke_geom(strokes, seed, r=PEN_R, dots=()):
    rnd = random.Random(seed)
    geo = []
    for s in strokes:
        s = [(x + rnd.uniform(-5, 5), y + rnd.uniform(-5, 5)) for x, y in s]
        s = chaikin(s) if len(s) > 2 else s
        geo.append(LineString(s).buffer(r + rnd.uniform(-2, 2), 8))
    for (x, y, rr) in dots:
        geo.append(Point(x, y).buffer(rr, 10))
    return unary_union(geo).simplify(1.5)

def draw_geom(pen, g, dx=0, dy=0):
    polys = [g] if g.geom_type == 'Polygon' else list(g.geoms)
    for p in polys:
        p = orient(p, sign=1.0)                    # PostScript direction: outer CCW
        for ring in [p.exterior] + list(p.interiors):
            co = list(ring.coords)[:-1]
            pen.moveTo((round(co[0][0] + dx), round(co[0][1] + dy)))
            for x, y in co[1:]: pen.lineTo((round(x + dx), round(y + dy)))
            pen.closePath()

def stroke_glyph(name, u, strokes, seed=None, dots=(), width=None, extra=None):
    geo = stroke_geom(strokes, seed if seed is not None else hash(name) & 0xffff, dots=dots)
    if extra is not None: geo = unary_union([geo, extra])
    x0, _, x1, _ = geo.bounds
    g = new(name, u, width if width is not None else (x1 - x0) + 2 * SB)
    draw_geom(g.getPen(), geo, dx=(SB - x0) if width is None else 0)
    return g

def outline_of(name, matrix=(1, 0, 0, 1, 0, 0)):
    """Glyph outline (decomposed) as shapely geometry, optionally transformed."""
    rp = RecordingPen()
    ufo[name].draw(rp)
    polys, cur = [], []
    from fontTools.pens.basePen import BasePen
    class P(BasePen):
        def _moveTo(s, p): cur.clear(); cur.append(p)
        def _lineTo(s, p): cur.append(p)
        def _curveToOne(s, a, b, c): cur.append(c)
        def _closePath(s):
            if len(cur) > 2: polys.append(Polygon(list(cur)).buffer(0))
    pp = P(ufo); rp.replay(TransformPen(pp, matrix))
    # even-odd union: outer shapes minus holes
    geo = None
    for p in sorted(polys, key=lambda q: -q.area):
        if geo is None: geo = p
        elif geo.contains(p.representative_point()) and p.area < geo.area: geo = geo.difference(p)
        else: geo = geo.union(p)
    return geo

def geom_glyph(name, u, geo, width=None):
    x0, _, x1, _ = geo.bounds
    g = new(name, u, width if width is not None else (x1 - x0) + 2 * SB)
    draw_geom(g.getPen(), geo, dx=(SB - x0) if width is None else 0)
    return g

def comp_glyph(name, u, parts, width=None):
    """parts: [(glyphname, dx, dy)]"""
    g = new(name, u, 0)
    pen = g.getPen()
    xmax = 0
    for gn, dx, dy in parts:
        pen.addComponent(gn, (1, 0, 0, 1, round(dx), round(dy)))
        b = bounds(gn)
        if b: xmax = max(xmax, b[2] + dx)
    g.width = int(round(width if width is not None else xmax + SB))
    return g

# ---------- 2. accents (marks) ----------
MARKS = {  # name: strokes around x=0, bottom ~0
    'gravecomb':        ([[(-45, 110), (35, 5)]], ()),
    'acutecomb':        ([[(-35, 5), (45, 110)]], ()),
    'circumflexcomb':   ([[(-70, 0), (0, 95), (70, 0)]], ()),
    'caroncomb':        ([[(-70, 95), (0, 0), (70, 95)]], ()),
    'tildecomb':        ([[(-85, 15), (-45, 70), (0, 35), (45, 5), (85, 60)]], ()),
    'macroncomb':       ([[(-75, 35), (75, 42)]], ()),
    'brevecomb':        ([[(-65, 95), (-50, 25), (0, 5), (50, 25), (65, 95)]], ()),
    'dotaccentcomb':    ([], ((0, 35, 34),)),
    'dieresiscomb':     ([], ((-55, 35, 32), (55, 35, 32))),
    'ringcomb':         ([[(0, 0), (45, 20), (50, 70), (10, 100), (-40, 85), (-48, 30), (0, 0)]], ()),
    'hungarumlautcomb': ([[(-75, 5), (-20, 110)], [(15, 5), (70, 110)]], ()),
}
BELOW = {
    'commaaccentcomb':  ([[(15, -35), (10, -95), (-25, -150)]], ((15, -35, 30),)),
    'cedillacomb':      ([[(0, 10), (0, -45), (45, -70), (40, -120), (-35, -140)]], ()),
    'ogonekcomb':       ([[(25, 10), (-25, -55), (0, -125), (60, -130)]], ()),
}
UNI = {'gravecomb': 0x300, 'acutecomb': 0x301, 'circumflexcomb': 0x302, 'tildecomb': 0x303, 'macroncomb': 0x304,
       'brevecomb': 0x306, 'dotaccentcomb': 0x307, 'dieresiscomb': 0x308, 'ringcomb': 0x30A,
       'hungarumlautcomb': 0x30B, 'caroncomb': 0x30C, 'commaaccentcomb': 0x326, 'cedillacomb': 0x327,
       'ogonekcomb': 0x328}
SPACING = {'grave': ('gravecomb', 0x60), 'dieresis': ('dieresiscomb', 0xA8), 'macron': ('macroncomb', 0xAF),
           'acute': ('acutecomb', 0xB4), 'cedilla': ('cedillacomb', 0xB8), 'circumflex': ('circumflexcomb', 0x2C6),
           'caron': ('caroncomb', 0x2C7), 'breve': ('brevecomb', 0x2D8), 'dotaccent': ('dotaccentcomb', 0x2D9),
           'ring': ('ringcomb', 0x2DA), 'ogonek': ('ogonekcomb', 0x2DB), 'tilde': ('tildecomb', 0x2DC),
           'hungarumlaut': ('hungarumlautcomb', 0x2DD)}
cats = {}
mark_geo = {}
for i, (n, (st, dots)) in enumerate(list(MARKS.items()) + list(BELOW.items())):
    geo = stroke_geom(st, 100 + i, dots=dots)
    mark_geo[n] = geo
    base_y = XH + GAP if n in MARKS else 0
    g = new(n, UNI[n], 0); draw_geom(g.getPen(), geo, dy=base_y); cats[n] = 'mark'
    if n in MARKS:   # uppercase version, a little flatter, above cap height
        gc = new(n + '.case', None, 0)
        from shapely import affinity
        draw_geom(gc.getPen(), affinity.scale(geo, 0.95, 0.85, origin=(0, 0)), dy=CAP + GAP - 10); cats[n + '.case'] = 'mark'
# caron for d l t L (apostrophe style) and turned comma above for gcommaaccent
g = new('caroncomb.alt', None, 0); draw_geom(g.getPen(), stroke_geom([[(0, 0), (25, 120)]], 7)); cats['caroncomb.alt'] = 'mark'
g = new('commaturnedabovecomb', 0x312, 0)
from shapely import affinity
draw_geom(g.getPen(), affinity.rotate(mark_geo['commaaccentcomb'], 180, origin=(0, -60)), dy=XH + GAP + 120 - 120); cats['commaturnedabovecomb'] = 'mark'
# spacing accents
for n, (src, u) in SPACING.items():
    geo = mark_geo[src]
    x0, _, x1, _ = geo.bounds
    g = new(n, u, (x1 - x0) + 2 * SB)
    draw_geom(g.getPen(), geo, dx=SB - x0, dy=(XH + GAP) if src in MARKS else 0)

# ---------- 3. dotless i / j and special letters ----------
def drop_dot(src, dst, u):
    geo = outline_of(src)
    polys = [geo] if geo.geom_type == 'Polygon' else list(geo.geoms)
    keep = unary_union([p for p in polys if p.bounds[1] < XH * 0.7])
    return geom_glyph(dst, u, keep, width=ufo[src].width)
geo_i = outline_of('i')
drop_dot('i', 'idotless', 0x131)
drop_dot('j', 'jdotless', 0x237)

def w(n): return ufo[n].width
def bb(n): return bounds(n)

def with_strokes(name, u, base, strokes, seed=1, dots=()):
    geo = unary_union([outline_of(base), stroke_geom(strokes, seed, dots=dots)])
    return geom_glyph(name, u, geo)

A = bb('O'); o = bb('o'); D = bb('D'); d = bb('d'); H = bb('H'); h = bb('h'); L = bb('L'); l = bb('l')
with_strokes('Oslash', 0xD8, 'O', [[(A[0] - 20, A[1] - 30), (A[2] + 20, A[3] + 30)]], 3)
with_strokes('oslash', 0xF8, 'o', [[(o[0] - 15, o[1] - 30), (o[2] + 15, o[3] + 30)]], 4)
with_strokes('Eth', 0xD0, 'D', [[(D[0] - 40, 340), (D[0] + 150, 345)]], 5)
comp_glyph('Dcroat', 0x110, [('Eth', 0, 0)])
with_strokes('dcroat', 0x111, 'd', [[(d[2] - 140, 545), (d[2] + 30, 550)]], 6)
with_strokes('Hbar', 0x126, 'H', [[(H[0] - 25, 540), (H[2] + 25, 548)]], 7)
with_strokes('hbar', 0x127, 'h', [[(h[0] - 35, 520), (h[0] + 130, 528)]], 8)
with_strokes('Lslash', 0x141, 'L', [[(L[0] - 30, 220), (L[0] + 150, 420)]], 9)
with_strokes('lslash', 0x142, 'l', [[((l[0] + l[2]) / 2 - 80, 250), ((l[0] + l[2]) / 2 + 80, 420)]], 10)
stroke_glyph('Thorn', 0xDE, [[(60, 0), (62, 700)], [(62, 560), (200, 565), (275, 470), (210, 345), (62, 330)]])
stroke_glyph('thorn', 0xFE, [[(55, -210), (58, 640)], [(58, 330), (190, 360), (250, 215), (190, 70), (58, 60)]])
stroke_glyph('germandbls', 0xDF, [[(60, 0), (60, 480), (100, 600), (190, 640), (260, 580), (240, 470), (160, 430),
                                    (250, 370), (290, 230), (250, 90), (150, 20), (95, 30)]])
stroke_glyph('Germandbls', 0x1E9E, [[(60, 0), (60, 520), (110, 660), (230, 700), (330, 640), (300, 520), (200, 470),
                                      (310, 410), (350, 250), (300, 90), (180, 15), (110, 30)]])
# eth: o + curved stem
og = outline_of('o'); cx = (o[0] + o[2]) / 2
geo = unary_union([og, stroke_geom([[(cx - 30, 300), (o[2] - 10, 420), (o[2] - 30, 560), (cx - 20, 640)],
                                     [(cx - 60, 520), (o[2] + 30, 590)]], 11)])
geom_glyph('eth', 0xF0, geo)
# Eng
N = bb('N'); n_ = bb('n')
with_strokes('Eng', 0x14A, 'N', [[(N[2] - 30, 30), (N[2] - 30, -110), (N[2] - 90, -190), (N[2] - 170, -165)]], 12)
with_strokes('eng', 0x14B, 'n', [[(n_[2] - 30, 30), (n_[2] - 30, -110), (n_[2] - 90, -190), (n_[2] - 170, -165)]], 13)
# ligature-like letters
comp_glyph('AE', 0xC6, [('A', 0, 0), ('E', w('A') - 85, 0)])
comp_glyph('ae', 0xE6, [('a', 0, 0), ('e', w('a') - 60, 0)])
comp_glyph('OE', 0x152, [('O', 0, 0), ('E', w('O') - 85, 0)])
comp_glyph('oe', 0x153, [('o', 0, 0), ('e', w('o') - 55, 0)])
comp_glyph('Idotaccent', 0x130, [('I', 0, 0), ('dotaccentcomb.case', (bb('I')[0] + bb('I')[2]) / 2, 0)])
comp_glyph('idotaccent', None, [('i', 0, 0)])

# ---------- 4. symbols & punctuation ----------
S = bb('S'); C = bb('C'); Y = bb('Y'); c = bb('c')
with_strokes('dollar', 0x24, 'S', [[((S[0] + S[2]) / 2, -90), ((S[0] + S[2]) / 2 + 5, 790)]], 20)
with_strokes('cent', 0xA2, 'c', [[((c[0] + c[2]) / 2, -80), ((c[0] + c[2]) / 2 + 5, 470)]], 21)
with_strokes('yen', 0xA5, 'Y', [[((Y[0] + Y[2]) / 2 - 110, 280), ((Y[0] + Y[2]) / 2 + 110, 285)],
                                [((Y[0] + Y[2]) / 2 - 110, 180), ((Y[0] + Y[2]) / 2 + 110, 185)]], 22)
with_strokes('Euro', 0x20AC, 'C', [[(C[0] - 60, 410), (C[0] + 230, 415)], [(C[0] - 60, 300), (C[0] + 210, 305)]], 23)
stroke_glyph('asciicircum', 0x5E, [[(40, 440), (130, 690), (220, 440)]])
stroke_glyph('bar', 0x7C, [[(60, -200), (62, 780)]])
geom_glyph('backslash', 0x5C, outline_of('slash', (-1, 0, 0, 1, 0, 0)))
stroke_glyph('braceleft', 0x7B, [[(250, 700), (160, 680), (140, 560), (150, 430), (60, 360), (150, 290), (140, 150), (160, 30), (250, 10)]])
stroke_glyph('braceright', 0x7D, [[(60, 700), (150, 680), (170, 560), (160, 430), (250, 360), (160, 290), (170, 150), (150, 30), (60, 10)]])
# section: two small S stacked
s1 = outline_of('S', (0.5, 0, 0, 0.5, 0, 330)); s2 = outline_of('S', (0.5, 0, 0, 0.5, 15, -10))
geom_glyph('section', 0xA7, unary_union([s1, s2]))
ring = lambda cx, cy, r: [[(cx + r * math.cos(t / 12 * 2 * math.pi), cy + r * math.sin(t / 12 * 2 * math.pi)) for t in range(14)]]
cg = unary_union([stroke_geom(ring(330, 350, 300), 24), outline_of('C', (0.5, 0, 0, 0.5, 330 - (C[0] + C[2]) / 4, 175))])
geom_glyph('copyright', 0xA9, cg)
R = bb('R')
rg = unary_union([stroke_geom(ring(330, 350, 300), 25), outline_of('R', (0.5, 0, 0, 0.5, 330 - (R[0] + R[2]) / 4, 175))])
geom_glyph('registered', 0xAE, rg)
stroke_glyph('degree', 0xB0, ring(110, 600, 70))
stroke_glyph('paragraph', 0xB6, [[(210, 0), (212, 700)], [(300, 0), (302, 700)], [(320, 700), (130, 690), (45, 590), (90, 470), (210, 450)]])
stroke_glyph('multiply', 0xD7, [[(60, 80), (330, 360)], [(60, 360), (330, 80)]])
stroke_glyph('divide', 0xF7, [[(60, 220), (400, 225)]], dots=((230, 360, 34), (230, 90, 34)))
stroke_glyph('minus', 0x2212, [[(60, 222), (420, 226)]])
stroke_glyph('trademark', 0x2122, [[(40, 690), (230, 695)], [(135, 692), (138, 440)],
                                   [(280, 440), (290, 690), (370, 540), (450, 690), (460, 440)]])
nb = new('nbspace', 0xA0, w('space'))
geom_glyph('exclamdown', 0xA1, outline_of('exclam', (-1, 0, 0, -1, 0, XH + 10)))
geom_glyph('questiondown', 0xBF, outline_of('question', (-1, 0, 0, -1, 0, XH + 10)))
stroke_glyph('guilsinglleft', 0x2039, [[(200, 360), (60, 220), (200, 80)]])
stroke_glyph('guilsinglright', 0x203A, [[(60, 360), (200, 220), (60, 80)]])
stroke_glyph('guillemetleft', 0xAB, [[(200, 360), (60, 220), (200, 80)], [(340, 360), (200, 220), (340, 80)]])
stroke_glyph('guillemetright', 0xBB, [[(60, 360), (200, 220), (60, 80)], [(200, 360), (340, 220), (200, 80)]])
comp_glyph('periodcentered', 0xB7, [('period', 0, 210)])
comp_glyph('periodcentered.loclCAT', None, [('period', 0, 210)])
comp_glyph('periodcentered.loclCAT.case', None, [('period', 0, 300)])
stroke_glyph('emdash', 0x2014, [[(40, 225), (300, 232), (600, 220), (920, 228)]])
comp_glyph('quotesinglbase', 0x201A, [('comma', 0, 0)])
comp_glyph('quotedblbase', 0x201E, [('comma', 0, 0), ('comma', w('comma') - 90, 0)])
stroke_glyph('bullet', 0x2022, [], dots=((150, 230, 75),))
comp_glyph('ellipsis', 0x2026, [('period', 0, 0), ('period', w('period') - 10, 0), ('period', 2 * w('period') - 20, 0)])
geom_glyph('ordfeminine', 0xAA, unary_union([outline_of('a', (0.6, 0, 0, 0.6, 0, 380)), stroke_geom([[(30, 320), (250, 325)]], 26)]))
geom_glyph('ordmasculine', 0xBA, unary_union([outline_of('o', (0.6, 0, 0, 0.6, 0, 380)), stroke_geom([[(30, 320), (220, 325)]], 27)]))

# ---------- 5. accented letters from components ----------
TOP = set(MARKS) | {'commaturnedabovecomb'}
COMMA_BELOW_FOR = set('GgKkLlNnRr')        # Latvian-style comma below instead of cedilla
made = set(ufo.keys())
for name, u in LATIN:
    if u is None or name in made: continue
    ch = chr(u)
    dec = unicodedata.normalize('NFD', ch)
    if len(dec) < 2 or dec[0] not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz': continue
    base = dec[0]; marks = dec[1:]
    bname = {'i': 'idotless', 'j': 'jdotless'}.get(base, nice(ord(base))) if any(unicodedata.name(m).startswith('COMBINING') and ord(m) in (0x300, 0x301, 0x302, 0x303, 0x304, 0x306, 0x307, 0x308, 0x30A, 0x30B, 0x30C) for m in marks) else nice(ord(base))
    bx0, by0, bx1, by1 = bb(bname)
    parts = [(bname, 0, 0)]
    for m in marks:
        mn = {0x300: 'gravecomb', 0x301: 'acutecomb', 0x302: 'circumflexcomb', 0x303: 'tildecomb', 0x304: 'macroncomb',
              0x306: 'brevecomb', 0x307: 'dotaccentcomb', 0x308: 'dieresiscomb', 0x30A: 'ringcomb', 0x30B: 'hungarumlautcomb',
              0x30C: 'caroncomb', 0x326: 'commaaccentcomb', 0x327: 'cedillacomb', 0x328: 'ogonekcomb'}[ord(m)]
        if mn == 'cedillacomb' and base in COMMA_BELOW_FOR: mn = 'commaaccentcomb'
        if base == 'g' and mn == 'commaaccentcomb': mn = 'commaturnedabovecomb'
        cx = (bx0 + bx1) / 2
        if mn == 'caroncomb' and base in 'dltL':
            parts.append(('caroncomb.alt', bx1 + 5, (640 if base in 'dlL' else 470) - 120 if base != 'L' else 580)); continue
        if mn in MARKS or mn == 'commaturnedabovecomb':
            if base.isupper():
                parts.append((mn + '.case', cx, max(0, by1 - CAP)))
            else:
                parts.append((mn, cx, max(0, by1 - XH) if bname not in ('idotless', 'jdotless') else 0))
        elif mn == 'ogonekcomb':
            parts.append((mn, bx1 - 45, 0))
        else:
            parts.append((mn, cx, 0))
    comp_glyph(name, u, parts, width=w(bname))
    made.add(name)

# ---------- finish ----------
ufo.glyphOrder = order
ufo.lib['public.openTypeCategories'] = {**{n: 'mark' for n in cats}, **{n: 'base' for n in ufo.keys() if n not in cats and n != '.notdef'}}
ufo.lib['public.postscriptNames'] = {}
ufo.save(OUT_UFO, overwrite=True)
have = {u for g in ufo for u in g.unicodes}
need = [u for n, u in LATIN if u]
print('glyphs', len(ufo), '| Latin Core codepoints covered: %d / %d (%.1f%%)' % (sum(u in have for u in need), len(need), 100 * sum(u in have for u in need) / len(need)))
print('still missing:', ''.join(chr(u) for u in need if u not in have))
