#!/usr/bin/env python3
"""
Checks a running installation, for example after a deploy. It only reads and never creates accounts.

    python smoke_test.py https://example.com
"""
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8001").rstrip("/")
TEAMS = urllib.parse.urlencode({"team1": "AIK", "team2": "Malmö FF"})

# (description, path, expected status, what the answer must contain)
CHECKS = [
    ("API info", "/api/", 200, lambda data: data["version"]),
    ("Seasons", "/api/seasons", 200, lambda data: data["default_season"] in data["seasons"]),
    ("Marathon table", "/api/marathon-table", 200, lambda data: data["entries"]),
    ("Division filter", "/api/marathon-table?division=Allsvenskan", 200,
     lambda data: {team["division"] for team in data["entries"]} == {"Allsvenskan"}),
    ("Top scorers", "/api/top-scorers", 200, lambda data: data["players"]),
    ("Teams list", "/api/teams-list", 200, lambda data: data["teams"]),
    ("Stats", "/api/stats", 200, lambda data: data["total_teams"] > 0),
    ("Team", "/api/team?name=AIK", 200, lambda data: data["team"]["team_name"] == "AIK"),
    ("Compare teams", f"/api/compare-teams?{TEAMS}", 200, lambda data: data["team1"] and data["team2"]),
    ("Unknown team", "/api/compare-teams?team1=InvalidTeam&team2=AIK", 404, lambda data: data["detail"]),
    ("News", "/api/news", 200, lambda data: "items" in data),
    ("Blog", "/api/blog", 200, lambda data: "posts" in data),
    ("Ads", "/api/ads", 200, lambda data: "ads" in data),
    ("Login required", "/api/auth/me", 401, lambda data: data["detail"]),
    ("Automations need a key", "/api/cron/tick", 401, lambda data: data["detail"]),
    ("Admin panel", "/admin/unknown-page", 404, lambda page: "Till översikten" in page),
    ("Page of a team", "/api/teams/aik", 200, lambda data: data["team"]["team_name"] == "AIK" and data["history"]),
    ("Page of a series", "/api/series/allsvenskan", 200, lambda data: len(data["teams"]) == 16),
    ("Page of a county", "/api/counties/skane", 200, lambda data: data["teams"]),
    ("Page of a derby", "/api/derbies/aik-djurgardens-if", 200, lambda data: data.get("slug") or data.get("compare")),
    ("Derbies", "/api/derbies", 200, lambda data: data["derbies"]),
    ("Picture of a shared link", "/api/share.jpg", 200, lambda picture: picture.startswith(b"\xff\xd8")),
    ("Picture of a team", "/api/share/aik.jpg", 200, lambda picture: picture.startswith(b"\xff\xd8")),
    ("Shirt", "/api/shirts/large/2026/aik.webp", 200, lambda picture: picture[8:12] == b"WEBP"),
    ("Shirt of a player", "/api/shirts/row/2026/scorers/paulos-abraham-hammarby-if.webp", 200, lambda picture: picture[8:12] == b"WEBP"),
    ("Shirt of a season", "/api/shirts/large/2027/sasongen.webp", 200, lambda picture: picture[8:12] == b"WEBP"),
    ("Picture of a post", "/api/social/small/veckans-troja/aik.jpg", 200, lambda picture: picture.startswith(b"\xff\xd8")),
    ("Drawing of shirts in the browser", "/admin/static/shirt.js", 200, lambda script: "drawShirt" in script),
    ("Robots", "/robots.txt", 200, lambda text: "Sitemap: https://" in text or "localhost" in BASE_URL),
    ("Sitemap", "/sitemap.xml", 200, lambda text: "/lag/aik</loc>" in text),
    ("Has the team played", "/api/notifications/check-updates", 200,
     lambda data: data["updates"] == [] and data["seen"]["teams"][0]["team"] == "aik"),
]

# What is sent with a question. Nothing is saved.
BODIES = {"/api/notifications/check-updates": {"team_ids": ["aik"]}}

# The pages of the site, which the backend does not have when it runs on its own
PAGES = [
    ("Start page", "/", 200, lambda page: "Vilket nummer har ditt lag?" in page),
    ("Marathon table page", "/tabell", 200, lambda page: "FBK Karlstad" in page),
    ("Team page", "/lag/aik", 200, lambda page: "AIK" in page),
    ("Page of a team that is newer than the build", "/lag/a-new-team", 200, lambda page: "page-data" in page),
    ("Page of a series", "/serie/allsvenskan", 200, lambda page: "AIK" in page),
    ("Page of a county", "/lan/stockholm", 200, lambda page: "AIK" in page),
    ("Page with the derbies", "/derbyn", 200, lambda page: "AIK" in page),
    ("Page of a derby that is newer than the build", "/derby/a-new-derby", 200, lambda page: "page-data" in page),
    ("Page of a blog post", "/blogg/a-post", 200, lambda page: "page-data" in page),
    ("Page about personal data, with the company behind the site", "/personuppgifter", 200, lambda page: "559162-9828" in page),
    ("Address from before", "/maratontabell", 200, lambda page: "FBK Karlstad" in page),
    ("Shirt without a team", "/shirts/empty.webp", 200, lambda picture: picture[8:12] == b"WEBP"),
    ("Unknown page", "/unknown-page", 404, lambda page: "page-data" in page),
]


def get(path):
    body = json.dumps(BODIES[path]).encode() if path in BODIES else None
    request = urllib.request.Request(BASE_URL + path, body, {"User-Agent": "fotbollsliv-smoke-test",
                                                             "Content-Type": "application/json"})
    try:
        response = urllib.request.urlopen(request, timeout=20)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        body, content_type = response.read(), response.headers["Content-Type"]
        if "json" in content_type:
            return response.status, json.loads(body)
        return response.status, body if content_type.startswith("image/") else body.decode()


if BASE_URL != "http://localhost:8001":
    CHECKS += PAGES
failed = 0
for description, path, expected, is_correct in CHECKS:
    try:
        status, data = get(path)
        problem = None if status == expected and is_correct(data) else f"HTTP {status}: {str(data)[:150]}"
    except (OSError, ValueError, KeyError) as error:
        problem = repr(error)
    failed += bool(problem)
    print(f"❌ {description}: {problem}" if problem else f"✅ {description}")

print(f"\n{len(CHECKS) - failed} of {len(CHECKS)} OK on {BASE_URL}")
sys.exit(1 if failed else 0)
