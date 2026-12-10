#!/usr/bin/env python3
"""Generates assets/stats.svg and assets/activity.svg for the profile README.
Stdlib only. Runs in GitHub Actions (see .github/workflows/stats.yml)."""
import os, re, sys, json, html, datetime as dt
import urllib.request, urllib.parse

USER = os.environ.get("GH_USER", "ShivashShetty")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
MOCK = "--mock" in sys.argv
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")

SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,sans-serif"
MONO = "'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace"
BG, PANEL, BORDER = "#0B0F19", "#0F1524", "#1E293B"
TXT, MUTED, DIM = "#E5E7EB", "#94A3B8", "#64748B"
C1, C2 = "#22D3EE", "#8B5CF6"
esc = html.escape

CSS = ("text{font-family:" + SANS + "}.m{font-family:" + MONO + "}"
       "@keyframes fu{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}"
       "@keyframes fi{from{opacity:0}to{opacity:1}}"
       "@keyframes gr{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
       ".fu{animation:fu .8s cubic-bezier(.2,.7,.2,1) both}.fi{animation:fi .6s ease both}"
       ".bar{transform-box:fill-box;transform-origin:left;animation:gr 1s cubic-bezier(.2,.7,.2,1) both}")

def svg(w, h, body, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img">'
            f'<defs>{defs}</defs><style>{CSS}</style>{body}</svg>\n')

def grad(i, a, b, x2=1, y2=0):
    return f'<linearGradient id="{i}" x1="0" y1="0" x2="{x2}" y2="{y2}"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'

def get(url, accept="application/vnd.github+json"):
    h = {"User-Agent": "profile-readme-stats", "Accept": accept}
    if TOKEN and "api.github.com" in url:
        h["Authorization"] = f"Bearer {TOKEN}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r:
        return r.read().decode()

def api(path):
    return json.loads(get("https://api.github.com" + path))

# ------------------------------------------------------------------ data
def fetch_calendar():
    page = get(f"https://github.com/users/{USER}/contributions", accept="text/html")
    counts = {}
    for cid, text in re.findall(r'for="(contribution-day-component-\d+-\d+)"[^>]*>([^<]*)</tool-tip>', page):
        m = re.match(r"(\d+) contribution", text.strip())
        counts[cid] = int(m.group(1)) if m else 0
    days = []
    for date, cid, lvl in re.findall(r'data-date="(\d{4}-\d\d-\d\d)" id="(contribution-day-component-\d+-\d+)" data-level="(\d)"', page):
        r, c = map(int, cid.split("-")[-2:])
        days.append(dict(date=date, row=r, col=c, level=int(lvl), n=counts.get(cid, 0)))
    return days

def streaks(days):
    ds = sorted(days, key=lambda d: d["date"])
    best = run = 0
    for d in ds:
        run = run + 1 if d["n"] > 0 else 0
        best = max(best, run)
    cur = 0
    i = len(ds) - 1
    if i >= 0 and ds[i]["n"] == 0:
        i -= 1                      # today not counted yet
    while i >= 0 and ds[i]["n"] > 0:
        cur += 1; i -= 1
    return cur, best

def fetch_stats():
    s = dict(repos="—", commits="—", prs="—", issues="—", stars="—", followers="—", langs=[])
    own = []
    try:
        u = api(f"/users/{USER}")
        s["followers"], s["repos"] = u["followers"], u["public_repos"]
    except Exception as e:
        print("user fetch failed:", e)
    try:
        repos, page = [], 1
        while True:
            chunk = api(f"/users/{USER}/repos?per_page=100&page={page}")
            repos += chunk
            if len(chunk) < 100: break
            page += 1
        own = [r for r in repos if not r["fork"]]
    except Exception as e:
        print("repo list failed, trying search:", e)
        try:
            res = api(f"/search/repositories?q=user:{USER}+fork:false&per_page=100")
            own = res["items"]
            if s["repos"] == "—": s["repos"] = res["total_count"]
        except Exception as e2:
            print("repo search failed:", e2)
    if own:
        s["stars"] = sum(r.get("stargazers_count", 0) for r in own)
        tot = {}
        for r in own:
            try:
                langs = api(f"/repos/{USER}/{r['name']}/languages")
            except Exception as e:
                print("languages failed for", r.get("name"), e)
                langs = {r["language"]: 1} if r.get("language") else {}
            for lang, b in langs.items():
                tot[lang] = tot.get(lang, 0) + b
        s["langs"] = sorted(tot.items(), key=lambda x: -x[1])[:5]
    if s["followers"] == "—":
        try:
            page = get(f"https://github.com/{USER}", accept="text/html")
            m = re.search(r'<span class="text-bold color-fg-default">([\d,.k]+)</span>\s*followers', page)
            if m: s["followers"] = m.group(1)
        except Exception as e:
            print("followers scrape failed:", e)
    for key, path in (("commits", f"/search/commits?q=author:{USER}&per_page=1"),
                      ("prs", f"/search/issues?q=author:{USER}+type:pr&per_page=1"),
                      ("issues", f"/search/issues?q=author:{USER}+type:issue&per_page=1")):
        try: s[key] = api(path)["total_count"]
        except Exception as e: print(key, "failed:", e)
    return s

# ------------------------------------------------------------------ render
def fmt(n): return f"{n:,}" if isinstance(n, int) else str(n)

def render_stats(s):
    W, H, PW = 1000, 224, 488
    defs = grad("n", "#FFFFFF", C1) + grad("a", C1, C2)
    items = [("REPOSITORIES", s["repos"]), ("TOTAL COMMITS", s["commits"]), ("PULL REQUESTS", s["prs"]),
             ("ISSUES OPENED", s["issues"]), ("STARS EARNED", s["stars"]), ("FOLLOWERS", s["followers"])]
    cells = []
    for i, (label, val) in enumerate(items):
        col, row = i % 2, i // 2
        x, y = 24 + col * 224, 62 + row * 52
        cells.append(f'<g class="fu" style="animation-delay:{i*0.08:.2f}s"><text x="{x}" y="{y+22}" font-size="25" font-weight="800" fill="url(#n)">{esc(fmt(val))}</text>'
                     f'<text class="m" x="{x}" y="{y+40}" font-size="10.5" letter-spacing="1.6" fill="{MUTED}">{label}</text></g>')
    left = (f'<rect x=".5" y=".5" width="{PW-1}" height="{H-1}" rx="14" fill="{PANEL}" stroke="{BORDER}"/>'
            f'<rect x="24" y="0" width="36" height="3" rx="1.5" fill="url(#a)"/>'
            f'<circle cx="28" cy="32" r="4" fill="{C1}"/><text class="m" x="42" y="36.5" font-size="12" letter-spacing="2" fill="{TXT}">GITHUB STATS</text>'
            + "".join(cells))
    ox = PW + 24
    palette = [C1, C2, "#3B82F6", "#34D399", "#F59E0B"]
    total = sum(b for _, b in s["langs"]) or 1
    rows = []
    for i, (lang, b) in enumerate(s["langs"]):
        y = 62 + i * 29
        pct = b / total * 100
        bw = max(pct / 100 * 250, 4)
        c = palette[i % 5]
        rows.append(f'<g class="fu" style="animation-delay:{i*0.08:.2f}s"><text x="{ox+24}" y="{y+11}" font-size="13" fill="{TXT}">{esc(lang)}</text>'
                    f'<rect x="{ox+148}" y="{y+2}" width="250" height="10" rx="5" fill="#16203A"/>'
                    f'<rect class="bar" x="{ox+148}" y="{y+2}" width="{bw:.1f}" height="10" rx="5" fill="{c}" style="animation-delay:{0.2+i*0.1:.1f}s"/>'
                    f'<text class="m" x="{ox+PW-24}" y="{y+11}" font-size="11.5" text-anchor="end" fill="{MUTED}">{pct:.1f}%</text></g>')
    if not rows:
        rows = [f'<text class="m" x="{ox+24}" y="100" font-size="12" fill="{DIM}">Run the "Update Stats" workflow to populate.</text>']
    right = (f'<rect x="{ox+.5}" y=".5" width="{PW-1}" height="{H-1}" rx="14" fill="{PANEL}" stroke="{BORDER}"/>'
             f'<rect x="{ox+24}" y="0" width="36" height="3" rx="1.5" fill="url(#a)"/>'
             f'<circle cx="{ox+28}" cy="32" r="4" fill="{C2}"/><text class="m" x="{ox+42}" y="36.5" font-size="12" letter-spacing="2" fill="{TXT}">TOP LANGUAGES</text>'
             + "".join(rows))
    return svg(W, H, left + right, defs)

def render_activity(days):
    W = 1000
    defs = grad("n", "#FFFFFF", C1) + grad("a", C1, C2)
    cell, gap = 13, 3
    ncols = max(d["col"] for d in days) + 1 if days else 53
    gw = ncols * (cell + gap) - gap
    gx = (W - gw) / 2 + 14
    top = 128
    H = top + 7 * (cell + gap) + 50
    total = sum(d["n"] for d in days)
    active = sum(1 for d in days if d["n"] > 0)
    peak = max((d["n"] for d in days), default=0)
    colors = ["#141B2B", "#164E63", "#0E7490", "#22D3EE", "#A5F3FC"]
    stats = [("CONTRIBUTIONS · LAST YEAR", fmt(total)), ("ACTIVE DAYS", fmt(active)), ("BEST DAY · CONTRIBUTIONS", fmt(peak))]
    sw = (W - 48) / 3
    st = "".join(f'<g class="fu" style="animation-delay:{i*0.1:.1f}s"><text x="{24+i*sw:.0f}" y="62" font-size="30" font-weight="800" fill="url(#n)">{esc(v)}</text>'
                 f'<text class="m" x="{24+i*sw:.0f}" y="82" font-size="10.5" letter-spacing="1.6" fill="{MUTED}">{l}</text></g>' for i, (l, v) in enumerate(stats))
    cells, months, seen = [], [], set()
    for d in days:
        x = gx + d["col"] * (cell + gap)
        y = top + d["row"] * (cell + gap)
        cells.append(f'<rect class="fi" x="{x:.0f}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{colors[d["level"]]}" style="animation-delay:{d["col"]*0.025:.2f}s"/>')
        if d["row"] == 0:
            mo = d["date"][5:7]
            if mo not in seen and d["col"] < ncols - 2:
                seen.add(mo)
                months.append(f'<text class="m" x="{x:.0f}" y="{top-10}" font-size="10.5" fill="{DIM}">{dt.date.fromisoformat(d["date"]).strftime("%b").upper()}</text>')
    dl = "".join(f'<text class="m" x="{gx-10:.0f}" y="{top+r*(cell+gap)+10}" font-size="9.5" text-anchor="end" fill="{DIM}">{t}</text>' for r, t in ((1, "MON"), (3, "WED"), (5, "FRI")))
    ly = top + 7 * (cell + gap) + 14
    lx = gx + gw - 5 * (cell + gap) - 70
    legend = (f'<text class="m" x="{lx-8:.0f}" y="{ly+10}" font-size="10" text-anchor="end" fill="{DIM}">LESS</text>'
              + "".join(f'<rect x="{lx+i*(cell+gap):.0f}" y="{ly}" width="{cell}" height="{cell}" rx="3" fill="{c}"/>' for i, c in enumerate(colors))
              + f'<text class="m" x="{lx+5*(cell+gap)+4:.0f}" y="{ly+10}" font-size="10" fill="{DIM}">MORE</text>')
    body = (f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="14" fill="{PANEL}" stroke="{BORDER}"/>'
            f'<rect x="24" y="0" width="36" height="3" rx="1.5" fill="url(#a)"/>' + st + "".join(months) + dl + "".join(cells) + legend)
    return svg(W, H, body, defs)

def main():
    os.makedirs(OUT, exist_ok=True)
    try:
        days = fetch_calendar()
    except Exception as e:
        print("calendar failed:", e); days = []
    if MOCK:
        stats = dict(repos=14, commits=312, prs=9, issues=4, stars=21, followers=17,
                     langs=[("Python", 52000), ("JavaScript", 31000), ("SQL", 9000), ("TypeScript", 5000), ("HTML", 3000)])
    else:
        stats = fetch_stats()
    open(os.path.join(OUT, "stats.svg"), "w").write(render_stats(stats))
    if days or not os.path.exists(os.path.join(OUT, "activity.svg")):
        open(os.path.join(OUT, "activity.svg"), "w").write(render_activity(days))
    print("ok:", len(days), "days,", stats["repos"], "repos")

if __name__ == "__main__":
    main()
