"""The posts for Instagram and X in the admin panel: what is planned, what has been sent and what each template may do"""
import re
import secrets
from typing import List, Optional

from fastapi import APIRouter, Depends, Form
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, RedirectResponse

import automation
import social
import social_queue
from admin import Panel, PanelError, for_input, from_input, get_panel, only_from_the_panel
from automation import JOBS, get_state
from database import now_utc
from questions import about_failed_post
from social import CHANNELS, LONGEST, RULES, SIZES, TEMPLATES, Post, Template
from social_queue import ACCOUNTS, Item, names_of
from swedish import local, next_time, number, when

JOB = JOBS["inlagg"]
ABOUT = {"instagram": "Bild i flödet", "story": "Försvinner efter ett dygn", "x": "Bild och text"}
FROM_THE_START = ["instagram", "x"]
FIRST = TEMPLATES["veckans-troja"]  # For a new post. It always has a team to be about.
MOST = 60  # In the list of what has been sent
FOR_EVER = {"Cache-Control": "private, max-age=31536000, immutable"}  # A new picture has another address

router = APIRouter(prefix="/admin/inlagg", include_in_schema=False, dependencies=[Depends(only_from_the_panel)])


@router.get("")
async def posts_page(visa: str = "", panel: Panel = Depends(get_panel)):
    chosen, state = visa if visa in ("skickade", "mallar") else "", await get_state(panel.db, JOB)
    items, templates = [], []
    if chosen == "mallar":
        for template in TEMPLATES.values():
            choice = social.find(template, "")
            picture = choice and template.make(choice.about, None).picture
            templates.append({"about": template, "rule": social_queue.rule_of(template),
                              "picture": picture and social.address(template, choice.value, picture, "small")})
    elif chosen == "skickade":
        items = await social_queue.find_items(panel.db, {"$or": [  # Also what somebody said yes to, and that was not sent
            {"status": "sent"}, {"status": "skipped", "approved_by": {"$ne": None}, "send_at": {"$lte": now_utc()}},
        ]}, newest_first=True, limit=MOST)
    else:
        items = await social_queue.find_items(panel.db, {"$or": [
            {"status": {"$in": ["planned", "sending"]}}, {"status": "skipped", "send_at": {"$gt": now_utc()}}]})
    return await panel.page(
        "social_posts.html", "Inlägg", chosen=chosen, templates=templates, rules=RULES.items(), asks=state["ask"],
        is_connected=bool(social_queue.all_accounts_in(state)), is_working=bool(social_queue.accounts_in(state)),
        items=[(item, social_queue.status_of(item, state)) for item in items],
    )


@router.post("/mallar/{key}")
async def choose_rule(key: str, rule: str = Form(), panel: Panel = Depends(get_panel)):
    if key not in TEMPLATES or rule not in RULES:
        raise PanelError(404, "Sidan finns inte", "Kontrollera adressen, eller gå till översikten.")
    await social_queue.set_rule(panel.db, TEMPLATES[key], rule)
    await panel.log(f"Mallen {TEMPLATES[key].name}: {RULES[rule].lower()}")
    return panel.go("/admin/inlagg?visa=mallar", "Sparat.")


# --- One post ---

def what_happens(item: Item, state: dict, by: str) -> str:
    """The line under its name"""
    saved, status, at = item.saved, item.saved["status"], when(item.saved["send_at"])
    if status == "sent":
        return f"Skickat {when(saved['sent_at'])}."
    if status == "skipped":
        return f"Skickas inte. {saved['reason']}."
    if item.failed:
        return ""  # There are questions about it on the page
    if status == "sending" and item.waiting and not social_queue.is_on(state):
        return f"Automatiken är stoppad. När den är på igen skickas inlägget till {names_of(item.waiting)}."
    if status == "sending":
        return "På väg ut. Det brukar ta några minuter."
    if not item.is_true:
        return "Det här stämmer inte längre i tabellen, så inlägget skickas inte."
    if not social_queue.is_on(state):
        return f"Planerat till {at}, men automatiken är stoppad."
    if not social_queue.open_channels(item, state):
        is_known = any(ACCOUNTS[channel] in social_queue.all_accounts_in(state) for channel in saved["channels"])
        return (f"Planerat till {at}. Inget skickas förrän "
                f"{'kontot fungerar igen' if is_known else 'Instagram eller X är kopplat'}.")
    if social_queue.needs_yes(item, state):
        return (f"Skulle ha skickats {at}. Säger du ja skickas det direkt." if saved["send_at"] <= now_utc()
                else f"Skickas {at} om du säger ja.") + (
            " Tabellen har ändrats sedan texten skrevs, så läs den en gång till." if item.is_changed
            else " En ny tabell väntar på ditt svar, så siffrorna kan vara gamla." if item.is_unsure else "")
    added = {None: "", by: " Du lade till det själv."}.get(saved["by"], f" {saved['by']} lade till det.")
    return f"Skickas {at}.{added}"


def about_deliveries(item: Item) -> List[dict]:
    """Where it has been sent, and how it went"""
    texts = {"sent": ("Skickat", "ok", "check"), "failed": ("Kom inte ut", "danger", "warning"),
             "dropped": ("Skickades inte", "", "close"), "waiting": ("Väntar", "", "clock")}
    return [{"name": CHANNELS[channel], "status": texts.get(delivery["status"], ("Skickas", "", "clock")),
             "link": delivery.get("link")} for channel, delivery in item.saved.get("deliveries", {}).items()]


async def show(panel: Panel, item: Optional[Item], template: Template, value: str, size: str, *, problem: str = "",
               text: Optional[str] = None, channels: Optional[List[str]] = None, at: str = "") -> HTMLResponse:
    """The page of a post, or of a new one. "text" and the rest are what somebody has written on it already."""
    state, choices = await get_state(panel.db, JOB), {choice.value: choice.name for choice in template.choices()}
    known, accounts = social_queue.all_accounts_in(state), social_queue.accounts_in(state)
    now_about = item and social_queue.value_of(item)
    if item and now_about not in choices:
        choices = {now_about: item.post.name, **choices}
    if value not in choices:
        week, is_turn = f"{local(now_utc()):%G-%V}", template.in_turn and not item
        turn = await social_queue.whose_turn(panel.db, template, week) if is_turn else ""
        value = now_about or turn or next(iter(choices))
    is_same = item and value == now_about
    post = item.post if is_same else social.make(template, value)
    if channels is None:
        channels = item.saved["channels"] if item else FROM_THE_START

    def picture(size: str) -> str:
        return item.picture(size) if is_same else social.address(template, value, post.picture, size)

    def about_channel(key: str) -> str:
        return ("Inte kopplat" if ACCOUNTS[key] not in known else "Fungerar inte just nu" if ACCOUNTS[key] not in accounts
                else ABOUT[key])

    return await panel.page(
        "social_post.html", "Inlägg", item.post.name if item else "Nytt inlägg", 400 if problem else 200,
        back=("Inlägg", "/admin/inlagg"), item=item, kind=template, value=value, choices=choices, problem=problem,
        lead=what_happens(item, state, panel.user["name"]) if item else "", new_key=secrets.token_hex(8),
        templates=[] if item else [(key, each.name) for key, each in TEMPLATES.items() if each.choices()],
        formats=[{"key": key, "name": name, "picture": picture(key), "size": SIZES[key]} for key, name in CHANNELS.items()],
        size=size, description=social.describe(post.picture), about=what_is_shown(template, value, post),
        text=text if text is not None else item.text if is_same else post.text,
        channels=[{"key": key, "name": name, "is_on": key in channels, "is_connected": ACCOUNTS[key] in known,
                   "about": about_channel(key)} for key, name in CHANNELS.items()],
        at=at or for_input(item.saved["send_at"] if item else next_time({"at": template.at}, now_utc())),
        is_open=not item or item.saved["status"] == "planned",
        needs_yes=item and social_queue.open_channels(item, state) and social_queue.needs_yes(item, state),
        can_send=bool(accounts) and social_queue.is_on(state), deliveries=about_deliveries(item) if item else [],
        questions=[about_failed_post(item, channel) for channel in item.failed] if item else [],
        rest=names_of(item.waiting) if item else "",
    )


async def find_item(panel: Panel, key: str) -> Item:
    items = await social_queue.find_items(panel.db, {"_id": key})
    if not items:
        raise PanelError(404, "Inlägget finns inte", "Inlägg som aldrig skickades tas bort efter två månader.")
    return items[0]


def which_format(text: str) -> str:
    return text if text in CHANNELS else "instagram"


def which_template(key: str) -> Template:
    """Some of them have nothing to be about before the season has started"""
    return TEMPLATES[key] if key in TEMPLATES and TEMPLATES[key].choices() else FIRST


@router.get("/nytt")
async def new_post(mall: str = "", vem: str = "", dag: str = "", format: str = "", panel: Panel = Depends(get_panel)):
    template = which_template(mall)
    at = f"{dag}T{template.at}" if re.fullmatch(r"\d{4}-\d\d-\d\d", dag) else ""
    return await show(panel, None, template, vem, which_format(format), at=at)


@router.get("/{key}")
async def post_page(key: str, vem: str = "", format: str = "", panel: Panel = Depends(get_panel)):
    item = await find_item(panel, key)
    return await show(panel, item, item.template, vem, which_format(format))


@router.get("/{key}/{size}.jpg")
async def post_picture(key: str, size: str, panel: Panel = Depends(get_panel)):
    item = await find_item(panel, key)
    return await run_in_threadpool(social.draw, item.post.picture, size, FOR_EVER)


def what_is_wrong(text: str, services: set) -> str:
    """An empty text if it can be sent. "services" are the accounts that it is sent to."""
    too_long = social.length_on_x(text) - LONGEST["x"]
    if not text:
        return "Skriv en text."
    if "x" in services and too_long > 0:
        return f"Texten är {number(too_long, 'tecken', 'tecken')} för lång för X."
    if social.length_on_instagram(text) > LONGEST["instagram"]:
        return f"Texten är för lång. Den får ha högst {number(LONGEST['instagram'], 'tecken', 'tecken')}."
    return ""


def what_is_shown(template: Template, value: str, post: Post) -> str:
    """It is sent back with the page, so that a save is about what somebody has seen: the template, what it is about and
    the versions of the text and the picture"""
    return " ".join([template.key, value, social.version_of(post.text), social.version_of(post.picture)])


@router.post("/{key}")
async def save_post(
    key: str, action: str = Form(), mall: str = Form(""), vem: str = Form(""), about: str = Form(""),
    text: str = Form("", max_length=10_000), at: str = Form(""), format: str = Form(""), new_key: str = Form(""),
    instagram: bool = Form(False), story: bool = Form(False), x: bool = Form(False), panel: Panel = Depends(get_panel),
):
    """Add a post or change it, which is also a yes to it. "about" is what the page shows. It is still the old one if
    somebody has chosen another team without JavaScript, or if the table has changed since."""
    item, state = None if key == "nytt" else await find_item(panel, key), await get_state(panel.db, JOB)
    known, template = social_queue.all_accounts_in(state), item.template if item else which_template(mall)
    old_template, old_value, old_text, *_ = [*about.split(" "), "", "", ""]
    value, by, now = vem or old_value, panel.user["name"], now_utc()
    before, is_chosen = item.saved["channels"] if item else FROM_THE_START, {"instagram": instagram, "story": story, "x": x}
    channels = [each for each in CHANNELS if (is_chosen[each] if ACCOUNTS[each] in known else each in before)]
    services = {ACCOUNTS[each] for each in channels} & known.keys()
    text = text.replace("\r\n", "\n").strip()
    if "x" not in known and social.length_on_x(text) > LONGEST["x"]:  # It can be connected before the post is sent
        channels = [each for each in channels if each != "x"]

    is_untouched = social.version_of(text) == old_text

    async def once_more(problem: str, text: Optional[str] = text, item: Optional[Item] = item) -> HTMLResponse:
        return await show(panel, item, template, value, which_format(format), problem=problem, text=text,
                          channels=channels, at=at)

    if item and item.saved["status"] != "planned":
        is_over = "Inlägget är redan skickat eller överhoppat."
        if is_untouched or text in ("", item.text):
            return panel.go(f"/admin/inlagg/{key}", is_over)
        return await once_more(f"{is_over} Din text finns kvar här, om du vill göra ett nytt.", item=None)
    if (template.key, value) != (old_template, old_value):
        return await once_more("Bilden och texten är nya. Läs igenom dem och spara igen.", None)
    is_same = bool(item) and value == social_queue.value_of(item)
    post = item.post if is_same else social.make(template, value)
    if not post or is_same and not item.is_true:
        return await once_more("Det här stämmer inte längre i tabellen. Välj något annat.")
    if about != what_is_shown(template, value, post):
        return await once_more("Tabellen har ändrats. Läs igenom inlägget och spara igen.", None if is_untouched else text)
    if problem := what_is_wrong(text, services):
        return await once_more(problem)
    if known and not services:
        return await once_more("Välj minst ett ställe där inlägget ska synas.")
    is_same_time = bool(item) and at == for_input(item.saved["send_at"])  # It can have passed before somebody says yes
    send_at = now if action == "now" else item.saved["send_at"] if is_same_time else from_input(at)
    if action == "now" and not (services & social_queue.accounts_in(state).keys() and social_queue.is_on(state)):
        return await once_more("Inget kan skickas just nu. Automatiken är stoppad, eller så fungerar inte kontot.")
    if not send_at or send_at < now and not is_same_time:
        return await once_more("Välj en tid som inte har varit.")

    fields = {"channels": channels, "text": None if text == post.text else text, "text_for": post.text}
    if item:
        if not is_same:
            fields |= {"value": value, "before": None, "content": vars(post)}
        is_saved = await social_queue.approve(panel.db, item, by, send_at=send_at, **fields)
    else:
        key = f"eget.{new_key if re.fullmatch('[0-9a-f]{16}', new_key) else secrets.token_hex(8)}"
        is_saved = await social_queue.add(panel.db, key, template, value, send_at, by=by, approved_by=by, **fields)
    if not is_saved:
        return panel.go(f"/admin/inlagg/{key}", "Inlägget är redan sparat eller skickat.")
    await panel.log(f"Inlägget {post.name} är {'godkänt' if action == 'yes' else 'sparat'}")
    if action == "now":
        return await send_now(panel, key)
    return panel.go("/admin/inlagg", f"Inlägget skickas {social_queue.when_sent(send_at)}." if action == "yes"
                    else "Inlägget är sparat.")


async def send_now(panel: Panel, key: str) -> RedirectResponse:
    """Everything else whose time has come is sent too"""
    is_run = await automation.run_job(panel.db, JOB, panel.user["name"])
    item = await find_item(panel, key)
    is_on_its_way = is_run and item.saved["status"] == "sending" and not item.waiting
    return panel.go(f"/admin/inlagg/{key}", "Inlägget kom inte ut." if item.failed
                    else "Inlägget skickas nu." if is_on_its_way else "Inlägget skickas om en stund.")


@router.post("/{key}/hoppa-over")
async def skip_post(key: str, panel: Panel = Depends(get_panel)):
    item, by = await find_item(panel, key), panel.user["name"]
    if await social_queue.say_no(panel.db, item, by):
        await panel.log(f"Inlägget {item.post.name} hoppas över")
        return panel.go("/admin/inlagg", "Inlägget hoppas över.")
    if dropped := names_of(await social_queue.drop_waiting(panel.db, item, f"{by} sa nej")):  # It is on its way
        await panel.log(f"Inlägget {item.post.name} skickas inte till {dropped}")
        return panel.go(f"/admin/inlagg/{key}", f"Inlägget skickas inte till {dropped}.")
    return panel.go(f"/admin/inlagg/{key}", "Inlägget är redan skickat eller överhoppat.")
