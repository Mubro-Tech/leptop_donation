"""Drawing helpers (Pillow). Everything is drawn at SS x resolution, then downscaled for smooth edges."""
import math
import os
import re

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 720, 1280, 25
SS = int(os.environ.get("LF_SS", "2"))

_FONT_PATHS = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
FB = next((p for p in _FONT_PATHS if os.path.exists(p)), None)
_fc = {}


def font(sz):
    k = int(sz * SS)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FB, k) if FB else ImageFont.load_default()
    return _fc[k]


BG_TOP = (222, 242, 236)
FLOOR = (120, 160, 150)
INK = (22, 36, 48)
NAVY = (20, 40, 54)
TEAL = (24, 138, 140)
TEAL_D = (16, 98, 104)
SKIN = (246, 208, 170)
CAP = (226, 74, 66)
PANTS = (44, 58, 92)
YEL = (255, 200, 40)
WHITE = (255, 255, 255)
GREEN = (30, 150, 100)
SOFT = (170, 210, 200)
GOLD, SILVER, BRONZE = (255, 200, 40), (190, 198, 206), (205, 127, 50)


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def ease_back(x):
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def S(v):
    return int(round(v * SS))


def new_canvas():
    img = Image.new("RGB", (W * SS, H * SS), BG_TOP)
    d = ImageDraw.Draw(img)
    d.rectangle([0, S(840), W * SS, H * SS], fill=FLOOR)
    d.rectangle([0, S(840), W * SS, S(848)], fill=(98, 138, 128))
    return img, d


def finish(img):
    return img.resize((W, H), Image.LANCZOS)


def text_c(d, cx, cy, s, sz, fill=WHITE, stroke=0, anchor="mm"):
    d.text((S(cx), S(cy)), s, font=font(sz), fill=fill, anchor=anchor,
           stroke_width=S(stroke), stroke_fill=INK)


def rrect(d, x0, y0, x1, y1, r, fill, outline=None, w=0):
    d.rounded_rectangle([S(x0), S(y0), S(x1), S(y1)], radius=S(max(r, 0.5)), fill=fill,
                        outline=outline, width=S(w))


def circle(d, cx, cy, r, fill, outline=None, w=0):
    d.ellipse([S(cx - r), S(cy - r), S(cx + r), S(cy + r)], fill=fill, outline=outline, width=S(w))


def thick_line(d, p0, p1, w, fill):
    d.line([S(p0[0]), S(p0[1]), S(p1[0]), S(p1[1])], fill=fill, width=S(w))
    circle(d, p0[0], p0[1], w / 2, fill)
    circle(d, p1[0], p1[1], w / 2, fill)


# ------------------------------------------------------------ rich text
def _wrap(d, words, fnt, maxw):
    lines, cur = [], []
    for w in words:
        if cur and d.textlength(" ".join(cur + [w]), font=fnt) / SS > maxw:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)
    return lines


def draw_rich(d, text, cx, cy, maxw, size, hl, fill=WHITE, hl_fill=YEL, stroke=0, min_size=26, max_lines=3):
    """Centered, wrapped text; words for which hl(word) is true are drawn in hl_fill."""
    words = text.split()
    sz = size
    while True:
        fnt = font(sz)
        lines = _wrap(d, words, fnt, maxw)
        if len(lines) <= max_lines or sz <= min_size:
            break
        sz -= 2
    lh = sz * 1.22
    y0 = cy - (len(lines) - 1) * lh / 2
    space = d.textlength(" ", font=fnt) / SS
    for i, lw in enumerate(lines):
        total = d.textlength(" ".join(lw), font=fnt) / SS
        x = cx - total / 2
        for w in lw:
            d.text((S(x), S(y0 + i * lh)), w, font=fnt, fill=hl_fill if hl(w) else fill, anchor="lm",
                   stroke_width=S(stroke), stroke_fill=INK)
            x += d.textlength(w, font=fnt) / SS + space
    return len(lines)


def make_hl(names):
    low = {n.lower() for n in names}

    def hl(w):
        if any(ch.isdigit() for ch in w):
            return True
        return re.sub(r"[^\w]", "", w).lower() in low

    return hl


# ------------------------------------------------------------ header
def draw_header(d, running, target, day, total_days):
    text_c(d, W / 2, 26, "#LaptopFund", 18, INK)
    text_c(d, W / 2, 76, f"DAY {day}/{total_days}", 62, YEL, stroke=5)
    rrect(d, 40, 126, W - 40, 148, 11, WHITE, INK, 3)
    frac = max(0.0, min(1.0, running / target)) if target else 0
    if frac > 0:
        rrect(d, 43, 129, 43 + max(14, (W - 86) * frac), 145, 8, GREEN)
    from .data import fmt_amt
    text_c(d, W / 2, 170, f"Rs {fmt_amt(running)} / Rs {fmt_amt(target)}", 20, INK)


# ------------------------------------------------------------ laptop meter
def draw_laptop(d, cx, base, fill_frac, pulse=0.0):
    s = 1.0 + 0.05 * pulse
    w, h = 190 * s, 120 * s
    x0, x1 = cx - w / 2, cx + w / 2
    y1 = base - 18
    y0 = y1 - h
    rrect(d, x0 + 12, y0, x1 - 12, y1, 10, (40, 52, 66), INK, 4)
    sx0, sy0, sx1, sy1 = x0 + 22, y0 + 10, x1 - 22, y1 - 10
    rrect(d, sx0, sy0, sx1, sy1, 4, (28, 38, 50))
    fh = (sy1 - sy0) * max(0.0, min(1.0, fill_frac))
    if fh > 1:
        rrect(d, sx0, sy1 - fh, sx1, sy1, 4, (60, 200, 140))
    rrect(d, x0 - 8, y1, x1 + 8, y1 + 16, 8, (170, 178, 186), INK, 3)
    rrect(d, cx - 78, base + 20, cx + 78, base + 54, 14, WHITE, INK, 3)
    text_c(d, cx, base + 37, "LAPTOP FUND", 18, INK)


# ------------------------------------------------------------ character
def draw_char(d, cx, base, expr="happy", arm_r=20, arm_l=-8, bob=0, talk=False, t=0.0):
    y = base + bob
    d.ellipse([S(cx - 80), S(base - 10), S(cx + 80), S(base + 12)], fill=(96, 132, 124))
    for dx in (-26, 26):
        rrect(d, cx + dx - 17, y - 150, cx + dx + 17, y - 18, 8, PANTS)
        rrect(d, cx + dx - 24, y - 24, cx + dx + 22, y - 2, 10, WHITE, INK, 3)
    rrect(d, cx - 70, y - 330, cx + 70, y - 135, 40, TEAL, INK, 4)
    rrect(d, cx - 36, y - 215, cx + 36, y - 170, 12, TEAL_D)
    thick_line(d, (cx - 14, y - 320), (cx - 14, y - 280), 4, WHITE)
    thick_line(d, (cx + 14, y - 320), (cx + 14, y - 280), 4, WHITE)
    sh_l, sh_r, arm = (cx - 66, y - 305), (cx + 66, y - 305), 130
    hl = (sh_l[0] + arm * math.sin(math.radians(arm_l)), sh_l[1] + arm * math.cos(math.radians(arm_l)))
    hr = (sh_r[0] + arm * math.sin(math.radians(arm_r)), sh_r[1] + arm * math.cos(math.radians(arm_r)))
    thick_line(d, sh_l, hl, 30, TEAL)
    thick_line(d, sh_r, hr, 30, TEAL)
    circle(d, hl[0], hl[1], 17, SKIN, INK, 3)
    circle(d, hr[0], hr[1], 17, SKIN, INK, 3)
    hy = y - 395
    circle(d, cx, hy, 78, SKIN, INK, 4)
    circle(d, cx - 78, hy + 6, 14, SKIN, INK, 3)
    circle(d, cx + 78, hy + 6, 14, SKIN, INK, 3)
    d.pieslice([S(cx - 80), S(hy - 84), S(cx + 80), S(hy + 76)], 180, 360, fill=CAP, outline=INK, width=S(4))
    rrect(d, cx - 8, hy - 18, cx + 98, hy - 2, 8, CAP, INK, 3)
    circle(d, cx, hy - 84, 8, WHITE, INK, 2)
    blink = ((int(t * 25) + 40) % 90) in (0, 1, 2)
    for ex in (-28, 28):
        if blink:
            thick_line(d, (cx + ex - 12, hy + 12), (cx + ex + 12, hy + 12), 5, INK)
        else:
            circle(d, cx + ex, hy + 12, 17, WHITE, INK, 3)
            off = 4 if expr == "think" else 0
            circle(d, cx + ex + off, hy + 12 - (5 if expr == "think" else 0), 8, INK)
    if expr == "worry":
        thick_line(d, (cx - 46, hy - 18), (cx - 14, hy - 8), 5, INK)
        thick_line(d, (cx + 46, hy - 18), (cx + 14, hy - 8), 5, INK)
    elif expr == "think":
        thick_line(d, (cx - 46, hy - 10), (cx - 14, hy - 12), 5, INK)
        thick_line(d, (cx + 46, hy - 24), (cx + 14, hy - 14), 5, INK)
    else:
        thick_line(d, (cx - 46, hy - 14), (cx - 14, hy - 18), 5, INK)
        thick_line(d, (cx + 46, hy - 14), (cx + 14, hy - 18), 5, INK)
    my = hy + 52
    open_amt = abs(math.sin(t * 14)) if talk else 0
    if expr in ("happy", "cheer"):
        if talk and open_amt > 0.4:
            d.pieslice([S(cx - 24), S(my - 18), S(cx + 24), S(my + 20 + 10 * open_amt)], 0, 180,
                       fill=(150, 40, 50), outline=INK, width=S(3))
        else:
            d.arc([S(cx - 26), S(my - 22), S(cx + 26), S(my + 16)], 20, 160, fill=INK, width=S(5))
    elif expr == "worry":
        d.arc([S(cx - 22), S(my - 2), S(cx + 22), S(my + 28)], 200, 340, fill=INK, width=S(5))
    else:
        if talk and open_amt > 0.5:
            d.ellipse([S(cx - 12), S(my - 8), S(cx + 12), S(my + 8 + 8 * open_amt)],
                      fill=(150, 40, 50), outline=INK, width=S(3))
        else:
            thick_line(d, (cx - 14, my + 2), (cx + 14, my + 2), 5, INK)
