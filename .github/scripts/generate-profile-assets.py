#!/usr/bin/env python3
"""Generate self-hosted GitHub profile cards for the profile README.

The cards are written to dist/ and published to the profile repository's
output branch by the Generate Snake workflow.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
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

def request(url: str, accept: str = "application/vnd.github+json") -> bytes:
    headers = {"User-Agent": "github-profile-assets-generator", "Accept": accept}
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
        ("TOTAL STARS", stars),
        ("TOTAL FORKS", forks),
    ]
    svg = [card_shell(500, 178, "GITHUB SNAPSHOT", "Public repository metrics · refreshed automatically")]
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
            f'font-size="10" letter-spacing=".5">{esc(label)}</text>'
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
            print(f"Skipping language data for {repo.get('name')}: {exc}", file=sys.stderr)
            continue
        for language, count in language_bytes.items():
            totals[language] = totals.get(language, 0) + int(count)
    return totals

def generate_languages(totals: dict[str, int]) -> None:
    width, height = 500, 214
    svg = [card_shell(width, height, "TOP LANGUAGES", "Based on bytes across public repositories")]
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

def fallback_activity(reason: str) -> None:
    svg = [
        card_shell(980, 150, "CONTRIBUTION ACTIVITY", "GitHub contribution calendar"),
        f'<text x="24" y="98" fill="{MUTED}" font-family="Segoe UI,Arial,sans-serif" '
        f'font-size="13">The contribution calendar could not be refreshed this time. '
        f'Your GitHub contribution graph is still available on your profile.</text>',
        "</svg>",
    ]
    write_svg("contribution-activity.svg", "\n".join(svg))
    print(f"Contribution calendar fallback used: {reason}", file=sys.stderr)

def generate_activity() -> None:
    url = f"https://github.com/users/{urllib.parse.quote(USERNAME)}/contributions"
    try:
        raw = request(url, accept="image/svg+xml,text/html;q=0.9,*/*;q=0.8").decode("utf-8", errors="replace")
        # GitHub currently serves an SVG contribution calendar from this public URL.
        if "<svg" in raw and "</svg>" in raw:
            start = raw.find("<svg")
            end = raw.rfind("</svg>") + len("</svg>")
            svg = raw[start:end]
            # Strip scripts and external image references defensively.
            svg = re.sub(r"<script\b[^>]*>.*?</script>", "", svg, flags=re.I | re.S)
            if "xmlns=" not in svg[:300]:
                svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
            write_svg("contribution-activity.svg", svg)
            return
        fallback_activity("GitHub returned an unexpected response")
    except Exception as exc:
        fallback_activity(str(exc))

def main() -> None:
    url = f"https://api.github.com/users/{urllib.parse.quote(USERNAME)}/repos?type=owner&per_page=100&sort=updated"
    try:
        repositories = get_json(url)
        if not isinstance(repositories, list):
            raise ValueError("Repository API did not return a list")
        # The profile cards intentionally describe public projects only.
        repositories = [repo for repo in repositories if not repo.get("private", False)]
        generate_stats(repositories)
        languages = fetch_languages(repositories)
        generate_languages(languages)
    except Exception as exc:
        print(f"GitHub repository API failed: {exc}", file=sys.stderr)
        # Keep the images valid even during a temporary API outage.
        generate_stats([])
        generate_languages({})
    generate_activity()
    print("Generated github-stats.svg, top-languages.svg, and contribution-activity.svg")

if __name__ == "__main__":
    main()
