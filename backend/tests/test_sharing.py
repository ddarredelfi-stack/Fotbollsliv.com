"""
Tests the shirts, the pictures that are shown when somebody shares a link, and what search engines read.
"""
import io
import re
import zlib
from datetime import datetime, timezone
from itertools import combinations

import pytest
from PIL import Image

import cloth
import clubs
import colors
import content
import sharing
import shirts
from admin_teams import PATTERNS
from conftest import PLAYED_SEASON

SHIRTS = {team_id: facts["shirt"] for team_id, facts in clubs.FACTS.items() if "shirt" in facts}


def every_team():
    return [team for season in content.files.seasons for team in content.get_entries("teams", season)]


def open_picture(response) -> Image.Image:
    assert response.status_code == 200
    return Image.open(io.BytesIO(response.content))


class TestFacts:

    def test_the_file(self):
        """Every team in the tables is there, and it says where the facts are from"""
        assert set(clubs.FACTS) == {team["team_id"] for team in every_team()}
        assert list(clubs.FACTS) == sorted(clubs.FACTS)
        for team_id, facts in clubs.FACTS.items():
            latitude, longitude = facts["position"]
            assert 55 < latitude < 69 and 11 < longitude < 25 and facts["town"], team_id  # In Sweden
            assert facts["place_source"].startswith("https://"), team_id
            assert ("shirt" in facts) == facts.get("shirt_source", "").startswith("https://"), team_id

    def test_the_map(self):
        """Teams from the same town are close to each other, or one of them is in the wrong place"""
        for (one, facts), (other, others) in combinations(clubs.FACTS.items(), 2):
            if facts["town"] == others["town"]:
                assert clubs.distance(facts["position"], others["position"]) < 20, (one, other)

    @pytest.mark.parametrize("team_id", SHIRTS)
    def test_a_shirt(self, team_id):
        """It has all the colours it needs, and the number can be read"""
        shirt = SHIRTS[team_id]
        pattern = shirt.get("pattern", "")
        assert pattern in PATTERNS and bool(pattern) == ("second" in shirt)
        assert set(shirt) - {"pattern", "stripe", "sleeves", "cuffs", "second"} == {"body", "collar", "text"}
        assert all(re.fullmatch("#[0-9a-f]{6}", shirt[part]) for part in set(shirt) - {"pattern", "stripe"})
        around = colors.outline_of(shirt)
        grounds = [around] if around else [shirt["body"], *([shirt["second"]] if pattern else [])]
        assert all(colors.contrast(ground, shirt["text"]) >= 3 for ground in grounds)

    def test_a_team_that_we_know_nothing_about(self):
        data = content.files.results[PLAYED_SEASON]
        team = content.compute_season(data, content.MULTIPLIERS, {})["teams"][0]
        assert (team["team_name"], team["short_name"], team["town"]) == ("IK Sirius", "Sirius", None)
        assert team["wall"] == colors.wall_behind(colors.UNKNOWN)

    def test_teams_with_the_same_short_name(self):
        """There are three teams from Umeå"""
        facts = {team_id: {"short_name": "Umeå"} for team_id in ("umea-fc", "umea-ff", "ifk-umea")}
        teams = content.compute_season(content.files.results[PLAYED_SEASON], content.MULTIPLIERS, facts)["teams"]
        assert {team["short_name"] for team in teams if team["team_id"] in facts} == {"Umeå FC", "Umeå FF", "IFK Umeå"}

    @pytest.mark.parametrize("name, short", [
        ("Tyresö FF", "Tyresö"), ("IFK Mora", "Mora"), ("Västra Frölunda IF", "Västra Frölunda"), ("FC AIK", "FC AIK"),
    ])
    def test_the_short_name(self, name, short):
        assert clubs.short_name(name) == short

    @pytest.mark.parametrize("player, surname", [
        ("Paulos Abraham", "Abraham"), ("Omar El Hassan", "El Hassan"), ("Ronaldinho", "Ronaldinho"),
        ("Carl Johan Berg", "Berg"), ("", ""),
    ])
    def test_the_surname(self, player, surname):
        assert clubs.surname(player) == surname

    def test_distance(self):
        """From Göteborg to Stockholm"""
        assert clubs.distance([57.7089, 11.9746], [59.3293, 18.0686]) == pytest.approx(398, abs=2)


class TestColors:

    def test_contrast(self):
        """The extremes, and an example from the guide of WCAG"""
        assert colors.contrast("#000000", "#ffffff") == pytest.approx(21)
        assert colors.contrast("#777777", "#777777") == 1
        assert colors.contrast("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)

    def test_the_text_on_every_wall_can_be_read(self):
        for team in every_team():
            assert colors.contrast(team["wall"], team["wall_text"]) >= 4.5, team["team_name"]

    @pytest.mark.parametrize("first, second, wall", [
        ("#ffe500", "#141414", "#ffe500"),  # The strongest colour
        ("#ffffff", "#0033aa", "#0033aa"),
        ("#ffffff", "#141414", "#24272d"),  # Black and white: the shirt has to be seen
        ("#141414", "#ffffff", "#dfe1e3"),
    ])
    def test_the_wall(self, first, second, wall):
        assert colors.wall_behind(colors.shirt_in(first, second)) == wall

    @pytest.mark.parametrize("text, outline", [("#ffffff", None), ("#d00018", "#ffffff")])
    def test_the_outline_of_the_number(self, text, outline):
        """Only when the number is hard to see on one of the colours. White on red and black is not."""
        stripes = {"body": "#d00018", "pattern": "stripes", "collar": "#141414", "text": text}
        assert colors.outline_of({**stripes, "second": "#ffffff" if outline else "#141414"}) == outline
        assert colors.outline_of({"body": "#ffffff", "collar": "#ffffff", "text": "#ffffff"}) is None


class TestShirts:

    @pytest.mark.parametrize("size, width, most", [("large", 900, 60_000), ("small", 220, 12_000), ("row", 104, 6_000)])
    def test_a_picture(self, api_client, size, width, most):
        """The address of a shirt has everything that is on it, so a browser never has to ask twice"""
        team = content.get_entries("teams", PLAYED_SEASON)[0]
        response = api_client.get(f"/api/shirts/{size}/{team['shirt']}")
        picture = open_picture(response)
        assert (picture.format, picture.width, picture.mode) == ("WEBP", width, "RGBA")
        assert picture.getpixel((0, 0))[3] == 0 and picture.getpixel((width // 2, picture.height // 2))[3] == 255
        assert len(response.content) < most
        assert "immutable" in response.headers["cache-control"]

    def test_an_old_address(self, api_client):
        """Shows the shirt as it is now, but not for ever"""
        path = f"/api/shirts/row/{PLAYED_SEASON}/aik.webp"
        for address in (path, f"{path}?v=00000000"):
            response = api_client.get(address)
            assert response.status_code == 200 and "max-age=300" in response.headers["cache-control"]

    def test_a_scorer(self, api_client):
        """Has the place in the list on the back, and the surname"""
        player = content.get_entries("players", PLAYED_SEASON)[0]
        assert player["shirt"].startswith(f"{PLAYED_SEASON}/scorers/")
        assert open_picture(api_client.get(f"/api/shirts/large/{player['shirt']}")).width == 900

    @pytest.mark.parametrize("path", [
        "large/2026/invalid-team.webp", "huge/2026/aik.webp", "large/1999/aik.webp", "row/2026/scorers/aik.webp",
    ])
    def test_unknown(self, api_client, path):
        assert api_client.get(f"/api/shirts/{path}").status_code == 404

    def test_the_address_follows_the_look(self):
        """A new place, a new colour and a new name each give a new address"""
        data = content.files.results[PLAYED_SEASON]

        def address(**facts):
            teams = content.compute_season(data, content.MULTIPLIERS, {"aik": clubs.FACTS["aik"] | facts})["teams"]
            return next(team["shirt"] for team in teams if team["team_id"] == "aik")

        same = address()
        assert same == address(town="Solna")
        assert len({same, address(short_name="Gnaget"), address(shirt=colors.shirt_in("#ffffff", "#101010"))}) == 3

    def test_every_shirt_has_its_own_address(self):
        for season in content.files.seasons:
            for kind in ("teams", "players"):
                shirts = [entry["shirt"] for entry in content.get_entries(kind, season)]
                assert len(set(shirts)) == len(shirts)

    def test_every_letter_is_in_the_font(self):
        """Otherwise there is a square on the shirt"""
        def draw(letter):
            return bytes(cloth.font(40).getmask(letter))

        names = [team["short_name"].upper() for team in every_team()]
        names += [clubs.surname(player["player_name"]).upper() for season in content.files.seasons
                  for player in content.get_entries("players", season)]
        for letter in set("".join(names)) - {" "}:
            assert draw(letter) != draw("\ue000"), letter  # What is drawn for a letter that is not there

    @pytest.mark.parametrize("pattern", PATTERNS)
    def test_every_pattern(self, pattern):
        """The second colour is somewhere on the back, and not when there is no pattern"""
        shirt = {"body": "#ffffff", "second": "#ff0000", "collar": "#ffffff", "text": "#000000"}
        picture = cloth.draw_shirt(300, {**shirt, "pattern": pattern} if pattern else shirt).convert("RGB")
        red = [color for _, color in picture.getcolors(picture.width * picture.height)
               if color[0] > 150 and max(color[1:]) < 90]
        assert bool(red) == bool(pattern)


    def test_the_shirt_that_a_browser_draws(self, api_client):
        """Has the same cloth as the ones from the server. If this fails: python shirts.py"""
        response = api_client.get("/admin/static/shirt-layers.bin")
        assert zlib.decompress(response.content) == shirts.layers()
        assert response.headers["cache-control"] == api_client.get("/admin/static/shirt.js").headers["cache-control"]


class TestSharedPictures:

    @pytest.mark.parametrize("path", [
        "share.jpg",
        "share/skiljebo-sk.jpg",
        "share/arameisk-syrianska-if.jpg",  # A long name on two lines, and only in 2025
        "share/ik-sirius.jpg",
        "share/vaxjo-norra-if.jpg",  # Without colours
    ])
    def test_a_picture(self, api_client, path):
        response = api_client.get(f"/api/{path}")
        picture = open_picture(response)
        assert (picture.format, picture.size) == ("JPEG", (1200, 630))
        assert response.headers["content-type"] == "image/jpeg"
        assert response.headers["cache-control"].startswith("public, max-age=3600")
        assert len(response.content) < 200_000

    def test_unknown_team(self, api_client):
        assert api_client.get("/api/share/invalid-team.jpg").status_code == 404

    @pytest.mark.parametrize("rank, text", [
        (1, "1:a"), (2, "2:a"), (3, "3:e"), (10, "10:e"), (11, "11:e"), (12, "12:e"), (13, "13:e"), (20, "20:e"),
        (21, "21:a"), (22, "22:a"), (31, "31:a"), (33, "33:e"), (100, "100:e"), (101, "101:a"), (111, "111:e"),
        (112, "112:e"), (148, "148:e"),
    ])
    def test_the_place(self, rank, text):
        """Said as "första", "tredje", "elfte", "trettioförsta" and so on"""
        assert sharing.place(rank) == text

    def test_the_place_among_the_others(self):
        assert [sharing.place_among(rank, 148) for rank in (1, 31)] == ["Etta av 148 lag", "31:a av 148 lag"]


class TestSearchEngines:

    def test_robots(self, api_client, monkeypatch):
        """The address comes from the settings, or from the request when there are none"""
        monkeypatch.setattr(sharing, "SITE_URL", "")
        assert "Sitemap: http://testserver/sitemap.xml" in api_client.get("/robots.txt").text
        monkeypatch.setattr(sharing, "SITE_URL", "https://example.com")
        text = api_client.get("/robots.txt").text
        assert "Sitemap: https://example.com/sitemap.xml" in text and "Disallow: /admin" in text

    def test_sitemap(self, api_client):
        def pages():
            return re.findall(r"<loc>http://testserver/(.*?)</loc>", api_client.get("/sitemap.xml").text)

        teams = {team["team_id"] for season in content.current.seasons for team in content.get_entries("teams", season)}
        assert sorted(pages()) == sorted(["", "tabell", "skytteliga", "nyheter", "jamfor", "om", "kontakt",
                                          *(f"lag/{team_id}" for team_id in teams)])
        assert all(re.fullmatch("[a-z0-9-]+", team_id) for team_id in teams)
        for post_id, draft in (("en-text-a1b2c3", False), ("ett-utkast-a1b2c3", True)):
            published = datetime(2026, 1, 1, tzinfo=timezone.utc)
            content.current.posts.append({"_id": post_id, "draft": draft, "published_at": published})
        assert [page for page in pages() if page.startswith("blogg")] == ["blogg", "blogg/en-text-a1b2c3"]


def test_last_rank():
    """Only when both years have the same divisions, and the season has started"""
    this_year = content.get_entries("teams", PLAYED_SEASON)
    ranks = {team["team_id"]: team["rank"] for team in content.get_entries("teams", PLAYED_SEASON - 1)}
    assert all(team["last_rank"] == ranks.get(team["team_id"]) for team in this_year)
    assert sum(team["is_new"] for team in this_year) == 16
    for season in (PLAYED_SEASON - 1, PLAYED_SEASON + 1):  # The first one we have, and one that has not started
        assert not any(team["last_rank"] or team["is_new"] for team in content.get_entries("teams", season))

    top = [team for team in this_year if team["division"] == "Allsvenskan"]
    content.add_last_rank(top, content.get_entries("teams", PLAYED_SEASON - 1))
    assert not any(team["last_rank"] or team["is_new"] for team in top)
