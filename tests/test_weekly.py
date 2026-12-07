"""weekly.py: the parts of Claude's weekly posts that code decides."""

from __future__ import annotations

import json
from datetime import date

import telegram as tg
import weekly


def test_the_stem_limit_is_what_a_telegram_button_carries():
    """weekly.py restates the limit (it runs before pip install), so this is
    what keeps the copy honest."""
    longest = max(len(p) for p in tg.PREFIXES)
    assert weekly.STEM_LIMIT == tg.CALLBACK_LIMIT - longest


def test_a_long_term_still_names_a_file_a_button_can_carry(tmp_path, monkeypatch):
    """2026-10-18: the first reference was named "2026-10-18-reference-" plus
    a 40-character slug, and review.yml refused its 65-byte button. A term
    behind "glossary-" overruns the same way."""
    posts = tmp_path / "posts"
    posts.mkdir()
    (posts / "2026-10-13-the-drop.json").write_text(json.dumps({
        "post_type": "drop", "hook": "H", "source_url": "https://x.org",
        "attribution": "A", "peer_reviewed": True, "published_at": "2026-10-13"}))
    monkeypatch.setattr(weekly, "REPO_ROOT", tmp_path)
    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps({
        "post_type": "term", "domain": "d", "colorway": "signal", "hook": "H",
        "term": "Reinforcement learning from human feedback, explained",
        "definition": "D", "example": "E", "the_catch": "C",
        "example_post": "2026-10-13-the-drop", "caption": "C?",
        "keywords": [], "hashtags": [], "alt_text": "T"}))
    assert weekly.finish("glossary", draft, date(2026, 10, 20), posts) == 0
    [written] = posts.glob("2026-10-20-*.json")
    assert len(written.stem.encode()) <= weekly.STEM_LIMIT


INCIDENT_DRAFT = {
    "post_type": "incident", "domain": "cloud", "colorway": "bloom",
    "hook": "H", "what_broke": "W",
    "timeline": ["09:14 UTC: Requests failed.", "10:02 UTC: Traffic recovered."],
    "root_cause": "R", "the_fix": "F", "the_catch": "C", "caption": "C?",
    "keywords": [], "hashtags": [], "alt_text": "T",
    # typed by the writer, and overwritten: credit is never the model's
    "attribution": "Somebody", "source_url": "https://elsewhere.example",
}

MENU = [{"url": "https://www.githubstatus.com/incidents/abc",
         "title": "Incident with Webhooks and Actions",
         "date": "2026-11-08", "publisher": "GitHub"}]


def test_a_recent_incident_carries_the_feed_entrys_credit(tmp_path, monkeypatch):
    """2026-11-09: the owner turned down Knight Capital (2012) — Sunday's
    incident should be recent. A recent pick's credit is the feed entry's,
    copied by code, like every other weekly credit."""
    posts = tmp_path / "posts"
    posts.mkdir()
    monkeypatch.setattr(weekly, "REPO_ROOT", tmp_path)
    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps({**INCIDENT_DRAFT, "source_pick": MENU[0]["url"]}))
    assert weekly.finish("incident", draft, date(2026, 11, 9), posts, MENU) == 0
    [written] = posts.glob("2026-11-09-incident-*.json")
    post = json.loads(written.read_text())
    assert post["source_url"] == MENU[0]["url"]
    assert post["attribution"] == ("GitHub, “Incident with Webhooks and "
                                   "Actions”, 8 Nov 2026")
    assert post["incident_report"] is True and post["peer_reviewed"] is False
    assert "source_pick" not in post


def test_an_incident_picked_from_outside_the_menu_is_refused(tmp_path):
    posts = tmp_path / "posts"
    posts.mkdir()
    post = {**INCIDENT_DRAFT, "source_pick": "https://news.example/outage"}
    assert any("source_pick" in p
               for p in weekly.problems("incident", post, posts, menu=MENU))


def test_a_status_pages_state_is_not_part_of_the_credit():
    """2026-11-09: the first recent incident was credited as Google Cloud,
    "RESOLVED: Multiple services were experiencing issues…" — the page's
    state when it was read, not the incident's title."""
    assert weekly.incident_title(
        "RESOLVED: Multiple services were experiencing issues in the "
        "europe-west2 region.") == ("Multiple services were experiencing "
                                    "issues in the europe-west2 region.")
    assert weekly.incident_title("Incident: Trouble connecting\n to Slack") == \
        "Trouble connecting to Slack"
    assert weekly.incident_title("GitHub availability report: September 2026") \
        == "GitHub availability report: September 2026"


def test_a_draft_over_the_word_budget_goes_back_to_the_writer(tmp_path):
    """2026-11-09: a 26-word root_cause (limit 25) was filed, and review.yml's
    auto-fix then refused the fact-check's fix to another field because the
    post was still over budget — the false line reached the chat."""
    posts = tmp_path / "posts"
    posts.mkdir()
    post = {**INCIDENT_DRAFT, "source_pick": MENU[0]["url"],
            "root_cause": " ".join(["word"] * 26)}
    assert any("root_cause is 26 words" in p
               for p in weekly.problems("incident", post, posts, menu=MENU))


def test_a_feed_of_only_incidents_is_shortlisted_without_the_keywords():
    """2026-11-11: Fly.io's infra log is all post-mortems, but its titles say
    what broke, not "post-mortem" — 3 of its last 6 matched the keywords.
    A status page without the flag still needs them."""
    title = ("Managed Postgres control plane in IAD went read-only after "
             "etcd hit its space quota")
    assert not weekly.POSTMORTEM_RE.search(title)
    assert weekly.reads_like_postmortem({"all_incidents": True}, title)
    assert not weekly.reads_like_postmortem({"name": "Slack Status"},
                                            "Degraded performance")
    assert weekly.reads_like_postmortem({}, "Incident Report: Oct 21 attack")


def test_older_run_posts_still_stand_in_behind_a_fresh_post(tmp_path):
    """2026-11-15: the one fresh AI post was a Gemini privacy Drop with no
    weights, and the run posts were listed only when nothing fresh was left,
    so the writer had nothing it could build on and the run failed."""
    for stem, post_type in (("2026-11-11-privacy-drop", "drop"),
                            ("2026-10-07-old-run", "run")):
        (tmp_path / f"{stem}.json").write_text(json.dumps({
            "post_type": post_type, "beat": "ai", "hook": "H",
            "source_url": f"https://x.org/{stem}", "published_at": stem[:10]}))
    refs = [ref for ref, _ in weekly.sources(date(2026, 11, 15), tmp_path)]
    assert refs == ["2026-11-11-privacy-drop", "2026-10-07-old-run"]


def test_an_incident_fills_a_reference_sunday(tmp_path):
    # 2026-11-29: no candidate had downloadable weights, so weekly.yml wrote
    # the incident in the reference's place; the reference's later firings
    # must find Sunday filled instead of failing again.
    sunday = date(2026, 11, 29)
    assert weekly.scheduled(sunday) == "reference"
    (tmp_path / "2026-11-29-incident-x.json").write_text(
        json.dumps({"post_type": "incident"}))
    assert weekly.due(weekly.KINDS["reference"], sunday, tmp_path)


def test_a_guide_is_built_on_an_offered_post_with_its_steps_from_the_maker(tmp_path):
    # 2026-11-29: the guide's first draft rule. A pick outside the menu, a
    # step list too short to follow, and steps with no maker's page are the
    # three ways a guide goes out unchecked.
    (tmp_path / "2026-11-27-a-tool.json").write_text(json.dumps(
        {"post_type": "drop", "published_at": "2026-11-27",
         "source_url": "https://example.com/tool", "hook": "A free tool"}))
    today = date(2026, 11, 29)
    assert [r for r, _ in weekly.guide_sources(today, tmp_path)] == ["2026-11-27-a-tool"]
    good = {"source_post": "2026-11-27-a-tool",
            "steps": ["Open it.", "Tap Start.", "Turn on Block."],
            "steps_source": "https://example.com/help"}
    assert weekly.guide_problems(good, tmp_path, today) == []
    bad = {"source_post": "2026-11-01-elsewhere", "steps": ["Open it."],
           "steps_source": "the README"}
    assert len(weekly.guide_problems(bad, tmp_path, today)) == 3


def test_the_kit_joins_sunday_without_moving_the_first_guide():
    # 2026-12-07: a fourth Sunday kind changes every week's turn. The first
    # guide had been promised for 2026-12-13, so the rotation was checked to
    # keep it, with the first kit the Sunday after.
    assert weekly.scheduled(date(2026, 12, 13)) == "guide"
    assert weekly.scheduled(date(2026, 12, 20)) == "kit"


def test_a_kit_credits_each_tool_and_never_repeats_one(tmp_path):
    # 2026-12-07: the kit's first draft rule. A tool with no "Free:" line,
    # no maker or no page, or one an earlier kit already used, is how a kit
    # goes out unchecked or the same every month. The fixture era-kit.json
    # is no earlier kit: only dated files are.
    def tool(name, url):
        return {"tool": f"{name}: Does a thing. Free: all of it.",
                "attribution": name, "source_url": url}
    (tmp_path / "2026-12-20-kit-accounts.json").write_text(json.dumps(
        {"post_type": "kit", "hook": "Accounts",
         "tools": [tool("A", "https://a.org/")]}))
    (tmp_path / "era-kit.json").write_text(json.dumps(
        {"post_type": "kit", "tools": [tool("B", "https://b.org/")]}))
    good = {"tools": [tool("B", "https://b.org/"), tool("C", "https://c.org/"),
                      tool("D", "https://d.org/")]}
    assert weekly.kit_problems(good, tmp_path) == []
    bad = {"tools": [tool("A", "https://A.org/"),
                     {"tool": "C: Does a thing.", "attribution": "C",
                      "source_url": "https://c.org/"},
                     {"tool": "D: Does it. Free: all.", "source_url": "d.org"}]}
    assert len(weekly.kit_problems(bad, tmp_path)) == 4


def test_a_breakdown_skips_a_source_that_refuses_the_writer(tmp_path, monkeypatch):
    """2026-12-04: the newest Drop came from Tech Xplore, which answered 403
    to every fetch; the writer wrote nothing and a re-run would have picked
    the same Drop. The brief skips it, and finish credits what it chose."""
    for stem, url in (("2026-12-04-storage", "https://techxplore.com/a"),
                      ("2026-12-03-gguf", "https://malspark.com/b")):
        (tmp_path / f"{stem}.json").write_text(json.dumps({
            "post_type": "drop", "beat": "security", "hook": "H",
            "source_url": url, "published_at": stem[:10]}))
    monkeypatch.setattr(weekly, "readable", lambda url: "techxplore" not in url)
    menu = tmp_path / "menu.json"
    assert "2026-12-03-gguf" in weekly.brief("breakdown", tmp_path, menu=menu)
    stem, _ = weekly.built_from("breakdown", {}, tmp_path,
                                weekly.read_menu(menu))
    assert stem == "2026-12-03-gguf"
