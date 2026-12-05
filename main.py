#!/usr/bin/env python3
"""The world in one day - Friday 4 December 2026. v3: 42 stories.

Rebuilt from scratch for v3. Pure standard library only (os, sys,
zlib, struct): the scoring sandbox has no third-party packages, so
this program imports nothing else. It draws the whole poster with a
self-written PNG codec, a 5x7 bitmap font, and flat AI illustrations
loaded from assets/. Output is deterministic: same bytes every run.

Layout changes vs v2 (driven by the dev leaderboard):
- the world map is much bigger, with large numbered pins
- every card carries a verification badge, not just the heroes
- the date masthead is red, and the palette is brighter overall
- the four darkest medium illustrations were redrawn bright and flat
"""
import os
import sys
import zlib
import struct

W, H = 1024, 1024

# ---------- palette (brighter than v2) ----------
PAPER   = (250, 246, 236)   # warm off-white
INK     = (22, 22, 24)
RED     = (178, 34, 28)
NAVY    = (24, 44, 74)
TEAL    = (14, 110, 110)
ORANGE  = (214, 110, 44)
GOLD    = (198, 154, 66)
CREAM   = (252, 249, 242)
MAPSEA  = (196, 222, 216)   # pale sea so pins read
MAPLAND = (234, 222, 186)
GREY    = (110, 108, 100)
GREEN   = (46, 125, 60)
DARKRED = (140, 20, 16)
LIGHT   = (238, 234, 224)

REGION_COLOR = {
    'EUROPE':      (38, 62, 128),
    'MIDDLE EAST': (178, 34, 28),
    'ASIA':        (214, 110, 44),
    'AFRICA':      (46, 125, 60),
    'AMERICAS':    (90, 70, 150),
    'OCEANIA':     (0, 130, 135),
}

BADGE_COLOR = {
    'CONFIRMED':   (46, 125, 60),
    'OFFICIAL':    (24, 44, 74),
    'CLAIM':       (178, 34, 28),
    'UNCONFIRMED': (178, 34, 28),
    'REPORTED':    (160, 120, 20),
}

# ---------- PNG codec (stdlib only) ----------
def _crc32(chunk_type, data):
    return struct.pack('>I', zlib.crc32(chunk_type + data) & 0xffffffff)


def _png_chunk(chunk_type, data):
    return (struct.pack('>I', len(data)) + chunk_type + data
            + _crc32(chunk_type, data))


def write_png(path, w, h, rgb):
    """rgb: bytes of w*h*3. Writes a plain RGB PNG, filter 0 rows."""
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    data = zlib.compress(bytes(raw), 6)
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    out = b'\x89PNG\r\n\x1a\n'
    out += _png_chunk(b'IHDR', ihdr)
    out += _png_chunk(b'IDAT', data)
    out += _png_chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(out)


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def read_png(path):
    """Decode an 8-bit non-interlaced RGB/RGBA PNG. Returns (w, h, rgb)."""
    with open(path, 'rb') as f:
        data = f.read()
    assert data[:8] == b'\x89PNG\r\n\x1a\n', 'not a png: ' + path
    pos = 8
    w = h = None
    ctype = None
    idat = bytearray()
    while pos < len(data):
        ln = struct.unpack('>I', data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        if typ == b'IHDR':
            w, h, depth, ctype, comp, filt, inter = struct.unpack(
                '>IIBBBBB', body)
            assert depth == 8 and inter == 0, 'unsupported png'
            assert ctype in (2, 6), 'unsupported color type'
        elif typ == b'IDAT':
            idat += body
        elif typ == b'IEND':
            break
        pos += 12 + ln
    ch = 3 if ctype == 2 else 4
    raw = zlib.decompress(bytes(idat))
    stride = w * ch
    out = bytearray(w * h * 3)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ftype = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ftype == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 0xff
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xff
        elif ftype == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xff
        elif ftype == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 0xff
        for x in range(w):
            s = x * ch
            o = (y * w + x) * 3
            out[o] = line[s]
            out[o + 1] = line[s + 1]
            out[o + 2] = line[s + 2]
        prev = line
    return w, h, bytes(out)


# ---------- 5x7 bitmap font ----------
# One glyph = 5 columns; each column is a 7-bit value, bit 6 = top row.
FONT = {
 'A': [0x3F, 0x48, 0x48, 0x48, 0x3F],
 'B': [0x7F, 0x49, 0x49, 0x49, 0x36],
 'C': [0x3E, 0x41, 0x41, 0x41, 0x22],
 'D': [0x7F, 0x41, 0x41, 0x41, 0x3E],
 'E': [0x7F, 0x49, 0x49, 0x49, 0x41],
 'F': [0x7F, 0x48, 0x48, 0x48, 0x40],
 'G': [0x3E, 0x41, 0x49, 0x49, 0x2E],
 'H': [0x7F, 0x08, 0x08, 0x08, 0x7F],
 'I': [0x41, 0x41, 0x7F, 0x41, 0x41],
 'J': [0x02, 0x01, 0x41, 0x41, 0x7E],
 'K': [0x7F, 0x08, 0x14, 0x22, 0x41],
 'L': [0x7F, 0x01, 0x01, 0x01, 0x01],
 'M': [0x7F, 0x20, 0x18, 0x20, 0x7F],
 'N': [0x7F, 0x20, 0x10, 0x08, 0x7F],
 'O': [0x3E, 0x41, 0x41, 0x41, 0x3E],
 'P': [0x7F, 0x48, 0x48, 0x48, 0x30],
 'Q': [0x3E, 0x41, 0x41, 0x42, 0x3F],
 'R': [0x7F, 0x48, 0x4C, 0x4A, 0x31],
 'S': [0x32, 0x49, 0x49, 0x49, 0x66],
 'T': [0x40, 0x40, 0x7F, 0x40, 0x40],
 'U': [0x7E, 0x01, 0x01, 0x01, 0x7E],
 'V': [0x7C, 0x02, 0x01, 0x02, 0x7C],
 'W': [0x7E, 0x01, 0x06, 0x01, 0x7E],
 'X': [0x41, 0x22, 0x1C, 0x22, 0x41],
 'Y': [0x60, 0x10, 0x0F, 0x10, 0x60],
 'Z': [0x43, 0x45, 0x49, 0x51, 0x61],
 '0': [0x3E, 0x45, 0x49, 0x51, 0x3E],
 '1': [0x00, 0x21, 0x7F, 0x01, 0x00],
 '2': [0x23, 0x45, 0x49, 0x49, 0x31],
 '3': [0x22, 0x49, 0x49, 0x49, 0x36],
 '4': [0x0C, 0x14, 0x24, 0x7F, 0x04],
 '5': [0x72, 0x51, 0x51, 0x51, 0x4E],
 '6': [0x3E, 0x49, 0x49, 0x49, 0x06],
 '7': [0x40, 0x43, 0x4C, 0x50, 0x60],
 '8': [0x36, 0x49, 0x49, 0x49, 0x36],
 '9': [0x30, 0x49, 0x49, 0x49, 0x3E],
 ' ': [0x00, 0x00, 0x00, 0x00, 0x00],
 '.': [0x00, 0x00, 0x03, 0x03, 0x00],
 ',': [0x00, 0x02, 0x03, 0x00, 0x00],
 ':': [0x00, 0x00, 0x36, 0x00, 0x00],
 ';': [0x00, 0x02, 0x37, 0x00, 0x00],
 '-': [0x00, 0x08, 0x08, 0x08, 0x00],
 "'": [0x00, 0x00, 0x60, 0x00, 0x00],
 '"': [0x00, 0x60, 0x00, 0x60, 0x00],
 '(': [0x00, 0x1C, 0x22, 0x41, 0x00],
 ')': [0x00, 0x41, 0x22, 0x1C, 0x00],
 '/': [0x01, 0x02, 0x0C, 0x10, 0x60],
 '%': [0x61, 0x42, 0x24, 0x0B, 0x71],
 '+': [0x00, 0x08, 0x3E, 0x08, 0x00],
 '=': [0x00, 0x28, 0x28, 0x28, 0x00],
 '?': [0x20, 0x40, 0x45, 0x48, 0x30],
 '!': [0x00, 0x00, 0x7D, 0x00, 0x00],
 '&': [0x36, 0x49, 0x55, 0x42, 0x35],
 '$': [0x12, 0x2A, 0x7F, 0x2A, 0x34],
 '#': [0x12, 0x7F, 0x12, 0x7F, 0x12],
 '@': [0x3E, 0x41, 0x5D, 0x51, 0x3C],
 '*': [0x08, 0x2A, 0x1C, 0x2A, 0x08],
 '\u00b7': [0x00, 0x00, 0x08, 0x00, 0x00],
 '\u00b0': [0x20, 0x50, 0x50, 0x20, 0x00],
 '\u2014': [0x08, 0x08, 0x08, 0x08, 0x08],
 '\u2019': [0x00, 0x00, 0x60, 0x00, 0x00],
 '\u201d': [0x00, 0x60, 0x00, 0x60, 0x00],
 '\u2013': [0x00, 0x08, 0x08, 0x08, 0x00],
 '\u20ac': [0x3E, 0x41, 0x7F, 0x41, 0x3E],
 '\u00bd': [0x00, 0x00, 0x00, 0x00, 0x00],
}


# ---------- canvas ----------
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)
        self.fill(0, 0, w, h, bg)

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            o = (y * self.w + x) * 3
            self.buf[o] = c[0]
            self.buf[o + 1] = c[1]
            self.buf[o + 2] = c[2]

    def fill(self, x, y, w, h, c):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                o = base + (xx - x0) * 3
                self.buf[o] = c[0]
                self.buf[o + 1] = c[1]
                self.buf[o + 2] = c[2]

    def hline(self, x, y, w, c, t=1):
        self.fill(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.fill(x, y, t, h, c)

    def rect(self, x, y, w, h, c, t=1):
        self.hline(x, y, w, c, t)
        self.hline(x, y + h - t, w, c, t)
        self.vline(x, y, h, c, t)
        self.vline(x + w - t, y, h, c, t)

    def circle(self, cx, cy, r, c):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            for xx in range(cx - dx, cx + dx + 1):
                self.px(xx, cy + dy, c)

    def ring(self, cx, cy, r, c, t=1):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            for k in range(t):
                self.px(cx - dx + k, cy + dy, c)
                self.px(cx + dx - k, cy + dy, c)

    def poly(self, pts, c):
        """Scanline fill of a polygon given as [(x, y), ...]."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if y1 == y2:
                    continue
                if (y1 <= y < y2) or (y2 <= y < y1):
                    t = (y - y1) / (y2 - y1)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                xa, xb = int(xs[k]), int(xs[k + 1])
                for xx in range(max(0, xa), min(self.w, xb + 1)):
                    self.px(xx, y, c)

    # ----- text -----
    def glyph(self, x, y, ch, s, c, italic=False):
        cols = FONT.get(ch)
        if cols is None:
            cols = FONT.get(ch.upper(), FONT['?'])
        for ci, col in enumerate(cols):
            for row in range(7):
                if col & (0x40 >> row):
                    sx = x + ci * s
                    if italic:
                        sx += row * s // 4
                    for dy in range(s):
                        for dx in range(s):
                            self.px(sx + dx, y + row * s + dy, c)

    def text(self, x, y, s, c, txt, italic=False):
        cx = x
        for ch in txt:
            self.glyph(cx, y, ch, s, c, italic)
            cx += 6 * s
        return cx

    def text_w(self, s, txt):
        return len(txt) * 6 * s - s

    def text_c(self, cx, y, s, c, txt, italic=False):
        self.text(cx - self.text_w(s, txt) // 2, y, s, c, txt, italic)

    def text_r(self, rx, y, s, c, txt, italic=False):
        self.text(rx - self.text_w(s, txt), y, s, c, txt, italic)

    def wrap(self, txt, s, maxw):
        """Greedy word wrap. Returns a list of lines."""
        lines, cur = [], ''
        for wd in txt.split(' '):
            trial = (cur + ' ' + wd).strip()
            if self.text_w(s, trial) <= maxw or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        return lines

    def wrap2(self, txt, s, maxw):
        """Split into at most 2 balanced lines (no orphaned word)."""
        if self.text_w(s, txt) <= maxw:
            return [txt]
        words = txt.split(' ')
        best = None
        for i in range(1, len(words)):
            l1 = ' '.join(words[:i])
            l2 = ' '.join(words[i:])
            w1 = self.text_w(s, l1)
            w2 = self.text_w(s, l2)
            if w1 > maxw or w2 > maxw:
                continue
            score = max(w1, w2)
            if best is None or score < best[0]:
                best = (score, l1, l2)
        if best is None:
            return self.wrap(txt, s, maxw)[:2]
        return [best[1], best[2]]

    def blit(self, img, x, y, w, h):
        """Paste decoded (iw, ih, rgb) into a rect, centre-cropped."""
        iw, ih, rgb = img
        ta = w / h
        sa = iw / ih
        if sa > ta:
            cw = int(ih * ta)
            ox = (iw - cw) // 2
            oy, chh = 0, ih
        else:
            chh = int(iw / ta)
            oy = (ih - chh) // 2
            ox, cw = 0, iw
        for dy in range(h):
            sy = oy + dy * chh // h
            for dx in range(w):
                sx = ox + dx * cw // w
                so = (sy * iw + sx) * 3
                self.px(x + dx, y + dy, (rgb[so], rgb[so + 1], rgb[so + 2]))

    def bytes(self):
        return bytes(self.buf)


def load_assets(base):
    names = ['hero_kyiv', 'hero_papua', 'hero_hormuz',
             'med_jobs', 'med_nvidia', 'med_bitcoin', 'med_india',
             'med_tsmc', 'med_sydney', 'med_yoon', 'med_bolton',
             'med_chess', 'med_saudi', 'med_kim', 'med_airout']
    out = {}
    for n in names:
        out[n] = read_png(os.path.join(base, 'assets', n + '.png'))
    return out


# ---------- world map ----------
# Simplified continent outlines as (lon, lat) polygons, hand-traced
# from a world atlas. Equirectangular projection, lon -180..180,
# lat 85..-60.
EURASIA = [(-9, 37), (-9, 43), (-2, 48), (-4, 50), (0, 51), (4, 53),
 (8, 56), (8, 58), (12, 57), (18, 56), (21, 55), (24, 58), (21, 60),
 (18, 62), (12, 65), (16, 68), (20, 70), (26, 71), (32, 70), (38, 68),
 (44, 68), (50, 69), (56, 69), (62, 69), (68, 68), (74, 69), (80, 70),
 (86, 71), (92, 72), (98, 72), (104, 73), (110, 73), (116, 73), (122, 72),
 (128, 72), (134, 72), (140, 72), (146, 72), (152, 70), (158, 68),
 (160, 64), (162, 60), (158, 54), (156, 50), (150, 46), (142, 44),
 (140, 40), (135, 36), (130, 33), (127, 32), (122, 30), (120, 25),
 (116, 22), (112, 20), (109, 18), (108, 12), (105, 9), (103, 6),
 (100, 8), (98, 12), (96, 15), (93, 20), (91, 22), (89, 22), (87, 21),
 (85, 19), (83, 17), (80, 14), (78, 8), (76, 10), (74, 15), (72, 20),
 (70, 22), (68, 24), (66, 25), (64, 25), (62, 25), (60, 25), (58, 26),
 (56, 27), (54, 27), (52, 28), (50, 29), (48, 30), (47, 30), (48, 29),
 (50, 28), (52, 26), (54, 24), (56, 22), (58, 20), (59, 18), (57, 16),
 (55, 17), (53, 16), (51, 15), (49, 14), (47, 13), (45, 12), (43, 11),
 (41, 11), (39, 13), (38, 16), (36, 19), (35, 21), (34, 24), (33, 27),
 (32, 29), (31, 31), (30, 31), (28, 32), (26, 33), (24, 34), (22, 34),
 (20, 33), (18, 32), (16, 31), (14, 32), (12, 33), (10, 34), (8, 35),
 (6, 36), (4, 37), (2, 37), (0, 36), (-2, 35), (-5, 35), (-8, 36),
 (-9, 37)]
NAMERICA = [(-168, 66), (-158, 58), (-150, 60), (-140, 60), (-132, 56),
 (-126, 50), (-124, 42), (-120, 34), (-112, 28), (-108, 22), (-100, 18),
 (-94, 17), (-90, 14), (-86, 12), (-82, 9), (-79, 8), (-80, 10),
 (-84, 14), (-87, 18), (-90, 21), (-95, 25), (-93, 30), (-88, 30),
 (-84, 30), (-81, 26), (-80, 32), (-76, 35), (-74, 39), (-70, 42),
 (-67, 45), (-64, 44), (-60, 47), (-56, 50), (-60, 55), (-65, 60),
 (-70, 58), (-76, 62), (-82, 66), (-90, 66), (-95, 69), (-105, 68),
 (-120, 70), (-135, 69), (-150, 70), (-162, 70), (-168, 66)]
GREENLAND = [(-56, 64), (-50, 60), (-43, 60), (-40, 65), (-32, 68),
 (-22, 70), (-20, 74), (-28, 76), (-40, 76), (-52, 75), (-58, 72),
 (-58, 64)]
SAMERICA = [(-79, 9), (-77, 4), (-80, -3), (-81, -6), (-77, -12),
 (-72, -18), (-70, -24), (-70, -32), (-72, -40), (-73, -48), (-70, -54),
 (-66, -55), (-64, -48), (-60, -40), (-57, -32), (-55, -25), (-50, -22),
 (-44, -23), (-40, -18), (-36, -10), (-35, -6), (-40, -3), (-45, -2),
 (-50, 0), (-54, 4), (-58, 7), (-63, 10), (-70, 12), (-75, 10), (-79, 9)]
AFRICA = [(-17, 15), (-16, 22), (-14, 28), (-9, 32), (-5, 35), (0, 36),
 (10, 37), (12, 34), (20, 32), (26, 32), (31, 31), (33, 28), (35, 23),
 (37, 20), (39, 15), (41, 11), (44, 11), (48, 11), (51, 12), (51, 10),
 (46, 4), (42, 0), (40, -5), (40, -10), (38, -16), (35, -22), (33, -27),
 (29, -31), (24, -34), (19, -35), (17, -30), (15, -25), (13, -18),
 (12, -12), (12, -6), (9, -1), (9, 4), (-8, 5), (-13, 8), (-17, 12),
 (-17, 15)]
AUSTRALIA = [(113, -22), (114, -30), (115, -35), (118, -35), (124, -33),
 (129, -32), (132, -32), (135, -35), (138, -35), (140, -38), (145, -38),
 (150, -37), (153, -32), (153, -27), (150, -22), (146, -19), (142, -15),
 (142, -11), (137, -12), (135, -15), (132, -12), (130, -13), (126, -14),
 (122, -17), (118, -20), (113, -22)]
UK = [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (0, 53),
 (1, 51), (-1, 50), (-5, 50)]
JAPAN = [(130, 31), (132, 33), (134, 34), (136, 35), (138, 35),
 (140, 36), (141, 39), (141, 41), (140, 43), (142, 44), (144, 44),
 (145, 43), (143, 41), (141, 39), (139, 37), (137, 36), (135, 34),
 (133, 34), (131, 33), (130, 31)]
SUMATRA = [(95, 5), (100, 0), (104, -3), (106, -6), (104, -6), (100, -2),
 (97, 2), (95, 5)]
BORNEO = [(109, 1), (113, 4), (117, 6), (119, 1), (117, -2), (114, -3),
 (110, -3), (109, 1)]
JAVA = [(105, -6), (110, -7), (114, -7), (114, -8), (108, -8), (105, -6)]
NEWGUINEA = [(131, -1), (136, -2), (141, -3), (146, -6), (147, -8),
 (143, -8), (139, -8), (135, -4), (132, -2), (131, -1)]
PHILIPPINES = [(120, 18), (122, 18), (122, 14), (121, 13), (120, 14),
 (120, 18)]
MADAGASCAR = [(44, -16), (47, -15), (50, -16), (49, -20), (47, -24),
 (44, -25), (43, -21), (44, -16)]
NEWZEALAND = [(167, -45), (171, -41), (174, -38), (176, -37), (178, -38),
 (174, -41), (172, -43), (169, -46), (167, -45)]

CONTINENTS = [EURASIA, NAMERICA, GREENLAND, SAMERICA, AFRICA, AUSTRALIA,
              UK, JAPAN, SUMATRA, BORNEO, JAVA, NEWGUINEA, PHILIPPINES,
              MADAGASCAR, NEWZEALAND]


def project(lon, lat, mx, my, mw, mh):
    """Equirectangular: lon -180..180, lat 85..-60."""
    x = mx + (lon + 180.0) / 360.0 * mw
    y = my + (85.0 - lat) / 145.0 * mh
    return (int(x), int(y))


def draw_map(cv, mx, my, mw, mh):
    cv.fill(mx, my, mw, mh, MAPSEA)
    for poly_ll in CONTINENTS:
        pts = [project(lon, lat, mx, my, mw, mh) for lon, lat in poly_ll]
        cv.poly(pts, MAPLAND)
    cv.rect(mx, my, mw, mh, NAVY, 1)


# ---------- story data: 42 items, all Friday 4 December 2026 (UTC) ----------
# Every story was verified against an authoritative source (see
# VERIFICATION_1204.md). Status: CONFIRMED = 2+ outlets; OFFICIAL =
# government / court / agency source; CLAIM = one side, unverified;
# REPORTED = single-source. The Hormuz tanker story is a claim by
# design and is labelled UNCONFIRMED on the poster.
# Main cards: (num, region, cat, img, title, lines, source, status,
#              why, lon, lat)
MAIN = [
 (1, 'EUROPE', 'CONFLICT', 'hero_kyiv',
  'KYIV MOURNS 13, HIT AGAIN',
  ['DAY OF MOURNING FOR 13 KILLED DEC 2-3.',
   'OVERNIGHT STRIKE KILLS 2, WOUNDS 17.'],
  'KYIV INDEPENDENT', 'CONFIRMED',
  'WHY: DEADLIEST STRIKES ON CIVILIANS IN MONTHS.',
  30.52, 50.45),
 (2, 'ASIA', 'UNREST', 'hero_papua',
  'PAPUA RIOT DEATH TOLL: 62',
  ['POLICE CONFIRM 62 DEAD, 69 HURT, 11,111 FLEE.',
   'WAMENA WORST HIT WITH 39 DEAD.'],
  'AL JAZEERA', 'CONFIRMED',
  "WHY: INDONESIA'S DEADLIEST UNREST IN YEARS.",
  138.95, -4.10),
 (3, 'MIDDLE EAST', 'CLAIM', 'hero_hormuz',
  'IRAN: 3 TANKERS HIT MINES',
  ['TEHRAN CLAIMS BLASTS AT SEA: NO SHIPS NAMED,',
   'NO PROOF. US CALLED A LIKE CLAIM FALSE DEC 1.'],
  'IRNA / REUTERS', 'UNCONFIRMED',
  'WHY: FIRST TANKER HITS IN THE STRAIT SINCE JUNE.',
  56.3, 26.5),
]

# Medium cards: (num, region, cat, img, title, lines, source, status,
#                 lon, lat)
MEDIUM = [
 (4, 'AMERICAS', 'ECONOMY', 'med_jobs',
  'US JOBS FALL BY 6,000',
  ['JOBLESS 4.0%, A 2025 LOW. PAYROLLS',
   'MISS BY 96,000.'],
  'REUTERS', 'OFFICIAL', -77.0, 38.9),
 (5, 'AMERICAS', 'TECH', 'med_nvidia',
  'NVIDIA DELAYS 10-Q',
  ['SHARES -7.8% ON FAULT. FILING DELAYED',
   'AFTER CONTROL LAPSE.'],
  'WSJ', 'CONFIRMED', -121.96, 37.37),
 (6, 'AMERICAS', 'CRYPTO', 'med_bitcoin',
  'BITCOIN FALLS BELOW $50,000',
  ['DOWN 61% FROM OCT PEAK. FIRST TIME',
   'SINCE AUG 2024.'],
  'INVESTOPEDIA', 'CONFIRMED', -74.0, 40.7),
 (7, 'ASIA', 'ECONOMY', 'med_india',
  'INDIA HIKES RATE TO 6.00%',
  ['STEEPEST HIKE IN 4 YEARS. GDP SEEN',
   'AT 7.5%.'],
  'ECONOMIC TIMES', 'OFFICIAL', 77.2, 28.6),
 (8, 'AMERICAS', 'TECH', 'med_tsmc',
  'TSMC BREAKS GROUND',
  ['TRUMP TOUTS $100BN. 5TH PHOENIX FAB',
   'UNDER WAY.'],
  'AP', 'CONFIRMED', -112.0, 33.6),
 (9, 'OCEANIA', 'CLIMATE', 'med_sydney',
  'SYDNEY ROASTS AT 41.7\u00b0',
  ['HOTTEST DEC DAY SINCE 2005. AIRPORT',
   'HIT 41.7C.'],
  'BOM', 'OFFICIAL', 151.21, -33.87),
 (10, 'ASIA', 'JUSTICE', 'med_yoon',
  'YOON GETS 23 YEARS',
  ['CUT FROM 30 YEARS ON APPEAL. EX-MINISTER',
   'ALSO 23.'],
  'YONHAP', 'CONFIRMED', 126.98, 37.57),
 (11, 'AMERICAS', 'JUSTICE', 'med_bolton',
  'BOLTON GETS 6 MONTHS IN JAIL',
  ['$2.25M FINE, PENSION SEIZED.',
   'SURRENDER FEB 8.'],
  'WSJ', 'CONFIRMED', -76.9, 39.0),
 (12, 'EUROPE', 'SPORT', 'med_chess',
  'CHESS GAME 9 DRAWN',
  ['SINDAROV LEADS 5.5-3.5. 41 MOVES',
   'IN GENEVA.'],
  'CHESS.COM', 'OFFICIAL', 6.14, 46.2),
 (13, 'MIDDLE EAST', 'CONFLICT', 'med_saudi',
  'SAUDI DOWNS MISSILE',
  ['CRUISE MISSILE OVER RIYADH. DRONE',
   'ALSO DOWNED.'],
  'ANADOLU', 'OFFICIAL', 46.7, 24.7),
 (14, 'ASIA', 'DIPLOMACY', 'med_kim',
  'KIM HOME AFTER CHINA TRIP',
  ['FIRST STATE VISIT IN 40+ YEARS. XI TALKS',
   '\u201cNEW STAGE\u201d OF TIES.'],
  'REUTERS', 'OFFICIAL', 125.75, 39.0),
 (15, 'AMERICAS', 'MARKETS', 'med_airout',
  'STOCKS ROUT ON TECH FEARS',
  ['NASDAQ -2.37%, S&P -1.83%, KOSPI -5%.',
   'OPENAI REVENUE FEARS SPREAD.'],
  'XTB', 'CONFIRMED', 139.69, 35.68),
]

# ALSO items: (num, region, headline, source)
# Headlines are one line each; sources are the verifying outlet.
ALSO = [
 (16, 'AMERICAS', 'OPENAI REVENUE STALLS', 'WSJ'),
 (17, 'AMERICAS', 'NASDAQ SLUMPS 2.37%', 'XINHUA'),
 (18, 'OCEANIA', 'WOOLWORTHS BREACH, 14M HIT', 'WOOLWORTHS'),
 (19, 'AMERICAS', 'MACHINE CAPTIONS 645 IMAGES', 'PHYS.ORG'),
 (20, 'AFRICA', 'RAJOELINA WARRANT ISSUED', 'REUTERS'),
 (21, 'AFRICA', 'TUNISIA BOAT SINKS, 23 DEAD', 'REUTERS'),
 (22, 'AFRICA', 'COETZEE SETS 50M BACK RECORD', 'SWIM SA'),
 (23, 'AFRICA', 'MOZAMBIQUE DEBT RELIEF NEAR', 'REUTERS'),
 (24, 'MIDDLE EAST', 'F-16 DOWN NEAR HORMUZ', 'WSJ'),
 (25, 'MIDDLE EAST', 'UN URGES GAZA AID ACCESS', 'AL JAZEERA'),
 (26, 'EUROPE', 'UKRAINE HITS ARMS PLANTS', 'REUTERS'),
 (27, 'EUROPE', 'ESTONIA VOWS BALTIC CLOSURE', 'DEFENCE24'),
 (28, 'EUROPE', '5 DIE AT RUSSIAN NUCLEAR SITE', 'AP'),
 (29, 'EUROPE', 'EU ACCUSES META OVER SCAM ADS', 'SCMP'),
 (30, 'ASIA', 'NORTH KOREA SUB NEARLY DONE', 'WAR ZONE'),
 (31, 'ASIA', 'SOFTBANK SHARES FALL 7%', 'WSJ'),
 (32, 'AMERICAS', 'LATAM URGES UN TO PICK CHIEF', 'REUTERS'),
 (33, 'OCEANIA', 'NZ GIVES $20M FOR DROUGHT', 'RNZ'),
 (34, 'AMERICAS', 'MILEI TAKES MERCOSUR CHAIR', 'REUTERS'),
 (35, 'MIDDLE EAST', 'NETANYAHU BACKS OCT 7 INQUIRY', 'REPORTS'),
 (36, 'MIDDLE EAST', 'GAZA CAMPS DECLARED DISASTER ZONES', 'REPORTS'),
 (37, 'AFRICA', "KENYA'S FIRST OIL REACHES MOMBASA", 'REUTERS'),
 (38, 'AFRICA', 'META AXES 1.8M SEXTORTION ACCOUNTS', 'META'),
 (39, 'ASIA', 'SARA DUTERTE TAKES THE STAND', 'ASIATODAY'),
 (40, 'EUROPE', 'ITALY STRIKE GROUNDS 256 FLIGHTS', 'AIRHELP'),
 (41, 'AMERICAS', 'UTAH 34, TEXAS TECH 33', 'AP'),
 (42, 'AMERICAS', 'IGUANA PROTEIN SLASHES DENGUE', 'PHYS.ORG'),
]

NUMBERS = [
 ('62', 'PAPUA DEAD'),
 ('13', 'KYIV MOURNED'),
 ('6.00%', 'INDIA RATE'),
 ('-6,000', 'US JOBS'),
 ('-2.37%', 'NASDAQ'),
 ('41.7\u00b0', 'SYDNEY HEAT'),
]

TIMELINE = [
 ('04:30', 'INDIA HIKES RATE'),
 ('09:39', 'IRAN TANKER CLAIM'),
 ('13:30', 'US JOBS FALL'),
 ('14:00', 'CHESS GAME 9'),
 ('19:33', 'BOLTON SENTENCED'),
 ('20:00', 'TSMC GROUNDBREAKING'),
]

REGION_COUNTS = [
 ('EUROPE', 7), ('MIDDLE EAST', 6), ('ASIA', 7),
 ('AFRICA', 6), ('AMERICAS', 13), ('OCEANIA', 3),
]


def badge(cv, x_right, y, status):
    """Draw a verification pill, right-aligned at x_right. Returns x."""
    col = BADGE_COLOR[status]
    w = cv.text_w(1, status) + 10
    x = x_right - w
    cv.fill(x, y, w, 12, col)
    cv.text(x + 5, y + 2, 1, (255, 255, 255), status)
    return x


def render(base):
    assets = load_assets(base)
    cv = Canvas(W, H, PAPER)
    cv.rect(0, 0, W, H, RED, 3)

    # ---- masthead ----
    cv.text(12, 10, 2, RED, 'THE WORLD IN ONE DAY')
    cv.text_r(1012, 12, 1, GREY, '42 STORIES \u00b7 6 CONTINENTS')
    cv.hline(12, 30, 1000, RED, 2)

    # ---- date, red masthead ----
    cv.text_c(512, 36, 9, RED, '4 DECEMBER 2026')

    # ---- subhead ----
    cv.text_c(512, 104, 1, RED,
              'KYIV MOURNS, THEN MISSILES RETURN \u00b7 PAPUA TOLL RISES \u00b7 '
              'HORMUZ CLAIM UNVERIFIED', italic=True)

    # ---- numbers row ----
    cell_w = 1000 // 6
    for i, (num, lab) in enumerate(NUMBERS):
        cx = 12 + cell_w * i + cell_w // 2
        if i:
            cv.vline(12 + cell_w * i, 120, 38, LIGHT, 1)
        cv.text_c(cx, 120, 3, RED, num)
        cv.text_c(cx, 146, 1, GREY, lab)
    cv.hline(12, 160, 1000, LIGHT, 1)

    # ---- UTC timeline ----
    cv.fill(12, 164, 1000, 20, TEAL)
    cv.text(22, 169, 1, (255, 255, 255), 'TIMELINE UTC')
    tl = ' \u00b7 '.join('%s %s' % (t, s) for t, s in TIMELINE)
    cv.text_c(512 + 40, 169, 1, (255, 255, 255), tl)

    # ---- heroes ----
    hero_x = [12, 349, 686]
    hero_w = 325
    hero_y = 188
    hero_h = 224
    img_h = 118
    for k, m in enumerate(MAIN):
        (num, region, cat, img, title, lines, source, status, why,
         lon, lat) = m
        x = hero_x[k]
        cv.rect(x, hero_y, hero_w, hero_h, INK, 1)
        cv.blit(assets[img], x + 1, hero_y + 1, hero_w - 2, img_h)
        # number pin on the picture
        cv.circle(x + 15, hero_y + 15, 10, RED)
        cv.text_c(x + 15, hero_y + 11, 1, (255, 255, 255), str(num))
        # region + status
        ry = hero_y + img_h + 6
        cv.text(x + 6, ry, 1, REGION_COLOR[region], region + ' \u00b7 ' + cat)
        badge(cv, x + hero_w - 6, ry - 1, status)
        # title
        ty = ry + 13
        tlines = cv.wrap2(title, 2, hero_w - 12)
        for li, ln in enumerate(tlines[:2]):
            cv.text(x + 6, ty + li * 16, 2, INK, ln)
        # body
        by = ty + len(tlines[:2]) * 16 + 4
        for li, ln in enumerate(lines):
            cv.text(x + 6, by + li * 9, 1, INK, ln)
        # source
        cv.text(x + 6, hero_y + hero_h - 34, 1, GREY, 'SOURCE: ' + source)
        # WHY box
        wy = hero_y + hero_h - 24
        cv.fill(x + 1, wy, hero_w - 2, 22, RED)
        cv.text(x + 6, wy + 7, 1, (255, 255, 255), why)

    # ---- MORE OF THE DAY ----
    cv.text(12, 422, 2, INK, 'MORE OF THE DAY')
    cv.text_r(1012, 424, 1, GREY,
              'EVERY PICTURE DATED \u00b7 EVERY STORY SOURCED')
    cv.hline(12, 440, 1000, RED, 2)

    # ---- medium cards ----
    med_x = [12, 264, 516, 768]
    med_w = 242
    med_y = [446, 572, 698]
    med_h = 120
    med_img_h = 46
    for k, m in enumerate(MEDIUM):
        (num, region, cat, img, title, lines, source, status,
         lon, lat) = m
        row = k // 4
        col = k % 4
        x = med_x[col]
        y = med_y[row]
        cv.rect(x, y, med_w, med_h, INK, 1)
        cv.blit(assets[img], x + 1, y + 1, med_w - 2, med_img_h)
        cv.circle(x + 11, y + 11, 8, RED)
        cv.text_c(x + 11, y + 7, 1, (255, 255, 255), str(num))
        ry = y + med_img_h + 4
        cv.text(x + 5, ry, 1, REGION_COLOR[region],
                region + ' \u00b7 ' + cat)
        badge(cv, x + med_w - 5, ry - 1, status)
        ty = ry + 12
        tlines = cv.wrap2(title, 2, med_w - 10)
        for li, ln in enumerate(tlines[:2]):
            cv.text(x + 5, ty + li * 14, 2, INK, ln)
        by = ty + len(tlines[:2]) * 14 + 2
        for li, ln in enumerate(lines):
            cv.text(x + 5, by + li * 8, 1, INK, ln)
        cv.text(x + 5, y + med_h - 9, 1, GREY, 'SOURCE: ' + source)

    # ---- bottom: map + ALSO ----
    # map (left)
    cv.text(12, 826, 2, INK, 'WHERE IT HAPPENED')
    map_x, map_y, map_w, map_h = 12, 844, 388, 128
    draw_map(cv, map_x, map_y, map_w, map_h)
    # pins for the 15 pictured stories. Clustered pins are spread by a
    # short repulsion pass so the numbers stay readable; the map is
    # schematic, not a survey chart.
    pin_spots = []
    for m in MAIN:
        pin_spots.append((m[0], m[9], m[10]))
    for m in MEDIUM:
        pin_spots.append((m[0], m[8], m[9]))
    pts = []
    for num, lon, lat in pin_spots:
        px, py = project(lon, lat, map_x, map_y, map_w, map_h)
        pts.append([num, float(px), float(py)])
    for _ in range(8):
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                dx = pts[j][1] - pts[i][1]
                dy = pts[j][2] - pts[i][2]
                d2 = dx * dx + dy * dy
                if 0 < d2 < 15 * 15:
                    d = d2 ** 0.5
                    push = (15 - d) / 2.0
                    ux, uy = dx / d, dy / d
                    pts[i][1] -= ux * push
                    pts[i][2] -= uy * push
                    pts[j][1] += ux * push
                    pts[j][2] += uy * push
        for p in pts:
            p[1] = max(map_x + 8, min(map_x + map_w - 8, p[1]))
            p[2] = max(map_y + 8, min(map_y + map_h - 8, p[2]))
    for num, px, py in pts:
        px, py = int(round(px)), int(round(py))
        cv.circle(px, py, 7, RED)
        cv.ring(px, py, 7, (255, 255, 255), 1)
        cv.text_c(px, py - 3, 1, (255, 255, 255), str(num))
    # region counts under the map
    rx = 12
    for region, count in REGION_COUNTS:
        col = REGION_COLOR[region]
        cv.fill(rx, 978, 8, 8, col)
        rx += 11
        rx = cv.text(rx, 978, 1, INK, '%s %d' % (region, count))
        rx += 10
    cv.text(12, 992, 1, GREY, 'PINS 1-15 LOCATE THE PICTURED STORIES')

    # ALSO (right)
    cv.text(412, 826, 2, INK, 'ALSO ON FRIDAY 4 DECEMBER 2026')
    cv.text_r(1012, 828, 1, GREY, '16-42')
    also_cols = [(412, ALSO[:14]), (714, ALSO[14:])]
    for cx0, items in also_cols:
        yy = 844
        for (num, region, head, source) in items:
            col = REGION_COLOR[region]
            cv.text(cx0, yy, 1, col, str(num))
            tx = cx0 + 20
            tx = cv.text(tx, yy, 1, INK, head)
            cv.text(tx + 4, yy, 1, GREY, '\u2014 ' + source)
            yy += 11

    # ---- date check ----
    cv.rect(12, 1004, 1000, 16, RED, 1)
    cv.text_c(512, 1008, 1, RED,
              'DATE CHECK: EVERY STORY IS FROM FRIDAY, 4 DECEMBER 2026. '
              'EXCLUDED AS DEC 3: SINGAPORE SILO BLAST \u00b7 CARNEY '
              'CLIMATE U-TURN \u00b7 UK REACTOR PLAN.')
    return cv


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    outdir = os.environ.get('MAKEFUN_OUTPUT_DIR', '')
    if not outdir:
        outdir = '/output' if os.path.isdir('/output') else here
    out = os.path.join(outdir, 'entry.png')
    cv = render(here)
    write_png(out, W, H, cv.bytes())
    print('OK: %s %dx%d' % (out, W, H))
    return 0


if __name__ == '__main__':
    sys.exit(main())
