"""
Sends posts through Buffer, which has the accounts on Instagram and X. See https://developers.buffer.com. Nothing is sent
until BUFFER_API_KEY is set.
"""
import base64
from datetime import datetime
from typing import Dict, List, Optional

import httpx

from config import BUFFER_API_KEY

API_URL, UPLOAD_URL = "https://api.buffer.com", "https://uploads.buffer.com/uploads"
SERVICES = {"instagram": "instagram", "twitter": "x"}  # What Buffer calls them, and what we do
REFUSALS = {"InvalidInputError", "LimitReachedError", "NotFoundError", "UnauthorizedError"}  # The others can mean anything
TIMEOUT = 15


class Refused(Exception):
    """Buffer said no, so nothing is sent. The text is shown in the admin panel."""


class TryLater(Exception):
    """Nothing is sent, but it can work another time"""


class WrongKey(TryLater):
    """Nothing works until somebody has made a new key"""


class TooMany(TryLater):
    """A free key gets 1,000 answers in 30 days"""


class NoAnswer(Exception):
    """Nobody knows if Buffer did it"""


async def call(url: str, **request) -> dict:
    headers = {"Authorization": f"Bearer {BUFFER_API_KEY}", **request.pop("headers", {})}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.post(url, headers=headers, **request)
    except (httpx.ConnectError, httpx.ConnectTimeout) as e:
        raise TryLater(repr(e))
    except httpx.HTTPError as e:
        raise NoAnswer(repr(e))
    code, about = response.status_code, f"{response.status_code} {response.text[:200]}"
    if code in (401, 403):
        raise WrongKey(about)
    if code == 429:
        raise TooMany(about)
    if code >= 500:
        raise NoAnswer(about)
    try:
        answer = response.json()
    except ValueError:  # Some of the errors are plain text
        answer = None
    is_json = isinstance(answer, dict)
    if code >= 400:
        raise Refused(is_json and answer.get("error") or about)
    if not is_json:
        raise NoAnswer(about)
    return answer


async def ask(query: str, **variables) -> dict:
    """There can be warnings next to what we asked for, and then it has worked anyway"""
    answer = await call(API_URL, json={"query": query, "variables": variables})
    data, error = answer.get("data") or {}, (answer.get("errors") or [{}])[0]
    if data and None not in data.values():
        return data
    code, message = (error.get("extensions") or {}).get("code"), error.get("message") or "Okänt fel"
    if code in ("UNAUTHORIZED", "FORBIDDEN", "INSUFFICIENT_SCOPE"):
        raise WrongKey(message)
    if code == "RATE_LIMIT_EXCEEDED":
        raise TooMany(message)
    raise Refused(message) if code in ("NOT_FOUND", "BAD_USER_INPUT") else NoAnswer(message)


async def find_accounts() -> Dict[str, List[dict]]:
    """Every account that the key can reach. There can be others than ours, so a person chooses. "user" is who it is on
    Instagram or X, and that is the same if it is connected again. "problem" says why it cannot be used."""
    data = await ask("{ account { organizations { id } } }")
    accounts = {service: {} for service in SERVICES.values()}
    for organization in data["account"]["organizations"]:
        data = await ask("""query ($id: OrganizationId!) {
            channels(input: {organizationId: $id}) { id serviceId name service type isDisconnected isLocked }
        }""", id=organization["id"])
        for channel in data["channels"]:
            service, problem = SERVICES.get(channel["service"]), ""
            if not service:
                continue
            if channel["isDisconnected"]:
                problem = "Buffer har tappat kontakten med kontot. Logga in på nytt hos Buffer."
            elif channel["isLocked"]:
                problem = "Kontot är låst hos Buffer. Gratis går det att ha tre konton."
            elif service == "instagram" and channel["type"] == "profile":
                problem = ("Kontot är personligt. Gör om det till ett professionellt i Instagram, och koppla det igen hos "
                           "Buffer.")
            same = accounts[service].get(channel["serviceId"])  # In another organization
            if not same or same["problem"]:
                accounts[service][channel["serviceId"]] = {
                    "id": channel["id"], "user": channel["serviceId"], "organization": organization["id"],
                    "name": channel["name"], "problem": problem}
    return {service: list(found.values()) for service, found in accounts.items()}


async def upload(account: dict, picture: bytes) -> str:
    """Nobody can see it until it is in a post, so it does not matter if it is done twice"""
    about = {"filename": "inlagg.jpg", "organizationId": account["organization"]}
    metadata = ",".join(f"{key} {base64.b64encode(value.encode()).decode()}" for key, value in about.items())
    try:
        answer = await call(UPLOAD_URL, content=picture, headers={
            "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream",
            "Upload-Length": str(len(picture)), "Upload-Metadata": metadata,
        })
    except NoAnswer as e:
        raise TryLater(str(e))
    if not answer.get("id"):
        raise Refused("Bilden gick inte att ladda upp.")
    return answer["id"]


async def send(account: dict, channel: str, text: str, picture_id: str, description: str) -> str:
    """Gives what Buffer calls the post. It can take a moment before the post is out."""
    kind = {"instagram": "post", "story": "story"}.get(channel)
    data = await ask("""mutation ($post: CreatePostInput!) { createPost(input: $post) {
        __typename
        ... on PostActionSuccess { post { id } }
        ... on MutationError { message }
    } }""", post={
        "channelId": account["id"], "text": text, "mode": "shareNow", "schedulingType": "automatic",
        "assets": [{"image": {"id": picture_id, "metadata": {"altText": description}}}],
        **({"metadata": {"instagram": {"type": kind, "shouldShareToFeed": kind == "post"}}} if kind else {}),
    })
    result = data["createPost"]
    if "post" in result:
        return result["post"]["id"]
    problem = result.get("message") or "Buffer tog inte emot inlägget."
    raise Refused(problem) if result.get("__typename") in REFUSALS else NoAnswer(problem)


async def find_post(account: dict, channel: str, since: datetime, post_id: Optional[str], text: str) -> Optional[dict]:
    """How it went: {"status": "sent", …}. Without an id it is the one with the same text."""
    data = await ask("""query ($posts: PostsInput!) { posts(first: 20, input: $posts) { edges { node {
        id text status externalLink error { message } metadata { ... on CommonPostMetadata { type } }
    } } } }""", posts={"organizationId": account["organization"],
                       "filter": {"channelIds": [account["id"]], "startDate": since.isoformat()}})
    for post in (edge["node"] for edge in data["posts"]["edges"] or []):
        is_story = (post["metadata"] or {}).get("type") == "story"
        is_same = is_story == (channel == "story") and post["text"].split() == text.split()
        if post["id"] == post_id or not post_id and is_same:
            return post
    return None
