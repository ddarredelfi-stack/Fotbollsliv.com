"""
Asks Google what people look for, how they use the site and which of its pages are in the index. Everything is only read,
and nothing is asked until GOOGLE_SERVICE_ACCOUNT_JSON is set. What Google can answer:

https://developers.google.com/webmaster-tools/v1/api_reference_index
https://developers.google.com/analytics/devguides/reporting/data/v1/rest
"""
import base64
import json
import logging
import re
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from itertools import product
from typing import AsyncIterator, List, Optional
from urllib.parse import quote, urlsplit
from zoneinfo import ZoneInfo

import httpx

from config import DOMAIN, GOOGLE_SERVICE_ACCOUNT_JSON

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth2.googleapis.com/token"
SITES_URL = "https://www.googleapis.com/webmasters/v3/sites"
INSPECT_URL = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
VISITS_URL = "https://analyticsdata.googleapis.com/v1beta/properties"
PROPERTIES_URL = "https://analyticsadmin.googleapis.com/v1beta/properties"
MAY_READ = ("https://www.googleapis.com/auth/webmasters.readonly", "https://www.googleapis.com/auth/analytics.readonly")

SITES = (f"sc-domain:{DOMAIN}", f"https://{DOMAIN}/", f"https://www.{DOMAIN}/")  # What Search Console can call us
SEARCH_CONSOLE = ("searchconsole", "Google Search Console API",
                  f"Kontot är inte tillagt för {DOMAIN} i Search Console än.")
ANALYTICS = ("analyticsdata", "Google Analytics Data API",
             "Kontot är inte tillagt i Analytics än, eller så är egendomens nummer fel.")
WHO = {  # Host -> its name in an address at Google, what they call it and what we say when it does not let us in
    "www.googleapis.com": SEARCH_CONSOLE, "searchconsole.googleapis.com": SEARCH_CONSOLE,
    "analyticsdata.googleapis.com": ANALYTICS,
    "analyticsadmin.googleapis.com": ("analyticsadmin", "Google Analytics Admin API", ANALYTICS[2]),
}
PACIFIC = ZoneInfo("America/Los_Angeles")  # Where a day begins and ends in Search Console
DELAY = timedelta(days=3)  # If Search Console does not say how far it has come
TIMEOUT = 12


class GoogleError(Exception):
    """The text is shown in the admin panel. "url" is where somebody can put it right."""

    def __init__(self, text: str, url: str = ""):
        super().__init__(text)
        self.url = url


class Closed(GoogleError):
    """Google does not let us in until a person has done something"""


class WrongKey(Closed):
    """Nothing works until there is another key in Vercel"""


class NoAnswer(GoogleError):
    """It can work another time"""


class TooMany(NoAnswer):
    """We have asked for as much as we may for now"""


# --- The key ---

def read_key() -> dict:
    """The file that Google makes. Some forms lose a bracket or a quotation mark when somebody pastes it, so that is
    mended. The problems say nothing about what is in the key."""
    text = (GOOGLE_SERVICE_ACCOUNT_JSON or "").strip()
    if not text:
        raise WrongKey("Nyckeln saknas i Vercel.")
    if re.fullmatch(r"[\w+/=\s-]+", text):
        try:
            text = base64.b64decode("".join(text.split()) + "==", altchars=b"-_").decode()  # Too many of them do not matter
        except ValueError:
            pass
    text = text.translate(dict.fromkeys(map(ord, "“”„"), '"'))
    if whole := re.search(r"\{.*\}", text, re.DOTALL):
        text = whole[0]

    key = None
    for start, end in product(("", "{", '{"'), ("", "}", '"}')):
        try:
            key = json.loads(f"{start}{text}{end}", strict=False)
        except ValueError:
            continue
        if isinstance(key, dict):
            break
    if not isinstance(key, dict):
        raise WrongKey(f"Nyckeln i Vercel går inte att läsa ({len(text)} tecken, det första är U+{ord(text[0]):04X}). "
                       "Klistra in hela filen från Google igen, från första { till sista }.")
    missing = [name for name in ("client_email", "private_key") if not (isinstance(key.get(name), str) and key[name])]
    if missing:
        raise WrongKey(f"Nyckeln i Vercel saknar {' och '.join(missing)}. Hämta en ny nyckel av sorten JSON hos Google.")
    return {**key, "private_key": key["private_key"].replace("\\n", "\n")}


def has_key() -> bool:
    """If there is something in the variable, right or wrong"""
    return bool((GOOGLE_SERVICE_ACCOUNT_JSON or "").strip())


def problem_with_key() -> str:
    try:
        read_key()
    except WrongKey as e:
        return str(e)
    return ""


def account() -> str:
    """The address that has to be added in Search Console and Analytics. Empty without a key."""
    return "" if problem_with_key() else read_key()["client_email"]


def in_base64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def make_assertion(key: dict) -> str:
    """Shows who is asking. It is signed with the key, so the key itself is never sent."""
    from cryptography.exceptions import UnsupportedAlgorithm  # Takes a while, and the visitors never need it
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15

    now = int(time.time())
    about = {"alg": "RS256", "typ": "JWT", **({"kid": key["private_key_id"]} if key.get("private_key_id") else {})}
    who = {"iss": key["client_email"], "scope": " ".join(MAY_READ), "aud": TOKEN_URL, "iat": now, "exp": now + 3600}
    text = ".".join(in_base64(json.dumps(part).encode()) for part in (about, who))
    try:
        signature = serialization.load_pem_private_key(key["private_key"].encode(), None).sign(
            text.encode(), PKCS1v15(), hashes.SHA256())
    except (ValueError, TypeError, AttributeError, UnsupportedAlgorithm) as e:
        raise WrongKey("Nyckeln i Vercel är inte hel. Klistra in hela filen från Google igen.") from e
    return f"{text}.{in_base64(signature)}"


# --- Asking ---

@asynccontextmanager
async def connect() -> AsyncIterator[httpx.AsyncClient]:
    """Show the key, and get somebody who can ask the questions below for an hour"""
    assertion = make_assertion(read_key())
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        answer = await ask(client, TOKEN_URL, data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion})
        client.headers["Authorization"] = f"Bearer {answer['access_token']}"
        yield client


async def ask(client: httpx.AsyncClient, url: str, **what) -> dict:
    """A POST if there is something to send, and otherwise a GET"""
    try:
        response = await client.request("POST" if what else "GET", url, **what)
        answer = dict(response.json())
    except (httpx.HTTPError, ValueError, TypeError) as e:  # When something is wrong it can be a page and not JSON
        raise NoAnswer("Google svarar inte just nu.") from e
    if response.is_success:
        return answer

    code, error = response.status_code, answer.get("error")
    if not isinstance(error, dict):  # That is how it is when the key is wrong
        error = {"message": answer.get("error_description") or str(error)}
    logger.warning(f"Google said {code} from {urlsplit(url).netloc}: {str(error.get('message'))[:300]}")
    reasons = {each.get("reason") for each in [*error.get("errors", []), *error.get("details", [])]}
    if code == 429 or any("Exceeded" in str(reason) for reason in reasons):
        raise TooMany("Google har svarat på så många frågor som vi får ställa just nu.")
    if code >= 500:
        raise NoAnswer("Google svarar inte just nu.")
    if url == TOKEN_URL or code == 401:
        raise WrongKey("Google känner inte igen nyckeln. Gör en ny och byt den i Vercel.")
    key, name, not_let_in = WHO[urlsplit(url).netloc]
    if reasons & {"SERVICE_DISABLED", "accessNotConfigured"}:
        raise Closed(f"{name} är inte påslaget i Google-projektet.",
                     f"https://console.cloud.google.com/apis/library/{key}.googleapis.com")
    if code in (403, 404):
        raise Closed(not_let_in)
    raise GoogleError(f"Google svarade {code}: {str(error.get('message'))[:200]}")


# --- Search Console ---

def at_site(site: str) -> str:
    return f"{SITES_URL}/{quote(site, safe='')}"


async def find_site(client: httpx.AsyncClient) -> str:
    """What Search Console calls us. A site can be there as a whole domain or as one address."""
    let_in = {each["siteUrl"] for each in (await ask(client, SITES_URL)).get("siteEntry", [])
              if "unverified" not in each.get("permissionLevel", "").lower()}
    if site := next((site for site in SITES if site in let_in), None):
        return site
    raise Closed(SEARCH_CONSOLE[2])


async def find_last_day(client: httpx.AsyncClient, site: str) -> date:
    """Google is a few days behind. This is the last day that it has counted to the end."""
    today = datetime.now(PACIFIC).date()
    answer = await ask(client, f"{at_site(site)}/searchAnalytics/query", json={
        "startDate": str(today - timedelta(days=9)), "endDate": str(today), "dimensions": ["date"], "dataState": "all"})
    about = answer.get("metadata", {})
    not_done = about.get("firstIncompleteDate") or about.get("first_incomplete_date")  # Google describes it in both ways
    return date.fromisoformat(not_done) - timedelta(days=1) if not_done else today - DELAY


async def find_searches(client: httpx.AsyncClient, site: str, first: date, last: date, *by: str,
                        most: int = 1000) -> List[dict]:
    """"by" is what makes a row of its own: "date", "query" or "page". The ones with the most clicks are first."""
    answer = await ask(client, f"{at_site(site)}/searchAnalytics/query", json={
        "startDate": str(first), "endDate": str(last), "dimensions": list(by), "rowLimit": most})
    return [{**dict(zip(by, row["keys"])), "clicks": round(row["clicks"]), "views": round(row["impressions"]),
             "place": row["position"]} for row in answer.get("rows", [])]


def moment(text: Optional[str]) -> Optional[datetime]:
    """1970 means never"""
    return datetime.fromisoformat(text) if text and not text.startswith("1970") else None


async def find_sitemap(client: httpx.AsyncClient, site: str) -> Optional[dict]:
    """How it went when Google fetched our list of pages. None if nobody has added the list in Search Console."""
    for each in (await ask(client, f"{at_site(site)}/sitemaps")).get("sitemap", []):
        address = urlsplit(each["path"])
        if address.path == "/sitemap.xml" and address.netloc.removeprefix("www.") == DOMAIN:
            return {"fetched_at": moment(each.get("lastDownloaded")),
                    "problems": int(each.get("errors", 0)) + int(each.get("warnings", 0)),
                    "pages": sum(int(part.get("submitted", 0)) for part in each.get("contents", []))}
    return None


def why_not(found: dict) -> str:
    """Why a page is not in Google, in short"""
    fetched = found.get("pageFetchState", "SUCCESSFUL")
    if found.get("verdict") == "PASS":
        return ""
    if (found.get("robotsTxtState") == "DISALLOWED" or fetched == "BLOCKED_ROBOTS_TXT"
            or found.get("indexingState", "").startswith("BLOCKED")):
        return "closed"
    if fetched in ("NOT_FOUND", "SOFT_404"):
        return "missing"
    if fetched not in ("SUCCESSFUL", "PAGE_FETCH_STATE_UNSPECIFIED"):
        return "broken"
    if not moment(found.get("lastCrawlTime")):
        return "unread"
    theirs, ours = found.get("googleCanonical"), found.get("userCanonical")
    return "same" if theirs and ours and theirs != ours else "refused"


async def look_at(client: httpx.AsyncClient, site: str, address: str) -> dict:
    """If Google has a page, and otherwise why not. "text" is what Google says about it."""
    answer = await ask(client, INSPECT_URL, json={"inspectionUrl": address, "siteUrl": site, "languageCode": "sv"})
    result = answer["inspectionResult"]
    found = result.get("indexStatusResult", {})
    return {"is_in": found.get("verdict") == "PASS", "why": why_not(found), "text": found.get("coverageState", ""),
            "read_at": moment(found.get("lastCrawlTime")), "link": result.get("inspectionResultLink", "")}


# --- Analytics ---

def question(first: date, last: date, *numbers: str, by: str = "", only: Optional[dict] = None, most: int = 50) -> dict:
    """For count_visits. "by" is what makes a row of its own, with the most of the first number first."""
    return {
        "dateRanges": [{"startDate": str(first), "endDate": str(last)}], "metrics": [{"name": name} for name in numbers],
        "limit": most, **({"dimensionFilter": only} if only else {}),
        **({"dimensions": [{"name": by}], "orderBys": [{"metric": {"metricName": numbers[0]}, "desc": True}]} if by else {}),
    }


def values(row: dict) -> list:
    return [*(each["value"] for each in row.get("dimensionValues", [])), *(float(each["value"]) for each in row["metricValues"])]


async def count_visits(client: httpx.AsyncClient, property_id: str, questions: List[dict]) -> List[List[list]]:
    """The rows for each question: what "by" was, if there was one, and then the numbers"""
    found = []
    for n in range(0, len(questions), 5):  # Analytics takes five at a time
        answer = await ask(client, f"{VISITS_URL}/{property_id}:batchRunReports", json={"requests": questions[n:n + 5]})
        found += [[values(row) for row in report.get("rows", [])] for report in answer["reports"]]
    return found


async def find_measuring_ids(client: httpx.AsyncClient, property_id: str) -> List[str]:
    """What a site has to have to send its visits to this property: "G-…" """
    streams = (await ask(client, f"{PROPERTIES_URL}/{property_id}/dataStreams")).get("dataStreams", [])
    return [each["webStreamData"]["measurementId"] for each in streams if "webStreamData" in each]
