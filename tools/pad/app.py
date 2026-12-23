# The pictures in the app's window, from the same model: one pad with its lights off, what each lamp adds to it,
# and two single keys. The app colours the lamps itself, so every colour in the config file works.
#   uv run --with numpy --with pillow python app.py <work dir> <micro-bridge dir>
# Writes Sources/MicroUI/Pictures/*.avif and Sources/MicroUI/PadMap.swift. Set KEEP=1 to keep the raw renders.
import math, os, subprocess, sys
import numpy as np
from look import lamp, nlm, save, tone

work, app = sys.argv[1], sys.argv[2]
out = os.path.join(app, "Sources/MicroUI/Pictures"); os.makedirs(out, exist_ok=True)
PPM = 6  # pixels per millimetre: the window shows the pad at about 2.4 points a millimetre
TILT, DIST = math.radians(10.5), 900.0  # the same camera as render.swift
ST, CT = math.sin(TILT), math.cos(TILT)

def scene(name, cells, w, h, spp):
    W, H = round(w * PPM), round(h * PPM); raw = f"{work}/app-{name}.raw"
    if not os.path.exists(raw):
        env = dict(os.environ, **({"CELLS": cells} if cells else {}), VIEW=str(w), ASPECT=str(H / W), CX="0", CY="-0.5")
        subprocess.run([f"{work}/render", raw, str(W), str(spp)], check=True, env=env, stdout=subprocess.DEVNULL)
    x = np.fromfile(raw, dtype=np.float32).reshape(2, H, W, 14)
    if not os.environ.get("KEEP"): os.remove(raw)
    y = nlm(*(tone(a[..., :3] / np.maximum(a[..., 3:4], 1e-3)) for a in x)); cov = np.clip(x.mean(0)[..., 3:4], 0, 1)
    ys, xs = np.where(cov[..., 0] > 0.02); x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    def at(px, py, pz):  # millimetres -> pixels in the cut-out
        v = np.array([px, py + 0.5, pz]) + np.array([0, ST, -CT]) * DIST; d = v @ np.array([0, ST, -CT])
        return (0.5 + v[0] / d * DIST / w) * W - x0, H / 2 - v @ np.array([0, CT, ST]) / d * DIST / w * W - y0
    return x, np.concatenate([y, cov], -1)[y0:y1, x0:x1], (slice(y0, y1), slice(x0, x1)), at

def put(arr, name, q, qa): save(np.clip(arr, 0, 1), f"{work}/app-{name}", f"{out}/{name}", q, qa); os.remove(f"{work}/app-{name}.png"); os.remove(f"{out}/{name}.webp")

def sheet(cells):  # white pictures whose see-through part is the lamp: colour in the first row, white in the second
    n = len(cells); h, w, _ = cells[0].shape; s = np.ones((h * 2, w * n, 4), np.float32)
    for i, m in enumerate(cells):
        for k in (0, 1): s[k * h:(k + 1) * h, i * w:(i + 1) * w, 3] = np.where(m[..., k] < 0.006, 0, m[..., k])
    return s

KEYS = [(-9.5, 28.5), (9.5, 28.5), (-28.5, 9.5), (-9.5, 9.5), (9.5, 9.5), (28.5, 9.5)]
ACTS = {"ACT06": (-28.5, -9.5), "ACT07": (-9.5, -9.5), "ACT08": (9.5, -9.5), "ACT09": (28.5, -9.5), "WIDE": (0, -28.5), "ACT12": (28.5, -28.5)}
CELL = 240

x, pad, cut, on = scene("pad", None, 116, 116, 1600); H, W, _ = pad.shape
put(pad, "pad", 78, 80)
def box(px, py, hw, hh, z0, z1):  # x, y, width, height as parts of the picture
    p = [on(px + a * hw, py + b * hh, z) for a in (-1, 1) for b in (-1, 1) for z in (z0, z1)]
    xs, ys = [q[0] / W for q in p], [q[1] / H for q in p]; return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
k = np.minimum(np.arange(CELL), np.arange(CELL)[::-1]) / 72.0
fade = np.clip(np.minimum(k[:, None], k[None, :]), 0, 1); fade = (fade * fade * (3 - 2 * fade))[..., None]
cells, corners = [], []
for i, (px, py) in enumerate(KEYS):
    m = np.pad(lamp(x, i, PPM)[cut], [(CELL, CELL), (CELL, CELL), (0, 0)]); cx, cy = (round(float(c)) - CELL // 2 for c in on(px, py, 6))
    cells.append(m[cy + CELL:cy + 2 * CELL, cx + CELL:cx + 2 * CELL] * fade); corners.append((cx / W, cy / H, CELL / W, CELL / H))
put(sheet(cells), "pad-lights", 60, 74); del x

x, key, cut, at = scene("key", "0", 37, 39, 1600); put(key, "key", 78, 80); put(sheet([lamp(x, 0, PPM)[cut]]), "key-light", 60, 74)
kh, kw, _ = key.shape; cap = [v / s for v, s in zip((*at(-7, 7, 9.8), *at(7, -7, 9.8)), (kw, kh, kw, kh))]
x, white, _, at = scene("cap", "10", 37, 39, 1600); put(white, "cap", 78, 80)
ch, cw, _ = white.shape; top = [v / s for v, s in zip(at(0, 0, 9.8), (cw, ch))]

r = lambda b: "CGRect(x: %.4f, y: %.4f, width: %.4f, height: %.4f)" % tuple(b)
c = lambda b: "CGPoint(x: %.4f, y: %.4f)" % tuple(b)
lines = [f'        "{n}": {r(box(*p, 18.3 if n == "WIDE" else 8.8, 8.8, 5, 10.7))},' for n, p in ACTS.items()]
faces = [f'        "{n}": {c([v / s for v, s in zip(on(*p, 9.8), (W, H))])},' for n, p in ACTS.items()]
open(os.path.join(app, "Sources/MicroUI/PadMap.swift"), "w").write(f"""import CoreGraphics

/// Where everything is in the pictures of the pad, as parts of the picture's width and height.
/// Written by tools/pad/app.py in the micro-bridge-site repository, with the pictures. Do not edit.
enum PadMap {{
    /// Height over width.
    static let padShape: CGFloat = {H / W:.4f}
    static let keyShape: CGFloat = {kh / kw:.4f}
    static let agents: [CGRect] = [
{chr(10).join(f"        {r(box(*p, 8.8, 8.8, 5, 10.7))}," for p in KEYS)}
    ]
    /// The square of the picture that each Agent Key's lamp lights.
    static let lights: [CGRect] = [
{chr(10).join(f"        {r(b)}," for b in corners)}
    ]
    static let keys: [String: CGRect] = [
{chr(10).join(lines)}
    ]
    /// The middle of the top of each lower key, where its picture is printed.
    static let faces: [String: CGPoint] = [
{chr(10).join(faces)}
    ]
    static let dial = {r(box(-28.5, 28.5, 8.7, 8.7, 3, 16))}
    static let stick = {r(box(28.5, 28.5, 8.7, 8.7, 1, 13))}
    static let layerButton = {r(box(-28.5, -28.5, 8.8, 8.8, 0, 0))}
    /// The flat top of a key on its own, and its middle.
    static let keyTop = {r((cap[0], cap[1], cap[2] - cap[0], cap[3] - cap[1]))}
    static let keyFace = {c(top)}
}}
""")
