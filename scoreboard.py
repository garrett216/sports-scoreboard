#!/usr/bin/env python3
"""Rotating sports scoreboard for two horizontally chained 64x64 panels.

Install Pillow and the rpi-rgb-led-matrix Python bindings first.
Run on the Pi with sudo. Use --simulate to test without matrix hardware.
"""

import argparse
import io
import json
import time
import urllib.request
from datetime import datetime
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

SPORTS = [
    ("College Football", "football", "college-football"),
    ("NFL", "football", "nfl"),
    ("NBA", "basketball", "nba"),
    ("NHL", "hockey", "nhl"),
    ("PGA", "golf", "pga"),
]

WIDTH, HEIGHT = 128, 64
REFRESH_SECONDS = 60
PAGE_SECONDS = 8
BG = (0, 0, 0)
WHITE = (255, 255, 255)
DIM = (145, 155, 170)
GREEN = (80, 235, 145)
GOLD = (255, 200, 70)
BLUE = (75, 170, 255)


def font(size, bold=False):
    candidates = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold else
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default()


def request_json(url):
    req = urllib.request.Request(
        url, headers={"User-Agent": "PiSportsScoreboard/1.0"}
    )
    with urllib.request.urlopen(req, timeout=12) as response:
        return json.load(response)


def fetch_events(sport, league):
    url = (
        "https://site.api.espn.com/apis/site/v2/sports/"
        f"{sport}/{league}/scoreboard"
    )
    try:
        data = request_json(url)
        events = []
        for event in data.get("events", []):
            competitions = event.get("competitions", [])
            competition = competitions[0] if competitions else {}
            competitors = competition.get("competitors", [])
            if league == "pga":
                events.append({
                    "name": event.get("name", "PGA Tournament"),
                    "status": event.get("status", {}).get("type", {}).get(
                        "shortDetail", ""
                    ),
                    "golf": True,
                })
                continue

            teams = {}
            for team in competitors:
                side = team.get("homeAway", "")
                info = team.get("team", {})
                teams[side] = {
                    "name": info.get("shortDisplayName")
                    or info.get("displayName")
                    or "TBD",
                    "score": team.get("score", "-"),
                    "logo": info.get("logo"),
                    "winner": team.get("winner", False),
                }

            status_obj = event.get("status", {}).get("type", {})
            events.append({
                "name": event.get("name", ""),
                "status": status_obj.get("shortDetail", ""),
                "completed": status_obj.get("completed", False),
                "home": teams.get("home"),
                "away": teams.get("away"),
            })
        return events
    except Exception as exc:
        print(f"Could not fetch {league} scoreboard: {exc}")
        return []


@lru_cache(maxsize=256)
def download_logo(url):
    """Fetch and cache each team logo so network I/O doesn't block every frame."""
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as response:
            image = Image.open(io.BytesIO(response.read())).convert("RGBA")
        image.thumbnail((22, 22), Image.Resampling.LANCZOS)
        return image
    except Exception:
        return None


def paste_logo(canvas, url, xy):
    logo = download_logo(url)
    if logo:
        canvas.paste(logo, xy, logo)


def truncate(draw, text, fnt, max_width):
    text = str(text or "")
    if draw.textbbox((0, 0), text, font=fnt)[2] <= max_width:
        return text
    while text and draw.textbbox((0, 0), text + "…", font=fnt)[2] > max_width:
        text = text[:-1]
    return text.rstrip() + "…" if text else "…"


def render_page(sport_name, events, index, now):
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)
    title_font = font(12, True)
    team_font = font(13, True)
    small_font = font(9)
    score_font = font(18, True)

    draw.rectangle((0, 0, WIDTH, 15), fill=(15, 30, 48))
    draw.text((4, 1), sport_name.upper(), font=title_font, fill=BLUE)
    draw.text((78, 3), now.strftime("%a %b %-d  %I:%M %p").lstrip("0"),
              font=small_font, fill=WHITE)

    if not events:
        draw.text((6, 28), "No games or scores available", font=team_font,
                  fill=DIM)
        draw.text((6, 45), "Checking again shortly...", font=small_font,
                  fill=DIM)
        return image

    event = events[index % len(events)]
    if event.get("golf"):
        draw.text((5, 21), truncate(draw, event["name"], team_font, 118),
                  font=team_font, fill=WHITE)
        draw.text((5, 42), event.get("status") or "Tournament",
                  font=small_font, fill=GOLD)
        draw.text((83, 42), f"{index + 1}/{len(events)}",
                  font=small_font, fill=DIM)
        return image

    away = event.get("away") or {}
    home = event.get("home") or {}
    status = event.get("status") or "Scheduled"

    # Two team rows with room for logos and scores.
    for row, team, y in ((0, away, 20), (1, home, 40)):
        paste_logo(image, team.get("logo"), (5, y + 1))
        name = truncate(draw, team.get("name", "TBD"), team_font, 77)
        draw.text((32, y), name, font=team_font,
                  fill=GREEN if team.get("winner") else WHITE)
        score = str(team.get("score", "-"))
        draw.text((101, y - 2), score, font=score_font,
                  fill=GREEN if team.get("winner") else WHITE)

    draw.text((5, 57), truncate(draw, status, small_font, 92),
              font=small_font, fill=GOLD)
    draw.text((103, 57), f"{index + 1}/{len(events)}",
              font=small_font, fill=DIM)
    return image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulate", action="store_true",
                        help="run without an LED matrix (for development)")
    parser.add_argument("--rows", type=int, default=64)
    parser.add_argument("--cols", type=int, default=64,
                        help="width of one panel")
    parser.add_argument("--chain", type=int, default=2,
                        help="number of daisy-chained panels")
    parser.add_argument("--parallel", type=int, default=1)
    parser.add_argument("--gpio-mapping", default="adafruit-hat")
    args = parser.parse_args()

    matrix = None
    if not args.simulate:
        from rgbmatrix import RGBMatrix, RGBMatrixOptions
        options = RGBMatrixOptions()
        options.rows = args.rows
        options.cols = args.cols
        options.chain_length = args.chain
        options.parallel = args.parallel
        options.hardware_mapping = args.gpio_mapping
        options.gpio_slowdown = 2
        matrix = RGBMatrix(options=options)

    cached = {name: [] for name, _, _ in SPORTS}
    last_fetch = 0
    page_index = 0
    last_page = 0

    try:
        while True:
            now_epoch = time.time()
            now = datetime.now()

            if now_epoch - last_fetch >= REFRESH_SECONDS:
                for name, sport, league in SPORTS:
                    cached[name] = fetch_events(sport, league)
                last_fetch = now_epoch

            if now_epoch - last_page >= PAGE_SECONDS:
                page_index += 1
                last_page = now_epoch

            sport_pos = (page_index // 10) % len(SPORTS)
            name = SPORTS[sport_pos][0]
            events = cached[name]
            game_pos = page_index % max(1, len(events))
            frame = render_page(name, events, game_pos, now)

            if matrix:
                matrix.SetImage(frame)
            else:
                print(f"{now:%H:%M:%S} | {name}: "
                      f"{len(events)} event(s); frame={frame.size}")
            time.sleep(0.1)
    except KeyboardInterrupt:
        if matrix:
            matrix.Clear()


if __name__ == "__main__":
    main()
