#!/usr/bin/env python3
"""Motion graphic + teks interaktif (karaoke per kata) untuk reel B-roll + VO.
Menggambar overlay RGBA per frame (Pillow), dipipa ke ffmpeg, ditempel di work_vo/base.mp4.
Pakai: build_broll_overlay.py <out.mp4>    Layout mengikuti safe zone Shopee Video."""
import json, math, subprocess, sys, re
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, TOTAL = 1080, 1920, 30, 30.0
GOLD, WHITE, RED, GREEN = (255, 210, 63), (255, 255, 255), (235, 70, 70), (60, 200, 110)
DARK = (16, 16, 18, 226)
FONT = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
EMO = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
SAFE_X, ICON_X, BAND_BOT = 70, 852, 1355
CX = (SAFE_X + ICON_X) // 2
MAXW = ICON_X - SAFE_X - 20
_f = {}
def F(sz):
    if sz not in _f: _f[sz] = ImageFont.truetype(FONT, sz)
    return _f[sz]
_e = {}
def emoji(ch, px):
    k = (ch, px)
    if k not in _e:
        tmp = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(tmp).text((8, 8), ch, font=ImageFont.truetype(EMO, 109), embedded_color=True)
        tmp = tmp.crop(tmp.getbbox())
        _e[k] = tmp.resize((max(1, round(tmp.width * px / tmp.height)), px), Image.LANCZOS)
    return _e[k]

# ---------- easing ----------
clip = lambda x, a=0.0, b=1.0: max(a, min(b, x))
def out_back(p, s=1.70158):
    p = clip(p) - 1
    return 1 + p * p * ((s + 1) * p + s)
def out_cubic(p): return 1 - (1 - clip(p)) ** 3
def in_out(p):
    p = clip(p); return 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2

# ---------- primitif ----------
def tsize(txt, sz, stroke=0):
    d = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    b = d.textbbox((0, 0), txt, font=F(sz), stroke_width=stroke)
    return b[2] - b[0], b[3] - b[1], b
def text_layer(txt, sz, fill, stroke=0, sfill=(0, 0, 0)):
    w, h, b = tsize(txt, sz, stroke)
    im = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - b[0], 4 - b[1]), txt, font=F(sz), fill=fill, stroke_width=stroke, stroke_fill=sfill)
    return im
def paste(canvas, layer, cx, cy, alpha=1.0, scale=1.0, rot=0.0):
    """tempel layer berpusat di (cx,cy) dgn skala/rotasi/alpha"""
    if alpha <= 0.01 or scale <= 0.01: return
    if scale != 1.0:
        layer = layer.resize((max(1, round(layer.width * scale)), max(1, round(layer.height * scale))), Image.BILINEAR)
    if rot: layer = layer.rotate(rot, expand=True, resample=Image.BICUBIC)
    if alpha < 1.0:
        layer = layer.copy(); a = layer.getchannel("A").point(lambda v: int(v * alpha)); layer.putalpha(a)
    canvas.alpha_composite(layer, (round(cx - layer.width / 2), round(cy - layer.height / 2)))
def pill(w, h, fill=DARK, outline=GOLD, ow=4, r=None):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w - 1, h - 1], radius=r or h // 2, fill=fill, outline=outline, width=ow)
    return im
def enter(t, t0, d=0.38): return clip((t - t0) / d)
def fade_out(t, t1, d=0.25): return 1 - clip((t - t1) / d)

# ---------- elemen ----------
def chip(canvas, t, t0, t1, y, label, val, unit, color=GOLD, x0=SAFE_X, bar=None):
    """kartu spesifikasi: label kecil + angka count-up besar + garis bar animasi"""
    p = enter(t, t0)
    if p <= 0 or t > t1 + .3: return
    a = clip(p * 3) * fade_out(t, t1)
    n = round(val * out_cubic((t - t0 - .05) / .6)) if isinstance(val, int) else val
    num = f"{n}" if isinstance(val, int) else str(val)
    wnum = tsize(num, 70)[0] + tsize(unit, 40)[0] + 14
    w = max(380, wnum + 76, tsize(label, 28)[0] + 76)
    card = pill(w, 150, ow=4, r=34)
    d = ImageDraw.Draw(card)
    d.text((38, 18), label, font=F(28), fill=(235, 235, 235))
    d.text((38, 52), num, font=F(70), fill=color)
    d.text((38 + tsize(num, 70)[0] + 12, 82), unit, font=F(40), fill=color)
    bw = (w - 76) * (bar if bar is not None else 1) * out_cubic((t - t0 - .1) / .7)
    d.rounded_rectangle([38, 134, 38 + max(6, bw), 142], radius=4, fill=color)
    off = (1 - out_back(p)) * -260
    paste(canvas, card, x0 + w / 2 + off, y + 75, alpha=a)
def emoji_row(canvas, t, t0, y, ch, n, px, step, per=.07, x0=SAFE_X + 30, t1=99):
    for i in range(n):
        p = enter(t, t0 + i * per, .25)
        if p > 0:
            paste(canvas, emoji(ch, px), x0 + i * step + px / 2, y, alpha=clip(p * 3) * fade_out(t, t1), scale=out_back(p) * 1.0)
def ring(canvas, t, t0, t1, cx, cy, r, frac_from, frac_to, color, label, big):
    p = enter(t, t0, .3)
    if p <= 0 or t > t1 + .3: return
    a = clip(p * 3) * fade_out(t, t1)
    S = 4; sz = (r * 2 + 60)
    im = Image.new("RGBA", (sz * S, sz * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c = sz * S / 2; R = r * S; wd = 26 * S
    d.ellipse([c - R - 30 * S, c - R - 30 * S, c + R + 30 * S, c + R + 30 * S], fill=(16, 16, 18, 215))
    d.arc([c - R, c - R, c + R, c + R], 0, 360, fill=(90, 90, 96, 255), width=wd)
    k = in_out((t - t0 - .25) / 1.1)
    frac = frac_from + (frac_to - frac_from) * k
    if frac > 0.003:
        d.arc([c - R, c - R, c + R, c + R], -90, -90 + 360 * frac, fill=color + (255,), width=wd)
    im = im.resize((sz, sz), Image.LANCZOS)
    dd = ImageDraw.Draw(im)
    bt = big(frac) if callable(big) else big
    tw = tsize(bt, 78)[0]
    dd.text((sz / 2 - tw / 2, sz / 2 - 58), bt, font=F(78), fill=color)
    lw = tsize(label, 26)[0]
    dd.text((sz / 2 - lw / 2, sz / 2 + 34), label, font=F(26), fill=(235, 235, 235))
    paste(canvas, im, cx, cy, alpha=a, scale=out_back(p))
def tag(canvas, t, t0, t1, y, txt, color, sz=54, shake=0, x0=None):
    p = enter(t, t0)
    if p <= 0 or t > t1 + .3: return
    tw = tsize(txt, sz)[0]; w = tw + 90; h = sz + 50
    im = pill(w, h, fill=color + (240,), outline=(255, 255, 255, 235), ow=4, r=h // 2)
    ImageDraw.Draw(im).text((45, 20), txt, font=F(sz), fill=WHITE if color != GOLD else (20, 20, 20))
    jx = math.sin(t * 60) * shake * (1 - clip((t - t0) / .6))
    paste(canvas, im, (x0 if x0 else CX) + jx, y, alpha=clip(p * 3) * fade_out(t, t1), scale=out_back(p, 2.2))
def stamp(canvas, t, t0, t1, y, txt, sz=78):
    p = enter(t, t0, .22)
    if p <= 0 or t > t1 + .3: return
    tw = tsize(txt, sz, 0)[0]; w, h = tw + 80, sz + 56
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=18, fill=(16, 16, 18, 200), outline=GOLD, width=8)
    d.rounded_rectangle([14, 14, w - 15, h - 15], radius=10, outline=GOLD, width=3)
    d.text((40, 24), txt, font=F(sz), fill=GOLD)
    s = 2.4 - 1.4 * out_cubic(p)
    sh = (math.sin(t * 90) * 8) * (1 - clip((t - t0) / .35))
    paste(canvas, im, CX + sh, y, alpha=clip(p * 4) * fade_out(t, t1), scale=s, rot=-7)
def hook(canvas, t):
    lines = [[("MAU", .1), ("TERNAK", .3)], [("LELE", .6)], [("DARI", .9), ("RUMAH?", 1.0)]]
    sz, y = 100, 700
    for li, ln in enumerate(lines):
        ws = [tsize(w, sz, 8)[0] for w, _ in ln]
        total = sum(ws) + 40 * (len(ln) - 1); x = CX - total / 2
        for (w, t0), wd in zip(ln, ws):
            p = enter(t, t0, .26)
            if p > 0:
                col = GOLD if w == "LELE" else WHITE
                paste(canvas, text_layer(w, sz, col, 8), x + wd / 2, y + li * 118, alpha=clip(p * 3) * fade_out(t, 1.85), scale=1 + 0.7 * (1 - out_cubic(p)) * 1.0)
            x += wd + 40
def cta(canvas, t):
    if t < 28.0: return
    p = enter(t, 28.0, .45)
    layer = pill(700, 130, fill=GOLD + (255,), outline=(255, 255, 255, 255), ow=5, r=65)
    d = ImageDraw.Draw(layer); lab = "CHECK OUT SEKARANG"
    tw = tsize(lab, 46)[0]; em = emoji("\U0001F6D2", 56)
    x0 = (700 - tw - 18 - em.width) / 2
    d.text((x0, 38), lab, font=F(46), fill=(20, 20, 20)); layer.alpha_composite(em, (round(x0 + tw + 18), 36))
    pulse = 1 + 0.04 * math.sin((t - 28.0) * 9) * clip((t - 28.45) / .3)
    y = 1030 + (1 - out_back(p)) * 220
    paste(canvas, layer, CX, y, alpha=clip(p * 3), scale=pulse)
    # ripple tap
    r = (t - 28.9)
    if 0 <= r < .6:
        rr = 30 + 150 * out_cubic(r / .6); a = (1 - r / .6) * .8
        ov = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
        ImageDraw.Draw(ov).ellipse([200 - rr, 200 - rr, 200 + rr, 200 + rr], outline=(255, 255, 255, int(255 * a)), width=8)
        canvas.alpha_composite(ov, (CX + 190 - 200, round(y) + 22 - 200))
def ready(canvas, t):
    if t < 25.4: return
    p = enter(t, 25.4)
    card = pill(420, 96, fill=DARK, outline=GREEN, ow=4)
    d = ImageDraw.Draw(card)
    d.text((86, 22), "READY STOK", font=F(44), fill=WHITE)
    paste(canvas, card, SAFE_X + 210 + (1 - out_back(p)) * -300, 340, alpha=clip(p * 3))
    dot = 1 + .35 * math.sin(t * 8); R = 17
    ov = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    ImageDraw.Draw(ov).ellipse([40 - R * dot, 40 - R * dot, 40 + R * dot, 40 + R * dot], fill=GREEN + (int(235 * clip(p * 3)),))
    canvas.alpha_composite(ov, (SAFE_X + 52 - 40 + round((1 - out_back(p)) * -300), 340 - 40))
    if t >= 26.0:
        q = enter(t, 26.0)
        c2 = pill(420, 80, fill=DARK, outline=GOLD, ow=4)
        ImageDraw.Draw(c2).text((38, 14), "SETIAP HARI \U0001F4E6" if False else "SETIAP HARI", font=F(40), fill=GOLD)
        paste(canvas, c2, SAFE_X + 210 + (1 - out_back(q)) * -300, 460, alpha=clip(q * 3))
    if t >= 26.6:
        q = enter(t, 26.6)
        c3 = pill(420, 80, fill=DARK, outline=(255, 255, 255, 255), ow=4)
        ImageDraw.Draw(c3).text((38, 14), "TOKO KAMI", font=F(40), fill=WHITE)
        paste(canvas, c3, SAFE_X + 210 + (1 - out_back(q)) * -300, 570, alpha=clip(q * 3))
def protein(canvas, t, t0, t1):
    p = enter(t, t0)
    if p <= 0 or t > t1 + .3: return
    a = clip(p * 3) * fade_out(t, t1)
    w, h = 700, 150
    card = pill(w, h, ow=4, r=34); d = ImageDraw.Draw(card)
    k = out_cubic((t - t0 - .15) / .9); val = round(39 * k)
    d.text((38, 16), "PROTEIN PAKAN", font=F(28), fill=(235, 235, 235))
    d.text((38, 50), f"{val}%", font=F(64), fill=GOLD)
    d.rounded_rectangle([250, 74, w - 40, 100], radius=13, fill=(80, 80, 86, 255))
    d.rounded_rectangle([250, 74, 250 + max(8, (w - 290) * (val / 100) * 2.2), 100], radius=13, fill=GOLD)
    paste(canvas, card, SAFE_X + w / 2 + (1 - out_back(p)) * -300, 520, alpha=a)
    paste(canvas, emoji("\U0001F4AA", 64), SAFE_X + w - 20, 520 - 55, alpha=a * clip((t - t0 - .9) / .2), scale=out_back((t - t0 - .9) / .3))

# ---------- karaoke caption ----------
words = json.load(open("work_vo/vo30_a.words.json"))
KEYS = re.compile(r"^(\d+|pf1000|\d+%|persen)$", re.I)
NOBREAK = {"diameter", "tinggi", "yang", "isi", "di", "muat", "setara", "tanpa", "asal", "pakai", "saling"}
UNITS = {"sentimeter", "meter", "persen", "cm"}
def build_phrases():
    ph, cur = [], []
    for i, w in enumerate(words):
        cur.append(w); nxt = words[i + 1] if i + 1 < len(words) else None
        txt = " ".join(x["t"] for x in cur)
        gap = (nxt["start"] - w["start"] - .22) if nxt else 9      # jarak mulai-ke-mulai (durasi kata dari TTS suka membengkak)
        glue = bool(nxt and (re.fullmatch(r"\d+", w["t"]) and nxt["t"].lower() in UNITS))
        nl = bool(nxt and (i + 2 >= len(words) or words[i + 2]["start"] - nxt["start"] - .22 > .4))   # kata berikut sendirian di ujung kalimat
        hang = (w["t"].lower() in NOBREAK and gap < .5) or (nl and len(cur) < 5 and gap < .5)
        brk = nxt is None or (not glue and not hang and (gap > .4 or len(cur) >= 4 or len(txt) >= 22))
        if brk:
            ph.append(cur); cur = []
    return ph
PH = build_phrases()
def cap_layout(ph):
    d = ImageDraw.Draw(Image.new("RGBA", (4, 4))); sp = d.textlength(" ", font=F(58)) + 16   # + ruang outline
    lines, cur, cw = [], [], 0
    for w in ph:
        tw = d.textlength(w["t"], font=F(58))
        if cur and cw + sp + tw > MAXW: lines.append((cur, cw)); cur, cw = [], 0
        cw += (sp if cur else 0) + tw; cur.append((w, tw))
    lines.append((cur, cw)); return lines, sp
_cl = {}
def captions(canvas, t):
    for pi, ph in enumerate(PH):
        s, e = ph[0]["start"] - .05, ph[-1]["end"] + .3
        if pi + 1 < len(PH): e = min(e, PH[pi + 1][0]["start"] - .06)
        if not (s <= t <= e): continue
        if pi not in _cl: _cl[pi] = cap_layout(ph)
        lines, sp = _cl[pi]; lh = 70
        y = BAND_BOT - len(lines) * lh
        pin = enter(t, s, .15); pout = fade_out(t, e - .12, .12)
        for ln, cw in lines:
            x = CX - cw / 2
            for w, tw in ln:
                key = bool(KEYS.match(w["t"].strip())) or w["t"].lower() in ("meter",)
                active = w["start"] <= t < w["end"] + .05
                spoken = t >= w["start"]
                col = GOLD if key else WHITE
                ly = text_layer(w["t"], 58, col, 7)
                sc = 1.0
                if active: sc = 1 + .16 * math.sin(clip((t - w["start"]) / .2) * math.pi / 2)
                a = (1.0 if spoken else .42) * pin * pout
                paste(canvas, ly, x + tw / 2, y + 36 + (1 - pin) * 14, alpha=a, scale=sc)
                x += tw + sp
            y += lh

# ---------- gradien legibilitas ----------
GRAD = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gp = GRAD.load()
for yy in range(H):
    if yy > 1000: a = int(135 * clip((yy - 1000) / 380))
    elif yy < 420: a = int(70 * (1 - yy / 420))
    else: a = 0
    if yy > 1380: a = int(135 * (1 - clip((yy - 1380) / 540)))
    if a:
        for xx in range(0, W, 1): pass
GRAD = Image.new("RGBA", (1, H)); gp = GRAD.load()
for yy in range(H):
    if yy < 420: a = int(70 * (1 - yy / 420))
    elif yy > 1000: a = int(140 * clip((yy - 1000) / 380)) if yy < 1380 else int(140 * (1 - clip((yy - 1380) / 540)))
    else: a = 0
    gp[0, yy] = (0, 0, 0, a)
GRAD = GRAD.resize((W, H))

def frame(t):
    c = GRAD.copy()
    # blok B (2.4 - 6.0)  kolam 60 x 45
    if t < 1.9: hook(c, t)
    chip(c, t, 2.75, 5.7, 330, "DIAMETER", 60, "cm", bar=.6)
    chip(c, t, 3.95, 5.7, 490, "TINGGI", 45, "cm", bar=.45)
    # blok C (6.0 - 9.1)  50 bibit = 5 kolam galon
    chip(c, t, 6.15, 8.8, 330, "KAPASITAS", 50, "bibit lele", bar=.5)
    emoji_row(c, t, 6.3, 560, "\U0001F41F", 10, 62, 70, per=.07, t1=8.8)
    tag(c, t, 7.55, 8.8, 700, "= 5 KOLAM GALON", GOLD, sz=50)
    emoji_row(c, t, 7.9, 800, "\U0001FAA3", 5, 78, 90, per=.1, x0=CX - 225, t1=8.8)
    # blok D (9.1 - 14.3)  60 x 60, isi 60, tanpa sortir
    chip(c, t, 9.5, 14.0, 330, "DIAMETER", 60, "cm", bar=.6)
    chip(c, t, 10.6, 14.0, 490, "TINGGI", 60, "cm", bar=.6)
    chip(c, t, 12.1, 14.0, 650, "ISI KOLAM", 60, "lele", bar=.6)
    stamp(c, t, 13.5, 14.0, 880, "TANPA SORTIR")
    # blok E (14.3 - 18.3)  1 meter, 200 bibit
    chip(c, t, 15.6, 18.0, 330, "DIAMETER", "1", "METER", bar=1.0)
    chip(c, t, 16.95, 18.0, 490, "KAPASITAS", 200, "bibit lele", bar=.9)
    # blok F (18.3 - 25.3)  kanibalisme -> 0%, pakan PF1000 protein 39%
    tag(c, t, 18.35, 20.5, 340, "KANIBALISME?", RED, sz=54, shake=10)
    ring(c, t, 20.5, 22.3, CX, 560, 130, 1.0, 0.0, GREEN, "KANIBALISME", lambda f: f"{round(f * 100)}%")
    tag(c, t, 22.45, 25.05, 340, "PAKAN PF1000", GOLD, sz=54)
    protein(c, t, 23.4, 25.05)
    # blok G (25.3 - 30)  CTA
    ready(c, t); cta(c, t)
    captions(c, t)
    return c

if __name__ == "__main__":
    out = sys.argv[1]; n = int(TOTAL * FPS)
    only = float(sys.argv[2]) if len(sys.argv) > 2 else None
    if only is not None:          # uji satu frame
        frame(only).save(out); sys.exit(0)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", "work_vo/base.mp4",
           "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]", "-map", "[v]",
           "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-profile:v", "high", "-pix_fmt", "yuv420p",
           "-r", str(FPS), "-movflags", "+faststart", out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        pr.stdin.write(frame(i / FPS).tobytes())
    pr.stdin.close(); sys.exit(pr.wait())
