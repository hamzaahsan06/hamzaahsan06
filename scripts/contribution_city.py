"""Draw an isometric "contribution city" SVG from your GitHub contributions."""
import json
import math
import os
import urllib.request
from pathlib import Path

USER = os.environ.get("GH_USER", "hamzaahsan06")
OUT = Path("assets/contribution-city.svg")

WIDTH, HEIGHT = 900, 440
TW, TH = 9.6, 5.6                # half width / half height of one tile
ORIGIN_X, ORIGIN_Y = 330, 76     # top corner of the city
MAX_BAR = 66

# (top, left, right) face colours, from quiet day to busy day
SHADES = [
    ("#1f7a70", "#145750", "#19675f"),   # no contributions
    ("#2aa897", "#1b6f65", "#22897c"),
    ("#35cdb6", "#228576", "#2ba993"),
    ("#6ee0cf", "#3f9e91", "#55bfb0"),
    ("#b5f5ea", "#63b3a7", "#8ad3c7"),
]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount weekday } }
      }
    }
  }
}
"""


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        data = json.load(res)
    if data.get("errors"):
        raise SystemExit(f"GitHub API error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def point(x, y, z=0):
    """Grid position (week, weekday, height) to screen coordinates."""
    return ORIGIN_X + (x - y) * TW, ORIGIN_Y + (x + y) * TH - z


def polygon(points, fill):
    pts = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
    return f'<polygon points="{pts}" fill="{fill}" stroke="#0d3b37" stroke-width=".5"/>'


def block(x, y, height, shade):
    top, left, right = SHADES[shade]
    g = 0.08 if height > 2 else 0    # small gap around towers
    x0, x1, y0, y1 = x + g, x + 1 - g, y + g, y + 1 - g
    return "".join([
        polygon([point(x0, y1, height), point(x1, y1, height), point(x1, y1), point(x0, y1)], left),
        polygon([point(x1, y0, height), point(x1, y1, height), point(x1, y1), point(x1, y0)], right),
        polygon([point(x0, y0, height), point(x1, y0, height), point(x1, y1, height), point(x0, y1, height)], top),
    ])


def render(calendar):
    days = [
        (week, d["weekday"], d["contributionCount"])
        for week, w in enumerate(calendar["weeks"])
        for d in w["contributionDays"]
    ]
    total = calendar["totalContributions"]
    active = sum(1 for *_, c in days if c)
    busiest = max((c for *_, c in days), default=0)

    blocks = []
    # draw back to front so nearer towers overlap farther ones
    for x, y, count in sorted(days, key=lambda d: (d[0] + d[1], d[0])):
        if count:
            ratio = count / busiest
            height = 5 + math.sqrt(ratio) * (MAX_BAR - 5)
            shade = min(4, math.ceil(ratio * 4))
        else:
            height, shade = 2, 0
        blocks.append(block(x, y, height, shade))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{total} contributions in the last year">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#062b2a"/><stop offset=".55" stop-color="#114a46"/><stop offset="1" stop-color="#062b2a"/>
</linearGradient></defs>
<rect x="1" y="1" width="{WIDTH - 2}" height="{HEIGHT - 2}" rx="16" fill="url(#bg)" stroke="#1d8f82" stroke-width="1.5"/>
<g font-family="Segoe UI, Ubuntu, Helvetica, Arial, sans-serif" fill="#5eead4">
<text x="36" y="56" font-size="13" font-weight="700" letter-spacing="3">CONTRIBUTION CITY</text>
<text x="36" y="100" font-size="40" font-weight="800" fill="#d5fff7">{total}</text>
<text x="36" y="126" font-size="15">contributions in the last year</text>
<text x="36" y="162" font-size="14">{active} active days</text>
<text x="36" y="184" font-size="14">Busiest day: {busiest}</text>
<text x="36" y="{HEIGHT - 28}" font-size="13" font-weight="700">@{USER}</text>
</g>
{"".join(blocks)}
</svg>
"""


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(fetch()), encoding="utf-8")
    print(f"Wrote {OUT}")
