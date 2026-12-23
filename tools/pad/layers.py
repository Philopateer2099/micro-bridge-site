# Turns the raw renders into the pictures the page uses, and works out where each key is.
#   uv run --with numpy --with pillow python layers.py <work dir> <site dir> [rest|light|down|dial|window ...]
# rest.raw   the pad at rest        -> public/pad/pad.* and pad-s.*, and light.*
# down.raw   everything pressed     -> public/pad/down.*   (loaded after the page)
# dial-*.raw 36 turns of the dial   -> public/pad/dial.*   (loaded after the page)
# light.* is one sheet of see-through masks: two rows of colour (CSS fills them with the session's
# colour), then two rows of white, for the hot middle and the shine on the cap.
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image
from look import EXPO, light, nlm, tone

work, site, parts = sys.argv[1], sys.argv[2], sys.argv[3:] or ["rest", "light", "down", "dial"]
out = os.path.join(site, "public/pad"); os.makedirs(out, exist_ok=True)
N = 1440
TILT, DIST, VIEW, CX, CY = math.radians(10.5), 900.0, 134.0, 0.0, -0.5  # the same numbers as render.swift
ST, CT = math.sin(TILT), math.cos(TILT)

def project(x, y, z):  # millimetres -> 0..1 across the picture
    v = np.array([x - CX, y - CY, z]) + np.array([0, ST, -CT]) * DIST
    depth = v @ np.array([0, ST, -CT])
    return 0.5 + v[0] / depth * DIST / VIEW, 0.5 - v @ np.array([0, CT, ST]) / depth * DIST / VIEW

def box(x, y, hw, hh, z0, z1):
    p = [project(x + a * hw, y + b * hh, z) for a in (-1, 1) for b in (-1, 1) for z in (z0, z1)]
    xs, ys = [q[0] for q in p], [q[1] for q in p]
    return [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)]

# The dial's window in the full picture, in pixels: render.swift draws only this for each turn.
d = box(-28.5, 28.5, 8.9, 8.9, 1, 16)
DIAL = [round(d[0] * N) - 10, round(d[1] * N) - 8, round(d[2] * N) + 20, round(d[3] * N) + 16]
if "window" in parts: print(*DIAL); sys.exit()

def load(name, w, h): return np.fromfile(f"{work}/{name}.raw", dtype=np.float32).reshape(2, h, w, 14)

def soft(a, r, times=3):
    for _ in range(times):
        for ax in (0, 1):
            p = [(0, 0)] * a.ndim; p[ax] = (r + 1, r)
            c = np.cumsum(np.pad(a, p, mode="edge"), axis=ax, dtype=np.float64); n = 2 * r + 1
            s = [slice(None)] * a.ndim; t = list(s); s[ax] = slice(n, None); t[ax] = slice(None, -n)
            a = ((c[tuple(s)] - c[tuple(t)]) / n).astype(np.float32)
    return a

def e0(raw):  # the desk's brightness away from the pad
    m = raw.mean(0); return np.percentile((m[..., 4] / np.maximum(m[..., 11], 1e-3))[m[..., 11] > 0.99], 98)

def picture(raw, e):
    cov = raw[..., 3:4].mean(0)
    a, b = (tone(h[..., :3] / np.maximum(h[..., 3:4], 1e-3)) for h in raw)
    pad = nlm(a, b)
    if e is None: return np.concatenate([np.clip(pad, 0, 1), np.ones_like(cov)], -1)
    w = raw[..., 11:12].mean(0); lit = raw[..., 4:5].mean(0) / e
    keep = soft(w, 6)
    shade = np.where(keep > 1e-3, 1 - soft(lit, 6) / np.maximum(keep, 1e-3), 0)
    shade = np.clip(shade * 1.06 - 0.06, 0, 1)
    k = np.minimum(np.arange(N), np.arange(N)[::-1])  # the shadow is gone before the picture ends
    shade = shade * np.clip(np.minimum(k[None, :], k[:, None]) / 120.0, 0, 1)[..., None] ** 1.5 * 0.85
    al = cov + (1 - cov) * shade
    return np.clip(np.concatenate([pad * cov / np.maximum(al, 1e-4), al], -1), 0, 1)

def save(arr, name, q, qa, size=None):
    h, w = arr.shape[:2]
    if size:  # shrink with the see-through part weighed in, so edges stay clean
        pre = np.concatenate([arr[..., :3] * arr[..., 3:], arr[..., 3:]], -1)
        ch = [np.asarray(Image.fromarray(pre[..., c].astype(np.float32), "F").resize((size, size), Image.LANCZOS)) for c in range(4)]
        arr = np.clip(np.stack(ch, -1), 0, 1); arr[..., :3] = np.clip(arr[..., :3] / np.maximum(arr[..., 3:], 1e-4), 0, 1); h = w = size
    # AVIF gets 10 bits a colour, so slow gradients do not band. WebP has 8: it gets half a step of grain instead.
    png = f"{work}/{name}.png"
    raw = (arr * 65535 + 0.5).astype("<u2").tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba64le", "-s", f"{w}x{h}", "-i", "-", png], input=raw, check=True)
    subprocess.run(["avifenc", "-d", "10", "-y", "444", "-q", str(q), "--qalpha", str(qa), "-s", "3", "-j", "8", png, f"{out}/{name}.avif"], check=True, stdout=subprocess.DEVNULL)
    g = np.random.default_rng(1); grain = g.random(arr.shape, np.float32) - 0.5
    grain[(arr <= 0) | (arr >= 1)] = 0
    Image.fromarray((arr * 255 + grain).round().clip(0, 255).astype(np.uint8), "RGBA").save(f"{out}/{name}.webp", quality=min(q + 14, 92), alpha_quality=qa, method=6)
    print(name, f"{w}x{h}", *(f"{x} {os.path.getsize(f'{out}/{name}.{x}') / 1024:.0f} KB" for x in ("avif", "webp")), flush=True)

KEYS = [(-9.5, 28.5), (9.5, 28.5), (-28.5, 9.5), (-9.5, 9.5), (9.5, 9.5), (28.5, 9.5)]
ACTS = {"fast": (-28.5, -9.5), "approve": (-9.5, -9.5), "decline": (9.5, -9.5), "fork": (28.5, -9.5), "mic": (0, -28.5), "send": (28.5, -28.5)}
boxes = {"case": box(0, 0, 53, 53, -12, 1.5), "dial": box(-28.5, 28.5, 8.7, 8.7, 3, 16), "stick": box(28.5, 28.5, 8.7, 8.7, 1, 13), "touch": box(-28.5, -28.5, 8.8, 8.8, 0, 0)}
for i, (x, y) in enumerate(KEYS): boxes[f"a{i}"] = box(x, y, 8.8, 8.8, 5, 10.7)
for n, (x, y) in ACTS.items(): boxes[n] = box(x, y, 18.3 if n == "mic" else 8.8, 8.8, 5, 10.7)
tops = {n: project(x, y, 9.8) for n, (x, y) in ACTS.items()}

CELL = 640
corner = [[int(np.clip(round(c * N) - CELL // 2, 0, N - CELL)) for c in project(x, y, 6)] for x, y in KEYS]

def dial_shape():  # only the dial itself, with a soft edge: no rectangle to line up with the picture under it
    x0, y0, w, h = DIAL
    yy, xx = np.mgrid[0:h, 0:w]; cut = np.zeros((h, w), np.float32)
    for z in np.linspace(1.2, 16, 80):
        (cx, cy), (rx, _) = project(-28.5, 28.5, z), project(-28.5 + 8.7, 28.5, z); r = (rx - cx) * N
        dist = np.hypot(xx + 0.5 + x0 - cx * N, (yy + 0.5 + y0 - cy * N) / CT)
        cut = np.maximum(cut, np.clip((r + 3.5 - dist) / 2.5, 0, 1))
    return cut

if "rest" in parts or "light" in parts:
    rest = load("rest", N, N)
    if "rest" in parts:
        base = picture(rest, e0(rest))
        save(base, "pad", 80, 80); save(base, "pad-s", 78, 80, size=840)
    if "light" in parts:
        # The lights lie over the dial at every angle, so on it they are the average of all its turns.
        x0, y0, w, h = DIAL; turns = [f"dial-{n * 10}-up" for n in range(36)]
        if all(os.path.exists(f"{work}/{f}.raw") for f in turns):
            mean = sum(load(f, w, h)[..., 5:11] for f in turns) / 36; cut = dial_shape()[..., None]
            spot = rest[:, y0:y0 + h, x0:x0 + w, 5:11]; spot += (mean - spot) * cut
        k = np.minimum(np.arange(CELL), np.arange(CELL)[::-1]) / 90.0
        fade = np.clip(np.minimum(k[:, None], k[None, :]), 0, 1); fade = (fade * fade * (3 - 2 * fade))[..., None]
        sheet = np.ones((CELL * 4, CELL * 3, 4), np.float32); sheet[..., 3] = 0
        for i, (x0, y0) in enumerate(corner):
            c = rest[:, y0:y0 + CELL, x0:x0 + CELL]
            m = np.clip(nlm(light(c[0], i), light(c[1], i)), 0, 1) * fade
            m = np.where(m < 0.004, 0, m); r, q = divmod(i, 3)
            for part in (0, 1): sheet[(r + 2 * part) * CELL:(r + 2 * part + 1) * CELL, q * CELL:(q + 1) * CELL, 3] = m[..., part]
        save(sheet, "light", 60, 72)
    del rest

if "down" in parts and os.path.exists(f"{work}/down.raw"):
    raw = load("down", N, N); save(picture(raw, e0(raw)), "down", 72, 60); del raw

if "dial" in parts and os.path.exists(f"{work}/dial-0-up.raw"):
    x0, y0, w, h = DIAL
    cut = dial_shape()
    big = np.zeros((h * 6, w * 8, 4), np.float32)
    for n in range(48):
        f = f"dial-{n * 10}-up" if n < 36 else f"dial-{(n - 36) * 30}-down"
        p = picture(load(f, w, h), None); p[..., 3] = cut
        p[cut == 0, :3] = 0.8
        big[(n // 8) * h:(n // 8 + 1) * h, (n % 8) * w:(n % 8 + 1) * w] = p
    save(big, "dial", 60, 60)

pc = lambda v, n=3: [round(float(x) * 100, n) for x in v]
json.dump({"boxes": {k: pc(b) for k, b in boxes.items()}, "legends": {k: pc(t) for k, t in tops.items()},
           "lights": [pc([x / N, y / N], 5) for x, y in corner], "cell": round(CELL / N * 100, 5), "dial": pc([v / N for v in DIAL], 5)}, open(os.path.join(site, "src/pad-map.json"), "w"), indent=1)
