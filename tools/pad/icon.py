import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from look import lamp, nlm, tone
W, OUT, SITE = sys.argv[1:4]; N = 920; PPM = N / 74
x = np.fromfile(W + "/icon.raw", dtype=np.float32).reshape(2, N, N, 14)
base = nlm(*(tone(a[..., :3] / np.maximum(a[..., 3:4], 1e-3)) for a in x)); cov = np.clip(x.mean(0)[..., 3:4], 0, 1)
C = {"w": (255, 253, 248), "b": (77, 104, 255), "a": (255, 122, 26), "g": (30, 255, 98), "r": (255, 36, 80)}; LIT = "bagwrb"
M = [lamp(x, i, PPM) for i in range(6)]
def light(y, k=1.0):
    for m, c in zip(M, LIT):
        col = m[..., :1] ** k; y = y * (1 - col) + np.array(C[c], np.float32) / 255 * col; y = y * (1 - m[..., 1:]) + m[..., 1:]
    return y
ys, xs = np.where(cov[..., 0] > .5); box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
def rgba(y): return Image.fromarray((np.clip(np.concatenate([y, cov], -1), 0, 1) * 255).round().astype(np.uint8), "RGBA").crop(box)
v = base.mean(-1, keepdims=True); dark = 0.30 * v ** 7 * (base / np.maximum(v, 1e-3)) ** 1.6 + 0.02
white_case, dark_case = rgba(light(base)), rgba(light(dark, 1.25))
S = 1024
def place(im, side): # a tile 82.4% of the icon, as macOS wants, with a soft shadow
    c = Image.new("RGBA", (S, S)); im = im.resize((side, round(side * im.height / im.width)), Image.LANCZOS); at = ((S - im.width) // 2, (S - im.height) // 2)
    sh = Image.new("RGBA", (S, S)); sh.paste((0, 0, 0, 110), (at[0], at[1] + 12), im.getchannel("A")); c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14))); c.alpha_composite(im, at); return c
def tile(top, bot, side=844):
    k = 4; m = Image.new("L", (side * k // 2,) * 2); ImageDraw.Draw(m).rounded_rectangle((0, 0, m.width - 1, m.height - 1), int(m.width * .225), fill=255); m = m.resize((side, side), Image.LANCZOS)
    g = np.linspace(0, 1, side)[:, None, None]; a = (np.array(top) * (1 - g) + np.array(bot) * g) * np.ones((side, side, 1)); im = Image.fromarray(a.round().astype(np.uint8), "RGB").convert("RGBA"); im.putalpha(m); return im
t = tile((44, 46, 54), (13, 14, 17)) 
# the landscape case: the same light, from the six-key scene's own render
six = np.fromfile(W + "/icon-six.raw", dtype=np.float32).reshape(2, 780, 1000, 14); sb = nlm(*(tone(a[..., :3] / np.maximum(a[..., 3:4], 1e-3)) for a in six)); sc = np.clip(six.mean(0)[..., 3:4], 0, 1)
M = [lamp(six, i, 1000 / 75) for i in range(6)]; sy = light(sb); yy, xx = np.where(sc[..., 0] > .5)
land = Image.fromarray((np.clip(np.concatenate([sy, sc], -1), 0, 1) * 255).round().astype(np.uint8), "RGBA").crop((xx.min(), yy.min(), xx.max() + 1, yy.max() + 1))
w = 690; land = land.resize((w, round(w * land.height / land.width)), Image.LANCZOS); at = ((844 - w) // 2, (844 - land.height) // 2)
sh = Image.new("RGBA", t.size); sh.paste((0, 0, 0, 150), (at[0], at[1] + 18), land.getchannel("A")); sh = sh.filter(ImageFilter.GaussianBlur(18)); a = t.getchannel("A"); t.alpha_composite(sh); t.alpha_composite(land, at); t.putalpha(a)
def edge(im, side=844):  # a thin light line, so a dark tile shows on a dark desktop
    k = 2; l = Image.new("L", (side * k,) * 2); ImageDraw.Draw(l).rounded_rectangle((0, 0, side * k - 1, side * k - 1), int(side * k * .225), outline=70, width=4 * k); l = l.resize((side, side), Image.LANCZOS)
    im = im.resize((side, side), Image.LANCZOS); a = im.getchannel("A"); o = Image.new("RGBA", im.size, (255, 255, 255, 0)); o.putalpha(l); im.alpha_composite(o); im.putalpha(a); return im
t = edge(t); dark_case = edge(dark_case)
big = {"A": place(white_case, 844), "B": place(dark_case, 844), "C": place(t, 844)}
# 32 and 16 are drawn, not shrunk: every edge sits on a pixel.
def small(n, opt):
    k = 16; im = Image.new("RGBA", (n * k, n * k)); d = ImageDraw.Draw(im)
    def rr(x0, y0, w, h, r, f): d.rounded_rectangle((x0 * k, y0 * k, (x0 + w) * k - 1, (y0 + h) * k - 1), r * k, fill=f)
    WHITE, DARK, LINE = (206, 211, 221, 255), (27, 29, 35, 255), (74, 78, 90, 255)
    if opt == "C":
        T, tx, cw, ch, cx, cy, s, g, m = (30, 1, 26, 18, 3, 7, 6, 2, 2) if n == 32 else (15, 0, 13, 9, 1, 3, 3, 1, 1)
        rr(tx, tx, T, T, T * .22, LINE); rr(tx + 1, tx + 1, T - 2, T - 2, T * .22 - 1, DARK); rr(cx, cy, cw, ch, n / 9, WHITE); X, Y, gx, gy = cx + m, cy + m, g, g
    else:
        rr(0, 0, n, n, n * .22, WHITE if opt == "A" else LINE); opt == "A" or rr(1, 1, n - 2, n - 2, n * .22 - 1, DARK); s, gx, gy, X, Y = (8, 2, 2, 2, 7) if n == 32 else (4, 1, 2, 1, 3)
    for i, c in enumerate(LIT):
        f = C[c]; q, r = i % 3, i // 3
        if c == "w" and opt != "B": f = (255, 255, 255)
        px, py = X + q * (s + gx), Y + r * (s + gy); rr(px, py, s, s, s * .25, f + (255,))
        if n == 32: rr(px + s / 2 - 1, py + 1, 2, 1, .5, tuple(round(v + (255 - v) * .55) for v in f) + (255,))
    return im.resize((n, n), Image.BOX)
F = lambda z: ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", z)
NAMES = {"A": "A  White case: the pad itself", "B": "B  Dark case: the lights stand out most", "C": "C  White case on a dark tile: closest to today"}
RW, RH = 1290, 640; sheet = Image.new("RGB", (RW, RH * 3), (236, 237, 240)); d = ImageDraw.Draw(sheet)
for r, o in enumerate("ABC"):
    y = r * RH; d.rectangle((960, y, RW, y + RH), fill=(30, 31, 35)); d.text((40, y + 24), NAMES[o], font=F(26), fill=(20, 20, 24))
    imgs = {512: big[o].resize((512, 512), Image.LANCZOS), 128: big[o].resize((128, 128), Image.LANCZOS), 32: small(32, o), 16: small(16, o)}
    for z, im in imgs.items(): im.save(f"{OUT}/icon-{o}-{z}.png")
    big[o].save(f"{OUT}/icon-{o}-1024.png")
    sheet.paste(imgs[512], (30, y + 80), imgs[512])
    for px, ink in ((590, (90, 90, 96)), (990, (170, 170, 176))):
        sheet.paste(imgs[128], (px, y + 90), imgs[128]); d.text((px, y + 226), "128", font=F(17), fill=ink)
        sheet.paste(imgs[32], (px + 170, y + 120), imgs[32]); d.text((px + 172, y + 226), "32", font=F(17), fill=ink)
        sheet.paste(imgs[16], (px + 230, y + 128), imgs[16]); d.text((px + 230, y + 226), "16", font=F(17), fill=ink)
        for z, qx, s in ((32, px, 5), (16, px + 180, 7)):
            e = imgs[z].resize((z * s, z * s), Image.NEAREST); sheet.paste(e, (qx, y + 330), e)
        d.text((px, y + 510), "32 and 16, enlarged", font=F(17), fill=ink)
    d.text((36, y + 604), "512", font=F(17), fill=(90, 90, 96))
sheet.save(OUT + "/icon-options.png")
