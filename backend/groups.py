"""The pages that put teams together: one for each series, each county and each derby. The addresses are made here too."""
from typing import Dict, List, Optional

import content
from clubs import distance, make_slug
from content import brief, find_rivals, get_entries, id_now, position_of, series_in, series_name

# The teams meet in a spring and an autumn group, so no table in the results has all of them
IN_GROUPS = {"Division 2 Norrland"}


def ranked_in(season: int) -> List[dict]:
    return [team for team in get_entries("teams", season) if team["rank"]]


# --- Series ---

def series_pages() -> Dict[str, tuple[int, str]]:
    """Address -> the season and the series. The latest season of a series has no year in its address, so that links to
    "ettan-norra" go on working: "ettan-norra", "ettan-norra-2025". A season that has not begun has no pages."""
    pages = {}
    for season in [season for season in content.latest_seasons() if season <= content.default_season()]:
        for name in series_in(get_entries("teams", season)):
            slug = make_slug(name)
            pages[f"{slug}-{season}" if slug in pages else slug] = (season, name)
    return pages


def find_series(slug: str) -> Optional[str]:
    """Also with the year of the latest season, which gets another address when the next one begins"""
    pages, (name, _, year) = series_pages(), slug.rpartition("-")
    if slug in pages:
        return slug
    return name if name in pages and year == str(pages[name][0]) else None


def as_in_the_series(team: dict) -> tuple:
    return not team["matches_played"], -team["points"], -team["goal_difference"], -team["goals_for"], team["team_name"]


def series_page(slug: str) -> dict:
    pages = series_pages()
    season, name = pages[slug]
    teams = sorted((team for team in get_entries("teams", season) if series_name(team) == name), key=as_in_the_series)
    return {
        "slug": slug,
        "name": name,
        "season": season,
        "is_over": content.current.is_over(season),
        "is_in_groups": name in IN_GROUPS,
        "total": len(ranked_in(season)),
        "teams": teams,
        "scorers": [player for player in get_entries("players", season) if series_name(player) == name][:5],
        "derbies": [derby for derby in derbies_in(season) if derby["series"] == name],
        "years": [{"season": year, "slug": address} for address, (year, other) in pages.items() if other == name],
        "others": [{"name": other, "slug": address} for address, (year, other) in pages.items()
                   if other != name and year == content.default_season()],
    }


# --- Counties ---

def counties() -> Dict[str, str]:
    """Address -> county. One with a single team would only say the same as the page of that team."""
    found = [team["county"] for team in get_entries("teams", content.default_season()) if team["county"]]
    return {make_slug(county): county for county in sorted(set(found)) if found.count(county) > 1}


def county_page(slug: str) -> dict:
    season, every_county = content.default_season(), counties()
    county = every_county[slug]
    teams = [team for team in get_entries("teams", season) if team["county"] == county]
    ids = {team["team_id"] for team in teams}
    return {
        "slug": slug,
        "county": county,
        "season": season,
        "total": len(ranked_in(season)),
        "teams": teams,
        "scorers": [player for player in get_entries("players", season) if player["team_id"] in ids][:5],
        "derbies": [derby for derby in derbies_in(season) if ids & {team["team_id"] for team in derby["teams"]}],
        "others": [{"county": other, "slug": address} for address, other in every_county.items() if other != county],
    }


# --- Derbies ---

def derby_address(one: str, other: str) -> str:
    return "-".join(sorted((one, other)))


def derbies_in(season: int) -> List[dict]:
    """Two teams that are close to each other and in the same series. The ones with the best teams are first."""
    teams = get_entries("teams", season)
    pairs = [(name, *pair) for name in series_in(teams)
             for pair in find_rivals([team for team in teams if series_name(team) == name])]
    return [{
        "slug": derby_address(one["team_id"], other["team_id"]),
        "teams": [brief(one), brief(other)],
        "series": name,
        "county": one["county"],
        "distance": round(distance(position_of(one), position_of(other))),
    } for name, one, other in sorted(pairs, key=lambda each: content.by_rank(each[1]) + content.by_rank(each[2]))]


def find_pair(slug: str) -> Optional[List[str]]:
    """The ids of the two teams in an address, in any order and also with names from before"""
    words = slug.split("-")
    for end in range(1, len(words)):
        pair = [id_now("-".join(part)) for part in (words[:end], words[end:])]
        if pair[0] != pair[1] and content.current.ids.issuperset(pair):
            return sorted(pair)
    return None


def derby_page(slug: str) -> Optional[dict]:
    """Only "compare", with the two teams, if they are not in the same series any more. None if there are no such teams."""
    pair, season = find_pair(slug), content.default_season()
    if not pair:
        return None
    every_derby = derbies_in(season)
    derby = next((derby for derby in every_derby if derby["slug"] == "-".join(pair)), None)
    if not derby:
        return {"compare": pair}
    ids = [team["team_id"] for team in derby["teams"]]
    by_id = {team["team_id"]: team for team in get_entries("teams", season)}
    addresses, history = {county: address for address, county in counties().items()}, []
    for year in sorted(content.shown_seasons(), reverse=True):
        ranks = {team["team_id"]: team["rank"] for team in ranked_in(year)}
        if ranks.keys() & set(ids):
            history.append({"season": year, "ranks": [ranks.get(team_id) for team_id in ids]})
    teams = [by_id[team_id] for team_id in ids]
    return {
        **derby,
        "teams": teams,
        "season": season,
        "is_over": content.current.is_over(season),
        "total": len(ranked_in(season)),
        "history": history,
        "series": {"name": derby["series"], "slug": make_slug(derby["series"])},
        "counties": [{"county": county, "slug": addresses[county]}
                     for county in dict.fromkeys(team["county"] for team in teams) if county in addresses],
        "others": [other for other in every_derby
                   if other is not derby and {team["team_id"] for team in other["teams"]} & set(ids)][:6],
    }


# --- For the page of a team, the search engines and the panel ---

def pages_about(team: dict, season: int) -> dict:
    """Where to read more about a team"""
    series, county = series_name(team), make_slug(team["county"])
    slug = next((slug for slug, page in series_pages().items() if page == (season, series)), None)
    return {
        "series": {"name": series, "slug": slug} if slug else None,
        "county": county if county in counties() else None,
        "derbies": [{"slug": derby["slug"], "names": [each["short_name"] for each in derby["teams"]]}
                    for derby in derbies_in(season) if team["team_id"] in [each["team_id"] for each in derby["teams"]]]
        if season == content.default_season() else [],
    }


def every_page() -> List[str]:
    """What the search engines should have: "serie/ettan-norra", "lan/skane" and so on"""
    derbies = derbies_in(content.default_season())
    return [*(f"serie/{slug}" for slug in series_pages()), *(f"lan/{slug}" for slug in counties()),
            *(["derbyn"] if derbies else []), *(f"derby/{derby['slug']}" for derby in derbies)]


def name_of_page(kind: str, slug: str) -> Optional[str]:
    """What the panel calls it. None if it is not one of these."""
    if kind == "serie" and slug in (pages := series_pages()):
        season, name = pages[slug]
        return f"{name} {season}"
    if kind == "lan" and slug in (every_county := counties()):
        return f"Lagen i {every_county[slug]}"
    if kind == "derby" and (pair := find_pair(slug)) and slug == "-".join(pair):
        return " mot ".join(content.latest_entry(team_id)[1]["short_name"] for team_id in pair)
    return None
