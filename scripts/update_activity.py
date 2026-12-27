#!/usr/bin/env python3
"""Refresh the profile README with recent public GitHub events."""
from datetime import datetime, timezone
from html import escape
from urllib.request import Request, urlopen
import json
import os

USERNAME = "Rithishwaran1816"
README = "README.md"
START = "<!-- RECENT-ACTIVITY:START -->"
END = "<!-- RECENT-ACTIVITY:END -->"
API = f"https://api.github.com/users/{USERNAME}/events/public?per_page=30"

def get_events():
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-recent-activity",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(API, headers=headers)
    with urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))

def describe(event):
    kind = event.get("type", "")
    payload = event.get("payload") or {}
    repo = (event.get("repo") or {}).get("name", "")
    repo_name = escape(repo)
    title = ""
    url = f"https://github.com/{repo}" if repo else f"https://github.com/{USERNAME}"

    if kind == "PushEvent":
        commits = payload.get("commits") or []
        count = payload.get("size", len(commits))
        title = f"Pushed {count} commit{'s' if count != 1 else ''}"
        if commits:
            sha = commits[-1].get("sha", "")[:7]
            if sha and repo:
                url = f"https://github.com/{repo}/commit/{sha}"
    elif kind == "PullRequestEvent":
        pr = payload.get("pull_request") or {}
        action = payload.get("action", "updated")
        title = f"{action.capitalize()} pull request #{pr.get('number', '')}: {pr.get('title', 'Untitled')}"
        url = pr.get("html_url", url)
    elif kind == "IssuesEvent":
        issue = payload.get("issue") or {}
        title = f"{payload.get('action', 'updated').capitalize()} issue #{issue.get('number', '')}: {issue.get('title', 'Untitled')}"
        url = issue.get("html_url", url)
    elif kind == "IssueCommentEvent":
        issue = payload.get("issue") or {}
        title = f"Commented on issue/PR #{issue.get('number', '')}: {issue.get('title', 'Untitled')}"
        url = issue.get("html_url", url)
    elif kind == "PullRequestReviewEvent":
        pr = payload.get("pull_request") or {}
        title = f"Reviewed pull request #{pr.get('number', '')}: {pr.get('title', 'Untitled')}"
        url = pr.get("html_url", url)
    elif kind == "CreateEvent":
        ref_type = payload.get("ref_type", "repository")
        ref = payload.get("ref")
        title = f"Created {ref_type}" + (f" `{ref}`" if ref else "")
    elif kind == "ReleaseEvent":
        release = payload.get("release") or {}
        title = f"{payload.get('action', 'published').capitalize()} release: {release.get('name') or release.get('tag_name', 'release')}"
        url = release.get("html_url", url)
    elif kind == "ForkEvent":
        title = "Forked a repository"
    elif kind == "WatchEvent":
        title = "Starred a repository"
    else:
        return None

    created = event.get("created_at")
    if created:
        date = datetime.fromisoformat(created.replace("Z", "+00:00")).astimezone(timezone.utc)
        date_label = date.strftime("%d %b %Y · %H:%M UTC")
    else:
        date_label = "Date unavailable"
    return f"- **{escape(title)}** in [{repo_name}]({url}) · <sub>{date_label}</sub>"

def render(events):
    rows = []
    seen = set()
    for event in events:
        row = describe(event)
        if row and row not in seen:
            rows.append(row)
            seen.add(row)
        if len(rows) == 8:
            break
    if not rows:
        rows = ["_No recent public events were returned by GitHub. Visit the [profile activity page](https://github.com/Rithishwaran1816) for the latest activity._"]
    refreshed = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    return "\n".join([
        "### Recent engineering activity",
        "",
        *rows,
        "",
        f"<sub>Automatically refreshed from GitHub's public events feed · Last updated: {refreshed}. Only public events available through the feed appear here.</sub>",
    ])

def main():
    with open(README, "r", encoding="utf-8") as file:
        readme = file.read()
    if START not in readme or END not in readme:
        raise SystemExit("README activity markers are missing; refusing to rewrite the file.")
    if readme.count(START) != 1 or readme.count(END) != 1:
        raise SystemExit("README activity markers are not unique; refusing to rewrite the file.")
    events = get_events()
    section = START + "\n" + render(events) + "\n" + END
    before, rest = readme.split(START, 1)
    _, after = rest.split(END, 1)
    updated = before + section + after
    with open(README, "w", encoding="utf-8") as file:
        file.write(updated)

if __name__ == "__main__":
    main()
