# The browser tab icon (SVG) and the touch icon (PNG, square: phones round it themselves), for each of icon.py's
# three looks. The site uses A.  python3 site_icon.py <folder with icon-A-1024.png ...> <out folder with A, B, C>
import sys
from PIL import Image
src, out = sys.argv[1:3]
L = ["#4d68ff", "#ff7a1a", "#1eff62", "#ffffff", "#ff2450", "#4d68ff"]
def svg(o):
    # Every edge is on an even number, so it is sharp at 16 pixels too.
    if o == "C": tile, s, gx, gy, X, Y = 30, 6, 2, 2, 4, 8
    else: tile, s, gx, gy, X, Y = 32, 8, 2, 4, 2, 6
    r = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">']
    if o == "A": r.append('  <rect width="32" height="32" rx="7" fill="#ced3dd"/>')
    else:
        r.append(f'  <rect width="{tile}" height="{tile}" rx="7" fill="#4a4e5a"/>')
        r.append(f'  <rect x="1" y="1" width="{tile-2}" height="{tile-2}" rx="6" fill="#1b1d23"/>')
    if o == "C": r.append('  <rect x="2" y="6" width="26" height="18" rx="3.5" fill="#ced3dd"/>')
    for i, c in enumerate(L): r.append(f'  <rect x="{X + i % 3 * (s + gx)}" y="{Y + i // 3 * (s + gy)}" width="{s}" height="{s}" rx="{s // 4 or 1}" fill="{c}"/>')
    return "\n".join(r + ["</svg>", ""])
for o in "ABC":
    open(f"{out}/{o}/favicon.svg", "w").write(svg(o))
    big = Image.open(f"{src}/icon-{o}-1024.png").convert("RGBA").crop((94, 94, 930, 930))  # the tile, without its shadow
    w, h = big.size; back = Image.new("RGBA", big.size)
    for y in range(h):  # the corners get the colour of the case at that height
        c = big.getpixel((w // 2, min(max(y, 8), h - 9)))[:3] + (255,); back.paste(c, (0, y, w, y + 1))
    back.alpha_composite(big); back.convert("RGB").resize((180, 180), Image.LANCZOS).save(f"{out}/{o}/apple-touch-icon.png", optimize=True)
