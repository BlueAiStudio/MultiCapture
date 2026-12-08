# -*- coding: utf-8 -*-
"""Draws the pictures of the holiday themes in themes/ (winter, christmas, newyear).

Like make_sample_themes.py, this is only here so the pictures can be rebuilt; a theme can just as well be
drawn in any paint program.   python tools/make_holiday_themes.py
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402

from make_sample_themes import SS, down, rgb, save, star, flower, mc, themes, OUT  # noqa: E402,F401


def canvas(px):
    S = px * SS
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im), S


def blur_glow(im, color, radius):
    g = Image.new("RGBA", im.size, rgb(color, 0))
    g.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(radius)))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.alpha_composite(g)
    out.alpha_composite(im)
    return out


def with_glyph(im, key, color, accent, frac=.46, dy=0):
    """Puts the built-in drawing of a tool in the middle of a themed picture."""
    px = im.width
    g = mc.tool_icon_image(key, color, accent).resize((int(px * frac), int(px * frac)), Image.LANCZOS)
    im.alpha_composite(g, ((px - g.width) // 2, (px - g.height) // 2 + int(dy * px)))
    return im


# =========================================================================== winter
def snowflake(px, color="#FFFFFF", width=.06, outline=None):
    im, d, S = canvas(px)
    c = S / 2
    R = S * .46
    w = max(1, int(S * width))
    for col, ww in (((outline, w + int(S * .05)),) if outline else ()) + ((color, w),):
        for i in range(6):
            a = math.pi / 2 + i * math.pi / 3
            ex, ey = c + R * math.cos(a), c - R * math.sin(a)
            d.line((c, c, ex, ey), fill=rgb(col), width=ww)
            for t, L in ((.55, .30), (.8, .18)):
                bx, by = c + R * t * math.cos(a), c - R * t * math.sin(a)
                for s in (-1, 1):
                    b = a + s * math.pi / 4
                    d.line((bx, by, bx + R * L * math.cos(b), by - R * L * math.sin(b)), fill=rgb(col), width=ww)
        r = S * .07
        d.ellipse((c - r, c - r, c + r, c + r), fill=rgb(col))
    return im


def snowman(px, scarf="#E53935", hat="#37474F"):
    im, d, S = canvas(px)
    d.ellipse((S * .18, S * .44, S * .82, S * .98), fill=rgb("#FFFFFF"), outline=rgb("#B3D4EC"), width=int(S * .02))
    d.ellipse((S * .28, S * .16, S * .72, S * .58), fill=rgb("#FFFFFF"), outline=rgb("#B3D4EC"), width=int(S * .02))
    d.rectangle((S * .34, S * .12, S * .66, S * .2), fill=rgb(hat))
    d.rectangle((S * .4, S * .0, S * .6, S * .14), fill=rgb(hat))
    d.rectangle((S * .4, S * .1, S * .6, S * .13), fill=rgb(scarf))
    for x in (.42, .58):
        d.ellipse((S * (x - .03), S * .3, S * (x + .03), S * .36), fill=rgb("#263238"))
    d.polygon([(S * .5, S * .38), (S * .5, S * .44), (S * .66, S * .42)], fill=rgb("#FB8C00"))
    d.rounded_rectangle((S * .3, S * .52, S * .7, S * .6), radius=S * .03, fill=rgb(scarf))
    d.rectangle((S * .56, S * .56, S * .64, S * .74), fill=rgb(scarf))
    for y in (.66, .76, .86):
        d.ellipse((S * .47, S * y, S * .53, S * (y + .06)), fill=rgb("#455A64"))
    return im


def pine(px, color="#2E7D5B", snow=True, trunk="#6D4C41"):
    im, d, S = canvas(px)
    d.rectangle((S * .44, S * .8, S * .56, S * .98), fill=rgb(trunk))
    for i, (y0, y1, hw) in enumerate(((.02, .4, .22), (.2, .62, .32), (.42, .86, .42))):
        d.polygon([(S * .5, S * y0), (S * (.5 - hw), S * y1), (S * (.5 + hw), S * y1)], fill=rgb(color))
        if snow:
            d.polygon([(S * .5, S * y0), (S * (.5 - hw * .45), S * (y0 + (y1 - y0) * .45)),
                       (S * .5, S * (y0 + (y1 - y0) * .35)), (S * (.5 + hw * .45), S * (y0 + (y1 - y0) * .45))],
                      fill=rgb("#FFFFFF"))
    return im


def mitten(px, color="#E53935", cuff="#FFFFFF"):
    im, d, S = canvas(px)
    d.rounded_rectangle((S * .26, S * .12, S * .74, S * .74), radius=S * .22, fill=rgb(color))
    d.ellipse((S * .1, S * .34, S * .38, S * .6), fill=rgb(color))
    d.rounded_rectangle((S * .22, S * .7, S * .78, S * .92), radius=S * .06, fill=rgb(cuff))
    for x in (.3, .42, .54, .66):
        d.line((S * x, S * .72, S * x, S * .9), fill=rgb("#DDE7F0"), width=int(S * .025))
    for y in (.3, .46):
        d.line((S * .4, S * y, S * .5, S * (y + .06), S * .6, S * y), fill=rgb("#FFFFFF", 200), width=int(S * .03))
    return im


def knit_hat(px, color="#E53935", band="#FFFFFF"):
    im, d, S = canvas(px)
    d.pieslice((S * .14, S * .2, S * .86, S * 1.1), 180, 360, fill=rgb(color))
    d.rounded_rectangle((S * .1, S * .6, S * .9, S * .82), radius=S * .08, fill=rgb(band))
    for x in (.2, .32, .44, .56, .68, .8):
        d.line((S * x, S * .62, S * x, S * .8), fill=rgb("#DDE7F0"), width=int(S * .025))
    d.ellipse((S * .38, S * .04, S * .62, S * .28), fill=rgb(band))
    for y in (.4, .5):
        d.line((S * .3, S * y, S * .4, S * (y + .05), S * .5, S * y, S * .6, S * (y + .05), S * .7, S * y),
               fill=rgb("#FFFFFF", 180), width=int(S * .03))
    return im


def icicles(px):
    im, d, S = canvas(px)
    d.rounded_rectangle((S * .06, S * .08, S * .94, S * .24), radius=S * .08, fill=rgb("#FFFFFF"),
                        outline=rgb("#9CC9EA"), width=int(S * .02))
    for x, L in ((.2, .72), (.38, .92), (.56, .62), (.74, .84)):
        d.polygon([(S * (x - .08), S * .2), (S * (x + .08), S * .2), (S * x, S * L)], fill=rgb("#BFE3FA"))
        d.polygon([(S * (x - .02), S * .22), (S * (x + .03), S * .22), (S * x, S * (L - .12))], fill=rgb("#FFFFFF", 200))
    return im


def ice_badge(px):
    """Light blue hexagon with a cap of snow: the base of every winter tool icon."""
    im, d, S = canvas(px)
    c = S / 2
    R = S * .47
    hexa = [(c + R * math.cos(math.pi / 6 + i * math.pi / 3), c + R * math.sin(math.pi / 6 + i * math.pi / 3) + S * .02)
            for i in range(6)]
    d.polygon(hexa, fill=rgb("#9CCBEF"))
    R2 = R * .9
    inner = [(c + R2 * math.cos(math.pi / 6 + i * math.pi / 3), c + R2 * math.sin(math.pi / 6 + i * math.pi / 3) + S * .02)
             for i in range(6)]
    d.polygon(inner, fill=rgb("#E6F4FF"))
    # snow cap on the top edge
    for x, r in ((.3, .1), (.44, .12), (.58, .11), (.7, .08)):
        d.ellipse((S * (x - r), S * (.1 - r * .7), S * (x + r), S * (.1 + r * .7)), fill=rgb("#FFFFFF"))
    return im


def winter_icon(key, px=96):
    im = down(ice_badge(px), (px, px))
    return with_glyph(im, key, "#1D4F7A", "#2D8FD5", frac=.5, dy=.03)


def make_winter():
    tid = "winter"
    for key in themes.TOOL_ICON_KEYS:
        save(winter_icon(key), tid, "icons", f"{key}.png")
    head = {
        "capture": snowflake(96, "#4FA3E0", .07),
        "copy": None,
        "save": snowman(96),
        "delete": mitten(96, "#E53935"),
        "options": snowflake(96, "#7E8FE8", .07),
        "help": mitten(96, "#3D8BD9"),
        "themes": pine(96),
        "pin": icicles(96),
        "ocr": snowflake(96, "#26A69A", .07),
        "record": knit_hat(96),
    }
    cp = Image.new("RGBA", (96 * SS, 96 * SS), (0, 0, 0, 0))
    cp.alpha_composite(snowflake(64, "#8EC5EC", .07), (0, 0))
    cp.alpha_composite(snowflake(64, "#3D8BD9", .07), (32 * SS, 32 * SS))
    head["copy"] = cp
    for k, im in head.items():
        save(down(im, (96, 96)), tid, "icons", f"{k}.png")
    save(down(snowflake(160, "#FFFFFF", .06, outline="#9CC9EA"), (160, 160)), tid, "deco", "snowflake.png")
    save(down(snowflake(120, "#7CB8E8", .07), (120, 120)), tid, "deco", "snowflake_blue.png")
    save(down(snowman(220), (220, 220)), tid, "deco", "snowman.png")
    save(down(pine(200), (200, 200)), tid, "deco", "pine.png")
    save(down(mitten(120), (120, 120)), tid, "deco", "mitten.png")
    # 9-slice frame: icy band with snow piled on top, small flakes in the band
    S, B = 240, 36
    fr = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(fr)
    d.rounded_rectangle((0, 0, S * SS - 1, S * SS - 1), radius=20 * SS, fill=rgb("#CFE7FA"))
    # inner corners stay square: anything rounded there would reach into the tiled edges and repeat
    d.rectangle((B * SS, B * SS, (S - B) * SS - 1, (S - B) * SS - 1), fill=(0, 0, 0, 0))
    d.rectangle(((B - 5) * SS, (B - 5) * SS, (S - B + 5) * SS, (S - B + 5) * SS), outline=rgb("#5FA8DD"), width=3 * SS)
    d.rounded_rectangle((5 * SS, 5 * SS, (S - 5) * SS, (S - 5) * SS), radius=16 * SS, outline=rgb("#FFFFFF", 220),
                        width=2 * SS)
    fr = down(fr, (S, S))
    # flakes every 24 px on the four bands; the band middles are tiled, so keep the period a divisor of 168
    for i in range(B + 12, S - B, 24):
        for x, y in ((i, S - B / 2), (B / 2, i), (S - B / 2, i)):
            f = down(snowflake(14, "#FFFFFF", .1), (14, 14))
            fr.alpha_composite(f, (int(x - 7), int(y - 7)))
    # snow drifts along the top band
    snow = Image.new("RGBA", (S * SS, B * SS), (0, 0, 0, 0))
    sd = ImageDraw.Draw(snow)
    for i in range(B, S - B + 1, 24):
        for dx, r in ((0, 12), (12, 9)):
            x = (i + dx) * SS
            sd.ellipse((x - r * SS, (B * .5 - r * .8) * SS, x + r * SS, (B * .5 + r * .8) * SS), fill=rgb("#9CC9EA"))
    for i in range(B, S - B + 1, 24):
        for dx, r in ((0, 12), (12, 9)):
            x = (i + dx) * SS
            r2 = r - 1.5
            sd.ellipse((x - r2 * SS, (B * .5 - r2 * .8) * SS, x + r2 * SS, (B * .5 + r2 * .8) * SS), fill=rgb("#FFFFFF"))
    sd.rectangle((B * SS, int(B * .5 * SS), (S - B) * SS, (B - 8) * SS), fill=rgb("#FFFFFF"))
    snow = down(snow, (S, B))
    fr.alpha_composite(snow, (0, 0))
    for x, y in ((B / 2, B / 2), (S - B / 2, B / 2), (B / 2, S - B / 2), (S - B / 2, S - B / 2)):
        f = down(snowflake(30, "#3D8BD9", .08), (28, 28))
        fr.alpha_composite(f, (int(x - 14), int(y - 14)))
    save(fr, tid, "frame.png")
    # header: falling snow and a small snowy forest on the right
    random.seed(11)
    W, H = 340, 88
    hd = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for _ in range(28):
        s = random.choice([8, 10, 12, 16])
        f = down(snowflake(s * 2, random.choice(["#8EC5EC", "#B9DCF5", "#5FA8DD"]), .09), (s, s))
        hd.alpha_composite(f, (random.randint(0, W - 120), random.randint(2, H - s - 2)))
    hill = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    ImageDraw.Draw(hill).ellipse((W * .6 * SS, H * .72 * SS, W * 1.2 * SS, H * 1.6 * SS), fill=rgb("#EAF5FF"))
    hd.alpha_composite(down(hill, (W, H)))
    for x, s in ((W - 110, 48), (W - 74, 64), (W - 36, 44)):
        hd.alpha_composite(down(pine(s), (s, s)), (x - s // 2 + 10, H - s - 4))
    save(hd, tid, "header.png")
    # canvas: snowman, pines and snow in the lower left corner
    W, H = 460, 340
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hill = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    ImageDraw.Draw(hill).ellipse((-W * .3 * SS, H * .78 * SS, W * .9 * SS, H * 1.5 * SS), fill=rgb("#FFFFFF"))
    for x, y, s in ((40, 90, 150), (130, 140, 110), (300, 170, 90)):
        cv.alpha_composite(down(pine(s), (s, s)), (x, y))
    cv.alpha_composite(down(hill, (W, H)))
    cv.alpha_composite(down(snowman(170), (170, 170)), (150, 150))
    for _ in range(30):
        s = random.choice([10, 14, 18, 24])
        x, y = random.randint(0, W - s), random.randint(0, H - 140)
        cv.alpha_composite(down(snowflake(s * 2, random.choice(["#9CCBEF", "#7CB8E8", "#FFFFFF"]), .08), (s, s)), (x, y))
    cv.putalpha(cv.getchannel("A").point(lambda v: v * 0.7))
    save(cv, tid, "canvas.png")


# =========================================================================== christmas
def bauble(px, color, shine="#FFFFFF", cap="#C9A227", band=None):
    im, d, S = canvas(px)
    d.rounded_rectangle((S * .4, S * .02, S * .6, S * .16), radius=S * .03, fill=rgb(cap))
    d.ellipse((S * .45, S * -.03, S * .55, S * .06), outline=rgb(cap), width=int(S * .025))
    d.ellipse((S * .06, S * .12, S * .94, S * 1.0), fill=rgb(color))
    if band:
        d.chord((S * .06, S * .12, S * .94, S * 1.0), 200, 340, fill=rgb(band))
        d.chord((S * .06, S * .12, S * .94, S * 1.0), 20, 160, fill=rgb(band))
        d.ellipse((S * .06, S * .12, S * .94, S * 1.0), outline=rgb(color), width=int(S * .02))
    d.ellipse((S * .2, S * .26, S * .36, S * .42), fill=rgb(shine, 150))
    return im


XMAS_BALLS = [("#D32F2F", "#FFFFFF", "#FFE08A"), ("#2E7D32", "#FFFFFF", "#FFE08A"), ("#E8B321", "#5B3A0A", "#B3261E")]


def xmas_icon(key, px=96):
    i = themes.TOOL_ICON_KEYS.index(key) if key in themes.TOOL_ICON_KEYS else 0
    col, g1, g2 = XMAS_BALLS[i % 3]
    im = down(bauble(px, col), (px, px))
    return with_glyph(im, key, g1, g2, frac=.46, dy=.06)


def xmas_tree(px, lights=True, star_top=True):
    im, d, S = canvas(px)
    d.rectangle((S * .43, S * .82, S * .57, S * .98), fill=rgb("#7B4B2A"))
    for y0, y1, hw, col in ((.1, .42, .2, "#2E7D32"), (.26, .64, .3, "#2A7230"), (.44, .86, .4, "#256A2B")):
        d.polygon([(S * .5, S * y0), (S * (.5 - hw), S * y1), (S * (.5 + hw), S * y1)], fill=rgb(col))
    if lights:
        d.line((S * .38, S * .38, S * .62, S * .32), fill=rgb("#FFD54F"), width=int(S * .02))
        d.line((S * .28, S * .6, S * .7, S * .52), fill=rgb("#FFD54F"), width=int(S * .02))
        d.line((S * .18, S * .82, S * .8, S * .74), fill=rgb("#FFD54F"), width=int(S * .02))
        for (x, y), c in zip(((.42, .36), (.58, .33), (.34, .58), (.5, .56), (.64, .54), (.26, .8), (.46, .78),
                              (.62, .76), (.76, .74)), ["#E53935", "#42A5F5", "#FFEB3B", "#E53935", "#AB47BC",
                                                         "#42A5F5", "#FFEB3B", "#E53935", "#FFFFFF"]):
            d.ellipse((S * (x - .035), S * (y - .035), S * (x + .035), S * (y + .035)), fill=rgb(c))
    if star_top:
        st = star(int(px * .3), "#FFC928")
        im.alpha_composite(st, (int(S * .35), int(S * -.02)))
    return im


def gift(px, box="#D32F2F", ribbon="#FFD54F"):
    im, d, S = canvas(px)
    d.rectangle((S * .14, S * .42, S * .86, S * .94), fill=rgb(box))
    d.rectangle((S * .08, S * .3, S * .92, S * .46), fill=rgb(box))
    d.rectangle((S * .08, S * .42, S * .92, S * .46), fill=rgb("#000000", 40))
    d.rectangle((S * .44, S * .3, S * .56, S * .94), fill=rgb(ribbon))
    d.ellipse((S * .22, S * .1, S * .5, S * .34), outline=rgb(ribbon), width=int(S * .07))
    d.ellipse((S * .5, S * .1, S * .78, S * .34), outline=rgb(ribbon), width=int(S * .07))
    d.ellipse((S * .42, S * .24, S * .58, S * .36), fill=rgb(ribbon))
    return im


def candy_cane(px):
    im, d, S = canvas(px)
    path = [(S * .62, S * .95), (S * .62, S * .4)] + [
        (S * (.46 + .16 * math.cos(a)), S * (.28 - .16 * math.sin(a) * 1.0)) for a in
        [i * math.pi / 12 for i in range(0, 13)]]
    w = int(S * .14)
    d.line(path, fill=rgb("#FFFFFF"), width=w, joint="curve")
    for p in path:
        d.ellipse((p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2), fill=rgb("#FFFFFF"))
    mask = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(mask)
    for k in range(-6, 14):
        x0 = k * S * .12
        md.polygon([(x0, S), (x0 + S * .06, S), (x0 + S * .06 + S, 0), (x0 + S, 0)], fill=255)
    red = Image.new("RGBA", (S, S), rgb("#D32F2F"))
    red.putalpha(Image.composite(mask, Image.new("L", (S, S), 0), im.getchannel("A")))
    im.alpha_composite(red)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.alpha_composite(blur_glow(im, "#9E2020", S * .01))
    return out


def bell(px, color="#F2B629", dark="#C88A12"):
    im, d, S = canvas(px)
    d.polygon([(S * .5, S * .12), (S * .24, S * .3), (S * .2, S * .72), (S * .1, S * .82), (S * .9, S * .82),
               (S * .8, S * .72), (S * .76, S * .3)], fill=rgb(color))
    d.pieslice((S * .24, S * .1, S * .76, S * .5), 180, 360, fill=rgb(color))
    d.rectangle((S * .1, S * .78, S * .9, S * .84), fill=rgb(dark))
    d.ellipse((S * .42, S * .8, S * .58, S * .96), fill=rgb(dark))
    d.ellipse((S * .3, S * .3, S * .38, S * .55), fill=rgb("#FFFFFF", 120))
    d.ellipse((S * .3, S * .02, S * .52, S * .18), fill=rgb("#2E7D32"))
    d.ellipse((S * .48, S * .02, S * .7, S * .18), fill=rgb("#2E7D32"))
    d.ellipse((S * .44, S * .06, S * .56, S * .18), fill=rgb("#D32F2F"))
    return im


def stocking(px, color="#D32F2F"):
    im, d, S = canvas(px)
    d.rectangle((S * .3, S * .16, S * .62, S * .66), fill=rgb(color))
    d.ellipse((S * .18, S * .5, S * .62, S * .9), fill=rgb(color))
    d.ellipse((S * .5, S * .56, S * .86, S * .9), fill=rgb(color))
    d.rectangle((S * .4, S * .56, S * .7, S * .9), fill=rgb(color))
    d.rounded_rectangle((S * .24, S * .06, S * .68, S * .26), radius=S * .06, fill=rgb("#FFFFFF"))
    d.ellipse((S * .66, S * .6, S * .86, S * .9), fill=rgb("#2E7D32"))
    d.ellipse((S * .18, S * .62, S * .36, S * .88), fill=rgb("#2E7D32"))
    return im


def holly(px):
    im, d, S = canvas(px)
    for ang in (-35, 35, 180):
        lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.ellipse((S * .4, S * .02, S * .6, S * .5), fill=rgb("#2E7D32"))
        for y in (.1, .22, .34):
            for x in (.38, .62):
                ld.ellipse((S * (x - .04), S * (y - .04), S * (x + .04), S * (y + .04)), fill=(0, 0, 0, 0))
        ld.line((S * .5, S * .06, S * .5, S * .46), fill=rgb("#1B5E20"), width=int(S * .015))
        im.alpha_composite(lay.rotate(ang, resample=Image.BICUBIC, center=(S / 2, S / 2)))
    for x, y in ((.42, .5), (.58, .5), (.5, .62)):
        d.ellipse((S * (x - .1), S * (y - .1), S * (x + .1), S * (y + .1)), fill=rgb("#D32F2F"))
        d.ellipse((S * (x - .06), S * (y - .07), S * (x - .02), S * (y - .03)), fill=rgb("#FFFFFF", 160))
    return im


def gingerbread(px):
    im, d, S = canvas(px)
    col = rgb("#B86B32")
    d.ellipse((S * .33, S * .04, S * .67, S * .36), fill=col)
    d.rounded_rectangle((S * .3, S * .32, S * .7, S * .72), radius=S * .1, fill=col)
    d.line((S * .34, S * .42, S * .1, S * .54), fill=col, width=int(S * .16))
    d.line((S * .66, S * .42, S * .9, S * .54), fill=col, width=int(S * .16))
    d.line((S * .4, S * .66, S * .26, S * .94), fill=col, width=int(S * .17))
    d.line((S * .6, S * .66, S * .74, S * .94), fill=col, width=int(S * .17))
    for x in (.43, .57):
        d.ellipse((S * (x - .03), S * .15, S * (x + .03), S * .21), fill=rgb("#FFFFFF"))
    d.arc((S * .42, S * .18, S * .58, S * .3), 20, 160, fill=rgb("#FFFFFF"), width=int(S * .02))
    for y, c in ((.42, "#D32F2F"), (.52, "#2E7D32"), (.62, "#D32F2F")):
        d.ellipse((S * .46, S * y, S * .54, S * (y + .07)), fill=rgb(c))
    return im


def santa(px):
    """Head of a jolly man in a red hat with a white beard."""
    im, d, S = canvas(px)
    skin, red, white = rgb("#F6C9A8"), rgb("#D32F2F"), rgb("#FFFFFF")
    # beard
    for x, y, r in ((.5, .7, .3), (.3, .6, .18), (.7, .6, .18), (.38, .8, .17), (.62, .8, .17), (.5, .86, .14)):
        d.ellipse((S * (x - r), S * (y - r), S * (x + r), S * (y + r)), fill=white)
    d.ellipse((S * .26, S * .3, S * .74, S * .68), fill=skin)
    # hat flopping to the right, with a pom-pom
    d.polygon([(S * .2, S * .36), (S * .48, S * .02), (S * .84, S * .2), (S * .8, S * .36)], fill=red)
    d.ellipse((S * .76, S * .14, S * .96, S * .34), fill=white)
    d.rounded_rectangle((S * .16, S * .3, S * .84, S * .42), radius=S * .06, fill=white)
    # face
    for x in (.41, .59):
        d.ellipse((S * (x - .03), S * .46, S * (x + .03), S * .52), fill=rgb("#3E2723"))
    for x in (.33, .67):
        d.ellipse((S * (x - .05), S * .52, S * (x + .05), S * .6), fill=rgb("#F48A8A", 160))
    d.ellipse((S * .3, S * .58, S * .5, S * .68), fill=white)
    d.ellipse((S * .5, S * .58, S * .7, S * .68), fill=white)
    d.ellipse((S * .45, S * .52, S * .55, S * .61), fill=rgb("#EC9A86"))
    d.arc((S * .44, S * .64, S * .56, S * .74), 20, 160, fill=rgb("#B23A3A"), width=int(S * .02))
    return im


def reindeer_head(px):
    im, d, S = canvas(px)
    brown, dark, light = rgb("#9A6136"), rgb("#5D3A1E"), rgb("#D9B48A")
    w = int(S * .045)
    for s in (-1, 1):
        cx = S * .5 + s * S * .12
        d.line((cx, S * .3, cx + s * S * .2, S * .04), fill=dark, width=w)
        d.line((cx + s * S * .1, S * .17, cx + s * S * .3, S * .14), fill=dark, width=w)
        d.line((cx + s * S * .16, S * .09, cx + s * S * .1, S * .0), fill=dark, width=w)
        d.ellipse((S * .5 + s * S * .3 - S * .1, S * .3, S * .5 + s * S * .3 + S * .1, S * .42), fill=brown)
    d.ellipse((S * .28, S * .24, S * .72, S * .74), fill=brown)
    d.ellipse((S * .32, S * .56, S * .68, S * .92), fill=light)
    for x in (.41, .59):
        d.ellipse((S * (x - .035), S * .42, S * (x + .035), S * .5), fill=rgb("#2B1B10"))
        d.ellipse((S * (x - .012), S * .43, S * (x + .01), S * .45), fill=rgb("#FFFFFF"))
    nose = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(nose).ellipse((S * .42, S * .6, S * .58, S * .74), fill=rgb("#E53935"))
    im.alpha_composite(blur_glow(nose, "#FF6F61", S * .03))
    d = ImageDraw.Draw(im)
    d.ellipse((S * .45, S * .62, S * .5, S * .66), fill=rgb("#FFFFFF", 180))
    d.arc((S * .42, S * .72, S * .58, S * .84), 20, 160, fill=dark, width=int(S * .02))
    return im


def reindeer(px):
    """Standing reindeer seen from the side, facing left."""
    im, d, S = canvas(px)
    brown, dark, light = rgb("#9A6136"), rgb("#5D3A1E"), rgb("#D9B48A")
    w = int(S * .05)
    for x in (.34, .42, .66, .74):
        d.line((S * x, S * .6, S * x, S * .94), fill=brown if x in (.42, .74) else dark, width=w)
        d.rectangle((S * x - w / 2, S * .92, S * x + w / 2, S * .96), fill=dark)
    d.ellipse((S * .28, S * .44, S * .82, S * .7), fill=brown)
    d.ellipse((S * .78, S * .44, S * .88, S * .52), fill=rgb("#FFFFFF"))
    d.polygon([(S * .3, S * .52), (S * .4, S * .5), (S * .3, S * .26), (S * .22, S * .3)], fill=brown)
    d.ellipse((S * .1, S * .2, S * .32, S * .36), fill=brown)
    d.ellipse((S * .04, S * .26, S * .16, S * .34), fill=light)
    nose = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(nose).ellipse((S * .01, S * .26, S * .07, S * .32), fill=rgb("#E53935"))
    im.alpha_composite(blur_glow(nose, "#FF6F61", S * .02))
    d = ImageDraw.Draw(im)
    d.ellipse((S * .17, S * .24, S * .2, S * .27), fill=rgb("#2B1B10"))
    d.ellipse((S * .26, S * .18, S * .34, S * .24), fill=brown)
    aw = int(S * .025)
    d.line((S * .22, S * .2, S * .3, S * .04), fill=dark, width=aw)
    d.line((S * .26, S * .12, S * .36, S * .08), fill=dark, width=aw)
    d.line((S * .28, S * .07, S * .26, S * .0), fill=dark, width=aw)
    d.line((S * .18, S * .2, S * .14, S * .06), fill=dark, width=aw)
    d.line((S * .15, S * .1, S * .08, S * .07), fill=dark, width=aw)
    # red collar with a bell
    d.line((S * .26, S * .42, S * .38, S * .42), fill=rgb("#D32F2F"), width=int(S * .04))
    d.ellipse((S * .29, S * .43, S * .35, S * .49), fill=rgb("#F2B629"))
    return im


def make_christmas():
    tid = "christmas"
    for key in themes.TOOL_ICON_KEYS:
        save(xmas_icon(key), tid, "icons", f"{key}.png")
    cp = Image.new("RGBA", (96 * SS, 96 * SS), (0, 0, 0, 0))
    cp.alpha_composite(bauble(60, "#2E7D32"), (0, 0))
    cp.alpha_composite(bauble(60, "#D32F2F"), (36 * SS, 36 * SS))
    head = {
        "capture": santa(96),
        "copy": cp,
        "save": gift(96),
        "delete": candy_cane(96),
        "options": bell(96),
        "help": stocking(96),
        "themes": xmas_tree(96),
        "pin": holly(96),
        "ocr": reindeer_head(96),
        "record": bauble(96, "#D32F2F", band="#FFD54F"),
    }
    for k, im in head.items():
        save(down(im, (96, 96)), tid, "icons", f"{k}.png")
    save(down(holly(200), (200, 200)), tid, "deco", "holly.png")
    save(down(xmas_tree(240), (240, 240)), tid, "deco", "tree.png")
    save(down(gift(160), (160, 160)), tid, "deco", "gift.png")
    save(down(gift(140, "#2E7D32", "#FFFFFF"), (140, 140)), tid, "deco", "gift_green.png")
    save(down(bauble(140, "#D32F2F", band="#FFD54F"), (140, 140)), tid, "deco", "bauble.png")
    save(down(star(100, "#FFC928"), (100, 100)), tid, "deco", "star.png")
    save(down(candy_cane(140), (140, 140)), tid, "deco", "candy_cane.png")
    save(down(santa(220), (220, 220)), tid, "deco", "santa.png")
    save(down(reindeer(200), (200, 200)), tid, "deco", "reindeer.png")
    save(down(reindeer_head(140), (140, 140)), tid, "deco", "reindeer_head.png")
    # 9-slice frame: candy-cane stripes; the period (24 px) divides the tiled middle (240 - 2*36 = 168)
    S, B = 240, 36
    st = Image.new("RGBA", (S * SS, S * SS), rgb("#FFFFFF"))
    sd = ImageDraw.Draw(st)
    for k in range(-S // 24 - 2, S // 12 + 2):
        x0 = k * 24 * SS
        sd.polygon([(x0, 0), (x0 + 12 * SS, 0), (x0 + 12 * SS - S * SS, S * SS), (x0 - S * SS, S * SS)],
                   fill=rgb("#D32F2F"))
    mask = Image.new("L", (S * SS, S * SS), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, S * SS - 1, S * SS - 1), radius=18 * SS, fill=255)
    md.rectangle((B * SS, B * SS, (S - B) * SS - 1, (S - B) * SS - 1), fill=0)
    fr = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0))
    fr.paste(st, (0, 0), mask)
    d = ImageDraw.Draw(fr)
    d.rectangle(((B - 5) * SS, (B - 5) * SS, (S - B + 5) * SS, (S - B + 5) * SS), outline=rgb("#2E7D32"), width=5 * SS)
    d.rounded_rectangle((1 * SS, 1 * SS, (S - 1) * SS, (S - 1) * SS), radius=18 * SS, outline=rgb("#2E7D32"),
                        width=4 * SS)
    # solid green corner blocks hide where the tiled stripes meet the corners
    for x, y in ((0, 0), (S - B, 0), (0, S - B), (S - B, S - B)):
        blk = Image.new("L", (S * SS, S * SS), 0)
        ImageDraw.Draw(blk).rectangle((x * SS, y * SS, (x + B) * SS - 1, (y + B) * SS - 1), fill=255)
        blk = ImageChops.multiply(blk, mask)
        fr.paste(Image.new("RGBA", fr.size, rgb("#2E7D32")), (0, 0), blk)
    fr = down(fr, (S, S))
    for x, y in ((B / 2, B / 2), (S - B / 2, B / 2), (B / 2, S - B / 2), (S - B / 2, S - B / 2)):
        fr.alpha_composite(down(star(28, "#FFC928"), (24, 24)), (int(x - 12), int(y - 12)))
    save(fr, tid, "frame.png")
    # header: a string of coloured lights and a small tree
    W, H = 340, 88
    hd = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(hd)
    pts = [(x * SS, (10 + 22 * abs(math.sin(x / 34))) * SS) for x in range(0, W - 150, 2)]
    d.line(pts, fill=rgb("#2E5E34"), width=2 * SS)
    hd = down(hd, (W, H))
    cols = ["#E53935", "#FFC928", "#43A047", "#1E88E5", "#AB47BC"]
    for i, x in enumerate(range(12, W - 160, 22)):
        y = 10 + 22 * abs(math.sin(x / 34))
        b = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
        bd = ImageDraw.Draw(b)
        bd.ellipse((14, 14, 26, 30), fill=rgb(cols[i % 5]))
        bd.rectangle((17, 10, 23, 16), fill=rgb("#455A64"))
        b = blur_glow(b, cols[i % 5], 4)
        hd.alpha_composite(b, (int(x - 20), int(y - 10)))
    hd.alpha_composite(down(reindeer_head(80), (80, 80)), (W - 150, 6))
    hd.alpha_composite(down(santa(84), (84, 84)), (W - 84, 2))
    save(hd, tid, "header.png")
    # canvas: a tree with presents in the lower right corner
    W, H = 440, 360
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cv.alpha_composite(down(xmas_tree(260), (260, 260)), (W - 270, 20))
    cv.alpha_composite(down(reindeer(170), (170, 170)), (W - 440, H - 200))
    cv.alpha_composite(down(santa(130), (130, 130)), (W - 150, H - 230))
    cv.alpha_composite(down(gift(110), (110, 110)), (W - 380, H - 110))
    cv.alpha_composite(down(gift(90, "#2E7D32", "#FFFFFF"), (90, 90)), (W - 100, H - 90))
    cv.alpha_composite(down(gift(70, "#1E88E5", "#FFFFFF"), (70, 70)), (W - 270, H - 72))
    random.seed(5)
    for _ in range(18):
        s = random.choice([10, 14, 18])
        cv.alpha_composite(down(snowflake(s * 2, "#C9D9E8", .09), (s, s)), (random.randint(0, 150), random.randint(0, H - 40)))
    cv.putalpha(cv.getchannel("A").point(lambda v: v * 0.6))
    save(cv, tid, "canvas.png")


# =========================================================================== new year (31 December -> 1 January)
GOLD, GOLD_D, NAVY, NAVY_D = "#F2C14E", "#C8941E", "#1E1B4B", "#120F33"
BALLOONS = [("#F2C14E", "#3A2A05", "#7A4E00"), ("#8E6BEF", "#FFFFFF", "#FFE08A"),
            ("#D8DEE6", "#1E1B4B", "#6E56CF"), ("#EC4F8C", "#FFFFFF", "#FFE08A")]


def balloon(px, color, string=True):
    im, d, S = canvas(px)
    d.ellipse((S * .14, S * .02, S * .86, S * .8), fill=rgb(color))
    d.polygon([(S * .44, S * .84), (S * .56, S * .84), (S * .5, S * .77)], fill=rgb(color))
    if string:
        d.line([(S * .5, S * .84), (S * .46, S * .9), (S * .54, S * .95), (S * .5, S * 1.0)], fill=rgb("#B0B6C3"),
               width=int(S * .015))
    d.ellipse((S * .26, S * .12, S * .38, S * .28), fill=rgb("#FFFFFF", 140))
    return im


def ny_icon(key, px=96):
    """Every tool is a party balloon."""
    i = themes.TOOL_ICON_KEYS.index(key) if key in themes.TOOL_ICON_KEYS else 0
    col, g1, g2 = BALLOONS[i % len(BALLOONS)]
    im = down(balloon(px, col), (px, px))
    return with_glyph(im, key, g1, g2, frac=.44, dy=-.08)


def firework(px, colors=("#F2C14E", "#FFF3C4", "#FF8FB1"), rays=16):
    im, d, S = canvas(px)
    c = S / 2
    for i in range(rays):
        a = i * 2 * math.pi / rays
        col = colors[i % len(colors)]
        r0, r1 = S * .1, S * (.44 if i % 2 == 0 else .34)
        d.line((c + r0 * math.cos(a), c + r0 * math.sin(a), c + r1 * math.cos(a), c + r1 * math.sin(a)),
               fill=rgb(col), width=int(S * .035))
        rr = S * .035
        x, y = c + (r1 + S * .04) * math.cos(a), c + (r1 + S * .04) * math.sin(a)
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=rgb(col))
    d.ellipse((c - S * .06, c - S * .06, c + S * .06, c + S * .06), fill=rgb("#FFFFFF"))
    return blur_glow(im, colors[0], S * .02)


FW_GOLD = ("#F2C14E", "#FFF3C4", "#FFB74D")
FW_PINK = ("#FF5C9A", "#FFD1E3", "#F2C14E")
FW_BLUE = ("#6FC3FF", "#E3F4FF", "#B39DFF")


def flute(px, tilt=0, fill_col="#F7D774"):
    im, d, S = canvas(px)
    lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    glass = rgb("#E8F1FA", 210)
    ld.polygon([(S * .34, S * .04), (S * .66, S * .04), (S * .58, S * .5), (S * .42, S * .5)], fill=glass)
    ld.polygon([(S * .355, S * .16), (S * .645, S * .16), (S * .58, S * .48), (S * .42, S * .48)], fill=rgb(fill_col))
    for x, y in ((.46, .3), (.54, .38), (.5, .22)):
        ld.ellipse((S * (x - .015), S * (y - .015), S * (x + .015), S * (y + .015)), fill=rgb("#FFFFFF", 220))
    ld.rectangle((S * .48, S * .5, S * .52, S * .86), fill=glass)
    ld.ellipse((S * .32, S * .84, S * .68, S * .92), fill=glass)
    ld.line((S * .38, S * .08, S * .44, S * .44), fill=rgb("#FFFFFF", 200), width=int(S * .02))
    im.alpha_composite(lay.rotate(tilt, resample=Image.BICUBIC, center=(S * .5, S * .9)))
    return im


def cheers(px):
    im, d, S = canvas(px)
    a = flute(px, 16)
    b = flute(px, -16)
    im.alpha_composite(a, (int(-S * .14), 0))
    im.alpha_composite(b, (int(S * .14), 0))
    sp = star(int(px * .28), "#FFF3C4", 4, .3)
    im.alpha_composite(sp, (int(S * .36), 0))
    return im


def champagne(px):
    im, d, S = canvas(px)
    lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.rounded_rectangle((S * .32, S * .42, S * .68, S * .98), radius=S * .08, fill=rgb("#1F5E3A"))
    ld.polygon([(S * .32, S * .5), (S * .42, S * .26), (S * .58, S * .26), (S * .68, S * .5)], fill=rgb("#1F5E3A"))
    ld.rectangle((S * .42, S * .1, S * .58, S * .3), fill=rgb(GOLD))
    ld.rectangle((S * .4, S * .06, S * .6, S * .12), fill=rgb(GOLD_D))
    ld.rectangle((S * .34, S * .58, S * .66, S * .78), fill=rgb("#FFF6DD"))
    ld.rectangle((S * .34, S * .62, S * .66, S * .64), fill=rgb(GOLD))
    ld.rectangle((S * .34, S * .72, S * .66, S * .74), fill=rgb(GOLD))
    ld.line((S * .38, S * .46, S * .38, S * .92), fill=rgb("#FFFFFF", 90), width=int(S * .03))
    im.alpha_composite(lay.rotate(-20, resample=Image.BICUBIC, center=(S / 2, S * .6)))
    d = ImageDraw.Draw(im)
    for x, y, r in ((.62, .1, .04), (.72, .04, .03), (.7, .16, .025), (.8, .1, .02)):
        d.ellipse((S * (x - r), S * (y - r), S * (x + r), S * (y + r)), fill=rgb("#FFF3C4"))
    return im


def clock(px):
    im, d, S = canvas(px)
    c = S / 2
    d.ellipse((S * .04, S * .04, S * .96, S * .96), fill=rgb(GOLD))
    d.ellipse((S * .1, S * .1, S * .9, S * .9), fill=rgb("#FFFDF5"))
    for i in range(12):
        a = i * math.pi / 6
        r0 = S * (.32 if i % 3 else .28)
        d.line((c + r0 * math.sin(a), c - r0 * math.cos(a), c + S * .37 * math.sin(a), c - S * .37 * math.cos(a)),
               fill=rgb(NAVY), width=int(S * (.04 if i % 3 == 0 else .02)))
    # five to midnight
    d.line((c, c, c, c - S * .3), fill=rgb(NAVY), width=int(S * .05))
    a = -math.pi / 6 * .35
    d.line((c, c, c + S * .34 * math.sin(a), c - S * .34 * math.cos(a)), fill=rgb("#E0457B"), width=int(S * .03))
    d.ellipse((c - S * .05, c - S * .05, c + S * .05, c + S * .05), fill=rgb(NAVY))
    return im


def party_hat(px, color="#8E6BEF", stripe=GOLD):
    im, d, S = canvas(px)
    tri = [(S * .5, S * .1), (S * .2, S * .88), (S * .8, S * .88)]
    d.polygon(tri, fill=rgb(color))
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).polygon(tri, fill=255)
    st = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(st)
    for y in (.38, .6, .8):
        sd.polygon([(0, S * y), (S, S * (y - .14)), (S, S * (y - .07)), (0, S * (y + .07))], fill=rgb(stripe))
    st.putalpha(ImageChops.multiply(st.getchannel("A"), m))
    im.alpha_composite(st)
    d.ellipse((S * .15, S * .82, S * .85, S * .96), fill=rgb("#FF5C9A"))
    d.ellipse((S * .41, S * .0, S * .59, S * .18), fill=rgb("#FFF3C4"))
    return im


def popper(px):
    im, d, S = canvas(px)
    lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.polygon([(S * .3, S * .4), (S * .7, S * .4), (S * .54, S * .96), (S * .46, S * .96)], fill=rgb("#FF5C9A"))
    for y in (.55, .72):
        ld.line((S * .35, S * y, S * .65, S * y), fill=rgb(GOLD), width=int(S * .04))
    im.alpha_composite(lay.rotate(35, resample=Image.BICUBIC, center=(S / 2, S * .6)))
    d = ImageDraw.Draw(im)
    random.seed(3)
    cols = ["#F2C14E", "#6FC3FF", "#8E6BEF", "#7EE2A8", "#FF5C9A"]
    for i in range(14):
        a = -math.pi * (.15 + .6 * random.random())
        r = S * (.2 + .25 * random.random())
        x, y = S * .62 + r * math.cos(a) * 1.0, S * .38 + r * math.sin(a)
        w = S * .03
        d.rectangle((x - w, y - w * 1.6, x + w, y + w * 1.6), fill=rgb(cols[i % 5]))
    return im


def disco(px):
    im, d, S = canvas(px)
    c = S / 2
    d.line((c, 0, c, S * .1), fill=rgb("#B0B6C3"), width=int(S * .02))
    ball = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(ball)
    n = 9
    for gy in range(n):
        for gx in range(n):
            x0, y0 = S * (.08 + gx * .84 / n), S * (.1 + gy * .84 / n)
            v = 150 + int(90 * (1 - ((gx - 2.5) ** 2 + (gy - 2.5) ** 2) / 60))
            col = (v, v, min(255, v + 20), 255) if (gx + gy) % 3 else (255, 236, 170, 255)
            bd.rectangle((x0 + 1, y0 + 1, x0 + S * .84 / n - 1, y0 + S * .84 / n - 1), fill=col)
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).ellipse((S * .08, S * .1, S * .92, S * .94), fill=255)
    ball.putalpha(ImageChops.multiply(ball.getchannel("A"), m))
    im.alpha_composite(ball)
    im.alpha_composite(star(int(px * .3), "#FFFFFF", 4, .25), (int(S * .14), int(S * .14)))
    return im


def confetti(w, h, n, seed, alpha=255):
    random.seed(seed)
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cols = ["#F2C14E", "#6FC3FF", "#8E6BEF", "#7EE2A8", "#FF5C9A", "#FFFFFF"]
    for _ in range(n):
        x, y = random.uniform(0, w) * SS, random.uniform(0, h) * SS
        col = rgb(random.choice(cols), alpha)
        if random.random() < .5:
            r = random.uniform(1.5, 3) * SS
            d.ellipse((x - r, y - r, x + r, y + r), fill=col)
        else:
            a = random.uniform(0, math.pi)
            L = random.uniform(3, 6) * SS
            d.line((x - L * math.cos(a), y - L * math.sin(a), x + L * math.cos(a), y + L * math.sin(a)), fill=col,
                   width=int(2.2 * SS))
    return down(im, (w, h))


def make_newyear():
    tid = "newyear"
    for key in themes.TOOL_ICON_KEYS:
        save(ny_icon(key), tid, "icons", f"{key}.png")
    head = {
        "capture": firework(96, FW_GOLD),
        "copy": cheers(96),
        "save": champagne(96),
        "delete": popper(96),
        "options": clock(96),
        "help": party_hat(96),
        "themes": disco(96),
        "pin": star(96, GOLD),
        "ocr": balloon(96, "#6FC3FF"),
        "record": firework(96, FW_PINK, rays=12),
    }
    for k, im in head.items():
        save(down(im, (96, 96)), tid, "icons", f"{k}.png")
    save(down(firework(200, FW_GOLD), (200, 200)), tid, "deco", "firework.png")
    save(down(firework(160, FW_PINK, 12), (160, 160)), tid, "deco", "firework_pink.png")
    save(down(firework(160, FW_BLUE, 14), (160, 160)), tid, "deco", "firework_blue.png")
    save(down(cheers(200), (200, 200)), tid, "deco", "cheers.png")
    save(down(clock(160), (160, 160)), tid, "deco", "clock.png")
    save(down(party_hat(130), (130, 130)), tid, "deco", "party_hat.png")
    save(down(popper(140), (140, 140)), tid, "deco", "popper.png")
    bl = Image.new("RGBA", (160 * SS, 200 * SS), (0, 0, 0, 0))
    for x, y, c in ((0, 30, "#8E6BEF"), (60, 0, GOLD), (36, 60, "#EC4F8C")):
        bl.alpha_composite(balloon(110, c), (x * SS, y * SS))
    save(down(bl, (160, 200)), tid, "deco", "balloons.png")
    # 9-slice frame: midnight-blue band with a gold line and gold confetti; patterns repeat every 24 px
    S, B = 240, 36
    fr = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(fr)
    d.rounded_rectangle((0, 0, S * SS - 1, S * SS - 1), radius=14 * SS, fill=rgb(NAVY))
    d.rectangle((B * SS, B * SS, (S - B) * SS - 1, (S - B) * SS - 1), fill=(0, 0, 0, 0))
    d.rounded_rectangle((5 * SS, 5 * SS, (S - 5) * SS, (S - 5) * SS), radius=10 * SS, outline=rgb(GOLD), width=2 * SS)
    d.rectangle(((B - 5) * SS, (B - 5) * SS, (S - B + 5) * SS, (S - B + 5) * SS), outline=rgb(GOLD), width=3 * SS)
    cols = ["#F2C14E", "#6FC3FF", "#FF5C9A"]
    for i in range(B + 12, S - B, 24):
        for j, (x, y) in enumerate(((i, B / 2), (i, S - B / 2), (B / 2, i), (S - B / 2, i))):
            r = 4
            d.polygon([(x * SS, (y - r) * SS), ((x + r * .6) * SS, y * SS), (x * SS, (y + r) * SS),
                       ((x - r * .6) * SS, y * SS)], fill=rgb(GOLD))
            for dx, col in ((-7, cols[1]), (7, cols[2])):
                xx, yy = (x + dx, y) if j < 2 else (x, y + dx)
                d.ellipse(((xx - 1.6) * SS, (yy - 1.6) * SS, (xx + 1.6) * SS, (yy + 1.6) * SS), fill=rgb(col))
    fr = down(fr, (S, S))
    for x, y in ((B / 2, B / 2), (S - B / 2, B / 2), (B / 2, S - B / 2), (S - B / 2, S - B / 2)):
        fr.alpha_composite(down(star(28, GOLD), (24, 24)), (int(x - 12), int(y - 12)))
    save(fr, tid, "frame.png")
    # header: fireworks over a city skyline, confetti
    random.seed(21)
    W, H = 360, 88
    hd = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd.alpha_composite(confetti(W - 40, H, 40, 8))
    for x, y, s, cols in ((150, 6, 44, FW_GOLD), (206, 30, 30, FW_PINK), (250, 2, 50, FW_BLUE), (306, 22, 40, FW_GOLD)):
        hd.alpha_composite(down(firework(s * 2, cols, 14), (s, s)), (x, y))
    sky = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sky)
    x = 140
    random.seed(4)
    while x < W:
        bw, bh = random.randint(12, 24), random.randint(16, 34)
        sd.rectangle((x * SS, (H - bh) * SS, (x + bw) * SS, H * SS), fill=rgb("#2B2766", 230))
        for wy in range(H - bh + 4, H - 3, 6):
            for wx in range(x + 3, x + bw - 2, 5):
                if random.random() < .45:
                    sd.rectangle((wx * SS, wy * SS, (wx + 2) * SS, (wy + 2) * SS), fill=rgb("#FFE08A"))
        x += bw + 1
    hd.alpha_composite(down(sky, (W, H)))
    save(hd, tid, "header.png")
    # canvas: fireworks, balloons and confetti in the upper right corner
    W, H = 480, 380
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cv.alpha_composite(confetti(W, H, 120, 12))
    for x, y, s, cols in ((150, 10, 170, FW_GOLD), (40, 150, 110, FW_PINK), (300, 170, 120, FW_BLUE),
                          (20, 10, 80, FW_BLUE), (200, 190, 80, FW_GOLD)):
        cv.alpha_composite(down(firework(s, cols, 16), (s, s)), (x, y))
    cv.alpha_composite(down(bl, (160, 200)), (W - 165, 0))
    cv.putalpha(cv.getchannel("A").point(lambda v: v * 0.75))
    save(cv, tid, "canvas.png")


def make_previews():
    found, errors = themes.discover([(OUT, "builtin")])
    assert not errors, errors
    for tid in ("winter", "christmas", "newyear"):
        im = themes.make_preview(found[tid], mc.theme_icon, (520, 330), mc.frame_font, lang="zh")
        save(im.convert("RGB"), tid, "preview.png")


if __name__ == "__main__":
    make_winter()
    make_christmas()
    make_newyear()
    make_previews()
    print("holiday themes written to", OUT)
