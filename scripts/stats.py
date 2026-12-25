"""Draw the profile's stats, contribution-activity and top-languages cards as SVG.

Languages: counted by size, without Jupyter notebooks (their saved outputs would
swamp the real code). With a STATS_TOKEN secret that can read private repos, the
private ones (Midan) are counted too; only language totals are shown, never names.

Run by .github/workflows/snake.yml every day with the workflow's own token; the
cards are published to the `output` branch next to the snake, so they never depend
on a public service staying up.
"""
import json
import os
import pathlib
import sys
import urllib.request
from html import escape

USER = os.environ.get("GITHUB_USER", "Amor296")
TOKEN = os.environ["GITHUB_TOKEN"]
STATS_TOKEN = os.environ.get("STATS_TOKEN") or ""
SKIP_LANGS = {"Jupyter Notebook"}
SKIP_REPOS = {"Midan_AI", "desktop-tutorial"}   # an old copy of Midan, and GitHub's tutorial
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "dist")

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
      totalCommitContributions
      restrictedContributionsCount
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes { name stargazerCount }
    }
  }
}"""


def gql():
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body,
                                 {"Authorization": f"Bearer {TOKEN}", "User-Agent": "profile-stats"})
    data = json.load(urllib.request.urlopen(req, timeout=60))
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]["user"]


STYLE = """<style>
.t{font-family:Inter,'Segoe UI',Arial,sans-serif}
.h{font-size:16px;font-weight:700;fill:#e8edf2}
.l{font-size:13px;fill:#9aa7b4}
.v{font-size:15px;font-weight:700;fill:#e8edf2}
.row{animation:in .5s ease-out both}
@keyframes in{from{opacity:0;transform:translateX(-6px)}to{opacity:1;transform:none}}
.grow{transform-box:fill-box;transform-origin:left;animation:g 1s cubic-bezier(.2,.8,.2,1) both}
@keyframes g{from{transform:scaleX(0)}}
</style>"""


def frame(w, h, title, inner):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b1220"/><stop offset="1" stop-color="#0e1a24"/></linearGradient>
<linearGradient id="acc" x1="0" x2="1"><stop offset="0" stop-color="#3b82f6"/><stop offset=".5" stop-color="#2fbf71"/><stop offset="1" stop-color="#8b5cf6"/></linearGradient></defs>
{STYLE}
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="url(#bg)" stroke="#ffffff" stroke-opacity=".1"/>
<text x="24" y="36" class="t h">{escape(title)}</text>
<rect x="24" y="46" width="60" height="3" rx="1.5" fill="url(#acc)"/>
{inner}
</svg>"""


def stats_card(u):
    c = u["contributionsCollection"]
    repos = u["repositories"]
    stars = sum(r["stargazerCount"] for r in repos["nodes"])
    items = [("🔥", "Contributions (last year)", c["contributionCalendar"]["totalContributions"]),
             ("💾", "Commits (last year)", c["totalCommitContributions"] + c["restrictedContributionsCount"]),
             ("📦", "Public repositories", repos["totalCount"]),
             ("⭐", "Stars earned", stars),
             ("👥", "Followers", u["followers"]["totalCount"])]
    rows = []
    for i, (icon, label, value) in enumerate(items):
        y = 80 + i * 28
        rows.append(f'<g class="row" style="animation-delay:{i * 0.12:.2f}s">'
                    f'<text x="24" y="{y}" class="t l">{icon}  {escape(label)}</text>'
                    f'<text x="346" y="{y}" text-anchor="end" class="t v">{value:,}</text></g>')
    return frame(370, 80 + len(items) * 28, "GitHub stats", "\n".join(rows))


def rest(url, token):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-stats"})
    return json.load(urllib.request.urlopen(req, timeout=60))


def languages(u):
    """{language: bytes} over my own repos (private too when STATS_TOKEN allows)."""
    if STATS_TOKEN:
        repos = [r["full_name"] for r in rest("https://api.github.com/user/repos?affiliation=owner&per_page=100", STATS_TOKEN)
                 if not r["fork"] and r["name"] not in SKIP_REPOS]
        token = STATS_TOKEN
    else:
        repos = [f"{USER}/{r['name']}" for r in u["repositories"]["nodes"] if r["name"] not in SKIP_REPOS]
        token = TOKEN
    size = {}
    for full in repos:
        for lang, n in rest(f"https://api.github.com/repos/{full}/languages", token).items():
            if lang not in SKIP_LANGS:
                size[lang] = size.get(lang, 0) + n
    return size


COLORS = {"Python": "#3572A5", "TypeScript": "#3178c6", "CSS": "#663399", "JavaScript": "#f1e05a",
          "HTML": "#e34c26", "Dockerfile": "#384d54", "Shell": "#89e051"}


def langs_card(size):
    total = sum(size.values()) or 1
    top = sorted(size.items(), key=lambda kv: -kv[1])[:6]
    x, bar = 24, []
    for n, s in top:
        w = 322 * s / total
        bar.append(f'<rect x="{x:.1f}" y="66" width="{max(w, 1):.1f}" height="10" fill="{COLORS.get(n, "#8b949e")}" class="grow"/>')
        x += w
    rows = []
    for i, (n, s) in enumerate(top):
        cx, cy = 24 + (i % 2) * 170, 104 + (i // 2) * 26
        rows.append(f'<g class="row" style="animation-delay:{0.3 + i * 0.1:.2f}s">'
                    f'<circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{COLORS.get(n, "#8b949e")}"/>'
                    f'<text x="{cx + 16}" y="{cy}" class="t l">{escape(n)} <tspan class="v" font-size="13">{100 * s / total:.1f}%</tspan></text></g>')
    clip = '<clipPath id="bar"><rect x="24" y="66" width="322" height="10" rx="5"/></clipPath>'
    inner = clip + f'<g clip-path="url(#bar)">{"".join(bar)}</g>' + "\n".join(rows)
    return frame(370, 104 + ((len(top) + 1) // 2) * 26, "Top languages", inner)


def activity_card(u, days=30):
    cal = u["contributionsCollection"]["contributionCalendar"]["weeks"]
    pts = [(d["date"], d["contributionCount"]) for w in cal for d in w["contributionDays"]][-days:]
    W, H, x0, x1, y0, y1 = 370, 228, 30, 350, 186, 94
    top = max(max(c for _, c in pts), 1)
    xy = [(x0 + (x1 - x0) * i / (len(pts) - 1), y0 - (y0 - y1) * c / top) for i, (_, c) in enumerate(pts)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    area = f"M{x0},{y0} L" + " L".join(f"{x:.1f},{y:.1f}" for x, y in xy) + f" L{x1},{y0} Z"
    grid = "".join(f'<line x1="{x0}" x2="{x1}" y1="{y:.1f}" y2="{y:.1f}" stroke="#ffffff" stroke-opacity=".06"/>'
                   for y in (y1, (y0 + y1) / 2, y0))
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="#7ee2a8"/>' for (x, y), (_, c) in zip(xy, pts) if c)
    active = sum(1 for _, c in pts if c)
    total = sum(c for _, c in pts)
    inner = f"""<defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2fbf71" stop-opacity=".45"/><stop offset="1" stop-color="#2fbf71" stop-opacity="0"/></linearGradient></defs>
<text x="24" y="72" class="t l">{total} contributions in the last {days} days · {active} active days</text>
{grid}
<text x="{x0 - 6}" y="{y1 + 4}" text-anchor="end" class="t l" font-size="10">{top}</text>
<text x="{x0 - 6}" y="{y0 + 4}" text-anchor="end" class="t l" font-size="10">0</text>
<path d="{area}" fill="url(#fill)"/>
<polyline points="{line}" fill="none" stroke="#2fbf71" stroke-width="2.2" stroke-linejoin="round"/>
{dots}
<text x="{x0}" y="{y0 + 22}" class="t l" font-size="10">{pts[0][0][5:]}</text>
<text x="{x1}" y="{y0 + 22}" text-anchor="end" class="t l" font-size="10">{pts[-1][0][5:]}</text>"""
    return frame(W, H, "Contribution activity", inner)


if __name__ == "__main__":
    u = gql()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "stats.svg").write_text(stats_card(u), encoding="utf-8")
    (OUT / "activity.svg").write_text(activity_card(u), encoding="utf-8")
    (OUT / "langs.svg").write_text(langs_card(languages(u)), encoding="utf-8")
    print("wrote stats, activity and languages cards", "(private repos included)" if STATS_TOKEN else "(public repos)")
