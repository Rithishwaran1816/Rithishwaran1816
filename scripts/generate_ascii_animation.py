#!/usr/bin/env python3
"""Render a real frame-by-frame ASCII terminal animation for the profile README."""
from math import cos, sin, pi
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

OUT = Path("assets/obsidian-ascii-activity.gif")
W, H = 1100, 300
FRAMES = 36
CHARS = " .:-=+*#%@"
BG = (16, 16, 20)
IVORY = (255, 246, 239)
GOLD = (216, 183, 126)
WINE = (180, 92, 118)
MUTED = (142, 116, 128)

def font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default()

FONT = font(14)
SMALL = font(11)
TITLE = font(24)

def project(point, angle):
    x, y, z = point
    ca, sa = cos(angle), sin(angle)
    cb, sb = cos(angle * 0.73), sin(angle * 0.73)
    x, z = x * ca - z * sa, x * sa + z * ca
    y, z = y * cb - z * sb, y * sb + z * cb
    scale = 1.0 / (3.7 - z)
    return int(190 + x * 105 * scale), int(138 + y * 105 * scale)

def line_chars(grid, p1, p2, char):
    x1, y1 = p1
    x2, y2 = p2
    steps = max(abs(x2-x1), abs(y2-y1), 1)
    for step in range(steps + 1):
        t = step / steps
        x = round(x1 + (x2-x1)*t)
        y = round(y1 + (y2-y1)*t)
        gx, gy = round((x-35)/9), round((y-62)/15)
        if 0 <= gy < len(grid) and 0 <= gx < len(grid[0]):
            grid[gy][gx] = char

def make_frame(frame):
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((1, 1, W-2, H-2), radius=16, fill=(20, 17, 22), outline=(104, 64, 82), width=2)
    draw.line((18, 3, W-18, 3), fill=GOLD, width=2)
    draw.text((28, 19), "OBSIDIAN / ASCII ACTIVITY STREAM", font=SMALL, fill=GOLD)
    draw.text((W-28, 19), "GITHUB // PUBLIC EVENTS", font=SMALL, fill=WINE, anchor="ra")

    # Render a rotating wireframe cube into a character grid: this is the animated ASCII artwork.
    grid = [[" " for _ in range(38)] for _ in range(13)]
    vertices = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    edges = []
    for i, a in enumerate(vertices):
        for b in vertices[i+1:]:
            if sum(a[k] != b[k] for k in range(3)) == 1:
                edges.append((a, b))
    angle = 2*pi*frame/FRAMES
    for a, b in edges:
        pa, pb = project(a, angle), project(b, angle)
        line_chars(grid, pa, pb, CHARS[(frame//3 + int((a[0]+a[1]+a[2]+3))) % len(CHARS)])
    for row, chars in enumerate(grid):
        draw.text((35, 63 + row*15), "".join(chars), font=FONT, fill=WINE)

    # Animated terminal panel and typewriter cursor.
    draw.line((425, 58, 425, 250), fill=(72, 48, 61), width=1)
    draw.text((460, 67), "root@profile:~$ identity --reveal", font=FONT, fill=GOLD)
    # Typewriter-style identity reveal. The full name remains visible for the final frames.
    identity = "RITHISHWARAN"
    visible = min(len(identity), max(0, (frame * len(identity)) // 18 + 1))
    revealed = identity[:visible]
    draw.text((460, 101), revealed, font=TITLE, fill=IVORY)
    name_width = draw.textlength(revealed, font=TITLE)
    if frame % 2 == 0 and visible < len(identity):
        draw.rectangle((int(460 + name_width + 5), 105, int(460 + name_width + 13), 129), fill=GOLD)
    draw.text((460, 143), "[ IDENTITY ]  RITHISHWARAN", font=SMALL, fill=WINE)
    draw.text((460, 174), "01  git commit  --  build / test / ship", font=FONT, fill=(201, 174, 184))
    draw.text((460, 205), "02  agentic systems :: full-stack apps", font=FONT, fill=(201, 174, 184))
    draw.text((460, 236), "03  linux / cloud / computer vision", font=FONT, fill=(201, 174, 184))
    draw.text((28, 267), "ROTATING ASCII GEOMETRY  //  FRAME-BY-FRAME RENDER", font=SMALL, fill=MUTED)
    draw.text((W-28, 267), "AUTO-REFRESHED BY GITHUB ACTIONS", font=SMALL, fill=MUTED, anchor="ra")

    # Moving scan band, deliberately subtle.
    x = int(-160 + (W+160) * frame / (FRAMES-1))
    overlay = Image.new("RGBA", (W, H), (0,0,0,0))
    od = ImageDraw.Draw(overlay)
    od.rectangle((x, 0, x+70, H), fill=(216,183,126,16))
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    return image

def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    frames = [make_frame(i) for i in range(FRAMES)]
    frames[0].save(
        OUT,
        save_all=True,
        append_images=frames[1:],
        duration=110,
        loop=0,
        optimize=True,
        disposal=2,
    )
    print(f"Generated {OUT} ({FRAMES} frames, {OUT.stat().st_size} bytes)")

if __name__ == "__main__":
    main()
