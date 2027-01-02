#!/usr/bin/env python3
"""Draw the "A year of work" chart from the GitHub and LeetCode APIs.

Writes assets/year-<theme>.svg and assets/year-<theme>-phone.svg. Uses only the
standard library, and runs daily from .github/workflows/stats.yml. Run it
locally with:

    GITHUB_TOKEN=$(gh auth token) python3 scripts/build_stats.py

chart_font.json holds the few letters the chart needs. design/build.py makes it.
"""
import datetime as dt
import html
import json
import math
import os
import pathlib
import urllib.request

GITHUB_LOGIN = "aaryan-codes56"
LEETCODE_USER = "DIpiow8PMa"
ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
LEETCODE_CACHE = ASSETS / "leetcode.json"
CHART_FONT = ROOT / "scripts" / "chart_font.json"

# columns: (top, left side, right side) of a bar, from quiet days to busy days.
THEMES = {
    "dark": {
        "ink": "#F1EEE8", "muted": "#A3A7AE", "accent": "#D8C3A0", "panel": "#14181D", "border": "#2B3037",
        "tile": "#20252C", "languages": ["#D8C3A0", "#A79475", "#756A58", "#3E424A"],
        "columns": [("#7A6D58", "#5A5041", "#484035"), ("#AD9A7B", "#85765D", "#6B5F4B"),
                    ("#D8C3A0", "#AB9878", "#8A7A5F"), ("#F0DFC0", "#C4AF8B", "#A08D6D")],
    },
    "light": {
        "ink": "#1B1D21", "muted": "#5E5A52", "accent": "#96713A", "panel": "#FFFFFF", "border": "#D1D9E0",
        "tile": "#EEF0F2", "languages": ["#96713A", "#C2A265", "#DCC9A2", "#C9CED4"],
        "columns": [("#E6D6B8", "#CDBB98", "#B8A580"), ("#D3B985", "#B59A66", "#9C8353"),
                    ("#B58F52", "#93723D", "#7B5F32"), ("#8A6530", "#6D4F25", "#59401D")],
    },
}

# total, active, leetcode: (x, y) of each number. languages: x, y and pixels per percent.
DESKTOP = {
    "suffix": "", "size": (846, 360), "scale": 1, "origin": (104, 104), "height": 1, "big": 46, "label": 15,
    "total": (40, 299), "active": (262, 299), "leetcode": (500, 56), "languages": (500, 82, 3.1), "month_step": 1,
}
PHONE = {
    "suffix": "-phone", "size": (390, 392), "scale": .465, "origin": (44, 160), "height": .66, "big": 40, "label": 14,
    "total": (24, 62), "active": (222, 62), "leetcode": (24, 312), "languages": (24, 336, 3.4), "month_step": 3,
}

CSS = """
@keyframes wave{0%,9%,100%{transform:translateY(0)}4.5%{transform:translateY(-6px)}}
@keyframes rise{from{transform:translateY(16px);opacity:0}}
.wave{animation:wave 8s ease-in-out infinite}
.rise{animation:rise .7s cubic-bezier(.2,.7,.2,1) both}
@media(prefers-reduced-motion:reduce){*{animation:none!important}}
"""

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes { languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
  }
}"""

LEETCODE_QUERY = """
query($u: String!) {
  allQuestionsCount { difficulty count }
  matchedUser(username: $u) { submitStats { acSubmissionNum { difficulty count } } }
}"""


def post_json(url, payload, headers):
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "profile-stats", **headers},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch_github():
    result = post_json(
        "https://api.github.com/graphql",
        {"query": QUERY, "variables": {"login": GITHUB_LOGIN}},
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    if result.get("errors"):
        raise RuntimeError(result["errors"])
    return result["data"]["user"]


def fetch_leetcode():
    """Return solved and total counts, falling back to the last good values if LeetCode refuses."""
    try:
        data = post_json(
            "https://leetcode.com/graphql",
            {"query": LEETCODE_QUERY, "variables": {"u": LEETCODE_USER}},
            {"Referer": "https://leetcode.com"},
        )["data"]
        stats = {
            "solved": {r["difficulty"]: r["count"] for r in data["matchedUser"]["submitStats"]["acSubmissionNum"]},
            "total": {r["difficulty"]: r["count"] for r in data["allQuestionsCount"]},
        }
    except Exception as error:  # LeetCode sometimes blocks CI runners.
        print(f"LeetCode fetch failed ({error}); using cached values")
        return json.loads(LEETCODE_CACHE.read_text())
    LEETCODE_CACHE.write_text(json.dumps(stats, indent=2, sort_keys=True) + "\n")
    return stats


def language_shares(user):
    """Return the three biggest languages and everything else, as (name, percent)."""
    totals = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            totals[edge["node"]["name"]] = totals.get(edge["node"]["name"], 0) + edge["size"]
    grand_total = sum(totals.values()) or 1
    top = sorted(((name, 100 * size / grand_total) for name, size in totals.items()), key=lambda item: -item[1])[:3]
    return top, 100 - sum(share for _, share in top)


def text_width(font, text, size, weight):
    widths = font["widths"][weight]
    return sum(widths.get(character, .6) for character in text) * size


def month_labels(weeks):
    """Return (week index, month) where each month starts, leaving out labels that would touch."""
    starts = []
    for index, week in enumerate(weeks):
        month = week["contributionDays"][-1]["date"][:7]
        if not starts or starts[-1][1] != month:
            starts.append((index, month))
    if len(starts) > 1 and starts[1][0] - starts[0][0] < 3:
        starts.pop(0)
    return [(index, int(month[5:])) for index, month in starts if index < len(weeks) - 2]


def columns(theme, layout, weeks):
    """Draw every day as a floor tile, with a 3D column on the days that had contributions."""
    k = layout["scale"]
    week_x, week_y, day_x, day_y, fill = 12.9 * k, 3.3 * k, -7.2 * k, 5.2 * k, .86
    left, top = layout["origin"]
    busiest = max(day["contributionCount"] for week in weeks for day in week["contributionDays"]) or 1
    points = lambda *corners: " ".join(f"{x:.1f},{y:.1f}" for x, y in corners)
    floor, groups = "", []
    for index, week in enumerate(weeks):
        bars = ""
        for day in week["contributionDays"]:
            # GitHub's weeks start on Sunday. The first week can be short, so use the real weekday.
            row = (dt.date.fromisoformat(day["date"]).weekday() + 1) % 7
            x, y = left + index * week_x + row * day_x, top + index * week_y + row * day_y
            corners = [(x, y), (x + week_x * fill, y + week_y * fill),
                       (x + (week_x + day_x) * fill, y + (week_y + day_y) * fill), (x + day_x * fill, y + day_y * fill)]
            floor += "M" + " ".join(f"{px:.1f} {py:.1f}" for px, py in corners) + "z"
            count = day["contributionCount"]
            if not count:
                continue
            level = math.sqrt(count / busiest)
            height = (7 + level * 80) * layout["height"]
            a, b, c, d = [(px, py - height) for px, py in corners]
            _, low_b, low_c, low_d = corners
            face, side_left, side_right = theme["columns"][min(3, int(level * 4))]
            bars += (f'<polygon points="{points(d, c, low_c, low_d)}" fill="{side_left}"/>'
                     f'<polygon points="{points(c, b, low_b, low_c)}" fill="{side_right}"/>'
                     f'<polygon points="{points(a, b, c, d)}" fill="{face}"/>')
        if bars:
            groups.append(f'<g class="rise" style="animation-delay:{index * 14}ms">'
                          f'<g class="wave" style="animation-delay:{1.5 + index * .055:.2f}s">{bars}</g></g>')
    labels = [
        f'<text class="muted" x="{left + index * week_x + 7 * day_x - 4 * k:.0f}" '
        f'y="{top + index * week_y + 7 * day_y + 14:.0f}" font-size="12.5">{dt.date(2000, month, 1):%b}</text>'
        for index, month in month_labels(weeks) if (month - 1) % layout["month_step"] == 0
    ]
    return [f'<path d="{floor}" fill="{theme["tile"]}"/>', *groups, *labels]


def year_chart(theme, layout, font, user, solved):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks, total = calendar["weeks"], calendar["totalContributions"]
    active = sum(1 for week in weeks for day in week["contributionDays"] if day["contributionCount"])
    top, other = language_shares(user)
    width, height = layout["size"]
    label = layout["label"]

    (total_x, total_y), (active_x, active_y), (leet_x, leet_y) = layout["total"], layout["active"], layout["leetcode"]
    leet_label_x = leet_x + text_width(font, str(solved), 28, "600") + 8
    body = [
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="14" fill="{theme["panel"]}" stroke="{theme["border"]}"/>',
        *columns(theme, layout, weeks),
        f'<text x="{total_x}" y="{total_y}" font-size="{layout["big"]}" font-weight="600" letter-spacing="-1.5">{total}</text>',
        f'<text class="muted" x="{total_x + 1}" y="{total_y + 24}" font-size="{label}">contributions in 12 months</text>',
        f'<text x="{active_x}" y="{active_y}" font-size="28" font-weight="600" letter-spacing="-.6">{active}</text>',
        f'<text class="muted" x="{active_x + 1}" y="{active_y + 24}" font-size="{label}">active days</text>',
        f'<text x="{leet_x}" y="{leet_y}" font-size="28" font-weight="600" letter-spacing="-.6">{solved}</text>',
        f'<text class="muted" x="{leet_label_x:.0f}" y="{leet_y}" font-size="15">LeetCode problems solved</text>',
    ]
    bar_x, bar_y, per_percent = layout["languages"]
    x = bar_x
    for share, color in zip([share for _, share in top] + [other], theme["languages"]):
        if share * per_percent > 4:
            body.append(f'<rect x="{x:.1f}" y="{bar_y}" width="{share * per_percent - 3:.1f}" height="8" rx="2" fill="{color}"/>')
        x += share * per_percent
    x = bar_x
    for (name, share), color in zip(top, theme["languages"]):
        caption = f"{name} {share:.0f}%"
        body.append(f'<rect x="{x:.1f}" y="{bar_y + 21}" width="9" height="9" rx="2" fill="{color}"/>'
                    f'<text class="muted" x="{x + 14:.1f}" y="{bar_y + 30}" font-size="13">{html.escape(caption)}</text>')
        x += text_width(font, caption, 13, "500") + 32

    summary = (f"{total} contributions in 12 months on {active} active days. {solved} LeetCode problems solved. "
               f"Most used languages: {', '.join(name for name, _ in top)}.")
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="{html.escape(summary)}">',
        f'<style>@font-face{{font-family:G;src:url(data:font/woff2;base64,{font["woff2"]}) format("woff2");font-weight:400 600}}',
        f'text{{font-family:G,ui-sans-serif,-apple-system,"Segoe UI",sans-serif;fill:{theme["ink"]}}}.muted{{fill:{theme["muted"]}}}',
        CSS.strip(), "</style>", *body, "</svg>", "",
    ])


def main():
    font = json.loads(CHART_FONT.read_text())
    user, solved = fetch_github(), fetch_leetcode()["solved"]["All"]
    for name, theme in THEMES.items():
        for layout in (DESKTOP, PHONE):
            (ASSETS / f"year-{name}{layout['suffix']}.svg").write_text(year_chart(theme, layout, font, user, solved))


if __name__ == "__main__":
    main()
