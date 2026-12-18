#!/usr/bin/env python3
"""Generate SVG tiles for the GitHub profile README.

Data sources:
- GitHub Search API (issues/PRs authored by the user)
- GitLab public Events API (no token needed for public events)
Static content (name, tagline, tech stack) lives in data/profile.json.
Outputs light/dark variants under assets/. Standard library only.
"""
import json
import os
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GH_USER = "Hyd3-14"
GL_USER = "Hyd3-14"
# Public but not open source: work-related orgs whose items must not be
# amplified on the profile (titles stay out of every tile; the aggregate
# counts in ACTIVITY are numbers only and stay).
EXCLUDE_OWNERS = {"minamirinkan"}

THEMES = {
    "light": {"bg": "#FFFFFF", "border": "#D6D3D1", "text": "#111111",
              "muted": "#6B7280", "accent": "#B8860B", "chip": "#FAF6E3",
              "bar": "#E3C565",
              "gh": "#111111", "gl": "#E24329"},
    "dark": {"bg": "#0A0A0A", "border": "#333333", "text": "#FAFAF9",
             "muted": "#A3A3A3", "accent": "#FFD60A", "chip": "#1A1A1A",
             "bar": "#8A6D00",
             "gh": "#FAFAF9", "gl": "#FC6D26"},
}
FONT = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "'Space Mono',ui-monospace,Menlo,Consolas,monospace"


def font_style():
    """@font-face with Space Mono (subset WOFF2) embedded as data URIs.

    SVG images in a README cannot load external fonts, so the subset
    fonts committed under assets/fonts/ are inlined into every tile.
    Latin + symbols only (~13 KB per weight); CJK falls back to the
    viewer's system font.
    """
    import base64
    parts = []
    for weight, name in ((400, "spacemono-regular.woff2"),
                         (700, "spacemono-bold.woff2")):
        path = ROOT / "assets" / "fonts" / name
        if not path.exists():
            return ""
        b64 = base64.b64encode(path.read_bytes()).decode()
        parts.append(
            "@font-face{font-family:'Space Mono';font-weight:"
            f"{weight};src:url(data:font/woff2;base64,{b64}) "
            "format('woff2')}")
    return "<style>" + "".join(parts) + "</style>"
W = 840


def fetch_json(url, token=None):
    last = None
    for _ in range(3):
        req = urllib.request.Request(url,
                                     headers={"User-Agent": "profile-tiles"})
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return json.load(res), dict(res.headers)
        except Exception as e:
            last = e
    raise last


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def text_width(s, size):
    w = 0.0
    for ch in s:
        w += size * (1.0 if ord(ch) > 0x2E7F else 0.55)
    return w


def truncate(s, max_px, size):
    if text_width(s, size) <= max_px:
        return s
    while s and text_width(s + "…", size) > max_px:
        s = s[:-1]
    return s + "…"


def svg_open(height, width=None):
    width = width or W
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{height}" viewBox="0 0 {width} {height}" '
            f'font-family="{FONT}">' + font_style())


def frame(height, t, width=None):
    # Sharp corners, a hazard-stripe strip along the bottom edge and an
    # accent corner tick: the edgy part of the design language.
    width = width or W
    return [svg_open(height, width),
            '<defs><pattern id="hz" width="12" height="12" '
            'patternTransform="rotate(45)" patternUnits="userSpaceOnUse">'
            f'<rect width="6" height="12" fill="{t["accent"]}"/>'
            '</pattern></defs>',
            f'<rect x="0.5" y="0.5" width="{width-1}" height="{height-1}" '
            f'rx="3" fill="{t["bg"]}" stroke="{t["border"]}"/>',
            f'<rect x="1" y="{height-7}" width="{width-2}" height="6" '
            f'fill="url(#hz)" opacity="0.9"/>',
            f'<path d="M1 18 V4 Q1 1 4 1 H18" fill="none" '
            f'stroke="{t["accent"]}" stroke-width="3"/>']


def section_label(text, t):
    return (f'<text x="36" y="40" font-size="13.5" font-weight="700" '
            f'letter-spacing="2.5" font-family="{MONO}" '
            f'fill="{t["accent"]}">// {text}</text>')


def github_items(token):
    def search(q):
        url = ("https://api.github.com/search/issues?per_page=30&"
               "sort=created&order=desc&q=" + urllib.parse.quote(q))
        data, _ = fetch_json(url, token)
        return data
    # is:public is required: with a token, author search also counts
    # private repositories, which must never appear on a public profile.
    prs = search(f"author:{GH_USER} type:pr is:public")
    merged = search(f"author:{GH_USER} type:pr is:merged is:public")
    issues = search(f"author:{GH_USER} type:issue is:public")
    items = []
    for it in prs["items"] + issues["items"]:
        is_pr = "pull_request" in it
        merged_at = (it.get("pull_request") or {}).get("merged_at")
        state = "merged" if merged_at else it["state"]
        repo = it["repository_url"].rsplit("/", 2)[-2:]
        if repo[0] in EXCLUDE_OWNERS:
            continue
        items.append({
            "source": "GitHub", "kind": "PR" if is_pr else "Issue",
            "title": it["title"], "repo": "/".join(repo), "state": state,
            "date": it["created_at"][:10], "url": it["html_url"],
            "sort": it["created_at"],
        })
    stats = {"prs": prs["total_count"], "merged": merged["total_count"],
             "issues": issues["total_count"]}
    return items, stats


def github_oss(token):
    """Contributions to repositories owned by other people/orgs.

    Grouped per repository: merged PRs first, then issues (the user's
    bug reports often land as fixes by maintainers). -user: keeps own
    repos out; is:public keeps private work (e.g. team projects) out.
    """
    def search(q, per_page):
        url = ("https://api.github.com/search/issues?per_page="
               f"{per_page}&sort=created&order=desc&q="
               + urllib.parse.quote(q))
        data, _ = fetch_json(url, token)
        return data
    prs = search(f"author:{GH_USER} type:pr is:merged is:public "
                 f"-user:{GH_USER}", 100)
    issues = search(f"author:{GH_USER} type:issue is:public "
                    f"-user:{GH_USER}", 100)
    repos = {}
    for it in prs["items"] + issues["items"]:
        parts = it["repository_url"].rsplit("/", 2)[-2:]
        if parts[0] in EXCLUDE_OWNERS:
            continue
        repo = "/".join(parts)
        r = repos.setdefault(repo, {"repo": repo, "prs": 0, "issues": 0,
                                    "latest": None})
        if "pull_request" in it:
            r["prs"] += 1
            kind = "PR"
        else:
            r["issues"] += 1
            kind = "Issue"
        if r["latest"] is None or it["created_at"] > r["latest"]["sort"]:
            merged_at = (it.get("pull_request") or {}).get("merged_at")
            r["latest"] = {
                "kind": kind, "title": it["title"],
                "state": "merged" if merged_at else it["state"],
                "date": it["created_at"][:10], "sort": it["created_at"]}
    ranked = sorted(repos.values(),
                    key=lambda r: (r["prs"] > 0, r["prs"] + r["issues"],
                                   r["latest"]["sort"]),
                    reverse=True)
    # Count after exclusions, from the grouped items themselves: the
    # search total_count would include excluded owners.
    return ranked, sum(r["prs"] for r in ranked)


def gitlab_items():
    users, _ = fetch_json(
        "https://gitlab.com/api/v4/users?username=" + GL_USER)
    if not users:
        return [], 0
    uid = users[0]["id"]
    events, headers = fetch_json(
        f"https://gitlab.com/api/v4/users/{uid}/events?per_page=30")
    total = int(headers.get("X-Total", len(events)))
    items = []
    project_cache = {}
    for ev in events:
        ttype = ev.get("target_type")
        # GitLab reports issues as WorkItem in the Events API.
        if ttype not in ("Issue", "MergeRequest", "WorkItem") \
                or not ev.get("target_title"):
            continue
        pid = ev.get("project_id")
        if pid not in project_cache:
            try:
                proj, _ = fetch_json(f"https://gitlab.com/api/v4/projects/{pid}")
                project_cache[pid] = proj.get("path_with_namespace", str(pid))
            except Exception:
                project_cache[pid] = str(pid)
        action = (ev.get("action_name") or "").lower()
        state = ("merged" if "merged" in action else
                 "closed" if "closed" in action else "open")
        base = "https://gitlab.com/" + project_cache[pid]
        iid = ev.get("target_iid")
        url = (f"{base}/-/merge_requests/{iid}" if ttype == "MergeRequest"
               else f"{base}/-/work_items/{iid}" if iid else base)
        items.append({
            "source": "GitLab", "kind": "MR" if ttype == "MergeRequest" else "Issue",
            "title": ev["target_title"], "repo": project_cache[pid],
            "state": state, "date": ev["created_at"][:10],
            "url": url,
            "sort": ev["created_at"],
        })
    return items, total


def tile_hero(profile, t):
    h = 156
    out = frame(h, t)
    out.append(f'<text x="36" y="58" font-size="34" font-weight="700" '
               f'fill="{t["text"]}">{esc(profile["name"])}'
               f'<tspan fill="{t["muted"]}" font-size="20" font-weight="400">'
               f'  @{esc(profile["handle"])}</tspan></text>')
    out.append(f'<text x="36" y="92" font-size="15" font-weight="700" '
               f'letter-spacing="1.5" font-family="{MONO}" '
               f'fill="{t["accent"]}">{esc(profile["roles"].upper())}</text>')
    tag = truncate(profile["tagline"], W - 72, 15)
    out.append(f'<text x="36" y="120" font-size="15" fill="{t["muted"]}">'
               f'{esc(tag)}</text>')
    out.append(f'<rect x="36" y="132" width="72" height="5" '
               f'fill="{t["accent"]}"/>')
    out.append("</svg>")
    return "\n".join(out)


def github_private_counts(token):
    """Counts only (never titles) of authored items in private repos.

    Needs a token that can see the user's private repositories. Used
    solely for total_count; item bodies are never requested (per_page=1)
    and never rendered.
    """
    def total(q):
        url = ("https://api.github.com/search/issues?per_page=1&q="
               + urllib.parse.quote(q))
        data, _ = fetch_json(url, token)
        return data["total_count"]
    return {"prs": total(f"author:{GH_USER} type:pr is:private"),
            "issues": total(f"author:{GH_USER} type:issue is:private")}


def tile_stats(stats, oss_merged, private, t):
    h = 210 + (36 if private else 0)
    cells = [("Pull Requests", stats["prs"]), ("PRs Merged", stats["merged"]),
             ("Issues", stats["issues"]),
             ("OSS PRs Merged (others' repos)", oss_merged)]
    out = frame(h, t)
    out.append(section_label('PUBLIC ACTIVITY', t))
    cw = (W - 72) / 2
    for i, (label, val) in enumerate(cells):
        x = 36 + (i % 2) * cw
        y = 92 + (i // 2) * 76
        out.append(f'<text x="{x:.0f}" y="{y}" font-size="30" font-weight="700" '
                   f'font-family="{MONO}" fill="{t["text"]}">{val}</text>')
        out.append(f'<text x="{x:.0f}" y="{y+24}" font-size="13" '
                   f'fill="{t["muted"]}">{label}</text>')
    if private:
        out.append(f'<line x1="36" y1="206" x2="{W-36}" y2="206" '
                   f'stroke="{t["border"]}"/>')
        out.append(f'<text x="36" y="230" font-size="13.5" '
                   f'font-family="{MONO}" fill="{t["muted"]}">'
                   f'+ PRIVATE (content hidden): '
                   f'{private["prs"]:,} PRs · {private["issues"]:,} Issues'
                   f'</text>')
    out.append("</svg>")
    return "\n".join(out)


STATE_COLOR = {"merged": "#8250DF", "open": "#1A7F37", "closed": "#CF222E"}


def tile_recent(items, t):
    row_h = 48
    h = 60 + row_h * 5 + 12
    out = frame(h, t)
    out.append(section_label('RECENT CONTRIBUTIONS', t))
    for i, it in enumerate(items[:5]):
        y = 60 + i * row_h + 16
        src_color = t["gh"] if it["source"] == "GitHub" else t["gl"]
        out.append(f'<circle cx="44" cy="{y-5}" r="5" '
                   f'fill="{STATE_COLOR.get(it["state"], t["muted"])}"/>')
        badge = "GH" if it["source"] == "GitHub" else "GL"
        out.append(f'<text x="58" y="{y}" font-size="12" font-weight="700" '
                   f'fill="{src_color}">{badge}</text>')
        out.append(f'<text x="88" y="{y}" font-size="12" '
                   f'fill="{t["muted"]}">{it["kind"]}</text>')
        title = truncate(it["title"], W - 128 - 36, 14.5)
        out.append(f'<text x="128" y="{y}" font-size="14.5" '
                   f'fill="{t["text"]}">{esc(title)}</text>')
        out.append(f'<text x="128" y="{y+20}" font-size="12" '
                   f'fill="{t["muted"]}">'
                   f'{esc(it["repo"])} · {it["date"]}</text>')
    if not items:
        out.append(f'<text x="36" y="84" font-size="14" '
                   f'fill="{t["muted"]}">No recent public contributions</text>')
    out.append("</svg>")
    return "\n".join(out)


def tile_oss(repos, t):
    row_h = 48
    rows = repos[:5]
    h = 60 + row_h * max(len(rows), 1) + 12
    out = frame(h, t)
    out.append(section_label('OPEN SOURCE CONTRIBUTIONS', t))
    for i, r in enumerate(rows):
        y = 60 + i * row_h + 16
        out.append(f'<text x="36" y="{y}" font-size="15" font-weight="700" '
                   f'fill="{t["text"]}">{esc(truncate(r["repo"], 430, 15))}'
                   f'</text>')
        counts = []
        if r["prs"]:
            counts.append(f'{r["prs"]} PRs merged')
        if r["issues"]:
            counts.append(f'{r["issues"]} issues')
        out.append(f'<text x="{W-36}" y="{y}" font-size="12.5" '
                   f'fill="{t["muted"]}" text-anchor="end">'
                   f'{esc(" · ".join(counts))}</text>')
        lt = r["latest"]
        out.append(f'<circle cx="41" cy="{y+15}" r="4" '
                   f'fill="{STATE_COLOR.get(lt["state"], t["muted"])}"/>')
        latest = truncate(f'{lt["kind"]}: {lt["title"]}', W - 130 - 36, 13)
        out.append(f'<text x="54" y="{y+20}" font-size="13" '
                   f'fill="{t["muted"]}">{esc(latest)}</text>')
        out.append(f'<text x="{W-36}" y="{y+20}" font-size="12" '
                   f'fill="{t["muted"]}" text-anchor="end">{lt["date"]}</text>')
    if not rows:
        out.append(f'<text x="36" y="84" font-size="14" '
                   f'fill="{t["muted"]}">No external contributions yet</text>')
    out.append("</svg>")
    return "\n".join(out)


def tile_work(profile, t):
    rows = profile["works"]
    rh = 56
    h = 56 + rh * len(rows) + 14
    out = frame(h, t)
    out.append(section_label('SELECTED WORK', t))
    for i, w_ in enumerate(rows):
        y = 56 + i * rh
        out.append(f'<text x="36" y="{y+18}" font-size="15" '
                   f'font-weight="700" fill="{t["text"]}">'
                   f'{esc(w_["name"])}</text>')
        out.append(f'<text x="36" y="{y+38}" font-size="12.5" '
                   f'fill="{t["muted"]}">{esc(w_["desc"])}</text>')
        out.append(f'<text x="{W-36}" y="{y+18}" font-size="11" '
                   f'fill="{t["muted"]}" font-family="{MONO}" '
                   f'text-anchor="end">{esc(w_["meta"])}</text>')
        if i < len(rows) - 1:
            out.append(f'<line x1="36" x2="{W-36}" y1="{y+rh-6}" '
                       f'y2="{y+rh-6}" stroke="{t["border"]}"/>')
    out.append("</svg>")
    return "\n".join(out)


def tile_focus(profile, t):
    lines = profile["focus"]
    h = 64 + 24 * len(lines) + 16
    out = frame(h, t)
    out.append(section_label('CURRENT FOCUS', t))
    for i, ln in enumerate(lines):
        y = 70 + i * 24
        out.append(f'<circle cx="42" cy="{y-4}" r="3.5" '
                   f'fill="{t["accent"]}"/>')
        out.append(f'<text x="56" y="{y}" font-size="13.5" '
                   f'fill="{t["text"]}">{esc(ln)}</text>')
    out.append("</svg>")
    return "\n".join(out)


HALF_W = 412


def half_label(text, t):
    return (f'<text x="24" y="34" font-size="11" letter-spacing="2.5" '
            f'fill="{t["accent"]}" font-family="{MONO}" '
            f'font-weight="700">// {text}</text>')


def tile_contact(profile, t):
    h = 118
    out = frame(h, t, HALF_W)
    out.append(half_label('CONTACT', t))
    out.append(f'<text x="24" y="60" font-size="13.5" fill="{t["text"]}" '
               f'font-family="{MONO}">{esc(profile["contact_email"])}</text>')
    out.append(f'<text x="24" y="84" font-size="12" '
               f'fill="{t["muted"]}">Portfolio: hyd314.com</text>')
    out.append(f'<text x="24" y="102" font-size="12" '
               f'fill="{t["muted"]}">Japan (JST)</text>')
    out.append("</svg>")
    return "\n".join(out)


def tile_writing(profile, t):
    h = 118
    out = frame(h, t, HALF_W)
    out.append(half_label('WRITING', t))
    out.append(f'<text x="24" y="62" font-size="14" font-weight="700" '
               f'fill="{t["text"]}">Zenn</text>')
    out.append(f'<text x="90" y="62" font-size="12" fill="{t["muted"]}" '
               f'font-family="{MONO}">zenn.dev/hid3_14</text>')
    out.append(f'<text x="24" y="90" font-size="14" font-weight="700" '
               f'fill="{t["text"]}">Qiita</text>')
    out.append(f'<text x="90" y="90" font-size="12" fill="{t["muted"]}" '
               f'font-family="{MONO}">qiita.com/Hyd3-14</text>')
    out.append("</svg>")
    return "\n".join(out)


def github_weekly(token):
    """Authored public PRs + issues per week for the last 12 weeks."""
    def total(q):
        data, _ = fetch_json(
            "https://api.github.com/search/issues?q="
            + urllib.parse.quote(q) + "&per_page=1", token)
        return data["total_count"]
    today = datetime.now(timezone.utc).date()
    weeks = []
    for i in range(11, -1, -1):
        end = today - timedelta(days=7 * i)
        start = end - timedelta(days=6)
        n = total(f"author:{GH_USER} is:public created:{start}..{end}")
        weeks.append((f"{start.month}/{start.day}", n))
    return weeks


def tile_activity(weeks, t):
    h = 196
    base, top = 158, 58
    maxv = max([v for _, v in weeks] + [1])
    out = frame(h, t)
    out.append(section_label('ACTIVITY — PUBLIC PRS + ISSUES, '
                             'LAST 12 WEEKS', t))
    bw = 46
    gap = (W - 72 - bw * len(weeks)) / (len(weeks) - 1)
    x = 36.0
    for i, (lab, v) in enumerate(weeks):
        bh = max(2.0, (base - top) * v / maxv)
        y = base - bh
        col = t["accent"] if i == len(weeks) - 1 else t["bar"]
        out.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{bw}" '
                   f'height="{bh:.0f}" fill="{col}"/>')
        out.append(f'<text x="{x + bw / 2:.0f}" y="{y - 6:.0f}" '
                   f'font-size="11.5" font-weight="700" fill="{t["text"]}" '
                   f'font-family="{MONO}" text-anchor="middle">{v}</text>')
        out.append(f'<text x="{x + bw / 2:.0f}" y="{base + 16}" '
                   f'font-size="10" fill="{t["muted"]}" '
                   f'font-family="{MONO}" text-anchor="middle">{lab}</text>')
        x += bw + gap
    out.append(f'<line x1="36" x2="{W - 36}" y1="{base}" y2="{base}" '
               f'stroke="{t["border"]}"/>')
    out.append("</svg>")
    return "\n".join(out)


def tile_stack(profile, t):
    groups = profile["stack"]
    h = 56 + len(groups) * 44 + 8
    out = frame(h, t)
    out.append(section_label('TECH STACK', t))
    for i, g in enumerate(groups):
        y = 56 + i * 44 + 16
        out.append(f'<text x="36" y="{y}" font-size="13" font-weight="700" '
                   f'fill="{t["muted"]}">{esc(g["group"])}</text>')
        x = 150.0
        for item in g["items"]:
            wpx = text_width(item, 14) + 30
            out.append(f'<rect x="{x:.0f}" y="{y-18}" width="{wpx:.0f}" '
                       f'height="26" rx="2" fill="{t["chip"]}"/>')
            out.append(f'<circle cx="{x+13:.0f}" cy="{y-5}" r="3.5" '
                       f'fill="{t["accent"]}"/>')
            out.append(f'<text x="{x+21:.0f}" y="{y}" font-size="14" '
                       f'fill="{t["text"]}">{esc(item)}</text>')
            x += wpx + 10
    out.append("</svg>")
    return "\n".join(out)


def main():
    profile = json.loads((ROOT / "data/profile.json").read_text())
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    gh_items, stats = github_items(token)
    oss_repos, oss_merged = github_oss(token)
    private = None
    pat = os.environ.get("PROFILE_PAT")
    if pat:
        try:
            private = github_private_counts(pat)
            print(f"private counts source: api ({private['prs']} prs, "
                  f"{private['issues']} issues)")
        except Exception as e:
            print(f"private counts failed: {e}", file=sys.stderr)
    if private is None:
        fallback = ROOT / "data/private_counts.json"
        if fallback.exists():
            private = json.loads(fallback.read_text())
            print("private counts source: json-fallback")
    try:
        gl_items, gl_total = gitlab_items()
    except Exception as e:
        print(f"gitlab fetch failed: {e}", file=sys.stderr)
        gl_items, gl_total = [], 0
    recent = sorted(gh_items + gl_items, key=lambda x: x["sort"],
                    reverse=True)
    try:
        weeks = github_weekly(token)
    except Exception as e:
        print(f"weekly fetch failed: {e}", file=sys.stderr)
        weeks = []
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    builders = {"hero": lambda t: tile_hero(profile, t),
                "work": lambda t: tile_work(profile, t),
                "stats": lambda t: tile_stats(stats, oss_merged, private, t),
                "recent": lambda t: tile_recent(recent, t),
                "oss": lambda t: tile_oss(oss_repos, t),
                "focus": lambda t: tile_focus(profile, t),
                "stack": lambda t: tile_stack(profile, t),
                "contact": lambda t: tile_contact(profile, t),
                "writing": lambda t: tile_writing(profile, t)}
    if weeks:
        builders["activity"] = lambda t: tile_activity(weeks, t)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for name, build in builders.items():
        for theme, t in THEMES.items():
            svg = build(t)
            ET.fromstring(svg)
            (assets / f"{name}-{theme}.svg").write_text(svg + "\n")
            print(f"wrote assets/{name}-{theme}.svg")
    print(f"recent items: {len(recent)} (as of {stamp})")


if __name__ == "__main__":
    main()
