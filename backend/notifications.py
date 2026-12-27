"""Notifications to phones when a followed team has played"""
import logging
from datetime import datetime, timezone
from typing import List

import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel

import content
from content import get_entries
from database import get_db

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"

router = APIRouter(prefix="/api")


# --- Push Notification Models ---
class PushTokenRequest(BaseModel):
    push_token: str
    team_ids: List[str] = []

class NotificationPrefsRequest(BaseModel):
    push_token: str
    team_ids: List[str] = []
    enabled: bool = True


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
    # The token is the _id, so one device can never be registered twice
    await db["push_tokens"].update_one(
        {"_id": push_token},
        {"$set": {
            "team_ids": team_ids,
            "enabled": enabled,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }},
        upsert=True,
    )


# A snapshot is how the table looked the last time somebody asked. Every device has its own ("device:..."),
# and the push job has one ("push"), so that one user's check does not use up everybody else's news.

def team_key(team: dict) -> str:
    return team.get("team_id") or team.get("team_name", "")


async def load_snapshot(db, owner: str, season: int) -> dict:
    snapshot = await db["team_snapshots"].find_one({"_id": f"{season}:{owner}"})
    return {t["team"]: t for t in snapshot["teams"]} if snapshot else {}


async def save_snapshot(db, owner: str, season: int, teams: List[dict]):
    await db["team_snapshots"].update_one(
        {"_id": f"{season}:{owner}"},
        {"$set": {
            "teams": [
                {"team": team_key(t), "matches_played": t.get("matches_played", 0), "rank": t.get("rank", 0)}
                for t in teams
            ],
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }},
        upsert=True,
    )


def teams_that_played(teams: List[dict], snapshot: dict) -> List[tuple]:
    """(team, old values) for each team with more matches now than in the snapshot."""
    pairs = [(t, snapshot.get(team_key(t))) for t in teams]
    return [(t, old) for t, old in pairs if old and t.get("matches_played", 0) > old["matches_played"]]


def is_followed(team: dict, team_ids: List[str]) -> bool:
    return team.get("team_id") in team_ids or team.get("team_name") in team_ids


@router.post("/notifications/check-updates")
async def check_team_updates(body: PushTokenRequest, db=Depends(get_db)):
    """Check if followed teams have new stats (= played a match) since this device last asked."""
    if not body.team_ids:
        return {"updates": [], "message": "Inga lag att bevaka"}

    season = max(content.current.seasons)
    entries = get_entries("teams", season)
    followed = [e for e in entries if is_followed(e, body.team_ids)]
    device = f"device:{body.push_token}"
    updates = []

    for team, old in teams_that_played(followed, await load_snapshot(db, device, season)):
        name = team.get("team_name")
        current_matches = team.get("matches_played", 0)
        current_points = team.get("weighted_points", 0)
        current_rank = team.get("rank", 0)
        new_matches = current_matches - old["matches_played"]
        rank_change = old["rank"] - current_rank
        rank_text = ""
        if rank_change > 0:
            rank_text = f" och klättrat {rank_change} placeringar till #{current_rank}"
        elif rank_change < 0:
            rank_text = f" och fallit {abs(rank_change)} placeringar till #{current_rank}"

        updates.append({
            "team_name": name,
            "title": f"{name} har spelat!",
            "body": f"{name} har spelat {new_matches} ny(a) match(er){rank_text}. Poäng: {current_points} VP.",
            "rank": current_rank,
            "matches_played": current_matches,
            "points": current_points,
        })

    await save_snapshot(db, device, season, followed)
    return {"updates": updates}


class PushError(Exception):
    pass


async def send_push_notifications(db) -> dict:
    """Notify all registered devices whose teams have played since the last time"""
    season = max(content.current.seasons)
    entries = get_entries("teams", season)
    played = [team for team, _ in teams_that_played(entries, await load_snapshot(db, "push", season))]
    registrations = await db["push_tokens"].find({"enabled": True, "team_ids": {"$ne": []}}).to_list()
    messages = [
        {
            "to": reg["_id"],
            "title": f"{team.get('team_name')} har spelat!",
            "body": f"Ny match! Poäng: {team.get('weighted_points', 0)} VP, Rank: #{team.get('rank', 0)}",
            "data": {"team_name": team.get("team_name")},
            "sound": "default",
        }
        for reg in registrations
        for team in played
        if is_followed(team, reg["team_ids"])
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
            await save_snapshot(db, "push", season, entries)
    if messages and not tickets:
        raise PushError("Expo tog inte emot notiserna")  # No snapshot saved: the next run tries again

    failed = [(m, t) for m, t in tickets if t.get("status") != "ok"]
    for _, ticket in failed:
        logger.warning(f"Push rejected: {ticket.get('message')}")
    uninstalled = [m["to"] for m, t in failed if (t.get("details") or {}).get("error") == "DeviceNotRegistered"]
    if uninstalled:
        await db["push_tokens"].delete_many({"_id": {"$in": uninstalled}})

    return {"teams": len(played), "sent": len(tickets) - len(failed), "devices": len({m["to"] for m, _ in tickets})}
