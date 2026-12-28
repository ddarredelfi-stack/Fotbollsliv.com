"""
Tests the colours of the teams, the pictures that are shown when somebody shares a link, and what search engines read.
"""
import io
import json
import re
from datetime import datetime, timezone

import pytest
from PIL import Image

import colors
import config
import content
import sharing
from conftest import PLAYED_SEASON

FILE = json.loads((config.DATA_DIR / "colors.json").read_text("utf-8"))


class TestColors:

    def test_the_file(self):
        """Every scarf is for a team that exists, and says where the colours are from"""
        teams = {team["team_id"] for season in content.files.seasons for team in content.get_entries("teams", season)}
        assert set(FILE) <= teams
        assert list(FILE) == sorted(FILE)
        for team_id, team in FILE.items():
            assert len(team["colors"]) == 2 and all(re.fullmatch("#[0-9a-f]{6}", color) for color in team["colors"])
            assert team["source"].startswith("https://"), team_id

    @pytest.mark.parametrize("team_id", [*FILE, None])
    def test_the_letters_can_be_read(self, team_id):
        base, _, letters = colors.scarf_colors(colors.FOUND.get(team_id))
        assert colors.contrast(base, letters) >= 3

    def test_contrast(self):
        """The extremes, and an example from the guide of WCAG"""
        assert colors.contrast("#000000", "#ffffff") == pytest.approx(21)
        assert colors.contrast("#777777", "#777777") == 1
        assert colors.contrast("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)

    @pytest.mark.parametrize("chosen, letters", [
        (["#101010", "#ffd400"], "#ffd400"),  # The same as the stripes
        (["#ffe600", "#ffffff"], colors.INK),  # White on yellow is hard to read
        (["#cc0000", "#141414"], colors.WHITE),  # And so is black on red
    ])
    def test_the_color_of_the_letters(self, chosen, letters):
        assert colors.scarf_colors(chosen) == [*chosen, letters]


class TestPictures:

    @pytest.mark.parametrize("path", [
        "share.png",
        "share/skiljebo-sk.png",
        "share/arameisk-syrianska-if.png",  # A long name on two lines, and only in 2025
        "share/ik-sirius.png",
        "share/vaxjo-norra-if.png",  # Without colours
    ])
    def test_a_picture(self, api_client, path):
        response = api_client.get(f"/api/{path}")
        assert (response.status_code, response.headers["content-type"]) == (200, "image/png")
        assert response.headers["cache-control"].startswith("public, max-age=3600")
        assert Image.open(io.BytesIO(response.content)).size == (1200, 630)
        assert len(response.content) < 40_000

    def test_unknown_team(self, api_client):
        assert api_client.get("/api/share/invalid-team.png").status_code == 404

    def test_every_name_fits_on_the_scarf(self):
        """And every letter is in the font"""
        names = {team["team_name"].upper() for season in content.files.seasons
                 for team in content.get_entries("teams", season)}
        def draw(letter):
            return bytes(sharing.letters(5).getmask(letter))

        for letter in set("".join(names)) - {" "}:
            assert draw(letter) != draw("\ue000"), letter  # What the font draws instead of a letter that it does not have
        for name in names:
            assert max(map(sharing.letters(5).getlength, sharing.split_name(name))) < 760, name

    @pytest.mark.parametrize("rank, text", [
        (1, "1:a"), (3, "3:a"), (10, "10:a"), (12, "12:a"), (13, "13:e"), (19, "19:e"), (20, "20:e"), (21, "21:a"),
        (33, "33:a"), (100, "100:e"), (101, "101:a"), (111, "111:e"), (113, "113:e"), (148, "148:a"),
    ])
    def test_the_place(self, rank, text):
        """Said as "etta", "trea", "tia", "trettonde", "trettiotrea" and so on"""
        assert sharing.place(rank) == text

    @pytest.mark.parametrize("rank, last_rank, is_new, text", [
        (33, 114, False, "Upp 81 platser på ett år"), (5, 4, False, "Ner 1 plats på ett år"),
        (7, 7, False, "Samma plats som i fjol"), (90, None, True, "Ny i tabellen"), (90, None, False, ""),
    ])
    def test_the_news(self, rank, last_rank, is_new, text):
        assert sharing.news_of_the_year({"rank": rank, "last_rank": last_rank, "is_new": is_new}) == text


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
        content.current.posts.append({"draft": False, "published_at": datetime(2026, 1, 1, tzinfo=timezone.utc)})
        assert "blogg" in pages()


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
