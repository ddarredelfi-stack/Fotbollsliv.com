"""
Tests the posts for Instagram and X: what they say, when they are planned, who has to say yes and that nothing is sent
twice. Buffer is an imitation. The clock stands still at 05:30 Swedish time, on a Saturday.
"""
import asyncio
import io
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from PIL import Image

import automation
import content
import database
import social
import social_queue
from conftest import NEW_SEASON, PLAYED_SEASON
from social import CHANNELS, LONGEST, SIZES, TEMPLATES

pytestmark = pytest.mark.usefixtures("clock")

MONDAY = datetime(NEW_SEASON, 4, 12, 5, 0, tzinfo=timezone.utc)  # 07:00 in Sweden
NO_ANSWER, NO_CONTACT = httpx.ReadTimeout("No answer"), httpx.ConnectError("down")


@pytest.fixture
def change(call, db):
    """New results for teams and scorers in the season that is shown: name -> what is new"""
    def save(**rows):
        rows = {name.replace("_", " "): new for name, new in rows.items()}
        results = automation.only_results(content.current.results[PLAYED_SEASON])
        teams = [row | rows.get(row["team_name"], {}) for row in results["teams"]]
        scorers = [row | rows.get(row["player_name"], {}) for row in results["scorers"]]
        assert (teams, scorers) != (results["teams"], results["scorers"])
        call(automation.save_season, db, {**results, "teams": teams, "scorers": scorers}, "Automatiken", "ett test")
    return save


@pytest.fixture
def posts(call, db):
    """What is saved about every post, in the order that they are sent"""
    return lambda **query: call(db["social_posts"].find(query).sort("send_at", 1).to_list)


@pytest.fixture
def settings(call, db):
    """Change how the automation is set, and the rules of the templates"""
    def save(rules=None, **state):
        for template, rule in (rules or {}).items():
            call(social_queue.set_rule, db, TEMPLATES[template], rule)
        call(db["automations"].update_one, {"_id": "inlagg"}, {"$set": state}, True)
        call(content.content_changed, db)
    return save


@pytest.fixture
def check(call, db):
    """Somebody presses "Kontrollera igen", or six hours have passed"""
    return lambda: call(social_queue.check_accounts, db)


@pytest.fixture
def planned(call, db, clock):
    """A post about AIK that is sent in an hour, and that somebody has said yes to"""
    def add(key="eget.1", value="aik", **more):
        fields = {"approved_by": "Olga", "by": "Olga", **more}
        send_at = fields.pop("send_at", database.now_utc() + timedelta(hours=1))
        assert call(social_queue.add, db, key, TEMPLATES[fields.pop("template", "veckans-troja")], value, send_at, None)
        call(db["social_posts"].update_one, {"_id": key}, {"$set": fields})
    return add


# --- The texts ---

class TestTexts:

    @pytest.mark.parametrize("key", TEMPLATES)
    def test_every_choice(self, key):
        """Short enough for X, with an address at the end and no holes"""
        choices = TEMPLATES[key].choices()
        assert choices and len({choice.value for choice in choices}) == len(choices)
        for choice in choices:
            post = social.make(TEMPLATES[key], choice.value)
            assert social.length_on_x(post.text) <= LONGEST["x"], post.text
            assert post.text.endswith("\nfotbollsliv.com")
            for text in post.name, post.text, social.describe(post.picture):
                assert not any(hole in text for hole in ("None", "  ", "\n\n\n", "..", " .", "{"))

    @pytest.mark.parametrize("key, value, name, text", [
        ("ny-etta", "", "Ny etta: IK Sirius",
         "IK Sirius är etta av alla 148 lag i Supermaratontabellen.\n\n20 vinster och 4 oavgjorda i Allsvenskan har gett "
         "192,0 viktade poäng. Förra året var laget nummer 18."),
        ("rival", "fbk-karlstad.if-karlstad", "FBK Karlstad går om IF Karlstad",
         "FBK Karlstad har gått om IF Karlstad.\n\nFBK Karlstad är 31:a av 148 lag och IF Karlstad är 37:e. För ett år "
         "sedan var det IF Karlstad som låg före, 23:e mot 47:e."),
        ("raketen", "", "Raketen: Trelleborgs FF",
         "Trelleborgs FF har klättrat 91 platser på ett år, från 99 till 8. Inget annat lag i tabellen har klättrat så "
         "mycket.\n\n21 vinster, 6 oavgjorda och 3 förluster. 69 gjorda mål."),
        ("topp-fem", "", "Topp fem",
         "De fem bästa lagen av 148:\n\n1. IK Sirius (Allsvenskan) 192,0\n2. Hammarby IF (Allsvenskan) 183,0\n3. IFK "
         "Norrköping (Superettan) 170,0\n4. Djurgårdens IF (Allsvenskan) 165,0\n5. BK Häcken (Allsvenskan) 156,0"),
        ("skyttekungen", "", "Skyttekungen: Paulos Abraham",
         "Paulos Abraham i Hammarby IF är etta i skytteligan.\n\n18 mål i Allsvenskan gånger seriens vikt 3,0 blir 54,0. "
         "Så jämför vi målskyttar i olika serier."),
        ("veckans-troja", "aik", "Veckans tröja: AIK",
         "Veckans tröja: AIK, 14:e av 148 lag.\n\n11 vinster, 9 oavgjorda och 10 förluster i Allsvenskan. Ner 5 platser "
         "sedan 2025."),
        ("bast-i-lanet", "varmland", "Bäst i Värmland",
         "FBK Karlstad är bäst i Värmland, 31:a av 148 lag i hela landet.\n\n31. FBK Karlstad\n37. IF Karlstad\n"
         "143. IF Karlstad 2"),
        ("bast-i-lanet", "gotland", "Bäst på Gotland",
         "FC Gute är ensamt på Gotland, 109:e av 148 lag i hela landet.\n\n9 vinster, 6 oavgjorda och 11 förluster."),
    ])
    def test_what_they_say(self, key, value, name, text):
        post = social.make(TEMPLATES[key], value)
        assert (post.name, post.text) == (name, f"{text}\n\nVilket nummer har ditt lag?\nfotbollsliv.com")

    def test_one_of_each(self, change):
        """A vinst, not vinster"""
        change(AIK={"wins": 1, "draws": 1, "losses": 1})
        assert "1 vinst, 1 oavgjord och 1 förlust i Allsvenskan." in social.make(TEMPLATES["veckans-troja"], "aik").text

    def test_two_scorers_who_share_a_place(self, change):
        text = social.make(TEMPLATES["skyttekungen"], "christian-wagner-sandvikens-if").text
        assert text.startswith("Christian Wagner i Sandvikens IF är på delad 3:e plats i skytteligan.")
        change(Kristian_Lien={"goals": 18})
        assert " är delad etta i skytteligan." in social.make(TEMPLATES["skyttekungen"], "").text

    @pytest.mark.parametrize("text, length", [
        ("Åäö – ”hej”", 11), ("Grattis ⚽", 10), ("fotbollsliv.com", 23), ("Se https://fotbollsliv.com/lag/aik nu", 29),
        ("Slut.Komma igen", 15), ("https://x.eu/a", 23), ("bit.ly/abc", 23), ("Läs på fotbollsliv.com.", 31),
        ("(fotbollsliv.com/lag/aik)", 25), ("info@fotbollsliv.com", 20),
    ])
    def test_length_on_x(self, text, length):
        assert social.length_on_x(text) == length

    @pytest.mark.parametrize("text, length", [("Åäö – ”hej”", 11), ("Grattis 🎉", 10), ("En\n\ntvå", 9)])
    def test_length_on_instagram(self, text, length):
        assert social.length_on_instagram(text) == length

    def test_everybody_gets_a_turn(self):
        """Before somebody gets another one"""
        template, used = TEMPLATES["bast-i-lanet"], []
        for week in range(42):
            used.append(social.pick(template, used, str(week)))
        counties = {choice.value for choice in template.choices()}
        assert len(counties) == 21 and {*used[:21]} == {*used[21:]} == counties

    def test_a_grey_shirt_gets_no_turn(self):
        turns = {choice.value for choice in TEMPLATES["veckans-troja"].in_turn()}
        assert "aik" in turns and "taftea-ik" not in turns

    def test_when_the_season_has_just_started(self, play):
        """Nothing is said about a team that has not played, or about a county where somebody has not"""
        def about(key):
            return [choice.value for choice in TEMPLATES[key].choices()]
        play("fc-gute")
        assert content.default_season() == NEW_SEASON
        assert (about("veckans-troja"), about("bast-i-lanet"), about("topp-fem")) == (["fc-gute"], ["gotland"], [])
        for team_id in ("ik-sirius", "aik", "gais", "malmo-ff"):
            play(team_id)
        assert (about("topp-fem"), len(about("veckans-troja")), about("bast-i-lanet")) == (["alla"], 5, ["gotland"])
        assert "etta av 5 lag i Supermaratontabellen" in social.make(TEMPLATES["ny-etta"], "").text
        text = social.make(TEMPLATES["veckans-troja"], "aik").text  # It does not say how far the team has fallen
        assert text.split("\n\n")[1] == "1 vinst, 0 oavgjorda och 0 förluster i Allsvenskan."


# --- The pictures ---

class TestPictures:

    @pytest.mark.parametrize("key, size", [*((key, "small") for key in TEMPLATES), *(("rival", size) for size in CHANNELS)])
    def test_every_picture(self, api_client, key, size):
        picture = social.make(TEMPLATES[key], "").picture
        response = api_client.get(social.address(TEMPLATES[key], social.find(TEMPLATES[key], "").value, picture, size))
        assert (response.status_code, response.headers["content-type"]) == (200, "image/jpeg")
        assert "immutable" in response.headers["cache-control"]
        assert Image.open(io.BytesIO(response.content)).size == SIZES[size]

    def test_the_address_is_new_when_the_picture_is(self, api_client, change):
        picture = social.make(TEMPLATES["veckans-troja"], "aik").picture
        address = social.address(TEMPLATES["veckans-troja"], "aik", picture, "small")
        change(AIK={"wins": 30, "draws": 0, "losses": 0})
        assert social.make(TEMPLATES["veckans-troja"], "aik").picture["shirts"][0]["number"] == 1
        assert social.address(
            TEMPLATES["veckans-troja"], "aik", social.make(TEMPLATES["veckans-troja"], "aik").picture, "small") != address
        assert "max-age=300," in api_client.get(address).headers["cache-control"]  # It is not the same for ever

    @pytest.mark.parametrize("address", ["small/veckans-troja/nobody", "small/nothing/aik", "huge/veckans-troja/aik"])
    def test_what_does_not_exist(self, api_client, address):
        assert api_client.get(f"/api/social/{address}.jpg").status_code == 404


# --- What is planned ---

class TestPlan:

    def test_the_week_ahead(self, run, posts, clock):
        """Nothing about who has climbed until there are matches again, and never the same post twice"""
        assert run("inlagg")["summary"] == "Två nya inlägg är planerade."
        planned = posts()
        assert [(post["_id"], post["send_at"]) for post in planned] == [
            (f"veckans-troja.{NEW_SEASON}-15", MONDAY),
            (f"bast-i-lanet.{NEW_SEASON}-15", MONDAY + timedelta(days=3, hours=5))]
        run("inlagg")
        assert posts() == planned
        clock.move_to(MONDAY - timedelta(minutes=1))
        assert run("inlagg")["summary"] == "Inget att skicka."
        assert len(posts()) == 2
        clock.move_to(MONDAY)
        assert run("inlagg")["summary"].endswith("Ett nytt inlägg är planerat.")
        assert [post["_id"] for post in posts(status="planned")][-1] == f"veckans-troja.{NEW_SEASON}-16"
        assert len({post["value"] for post in posts(template="veckans-troja")}) == 2

    def test_when_matches_are_played(self, run, posts, change, clock):
        run("inlagg")
        change(IK_Sirius={"wins": 21})
        run("inlagg")
        assert {post["template"] for post in posts()} == {"veckans-troja", "topp-fem", "bast-i-lanet", "raketen"}
        clock.shift(timedelta(days=15))
        run("inlagg")
        latest = {post["template"] for post in posts() if post["send_at"] > database.now_utc()}
        assert latest == {"veckans-troja", "bast-i-lanet"}

    def test_a_template_that_is_off(self, run, posts, settings, planned, clock):
        """What is planned is skipped, but not what somebody has made"""
        run("inlagg")
        planned()
        settings(rules={"veckans-troja": "off"})
        assert [(post["by"], post["status"], post.get("reason")) for post in posts(template="veckans-troja")] == [
            ("Olga", "planned", None), (None, "skipped", "Mallen är avstängd")]
        clock.shift(timedelta(days=7))
        run("inlagg")
        assert len(posts(template="veckans-troja")) == 2

    @pytest.mark.parametrize("by", [None, "Olga"])
    def test_a_template_that_is_on_again(self, run, posts, settings, change, call, db, by):
        """Nothing is lost, and a yes is still a yes. What has happened in the table could not be planned again."""
        run("inlagg")
        change(IF_Karlstad={"wins": 17})
        run("inlagg")
        call(db["social_posts"].update_many, {}, {"$set": {"approved_by": by, "text": by and "Äntligen!"}})
        before = posts()
        assert {post["template"] for post in before} >= {"rival", "veckans-troja"}
        for rule in "off", "ask":
            settings(rules={"rival": rule, "veckans-troja": rule})
            run("inlagg")
        fields = "_id", "status", "value", "text", "approved_by"
        for old, new in zip(before, posts(), strict=True):
            assert [old[field] for field in fields] == [new[field] for field in fields]

    def test_a_template_that_is_on_again_too_late(self, run, posts, settings, clock):
        run("inlagg")
        settings(rules={"veckans-troja": "off"})
        clock.move_to(MONDAY)
        settings(rules={"veckans-troja": "auto"})
        assert [post["status"] for post in posts(template="veckans-troja")] == ["skipped"]

    def test_a_new_leader(self, run, posts, change):
        change(Hammarby_IF={"wins": 25})
        run("inlagg")
        assert posts(template="ny-etta") == []  # Nobody knows who it was before
        change(IK_Sirius={"wins": 30})
        run("inlagg")
        post, = posts(template="ny-etta")
        assert (post["_id"], post["send_at"].hour) == (f"ny-etta.{NEW_SEASON}-04.ik-sirius", 6)  # 08:00 in Sweden
        assert post["content"]["name"] == "Ny etta: IK Sirius"
        change(Hammarby_IF={"wins": 35})
        run("inlagg")
        change(IK_Sirius={"wins": 40})
        run("inlagg")  # One a month about the same team
        assert sorted(post["value"] for post in posts(template="ny-etta")) == ["hammarby-if", "ik-sirius"]

    def test_a_new_top_scorer(self, run, posts, change):
        run("inlagg")
        change(Kristian_Lien={"goals": 20})  # Without a match for his team it is a correction
        run("inlagg")
        assert posts(template="skyttekungen") == []
        change(Paulos_Abraham={"goals": 21}, Hammarby_IF={"wins": 20})
        run("inlagg")
        post, = posts(template="skyttekungen")
        assert post["value"] == "paulos-abraham-hammarby-if"

    def test_the_top_scorer_is_passed_before_the_post_is_sent(self, fake_buffer, run, posts, settings, change, clock):
        """A person can make a post about somebody who is second, but that is no news"""
        run("inlagg")
        settings(ask=False)
        change(Kristian_Lien={"goals": 20}, Djurgårdens_IF={"wins": 20})
        run("inlagg")
        change(Paulos_Abraham={"goals": 24}, Hammarby_IF={"wins": 20})
        run("inlagg")
        clock.shift(timedelta(days=1))
        run("inlagg")
        assert {post["value"]: (post["status"], post.get("reason")) for post in posts(template="skyttekungen")} == {
            "kristian-lien-djurgardens-if": ("skipped", "Stämmer inte längre"),
            "paulos-abraham-hammarby-if": ("sending", None)}
        assert " är 2:a i skytteligan." in social.make(TEMPLATES["skyttekungen"], "kristian-lien-djurgardens-if").text

    def test_a_team_that_passes_a_rival(self, run, posts, change):
        run("inlagg")
        change(IF_Karlstad={"wins": 17})
        run("inlagg")
        post, = posts(template="rival")
        assert (post["_id"], post["value"]) == (
            f"rival.{NEW_SEASON}-04.fbk-karlstad.if-karlstad", "if-karlstad.fbk-karlstad")
        assert "Tidigare låg FBK Karlstad före, 31:a mot 37:e." in post["content"]["text"]
        change(FBK_Karlstad={"wins": 20})  # And back again the same month
        run("inlagg")
        assert len(posts(template="rival")) == 1

    def test_two_rivals_a_week(self, run, posts, change, clock):
        """Otherwise it is too much of the same"""
        run("inlagg")
        for team, total in ("IF Karlstad", 1), ("AIK", 2), ("Gais", 2):
            change(**{team: {"wins": 40}})
            run("inlagg")
            assert len(posts(template="rival")) == total
        clock.shift(timedelta(days=8))
        change(IFK_Göteborg={"wins": 60})
        run("inlagg")
        assert len(posts(template="rival")) == 3

    def test_new_weights_are_no_news(self, run, posts, call, db, going_on):
        """The teams change places, but nobody has played"""
        run("inlagg")
        call(db["settings"].update_one, {"_id": "site"}, {"$set": {"multipliers": {"Superettan": 9.0}}}, True)
        call(content.content_changed, db)
        assert social.all_teams()[0]["division"] == "Superettan"
        run("inlagg")
        assert {post["template"] for post in posts()} == {"veckans-troja", "bast-i-lanet"}

    def test_a_new_season(self, run, posts):
        """Everybody starts from zero, so nobody has passed anybody"""
        run("inlagg")
        for team in content.current.results[NEW_SEASON]["teams"]:
            team["wins"] = 10
        content.current.__post_init__()
        assert content.default_season() == NEW_SEASON
        run("inlagg")
        assert {post["template"] for post in posts()} == {"veckans-troja", "bast-i-lanet"}


# --- What needs a yes ---

class TestApproval:

    @pytest.fixture
    def status(self, call, db):
        """What the panel says about a post"""
        def find(key="eget.1"):
            item, = call(social_queue.find_items, db, {"_id": key})
            return social_queue.status_of(item, call(automation.get_state, db, automation.JOBS["inlagg"]))[0]
        return find

    @pytest.mark.parametrize("ask, rule, by, expected", [
        (True, "auto", None, "Väntar på dig"),  # From the start
        (False, "auto", None, "Planerat"),
        (False, "ask", None, "Väntar på dig"),
        (True, "ask", "Olga", "Planerat"),
    ])
    def test_who_decides(self, fake_buffer, run, planned, settings, status, ask, rule, by, expected):
        run("inlagg")
        settings(ask=ask, rules={"veckans-troja": rule})
        planned(approved_by=by)
        assert status() == expected

    def test_the_question_comes_two_days_before(self, fake_buffer, run, planned, status, clock):
        run("inlagg")
        planned(approved_by=None, send_at=database.now_utc() + timedelta(days=3))
        assert status() == "Planerat"
        clock.shift(timedelta(days=1, minutes=1))
        assert status() == "Väntar på dig"

    def test_nobody_is_asked_about_what_cannot_be_sent(self, run, planned, status):
        """There is no account"""
        run("inlagg")
        planned(approved_by=None)
        assert status() == "Planerat"

    def test_new_numbers_after_somebody_wrote_a_text(self, fake_buffer, run, planned, status, change):
        run("inlagg")
        text = social.make(TEMPLATES["veckans-troja"], "aik").text
        planned(text="Äntligen AIK!", text_for=text)
        assert status() == "Planerat"
        change(AIK={"wins": 12})
        assert status() == "Väntar på dig"

    def test_it_is_not_true_any_more(self, fake_buffer, run, posts, change, status):
        run("inlagg")
        change(IF_Karlstad={"wins": 17})
        run("inlagg")
        key, = [post["_id"] for post in posts(template="rival")]
        assert status(key) == "Väntar på dig"
        change(FBK_Karlstad={"wins": 25})
        assert status(key) == "Stämmer inte längre"

    def test_a_yes_after_a_long_stop(self, fake_buffer, planned, clock, run, posts, call, db):
        """It is too old to be sent on its own, but a person can see when it should have been sent"""
        planned(approved_by=None)
        clock.shift(timedelta(days=3))
        item, = call(social_queue.find_items, db, {"_id": "eget.1"})
        assert call(social_queue.approve, db, item, "Olga")
        run("inlagg")
        assert posts(_id="eget.1")[0]["status"] == "sending" and len(fake_buffer.posts) == 2

    @pytest.mark.parametrize("value, moved", [("aik", "aik-fotboll"), ("aik.gais", "aik-fotboll.gais"), ("gais", "gais")])
    def test_a_team_gets_another_name(self, planned, posts, call, db, value, moved):
        """In the results, and then it has another address too"""
        planned(value="aik")
        call(db["social_posts"].update_one, {"_id": "eget.1"}, {"$set": {"value": value}})
        call(automation.same_team, db, "AIK", "AIK Fotboll", "Olga")
        assert (posts()[0]["value"], posts()[0]["approved_by"]) == (moved, "Olga")
        assert social.make(TEMPLATES["veckans-troja"], "aik-fotboll").name == "Veckans tröja: AIK Fotboll"


# --- On the way out ---

class TestSending:

    @pytest.fixture
    def later(self, tick, call, db):
        """What the run says when some time has passed"""
        def move(**time):
            assert tick(**time)["inlagg"] == "ok"
            return call(db["automations"].find_one, {"_id": "inlagg"})["last_run"]["summary"]
        return move

    @pytest.fixture
    def deliveries(self, posts):
        def find(key="eget.1"):
            post, = posts(_id=key)
            return post["status"], {channel: delivery["status"] for channel, delivery in post["deliveries"].items()}
        return find

    @pytest.fixture
    def meanwhile(self, monkeypatch, db):
        """Something happens to the post when the run has read it, and before it decides anything"""
        def do(changes):
            async def change_and_decide(db, item, *others):
                await db["social_posts"].update_one({"_id": item.key}, {"$set": changes})
                return await decide(db, item, *others)
            decide = social_queue.why_not
            monkeypatch.setattr(social_queue, "why_not", change_and_decide)
            return lambda: monkeypatch.setattr(social_queue, "why_not", decide)
        return do

    @pytest.fixture
    def item(self, call, db):
        """The post as it is now, like when somebody opens the page"""
        return lambda: call(social_queue.find_items, db, {"_id": "eget.1"})[0]

    @pytest.fixture
    def decisions(self, fake_buffer, check, db):
        """What a person can do in the panel at any moment, and what can happen to an account"""
        def choose(account):
            return lambda: social_queue.choose_accounts(db, {"instagram": account})

        def rule(rule):
            return lambda: social_queue.set_rule(db, TEMPLATES["veckans-troja"], rule)

        async def always_ask():
            await db["automations"].update_one({"_id": "inlagg"}, {"$set": {"ask": True}})

        async def stop(is_on=False):
            await db["settings"].update_one({"_id": "site"}, {"$set": {"paused": not is_on}}, upsert=True)

        async def skip():
            item, = await social_queue.find_items(db, {"_id": "eget.1"})
            await social_queue.drop_waiting(db, item, "Olga sa nej")

        async def new_table():
            await automation.ask(db, automation.only_results(content.current.results[PLAYED_SEASON]), ["Ett lag är borta."])

        async def lose_the_account():
            fake_buffer.instagram["isDisconnected"] = True
            await social_queue.check_accounts(db)

        fake_buffer.organizations["organization"].append(
            fake_buffer.instagram | {"id": "ig2", "serviceId": "other", "name": "annat"})
        check()
        return {"off": rule("off"), "ask first": rule("ask"), "always ask": always_ask, "stop": stop, "skip": skip,
                "start": lambda: stop(True), "a new table": new_table, "nobody": choose("inget"),
                "another account": choose("other"), "a broken account": lose_the_account}

    def test_the_whole_way(self, fake_buffer, planned, later, deliveries, posts, call, db):
        planned(channels=[*CHANNELS])
        assert later(minutes=50) == "Två nya inlägg är planerade."
        assert fake_buffer.posts == []
        done = later(minutes=10, microseconds=123)  # A database only keeps the first three decimals of a second
        assert done == "Veckans tröja: AIK skickas till Instagram, Story och X."
        assert deliveries() == ("sending", dict.fromkeys(CHANNELS, "checking"))
        assert [each["id"] for each in posts(_id="eget.1")[0]["deliveries"].values()] == ["post-1", "post-2", "post-3"]
        assert later(minutes=10) == "Inget att skicka."
        assert deliveries() == ("sent", dict.fromkeys(CHANNELS, "sent"))
        later(minutes=10)
        feed, story, x = fake_buffer.posts
        sizes = [Image.open(io.BytesIO(picture)).size for picture in fake_buffer.pictures]
        assert sizes == [SIZES[channel] for channel in CHANNELS]
        assert feed["metadata"] == {"instagram": {"type": "post", "shouldShareToFeed": True}}
        assert story["metadata"] == {"instagram": {"type": "story", "shouldShareToFeed": False}}
        assert (feed["channelId"], x["channelId"], "metadata" in x) == ("ig", "x", False)
        assert feed["text"] == x["text"] == social.make(TEMPLATES["veckans-troja"], "aik").text
        assert x["assets"][0]["image"] == {"id": "picture-3", "metadata": {
            "altText": "Veckans tröja. Tröja: AIK 14. 14:e av 148 lag."}}
        assert posts(_id="eget.1")[0]["deliveries"]["x"]["link"] == "https://example.com/post-3"
        changes = [change["text"] for change in call(db["changes"].find({}).to_list)]
        assert changes == ["Skickade inlägget Veckans tröja: AIK"]

    def test_the_list_of_runs(self, planned, fake_buffer, later, call, db):
        """Only the runs that did something, or it would be 144 lines a day"""
        planned()
        for _ in range(8):
            later(minutes=10)
        runs = call(db["runs"].find({"job": "inlagg"}).to_list)
        assert [run["summary"] for run in runs] == [
            "Två nya inlägg är planerade.", "Veckans tröja: AIK skickas till Instagram och X."]

    def test_the_numbers_are_from_when_it_is_sent(self, fake_buffer, planned, later, change, posts):
        planned()
        change(AIK={"wins": 13})
        later(hours=1)
        assert "13 vinster" in fake_buffer.posts[0]["text"]
        change(AIK={"wins": 14})
        assert "13 vinster" in posts(_id="eget.1")[0]["content"]["text"]  # And after that it is as it was

    def test_two_at_the_same_time(self, fake_buffer, planned, later, db, deliveries):
        """The lock of the job could have been too old. Then the mark on the post is what counts."""
        async def the_other_one():
            fake_buffer.problems = {}
            await social_queue.send(db, await automation.get_state(db, automation.JOBS["inlagg"]), database.now_utc())
        fake_buffer.problems["upload"] = the_other_one
        planned(channels=["x"])
        later(hours=1)
        assert (len(fake_buffer.pictures), len(fake_buffer.posts)) == (2, 1)
        later(minutes=10)
        assert deliveries() == ("sent", {"x": "sent"})

    def test_the_answer_gets_lost(self, fake_buffer, planned, later, deliveries):
        """It is looked for, and never sent again"""
        fake_buffer.problems["createPost"] = NO_ANSWER
        planned()
        later(hours=1)
        assert len(fake_buffer.posts) == 2
        later(minutes=10)
        assert deliveries() == ("sent", {"instagram": "sent", "x": "sent"})
        assert len(fake_buffer.posts) == 2

    def test_nobody_knows_how_it_went(self, fake_buffer, planned, later, deliveries, posts):
        fake_buffer.problems = {"createPost": NO_ANSWER, "posts": NO_ANSWER}
        planned(channels=["x"])
        later(hours=1)
        later(minutes=50)
        assert deliveries() == ("sending", {"x": "checking"})
        later(minutes=20)
        assert deliveries() == ("sending", {"x": "failed"})
        assert posts(_id="eget.1")[0]["deliveries"]["x"]["error"] == (
            "Det går inte att se om det kom ut. Titta på X innan du skickar igen.")

    @pytest.mark.parametrize("decision", ["another account", "nobody", "a broken account"])
    def test_another_account_when_we_look(self, fake_buffer, planned, later, deliveries, call, decisions, decision):
        """The post is where it was sent"""
        planned(channels=["instagram"])
        later(hours=1)
        call(decisions[decision])
        later(minutes=10)
        assert deliveries() == ("sent", {"instagram": "sent"})
        assert [post["channelId"] for post in fake_buffer.posts] == ["ig"]

    @pytest.mark.parametrize("part, problem", [
        ("upload", NO_ANSWER),
        ("createPost", httpx.Response(429, text="Too many")),
        ("createPost", httpx.Response(200, json={"errors": [{"extensions": {"code": "RATE_LIMIT_EXCEEDED"}}]})),
    ])
    def test_it_works_later(self, fake_buffer, planned, later, deliveries, part, problem):
        planned(channels=["x"])
        fake_buffer.problems[part] = problem
        for _ in range(8):
            later(minutes=10)
        assert fake_buffer.posts == []
        fake_buffer.problems = {}
        later(minutes=10)
        later(minutes=10)
        assert deliveries() == ("sent", {"x": "sent"})
        assert len(fake_buffer.posts) == 1

    def test_it_does_not_work_for_an_hour(self, fake_buffer, planned, later, deliveries, posts):
        """Then somebody has to say if it is too late"""
        fake_buffer.problems["upload"] = httpx.Response(429, text="Too many")
        planned(channels=["x"])
        later(hours=1)
        later(hours=1)
        assert deliveries() == ("sending", {"x": "waiting"})
        later(minutes=10)
        assert posts(_id="eget.1")[0]["deliveries"]["x"]["error"] == "Det gick inte att skicka det i tid."

    @pytest.mark.parametrize("decision, error, reason", [
        ("off", None, "Mallen är avstängd"), ("skip", None, "Olga sa nej"), ("nobody", None, "Det kom aldrig ut"),
        *((each, "Det kom inte iväg direkt, och nu behövs ditt ja.", None)
          for each in ("ask first", "always ask", "a new table")),
    ])
    def test_somebody_decides_while_it_waits(self, fake_buffer, settings, planned, later, posts, item, call, decisions,
                                             decision, error, reason):
        """Buffer could not take it at once, so nobody has seen it yet"""
        settings(ask=False)
        planned(by=None, approved_by=None, channels=["instagram"])
        fake_buffer.problems["createPost"] = httpx.Response(429, text="Too many")
        later(hours=1)
        call(decisions[decision])
        fake_buffer.problems = {}
        later(minutes=10)
        assert fake_buffer.posts == []
        assert item().failed == ({"instagram": error} if error else {})
        assert posts(_id="eget.1")[0].get("reason") == reason

    @pytest.mark.parametrize("decision, sent", [
        *((each, []) for each in ("off", "skip", "nobody", "ask first", "always ask", "stop", "a broken account")),
        ("another account", ["ig2"]),
    ])
    def test_somebody_decides_during_the_upload(self, fake_buffer, settings, planned, later, tick, decisions, decision,
                                                sent):
        """That takes some seconds, and nobody has seen it yet"""
        settings(ask=False)
        planned(by=None, approved_by=None, channels=["instagram"])
        fake_buffer.problems["upload"] = decisions[decision]
        later(hours=1)
        assert fake_buffer.posts == [] and len(fake_buffer.pictures) == 1
        fake_buffer.problems = {}
        tick(minutes=10)
        assert [post["channelId"] for post in fake_buffer.posts] == sent

    def test_somebody_decides_while_buffer_answers(self, fake_buffer, settings, planned, later, item, decisions):
        """Buffer could not take it, but at that moment it was not waiting, so there was nothing to stop"""
        async def switch_off():
            await decisions["off"]()
            raise NO_CONTACT
        settings(ask=False)
        planned(by=None, approved_by=None, channels=["instagram"])
        fake_buffer.problems["createPost"] = switch_off
        later(hours=1)
        assert item().waiting == ["instagram"]
        fake_buffer.problems, fake_buffer.posts = {}, []
        later(minutes=10)
        assert fake_buffer.posts == [] and [*item().failed] == ["instagram"]

    def test_a_template_is_switched_off_halfway(self, fake_buffer, settings, planned, later, deliveries, decisions):
        """Instagram has got it, but X does not get it"""
        settings(ask=False)
        planned(by=None, approved_by=None)
        fake_buffer.problems["createPost"] = decisions["off"]
        later(hours=1)
        later(minutes=10)
        assert deliveries() == ("sent", {"instagram": "sent", "x": "dropped"})
        assert len(fake_buffer.posts) == 1

    @pytest.mark.parametrize("is_skipped", [True, False])
    def test_it_stops_halfway(self, fake_buffer, planned, tick, later, deliveries, call, decisions, is_skipped):
        """The rest is sent when it is on again, if nobody says no"""
        planned()
        fake_buffer.problems["createPost"] = decisions["stop"]
        later(hours=1)
        assert deliveries() == ("sending", {"instagram": "checking", "x": "waiting"})
        assert tick(minutes=30) == {}
        if is_skipped:
            call(decisions["skip"])
        fake_buffer.problems = {}
        call(decisions["start"])
        later(minutes=10)
        later(minutes=10)
        assert deliveries() == ("sent", {"instagram": "sent", "x": "dropped" if is_skipped else "sent"})
        assert len(fake_buffer.posts) == (1 if is_skipped else 2)

    def test_a_no_when_it_has_gone_already(self, fake_buffer, planned, later, deliveries, item, call, db):
        """Somebody has had the page open since it was still waiting"""
        fake_buffer.problems["createPost"] = httpx.Response(429, text="Too many")
        planned()
        later(hours=1)
        old = item()
        fake_buffer.problems = {}
        later(minutes=10)
        assert old.waiting == ["instagram", "x"] and call(social_queue.drop_waiting, db, old, "Olga sa nej") == []
        later(minutes=10)
        assert deliveries() == ("sent", {"instagram": "sent", "x": "sent"})

    def test_a_run_takes_too_long(self, fake_buffer, planned, tick, later, deliveries, monkeypatch):
        """It was only the picture, so it can be done again"""
        fake_buffer.problems["upload"] = lambda: asyncio.sleep(60)
        planned(channels=["x"])
        with monkeypatch.context() as limits:
            limits.setattr(automation, "MAX_SECONDS", 2)
            assert tick(hours=1)["inlagg"] == "failed"
        assert deliveries() == ("sending", {"x": "waiting"}) and len(fake_buffer.pictures) == 1
        fake_buffer.problems = {}
        later(minutes=10)
        later(minutes=10)
        assert deliveries() == ("sent", {"x": "sent"}) and len(fake_buffer.posts) == 1

    def test_a_picture_that_cannot_be_drawn(self, fake_buffer, planned, later, deliveries, item, monkeypatch):
        """The others do not have to wait for it"""
        def draw(picture, size):
            if picture["shirts"][0]["name"] == "AIK":
                raise ValueError("No such pattern")
            return b"picture"
        monkeypatch.setattr("social_pictures.as_jpeg", draw)
        planned(send_at=database.now_utc())
        planned("eget.2", "gais")
        later(hours=1)
        assert item().failed["x"] == (
            "Något gick fel på sajten. Kopiera den här texten till Claude: ValueError('No such pattern')")
        assert deliveries("eget.2") == ("sending", {"instagram": "checking", "x": "checking"})

    @pytest.mark.parametrize("part, answer, status", [
        ("upload", [], "waiting"), ("createPost", {"data": {"createPost": "?"}}, "checking"),
        ("posts", {"data": {"posts": {"edges": None}}}, "checking"), ("posts", {"data": {"posts": "?"}}, "checking"),
    ])
    def test_an_answer_that_makes_no_sense(self, fake_buffer, planned, later, deliveries, part, answer, status):
        """If it can be out it is looked for, and the others do not have to wait"""
        fake_buffer.problems[part] = httpx.Response(200, json=answer)
        for key in "eget.1", "eget.2":
            planned(key, channels=["x"])
        later(hours=1)
        if part == "posts":
            later(minutes=10)
        assert [deliveries(key) for key in ("eget.1", "eget.2")] == [("sending", {"x": status})] * 2

    def test_a_warning(self, fake_buffer, planned, later, deliveries):
        """It has worked anyway"""
        fake_buffer.problems["createPost"] = httpx.Response(200, json={
            "data": {"createPost": {"__typename": "PostActionSuccess", "post": {"id": "post-1"}}},
            "errors": [{"message": "Something is old", "extensions": {"code": "UNEXPECTED"}}]})
        planned(channels=["x"])
        later(hours=1)
        assert deliveries() == ("sending", {"x": "checking"})

    @pytest.mark.parametrize("kind", ["UnexpectedError", "RestProxyError", "SomethingNew"])
    def test_an_error_that_can_mean_anything(self, fake_buffer, planned, later, deliveries, kind):
        """The post is there, so nobody is asked to send it once more"""
        async def answer():
            fake_buffer.problems["createPost"] = httpx.Response(200, json={
                "data": {"createPost": {"__typename": kind, "message": "Something went wrong"}}})
        planned(channels=["x"])
        fake_buffer.problems["upload"] = answer
        fake_buffer.posts.append({"id": "post-1", "channelId": "x", "status": "sent", "error": None,
                                  "text": social.make(TEMPLATES["veckans-troja"], "aik").text})
        later(hours=1)
        assert deliveries() == ("sending", {"x": "checking"})
        later(minutes=10)
        assert deliveries() == ("sent", {"x": "sent"})

    @pytest.mark.parametrize("problem, error", [
        (httpx.Response(200, json={"data": {"createPost": {
            "__typename": "InvalidInputError", "message": "The text is too long"}}}), "The text is too long"),
        (httpx.Response(200, json={"errors": [{"message": "No such channel", "extensions": {"code": "NOT_FOUND"}}]}),
         "No such channel"),
        (httpx.Response(200, json={"errors": [{"message": "?", "extensions": {"code": "INSUFFICIENT_SCOPE"}}]}),
         social_queue.WRONG_KEY),
        (httpx.Response(400, json={"errors": [{"message": "Unknown field"}]}),
         '400 {"errors":[{"message":"Unknown field"}]}'),
    ])
    def test_buffer_says_no(self, fake_buffer, planned, later, deliveries, posts, item, call, db, problem, error):
        """A person decides if it is sent again"""
        fake_buffer.problems["createPost"] = problem
        planned(channels=["x"])
        later(hours=1)
        assert deliveries() == ("sending", {"x": "failed"})
        assert posts(_id="eget.1")[0]["deliveries"]["x"]["error"] == error
        later(minutes=10)
        assert deliveries() == ("sending", {"x": "failed"})
        fake_buffer.problems = {}
        assert [call(social_queue.try_again, db, each, "x", True, "Olga") for each in (item(), item())] == [True, False]
        later(minutes=10)
        later(minutes=10)
        assert deliveries() == ("sent", {"x": "sent"})
        assert len(fake_buffer.posts) == 1

    @pytest.mark.parametrize("channels, expected", [
        (["instagram"], ("skipped", {"instagram": "dropped"})),
        (["instagram", "x"], ("sent", {"instagram": "dropped", "x": "sent"})),
    ])
    def test_it_stops_at_instagram(self, fake_buffer, planned, later, deliveries, posts, item, call, db, channels, expected):
        """Buffer got it, but Instagram did not want it. Then nobody wants to try again."""
        planned(channels=channels)
        later(hours=1)
        fake_buffer.posts[0] |= {"status": "error", "error": {"message": "Instagram did not take it"}}
        later(minutes=10)
        assert item().failed == {"instagram": "Instagram did not take it"}
        sent_at = posts(_id="eget.1")[0]["sent_at"]
        call(social_queue.try_again, db, item(), "instagram", False, "Olga")
        assert deliveries() == expected
        post, = posts(_id="eget.1")
        assert (post["sent_at"], post.get("reason")) == (sent_at, "Det kom aldrig ut" if len(channels) == 1 else None)

    @pytest.mark.parametrize("hours, status", [(20, "checking"), (50, "failed")])
    def test_a_yes_during_a_stop(self, fake_buffer, planned, tick, later, deliveries, item, call, db, decisions, hours,
                                 status):
        """The yes is still good the next day, but not for ever"""
        fake_buffer.problems["createPost"] = httpx.Response(200, json={
            "data": {"createPost": {"__typename": "LimitReachedError", "message": "No room"}}})
        planned(channels=["x"])
        later(hours=1)
        fake_buffer.problems = {}
        call(decisions["stop"])
        assert call(social_queue.try_again, db, item(), "x", True, "Olga")
        assert tick(hours=hours) == {}
        call(decisions["start"])
        later(minutes=10)
        assert deliveries() == ("sending", {"x": status})

    @pytest.mark.parametrize("answer, error", [
        (httpx.Response(413, json={"error": "The file is too large"}), "The file is too large"),
        (httpx.Response(415, text="Unsupported"), "415 Unsupported"),
    ])
    def test_buffer_does_not_want_the_picture(self, fake_buffer, planned, later, posts, answer, error):
        fake_buffer.problems["upload"] = answer
        planned(channels=["x"])
        later(hours=1)
        delivery = posts(_id="eget.1")[0]["deliveries"]["x"]
        assert (delivery["status"], delivery["error"]) == ("failed", error)

    def test_one_of_the_accounts_does_not_work(self, fake_buffer, planned, later, deliveries, check):
        """The other one does not have to wait"""
        fake_buffer.instagram["isDisconnected"] = True
        check()
        planned()
        assert later(hours=1).startswith("Veckans tröja: AIK skickas till X.")
        assert deliveries() == ("sending", {"instagram": "dropped", "x": "checking"})
        later(minutes=10)
        assert deliveries() == ("sent", {"instagram": "dropped", "x": "sent"})

    def test_no_account_works(self, fake_buffer, planned, later, posts, change, check):
        """The post waits with what the table says, so that it can be sent when an account works"""
        fake_buffer.instagram["isDisconnected"] = True
        check()
        for key in "eget.1", "eget.2":
            planned(key, channels=["instagram"], send_at=database.now_utc() + timedelta(hours=1 if key == "eget.1" else 30))
        later(hours=40)
        assert [post["status"] for post in posts(by="Olga")] == ["planned", "planned"]
        change(AIK={"wins": 13})
        later(hours=10)
        assert [(post["status"], post.get("reason")) for post in posts(by="Olga")] == [
            ("skipped", "Kontot fungerade inte"), ("planned", None)]
        fake_buffer.instagram["isDisconnected"] = False
        later(hours=6)
        later(minutes=10)
        assert posts(_id="eget.2")[0]["status"] == "sent"
        assert ["13 vinster" in post["text"] for post in fake_buffer.posts] == [True]

    @pytest.mark.parametrize("changes, sent", [
        ({"text": "Heja AIK!"}, 2), ({"channels": ["x"]}, 1), ({"send_at": MONDAY}, 0), ({"approved_by": None}, 0),
        ({"value": "gais"}, 2),
    ])
    def test_somebody_changes_it_during_a_run(self, fake_buffer, planned, later, posts, meanwhile, changes, sent):
        """What they have saved is not lost, and it is what is sent in the next run"""
        planned(text_for=social.make(TEMPLATES["veckans-troja"], "aik").text)
        done = meanwhile(changes)
        assert "skickas till" not in later(hours=1)
        assert fake_buffer.posts == []
        assert posts(_id="eget.1")[0].items() >= {"status": "planned", **changes}.items()
        done()
        later(minutes=10)
        assert len(fake_buffer.posts) == sent

    @pytest.mark.parametrize("collection, key, changes", [
        ("settings", "site", {"paused": True}), ("automations", "inlagg", {"on": False}),
    ])
    def test_somebody_stops_it_during_a_run(self, fake_buffer, planned, later, call, db, collection, key, changes):
        """One has gone already, but not the next one"""
        async def stop():
            await db[collection].update_one({"_id": key}, {"$set": changes}, upsert=True)
        fake_buffer.problems["createPost"] = stop
        planned()
        later(hours=1)
        assert len(fake_buffer.posts) == 1

    @pytest.mark.parametrize("by", [None, "Olga"])
    def test_a_template_is_closed_during_a_run(self, fake_buffer, settings, planned, later, posts, call, db, by):
        """The rule can be older than the post"""
        later()
        settings(ask=False)
        planned(by=by)
        call(db["settings"].update_one, {"_id": "site"}, {"$set": {"social.veckans-troja": "off"}}, True)
        later(hours=1)
        assert len(fake_buffer.posts) == (2 if by else 0)
        assert posts(_id="eget.1")[0].get("reason") == (None if by else "Mallen är avstängd")

    def test_a_template_that_is_gone(self, fake_buffer, planned, later, call, db):
        """There can be old posts from it"""
        planned()
        call(db["social_posts"].update_one, {"_id": "eget.1"}, {"$set": {"template": "borta"}})
        later(hours=1)
        assert fake_buffer.posts == []

    def test_the_emergency_stop(self, fake_buffer, planned, tick, run, call, db, later):
        planned()
        call(db["settings"].update_one, {"_id": "site"}, {"$set": {"paused": True}}, True)
        assert tick(hours=1) == {}
        assert run("inlagg")["summary"].startswith("Automatiken är stoppad, så inget skickas.")  # After "Kör nu"
        assert fake_buffer.posts == []
        call(db["settings"].update_one, {"_id": "site"}, {"$set": {"paused": False}})
        later(minutes=10)
        assert len(fake_buffer.posts) == 2

    def test_run_it_when_it_is_off(self, fake_buffer, planned, run, settings, clock):
        """After "Kör nu" too"""
        planned()
        settings(on=False)
        clock.shift(timedelta(hours=1))
        assert run("inlagg")["summary"].startswith("Automatiken är stoppad, så inget skickas.")
        assert fake_buffer.posts == []

    def test_nobody_says_yes_in_time(self, fake_buffer, planned, later, posts):
        planned(approved_by=None)
        later(hours=47)
        assert posts(_id="eget.1")[0]["status"] == "planned"
        assert later(hours=3).startswith("Veckans tröja: AIK skickades inte. Ingen sa ja i tid.")
        assert posts(_id="eget.1")[0]["status"] == "skipped"

    def test_nothing_has_run_for_two_days(self, fake_buffer, planned, later, posts):
        planned()
        assert later(hours=50).startswith("Veckans tröja: AIK skickades inte. Tiden hade gått ut.")
        assert posts(_id="eget.1")[0]["status"] == "skipped"

    def test_without_an_account(self, planned, later, posts):
        """Nothing piles up, so nothing old is sent when somebody connects one"""
        planned()
        assert later(hours=1).startswith("Veckans tröja: AIK skickades inte. Instagram och X var inte kopplade.")
        assert posts(_id="eget.1")[0]["status"] == "skipped"

    def test_what_is_not_true_is_not_sent(self, fake_buffer, settings, later, change, posts):
        later()
        settings(ask=False, rules={"rival": "auto"})
        change(IF_Karlstad={"wins": 17})
        later(minutes=10)
        change(FBK_Karlstad={"wins": 25})
        later(hours=14)
        post, = posts(template="rival")
        assert (post["status"], post["reason"]) == ("skipped", "Stämmer inte längre")
        assert not any("Karlstad" in post["text"] for post in fake_buffer.posts)

    def test_a_new_table_waits_for_an_answer(self, fake_buffer, settings, planned, later, call, db):
        """The numbers can be old, so nothing is sent on its own until it is answered"""
        settings(ask=False)
        planned("eget.1", approved_by=None)
        planned("eget.2", "gais")
        call(automation.ask, db, automation.only_results(content.current.results[PLAYED_SEASON]), ["Ett lag är borta."])
        later(hours=1)
        assert {post["text"].partition(",")[0] for post in fake_buffer.posts} == {"Veckans tröja: Gais"}
        question = call(db["approvals"].find_one, {"status": "waiting"})
        call(automation.decide, db, question["_id"], False, "Olga")
        later(minutes=10)
        assert {post["text"].partition(",")[0] for post in fake_buffer.posts} == {
            "Veckans tröja: Gais", "Veckans tröja: AIK"}

    def test_the_same_picture_as_last_time(self, fake_buffer, settings, planned, later, posts):
        """The top five can be the same for weeks. Somebody who really wants it can say yes."""
        settings(ask=False)
        for number, by in enumerate(["Olga", None, "Olga"]):
            planned(f"eget.{number}", "alla", template="topp-fem", approved_by=by,
                    send_at=database.now_utc() + timedelta(minutes=30))
            later(minutes=30)
            later(minutes=10)
        assert [post["status"] for post in posts(template="topp-fem")] == ["sent", "skipped", "sent"]
        assert posts(_id="eget.1")[0]["reason"] == "Samma bild som förra gången"

    def test_old_ones_that_were_never_sent(self, planned, later, run, posts, clock):
        planned()
        later(hours=1)
        clock.shift(timedelta(days=59))
        run("stadning")
        assert posts(_id="eget.1")
        clock.shift(timedelta(days=2))
        run("stadning")
        assert not posts(_id="eget.1")


# --- The accounts ---

class TestAccounts:

    @pytest.fixture
    def state(self, call, db):
        return lambda: call(automation.get_state, db, automation.JOBS["inlagg"])

    @pytest.fixture
    def names(self, state):
        """The accounts that are used"""
        return lambda: {service: account["name"] for service, account in social_queue.accounts_in(state()).items()}

    def test_a_person_chooses(self, new_buffer, run, planned, clock, state, names, call, db):
        """Somebody else can have accounts at Buffer too, so nothing is sent before that"""
        planned()
        clock.shift(timedelta(hours=1))
        run("inlagg")
        assert [each["name"] for each in state()["found"]["x"]] == ["fotbollsliv_se"]
        assert names() == {} and new_buffer.posts == []
        chosen = {"instagram": "on-instagram", "x": "inget"}
        assert call(social_queue.choose_accounts, db, chosen) == ["Instagram (fotbollsliv)"]
        run("inlagg")
        assert names() == {"instagram": "fotbollsliv"} and len(new_buffer.posts) == 1

    def test_no_other_account_takes_over(self, fake_buffer, check, state, names):
        """Not when ours is gone, and not when somebody shares theirs"""
        private = fake_buffer.x | {"id": "x2", "serviceId": "somebody", "name": "privat"}
        customer = fake_buffer.instagram | {"id": "ig2", "serviceId": "customer", "name": "kund"}
        fake_buffer.organizations = {"customer": [customer], "organization": [fake_buffer.instagram, private]}
        check()
        assert names() == {"instagram": "fotbollsliv"}
        assert "Kontot finns inte längre hos Buffer." in state()["accounts"]["x"]["problem"]
        assert [each["name"] for each in social_queue.list_accounts(state())[1]["choices"]] == ["privat", "fotbollsliv_se"]

    def test_the_same_account_is_connected_again(self, fake_buffer, check, names, state):
        """Then Buffer calls it something else, but it is still the same one on X"""
        fake_buffer.organizations["organization"] = [fake_buffer.x | {"id": "new", "name": "fotbollsliv_2027"}]
        check()
        assert names() == {"x": "fotbollsliv_2027"} and state()["accounts"]["x"]["id"] == "new"

    def test_an_account_in_two_organizations(self, new_buffer, check, state):
        """The one that works is used"""
        new_buffer.organizations = {"old": [new_buffer.x | {"id": "old", "isDisconnected": True}], "new": [new_buffer.x]}
        check()
        assert [(each["id"], each["organization"]) for each in state()["found"]["x"]] == [("x", "new")]

    def test_a_personal_account(self, fake_buffer, check, state, names):
        """Instagram does not let others post there"""
        fake_buffer.instagram["type"] = "profile"
        check()
        assert "Kontot är personligt." in state()["accounts"]["instagram"]["problem"]
        assert names() == {"x": "fotbollsliv_se"}

    def test_every_sixth_hour(self, fake_buffer, run, clock, names):
        """A free key gets 1,000 answers in 30 days"""
        fake_buffer.x["isLocked"] = True
        clock.shift(timedelta(hours=5, minutes=50))
        run("inlagg")
        assert [*names()] == ["instagram", "x"]
        clock.shift(timedelta(minutes=10))
        run("inlagg")
        assert [*names()] == ["instagram"]
        fake_buffer.asked.clear()
        for _ in range(24 * 6):  # Also when something is wrong
            clock.shift(timedelta(minutes=10))
            run("inlagg")
        assert fake_buffer.asked == ["account", "channels"] * 4

    @pytest.mark.parametrize("answer, problem", [
        (httpx.Response(401, text="Unauthorized"), social_queue.WRONG_KEY),
        (httpx.Response(200, json={"errors": [{"message": "No", "extensions": {"code": "UNAUTHORIZED"}}]}),
         social_queue.WRONG_KEY),
        (httpx.Response(429, text="Too many"), social_queue.TOO_MANY),
    ])
    def test_the_key_does_not_work(self, fake_buffer, planned, run, clock, state, names, answer, problem):
        """Nothing is sent, and it looks again every hour"""
        fake_buffer.problems["account"] = answer
        clock.shift(timedelta(hours=6))
        assert run("inlagg")["status"] == "ok"
        assert (social_queue.problem_with_buffer(state()), names()) == (problem, {})
        planned(send_at=database.now_utc())
        fake_buffer.problems = {}
        run("inlagg")
        assert fake_buffer.posts == []
        clock.shift(timedelta(hours=1))
        run("inlagg")
        assert social_queue.problem_with_buffer(state()) == "" and len(fake_buffer.posts) == 2

    def test_somebody_chooses_during_the_check(self, fake_buffer, check, names, state, db):
        """Their choice is what counts"""
        fake_buffer.problems["channels"] = lambda: social_queue.choose_accounts(db, {"instagram": "inget"})
        check()
        assert names() == {"x": "fotbollsliv_se"} and state()["accounts"]["instagram"] is None

    @pytest.mark.parametrize("problem, wait", [
        (NO_CONTACT, timedelta(minutes=10)), (NO_ANSWER, timedelta(hours=6)),
        (httpx.Response(200, json={"data": {"account": "?"}}), timedelta(hours=6)),
    ])
    def test_buffer_is_down(self, fake_buffer, planned, run, clock, names, problem, wait):
        """What we know is good enough. It costs nothing to ask again if Buffer never got the question."""
        fake_buffer.problems["account"] = problem
        clock.shift(timedelta(hours=6))
        planned(send_at=database.now_utc())
        assert run("inlagg")["status"] == "ok"
        assert [*names()] == ["instagram", "x"] and len(fake_buffer.posts) == 2
        fake_buffer.problems = {}
        fake_buffer.asked.clear()
        clock.shift(wait - timedelta(minutes=1))
        run("inlagg")
        assert "account" not in fake_buffer.asked or problem is NO_CONTACT
        clock.shift(timedelta(minutes=1))
        run("inlagg")
        assert "account" in fake_buffer.asked

    def test_without_a_key(self, run, call, db):
        """Then nobody asks Buffer about anything"""
        run("inlagg")
        assert "accounts_checked_at" not in call(db["automations"].find_one, {"_id": "inlagg"})
