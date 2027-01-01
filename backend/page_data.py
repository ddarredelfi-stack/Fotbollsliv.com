"""
Saves what the pages on the site need from the API in frontend/data/pages.json. Run it when the results in data/, the
colours of the teams or the answers of the API have changed:

    python page_data.py

The build of the site puts the answers in the HTML, so that search engines can read the pages and visitors do not have
to wait. The pages still ask the server for newer figures when they have opened. A test checks that the file is right.
"""
import json
import logging
import os
from pathlib import Path

os.environ["MONGO_URL"] = os.environ["MONGODB_URI"] = ""  # Only what is in the code, not what is in a database

from fastapi.testclient import TestClient  # noqa: E402

import content  # noqa: E402
import groups  # noqa: E402
import server  # noqa: E402

FILE = Path(__file__).parent.parent / "frontend" / "data" / "pages.json"

# As the pages write them, see useApi in frontend/lib/api.ts
ADDRESSES = [
    "/seasons", "/divisions", "/stats", "/marathon-table?per_page=10", "/marathon-table?per_page=50",
    "/top-scorers", "/top-scorers?limit=7", "/derbies",
]


def answers() -> dict:
    teams = sorted({team["team_id"] for season in content.current.seasons for team in content.get_entries("teams", season)})
    client = TestClient(server.app)
    pages = {}
    for address in [
        *ADDRESSES, *(f"/teams/{team_id}" for team_id in teams), *(f"/series/{slug}" for slug in groups.series_pages()),
        *(f"/counties/{slug}" for slug in groups.counties()),
        *(f"/derbies/{derby['slug']}" for derby in groups.derbies_in(content.default_season())),
    ]:
        answer = client.get(f"/api{address}")
        answer.raise_for_status()
        pages[address] = answer.json()
    # Changes every week, so the page has to wait for the server
    pages["/stats"].update(week=0, weekly_team=None)
    return pages


def as_text(pages: dict) -> str:
    """One line for each address, so that it is possible to see what has changed"""
    lines = [f"{json.dumps(address)}: {json.dumps(answer, ensure_ascii=False, separators=(',', ':'))}"
             for address, answer in pages.items()]
    return "{\n" + ",\n".join(lines) + "\n}\n"


if __name__ == "__main__":
    logging.getLogger("httpx").setLevel(logging.WARNING)
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(as_text(answers()), encoding="utf-8")
    print(f"{FILE.stat().st_size // 1000} kB i {FILE}")
