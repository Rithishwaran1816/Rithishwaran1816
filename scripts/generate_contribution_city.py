#!/usr/bin/env python3
"""Render an animated isometric city from a GitHub user's recent contribution calendar."""
from __future__ import annotations

import datetime as dt
import json
import os
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 960, 480
FRAMES = 16
BG_TOP = (9, 8, 13)
BG_BOTTOM = (24, 12, 19)
GOLD = (207, 166, 93)
IVORY = (244, 232, 211)
MUTED = (164, 143, 137)


def load_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def fetch_calendar(login: str):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN is required.")
    today = dt.datetime.now(dt.timezone.utc).date()
    start = today - dt.timedelta(days=90)
    query = """query($login:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$login) {
        contributionsCollection(from:$from, to:$to) {
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }"""
    payload = {
        "query": query,
        "variables": {
            "login": login,
            "from": f"{start.isoformat()}T00:00:00Z",
            "to": f"{today.isoformat()}T23:59:59Z",
        },
    }
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "obsidian-contribution-city",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode())
    if result.get("errors"):
        raise RuntimeError("GitHub GraphQL error: " + json.dumps(result["errors"]))
    user = result.get("data", {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user not found: {login}")
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [
        {"date": day["date"], "count": int(day["contributionCount"])}
        for week in calendar["weeks"]
        for day in week["contributionDays"]
    ]
    days = sorted(days, key=lambda item: item["date"])[-91:]
    if not days:
        raise RuntimeError("GitHub returned an empty contribution calendar.")
    return days, int(calendar["totalContributions"]), start, today


def mix(first, second, amount):
    return tuple(round(first[i] * (1 - amount) + second[i] * amount) for i in range(3))


def render_frame(days, total, start, today, frame):
    image = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    pixels = image.load()
    for y in range(HEIGHT):
        shade = mix(BG_TOP, BG_BOTTOM, y / HEIGHT)
        for x in range(WIDTH):
            pixels[x, y] = shade
    draw = ImageDraw.Draw(image, "RGBA")

    # Architectural grid and a restrained animated star field.
    for y in range(105, 390, 28):
        draw.line((30, y, WIDTH - 30, y), fill=(146, 83, 87, 17), width=1)
    for x in range(55, WIDTH, 64):
        draw.line((x, 105, x, 390), fill=(146, 83, 87, 12), width=1)
    import math
    for index in range(24):
        x = (index * 83 + 19) % WIDTH
        y = 65 + (index * 37) % 115
        phase = (frame * 3 + index * 7) % 16
        alpha = 70 + int(70 * (0.5 + 0.5 * math.sin(phase / 16 * 6.283)))
        radius = 1 if index % 4 else 2
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(*GOLD, alpha))

    # Moon and orbital halo.
    draw.ellipse((805, 62, 867, 124), outline=(*GOLD, 45), width=1)
    draw.ellipse((817, 74, 855, 112), fill=(226, 199, 151, 28), outline=(*IVORY, 185), width=2)
    draw.ellipse((825, 80, 851, 106), fill=(236, 218, 187, 65))
    draw.arc((790, 47, 880, 137), start=(frame * 7) % 360, end=(frame * 7 + 105) % 360, fill=(*GOLD, 125), width=2)

    draw.text((48, 28), "OBSIDIAN  /  CONTRIBUTION CITY", font=load_font(23, True), fill=IVORY)
    draw.text((50, 61), "A LIVING MAP OF THE LAST 13 WEEKS", font=load_font(10, True), fill=GOLD)
    draw.text(
        (50, 83),
        f"{total:,} CONTRIBUTIONS  ·  {start.strftime('%d %b %Y')} — {today.strftime('%d %b %Y')}  ·  {len(days)} DAYS",
        font=load_font(10),
        fill=MUTED,
    )

    # One isometric tower for each day in the rolling 91-day window.
    cells = list(days[-91:])
    while len(cells) < 91:
        cells.insert(0, {"date": "", "count": 0})
    peak = max((item["count"] for item in cells), default=1) or 1
    tile_width, tile_height = 45, 22
    origin_x, origin_y = 480, 140

    for index, item in enumerate(cells):
        column, row = divmod(index, 7)
        center_x = origin_x + (column - row) * tile_width // 2
        center_y = origin_y + (column + row) * tile_height // 2
        count = item["count"]
        intensity = count / peak
        building_height = 10 + int(intensity * 76) if count else 6
        base_y = center_y + 85

        ground = [
            (center_x, base_y),
            (center_x + tile_width // 2, base_y + tile_height // 2),
            (center_x, base_y + tile_height),
            (center_x - tile_width // 2, base_y + tile_height // 2),
        ]
        draw.polygon(ground, fill=(89, 34, 51, 42), outline=(174, 116, 91, 65))

        if count == 0:
            front, side, roof = (35, 25, 31), (25, 19, 25), (65, 38, 47)
        else:
            front = mix((61, 24, 38), (153, 78, 73), intensity)
            side = mix((34, 17, 27), (91, 43, 49), intensity)
            roof = mix((101, 43, 57), (218, 170, 99), intensity)

        top = [
            (center_x, base_y - building_height),
            (center_x + tile_width // 2, base_y - building_height + tile_height // 2),
            (center_x, base_y - building_height + tile_height),
            (center_x - tile_width // 2, base_y - building_height + tile_height // 2),
        ]
        left = [
            (center_x - tile_width // 2, base_y - building_height + tile_height // 2),
            (center_x, base_y - building_height + tile_height),
            (center_x, base_y + tile_height),
            (center_x - tile_width // 2, base_y + tile_height // 2),
        ]
        right = [
            (center_x + tile_width // 2, base_y - building_height + tile_height // 2),
            (center_x, base_y - building_height + tile_height),
            (center_x, base_y + tile_height),
            (center_x + tile_width // 2, base_y + tile_height // 2),
        ]
        draw.polygon(left, fill=side, outline=(178, 111, 92, 110))
        draw.polygon(right, fill=front, outline=(210, 151, 102, 115))
        draw.polygon(top, fill=roof, outline=(235, 192, 129, 155))

        # Window lights flicker independently, while height stays data-driven.
        if count:
            window_rows = max(1, min(5, building_height // 13))
            for window_row in range(window_rows):
                window_y = base_y - building_height + tile_height // 2 + 8 + window_row * 11
                if window_y < base_y + 3:
                    for window_column in range(2):
                        window_x = center_x - 10 + window_column * 8
                        phase = (frame * 2 + index * 3 + window_row * 5 + window_column) % 13
                        alpha = 105 if phase < 9 else 35
                        draw.rectangle(
                            (window_x, window_y, window_x + 3, window_y + 4),
                            fill=(*GOLD, alpha),
                        )
                    draw.rectangle(
                        (center_x + 5, window_y + 2, center_x + 13, window_y + 6),
                        fill=(*IVORY, 65 + ((frame + index) % 5) * 18),
                    )

        if intensity > 0.58:
            beacon_y = base_y - building_height - 5
            draw.line((center_x, beacon_y + 5, center_x, beacon_y), fill=(*GOLD, 130), width=1)
            draw.ellipse((center_x - 2, beacon_y - 2, center_x + 2, beacon_y + 2), fill=(*IVORY, 160))

    # A soft scan beam travels across the district during each loop.
    scan_x = 170 + (frame / (FRAMES - 1)) * 620
    draw.line((scan_x, 150, scan_x - 45, 390), fill=(*GOLD, 30), width=2)
    draw.ellipse((scan_x - 3, 145, scan_x + 3, 151), fill=(*IVORY, 150))

    draw.line((48, 423, WIDTH - 48, 423), fill=(173, 112, 94, 75), width=1)
    draw.text((50, 437), "GITHUB CONTRIBUTION CALENDAR  /  AUTO-REFRESH EVERY 6 HOURS", font=load_font(9, True), fill=MUTED)
    draw.text((WIDTH - 270, 437), "QUIET  ▪  ACTIVE  ▪  INTENSE", font=load_font(9, True), fill=GOLD)
    return image


def main():
    login = os.environ.get("GITHUB_USERNAME", "Rithishwaran1816")
    days, total, start, today = fetch_calendar(login)
    frames = [render_frame(days, total, start, today, frame) for frame in range(FRAMES)]
    output = Path("assets/obsidian-contribution-city.gif")
    output.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        output,
        save_all=True,
        append_images=frames[1:],
        duration=125,
        loop=0,
        optimize=True,
        disposal=2,
    )
    print(
        f"Wrote {output} ({output.stat().st_size:,} bytes); "
        f"contributions={total}; days={len(days)}; account={login}"
    )


if __name__ == "__main__":
    main()
