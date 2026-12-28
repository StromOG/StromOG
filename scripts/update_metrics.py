#!/usr/bin/env python3
"""Generate clean, minimal, self-hosted obsidian/crimson GitHub metrics SVGs.

Outputs into assets/:
  - stats.svg          (minimal 5-column metric strip)
  - languages.svg      (stacked crimson bar + clean legend)
  - contributions.svg  (clean 53-week heatmap, all 12 months crisp, zero clutter)

Stdlib-only Python so GitHub Actions runs with zero pip installs.
"""

import datetime as dt
import html
import json
import os
import random
import re
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "StromOG")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
OUT_DIR = Path(__file__).resolve().parent.parent / "assets"

UI_FONT = "'Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,sans-serif"
LEVEL_COLORS = {
    0: "#171315",
    1: "#4C0D17",
    2: "#8F1224",
    3: "#D1162F",
    4: "#FF2A42",
}


def star_shower_defs(prefix: str) -> str:
    return f'''    <linearGradient id="{prefix}StarW" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.96"/>
      <stop offset="0.28" stop-color="#E6EEFF" stop-opacity="0.56"/>
      <stop offset="0.66" stop-color="#A8BFFF" stop-opacity="0.18"/>
      <stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="{prefix}StarGlowW" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.44"/>
      <stop offset="0.42" stop-color="#FF99A8" stop-opacity="0.20"/>
      <stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="{prefix}StarR" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#FFF0F3" stop-opacity="0.96"/>
      <stop offset="0.30" stop-color="#FF6B80" stop-opacity="0.54"/>
      <stop offset="0.68" stop-color="#FF2A42" stop-opacity="0.16"/>
      <stop offset="1" stop-color="#FF2A42" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="{prefix}StarGlowR" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#FFD4DC" stop-opacity="0.46"/>
      <stop offset="0.45" stop-color="#FF2A42" stop-opacity="0.22"/>
      <stop offset="1" stop-color="#FF2A42" stop-opacity="0"/>
    </linearGradient>
    <filter id="{prefix}TrailBlur" x="-20%" y="-200%" width="140%" height="500%">
      <feGaussianBlur stdDeviation="2.4"/>
    </filter>'''


def star_shower_layer(width: int, height: int, prefix: str, seed: int, n_static: int, n_streaks: int, opacity_scale: float = 0.72) -> str:
    """Flowy drifting + shimmering stars and glowing stardust-trail meteors (no constellations)."""
    rng = random.Random(seed)
    parts = []
    for i in range(n_static):
        x = rng.uniform(12, width - 12)
        y = rng.uniform(10, height - 10)
        r = rng.choices([0.8, 1.1, 1.45], weights=[48, 32, 20])[0]
        color = rng.choices(["#FFFFFF", "#E6EDFF", "#FFD4DC", "#FF5268"], weights=[64, 16, 12, 8])[0]
        dim_op = round(rng.uniform(0.10, 0.24) * opacity_scale, 2)
        bright_op = round(min(0.95, rng.uniform(0.64, 0.94) * opacity_scale), 2)
        tw_dur = round(rng.uniform(3.0, 5.5), 2)
        tw_delay = round(rng.uniform(0.0, 4.5), 2)
        drift_dx = round(rng.uniform(-6.5, 6.5), 1)
        drift_dy = round(rng.uniform(-4.0, 4.5), 1)
        dr_dur = round(rng.uniform(6.8, 11.2), 2)
        halo = ""
        if i % 4 == 0:
            halo_r = round(r * 2.6, 2)
            halo = (
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{halo_r}" fill="{color}" opacity="{dim_op * 0.25:.2f}">'
                f'<animate attributeName="opacity" values="{dim_op * 0.18:.2f};{bright_op * 0.40:.2f};{dim_op * 0.18:.2f}" '
                f'dur="{tw_dur}s" begin="{tw_delay}s" repeatCount="indefinite"/></circle>'
            )
        parts.append(
            f'<g><animateTransform attributeName="transform" type="translate" '
            f'values="0,0;{drift_dx},{drift_dy};0,0" dur="{dr_dur}s" begin="{tw_delay:.2f}s" repeatCount="indefinite"/>'
            f'{halo}<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" fill="{color}" opacity="{dim_op}">'
            f'<animate attributeName="opacity" values="{dim_op};{bright_op};{dim_op}" '
            f'dur="{tw_dur}s" begin="{tw_delay}s" repeatCount="indefinite"/>'
            f'<animate attributeName="r" values="{r * 0.88:.2f};{r * 1.18:.2f};{r * 0.88:.2f}" '
            f'dur="{tw_dur}s" begin="{tw_delay}s" repeatCount="indefinite"/></circle></g>'
        )
    for i in range(n_streaks):
        sx = rng.uniform(width * 0.30, width * 1.08)
        sy = rng.uniform(-24, height * 0.30)
        dx = rng.uniform(280, 460)
        dy = dx * rng.uniform(0.30, 0.40)
        tail = rng.uniform(80, 122)
        ang = -round(rng.uniform(18, 22), 1)
        dur = round(rng.uniform(6.6, 10.2), 2)
        delay = round(i * (dur / max(n_streaks, 1)) + rng.uniform(0.3, 1.8), 2)
        is_red = (i % 3 == 2)
        gid = f"{prefix}StarR" if is_red else f"{prefix}StarW"
        ggid = f"{prefix}StarGlowR" if is_red else f"{prefix}StarGlowW"
        hc = "#FFE8EC" if is_red else "#FFFFFF"
        dc = "#FF99A8" if is_red else "#DCE6FF"
        peak = round(min(0.92, 0.78 * opacity_scale), 2)
        dust = "".join(
            f'<circle cx="{ox}" cy="{oy}" r="{dr}" fill="{dc}" opacity="0">'
            f'<animate attributeName="opacity" values="0;{dm:.2f};{dm * 0.25:.2f};{dm * 0.8:.2f};0" '
            f'dur="{0.9 + k * 0.25:.2f}s" repeatCount="indefinite"/></circle>'
            for k, (ox, oy, dr, dm) in enumerate([(20, -2, 1.1, 0.88), (46, 2.5, 0.9, 0.65), (72, -1.5, 0.75, 0.45)])
        )
        parts.append(
            f'<g opacity="0"><g transform="rotate({ang})">'
            f'<line x1="0" y1="0" x2="{tail * 1.12:.1f}" y2="0" stroke="url(#{ggid})" stroke-width="6" stroke-linecap="round" filter="url(#{prefix}TrailBlur)">'
            f'<animate attributeName="opacity" values="0.6;1;0.55;0.95;0.6" dur="1.4s" repeatCount="indefinite"/></line>'
            f'<line x1="0" y1="0" x2="{tail:.1f}" y2="0" stroke="url(#{gid})" stroke-width="1.8" stroke-linecap="round"/>'
            f'{dust}'
            f'<circle cx="0" cy="0" r="4.2" fill="{hc}" opacity="0.32" filter="url(#{prefix}TrailBlur)"/>'
            f'<circle cx="0" cy="0" r="1.75" fill="{hc}"/></g>'
            f'<animateTransform attributeName="transform" type="translate" '
            f'values="{sx:.1f},{sy:.1f};{sx - dx:.1f},{sy + dy:.1f};{sx - dx:.1f},{sy + dy:.1f}" '
            f'keyTimes="0;0.52;1" dur="{dur}s" begin="{delay}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;{peak};{peak * 0.7:.2f};0;0" '
            f'keyTimes="0;0.10;0.38;0.52;1" dur="{dur}s" begin="{delay}s" repeatCount="indefinite"/></g>'
        )
    return "\n    ".join(parts)


def http_get(url: str, accept: str = "application/vnd.github+json") -> bytes:
    headers = {
        "User-Agent": "stromog-readme-metrics/2.0",
        "Accept": accept,
    }
    if TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def fetch_json(url: str):
    return json.loads(http_get(url).decode("utf-8"))


def fetch_github_stats(username: str) -> dict:
    user = fetch_json(f"https://api.github.com/users/{username}")
    repos = fetch_json(f"https://api.github.com/users/{username}/repos?per_page=100&type=owner")

    own_repos = [r for r in repos if not r.get("fork")]
    stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
    lang_bytes: dict[str, int] = {}

    for r in own_repos:
        lang_url = r.get("languages_url")
        if not lang_url:
            continue
        try:
            data = fetch_json(lang_url)
            for lang, count in data.items():
                lang_bytes[lang] = lang_bytes.get(lang, 0) + int(count)
        except (urllib.error.URLError, json.JSONDecodeError, TimeoutError):
            fallback = r.get("language")
            if fallback:
                lang_bytes[fallback] = lang_bytes.get(fallback, 0) + 1

    if not lang_bytes:
        for r in own_repos:
            fallback = r.get("language")
            if fallback:
                lang_bytes[fallback] = lang_bytes.get(fallback, 0) + 1

    return {
        "login": user.get("login", username),
        "public_repos": int(user.get("public_repos", len(repos))),
        "stars": stars,
        "languages": sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True),
    }


def fetch_contributions(username: str) -> dict:
    raw = http_get(
        f"https://github.com/users/{username}/contributions",
        accept="text/html",
    ).decode("utf-8", errors="replace")

    cells = []
    for m in re.finditer(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', raw):
        cells.append((m.group(1), int(m.group(2))))
    cells.sort(key=lambda item: item[0])

    hm = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", raw)
    total = int(hm.group(1).replace(",", "")) if hm else sum(1 for _, lvl in cells if lvl > 0)

    longest = 0
    run = 0
    active_days = 0
    for _, lvl in cells:
        if lvl > 0:
            active_days += 1
            run += 1
            if run > longest:
                longest = run
        else:
            run = 0

    weeks = []
    cur_week = [None] * 7
    for date_str, lvl in cells:
        d = dt.date.fromisoformat(date_str)
        dow = (d.weekday() + 1) % 7  # Sun=0..Sat=6
        if dow == 0 and any(x is not None for x in cur_week):
            weeks.append(cur_week)
            cur_week = [None] * 7
        cur_week[dow] = (date_str, lvl)
    if any(x is not None for x in cur_week):
        weeks.append(cur_week)

    weeks = weeks[-53:]
    return {
        "total": total,
        "active_days": active_days,
        "longest_streak": longest,
        "weeks": weeks,
    }


def render_stats_svg(stats: dict, contrib: dict) -> str:
    items = [
        (f"{contrib['total']:,}", "Contributions",
         '<path d="M13 2L4 14h7l-1 8 9-12h-7l1-8z" stroke="#FF2A42" stroke-width="1.9" stroke-linejoin="round" fill="none"/>'),
        (f"{stats['public_repos']}", "Repositories",
         '<path d="M4 5a2 2 0 0 1 2-2h12v18H6a2 2 0 0 1-2-2V5zm0 11h14" stroke="#FF2A42" stroke-width="1.9" fill="none"/>'),
        (f"{stats['stars']}", "Stars",
         '<polygon points="12,3 14.8,9 21.5,9.8 16.6,14.4 17.9,21 12,17.8 6.1,21 7.4,14.4 2.5,9.8 9.2,9" stroke="#FF2A42" stroke-width="1.8" stroke-linejoin="round" fill="none"/>'),
        (f"{contrib['active_days']}", "Active Days",
         '<rect x="3" y="5" width="18" height="16" rx="2" stroke="#FF2A42" stroke-width="1.9" fill="none"/><path d="M3 10h18M8 3v4M16 3v4" stroke="#FF2A42" stroke-width="1.9" stroke-linecap="round"/>'),
        (f"{contrib['longest_streak']}d", "Best Streak",
         '<path d="M12 2c1 4 5 6 5 11a5 5 0 0 1-10 0c0-2.5 1.5-4.5 2.5-6 .5 1.5 1.5 2 2.5 2 0-2-.5-4.5 0-7z" stroke="#FF2A42" stroke-width="1.9" stroke-linejoin="round" fill="none"/>'),
    ]

    col_w = 1200 / len(items)
    cols_xml = []
    for i, (value, label, icon) in enumerate(items):
        cx = i * col_w + col_w / 2.0
        if i > 0:
            x_div = i * col_w
            cols_xml.append(
                f'  <line x1="{x_div:.1f}" y1="30" x2="{x_div:.1f}" y2="142" stroke="#261418" stroke-width="1.2"/>'
            )
        cols_xml.append(
            f'''  <g transform="translate({cx - 13:.1f},24) scale(1.08)">{icon}</g>
  <text x="{cx:.1f}" y="102" text-anchor="middle" fill="#FAF8F8" font-family="{UI_FONT}" font-size="48" font-weight="700">{html.escape(value)}</text>
  <text x="{cx:.1f}" y="136" text-anchor="middle" fill="#CFC6C9" font-family="{UI_FONT}" font-size="18.5" font-weight="500">{html.escape(label)}</text>'''
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="170" viewBox="0 0 1200 170" fill="none">
  <defs>
    <linearGradient id="stSweep" x1="-300" y1="0" x2="0" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#FF2A42" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#FF5568" stop-opacity="1"/>
      <stop offset="1" stop-color="#FF2A42" stop-opacity="0"/>
      <animate attributeName="x1" values="-300;1240" dur="4.2s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="0;1540" dur="4.2s" repeatCount="indefinite"/>
    </linearGradient>
    <clipPath id="stClip"><rect width="1200" height="170" rx="14"/></clipPath>
{star_shower_defs("st")}
  </defs>
  <g clip-path="url(#stClip)">
    <rect width="1200" height="170" fill="#0D0B0C"/>
    {star_shower_layer(1200, 170, "st", seed=41, n_static=30, n_streaks=3, opacity_scale=0.68)}
    <rect x="0" y="0" width="1200" height="5" fill="#330A11"/>
    <rect x="0" y="0" width="1200" height="5" fill="url(#stSweep)"/>
{chr(10).join(cols_xml)}
    <rect x="0.75" y="0.75" width="1198.5" height="168.5" rx="13.25" stroke="#281418" stroke-width="1.5" fill="none"/>
  </g>
</svg>'''


def render_languages_svg(stats: dict) -> str:
    langs = stats["languages"][:8]
    if not langs:
        langs = [("Code", 1)]
    total = sum(v for _, v in langs) or 1

    ramp = [
        "#FF2A42",
        "#E00A1B",
        "#BA0E22",
        "#941022",
        "#711120",
        "#54121E",
        "#3E141C",
        "#2E151A",
    ]

    bar_x = 32.0
    bar_w = 1136.0
    seg_x = bar_x
    segs = []
    for i, (_, count) in enumerate(langs):
        w = max(8.0, (count / total) * bar_w)
        if i == len(langs) - 1:
            w = max(6.0, bar_x + bar_w - seg_x)
        segs.append(
            f'    <rect x="{seg_x:.2f}" y="28" width="{w:.2f}" height="18" fill="{ramp[i % len(ramp)]}"/>'
        )
        seg_x += w

    legend = []
    cols = 4
    col_w = 1136.0 / cols
    for i, (name, count) in enumerate(langs):
        pct = (count / total) * 100.0
        col = i % cols
        row = i // cols
        lx = 32.0 + col * col_w
        ly = 88 + row * 40
        color = ramp[i % len(ramp)]
        legend.append(
            f'''  <circle cx="{lx + 7:.1f}" cy="{ly - 6:.1f}" r="6.5" fill="{color}"/>
  <text x="{lx + 24:.1f}" y="{ly:.1f}" fill="#F6F3F3" font-family="{UI_FONT}" font-size="19.5" font-weight="600">{html.escape(name)}</text>
  <text x="{lx + col_w - 28:.1f}" y="{ly:.1f}" text-anchor="end" fill="#CFC6C9" font-family="{UI_FONT}" font-size="18.5" font-weight="500">{pct:.1f}%</text>'''
        )

    rows = (len(langs) + cols - 1) // cols
    height = 76 + rows * 40 + 20
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" fill="none">
  <defs>
    <linearGradient id="lSheen" x1="-220" y1="0" x2="0" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.32"/>
      <stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
      <animate attributeName="x1" values="-220;1240" dur="4.2s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="0;1460" dur="4.2s" repeatCount="indefinite"/>
    </linearGradient>
    <clipPath id="lCardClip"><rect width="1200" height="{height}" rx="14"/></clipPath>
    <clipPath id="lBarClip"><rect x="32" y="28" width="1136" height="18" rx="9"/></clipPath>
{star_shower_defs("lg")}
  </defs>
  <g clip-path="url(#lCardClip)">
  <rect width="1200" height="{height}" fill="#0D0B0C"/>
  {star_shower_layer(1200, height, "lg", seed=52, n_static=28, n_streaks=3, opacity_scale=0.62)}
  <rect x="32" y="28" width="1136" height="18" rx="9" fill="#171315"/>
  <g clip-path="url(#lBarClip)">
{chr(10).join(segs)}
    <rect x="32" y="28" width="1136" height="18" fill="url(#lSheen)"/>
  </g>
{chr(10).join(legend)}
  <rect x="0.75" y="0.75" width="1198.5" height="{height - 1.5}" rx="13.25" stroke="#281418" stroke-width="1.5" fill="none"/>
  </g>
</svg>'''


def render_contributions_svg(contrib: dict) -> str:
    weeks = contrib["weeks"]
    n_weeks = len(weeks)
    cell = 17.0
    gap = 4.5
    step = cell + gap
    grid_w = n_weeks * step - gap
    grid_h = 7 * step - gap
    offset_x = (1200.0 - grid_w) / 2.0
    offset_y = 92.0

    # Build clean, accurate month labels positioned at each month's first full week
    month_starts: dict[tuple[int, int], int] = {}
    for wi, week in enumerate(weeks):
        for entry in week:
            if entry is None:
                continue
            d = dt.date.fromisoformat(entry[0])
            if d.day <= 7:
                key = (d.year, d.month)
                if key not in month_starts:
                    month_starts[key] = wi

    month_labels = []
    sorted_months = sorted(month_starts.items(), key=lambda kv: kv[1])
    last_x = -999.0
    for (_, month_num), wi in sorted_months:
        mx = offset_x + wi * step
        if mx - last_x < 48 or mx > offset_x + grid_w - 28:
            continue
        last_x = mx
        name = dt.date(2000, month_num, 1).strftime("%b")
        month_labels.append(
            f'  <text x="{mx:.1f}" y="{offset_y - 14:.1f}" fill="#DBD2D5" font-family="{UI_FONT}" font-size="16" font-weight="600">{name}</text>'
        )

    cells_xml = []
    for wi, week in enumerate(weeks):
        cx = offset_x + wi * step
        for dow, entry in enumerate(week):
            if entry is None:
                continue
            _, lvl = entry
            cy = offset_y + dow * step
            color = LEVEL_COLORS.get(lvl, LEVEL_COLORS[0])
            stroke = "#FF2A42" if lvl == 4 else "#281C1F"
            s_op = "0.75" if lvl == 4 else "0.55"
            anim = ""
            if lvl == 4:
                delay = (wi * 0.17 + dow * 0.09) % 3.2
                anim = f'<animate attributeName="opacity" values="0.8;1;0.8" dur="2.6s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
            cells_xml.append(
                f'  <rect x="{cx:.1f}" y="{cy:.1f}" width="{cell:.0f}" height="{cell:.0f}" rx="4" fill="{color}" stroke="{stroke}" stroke-opacity="{s_op}" stroke-width="0.9">{anim}</rect>'
            )

    # Minimal Legend Top-Right (crisp, GitHub-scaled)
    leg_y = 26.0
    leg_start = offset_x + grid_w - 148.0
    legend = [
        f'  <text x="{leg_start - 12:.1f}" y="{leg_y + 13.5:.1f}" text-anchor="end" fill="#D5CCD0" font-family="{UI_FONT}" font-size="16" font-weight="500">Less</text>'
    ]
    for i in range(5):
        legend.append(
            f'  <rect x="{leg_start + i * 20:.1f}" y="{leg_y:.1f}" width="16" height="16" rx="4" fill="{LEVEL_COLORS[i]}" stroke="#2E1B20" stroke-width="0.9"/>'
        )
    legend.append(
        f'  <text x="{leg_start + 5 * 20 + 8:.1f}" y="{leg_y + 13.5:.1f}" fill="#D5CCD0" font-family="{UI_FONT}" font-size="16" font-weight="500">More</text>'
    )

    height = int(offset_y + grid_h + 32)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" fill="none">
  <defs>
    <linearGradient id="cWave" x1="{offset_x - 160:.1f}" y1="0" x2="{offset_x:.1f}" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#FF2A42" stop-opacity="0"/>
      <stop offset="0.45" stop-color="#FF2A42" stop-opacity="0.18"/>
      <stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.28"/>
      <stop offset="0.55" stop-color="#FF2A42" stop-opacity="0.18"/>
      <stop offset="1" stop-color="#FF2A42" stop-opacity="0"/>
      <animate attributeName="x1" values="{offset_x - 180:.1f};{offset_x + grid_w + 40:.1f}" dur="5.2s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="{offset_x - 20:.1f};{offset_x + grid_w + 200:.1f}" dur="5.2s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="cRail" x1="-300" y1="0" x2="0" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#FF2A42" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#FF5C6E" stop-opacity="1"/>
      <stop offset="1" stop-color="#FF2A42" stop-opacity="0"/>
      <animate attributeName="x1" values="-300;1240" dur="3.8s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="0;1540" dur="3.8s" repeatCount="indefinite"/>
    </linearGradient>
    <clipPath id="cCardClip"><rect width="1200" height="{height}" rx="14"/></clipPath>
    <clipPath id="cGridClip"><rect x="{offset_x:.1f}" y="{offset_y:.1f}" width="{grid_w:.1f}" height="{grid_h:.1f}" rx="4"/></clipPath>
{star_shower_defs("ct")}
  </defs>

  <g clip-path="url(#cCardClip)">
    <rect width="1200" height="{height}" fill="#0D0B0C"/>
    {star_shower_layer(1200, height, "ct", seed=63, n_static=36, n_streaks=4, opacity_scale=0.68)}

    <!-- Minimal Header -->
    <circle cx="{offset_x + 7:.1f}" cy="34" r="6" fill="#FF2A42"/>
    <text x="{offset_x + 24:.1f}" y="42" fill="#FAF8F8" font-family="{UI_FONT}" font-size="25" font-weight="700">{contrib['total']:,} <tspan fill="#D5CCD0" font-weight="400" font-size="22">contributions</tspan></text>
{chr(10).join(legend)}

    <!-- Crisp Month Labels -->
{chr(10).join(month_labels)}

    <!-- Contribution Grid -->
{chr(10).join(cells_xml)}

    <!-- Subtle Animated Crimson Wave -->
    <g clip-path="url(#cGridClip)" pointer-events="none">
      <rect x="{offset_x:.1f}" y="{offset_y:.1f}" width="{grid_w:.1f}" height="{grid_h:.1f}" fill="url(#cWave)"/>
    </g>

    <!-- Bottom Accent Rail -->
    <rect x="0" y="{height - 6}" width="1200" height="6" fill="#2A080E"/>
    <rect x="0" y="{height - 6}" width="1200" height="6" fill="url(#cRail)"/>

    <rect x="0.75" y="0.75" width="1198.5" height="{height - 1.5}" rx="13.25" stroke="#281418" stroke-width="1.5" fill="none"/>
  </g>
</svg>'''


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stats = fetch_github_stats(USERNAME)
    contrib = fetch_contributions(USERNAME)

    (OUT_DIR / "stats.svg").write_text(render_stats_svg(stats, contrib), encoding="utf-8")
    (OUT_DIR / "languages.svg").write_text(render_languages_svg(stats), encoding="utf-8")
    (OUT_DIR / "contributions.svg").write_text(render_contributions_svg(contrib), encoding="utf-8")

    print(
        f"Updated minimal SVGs for {USERNAME}: {stats['public_repos']} repos, {stats['stars']} stars, "
        f"{contrib['total']} contributions, {contrib['active_days']} active days, "
        f"{contrib['longest_streak']}d best streak."
    )


if __name__ == "__main__":
    main()
