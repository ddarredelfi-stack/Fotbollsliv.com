"""Notifications to phones when a followed team has played"""
import logging
from datetime import datetime, timezone
from typing import Collection, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import content
from content import get_entries
from database import get_db

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
EXPO_TOKEN = r"^Expo(nent)?PushToken\[[^\[\]\s]{1,100}\]$"
MAX_PHONES = 5000  # So that nobody can fill the database. The automation has time for about this many.
MAX_TEAMS = 1000  # In one request

router = APIRouter(prefix="/api", dependencies=[Depends(content.fresh_content)])


# --- Push Notification Models ---
class TeamsRequest(BaseModel):
    team_ids: List[str] = Field([], max_length=MAX_TEAMS)

class PushTokenRequest(TeamsRequest):
    push_token: str = Field(pattern=EXPO_TOKEN)

class NotificationPrefsRequest(PushTokenRequest):
    enabled: bool = True

class SeenTeam(BaseModel):
    team: str
    matches_played: int = Field(ge=0)
    rank: Optional[int] = None  # It gets one when it has played

class Seen(BaseModel):
    season: int
    teams: List[SeenTeam] = Field(max_length=MAX_TEAMS)

class UpdatesRequest(TeamsRequest):
    seen: Optional[Seen] = None  # What this device got the last time


# --- Push Notification Endpoints ---
@router.post("/notifications/register")
async def register_push_token(body: PushTokenRequest, db=Depends(get_db)):
    await save_push_token(db, body.push_token, body.team_ids, True)
    return {"status": "ok", "message": "Push-token registrerad"}


@router.post("/notifications/update-teams")
async def update_notification_teams(body: NotificationPrefsRequest, db=Depends(get_db)):
    await save_push_token(db, body.push_token, body.team_ids, body.enabled)
    return {"status": "ok"}


async def save_push_token(db, push_token: str, team_ids: List[str], enabled: bool):
    """Only phones that want to know about a team that we have are saved. The others are forgotten."""
    phones, team_ids = db["push_tokens"], followed_now(team_ids)
    teams = {team["team_id"] for season in content.current.seasons for team in get_entries("teams", season)
             if is_followed(team, team_ids)}
    if not enabled or not teams:
        await phones.delete_one({"_id": push_token})
        return

    # The token is the _id, so one device can never be registered twice
    change = {"$set": {"team_ids": sorted(teams), "updated_at": datetime.now(timezone.utc).isoformat()}}
    if (await phones.update_one({"_id": push_token}, change)).matched_count:
        return
    if await phones.estimated_document_count() >= MAX_PHONES:
        raise HTTPException(403, "Just nu kan inte fler telefoner få notiser. Försök igen om några dagar.")
    await phones.update_one({"_id": push_token}, change, upsert=True)


# A snapshot is how the table looked the last time somebody asked. The push job has one in the database. A phone or a
# browser remembers its own and sends it with the next question, so nothing is saved here however many they are.

def team_key(team: dict) -> str:
    return team.get("team_id") or team.get("team_name", "")


def make_snapshot(teams: List[dict]) -> List[dict]:
    return [
        {"team": team_key(t), "matches_played": t.get("matches_played", 0), "rank": t.get("rank")}
        for t in teams
    ]


async def load_snapshot(db, season: int) -> List[dict]:
    snapshot = await db["team_snapshots"].find_one({"_id": f"{season}:push"})
    return snapshot["teams"] if snapshot else []


async def save_snapshot(db, season: int, teams: List[dict]):
    await db["team_snapshots"].update_one(
        {"_id": f"{season}:push"},
        {"$set": {"teams": make_snapshot(teams), "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )


def teams_that_played(teams: List[dict], snapshot: List[dict]) -> List[tuple]:
    """(team, old values) for each team with more matches now than in the snapshot."""
    before = {content.id_now(t["team"]): t for t in snapshot}
    pairs = [(t, before.get(team_key(t))) for t in teams]
    return [(t, old) for t, old in pairs if old and t.get("matches_played", 0) > old["matches_played"]]


def followed_now(team_ids: List[str]) -> set[str]:
    """What the teams are called today, if they had another name when somebody began to follow them"""
    return {content.current.register.followed_as(team_id) for team_id in team_ids}


def is_followed(team: dict, team_ids: Collection[str]) -> bool:
    return team.get("team_id") in team_ids or team.get("team_name") in team_ids


def describe(team: dict, old: dict) -> str:
    """Such as: AIK har spelat en match och klättrat 3 platser, till plats 11. Laget har 129,0 viktade poäng."""
    matches = team["matches_played"] - old["matches_played"]
    steps = old["rank"] and old["rank"] - team["rank"]
    if steps is None:
        move = f"fått nummer {team['rank']}"
    elif steps:
        places = "en plats" if abs(steps) == 1 else f"{abs(steps)} platser"
        move = f"{'klättrat' if steps > 0 else 'tappat'} {places}, till plats {team['rank']}"
    else:
        move = f"ligger kvar på plats {team['rank']}"
    points = f"{team['weighted_points']:.1f}".replace(".", ",")
    return (
        f"{team['team_name']} har spelat {'en match' if matches == 1 else f'{matches} matcher'} och {move}. "
        f"Laget har {points} viktade poäng."
    )


@router.post("/notifications/check-updates")
async def check_team_updates(body: UpdatesRequest):
    """Check if followed teams have new stats (= played a match) since this device last asked."""
    if not body.team_ids:
        return {"updates": [], "message": "Inga lag att bevaka"}

    season, team_ids = max(content.shown_seasons()), followed_now(body.team_ids)
    entries = get_entries("teams", season)
    followed = [e for e in entries if is_followed(e, team_ids)]
    seen = [team.model_dump() for team in body.seen.teams] if body.seen and body.seen.season == season else []
    updates = []

    for team, old in teams_that_played(followed, seen):
        updates.append({
            "team_name": team["team_name"],
            "title": f"{team['team_name']} har spelat!",
            "body": describe(team, old),
            "rank": team["rank"],
            "matches_played": team["matches_played"],
            "points": team["weighted_points"],
        })

    return {"updates": updates, "seen": {"season": season, "teams": make_snapshot(followed)}}


class PushError(Exception):
    pass


async def send_push_notifications(db) -> dict:
    """Notify all registered devices whose teams have played since the last time"""
    season = max(content.shown_seasons())
    entries = get_entries("teams", season)
    played = teams_that_played(entries, await load_snapshot(db, season))
    registrations = await db["push_tokens"].find({}).to_list()
    messages = [
        {
            "to": reg["_id"],
            "title": f"{team['team_name']} har spelat!",
            "body": describe(team, old),
            "data": {"team_name": team["team_name"]},
            "sound": "default",
        }
        for reg, team_ids in ((reg, followed_now(reg["team_ids"])) for reg in registrations)
        for team, old in played
        if is_followed(team, team_ids)
    ]

    # Send via Expo Push API, which answers with one ticket per message
    tickets = []
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            for i in range(0, len(messages), 100):
                batch = messages[i:i+100]
                try:
                    resp = await client.post(EXPO_PUSH_URL, json=batch)
                    resp.raise_for_status()
                    tickets += zip(batch, resp.json()["data"])
                except (httpx.HTTPError, ValueError, KeyError) as e:
                    logger.error(f"Push send error: {e!r}")
    finally:  # Also if it is stopped because it takes too long, so that nobody gets the same notification again
        if tickets or not messages:
            await save_snapshot(db, season, entries)
    if messages and not tickets:
        raise PushError("Expo tog inte emot notiserna")  # No snapshot saved: the next run tries again

    failed = [(m, t) for m, t in tickets if t.get("status") != "ok"]
    for _, ticket in failed:
        logger.warning(f"Push rejected: {ticket.get('message')}")
    uninstalled = [m["to"] for m, t in failed if (t.get("details") or {}).get("error") == "DeviceNotRegistered"]
    if uninstalled:
        await db["push_tokens"].delete_many({"_id": {"$in": uninstalled}})

    return {"teams": len(played), "sent": len(tickets) - len(failed), "devices": len({m["to"] for m, _ in tickets})}
