# Small pieces of the pad, each in a case of its own: the light samples, the control cards, the 404 page.
#   uv run --with numpy --with pillow python parts.py <work dir> <site dir> [name ...]     (render.sh parts)
# Writes public/pad/parts/<name>.avif and .webp, and where each icon goes to src/parts-map.json.
import json, math, os, subprocess, sys
import numpy as np
from look import GAIN, nlm, save, tone

work, site, only = sys.argv[1], sys.argv[2], sys.argv[3:]
out = os.path.join(site, "public/pad/parts"); os.makedirs(out, exist_ok=True)
# The lights as the page colours them (site.css, .light), and the cells of render.swift's CELLS.
C = {"w": (255, 253, 248), "b": (77, 104, 255), "a": (255, 122, 26), "g": (30, 255, 98), "r": (255, 36, 80), "-": None}
SCENES = {  # cells, pixels per millimetre, {file: lights}, icons and the key each is on (mm)
    "key": ("0", 11, {"key-white": "w", "key-blue": "b", "key-amber": "a", "key-green": "g", "key-red": "r", "key-off": "-"}, {}),
    "dark": ("0", 22, {"dark": "-"}, {}),
    "agents": ("0 1 2", 11, {"agents": "bag"}, {}),
    "six": ("0 1 2/3 4 5", 11, {"six": "agrbbw", "logo": "bwagwb"}, {}),
    "yesno": ("10 11", 11, {"yesno": ""}, {"approve": (-9.5, 0), "decline": (9.5, 0)}),
    "three": ("10 11 12", 11, {"three": ""}, {"fast": (-19, 0), "fork": (0, 0), "send": (19, 0)}),
    "mic": ("15 15", 11, {"mic": ""}, {"mic": (0, 0)}),
    "dial": ("20", 11, {"dial": ""}, {}),
    "stick": ("21", 11, {"stick": ""}, {}),
    "pad": (None, 5, {"pad": "bagw-r"}, {"fast": (-28.5, -9.5), "approve": (-9.5, -9.5), "decline": (9.5, -9.5), "fork": (28.5, -9.5), "mic": (0, -28.5), "send": (28.5, -28.5)}),  # the whole pad, small
}
TILT, DIST = math.radians(10.5), 900.0  # the same camera as render.swift
ST, CT = math.sin(TILT), math.cos(TILT)
where = os.path.join(site, "src/parts-map.json")
info = json.load(open(where)) if os.path.exists(where) else {}

def blur(a, s):  # a soft Gaussian, s pixels wide
    k = int(3 * s) + 1; t = np.exp(-np.arange(-k, k + 1) ** 2 / (2 * s * s)); t /= t.sum()
    for ax in (0, 1): a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, k, mode="edge"), t, "valid"), ax, a)
    return a.astype(np.float32)

def lamp(x, i, ppm):  # look.py's light() for a key seen small: the colour fills the cap, and the white is one small soft spot
    L = nlm(*(a[..., 5 + i:6 + i] * GAIN for a in x))[..., 0]; B = blur(L, 1.6 * ppm)
    # A cap belongs to its own lamp, lit or not: a neighbour's colour stops at its edge.
    wide = [blur(x.mean(0)[..., 5 + j] * GAIN, 1.6 * ppm) ** 2 for j in range(6)]
    colour = (1 - np.exp(-(blur(L, 0.18 * ppm) / 0.22) ** 1.5)) * wide[i] / np.maximum(sum(wide), 1e-9)
    hot = 0.55 * np.clip(B / B.max() * 2 - 1, 0, 1) ** 1.5
    shine = np.clip(x.mean(0)[..., 12] * 0.9, 0, 0.45) * np.clip(L * 1.5, 0, 1) * wide[i] / np.maximum(sum(wide), 1e-9)
    return np.stack([colour, 1 - (1 - hot) * (1 - shine)], -1).astype(np.float32)

for name, (cells, ppm, files, icons) in SCENES.items():
    if only and name not in only: continue
    if cells: rows = [r.split() for r in cells.split("/")]; w, h = len(rows[0]) * 19 + 18, len(rows) * 19 + 20  # millimetres in view, with room to spare
    else: w = h = 116
    W = round(w * ppm); H = round(W * h / w)
    env = dict(os.environ, **({"CELLS": cells} if cells else {}), VIEW=str(w), ASPECT=str(H / W), CX="0", CY="-0.5")
    raw = f"{work}/part-{name}.raw"
    subprocess.run([f"{work}/render", raw, str(W), "1600" if ppm < 20 else "2400"], check=True, env=env, stdout=subprocess.DEVNULL)
    x = np.fromfile(raw, dtype=np.float32).reshape(2, H, W, 14); os.remove(raw)
    base = nlm(*(tone(a[..., :3] / np.maximum(a[..., 3:4], 1e-3)) for a in x)); cov = np.clip(x.mean(0)[..., 3:4], 0, 1)
    ys, xs = np.where(cov[..., 0] > 0.02); x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    masks = {i: lamp(x, i, ppm) for i in range(6) if any(i < len(l) and l[i] != "-" for l in files.values())}
    for file, lit in files.items():
        y = base.copy()
        for i, c in enumerate(lit):
            if C[c] is None: continue
            m = masks[i]; y = y * (1 - m[..., :1]) + np.array(C[c], np.float32) / 255 * m[..., :1]; y = y * (1 - m[..., 1:]) + m[..., 1:]
        if file == "dark":  # the room's lights are down: only the edges still catch some
            v = y.mean(-1, keepdims=True); y = 0.62 * v ** 8 * (y / np.maximum(v, 1e-3)) ** 1.6
        a = np.clip(np.concatenate([y, cov], -1), 0, 1)[y0:y1, x0:x1]
        save(a, f"{work}/{file}", f"{out}/{file}", 72, 80); os.remove(f"{work}/{file}.png")
        info[file] = {"w": int(x1 - x0), "h": int(y1 - y0), "mm": round((x1 - x0) / ppm, 2), "icons": []}
        for icon, (cx, cy) in icons.items():
            v = np.array([cx, cy + 0.5, 9.8]) + np.array([0, ST, -CT]) * DIST; d = v @ np.array([0, ST, -CT])
            px = (0.5 + v[0] / d * DIST / w) * W; py = H / 2 - v @ np.array([0, CT, ST]) / d * DIST / w * W
            info[file]["icons"].append([icon, round((px - x0) / (x1 - x0) * 100, 2), round((py - y0) / (y1 - y0) * 100, 2)])
json.dump(info, open(where, "w"), indent=1)
