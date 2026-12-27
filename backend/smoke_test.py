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
    ("Admin panel", "/admin/unknown-page", 404, lambda page: "Adminpanel" in page),
]


def get(path):
    request = urllib.request.Request(BASE_URL + path, headers={"User-Agent": "fotbollsliv-smoke-test"})
    try:
        response = urllib.request.urlopen(request, timeout=20)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        body = response.read().decode()
        return response.status, json.loads(body) if "json" in response.headers["Content-Type"] else body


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
