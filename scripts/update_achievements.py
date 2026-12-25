#!/usr/bin/env python3
"""Regenerate the Achievements card (light/dark) from github.com/itsmejay18.

Stdlib only. Scrapes the public profile page for achievement badges
(slug, badge image, display name), downloads each badge PNG and embeds
it as a data URI, then renders GitSkins-style SVGs in assets/.
Run by .github/workflows/achievements.yml on a schedule so newly earned
achievements appear in the README automatically.
"""

import base64
import re
import textwrap
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = "itsmejay18"
PROFILE_URL = f"https://github.com/{USERNAME}"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets"

DESCRIPTIONS = {
    "galaxy-brain": "Accepted GitHub Discussion answers",
    "yolo": "Merged a PR without a review",
    "pull-shark": "Merged pull requests",
    "quickdraw": "Closed issue/PR within 5 minutes",
    "starstruck": "Created a repository with many stars",
    "pair-extraordinaire": "Co-authored commits on merged PRs",
    "public-sponsor": "Sponsored open source work",
    "security-advisory-credit": "Credited in a security advisory",
    "heart-on-your-sleeve": "Reacted to something on GitHub",
    "open-sourcerer": "Merged pull requests in open source",
    "maintainer": "Maintained a popular repository",
    "programmer": "Created a repository with code",
    "reader": "Read a lot on GitHub",
    "star-gazer": "Starred many repositories",
}

THEMES = {
    "dark": {
        "bg": "#0A140D",
        "stroke": "#1A2E1F",
        "title": "#EEF8F0",
        "sub": "#8FB09A",
        "accent": "#26A641",
        "header_squares": ["#006D32", "#006D32", "#26A641", "#0E4429", "#39D353", "#39D353"],
        "cell_fills": ["#39D353", "#26A641", "#006D32", "#0E4429", "#8FB09A"],
        "pop": "aadp",
        "fade": "aadf",
        "pre": "aad",
        "kpop": "aadkpop",
        "kfade": "aadkfade",
    },
    "light": {
        "bg": "#F3FAF4",
        "stroke": "#CFE5D3",
        "title": "#0B1E10",
        "sub": "#557A5E",
        "accent": "#1F9D4C",
        "header_squares": ["#5CC47A", "#5CC47A", "#1F9D4C", "#A8E2B4", "#0D6B32", "#0D6B32"],
        "cell_fills": ["#0D6B32", "#1F9D4C", "#5CC47A", "#A8E2B4", "#557A5E"],
        "pop": "aalp",
        "fade": "aalf",
        "pre": "aal",
        "kpop": "aalkpop",
        "kfade": "aalkfade",
    },
}


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_achievements():
    html = fetch(PROFILE_URL).decode("utf-8", "ignore")
    found = []
    seen = set()
    pattern = re.compile(
        r'href="/' + re.escape(USERNAME) + r'\?achievement=([a-z0-9-]+)[^"]*"[^>]*>'
        r'<img src="([^"]+)"[^>]*alt="Achievement: ([^"]+)"'
    )
    for slug, img, name in pattern.findall(html):
        if slug in seen:
            continue
        seen.add(slug)
        found.append({"slug": slug, "img": img, "name": name.strip()})
    if not found:
        alt_pattern = re.compile(
            r'<img src="([^"]+)"[^>]*alt="Achievement: ([^"]+)"'
        )
        slug_pattern = re.compile(r"/achievements/([a-z0-9-]+)/detail")
        slugs = []
        for slug in slug_pattern.findall(html):
            if slug not in slugs:
                slugs.append(slug)
        for img, name in alt_pattern.findall(html):
            slug = name.strip().lower().replace(" ", "-")
            slug = next((s for s in slugs if s == slug), slug)
            if slug in seen:
                continue
            seen.add(slug)
            found.append({"slug": slug, "img": img, "name": name.strip()})
    if not found:
        raise SystemExit(f"No achievements found on {PROFILE_URL}; keeping existing card unchanged.")
    for item in found:
        item["desc"] = DESCRIPTIONS.get(item["slug"], "GitHub achievement earned")
        item["data_uri"] = None
        try:
            data = fetch(item["img"], timeout=15)
            if 0 < len(data) < 200_000:
                item["data_uri"] = "data:image/png;base64," + base64.b64encode(data).decode()
        except Exception as exc:  # fall back to pixel icon in the SVG
            print(f"warning: badge download failed for {item['slug']}: {exc}")
    return found


def wrap_desc(text):
    lines = textwrap.wrap(text, width=46) or [text]
    if len(lines) > 2:
        lines = lines[:2]
        lines[1] = lines[1][:45].rstrip() + "…"
    return lines


def build_svg(items, mode):
    theme = THEMES[mode]
    pre, pop, fade = theme["pre"], theme["pop"], theme["fade"]
    cols = 2
    rows = (len(items) + cols - 1) // cols
    cell_w, cell_h, gap_x, gap_y = 590, 104, 32, 16
    origin_x, origin_y = 34, 76
    height = origin_y + rows * cell_h + (rows - 1) * gap_y + 28

    delays = []
    counter = [0]

    def delay_class():
        idx = counter[0]
        counter[0] += 1
        return f"{pre}{idx}"

    # Reserve header-square delay slots to mirror the certs card spacing.
    header_delays = [0, 6, 4, 10, 8, 14]

    style_lines = [
        "text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace}",
        f"@keyframes {theme['kpop']}{{0%{{opacity:0;transform:scale(.2)}}2.25%{{opacity:1;transform:scale(1.18)}}3.75%{{opacity:1;transform:scale(1)}}85.83%{{opacity:1;transform:scale(1)}}88.75%{{opacity:0;transform:scale(.2)}}100%{{opacity:0;transform:scale(.2)}}}}",
        f"@keyframes {theme['kfade']}{{0%{{opacity:0;transform:translateY(6px)}}3.75%{{opacity:1;transform:translateY(0)}}85.83%{{opacity:1;transform:translateY(0)}}88.75%{{opacity:0;transform:translateY(6px)}}100%{{opacity:0;transform:translateY(6px)}}}}",
        f".{pop}{{animation:{theme['kpop']} 12s ease-out infinite backwards;transform-box:fill-box;transform-origin:center}}",
        f".{fade}{{animation:{theme['kfade']} 12s ease-out infinite backwards}}",
    ]
    for i in range(200):
        style_lines.append(f".{pre}{i}{{animation-delay:{i * 0.02:.2f}s}}")
    style_lines.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}}")

    names = ", ".join(item["name"] for item in items)
    aria = escape(f"Achievements: {names} ({len(items)} earned)", {'"': "&quot;"})
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="{height}" viewBox="0 0 1280 {height}" role="img" aria-label="{aria}">',
        "<style>",
        *style_lines,
        "</style>",
        f'<rect x="0.5" y="0.5" width="1279" height="{height - 1}" rx="14" fill="{theme["bg"]}" stroke="{theme["stroke"]}" stroke-width="1"/>',
    ]

    square_pos = [(30, 35), (30, 46), (41, 35), (41, 46), (52, 35), (52, 46)]
    for (x, y), fill, d in zip(square_pos, theme["header_squares"], header_delays):
        parts.append(f'<rect x="{x}" y="{y}" width="8" height="8" rx="1.5" fill="{fill}" class="{pop} {pre}{d}"/>')
    counter[0] = 16
    title_delay = delay_class()
    sub_delay = delay_class()
    parts.append(f'<text x="74" y="50" font-size="24" font-weight="700" fill="{theme["title"]}" class="{fade} {title_delay}">Achievements</text>')
    parts.append(f'<text x="262" y="50" font-size="18" fill="{theme["sub"]}" class="{fade} {sub_delay}">{len(items)} earned · auto-updated</text>')

    for idx, item in enumerate(items):
        row, col = divmod(idx, cols)
        cell_x = origin_x + col * (cell_w + gap_x)
        cell_y = origin_y + row * (cell_h + gap_y)
        badge_x, badge_y = cell_x + 10, cell_y + 16
        if item["data_uri"]:
            parts.append(
                f'<image href="{item["data_uri"]}" x="{badge_x}" y="{badge_y}" width="72" height="72" '
                f'preserveAspectRatio="xMidYMid meet" class="{pop} {delay_class()}"/>'
            )
        else:
            fills = theme["cell_fills"]
            for j, (dx, dy) in enumerate([(0, 0), (0, 26), (26, 0), (26, 26)]):
                parts.append(
                    f'<rect x="{badge_x + dx + 10}" y="{badge_y + dy + 10}" width="21" height="21" rx="3" '
                    f'fill="{fills[(idx + j) % len(fills)]}" class="{pop} {delay_class()}"/>'
                )
        title_size = 20 if len(item["name"]) <= 20 else 18
        parts.append(
            f'<text x="{cell_x + 98}" y="{cell_y + 44}" font-size="{title_size}" font-weight="700" '
            f'fill="{theme["title"]}" class="{fade} {delay_class()}">{escape(item["name"])}</text>'
        )
        for line_no, line in enumerate(wrap_desc(item["desc"])):
            parts.append(
                f'<text x="{cell_x + 98}" y="{cell_y + 70 + line_no * 22}" font-size="16" '
                f'fill="{theme["sub"]}" class="{fade} {delay_class()}">{escape(line)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    items = fetch_achievements()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for mode in ("dark", "light"):
        path = OUT_DIR / f"achievements-{mode}.svg"
        path.write_text(build_svg(items, mode), encoding="utf-8", newline="\n")
        print(f"wrote {path} ({len(items)} achievements)")
    print(", ".join(item["name"] for item in items))


if __name__ == "__main__":
    main()
