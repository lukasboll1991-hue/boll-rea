"""Baut die TREND-JOB-Anzeigen für jedes Meta-Format neu auf.
Aufruf: python layout.py <bilder-dir> <gen-dir> <fonts-dir> <out-dir>"""
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

IMG, GEN, FONTS, OUT = map(Path, sys.argv[1:5])
LIME = (228, 253, 135)
CTA_COL = (200, 210, 235)
WHITE = (255, 255, 255)

def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)

TITLE_F, SUB_F = "Lato-BlackItalic.ttf", "Lato-BoldItalic.ttf"
CTA_F, BUL_F, BADGE_F = "Poppins-Bold.ttf", "Poppins-Bold.ttf", "Poppins-ExtraBold.ttf"

# Logo-Pille aus einer Original-Anzeige (sitzt dort auf Schwarz)
LOGO = Image.open(IMG / "4.jpg").convert("RGB").crop((646, 1212, 1049, 1318))

# src: Bilddatei, art: Bereich mit reiner Illustration, fx/fy: Bildschwerpunkt (0..1)
ADS = [
    dict(key="Maschinenbediener", src="1.jpg", art=(0, 0, 1080, 960), fx=.62, fy=.45,
         title="MASCHINENBEDIENER", sub="Produktion (m/w/d) • Hamburg"),
    dict(key="Industriemechaniker", src="2.jpg", art=(0, 0, 1080, 990), fx=.5, fy=.35,
         title="INDUSTRIEMECHANIKER", sub="(m/w/d) • Hamburg", lines=["INDUSTRIE-", "MECHANIKER"]),
    dict(key="Schubmaststaplerfahrer", src="3.jpg", art=(0, 0, 1080, 960), fx=.5, fy=.5,
         title="SCHUBMASTSTAPLERFAHRER", sub="(m/w/d) • Hamburg", lines=["SCHUBMAST-", "STAPLERFAHRER"]),
    dict(key="Staplerfahrer", src="4.jpg", art=(0, 0, 1080, 960), fx=.55, fy=.5,
         title="STAPLERFAHRER", sub="(m/w/d) • Hamburg"),
    dict(key="Konstruktionsmechaniker", src="5.jpg", art=(0, 0, 1080, 960), fx=.45, fy=.45,
         title="KONSTRUKTIONSMECHANIKER", sub="(m/w/d) • Hamburg", lines=["KONSTRUKTIONS-", "MECHANIKER"]),
    dict(key="Baggerfahrer", src="6.jpg", gen="bagger_clean.png", art=None, fx=.72, fy=.5,
         title="BAGGERFAHRER", sub="(m/w/d)  •  HAMBURG", badge=True,
         reqs=["Baggerschein", "Körperliche Belastbarkeit"]),
    dict(key="LKW-Fahrer-CE", src="7.jpg", art=(0, 0, 1080, 980), fx=.5, fy=.45,
         title="FAHRER KLASSE CE", sub="(m/w/d) • Hamburg", lines=["FAHRER", "KLASSE CE"]),
    dict(key="Zerspanungsmechaniker", gen="zerspaner.png", art=(0, 0, 1280, 720), fx=.47, fy=.3,
         title="ZERSPANUNGSMECHANIKER", sub="(m/w/d) • Hamburg", lines=["ZERSPANUNGS-", "MECHANIKER"]),
]

def load_art(ad):
    p = GEN / ad["gen"] if "gen" in ad else IMG / ad["src"]
    im = Image.open(p).convert("RGB")
    return im.crop(ad["art"]) if ad["art"] else im

def cover(img, w, h, fx=.5, fy=.5):
    s = max(w / img.width, h / img.height)
    im = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    l = round((im.width - w) * fx); t = round((im.height - h) * fy)
    return im.crop((l, t, l + w, t + h))

def fade(img, bottom=0, right=0):
    """Blendet die Illustration unten/rechts weich in Schwarz über."""
    w, h = img.size
    mask = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(mask)
    for i in range(bottom):
        a = round(255 * (1 - (i / bottom) ** 1.4))
        d.line([(0, h - bottom + i), (w, h - bottom + i)], fill=min(a, 255))
    if right:
        m2 = Image.new("L", (w, h), 255); d2 = ImageDraw.Draw(m2)
        for i in range(right):
            d2.line([(w - right + i, 0), (w - right + i, h)], fill=round(255 * (1 - (i / right) ** 1.4)))
        mask = ImageChops.darker(mask, m2)
    out = Image.new("RGB", (w, h), (0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out

def fit_font(name, text, max_w, max_size):
    size = max_size
    while size > 10:
        f = font(name, size)
        if f.getbbox(text)[2] - f.getbbox(text)[0] <= max_w:
            return f
        size -= 2
    return font(name, size)

def text_glow(canvas, xy, text, f, fill, anchor, glow=8, strength=2):
    layer = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(layer).text(xy, text, font=f, fill=255, anchor=anchor)
    layer = layer.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(glow))
    black = Image.new("RGB", canvas.size, (0, 0, 0))
    for _ in range(strength):
        canvas.paste(black, (0, 0), layer)
    ImageDraw.Draw(canvas).text(xy, text, font=f, fill=fill, anchor=anchor)

def draw_title(c, ad, cx, top, max_w, max_size, lines=None, align="mm"):
    """Zeichnet den Titel (eine oder mehrere Zeilen), gibt die Unterkante zurück."""
    lines = lines or [ad["title"]]
    f = min((fit_font(TITLE_F, l, max_w, max_size) for l in lines), key=lambda x: x.size)
    asc = f.getbbox("H")[3] - f.getbbox("H")[1]
    y = top
    for l in lines:
        text_glow(c, (cx, y + asc / 2), l, f, LIME, align)
        y += asc * 1.22
    return y - asc * .22

def draw_sub(c, ad, cx, top, size, align="mm"):
    f = font(SUB_F, size)
    asc = f.getbbox("Hg")[3] - f.getbbox("H")[1]
    text_glow(c, (cx, top + asc / 2), ad["sub"], f, WHITE, align, glow=6, strength=1)
    return top + asc

def draw_footer(c, y_center, left, right, scale=1.0, cta_size=26):
    logo = LOGO.resize((round(LOGO.width * scale), round(LOGO.height * scale)), Image.LANCZOS)
    c.paste(logo, (right - logo.width, round(y_center - logo.height / 2)))
    ImageDraw.Draw(c).text((left, y_center + 4 * scale), "Jetzt in 1 Minute bewerben",
                           font=font(CTA_F, cta_size), fill=CTA_COL, anchor="lm")

def draw_reqs(c, ad, x, top, head_size=40, item_size=36, gap=1.45):
    d = ImageDraw.Draw(c)
    hf = font(TITLE_F, head_size)
    d.text((x, top), "DAS BRINGST DU MIT:", font=hf, fill=LIME, anchor="lt")
    y = top + head_size * 1.55
    bf = font(BUL_F, item_size)
    sq = round(item_size * .5)
    for r in ad["reqs"]:
        d.rectangle([x + 2, y + item_size * .28, x + 2 + sq, y + item_size * .28 + sq], fill=LIME)
        d.text((x + sq + item_size * .75, y - item_size * .12), r, font=bf, fill=WHITE, anchor="lt")
        y += item_size * gap
    return y

def badge(scale=1.0):
    """Lohn-Badge wie im Original: schräges Lime-Schild mit schwarzem Schatten."""
    w, h = round(400 * scale), round(195 * scale)
    pad = round(30 * scale)
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    off = round(12 * scale)
    d.rectangle([pad + off, pad + off, pad + w + off, pad + h + off], fill=(0, 0, 0, 255))
    d.rectangle([pad, pad, pad + w, pad + h], fill=LIME + (255,), outline=(0, 0, 0, 255), width=max(2, round(5 * scale)))
    d.text((pad + w / 2, pad + h * .27), "STUNDENLOHN", font=font(BADGE_F, round(34 * scale)), fill=(0, 0, 0), anchor="mm")
    d.text((pad + w / 2, pad + h * .66), "18,50 €", font=font(BADGE_F, round(86 * scale)), fill=(0, 0, 0), anchor="mm")
    return im.rotate(7, resample=Image.BICUBIC, expand=True)

# ---------------------------------------------------------------- Layouts
def portrait(ad, W, H, art_h, fade_h, t_top, title_size, sub_gap, sub_size,
             foot_y, logo_scale, cta_size, reqs_gap=50, req_sizes=(40, 36), badge_pos=None, badge_scale=1.0, lines=None):
    c = Image.new("RGB", (W, H), (0, 0, 0))
    art = fade(cover(load_art(ad), W, art_h, ad["fx"], ad["fy"]), bottom=fade_h)
    c.paste(art, (0, 0))
    if ad.get("badge") and badge_pos:
        b = badge(badge_scale); c.paste(b, badge_pos, b)
    y = draw_title(c, ad, W // 2, t_top, W - 90, title_size, lines)
    y = draw_sub(c, ad, W // 2, y + sub_gap, sub_size)
    if ad.get("reqs"):
        draw_reqs(c, ad, 62, y + reqs_gap, *req_sizes)
    draw_footer(c, foot_y, 62, W - 40, logo_scale, cta_size)
    return c

def make_4x5(ad):
    if ad.get("reqs"):
        return portrait(ad, 1080, 1350, 820, 260, 790, 150, 28, 56, 1265, 1.0, 26,
                        reqs_gap=56, badge_pos=(610, 30), badge_scale=1.0)
    return portrait(ad, 1080, 1350, 1030, 330, 1005, 120, 30, 54, 1265, 1.0, 26)

def make_1x1(ad):
    if ad.get("reqs"):
        return portrait(ad, 1080, 1080, 600, 200, 560, 120, 18, 46, 1010, .8, 22,
                        reqs_gap=34, req_sizes=(32, 30), badge_pos=(700, 20), badge_scale=.8)
    return portrait(ad, 1080, 1080, 800, 300, 770, 110, 26, 50, 1005, .85, 24)

def make_9x16(ad):
    # Story-Safe-Zone: oben ~250 px, unten ~340 px frei von Text/Logo
    if ad.get("reqs"):
        return portrait(ad, 1080, 1920, 960, 280, 880, 160, 30, 60, 1490, 1.05, 28,
                        reqs_gap=64, req_sizes=(46, 42), badge_pos=(560, 255), badge_scale=1.05)
    two = len(ad["title"]) > 16
    return portrait(ad, 1080, 1920, 1330 if two else 1400, 420, 1070 if two else 1180, 130 if two else 125, 34, 60,
                    1490, 1.05, 28, lines=ad.get("lines") if two else None)

def make_landscape(ad):
    W, H = 1200, 628
    c = Image.new("RGB", (W, H), (0, 0, 0))
    aw = 680
    art = fade(cover(load_art(ad), aw, H, ad["fx"], ad["fy"]), right=200, bottom=60)
    c.paste(art, (0, 0))
    cx, tw = 900, 540
    lines = ad.get("lines", [ad["title"]])
    if ad.get("badge"):
        b = badge(.5); c.paste(b, (W - b.width - 6, 0), b)
        y = draw_title(c, ad, cx, 170, tw, 90, lines)
        y = draw_sub(c, ad, cx, y + 16, 36)
        draw_reqs(c, ad, 650, y + 30, 26, 24, 1.4)
    else:
        n = len(lines)
        # erst messen, dann mittig zwischen y=30 und y=500 setzen
        probe = Image.new("RGB", (W, H))
        yb = draw_title(probe, ad, cx, 0, tw, 100 if n == 1 else 84, lines)
        yb = draw_sub(probe, ad, cx, yb + 22, 38)
        top = round((30 + 500 - yb) / 2)
        y = draw_title(c, ad, cx, top, tw, 100 if n == 1 else 84, lines)
        draw_sub(c, ad, cx, y + 22, 38)
    draw_footer(c, 560, 650, W - 30, .6, 17)
    return c

FORMATS = {"feed_4x5": make_4x5, "feed_1x1": make_1x1, "story_9x16": make_9x16, "fb_link_1200x628": make_landscape}

only = sys.argv[5:]  # optional: nur bestimmte Keys
for ad in ADS:
    if only and ad["key"] not in only:
        continue
    for fmt, fn in FORMATS.items():
        if fmt == "feed_4x5" and "src" in ad:  # Originale (auch Bagger) bleiben
            img = Image.open(IMG / ad["src"]).convert("RGB")  # Original bleibt das 4:5-Motiv
        else:
            img = fn(ad)
        d = OUT / fmt; d.mkdir(parents=True, exist_ok=True)
        img.save(d / f"{ad['key']}_{fmt}.jpg", quality=93, subsampling=0)
    print("ok", ad["key"])
