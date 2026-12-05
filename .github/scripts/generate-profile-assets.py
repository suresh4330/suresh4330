#!/usr/bin/env python3
"""Generate self-hosted GitHub profile cards for the profile README."""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "suresh4330")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = Path("dist")
OUT.mkdir(parents=True, exist_ok=True)

BG = "#161B22"
BORDER = "#30363D"
TEXT = "#E6EDF3"
MUTED = "#8B949E"
ACCENT = "#36BCF7"
PALETTE = ["#36BCF7", "#7AA2F7", "#BB9AF7", "#9ECE6A", "#E0AF68", "#F7768E"]


def request(url: str) -> bytes:
    headers = {
        "User-Agent": "github-profile-assets-generator",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as response:
        return response.read()


def get_json(url: str):
    return json.loads(request(url).decode("utf-8"))


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def write_svg(name: str, svg: str) -> None:
    (OUT / name).write_text(svg, encoding="utf-8")


def card_shell(width: int, height: int, title: str, subtitle: str = "") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">'
        f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="16" '
        f'fill="{BG}" stroke="{BORDER}"/>'
        f'<text x="24" y="34" fill="{TEXT}" font-family="Segoe UI,Arial,sans-serif" '
        f'font-size="17" font-weight="700" letter-spacing="1">{esc(title)}</text>'
        f'<text x="24" y="55" fill="{MUTED}" font-family="Segoe UI,Arial,sans-serif" '
        f'font-size="11">{esc(subtitle)}</text>'
    )


def generate_stats(repositories: list[dict]) -> None:
    stars = sum(int(repo.get("stargazers_count") or 0) for repo in repositories)
    forks = sum(int(repo.get("forks_count") or 0) for repo in repositories)
    values = [
        ("PUBLIC REPOS", len(repositories)),
        ("REPOSITORY STARS", stars),
        ("REPOSITORY FORKS", forks),
    ]
    svg = [
        card_shell(
            500,
            178,
            "GITHUB SNAPSHOT",
            "Public repository metrics · automatically refreshed",
        )
    ]
    box_w = 142
    for index, (label, value) in enumerate(values):
        x = 24 + index * 153
        svg.append(
            f'<rect x="{x}" y="78" width="{box_w}" height="76" rx="10" '
            f'fill="#1F2630" stroke="{BORDER}"/>'
        )
        svg.append(
            f'<text x="{x+13}" y="111" fill="{ACCENT}" font-family="Segoe UI,Arial,sans-serif" '
            f'font-size="26" font-weight="700">{esc(value)}</text>'
        )
        svg.append(
            f'<text x="{x+13}" y="135" fill="{MUTED}" font-family="Segoe UI,Arial,sans-serif" '
            f'font-size="9" letter-spacing=".3">{esc(label)}</text>'
        )
    svg.append("</svg>")
    write_svg("github-stats.svg", "\n".join(svg))


def fetch_languages(repositories: list[dict]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for repo in repositories:
        languages_url = repo.get("languages_url")
        if not languages_url:
            continue
        try:
            language_bytes = get_json(languages_url)
        except Exception as exc:
            print(
                f"Skipping language data for {repo.get('name')}: {exc}",
                file=sys.stderr,
            )
            continue
        for language, count in language_bytes.items():
            totals[language] = totals.get(language, 0) + int(count)
    return totals


def generate_languages(totals: dict[str, int]) -> None:
    width, height = 500, 214
    svg = [
        card_shell(
            width,
            height,
            "TOP LANGUAGES",
            "Language bytes across public repositories",
        )
    ]
    sorted_langs = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:6]
    total = sum(totals.values())
    if not sorted_langs or total == 0:
        svg.append(
            f'<text x="24" y="108" fill="{MUTED}" font-family="Segoe UI,Arial,sans-serif" '
            f'font-size="13">Language data is not available yet.</text>'
        )
    else:
        y = 83
        for index, (language, amount) in enumerate(sorted_langs):
            percent = amount / total * 100
            color = PALETTE[index % len(PALETTE)]
            svg.append(
                f'<text x="24" y="{y+10}" fill="{TEXT}" font-family="Segoe UI,Arial,sans-serif" '
                f'font-size="12">{esc(language)}</text>'
            )
            svg.append(
                f'<rect x="145" y="{y}" width="255" height="12" rx="6" fill="#30363D"/>'
            )
            svg.append(
                f'<rect x="145" y="{y}" width="{max(2, 255*percent/100):.1f}" height="12" '
                f'rx="6" fill="{color}"/>'
            )
            svg.append(
                f'<text x="474" y="{y+10}" text-anchor="end" fill="{MUTED}" '
                f'font-family="Segoe UI,Arial,sans-serif" font-size="11">{percent:.1f}%</text>'
            )
            y += 21
    svg.append("</svg>")
    write_svg("top-languages.svg", "\n".join(svg))


def fetch_recent_public_pushes() -> list[dict]:
    events: list[dict] = []
    for page in range(1, 4):
        url = (
            f"https://api.github.com/users/{urllib.parse.quote(USERNAME)}/events/public"
            f"?per_page=100&page={page}"
        )
        batch = get_json(url)
        if not isinstance(batch, list) or not batch:
            break
        events.extend(batch)
        if len(batch) < 100:
            break
    return events


def generate_activity() -> None:
    width, height = 980, 214
    title = "RECENT PUBLIC ACTIVITY"
    subtitle = "Public repository pushes · weekly view · latest 12 weeks"
    svg = [card_shell(width, height, title, subtitle)]

    try:
        events = fetch_recent_public_pushes()
        today = dt.datetime.now(dt.timezone.utc).date()
        current_monday = today - dt.timedelta(days=today.weekday())
        first_monday = current_monday - dt.timedelta(weeks=11)
        weekly: dict[dt.date, int] = {
            first_monday + dt.timedelta(weeks=i): 0 for i in range(12)
        }

        for event in events:
            if event.get("type") != "PushEvent":
                continue
            created = dt.datetime.fromisoformat(
                event["created_at"].replace("Z", "+00:00")
            ).date()
            monday = created - dt.timedelta(days=created.weekday())
            if monday not in weekly:
                continue
            payload = event.get("payload") or {}
            count = payload.get("size")
            if count is None:
                count = len(payload.get("commits") or [])
            weekly[monday] += max(0, int(count or 0))

        max_value = max(weekly.values(), default=0)
        if max_value == 0:
            svg.append(
                f'<text x="24" y="104" fill="{MUTED}" font-family="Segoe UI,Arial,sans-serif" '
                f'font-size="13">No public push events were returned for the latest 12 weeks.</text>'
            )
            svg.append(
                f'<text x="24" y="128" fill="{MUTED}" font-family="Segoe UI,Arial,sans-serif" '
                f'font-size="11">This chart covers public activity only, not private contributions.</text>'
            )
        else:
            plot_x = 48
            plot_y = 82
            plot_h = 88
            bar_w = 42
            step = 73
            max_bar_h = 72
            total_pushes = sum(weekly.values())
            svg.append(
                f'<text x="944" y="34" text-anchor="end" fill="{ACCENT}" '
                f'font-family="Segoe UI,Arial,sans-serif" font-size="13" font-weight="700">'
                f'{total_pushes} public commits</text>'
            )
            svg.append(
                f'<line x1="{plot_x-8}" y1="{plot_y+plot_h}" x2="940" y2="{plot_y+plot_h}" '
                f'stroke="{BORDER}" stroke-width="1"/>'
            )
            for index, (monday, count) in enumerate(weekly.items()):
                x = plot_x + index * step
                bar_h = max_bar_h * count / max_value if count else 2
                y = plot_y + max_bar_h - bar_h
                color = PALETTE[index % len(PALETTE)]
                svg.append(
                    f'<rect x="{x}" y="{y:.1f}" width="{bar_w}" height="{bar_h:.1f}" '
                    f'rx="6" fill="{color}" opacity="{0.95 if count else 0.28}"/>'
                )
                if count:
                    svg.append(
                        f'<text x="{x+bar_w/2}" y="{y-7:.1f}" text-anchor="middle" '
                        f'fill="{TEXT}" font-family="Segoe UI,Arial,sans-serif" '
                        f'font-size="10">{count}</text>'
                    )
                svg.append(
                    f'<text x="{x+bar_w/2}" y="188" text-anchor="middle" fill="{MUTED}" '
                    f'font-family="Segoe UI,Arial,sans-serif" font-size="9">'
                    f'{esc(monday.strftime("%b %d"))}</text>'
                )
            svg.append(
                f'<text x="24" y="205" fill="{MUTED}" font-family="Segoe UI,Arial,sans-serif" '
                f'font-size="9">Public push events only; private contributions are not included.</text>'
            )
    except Exception as exc:
        print(f"Public activity data unavailable: {exc}", file=sys.stderr)
        svg.append(
            f'<text x="24" y="104" fill="{MUTED}" font-family="Segoe UI,Arial,sans-serif" '
            f'font-size="13">Recent public activity is temporarily unavailable.</text>'
        )
        svg.append(
            f'<text x="24" y="128" fill="{MUTED}" font-family="Segoe UI,Arial,sans-serif" '
            f'font-size="11">The chart will refresh on the next scheduled workflow run.</text>'
        )

    svg.append("</svg>")
    write_svg("public-activity.svg", "\n".join(svg))


def main() -> None:
    url = (
        f"https://api.github.com/users/{urllib.parse.quote(USERNAME)}/repos"
        "?type=owner&per_page=100&sort=updated"
    )
    try:
        repositories = get_json(url)
        if not isinstance(repositories, list):
            raise ValueError("Repository API did not return a list")
        repositories = [
            repo for repo in repositories if not repo.get("private", False)
        ]
        generate_stats(repositories)
        languages = fetch_languages(repositories)
        generate_languages(languages)
    except Exception as exc:
        print(f"GitHub repository API failed: {exc}", file=sys.stderr)
        generate_stats([])
        generate_languages({})

    generate_activity()
    print(
        "Generated github-stats.svg, top-languages.svg, and public-activity.svg"
    )


if __name__ == "__main__":
    main()
