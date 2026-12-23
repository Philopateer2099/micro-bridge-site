# Turns the raw renders into the pictures the page uses, and works out where each key is.
#   uv run --with numpy --with pillow python layers.py <work dir> <site dir>
# rest.raw   the pad at rest        -> public/pad/pad.{avif,webp} and pad-s.*
# down.raw   everything pressed     -> public/pad/down.*   (loaded after the page)
# dial.raw   36 turns of the dial   -> public/pad/dial.*   (loaded after the page)
# The six lights become one sheet of see-through masks, public/pad/light.*; CSS gives them their colour.
import json, math, os, sys
import numpy as np
from PIL import Image

work, site = sys.argv[1], sys.argv[2]
out = os.path.join(site, "public/pad"); os.makedirs(out, exist_ok=True)
N = 1440
TILT, DIST, VIEW, CX, CY = math.radians(20), 900.0, 134.0, 0.0, -1.0
EXPO, GAIN = 0.90, 5.0
PAGE = 0.0033  # the page's own black, linear

def tone(x):
    x = np.maximum(x * EXPO, 0); k = 0.72
    y = np.where(x < k, x, k + (1 - k) * (1 - np.exp(-(x - k) / (1 - k))))
    return np.where(y <= 0.0031308, y * 12.92, 1.055 * np.maximum(y, 1e-9) ** (1 / 2.4) - 0.055)

def load(name, w, h): return np.fromfile(f"{work}/{name}.raw", dtype=np.float32).reshape(h, w, 12)

def blur(a, r):  # a small box blur, edges held
    k = 2 * r + 1
    for ax in (0, 1):
        p = [(0, 0)] * a.ndim; p[ax] = (r + 1, r)
        c = np.cumsum(np.pad(a, p, mode="edge"), axis=ax, dtype=np.float64)
        s = [slice(None)] * a.ndim; t = list(s); s[ax] = slice(k, None); t[ax] = slice(None, -k)
        a = ((c[tuple(s)] - c[tuple(t)]) / k).astype(np.float32)
    return a

def calm(x, r=2, eps=0.00045):  # guided filter: takes the grain out of flat areas and leaves edges alone
    g = tone(x).mean(-1, keepdims=True); y = tone(x)
    mg, my = blur(g, r), blur(y, r)
    cov = blur(g * y, r) - mg * my; var = blur(g * g, r) - mg * mg
    k = cov / (var + eps); b = my - k * mg
    return blur(k, r) * g + blur(b, r)

def picture(a, e0):
    cov = a[..., 3:4]
    lin = a[..., :3] / np.maximum(cov, 1e-3)
    pad = calm(lin)
    if a.shape[0] != N: pad = calm(lin, 3, 0.0009)
    else:  # the frosted case is plain, so it can take a stronger pass than the keys and the board
        (l, t), (r, _), (_, b) = project(-45.6, 45.6, 0), project(45.6, 0, 0), project(0, -45.6, 0)
        yy, xx = np.mgrid[0:N, 0:N] / N
        inner = np.minimum(np.minimum(xx - l + 0.012, r + 0.012 - xx), np.minimum(yy - t + 0.004, b + 0.004 - yy)) * N
        k = np.clip(-inner / 6, 0, 1)[..., None].astype(np.float32)
        pad = pad * (1 - k) + calm(lin, 6, 0.0012) * k
    desk = np.clip(a[..., 4:5] / np.maximum(a[..., 11:12], 1e-3) / e0, 0, 1)
    shade = 1.07 * np.clip(blur(np.where(a[..., 11:12] > 0.5, desk, 1.0), 3), 0, 1)
    shade = np.maximum(1.0 - shade, 0)
    h, w = shade.shape[:2]
    if w == N:  # the shadow is gone before the picture ends
        e = np.minimum(np.minimum(np.arange(w), np.arange(w)[::-1])[None, :], np.minimum(np.arange(h), np.arange(h)[::-1])[:, None]) / 110.0
        shade = shade * np.clip(e, 0, 1)[..., None] ** 1.5
    al = cov + (1 - cov) * shade * 0.8
    rgb = pad * cov / np.maximum(al, 1e-4)
    return np.clip(np.concatenate([rgb, al], -1), 0, 1)

def save(arr, name, q, qa=80, size=None):
    im = Image.fromarray((arr * 255).round().astype(np.uint8), "RGBA")
    if size: im = im.resize((size, round(size * im.height / im.width)), Image.LANCZOS)
    im.save(f"{out}/{name}.avif", quality=q, speed=2, subsampling="4:4:4")
    im.save(f"{out}/{name}.webp", quality=min(q + 12, 90), alpha_quality=qa, method=6)
    print(name, im.size, *(f"{x} {os.path.getsize(f'{out}/{name}.{x}') / 1024:.0f} KB" for x in ("avif", "webp")))

def project(x, y, z):  # millimetres -> 0..1 across the picture
    st, ct = math.sin(TILT), math.cos(TILT)
    v = np.array([x - CX, y - CY, z]); eye = -np.array([0, st, -ct]) * DIST
    d = v - eye
    depth = d @ np.array([0, st, -ct])
    return 0.5 + d[0] / depth * DIST / VIEW, 0.5 - d @ np.array([0, ct, st]) / depth * DIST / VIEW

def box(x, y, hw, hh, z0, z1):
    p = [project(x + a * hw, y + b * hh, z) for a in (-1, 1) for b in (-1, 1) for z in (z0, z1)]
    xs, ys = [q[0] for q in p], [q[1] for q in p]
    return [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)]

KEYS = [(-9.5, 28.5), (9.5, 28.5), (-28.5, 9.5), (-9.5, 9.5), (9.5, 9.5), (28.5, 9.5)]
# The dial's window in the full picture, in pixels: render.swift draws only this for each turn.
_d = box(-28.5, 28.5, 8.9, 8.9, 2, 16)
DIAL = [round(_d[0] * N) - 10, round(_d[1] * N) - 8, round(_d[2] * N) + 20, round(_d[3] * N) + 16]
if "window" in sys.argv[3:]: print(*DIAL); sys.exit()
boxes = {"case": box(0, 0, 53, 53, -12, 1.5), "dial": box(-28.5, 28.5, 8.7, 8.7, 3, 16), "stick": box(28.5, 28.5, 8.7, 8.7, 1, 13),
         "touch": box(-28.5, -28.5, 8.8, 8.8, 0, 0), "mic": box(0, -28.5, 18.55, 9.05, 5.5, 11.2), "send": box(28.5, -28.5, 9.05, 9.05, 5.5, 11.2)}
for i, (x, y) in enumerate(KEYS): boxes[f"a{i}"] = box(x, y, 9.05, 9.05, 5.5, 11.2)
for i, n in enumerate(["fast", "approve", "decline", "fork"]): boxes[n] = box(-28.5 + 19 * i, -9.5, 9.05, 9.05, 5.5, 11.2)
tops = {n: project(x, y, 9.9) for n, x, y in [("fast", -28.5, -9.5), ("approve", -9.5, -9.5), ("decline", 9.5, -9.5), ("fork", 28.5, -9.5), ("mic", 0, -28.5), ("send", 28.5, -28.5)]}

rest = load("rest", N, N)
e0 = np.percentile((rest[..., 4] / np.maximum(rest[..., 11], 1e-3))[rest[..., 11] > 0.99], 98)
if "rest" in sys.argv[3:] or len(sys.argv) < 4:
    base = picture(rest, e0)
    save(base, "pad", 72); save(base, "pad-s", 70, size=840)

# How much of a white light's glow each pixel shows on top of the unlit pad: that is the mask.
CELL = 640; HALF = CELL // 2
cov = rest[..., 3:4]
lin = rest[..., :3].mean(-1, keepdims=True) + (1 - cov) * PAGE / EXPO
sheet = np.zeros((CELL * 2, CELL * 3, 4), np.float32); sheet[..., :3] = 1
wy = np.minimum(np.arange(CELL), np.arange(CELL)[::-1]) / 90.0
fade = np.clip(np.minimum(wy[:, None], wy[None, :]), 0, 1); fade = fade * fade * (3 - 2 * fade)
cells = []
for i, (x, y) in enumerate(KEYS):
    L = rest[..., 5 + i:6 + i] * GAIN
    a = (tone(lin + L) - tone(lin)) / np.maximum(1 - tone(lin), 1e-3)
    a = np.clip(blur(a, 1), 0, 1)[..., 0]
    cx, cy = project(x, y, 6)
    x0 = int(np.clip(round(cx * N) - HALF, 0, N - CELL)); y0 = int(np.clip(round(cy * N) - HALF, 0, N - CELL))
    c = a[y0:y0 + CELL, x0:x0 + CELL] * fade
    sheet[(i // 3) * CELL:(i // 3 + 1) * CELL, (i % 3) * CELL:(i % 3 + 1) * CELL, 3] = np.where(c < 0.006, 0, c)
    cells.append([x0 / N, y0 / N])
if "light" in sys.argv[3:] or len(sys.argv) < 4:
    save(sheet, "light", 60, 70)
if os.path.exists(f"{work}/down.raw") and ("down" in sys.argv[3:] or len(sys.argv) < 4):
    save(picture(load("down", N, N), e0), "down", 66)

if os.path.exists(f"{work}/dial-0-up.raw") and ("dial" in sys.argv[3:] or len(sys.argv) < 4):
    w, h = DIAL[2:]
    big = np.zeros((h * 6, w * 8, 4), np.float32)
    for n in range(48):
        f = f"dial-{n * 10}-up" if n < 36 else f"dial-{(n - 36) * 30}-down"
        big[(n // 8) * h:(n // 8 + 1) * h, (n % 8) * w:(n % 8 + 1) * w] = picture(load(f, w, h), e0)
    save(big, "dial", 45)

json.dump({"boxes": {k: [round(v * 100, 3) for v in b] for k, b in boxes.items()}, "legends": {k: [round(v * 100, 3) for v in t] for k, t in tops.items()},
           "lights": [[round(v * 100, 3) for v in c] for c in cells], "cell": round(CELL / N * 100, 3), "dial": [round(v / N * 100, 4) for v in DIAL]}, open(os.path.join(site, "src/pad-map.json"), "w"), indent=1)
print(json.dumps(boxes)[:300])
