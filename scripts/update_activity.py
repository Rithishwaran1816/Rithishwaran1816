#!/usr/bin/env python3
"""Refresh the profile README and its animated ASCII activity timeline."""
from datetime import datetime, timezone
from html import escape
from urllib.request import Request, urlopen
import json
import os

USERNAME = "Rithishwaran1816"
README = "README.md"
SVG_PATH = "assets/obsidian-ascii-activity.svg"
START = "<!-- RECENT-ACTIVITY:START -->"
END = "<!-- RECENT-ACTIVITY:END -->"
API = f"https://api.github.com/users/{USERNAME}/events/public?per_page=30"

def api_get(path):
    """Fetch one GitHub API resource using the workflow token when available."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-recent-activity",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(f"https://api.github.com{path}", headers=headers)
    with urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))

def get_events():
    return api_get(f"/users/{USERNAME}/events/public?per_page=30")

def event_resource(repo, kind, number):
    """Enrich compact event payloads with the canonical PR or issue title and URL."""
    if not repo or not number:
        return {}
    try:
        if kind == "PullRequestEvent":
            return api_get(f"/repos/{repo}/pulls/{number}")
        return api_get(f"/repos/{repo}/issues/{number}")
    except Exception as error:
        print(f"Could not enrich {kind} #{number} in {repo}: {error}")
        return {}

def describe(event):
    kind = event.get("type", "")
    payload = event.get("payload") or {}
    repo = (event.get("repo") or {}).get("name", "")
    title = ""
    url = f"https://github.com/{repo}" if repo else f"https://github.com/{USERNAME}"
    tag = "EVENT"

    if kind == "PushEvent":
        commits = payload.get("commits") or []
        count = payload.get("size") or payload.get("distinct_size") or len(commits) or 1
        title = f"Pushed {count} commit{'s' if count != 1 else ''}"
        tag = "PUSH"
        head = payload.get("head") or ""
        sha = head[:7] if head else (commits[-1].get("sha", "")[:7] if commits else "")
        if sha and repo:
            url = f"https://github.com/{repo}/commit/{sha}"
    elif kind == "PullRequestEvent":
        pr = payload.get("pull_request") or {}
        number = pr.get("number") or payload.get("number")
        if not pr.get("title") or not pr.get("html_url"):
            pr = {**event_resource(repo, kind, number), **pr}
        action = payload.get("action", "updated").capitalize()
        merged = bool((pr.get("merged") or (pr.get("merged_at"))) and action == "Closed")
        verb = "Merged" if merged else action
        title_text = pr.get("title") or f"Pull request #{number}"
        title = f"{verb} PR #{number}: {title_text}"
        url = pr.get("html_url") or (f"https://github.com/{repo}/pull/{number}" if repo and number else url)
        tag = "PULL REQUEST"
    elif kind == "IssuesEvent":
        issue = payload.get("issue") or {}
        number = issue.get("number") or payload.get("number")
        if not issue.get("title") or not issue.get("html_url"):
            issue = {**event_resource(repo, kind, number), **issue}
        title = f"{payload.get('action', 'updated').capitalize()} issue #{number}: {issue.get('title') or f'Issue #{number}'}"
        url = issue.get("html_url") or (f"https://github.com/{repo}/issues/{number}" if repo and number else url)
        tag = "ISSUE"
    elif kind == "IssueCommentEvent":
        issue = payload.get("issue") or {}
        number = issue.get("number") or payload.get("issue", {}).get("number")
        if not issue.get("title") or not issue.get("html_url"):
            issue = {**event_resource(repo, "IssuesEvent", number), **issue}
        title = f"Commented on #{number}: {issue.get('title') or f'Issue #{number}'}"
        url = issue.get("html_url") or (f"https://github.com/{repo}/issues/{number}" if repo and number else url)
        tag = "COMMENT"
    elif kind == "PullRequestReviewEvent":
        pr = payload.get("pull_request") or {}
        number = pr.get("number") or payload.get("number")
        if not pr.get("title") or not pr.get("html_url"):
            pr = {**event_resource(repo, "PullRequestEvent", number), **pr}
        title = f"Reviewed PR #{number}: {pr.get('title') or f'Pull request #{number}'}"
        url = pr.get("html_url") or (f"https://github.com/{repo}/pull/{number}" if repo and number else url)
        tag = "REVIEW"
    elif kind == "CreateEvent":
        ref_type = payload.get("ref_type", "repository")
        ref = payload.get("ref")
        title = f"Created {ref_type}" + (f" {ref}" if ref else "")
        tag = "CREATE"
    elif kind == "ReleaseEvent":
        release = payload.get("release") or {}
        title = f"{payload.get('action', 'published').capitalize()} release: {release.get('name') or release.get('tag_name', 'release')}"
        url = release.get("html_url", url)
        tag = "RELEASE"
    elif kind == "ForkEvent":
        title = "Forked a repository"
        tag = "FORK"
    elif kind == "WatchEvent":
        title = "Starred a repository"
        tag = "STAR"
    else:
        return None

    created = event.get("created_at")
    if created:
        date = datetime.fromisoformat(created.replace("Z", "+00:00")).astimezone(timezone.utc)
        date_label = date.strftime("%d %b %Y · %H:%M UTC")
    else:
        date_label = "Date unavailable"
    return {
        "title": title,
        "repo": repo or "GitHub",
        "url": url,
        "date": date_label,
        "tag": tag,
    }

def collect(events):
    rows, seen = [], set()
    for event in events:
        item = describe(event)
        if item and (item["title"], item["repo"], item["date"]) not in seen:
            rows.append(item)
            seen.add((item["title"], item["repo"], item["date"]))
        if len(rows) == 7:
            break
    return rows

def render_svg(rows):
    height = 176 + max(1, len(rows)) * 48
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="{height}" viewBox="0 0 1100 {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Animated ASCII GitHub activity timeline</title>',
        '<desc id="desc">Recent public GitHub events displayed as a terminal timeline in the Obsidian Burgundy and antique gold theme.</desc>',
        '<defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#21151D"/><stop offset=".55" stop-color="#141116"/><stop offset="1" stop-color="#101014"/></linearGradient>',
        '<linearGradient id="gold"><stop stop-color="#762F46"/><stop offset=".55" stop-color="#B45C76"/><stop offset="1" stop-color="#D8B77E"/></linearGradient>',
        '<linearGradient id="scan"><stop stop-color="#D8B77E" stop-opacity="0"/><stop offset=".5" stop-color="#D8B77E" stop-opacity=".16"/><stop offset="1" stop-color="#D8B77E" stop-opacity="0"/></linearGradient>',
        '<clipPath id="clip"><rect x="1" y="1" width="1098" height="' + str(height-2) + '" rx="15"/></clipPath></defs>',
        f'<g clip-path="url(#clip)"><rect width="1100" height="{height}" rx="16" fill="url(#bg)"/>',
        f'<rect x="1" y="1" width="1098" height="{height-2}" rx="15" fill="none" stroke="#684052"/>',
        '<path d="M0 2H1100" stroke="url(#gold)" stroke-width="3"/>',
        '<g font-family="monospace" font-size="12" fill="#B45C76" opacity=".22">',
        '<text x="28" y="54">01010011 01010100 01010010 01000101 01000001 01001101</text>',
        '<text x="28" y="80">[ git ] --&gt; [ build ] --&gt; [ test ] --&gt; [ ship ] --&gt; [ repeat ]</text>',
        '<text x="28" y="106">:: . * + # @ # + * . :: . * + # @ # + * . :: . * + # @ #</text></g>',
        '<rect x="-220" y="0" width="190" height="' + str(height) + '" fill="url(#scan)"><animate attributeName="x" values="-220;1180;-220" dur="5s" repeatCount="indefinite"/></rect>',
        '<g font-family="monospace" font-size="12" fill="#D8B77E">',
        '<text x="28" y="128">[ SYSTEM ] <tspan fill="#FFF6EF">STREAMING ACTIVITY</tspan><animate attributeName="opacity" values=".45;1;.45" dur="2.4s" repeatCount="indefinite"/></text>',
        '<text x="410" y="128" fill="#B45C76">0101 :: 1100 :: 0101 :: 1010<animate attributeName="x" values="410;455;410" dur="4s" repeatCount="indefinite"/></text>',
        '<text x="28" y="164" fill="#D8B77E">root@profile:~$ tail -f activity.log</text>',
        '<rect x="330" y="151" width="8" height="15" fill="#D8B77E"><animate attributeName="opacity" values="1;0;1" dur=".8s" repeatCount="indefinite"/></rect>',
        '</g>',
        '<g font-family="monospace"><text x="28" y="31" fill="#D8B77E" font-size="11" letter-spacing="2">OBSIDIAN / ACTIVITY.STREAM</text>',
        '<text x="1070" y="31" fill="#D8B77E" font-size="11" text-anchor="end">PUBLIC EVENTS</text>',
        '<circle cx="1047" cy="27" r="4" fill="#D8B77E"><animate attributeName="opacity" values=".2;1;.2" dur="1.6s" repeatCount="indefinite"/></circle></g>',
        '<text x="28" y="145" fill="#FFF6EF" font-family="Georgia,serif" font-size="25">Recent engineering activity</text>',
        '<text x="1070" y="145" fill="#B45C76" font-family="monospace" font-size="10" text-anchor="end">LIVE SNAPSHOT / REFRESHED BY ACTIONS</text>',
    ]
    if not rows:
        parts.append('<text x="30" y="205" fill="#FFF6EF" font-family="monospace" font-size="14">└─ No recent public events returned by GitHub.</text>')
    for index, item in enumerate(rows):
        y = 190 + index * 48
        branch = "└─" if index == len(rows)-1 else "├─"
        title = escape(item["title"])
        repo = escape(item["repo"])
        date = escape(item["date"])
        tag = escape(item["tag"])
        parts.extend([
            f'<path d="M35 {y-9} V{y+28}" stroke="#684052" stroke-width="1.5"/>',
            f'<circle cx="35" cy="{y+1}" r="4" fill="#D8B77E"><animate attributeName="r" values="3;6;3" dur="{1.5 + index*.17:.2f}s" repeatCount="indefinite"/><animate attributeName="opacity" values=".45;1;.45" dur="{1.5 + index*.17:.2f}s" repeatCount="indefinite"/></circle>',
            f'<text x="55" y="{y+5}" fill="#D8B77E" font-family="monospace" font-size="10" letter-spacing="1">{tag}</text>',
            f'<text x="180" y="{y+5}" fill="#FFF6EF" font-family="monospace" font-size="14" opacity="0">{title[:88]}<animate attributeName="opacity" values="0;1;1" keyTimes="0;.18;1" dur="1.8s" begin="{index*.22:.2f}s" repeatCount="indefinite"/></text>',
            f'<text x="180" y="{y+5}" fill="#D8B77E" font-family="monospace" font-size="14" opacity="0">›<animate attributeName="opacity" values="1;0" dur=".65s" begin="{index*.22:.2f}s" repeatCount="indefinite"/></text>',
            f'<text x="180" y="{y+25}" fill="#C9AEB8" font-family="monospace" font-size="11">{repo[:48]}  ·  {date}</text>',
            f'<text x="1065" y="{y+5}" fill="#B45C76" font-family="monospace" font-size="12" text-anchor="end">0{index+1}</text>',
        ])
    footer_y = height - 20
    parts.extend([
        f'<text x="28" y="{footer_y}" fill="#8E7480" font-family="monospace" font-size="10">SOURCE: GITHUB PUBLIC EVENTS API</text>',
        f'<text x="1070" y="{footer_y}" fill="#8E7480" font-family="monospace" font-size="10" text-anchor="end">AUTO-REFRESH / 6H</text>',
        '<rect x="28" y="0" width="7" height="14" fill="#D8B77E"><animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite"/></rect>',
        '</g></svg>',
    ])
    os.makedirs("assets", exist_ok=True)
    with open(SVG_PATH, "w", encoding="utf-8") as file:
        file.write("\n".join(parts))

def render_markdown(rows):
    if not rows:
        return "_No recent public events were returned by GitHub. Visit the [profile activity page](https://github.com/Rithishwaran1816) for the latest activity._"
    lines = ["<details>", "<summary>Open accessible event links</summary>", ""]
    for index, item in enumerate(rows):
        branch = "└──" if index == len(rows)-1 else "├──"
        title = escape(item["title"])
        repo = escape(item["repo"])
        lines.append(f"- `{branch}` **[{title}]({item['url']})**")
        lines.append(f"  - `{repo}` · <sub>{item['date']}</sub>")
    lines.extend(["", "</details>"])
    return "\n".join(lines)

def main():
    with open(README, "r", encoding="utf-8") as file:
        readme = file.read()
    if readme.count(START) != 1 or readme.count(END) != 1:
        raise SystemExit("README activity markers are missing or not unique; refusing to rewrite the file.")
    events = get_events()
    rows = collect(events)
    render_svg(rows)
    refreshed = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    section = "\n".join([
        '<div align="center">',
        '  <img src="./assets/obsidian-ascii-activity.gif" width="100%" alt="Frame-by-frame animated ASCII terminal with a rotating wireframe cube and recent public GitHub events" />',
        '</div>',
        "",
        render_markdown(rows),
        "",
        f"<sub>Automatically refreshed from GitHub's public events feed · Last updated: {refreshed} · Public events only.</sub>",
    ])
    before, rest = readme.split(START, 1)
    _, after = rest.split(END, 1)
    updated = before + START + "\n" + section + "\n" + END + after
    with open(README, "w", encoding="utf-8") as file:
        file.write(updated)

if __name__ == "__main__":
    main()
