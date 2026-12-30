"""
The queue of posts for Instagram and X: what is planned, what somebody has to say yes to and what has been sent. The key of
a post says what it is about and when, so the same post is never made twice, and never sent twice either.

Until a post is sent, its text and picture come from the table as it is then. After that they are saved as they were.
"""
import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Collection, Dict, Iterable, Iterator, List, Optional

import buffer
import content
import social
from content import default_season, find_rivals, get_entries
from database import log_change, now_utc
from social import CHANNELS, TEMPLATES, Post, Template, all_teams, played_enough
from swedish import capital, in_words, listed, local, next_time, when

logger = logging.getLogger(__name__)

TWO_DAYS = timedelta(days=2)  # The question about a post comes this long before its time. Afterwards it is too old.
AN_HOUR = timedelta(hours=1)  # The longest wait for a post to be out. After that a person has to look.
SIX_HOURS = timedelta(hours=6)  # Between the checks of the accounts. See TooMany in buffer.py.
A_BREAK = timedelta(days=14)  # Without a match. Then nobody has climbed, and the top five is the same as before.
ACCOUNTS = {"instagram": "instagram", "story": "instagram", "x": "x"}  # The one that each channel needs
RIVALS_A_WEEK = 2
OFF = "Mallen är avstängd"
WRONG_KEY = "Buffer godkänner inte nyckeln. Gör en ny med alla fyra behörigheterna, och byt BUFFER_API_KEY i Vercel."
TOO_MANY = "Buffer tar inte emot fler frågor just nu. Sajten försöker igen varje timme."


@dataclass
class Item:
    """A post in the queue, and what it says now"""
    saved: dict
    post: Post
    is_true: bool = True  # The table can have changed since it was planned
    is_changed: bool = False  # Somebody has written a text, and the numbers in the table are not the same any more
    is_unsure: bool = False  # A new table waits for an answer, so the numbers can be old

    @property
    def key(self) -> str:
        return self.saved["_id"]

    @property
    def template(self) -> Template:
        return TEMPLATES[self.saved["template"]]

    @property
    def text(self) -> str:
        return self.saved["text"] or self.post.text

    @property
    def failed(self) -> Dict[str, str]:
        """The channels where it did not come out, and why"""
        return {channel: delivery["error"] for channel, delivery in self.saved.get("deliveries", {}).items()
                if delivery["status"] == "failed"}

    @property
    def waiting(self) -> List[str]:
        """The channels where Buffer has not got it yet"""
        return [channel for channel, delivery in self.saved.get("deliveries", {}).items() if delivery["status"] == "waiting"]

    @property
    def description(self) -> str:
        return social.describe(self.post.picture)

    @property
    def version(self) -> str:
        """Another one when something about it is new, so that a yes is about what somebody has seen"""
        return social.version_of([self.text, vars(self.post), self.saved["channels"], self.saved["send_at"].isoformat()])

    def picture(self, size: str) -> str:
        """The address, for somebody who is logged in to the panel"""
        return f"/admin/inlagg/{self.key}/{size}.jpg?v={social.version_of(self.post.picture)}"


def read(saved: dict, is_unsure: bool = False) -> Item:
    before = Post(**saved["content"])
    if saved["status"] != "planned":
        return Item(saved, before, is_unsure=is_unsure)
    post = social.make(TEMPLATES[saved["template"]], saved["value"], saved["before"])
    is_changed = bool(post and saved["text"]) and saved["text_for"] != post.text
    return Item(saved, post or before, bool(post), is_changed, is_unsure)


def value_of(item: Item) -> str:
    """The team, or whatever it is about. The ones that follow the table have none of their own until somebody says yes."""
    choice = social.find(item.template, item.saved["value"], item.saved["before"])
    return choice.value if choice else item.saved["value"]


# --- What needs a yes ---

def rule_of(template: Template) -> str:
    return content.current.settings.get("social", {}).get(template.key, template.rule)


def all_accounts_in(state: dict) -> dict:
    """The ones that somebody has chosen. Without a key there are none."""
    accounts = state.get("accounts", {}) if buffer.BUFFER_API_KEY else {}
    return {service: account for service, account in accounts.items() if account}


def accounts_in(state: dict) -> dict:
    """The ones that work"""
    accounts = {} if problem_with_buffer(state) else all_accounts_in(state)
    return {service: account for service, account in accounts.items() if not account["problem"]}


def open_channels(item: Item, state: dict) -> List[str]:
    """Where it can be sent right now"""
    return [channel for channel in item.saved["channels"] if ACCOUNTS[channel] in accounts_in(state)]


def needs_yes(item: Item, state: dict) -> bool:
    return item.is_changed or not item.saved["approved_by"] and (
        state["ask"] or item.is_unsure or rule_of(item.template) != "auto")


def is_waiting(item: Item, state: dict) -> bool:
    """Somebody gets the question now"""
    return (item.saved["status"] == "planned" and item.is_true and needs_yes(item, state) and is_on(state)
            and bool(open_channels(item, state)) and item.saved["send_at"] - now_utc() < TWO_DAYS)


def is_on(state: dict) -> bool:
    return state["on"] and not content.current.settings.get("paused")


def status_of(item: Item, state: dict) -> tuple[str, str, str]:
    """A text, the colour of it and an icon"""
    status = item.saved["status"]
    if status == "sent":
        return "Skickat", "ok", "check"
    if status == "skipped":
        return "Hoppas över" if item.saved["send_at"] > now_utc() else "Skickades inte", "", "close"
    if item.failed:
        return "Kom inte ut", "danger", "warning"
    if status == "sending" and (is_on(state) or not item.waiting):
        return "Skickas", "", "clock"
    if not item.is_true:
        return "Stämmer inte längre", "", "close"
    if not is_on(state):
        return "Stoppat", "danger", "pause"
    if is_waiting(item, state):
        return "Väntar på dig", "warn", "clock"
    return "Planerat", "", "calendar"


def names_of(channels: Collection[str]) -> str:
    """"Instagram och X" """
    return listed([name for channel, name in CHANNELS.items() if channel in channels])


def when_sent(moment: datetime) -> str:
    """"i dag kl. 18.00" """
    return "så snart som möjligt" if moment <= now_utc() else "{} kl. {}".format(*when(moment).rsplit(" ", 1))


# --- What a person decides ---

async def add(db, key: str, template: Template, value: str, send_at: datetime, before: Optional[List[int]] = None,
              **more) -> bool:
    """False if there is one with this key already, or if there is nothing to say"""
    post = social.make(template, value, before)
    if not post:
        return False
    fields = {"template": template.key, "value": value, "before": before, "send_at": send_at, "status": "planned",
              "channels": ["instagram", "x"], "text": None, "text_for": None, "by": None, "approved_by": None,
              "created_at": now_utc(), "content": vars(post), **more}
    return bool((await db["social_posts"].update_one({"_id": key}, {"$setOnInsert": fields}, upsert=True)).upserted_id)


async def change(db, item: Item, fields: dict) -> bool:
    """False if it is not waiting any more, or if somebody has changed it since it was read"""
    as_read = {field: item.saved[field] for field in ("value", "text", "send_at", "channels", "approved_by")}
    query = {"_id": item.key, "status": "planned", **as_read}
    return bool((await db["social_posts"].update_one(query, {"$set": fields})).matched_count)


async def approve(db, item: Item, by: str, **changes) -> bool:
    """What it says from now on. If its time has passed it is sent at once, however long ago that was."""
    send_at = max(changes.pop("send_at", item.saved["send_at"]), now_utc())
    return await change(db, item, {"approved_by": by, "value": value_of(item), "text_for": item.post.text,
                                   "content": vars(item.post), "send_at": send_at, **changes})


async def skip(db, item: Item, reason: str, **changes) -> bool:
    return await change(db, item, {"status": "skipped", "reason": reason, "content": vars(item.post), **changes})


async def say_no(db, item: Item, by: str) -> bool:
    return await skip(db, item, f"{by} sa nej", approved_by=None)


async def try_again(db, item: Item, channel: str, yes: bool, by: str) -> bool:
    """After a post did not come out"""
    if yes:
        changes = {"sent_at": now_utc(), "approved_by": by}
        return await save_delivery(db, item, channel, {"status": "waiting", "is_asked": True}, **changes)
    is_saved = await save_delivery(db, item, channel, {"status": "dropped"})
    await finish(db, item)
    return is_saved


async def drop_waiting(db, item: Item, reason: str) -> List[str]:
    """Send no more of it. It gives the channels that Buffer had not got it for yet."""
    dropped = [channel for channel in item.waiting if await save_delivery(db, item, channel, {"status": "dropped"})]
    if dropped:
        await finish(db, item, reason)
    return dropped


async def set_rule(db, template: Template, rule: str):
    """What is planned is skipped when somebody switches it off, and planned again if they regret it in time"""
    await db["settings"].update_one({"_id": "site"}, {"$set": {f"social.{template.key}": rule}}, upsert=True)
    from_here = {"template": template.key, "by": None}
    if rule == "off":
        for item in await find_items(db, {**from_here, "status": "planned"}):
            await skip(db, item, OFF)
        for item in await find_items(db, {**from_here, "status": "sending"}):
            await drop_waiting(db, item, OFF)
    else:
        in_time = {**from_here, "status": "skipped", "reason": OFF, "send_at": {"$gt": now_utc()}}
        await db["social_posts"].update_many(in_time, {"$set": {"status": "planned"}})


async def move_team(db, old_id: str, new_id: str):
    """Somebody has said that the two are the same team. What is planned about it is still planned."""
    for post in await db["social_posts"].find({"status": "planned"}, {"value": 1}).to_list():
        value = ".".join(new_id if each == old_id else each for each in post["value"].split("."))
        if value != post["value"]:
            await db["social_posts"].update_one({"_id": post["_id"]}, {"$set": {"value": value}})


async def find_items(db, query: dict, newest_first: bool = False, limit: int = 0) -> List[Item]:
    query = {"template": {"$in": [*TEMPLATES]}, **query}  # A template can have been removed from the code
    posts = db["social_posts"].find(query).sort("send_at", -1 if newest_first else 1).limit(limit)
    is_unsure = bool(await db["approvals"].find_one({"status": "waiting"}, {"_id": 1}))
    return [read(saved, is_unsure) for saved in await posts.to_list()]


# --- The accounts ---

def problem_with_buffer(state: dict) -> str:
    """Something that is wrong with the key, and not with one of the accounts"""
    return state.get("buffer_problem", "") if buffer.BUFFER_API_KEY else ""


def list_accounts(state: dict) -> List[dict]:
    """For the panel: each place, the account there and the ones to choose from. "is_chosen" is also when somebody has said
    that there should be none."""
    chosen, found = (state.get("accounts", {}), state.get("found", {})) if buffer.BUFFER_API_KEY else ({}, {})
    places = []
    for key in ("instagram", "x"):
        account, choices = chosen.get(key), found.get(key, [])
        if account and account["user"] not in [each["user"] for each in choices]:  # Buffer does not have it any more
            choices = [*choices, account]
        places.append({"key": key, "name": CHANNELS[key], "account": account, "choices": choices,
                       "is_chosen": key in chosen})
    return places


async def choose_accounts(db, chosen: Dict[str, str]) -> List[str]:
    """Where the posts are sent from now on: who it is on each place, or "inget" for nobody. It gives the names, so that a
    person can see that it is right."""
    names = []
    for place in list_accounts(await db["automations"].find_one({"_id": "inlagg"}) or {}):
        if chosen.get(place["key"]):
            account = next((each for each in place["choices"] if each["user"] == chosen[place["key"]]), None)
            await db["automations"].update_one(
                {"_id": "inlagg"}, {"$set": {f"accounts.{place['key']}": account}}, upsert=True)
            names += [f"{place['name']} ({account['name']})"] if account else []
    return names


async def check_accounts(db) -> str:
    """See how they are at Buffer. The same ones are used until a person chooses others, whatever happens to them. It gives
    what went wrong, if something did."""
    changes = {"accounts_checked_at": now_utc()}
    try:
        found = await buffer.find_accounts()
    except Exception as e:  # Whatever it is, the accounts that we know of can still work
        logger.warning(f"Buffer does not tell which accounts there are: {e!r}")
        problem = {buffer.WrongKey: WRONG_KEY, buffer.TooMany: TOO_MANY}.get(type(e))
        if problem:
            changes["buffer_problem"] = problem
        elif type(e) is buffer.TryLater:  # Buffer never got the question, so the next run can ask again
            return "Det går inte att nå Buffer just nu. Försök igen om en stund."
        problem = problem or "Buffer svarar inte som det ska. Försök igen om en stund."
    else:
        problem = ""
        changes |= {"buffer_problem": "", "found": found}
        for service, accounts in found.items():
            chosen = f"accounts.{service}"  # Somebody can choose another one at the same time, so it is not read first
            for account in accounts:
                await db["automations"].update_one(
                    {"_id": "inlagg", f"{chosen}.user": account["user"]}, {"$set": {chosen: account}})
            is_gone = {"$exists": True, "$nin": [account["user"] for account in accounts]}
            await db["automations"].update_one({"_id": "inlagg", f"{chosen}.user": is_gone}, {"$set": {
                f"{chosen}.problem": "Kontot finns inte längre hos Buffer. Lägg till det igen där, eller ändra här."}})
    await db["automations"].update_one({"_id": "inlagg"}, {"$set": changes}, upsert=True)
    return problem


# --- What the automation does ---

async def run(db, state: dict) -> List[str]:
    """Every ten minutes. It gives what has happened, for the list of runs."""
    state, now = await read_again(db, state), now_utc()
    measured = await find_events(db, state.get("measured"), now)
    await plan(db, measured, now)
    checked_at, wait = state.get("accounts_checked_at"), AN_HOUR if state.get("buffer_problem") else SIX_HOURS
    if buffer.BUFFER_API_KEY and (not checked_at or now - checked_at >= wait):
        await check_accounts(db)
        state = await read_again(db, state)
    if is_on(state):
        done = await start_sending(db, state, now)
        await send(db, state, now)
    else:  # Somebody has pressed "Kör nu"
        done = ["Automatiken är stoppad, så inget skickas."]
    new = await db["social_posts"].count_documents({"by": None, "created_at": {"$gte": now}})
    if new:
        what = "nytt inlägg är planerat" if new == 1 else "nya inlägg är planerade"
        done.append(f"{capital(in_words(new, 'ett'))} {what}.")
    return done


async def read_again(db, state: dict) -> dict:
    """Somebody can have pressed stop since the run started, or since the settings were read"""
    await content.refresh(db)
    return {**state, **(await db["automations"].find_one({"_id": "inlagg"}) or {})}


def measure() -> dict:
    """What the table looks like, to compare with the next time"""
    return {
        "season": default_season(), "leader": all_teams()[0]["team_id"],
        "scorers": [choice.value for choice in social.choose_scorers() if choice.about["rank"] == 1],
        "teams": {team["team_id"]: [team["rank"], team["matches_played"]] for team in get_entries("teams", default_season())},
    }


def compare(old: dict, new: dict) -> Iterator[tuple[str, str, Optional[List[int]]]]:
    """What has happened between the two: a template, what it is about and the places before. Only a team that has played
    can pass somebody, so there is nothing to say about new weights or a correction."""
    has_played = {team_id for team_id, (_, matches) in new["teams"].items()
                  if team_id in old["teams"] and matches > old["teams"][team_id][1]}
    teams = played_enough() if has_played else []
    enough = {team["team_id"] for team in teams} & has_played
    if new["leader"] != old["leader"] and new["leader"] in enough:
        yield "ny-etta", new["leader"], None
    for choice in social.choose_scorers():
        if choice.value in {*new["scorers"]} - {*old["scorers"]} and choice.about["team_id"] in enough:
            yield "skyttekungen", choice.value, []
    for first, second in find_rivals(teams):  # The ones that are highest in the table come first
        if first["team_id"] in enough and second["team_id"] in old["teams"]:
            before = [old["teams"][team["team_id"]][0] for team in (first, second)]
            if None not in before and before[0] > before[1]:
                yield "rival", f"{first['team_id']}.{second['team_id']}", before


async def find_events(db, old: Optional[dict], now: datetime) -> dict:
    """Has something happened in the table since the last time?"""
    new = {**measure(), "played_at": None}
    if old and old["season"] == new["season"]:
        is_new_match = any(matches > old["teams"].get(team_id, [0, matches])[1]
                           for team_id, (_, matches) in new["teams"].items())
        new["played_at"] = now if is_new_match else old["played_at"]
        await plan_events(db, compare(old, new), now)
    if new != old:
        await db["automations"].update_one({"_id": "inlagg"}, {"$set": {"measured": new}}, upsert=True)
    return new


async def plan_events(db, events: Iterable[tuple[str, str, Optional[List[int]]]], now: datetime):
    """One a day from each template, and one a month about the same teams"""
    a_week_ago = {"template": "rival", "by": None, "created_at": {"$gt": now - timedelta(days=7)}}
    done = {"rival"} if await db["social_posts"].count_documents(a_week_ago) >= RIVALS_A_WEEK else set()
    for name, value, before in events:
        template, about = TEMPLATES[name], ".".join(sorted(value.split(".")))
        if name not in done and rule_of(template) != "off" and await add(
            db, f"{name}.{local(now):%Y-%m}.{about}", template, value, next_time({"at": template.at}, now), before
        ):
            done.add(name)


async def plan(db, measured: dict, now: datetime):
    """The next post from every template that is sent once a week"""
    is_playing = measured["played_at"] and now - measured["played_at"] < A_BREAK
    for template in TEMPLATES.values():
        if template.weekday is None or rule_of(template) == "off" or template.in_season and not is_playing:
            continue
        send_at = next_time({"at": template.at, "weekday": template.weekday}, now)
        week = f"{local(send_at):%G-%V}"
        key, value = f"{template.key}.{week}", ""
        if await db["social_posts"].find_one({"_id": key}, {"_id": 1}):
            continue
        if template.in_turn:
            value = await whose_turn(db, template, week)
        if value is not None:
            await add(db, key, template, value, send_at)


async def whose_turn(db, template: Template, week: str) -> Optional[str]:
    """The team or the county that has waited the longest"""
    used = {"template": template.key, "status": {"$ne": "skipped"}}
    posts = await db["social_posts"].find(used, {"value": 1}).sort("send_at", 1).to_list()
    return social.pick(template, [post["value"] for post in posts], week)


async def start_sending(db, state: dict, now: datetime) -> List[str]:
    """Decide what happens with every post whose time has come. It waits until one of its accounts works, for two days."""
    done = []
    for item in await find_items(db, {"status": "planned", "send_at": {"$lte": now}}):
        name, channels = item.post.name, open_channels(item, state)
        reason = await why_not(db, item, state, now)
        if reason:
            if await skip(db, item, reason):
                done.append(f"{name} skickades inte. {reason}.")
        elif channels and not needs_yes(item, state):
            deliveries = {channel: {"status": "waiting" if channel in channels else "dropped"}
                          for channel in item.saved["channels"] if ACCOUNTS[channel] in all_accounts_in(state)}
            if await change(db, item, {"status": "sending", "sent_at": now, "deliveries": deliveries,
                                       "content": {**vars(item.post), "text": item.text}}):
                done.append(f"{name} skickas till {names_of(channels)}.")
    return done


async def why_not(db, item: Item, state: dict, now: datetime) -> str:
    """The reason if it is not going to be sent at all"""
    if not item.is_true:
        return "Stämmer inte längre"
    if rule_of(item.template) == "off" and not item.saved["by"]:
        return OFF
    if not buffer.BUFFER_API_KEY:
        return "Instagram och X var inte kopplade"
    if now - item.saved["send_at"] > TWO_DAYS:
        if not open_channels(item, state):
            return "Kontot fungerade inte" if all_accounts_in(state) else "Instagram och X var inte kopplade"
        return "Ingen sa ja i tid" if needs_yes(item, state) else "Tiden hade gått ut"
    before = await db["social_posts"].find_one(
        {"template": item.template.key, "status": {"$in": ["sending", "sent"]}}, sort=[("sent_at", -1)])
    if before and before["content"]["picture"] == item.post.picture and not item.saved["approved_by"]:
        return "Samma bild som förra gången"
    return ""


async def send(db, state: dict, now: datetime):
    """The posts on their way out: send the ones that have not been sent, and look for the ones that have"""
    for item in await find_items(db, {"status": "sending"}):
        for channel, delivery in item.saved["deliveries"].items():
            changed = None
            try:
                if delivery["status"] == "waiting":
                    state = await read_again(db, state)
                    changed = give_up(item, channel, state, now) or await deliver(db, item, channel, state)
                elif delivery["status"] == "checking":
                    changed = await look_for(item, channel, delivery, now)
            except Exception as e:  # Whatever it is, the other ones must still be sent
                logger.exception(f"{item.key} cannot be sent to {channel}")
                if channel in item.waiting:
                    changed = failed(f"Något gick fel på sajten. Kopiera den här texten till Claude: {e!r}"[:300])
            if changed:
                await save_delivery(db, item, channel, changed)
        await finish(db, item)


async def save_delivery(db, item: Item, channel: str, delivery: dict, **more) -> bool:
    """How it goes for a post on one of the channels. False if that is not the same as when it was read: a person can have
    changed something, or another run was faster."""
    place = f"deliveries.{channel}"
    as_read = {"_id": item.key, place: item.saved["deliveries"][channel]}
    if not (await db["social_posts"].update_one(as_read, {"$set": {place: delivery, **more}})).matched_count:
        return False
    item.saved["deliveries"][channel] = delivery
    return True


async def finish(db, item: Item, reason: str = "Det kom aldrig ut"):
    """There is no more to do when it is out, or never will be, on every channel"""
    results = {delivery["status"] for delivery in item.saved["deliveries"].values()}
    if not results <= {"sent", "dropped"}:
        return
    is_sent = "sent" in results
    changes = {"status": "sent"} if is_sent else {"status": "skipped", "reason": reason}
    done = await db["social_posts"].update_one({"_id": item.key, "status": "sending"}, {"$set": changes})
    if is_sent and done.matched_count:
        await log_change(db, "Automatiken", f"Skickade inlägget {item.post.name}")


def failed(error: str) -> dict:
    """A person has to say if it is going to be sent again"""
    return {"status": "failed", "error": error, "at": now_utc()}


def give_up(item: Item, channel: str, state: dict, now: datetime) -> Optional[dict]:
    """It was not sent at once. Now it can be too late, or somebody can have changed something. After a yes it is tried at
    least once more, also if the automation has been stopped for a while."""
    is_asked = item.saved["deliveries"][channel].get("is_asked")
    if ACCOUNTS[channel] not in all_accounts_in(state):  # Somebody has said that nothing should be sent there
        return {"status": "dropped"}
    if needs_yes(item, state):
        return failed("Det kom inte iväg direkt, och nu behövs ditt ja.")
    if now - item.saved["sent_at"] > (TWO_DAYS if is_asked else AN_HOUR):
        return failed("Det gick inte att skicka det i tid.")
    return None


def account_for(item: Item, channel: str, state: dict) -> Optional[dict]:
    """Where to send it, or None if it has to wait"""
    return accounts_in(state).get(ACCOUNTS[channel]) if is_on(state) and not needs_yes(item, state) else None


async def deliver(db, item: Item, channel: str, state: dict) -> Optional[dict]:
    """It is marked as sent before Buffer gets it. If the answer is lost, the next run looks for it instead of sending it
    again."""
    from social_pictures import as_jpeg  # Needs numpy, see shirts.py

    account = account_for(item, channel, state)
    if not account:
        return None
    picture = await asyncio.to_thread(as_jpeg, item.post.picture, channel)
    try:
        picture_id = await buffer.upload(account, picture)
        if account_for(item, channel, await read_again(db, state)) != account:
            return None  # Somebody has changed something meanwhile, so the next run decides what to do
        mark = {"status": "checking", "at": now_utc(), "account": account}
        if not await save_delivery(db, item, channel, mark):
            return None
        return {**mark, "id": await buffer.send(account, channel, item.text, picture_id, item.description)}
    except buffer.WrongKey as e:  # It can be good enough to see the accounts, and not to send anything
        logger.warning(f"Buffer does not let us send: {e}")
        return failed(WRONG_KEY)
    except buffer.Refused as e:
        return failed(str(e))
    except buffer.TryLater as e:
        logger.warning(f"Buffer cannot take it now: {e}")
        return {"status": "waiting"}
    except buffer.NoAnswer as e:
        logger.warning(f"Buffer does not tell if it was sent: {e}")
        return None


async def look_for(item: Item, channel: str, delivery: dict, now: datetime) -> Optional[dict]:
    """In the account that it was sent to, also if somebody has chosen another one since then"""
    since, found = delivery["at"] - timedelta(minutes=1), None
    try:
        found = await buffer.find_post(delivery["account"], channel, since, delivery.get("id"), item.text)
    except Exception as e:  # Whatever it is, the post can be out
        logger.warning(f"Buffer does not tell how it went: {e!r}")
    if found and found["status"] == "sent":
        return {"status": "sent", "at": delivery["at"], "id": found["id"], "link": found["externalLink"]}
    if found and found["status"] == "error":
        return failed((found["error"] or {}).get("message") or "Buffer säger inte varför.")
    if now - delivery["at"] > AN_HOUR:
        name = CHANNELS[ACCOUNTS[channel]]
        return failed(f"Det går inte att se om det kom ut. Titta på {name} innan du skickar igen.")
    return None
