"""
Which teams are the same club, whatever they are called. The id of a team is made of its name, and it is also the address
of its page. When a club changes its name it gets another id, and a link here says that it is still the same club.

Nothing is moved because of a link. The results, the followers and the facts keep the id that they had, and every id is
looked up here when it is read. So somebody can take the link away again, and then everything is as it was.
"""
from dataclasses import dataclass, replace
from typing import Collection, Dict, List, Optional

# The ones from before there was a panel to say it in. Like all links they can be changed and removed there.
KNOWN = {
    "ariana-fc-2026": {
        "kind": "name", "old": "ariana-fc", "old_name": "Ariana FC", "old_short_name": "Ariana",
        "new": "afc-malmo", "new_name": "AFC Malmö", "season": 2026,
        "source": "https://sv.wikipedia.org/wiki/AFC_Malm%C3%B6",
    },
    "stockholm-internazionale-2026": {
        "kind": "name", "old": "stockholm-internazionale", "old_name": "Stockholm Internazionale",
        "old_short_name": "Internazionale", "new": "fc-stockholm", "new_name": "FC Stockholm", "season": 2026,
        "source": "https://sv.wikipedia.org/wiki/FC_Stockholm",
    },
    "team-tg-2026": {
        "kind": "name", "old": "team-tg", "old_name": "Team TG", "old_short_name": "Team TG",
        "new": "umea-ff", "new_name": "Umeå FF", "season": 2026,
        "source": "https://sv.wikipedia.org/wiki/Ume%C3%A5_FF",
    },
}


def link_key(old: str, season: int) -> str:
    """Only one thing happens to a club before each season"""
    return f"{old}-{season}"


def new_name(old: str, old_name: str, old_short_name: str, new: str, name: str, short_name: str, season: int) -> dict:
    """From this season on the club is called something else. The old name is on its shirts in the seasons before."""
    return {"kind": "name", "old": old, "old_name": old_name, "old_short_name": old_short_name,
            "new": new, "new_name": name, "new_short_name": short_name, "season": season}


def merged(old: str, new: str, season: int, followers: bool, years: bool) -> dict:
    """The club has gone into another one. "years" is if its seasons are shown on the page of the other one too."""
    return {"kind": "merged", "old": old, "new": new, "season": season, "followers": followers, "years": years}


def gone(old: str, season: int) -> dict:
    """The club plays somewhere else, so there is nothing to ask about"""
    return {"kind": "gone", "old": old, "season": season}


@dataclass(frozen=True)
class Name:
    team_id: str
    name: str = ""  # Empty if it is what the results say, or one of the facts
    short_name: str = ""  # The same
    since: Optional[int] = None  # The first season. None for the first name that we know of.
    until: Optional[int] = None  # The last one. None for the name of today.
    link: str = ""  # The key of the link that says what came after this name


class Register:
    def __init__(self, links: Dict[str, Optional[dict]], spellings: Dict[str, str], tables: Dict[int, Collection[str]]):
        """"spellings" are ids too: another way to write a name -> the name that the tables have. "tables" has the ids of
        the names in the results of each season."""
        self.links = {key: link for key, link in links.items() if link}  # None when somebody has removed a known one
        self.spellings = spellings
        self.clubs: Dict[str, List[Name]] = {}  # Id -> every name of the club, the oldest first. Only if it has several.
        for key, link in sorted(self.links.items(), key=lambda item: item[1]["season"]):
            if link["kind"] == "name":
                self._add_name(key, link)
        self.merged = {self.now(link["old"]): link for link in self.links.values() if link["kind"] == "merged"}
        # A new club can take a name that another one has left. That shows when both are in the same table.
        self.taken: Dict[str, int] = {}  # The name -> the first season with the new club
        for season, ids in sorted(tables.items()):
            for names in self.clubs.values():
                latest_first = dict.fromkeys(name.team_id for name in reversed(names))
                for team_id in [each for each in latest_first if each in ids][1:]:
                    self.taken.setdefault(team_id, season)

    def _add_name(self, key: str, link: dict):
        before, after = self.clubs.get(link["old"], [Name(link["old"])]), self.clubs.get(link["new"])
        if not after or after is before or after[0].team_id != link["new"]:
            after = [Name(link["new"], link["new_name"], link.get("new_short_name", ""))]
        last = replace(before[-1], until=link["season"] - 1, link=key)
        if last.team_id == link["old"]:
            last = replace(last, name=link["old_name"], short_name=link["old_short_name"])
        club = [*before[:-1], last, replace(after[0], since=link["season"]), *after[1:]]
        self.clubs |= {name.team_id: club for name in club}

    def now(self, team_id: str) -> str:
        """The id that the club has today"""
        if team_id not in self.clubs:
            team_id = self.spellings.get(team_id, team_id)
        return self.clubs[team_id][-1].team_id if team_id in self.clubs else team_id

    def names_of(self, team_id: str) -> List[Name]:
        """The oldest first, and the name of today last"""
        return self.clubs.get(team_id) or [Name(team_id)]

    def is_in_order(self, team_id: str) -> bool:
        """Every name of a club has to begin after the one before it"""
        first = [name.since or 0 for name in self.names_of(team_id)]
        return all(one < other for one, other in zip(first, first[1:]))

    def former(self, team_id: str) -> List[Name]:
        """What it has been called before, the latest first. A name that was never used in a season is only an address."""
        return [name for name in reversed(self.names_of(team_id)[:-1]) if name.until >= (name.since or 0)]

    def name_in(self, team_id: str, season: int) -> Name:
        """What the club was called then"""
        return next(name for name in reversed(self.names_of(team_id)) if (name.since or 0) <= season)

    def in_season(self, team_id: str, season: int) -> str:
        """The club that has this name in the table of a season. A new club with an old name has an id of its own."""
        return self.now(f"{team_id}-ny" if self.taken.get(team_id, season + 1) <= season else team_id)

    def followed_as(self, team_id: str) -> str:
        """The team that somebody follows today, if this is what they chose. It can have gone into another one."""
        seen = set()
        while (team_id := self.now(team_id)) not in seen:
            seen.add(team_id)
            link = self.merged.get(team_id)
            if link and link["followers"]:
                team_id = link["new"]
        return team_id

    def moved(self) -> Dict[str, str]:
        """Everything that somebody can have chosen to follow, and that has another id now"""
        ids = sorted({*self.clubs, *self.spellings, *self.merged})
        return {team_id: now for team_id in ids if (now := self.followed_as(team_id)) != team_id}

    def joined(self, team_id: str) -> List[dict]:
        """The clubs that have gone into this one"""
        return [link for link in self.merged.values() if self.now(link["new"]) == team_id]

    def why_gone(self, team_id: str, season: int) -> Optional[dict]:
        """What somebody has said about a team that is not in the tables of this season"""
        return next((link for link in self.links.values() if link["kind"] in ("merged", "gone")
                     and link["season"] == season and self.now(link["old"]) == team_id), None)
