# The look: how light in the model becomes a picture, and how the grain is taken out.
#
# Grain:  It was rendered as two halves: where they differ is noise, and each
# half is averaged with the look-alike spots that the other half finds (non-local means).
import os, subprocess
import numpy as np
from PIL import Image

EXPO = 1.06   # exposure of the unlit pad
COOL = np.array([0.965, 1.0, 1.045], np.float32)  # a cool white, like the real case
GAIN = 7.0    # how bright the key lights are

def tone(x):  # linear light -> what the screen shows, with a soft shoulder instead of blown whites
    x = np.maximum(x * EXPO * COOL, 0); k = 0.62
    y = np.where(x < k, x, k + (1 - k) * (1 - np.exp(-(x - k) / (1 - k))))
    return np.where(y <= 0.0031308, y * 12.92, 1.055 * np.maximum(y, 1e-9) ** (1 / 2.4) - 0.055).astype(np.float32)

def light(a, i):  # one key's light -> how much of its colour to lay over the pad, and how much white over that
    L = a[..., 5 + i:6 + i] * GAIN
    # Inside a key with its own lamp the neighbours' spill steps back, so six lit keys do not grey each other.
    others = np.delete(a[..., 5:11], i, axis=-1).max(-1, keepdims=True) * GAIN
    spill = L / (1 + 0.5 * np.maximum(others / np.maximum(L, 1e-3) - 1.5, 0))
    colour = 1 - np.exp(-2.3 * spill)
    hot = 0.90 * (1 - np.exp(-0.40 * np.maximum(L - 1.0, 0)))
    shine = np.clip(a[..., 12:13] * 1.5, 0, 0.75) * np.clip(L * 1.5, 0, 1)
    return np.concatenate([colour, 1 - (1 - hot) * (1 - shine)], -1).astype(np.float32)

def box(a, r):
    k = 2 * r + 1
    for ax in (0, 1):
        p = [(0, 0)] * a.ndim; p[ax] = (r, r)
        c = np.pad(a, p, mode="edge"); s = np.zeros_like(a)
        n = a.shape[ax]
        for i in range(k): s += np.take(c, np.arange(i, i + n), axis=ax)
        a = s / k
    return a

def nlm(a, b, reach=6, patch=1, k=0.55):
    a, b = a.astype(np.float32), b.astype(np.float32)
    v = box(((a - b) ** 2).mean(-1) / 2, 3) + 1e-9
    H, W, _ = a.shape
    oa, ob = np.zeros_like(a), np.zeros_like(b); wa = np.zeros((H, W, 1), np.float32); wb = wa.copy()
    pad = lambda x: np.pad(x, [(reach, reach), (reach, reach)] + [(0, 0)] * (x.ndim - 2), mode="reflect")
    A, B, V = pad(a), pad(b), pad(v)
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            if dx * dx + dy * dy > reach * reach + 1: continue
            s = (slice(reach + dy, reach + dy + H), slice(reach + dx, reach + dx + W))
            q, u = V[s], 1.0 / (1e-7 + k * k * (v + V[s]))
            for x, X, y, Y, out, wt in ((a, A, b, B, ob, wb), (b, B, a, A, oa, wa)):
                d = (((x - X[s]) ** 2).mean(-1) - (v + np.minimum(v, q))) * u
                w = np.exp(-np.maximum(box(d, patch), 0))[..., None]
                out += w * Y[s]; wt += w
    return (oa / wa + ob / wb) / 2

def blur(a, s):  # a soft Gaussian, s pixels wide
    k = int(3 * s) + 1; t = np.exp(-np.arange(-k, k + 1) ** 2 / (2 * s * s)); t /= t.sum()
    for ax in (0, 1): a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, k, mode="edge"), t, "valid"), ax, a)
    return a.astype(np.float32)

def lamp(x, i, ppm):  # light() for a key seen small: the colour fills the cap, and the white is one small soft spot
    L = nlm(*(a[..., 5 + i:6 + i] * GAIN for a in x))[..., 0]; B = blur(L, 1.6 * ppm)
    # A cap belongs to its own lamp, lit or not: a neighbour's colour stops at its edge.
    wide = [blur(x.mean(0)[..., 5 + j] * GAIN, 1.6 * ppm) ** 2 for j in range(6)]
    colour = (1 - np.exp(-(blur(L, 0.18 * ppm) / 0.22) ** 1.5)) * wide[i] / np.maximum(sum(wide), 1e-9)
    hot = 0.55 * np.clip(B / B.max() * 2 - 1, 0, 1) ** 1.5
    shine = np.clip(x.mean(0)[..., 12] * 0.9, 0, 0.45) * np.clip(L * 1.5, 0, 1) * wide[i] / np.maximum(sum(wide), 1e-9)
    return np.stack([colour, 1 - (1 - hot) * (1 - shine)], -1).astype(np.float32)

def save(arr, tmp, to, q, qa, size=None):  # to.avif and to.webp; tmp.png is left behind
    h, w = arr.shape[:2]
    if size:  # shrink with the see-through part weighed in, so edges stay clean
        pre = np.concatenate([arr[..., :3] * arr[..., 3:], arr[..., 3:]], -1)
        ch = [np.asarray(Image.fromarray(pre[..., c].astype(np.float32), "F").resize((size, size), Image.LANCZOS)) for c in range(4)]
        arr = np.clip(np.stack(ch, -1), 0, 1); arr[..., :3] = np.clip(arr[..., :3] / np.maximum(arr[..., 3:], 1e-4), 0, 1); h = w = size
    # AVIF gets 10 bits a colour, so slow gradients do not band. WebP has 8: it gets half a step of grain instead.
    png = f"{tmp}.png"
    raw = (arr * 65535 + 0.5).astype("<u2").tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba64le", "-s", f"{w}x{h}", "-i", "-", png], input=raw, check=True)
    subprocess.run(["avifenc", "-d", "10", "-y", "444", "-q", str(q), "--qalpha", str(qa), "-s", "3", "-j", "8", png, f"{to}.avif"], check=True, stdout=subprocess.DEVNULL)
    g = np.random.default_rng(1); grain = g.random(arr.shape, np.float32) - 0.5
    grain[(arr <= 0) | (arr >= 1)] = 0
    Image.fromarray((arr * 255 + grain).round().clip(0, 255).astype(np.uint8), "RGBA").save(f"{to}.webp", quality=min(q + 14, 92), alpha_quality=qa, method=6)
    print(os.path.basename(to), f"{w}x{h}", *(f"{x} {os.path.getsize(f'{to}.{x}') / 1024:.0f} KB" for x in ("avif", "webp")), flush=True)
