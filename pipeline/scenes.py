"""Scenes: one visual per script role, timed to the voice length of its line."""
import math
import os

from PIL import Image

from .data import ANON, fmt_amt
from .draw import (BG_TOP, BRONZE, GOLD, GREEN, INK, NAVY, SILVER, SOFT, W, WHITE, YEL, S, SS, font,
                   circle, draw_char, draw_header, draw_laptop, draw_rich, ease_back, ease_out,
                   finish, make_hl, new_canvas, rrect, text_c, thick_line)

ZONE = 245      # top of the card area (below header + CTA strip)
GAP = 0.35      # pause between lines


class Context:
    def __init__(self, cfg, st, lines, voice, hook_type, base):
        self.cfg, self.st, self.hook_type = cfg, st, hook_type
        day = st["today"]
        self.day = day["day"]
        self.total_days = cfg["total_days"]
        self.target = cfg["laptop_target"]
        self.goal = day["today_goal"]
        self.received, self.running, self.prev_running = st["received"], st["running"], st["prev_running"]
        consented = sorted([x for x in day["donors"] if x["consent"]], key=lambda x: (-x["amount"], x["first_name"]))
        self.top, self.rest = consented[:3], consented[3:]
        self.anon = [x for x in day["donors"] if not x["consent"]]
        chips = [x["first_name"] for x in self.rest] + ([ANON] if self.anon else [])
        if len(chips) > 8:
            chips = chips[:7] + [f"+{len(chips) - 7} aur"]
        self.chips = chips
        self.hl = make_hl([x["first_name"] for x in consented])
        qr = os.path.join(base, "assets", "qr.png")
        self.qr = Image.open(qr).convert("RGB") if os.path.exists(qr) else None

        self.tl, t = [], 0.3
        for ln, v in zip(lines, voice):
            self.tl.append({**ln, "start": t, "end": t + v["dur"], "dur": v["dur"]})
            t += v["dur"] + GAP
        self.total = t + 0.3

    # ---- timeline helpers
    def at(self, t):
        idx = 0
        for i, ln in enumerate(self.tl):
            if t >= ln["start"]:
                idx = i
        ln = self.tl[idx]
        return ln, max(0.0, t - ln["start"])

    def line(self, role):
        return next((l for l in self.tl if l["role"] == role), None)

    def display_running(self, t):
        res = self.line("result")
        if res is None:
            return self.running
        if t < res["start"]:
            return self.prev_running
        p = min(1.0, (t - res["start"]) / max(0.5, res["dur"] * 0.7))
        return self.prev_running + (self.running - self.prev_running) * ease_out(p)

    def shown_running(self, t):
        r = self.display_running(t)
        return r if abs(r - self.running) < 1e-6 else float(int(r))

    def thanks_times(self, ln):
        n = len(self.top)
        step = min(0.9, max(0.35, (ln["dur"] - 0.8) / max(1, n))) if n else 0
        cards = [ln["start"] + 0.3 + k * step for k in range(n)]
        base = (cards[-1] + step) if n else ln["start"] + 0.3
        chips = [min(ln["start"] + ln["dur"] - 0.2, base + j * 0.12) for j in range(len(self.chips))]
        return cards, chips

    def ding_times(self):
        out = []
        res = self.line("result")
        if res and self.received > 0:
            out.append(res["start"] + 0.2)
        th = self.line("thanks")
        if th:
            out += [c + 0.05 for c in self.thanks_times(th)[0]]
        return out


def card(d, cx, cy, w, h, sc, fill=NAVY, outline=YEL, ow=4, r=26):
    if sc > 0.02:
        rrect(d, cx - w * sc / 2, cy - h * sc / 2, cx + w * sc / 2, cy + h * sc / 2, r * sc, fill, outline, ow)


# ------------------------------------------------------------ scenes
def scene_hook(d, ctx, ln, tl, t):
    sc = ease_back(tl / 0.45)
    card(d, W / 2, ZONE + 115, 600, 230, sc)
    if sc > 0.92:
        size = 40 if len(ln["roman"]) < 70 else 34
        draw_rich(d, ln["roman"], W / 2, ZONE + 115, 530, size, ctx.hl, max_lines=4, min_size=28)


def scene_result(d, ctx, ln, tl, t):
    sc = ease_back(tl / 0.4)
    card(d, W / 2, ZONE + 105, 580, 210, sc)
    if sc > 0.92:
        text_c(d, W / 2, ZONE + 45, "KAL AAYE", 22, SOFT)
        p = min(1.0, tl / (0.7 * ln["dur"]))
        shown = fmt_amt(ctx.received) if p >= 1 else str(int(ctx.received * ease_out(p)))
        text_c(d, W / 2, ZONE + 112, f"Rs {shown}", 66, YEL)
        text_c(d, W / 2, ZONE + 172, f"Ab tak: Rs {fmt_amt(ctx.shown_running(t))}", 24, WHITE)
    if ctx.received > 0:
        for i in range(16):
            a = tl - 0.15 - i * 0.08
            if 0 <= a < 1.3:
                x, y = 70 + (i * 97) % 580, ZONE - 30 + a / 1.3 * 330
                circle(d, x, y, 10, YEL, INK, 2)
                circle(d, x, y, 5, (255, 226, 120))


def scene_thanks(d, ctx, ln, tl, t):
    cards, chip_times = ctx.thanks_times(ln)
    if not ctx.top:
        sc = ease_back(tl / 0.4)
        card(d, W / 2, ZONE + 90, 560, 170, sc)
        if sc > 0.92:
            text_c(d, W / 2, ZONE + 62, "SHUKRIYA", 54, YEL)
            if ctx.anon:
                text_c(d, W / 2, ZONE + 122, f"Anonymous  +Rs {fmt_amt(sum(x['amount'] for x in ctx.anon))}", 24, WHITE)
            else:
                text_c(d, W / 2, ZONE + 122, "aap sab ka saath", 24, SOFT)
        return
    medals = [GOLD, SILVER, BRONZE]
    for k, x in enumerate(ctx.top):
        age = t - cards[k]
        if age < 0:
            continue
        off = -(1 - ease_back(age / 0.35)) * 700
        x0, y0 = 60 + off, ZONE + k * 88
        rrect(d, x0, y0, x0 + 600, y0 + 78, 22, WHITE, medals[k], 5)
        circle(d, x0 + 44, y0 + 39, 24, medals[k], INK, 3)
        text_c(d, x0 + 44, y0 + 39, str(k + 1), 28, INK)
        d.text((S(x0 + 88), S(y0 + 39)), x["first_name"], font=font(30), fill=INK, anchor="lm")
        rrect(d, x0 + 600 - 200, y0 + 17, x0 + 600 - 20, y0 + 61, 22, GREEN)
        text_c(d, x0 + 600 - 110, y0 + 39, f"+Rs {fmt_amt(x['amount'])}", 24, WHITE)
    for j, name in enumerate(ctx.chips):
        if t < chip_times[j]:
            continue
        age = t - chip_times[j]
        sc = ease_back(age / 0.25)
        cx = 516 + (j % 2) * 126
        cy = 590 + (j // 2) * 46
        label = name if len(name) <= 11 else name[:10] + "."
        if sc > 0.02:
            rrect(d, cx - 60 * sc, cy - 19 * sc, cx + 60 * sc, cy + 19 * sc, 19 * sc, WHITE, INK, 3)
            if sc > 0.9:
                text_c(d, cx, cy, label, 17, INK)


def scene_purpose(d, ctx, ln, tl, t):
    sc = ease_back(tl / 0.4)
    card(d, W / 2, ZONE + 90, 580, 180, sc)
    if sc > 0.92:
        text_c(d, W / 2, ZONE + 68, "KAAM KA LAPTOP", 44, WHITE)
        text_c(d, W / 2, ZONE + 125, "online kaam ki shuruaat", 24, YEL)


def scene_goal(d, ctx, ln, tl, t):
    sc = ease_back(tl / 0.4)
    card(d, W / 2, ZONE + 95, 520, 190, sc)
    if sc > 0.92:
        text_c(d, W / 2, ZONE + 45, "AAJ KA GOAL", 24, SOFT)
        text_c(d, W / 2, ZONE + 108, f"Rs {fmt_amt(ctx.goal)}", 66, YEL)
        text_c(d, W / 2, ZONE + 162, ctx.cfg["currency"], 18, SOFT)


def scene_ask(d, ctx, ln, tl, t, img):
    sc = ease_back(tl / 0.5)
    cx, cy = W / 2, 385
    card(d, cx, cy, 400, 310, sc, fill=WHITE, ow=6, r=28)
    if sc <= 0.92:
        return
    if ctx.qr is not None:
        size = S(190)
        q = ctx.qr.resize((size, size), Image.NEAREST)
        img.paste(q, (S(cx) - size // 2, S(cy - 135)))
        py = cy + 82
    else:
        x0, y0, x1, y1 = cx - 130, cy - 125, cx + 130, cy + 20
        for i in range(0, 260, 26):
            for yy in (y0, y1):
                d.line([S(x0 + i), S(yy), S(x0 + i + 13), S(yy)], fill=INK, width=S(3))
        for i in range(0, 145, 24):
            for xx in (x0, x1):
                d.line([S(xx), S(y0 + i), S(xx), S(min(y1, y0 + i + 12))], fill=INK, width=S(3))
        for k, s in enumerate(("YAHAN APNA", "PAYMENT QR", "LAGAYEN")):
            text_c(d, cx, cy - 92 + 30 * k, s, 26, INK)
        py = cy + 82
    rrect(d, cx - 150, py - 22, cx + 150, py + 22, 22, YEL, INK, 3)
    text_c(d, cx, py, "SCAN KARO - Rs 10 BHEJO", 18, INK)


def scene_teaser(d, ctx, ln, tl, t):
    sc = ease_back(tl / 0.4)
    card(d, W / 2, ZONE + 95, 580, 190, sc)
    if sc > 0.92:
        x, y = W / 2 - 215, ZONE + 95
        rrect(d, x - 55, y - 60, x + 55, y + 62, 14, WHITE, INK, 3)
        rrect(d, x - 55, y - 60, x + 55, y - 22, 14, (226, 74, 66), INK, 3)
        text_c(d, x, y + 22, str(min(ctx.day + 1, ctx.total_days)), 56, INK)
        text_c(d, W / 2 + 70, ZONE + 70, "KAL MILTE HAIN", 38, WHITE)
        text_c(d, W / 2 + 70, ZONE + 125, f"Day {min(ctx.day + 1, ctx.total_days)}/{ctx.total_days}", 30, YEL)


# ------------------------------------------------------------ frame
def pose(ctx, ln, t):
    role, ht = ln["role"], ctx.hook_type
    if role == "hook":
        if ht in ("zero", "slow"):
            return "worry", 14
        if ht == "countdown":
            return "think", 14
        return "cheer", 80 + 10 * math.sin(t * 7)
    if role == "result":
        return ("cheer", 80 + 8 * math.sin(t * 7)) if ctx.received > 0 else ("neutral", 14)
    if role == "thanks":
        return "cheer", 85 + 8 * math.sin(t * 7)
    if role == "purpose":
        return "think", 12
    if role == "goal":
        return "happy", 40 + 10 * math.sin(t * 5)
    return "happy", 60 + 14 * math.sin(t * 8)


def draw_frame(t, ctx):
    img, d = new_canvas()
    ln, tl = ctx.at(t)
    role = ln["role"]
    speaking = ln["start"] <= t < ln["end"]
    run = ctx.shown_running(t)
    draw_header(d, run, ctx.target, ctx.day, ctx.total_days)

    strip = ctx.cfg.get("cta_strip", "")
    if strip and t >= 3.0 and role != "ask":
        rrect(d, 120, 192, W - 120, 224, 16, NAVY)
        text_c(d, W / 2, 208, strip, 17, WHITE)

    expr, arm = pose(ctx, ln, t)
    draw_char(d, 250, 1010, expr=expr, arm_r=arm, bob=6 * math.sin(t * 3.2), talk=speaking, t=t)
    pulse = 0.0
    for dt_ in ctx.ding_times():
        if 0 <= t - dt_ < 0.4:
            pulse = 1 - (t - dt_) / 0.4
    draw_laptop(d, 540, 1010, run / ctx.target if ctx.target else 0, pulse)

    if role == "hook":
        scene_hook(d, ctx, ln, tl, t)
    elif role == "result":
        scene_result(d, ctx, ln, tl, t)
    elif role == "thanks":
        scene_thanks(d, ctx, ln, tl, t)
    elif role == "purpose":
        scene_purpose(d, ctx, ln, tl, t)
    elif role == "goal":
        scene_goal(d, ctx, ln, tl, t)
    elif role == "ask":
        scene_ask(d, ctx, ln, tl, t, img)
    elif role == "teaser":
        scene_teaser(d, ctx, ln, tl, t)

    if ln["start"] - 0.05 <= t < ln["end"] + 0.25:
        draw_rich(d, ln["roman"], W / 2, 1150, 610, 40, ctx.hl, stroke=5, min_size=30)

    if ctx.cfg.get("demo"):
        d.text((S(W - 22), S(1258)), "DEMO", font=font(18), fill=(70, 90, 100), anchor="rm")
    return finish(img)
