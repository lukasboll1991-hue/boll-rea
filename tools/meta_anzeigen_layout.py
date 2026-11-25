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
    dict(key="Maschinen-und-Anlagenfuehrer", src="1.jpg", art=(0, 0, 1080, 960), fx=.62, fy=.45,
         title="MASCHINEN- UND ANLAGENFÜHRER", sub="(m/w/d) • Hamburg",
         lines=["MASCHINEN- UND", "ANLAGENFÜHRER"],
         badge=("STUNDENLOHN AB", "20 €"), badge_left=True,
         reqs=["Abgeschlossene handwerkliche Ausbildung",
               "Keine Scheu vor körperlichen Tätigkeiten in staubiger Arbeitsumgebung",
               "Bereitschaft zur Arbeit unter wechselnden Witterungsbedingungen"]),
    dict(key="Industriemechaniker", src="2.jpg", art=(0, 0, 1080, 990), fx=.5, fy=.35,
         title="INDUSTRIEMECHANIKER", sub="(m/w/d) • Hamburg", lines=["INDUSTRIE-", "MECHANIKER"],
         badge=("STUNDENLOHN AB", "21 €"),
         reqs=["Abgeschlossene Ausbildung als Industriemechaniker oder vergleichbar",
               "Sicherer Umgang mit technischen Zeichnungen", "Schichtbereitschaft"]),
    dict(key="Schubmastfahrer", src="3.jpg", art=(0, 0, 1080, 960), fx=.5, fy=.5,
         title="SCHUBMASTFAHRER", sub="(m/w/d) • Hamburg", lines=["SCHUBMAST-", "FAHRER"],
         badge=("MONATLICH BRUTTO", "3.000 €"),
         reqs=["Staplerschein", "Erfahrung als Schubmastfahrer"]),
    dict(key="Staplerfahrer", src="4.jpg", art=(0, 0, 1080, 960), fx=.55, fy=.5,
         title="STAPLERFAHRER", sub="(m/w/d) • Hamburg",
         badge=("STUNDENLOHN AB", "17 €"),
         reqs=["Staplerschein", "Erfahrung mit dem Gabelstapler"]),
    dict(key="Konstruktionsmechaniker", src="5.jpg", art=(0, 0, 1080, 960), fx=.45, fy=.45,
         title="KONSTRUKTIONSMECHANIKER", sub="(m/w/d) • Hamburg", lines=["KONSTRUKTIONS-", "MECHANIKER"]),
    dict(key="Schlosser", src="5.jpg", art=(0, 0, 1080, 960), fx=.45, fy=.45, keep_orig=False,
         title="SCHLOSSER", sub="(m/w/d) • Hamburg",
         badge=("STUNDENLOHN AB", "21 €"),
         reqs=["Berufserfahrung in der Lebensmittelproduktion",
               "Erfahrung im exakten Ablesen und Umsetzen von Rezepturen", "2-Schicht-Bereitschaft"]),
    dict(key="Baggerfahrer", src="6.jpg", gen="bagger_clean.png", art=None, fx=.72, fy=.5,
         title="BAGGERFAHRER", sub="(m/w/d)  •  HAMBURG", badge=("STUNDENLOHN", "18,50 €"), keep_orig=True,
         reqs=["Baggerschein", "Körperliche Belastbarkeit"]),
    dict(key="LKW-Fahrer-CE", src="7.jpg", art=(0, 0, 1080, 980), fx=.5, fy=.45,
         title="LKW-FAHRER KLASSE CE", sub="(m/w/d) • Hamburg", lines=["LKW-FAHRER", "KLASSE CE"],
         badge=("STUNDENLOHN AB", "20 €"),
         reqs=["Führerschein Klasse CE", "Schichtbereitschaft"]),
    dict(key="Zerspanungsmechaniker", gen="zerspaner.png", art=(0, 0, 1280, 720), fx=.47, fy=.3,
         title="ZERSPANUNGSMECHANIKER", sub="(m/w/d) • Hamburg", lines=["ZERSPANUNGS-", "MECHANIKER"],
         badge=("STUNDENLOHN AB", "23 €"),
         reqs=["Abgeschlossene Ausbildung zum Zerspanungsmechaniker",
               "Vertraute Kenntnisse in Siemens- oder Heidenhain-Steuerungen",
               "Lesen von technischen Zeichnungen"]),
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

def wrap(text, f, max_w):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if cur and f.getlength(t) > max_w:
            out.append(cur); cur = w
        else:
            cur = t
    return out + [cur]

def draw_reqs(c, ad, x, top, head_size=40, item_size=36, gap=1.45, max_w=950):
    """Zeichnet "DAS BRINGST DU MIT" + Punkte (umbrechend), gibt Unterkante zurück."""
    d = ImageDraw.Draw(c)
    d.text((x, top), "DAS BRINGST DU MIT:", font=font(TITLE_F, head_size), fill=LIME, anchor="lt")
    y = top + head_size * 1.55
    bf = font(BUL_F, item_size)
    sq = round(item_size * .5); ind = sq + item_size * .75
    for r in ad["reqs"]:
        d.rectangle([x + 2, y + item_size * .28, x + 2 + sq, y + item_size * .28 + sq], fill=LIME)
        for i, l in enumerate(wrap(r, bf, max_w - ind)):
            d.text((x + ind, y - item_size * .12), l, font=bf, fill=WHITE, anchor="lt")
            y += item_size * (gap if i == 0 and False else 1.2)
        y += item_size * (gap - 1.2)
    return y - item_size * (gap - 1.0)

def badge(ad, scale=1.0):
    """Lohn-Badge wie im Original: schräges Lime-Schild mit schwarzem Schatten."""
    w, h = round(400 * scale), round(195 * scale)
    pad = round(30 * scale)
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    off = round(12 * scale)
    d.rectangle([pad + off, pad + off, pad + w + off, pad + h + off], fill=(0, 0, 0, 255))
    d.rectangle([pad, pad, pad + w, pad + h], fill=LIME + (255,), outline=(0, 0, 0, 255), width=max(2, round(5 * scale)))
    d.text((pad + w / 2, pad + h * .27), ad["badge"][0], font=fit_font(BADGE_F, ad["badge"][0], w * .86, round(34 * scale)), fill=(0, 0, 0), anchor="mm")
    d.text((pad + w / 2, pad + h * .66), ad["badge"][1], font=fit_font(BADGE_F, ad["badge"][1], w * .86, round(86 * scale)), fill=(0, 0, 0), anchor="mm")
    return im.rotate(7, resample=Image.BICUBIC, expand=True)

# ---------------------------------------------------------------- Layouts
def portrait(ad, W, H, art_h, fade_h, t_top, title_size, sub_gap, sub_size,
             foot_y, logo_scale, cta_size, lines=None):
    """Einfaches Layout ohne Lohn/Anforderungen."""
    c = Image.new("RGB", (W, H), (0, 0, 0))
    c.paste(fade(cover(load_art(ad), W, art_h, ad["fx"], ad["fy"]), bottom=fade_h), (0, 0))
    y = draw_title(c, ad, W // 2, t_top, W - 90, title_size, lines)
    draw_sub(c, ad, W // 2, y + sub_gap, sub_size)
    draw_footer(c, foot_y, 62, W - 40, logo_scale, cta_size)
    return c

def rich(ad, W, H, foot_y, logo_scale, cta_size, title_size, sub_size, head, item,
         badge_y, badge_scale, lines=None, min_art=0, badge_left=False):
    """Layout mit Lohn-Schild + Anforderungen; Textblock sitzt über dem Footer,
    die Illustration füllt den Rest. Bei Platzmangel wird alles etwas kleiner."""
    k = 1.0
    while True:
        ts, ss, hs, its = (round(v * k) for v in (title_size, sub_size, head, item))
        probe = Image.new("RGB", (W, H))
        y = draw_title(probe, ad, W // 2, 0, W - 90, ts, lines)
        y = draw_sub(probe, ad, W // 2, y + ss * .5, ss)
        y = draw_reqs(probe, ad, 62, y + hs * 1.2, hs, its, 1.45, W - 124)
        top = foot_y - LOGO.height * logo_scale / 2 - 45 - y
        if top >= min_art or k < .7:
            break
        k -= .05
    c = Image.new("RGB", (W, H), (0, 0, 0))
    art_h = round(top + ts * .9)
    c.paste(fade(cover(load_art(ad), W, art_h, ad["fx"], ad["fy"]), bottom=min(320, art_h // 2)), (0, 0))
    b = badge(ad, badge_scale)
    c.paste(b, (-round(8 * badge_scale) if (badge_left or ad.get("badge_left")) else W - b.width + round(8 * badge_scale), badge_y), b)
    y = draw_title(c, ad, W // 2, top, W - 90, ts, lines)
    y = draw_sub(c, ad, W // 2, y + ss * .5, ss)
    draw_reqs(c, ad, 62, y + hs * 1.2, hs, its, 1.45, W - 124)
    draw_footer(c, foot_y, 62, W - 40, logo_scale, cta_size)
    return c

def make_4x5(ad):
    if ad.get("reqs"):
        return rich(ad, 1080, 1350, 1265, 1.0, 26, 150, 54, 40, 34, 20, 1.0, min_art=560,
                    lines=ad.get("lines") if len(ad["title"]) > 22 else None)
    return portrait(ad, 1080, 1350, 1030, 330, 1005, 120, 30, 54, 1265, 1.0, 26)

def make_1x1(ad):
    if ad.get("reqs"):
        return rich(ad, 1080, 1080, 1010, .8, 22, 120, 44, 32, 29, 10, .8, min_art=420,
                    lines=ad.get("lines") if len(ad["title"]) > 22 else None)
    return portrait(ad, 1080, 1080, 800, 300, 770, 110, 26, 50, 1005, .85, 24)

def make_9x16(ad):
    # Story-Safe-Zone: oben ~250 px, unten ~340 px frei von Text/Logo
    two = len(ad["title"]) > 16
    ln = ad.get("lines") if two else None
    if ad.get("reqs"):
        return rich(ad, 1080, 1920, 1490, 1.05, 28, 150, 58, 46, 42, 250, 1.05, lines=ln, min_art=640, badge_left=True)
    return portrait(ad, 1080, 1920, 1330 if two else 1400, 420, 1070 if two else 1180, 130 if two else 125, 34, 60,
                    1490, 1.05, 28, lines=ln)

def make_landscape(ad):
    W, H = 1200, 628
    c = Image.new("RGB", (W, H), (0, 0, 0))
    art = fade(cover(load_art(ad), 680, H, ad["fx"], ad["fy"]), right=200, bottom=60)
    c.paste(art, (0, 0))
    cx, tw = 900, 540
    lines = ad.get("lines", [ad["title"]])
    n = len(lines)
    if ad.get("reqs"):
        b = badge(ad, .45); c.paste(b, (-6, -4), b)   # Schild oben links auf der Illustration
        k = 1.0
        while True:
            ts, ss, hs, its = (round(v * k) for v in ((90 if n == 1 else 72), 34, 26, 23))
            probe = Image.new("RGB", (W, H))
            y = draw_title(probe, ad, cx, 0, tw, ts, lines)
            y = draw_sub(probe, ad, cx, y + 14, ss)
            y = draw_reqs(probe, ad, 640, y + 26, hs, its, 1.4, 540)
            if y <= 470 or k < .7:
                break
            k -= .05
        top = round((25 + 510 - y) / 2)
        y = draw_title(c, ad, cx, top, tw, ts, lines)
        y = draw_sub(c, ad, cx, y + 14, ss)
        draw_reqs(c, ad, 640, y + 26, hs, its, 1.4, 540)
    else:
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
        if fmt == "feed_4x5" and "src" in ad and (ad.get("keep_orig") or not ad.get("reqs")):
            img = Image.open(IMG / ad["src"]).convert("RGB")  # Original bleibt das 4:5-Motiv
        else:
            img = fn(ad)
        d = OUT / fmt; d.mkdir(parents=True, exist_ok=True)
        img.save(d / f"{ad['key']}_{fmt}.jpg", quality=93, subsampling=0)
    print("ok", ad["key"])
