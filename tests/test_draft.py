"""
draft.py — the paper-resolution half.

Every test here is a post-mortem. The module's own comments name the dates
and the posts that went wrong; these are those cases, frozen so the next
change to a heuristic has to walk past them.

Nothing touches the network: resolve_paper's only I/O is fetch_crossref, and
each test hands it the records it would have fetched.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

import draft
import papers
import render


@pytest.fixture
def crossref(monkeypatch):
    """Stand in for Crossref, and record what was asked for.

    `works` maps DOI -> the record the API would return; anything else 404s,
    which is the case a page full of dead DOIs exercises.
    """
    def install(works: dict[str, dict]):
        asked: list[str] = []

        def fake(doi: str):
            asked.append(doi)
            work = works.get(doi)
            return (work, None) if work else (None, f"no record for {doi}")

        monkeypatch.setattr(papers, "fetch_crossref", fake)
        return asked

    return install


def work(doi, *, title="A title", authors=("Qin", "Wu"), journal="Nature",
         year=2026, abstract="<jats:p>An abstract.</jats:p>", type="journal-article"):
    """A Crossref record in the shape paper_facts reads."""
    return {
        "DOI": doi,
        "title": [title],
        "author": [{"family": a} for a in authors],
        "container-title": [journal] if journal else [],
        "issued": {"date-parts": [[year]]},
        "abstract": abstract,
        "type": type,
    }


# --------------------------------------------------------------- DOI scraping

def test_doi_is_trimmed_of_the_query_string_it_was_scraped_with():
    """.../10.1038/d41586-026-02895-6?format=refman 404s at Crossref.

    The comment on DOI_RE is explicit that this silently degraded a draft to
    coverage-only, because the 404 looks like an ordinary dead DOI.
    """
    page = '<a href="https://doi.org/10.1038/s41586-026-10968-9?format=refman">cite</a>'
    named, mentioned = papers.doi_candidates(page)
    assert "10.1038/s41586-026-10968-9" in named + mentioned


def test_trailing_sentence_punctuation_is_not_part_of_the_doi():
    page = "Journal reference: doi:10.1234/abcd.5678."
    named, _ = papers.doi_candidates(page)
    assert named == ["10.1234/abcd.5678"]


def test_the_meta_tag_outranks_a_doi_further_down_the_page():
    page = ('<meta name="citation_doi" content="10.1111/first">'
            '<p>See also 10.2222/second</p>')
    named, mentioned = papers.doi_candidates(page)
    assert named[0] == "10.1111/first"
    assert "10.2222/second" in mentioned


def test_a_weak_cue_does_not_reach_a_footnote_a_page_away():
    """openai.com/index/gpt-6-astra, 2026-10-07: the word "citation" in the
    markup, and one DOI 135k characters later — footnote 7, a musicology
    dataset the model was evaluated on. It was named as the paper, and the
    draft credited its authors for OpenAI's launch."""
    footnote = "10.1145/3625135.3625155"
    page = ('<div data-x="citation"></div>' + "<p>launch copy</p>" * 20000
            + f'<li>7. Gotham et al. <a href="https://doi.org/{footnote}">x</a></li>')
    named, mentioned = papers.doi_candidates(page)
    assert named == []
    assert footnote in mentioned


def test_a_weak_cue_still_names_the_doi_right_after_it():
    page = '<p>Citation: Smith et al. (2026). <a href="https://doi.org/10.1234/near">x</a></p>'
    named, _ = papers.doi_candidates(page)
    assert named == ["10.1234/near"]


# ------------------------------------------------------------ what is coverage

def test_nature_news_is_coverage_though_crossref_files_it_under_nature():
    """Springer Nature mints d-prefixed DOIs for editorial content.

    Nothing about the record's shape separates it from a paper — same venue,
    same type — so the identifier is the only tell.
    """
    news = papers.paper_facts(work("10.1038/d41586-026-02895-6", journal="Nature"))
    paper = papers.paper_facts(work("10.1038/s41586-026-10968-9", journal="Nature"))
    assert papers.is_coverage(news)
    assert not papers.is_coverage(paper)


@pytest.mark.parametrize("venue", ["Physics World", "New Scientist",
                                   "Scientific American"])
def test_named_magazines_are_coverage_even_carrying_an_abstract(venue):
    """Physics World deposits an abstract for every article, which would
    otherwise wave it through as the primary source."""
    assert papers.is_coverage(papers.paper_facts(work("10.1088/x", journal=venue)))


def test_a_matching_title_is_evidence_a_record_is_the_work():
    """2026-09-18: a rule that rejected a record sharing the ingested
    headline threw away the paper on the paper's own page, and credited the
    slides to Wegst et al. (2014) — the first thing its reference list cited.
    """
    facts = papers.paper_facts(work("10.1038/s41586-026-10968-9", journal="Nature",
                                   abstract=""))
    assert not papers.is_coverage(facts)


# ------------------------------------------------------------- resolve_paper

def test_a_named_doi_is_taken_at_its_word(crossref):
    crossref({"10.1126/paper": work("10.1126/paper", journal="Science Advances")})
    facts, warning = papers.resolve_paper(
        '<meta name="citation_doi" content="10.1126/paper">')
    assert warning is None
    assert facts["doi"] == "10.1126/paper"


def test_a_mentioned_doi_older_than_the_story_is_not_the_paper(crossref):
    """2026-09-10: a Research Briefing whose only DOIs were its references
    was about to credit Building and Environment (2012) on a 2026 story."""
    crossref({"10.1016/old": work("10.1016/old", year=2012,
                                  journal="Building and Environment")})
    facts, warning = papers.resolve_paper("<p>see 10.1016/old</p>")
    assert facts is None
    assert "older than the story" in warning


def test_the_coverage_doi_leads_to_the_paper_it_cites(crossref):
    """A news story's Crossref record lists what it covers, and that is
    reachable even when the page itself is paywalled."""
    news = work("10.1038/d41586-026-02895-6", journal="Nature")
    news["reference"] = [{"DOI": "10.1038/s41586-026-10968-9"}]
    crossref({news["DOI"]: news,
              "10.1038/s41586-026-10968-9": work("10.1038/s41586-026-10968-9")})
    facts, warning = papers.resolve_paper(
        '<meta name="citation_doi" content="10.1038/d41586-026-02895-6">')
    assert warning is None
    assert facts["doi"] == "10.1038/s41586-026-10968-9"


def test_a_page_with_its_own_reference_list_is_the_work(crossref):
    """2026-09-28: rohanbansal.com/qorl, the author's own write-up, credited
    Leis et al. (2015) — the first "doi:" in its references. A year test
    alone would have credited the 2026 arXiv preprint further down."""
    refs = [("10.14778/leis", 2015), ("10.14778/revisited", 2025),
            ("10.1145/ibaraki", 1984), ("10.48550/arXiv.2603.07267", 2026)]
    crossref({doi: work(doi, year=year) for doi, year in refs})
    page = "<h2>References</h2>" + "".join(
        f"<p>Someone. A title ({year}). doi:{doi}</p>" for doi, year in refs)
    facts, warning = papers.resolve_paper(page)
    assert facts is None
    assert "reference list" in warning


def test_a_specific_cue_still_names_the_paper_among_references(crossref):
    """Coverage that says "Journal reference:" is not a bibliography just
    because the page also carries other DOIs."""
    crossref({"10.1126/paper": work("10.1126/paper")})
    page = ("<p>Journal reference: doi:10.1126/paper</p>"
            + "".join(f"<p>doi:10.9999/ref{i}</p>" for i in range(5)))
    facts, warning = papers.resolve_paper(page)
    assert warning is None
    assert facts["doi"] == "10.1126/paper"


def test_a_page_with_no_doi_says_so_rather_than_guessing(crossref):
    crossref({})
    facts, warning = papers.resolve_paper("<p>No identifiers here.</p>")
    assert facts is None
    assert "no DOI on the page" in warning


def test_the_crossref_budget_is_not_exceeded(crossref):
    """MAX_CROSSREF_LOOKUPS guards a 15-minute job against a long
    reference list."""
    page = " ".join(f"10.1234/ref{i}" for i in range(40))
    asked = crossref({})
    papers.resolve_paper(page)
    assert len(asked) <= papers.MAX_CROSSREF_LOOKUPS


# ------------------------------------------------------------------ attribution

def test_an_explicit_first_sequence_marker_beats_array_order():
    record = work("10.1/x", authors=())
    record["author"] = [{"family": "Senior"},
                        {"family": "Lead", "sequence": "first"}]
    assert papers.paper_facts(record)["authors"][0] == "Lead"


@pytest.mark.parametrize("authors,expected", [
    (("Solo",), "Solo, Nature (2026)"),
    (("One", "Two"), "One and Two, Nature (2026)"),
    (("One", "Two", "Three"), "One et al., Nature (2026)"),
])
def test_citation_shape(authors, expected):
    assert papers.citation(papers.paper_facts(work("10.1/x", authors=authors))) == expected


def test_a_collaboration_author_list_does_not_overflow_the_prompt():
    """2026-10-02: an ATLAS paper's ~3000 authors pushed the draft past
    Groq's free 8000 tokens-per-minute cap, and daily drafted nothing."""
    names = tuple(f"Author{i}" for i in range(3000))
    facts = papers.paper_facts(work("10.1/x", authors=names))
    facts["abstract"] = "Entanglement between Z bosons."
    text = papers.source_text(facts, "coverage", "")
    assert "Author0" in text and "Author2999" not in text
    assert len(text) < 2000
    assert papers.citation(facts) == "Author0 et al., Nature (2026)"


def test_a_preprint_carries_its_server_where_a_journal_would_be():
    """'Surname et al. (2026)' with no venue reads like an unfinished
    citation."""
    record = work("10.1101/x", journal=None, type="posted-content")
    record["institution"] = [{"name": "bioRxiv"}]
    facts = papers.paper_facts(record)
    assert facts["is_preprint"]
    assert "bioRxiv" in papers.citation(facts)


# --- the Signal: five sources in one prompt -------------------------------
#
# A roundup moves attribution, source_url and peer_reviewed onto each item,
# so everything draft.py owns in code it now has to own five times over. The
# index into the prompt is the only thing relating a claim to its credit.

def pick(url, paper=None, row=1):
    return {"row": row, "article": "text", "paper": paper,
            "item": {"url": url, "source": "example.org", "title": "A story",
                     "summary": "A summary.", "score": 8}}


def reply(n, **over):
    return {"domain": "This week", "colorway": "orbit",
            "hook": f"{n} results you missed", "caption": "Which one?",
            "keywords": ["science"], "hashtags": ["#science"],
            "alt_text": "A roundup of results.",
            "items": [{"claim": f"Result {i}.", "attribution": f"Model {i}"}
                      for i in range(1, n + 1)]} | over


PAPER = {"doi": "10.1000/real", "authors": ["Alvarez", "Bo", "Chen"],
         "journal": "Nature", "year": "2026", "is_preprint": False,
         "abstract": "", "title": "The real paper"}


def test_crossref_overrides_the_models_credit_per_item():
    """The same override a Drop gets, applied to the item rather than the
    post — coverage quotes whoever gave the interview."""
    post = draft.validate_signal(
        reply(1), [pick("https://example.org/a", PAPER)])
    assert post["items"][0]["attribution"] == "Alvarez et al., Nature (2026)"
    assert post["items"][0]["doi"] == "10.1000/real"


def test_a_preprint_host_forces_one_items_flag_down_and_not_the_others():
    """§7.2 is a per-claim rule. One arXiv link among four journal papers
    labels one slide, not all five and not none."""
    post = draft.validate_signal(
        reply(2), [pick("https://arxiv.org/abs/2609.00001"),
                   pick("https://example.org/b", PAPER, row=2)])
    assert [i["peer_reviewed"] for i in post["items"]] == [False, True]


def test_a_reply_of_the_wrong_length_is_refused_not_zipped():
    """Order is the only link between a claim and its credit. Zipping a
    short reply against the picks would put someone else's name under a
    result on a public slide."""
    with pytest.raises(SystemExit, match="2 sources went in and 1 came back"):
        draft.validate_signal(reply(1), [pick("https://example.org/a", PAPER),
                                         pick("https://example.org/b", PAPER)])


def test_an_item_nothing_can_label_is_a_stop():
    """No DOI and not a preprint host means nothing in code knows, and the
    model is not allowed to decide this one."""
    with pytest.raises(SystemExit, match="Nothing could settle peer_reviewed"):
        draft.validate_signal(reply(1), [pick("https://example.org/a")])


def test_a_signals_items_register_in_the_duplicate_guard(tmp_path,
                                                         monkeypatch):
    """covered_papers read only the top level, where a Signal keeps nothing.
    Five stories went into a roundup that the next --signal run could not
    see, and would have picked straight back out of the queue."""
    monkeypatch.setattr(draft, "POSTS_DIR", tmp_path)
    (tmp_path / "2026-09-20-signal-week-38.json").write_text(json.dumps({
        "post_type": "signal", "hook": "h", "alt_text": "a",
        "items": [{"claim": "c", "attribution": "Alvarez et al., Nature (2026)",
                   "source_url": "https://example.org/a", "doi": "10.1000/real",
                   "peer_reviewed": True}]}))

    seen = draft.covered_papers()
    assert draft.already_covered(PAPER, "https://elsewhere.test/x", seen)
    assert draft.already_covered(None, "https://example.org/a", seen)


# ---------------------------------------------------------- tech first
# September 2026 shipped almost no AI while 777 tech candidates sat above
# the threshold, because pick_row took the single highest score and AI
# items average two points lower. The account is tech-first; science fills.

HEADER = ["url", "title", "summary", "source", "topic",
          "published", "fetched_at", "status", "score", "notes", "beat"]
COL = {name: i for i, name in enumerate(HEADER)}


def sheet_row(title: str, score: float, topic: str = "general",
              beat: str = "", status: str = "queued",
              age_days: float = 1, published: str | None = None,
              source: str = "src") -> list[str]:
    when = (datetime.now(timezone.utc) - timedelta(days=age_days)).isoformat()
    return [f"https://x/{title}", title, "", source, topic,
            when if published is None else published, "",
            status, str(score), "", beat]


def test_a_tech_row_beats_a_higher_scoring_science_row():
    rows = [HEADER, sheet_row("fossil", 9.0, beat="science"),
            sheet_row("agents", 8.0, beat="ai")]
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "agents"


def test_a_row_scored_before_beats_existed_falls_back_to_its_feed():
    rows = [HEADER, sheet_row("fossil", 9.0, topic="biology"),
            sheet_row("chip", 7.5, topic="tech")]
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "chip"


def test_the_beat_outranks_the_feed_topic():
    """A tech feed's battery story is science; Phys.org's AI story is not."""
    rows = [HEADER, sheet_row("battery", 9.0, topic="tech", beat="science"),
            sheet_row("llm", 7.5, topic="general", beat="ai")]
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "llm"


def test_science_is_taken_when_nothing_tech_is_queued():
    rows = [HEADER, sheet_row("fossil", 9.0, beat="science"),
            sheet_row("agents", 9.5, beat="ai", status="drafted")]
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "fossil"


def test_quantum_and_space_wait_for_the_priority_beats():
    """2026-10-17: the owner made them secondary — technology, but second."""
    rows = [HEADER, sheet_row("rocket", 9.5, beat="space"),
            sheet_row("browser", 8.0, beat="software"),
            sheet_row("fossil", 9.9, beat="science")]
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "browser"
    rows[2][COL["status"]] = "drafted"
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "rocket"


def test_a_car_recall_waits_for_the_priority_beats():
    """2026-12-04: a Ford recall (engineering), a construction loader and a
    graphite process were drafted in one week; the owner turned all three
    down as off-topic."""
    rows = [HEADER, sheet_row("ford-recall", 9.5, beat="engineering"),
            sheet_row("loader", 9.0, beat="robotics"),
            sheet_row("gemini-mac", 8.0, beat="ai")]
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "gemini-mac"
    rows[3][COL["status"]] = "drafted"
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "ford-recall"


def test_a_secondary_feed_waits_whatever_its_beat(monkeypatch):
    """2026-12-04: Tech Xplore's press releases, arXiv papers and Show HN
    repositories are read, but a Drop takes them last."""
    monkeypatch.setattr(draft, "SECONDARY_SOURCES", frozenset({"Tech Xplore"}))
    rows = [HEADER, sheet_row("storage-ai", 9.5, beat="computing",
                              source="Tech Xplore"),
            sheet_row("chrome-fix", 8.0, beat="security", source="Ars Technica"),
            sheet_row("rocket", 9.9, beat="space")]
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "chrome-fix"
    rows[2][COL["status"]] = "drafted"
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "rocket"     # both secondary: the score decides


def test_a_tie_goes_to_the_newest_row():
    """2026-10-02: eight tech rows tied at 8.75 and the oldest was drafted."""
    rows = [HEADER, sheet_row("september", 8.75, beat="computing"),
            sheet_row("this-week", 8.75, beat="computing")]
    n, item = draft.pick_row(rows, COL, None)
    assert (n, item["title"]) == (3, "this-week")


def test_a_signal_takes_at_most_two_items_from_one_site(monkeypatch):
    """2026-10-31: the Signal's four items were all apple.com pages about one
    launch event, because the walk ranks by score alone."""
    from types import SimpleNamespace
    rows = [HEADER]
    for title, score, site in [("macbook", 9.5, "www.apple.com"),
                               ("imac", 9.4, "www.apple.com"),
                               ("m6", 9.3, "www.apple.com"),
                               ("display", 9.2, "www.apple.com"),
                               ("chrome-fix", 8.0, "www.bleepingcomputer.com"),
                               ("free-tool", 7.5, "github.com")]:
        row = sheet_row(title, score, beat="computing")
        row[COL["url"]] = f"https://{site}/{title}"
        rows.append(row)
    monkeypatch.setattr(draft, "fetch_article", lambda url: ("text", "", None))
    monkeypatch.setattr(draft, "resolve_paper", lambda page: (None, None))
    args = SimpleNamespace(evergreen=None, url=None, row=None, run=False,
                           dry_run=True)

    taken = [c["item"]["title"]
             for c in draft.settled_candidates(args, rows, COL, None, {}, 4)]
    assert taken == ["macbook", "imac", "chrome-fix", "free-tool"]


def test_a_tie_goes_to_the_stronger_axes_before_the_newer_row():
    """2026-11-16: 36 of the top 45 fresh rows sat at 9.00, where the lift
    hides the axes, and the newest of them — usually the latest security
    item — was the pick whatever its axes said."""
    strong = sheet_row("free-app", 9.0, beat="ai")
    strong[COL["notes"]] = "n8 v8 e9 s8 r9 · free open-source app"
    weak = sheet_row("end-of-support", 9.0, beat="software")
    weak[COL["notes"]] = "n2 v2 e8 s2 r9 · end of support notice"
    n, item = draft.pick_row([HEADER, strong, weak], COL, None)
    assert (n, item["title"]) == (2, "free-app")


def test_a_drop_passes_over_the_last_drops_beat():
    """2026-11-06 to 11-16: five Drops in a row were security, because the
    pick took the top score and remembered nothing it had posted."""
    rows = [HEADER, sheet_row("another-breach", 10.0, beat="security"),
            sheet_row("free-tool", 8.0, beat="ai")]
    _, item = draft.pick_row(rows, COL, None, avoid=frozenset({"security"}))
    assert item["title"] == "free-tool"


def test_a_drop_repeats_the_beat_when_nothing_else_is_queued():
    rows = [HEADER, sheet_row("another-breach", 10.0, beat="security")]
    _, item = draft.pick_row(rows, COL, None, avoid=frozenset({"security"}))
    assert item["title"] == "another-breach"


def test_a_row_named_by_hand_ignores_the_beat_to_avoid():
    rows = [HEADER, sheet_row("another-breach", 10.0, beat="security"),
            sheet_row("free-tool", 8.0, beat="ai")]
    _, item = draft.pick_row(rows, COL, 2, avoid=frozenset({"security"}))
    assert item["title"] == "another-breach"


def test_the_beats_to_avoid_are_the_last_two_drops(tmp_path, monkeypatch):
    """A Signal or a by-hand post between Drops is not a Drop, a run post is
    Wednesday's Drop, and posts/era.json is a fixture: by filename it sorted
    last and was read as the newest Drop."""
    for name, post in [("2026-11-11-a", {"post_type": "drop", "beat": "ai"}),
                       ("2026-11-12-b", {"post_type": "run", "beat": "security"}),
                       ("2026-11-13-c", {"post_type": "breakdown", "beat": "space"}),
                       ("2026-11-14-d", {"post_type": "signal"}),
                       ("2026-11-15-e", {"post_type": "drop", "beat": "Computing"}),
                       ("era", {"post_type": "drop", "beat": "engineering"})]:
        (tmp_path / f"{name}.json").write_text(json.dumps(post))
    monkeypatch.setattr(draft, "POSTS_DIR", tmp_path)
    assert draft.recent_drop_beats() == {"computing", "security"}


def test_a_signal_prefers_beats_it_does_not_have_twice(monkeypatch):
    """Weeks 45 and 46: each Signal was five security items, from three
    sites, so the per-site cap never noticed."""
    from types import SimpleNamespace
    rows = [HEADER]
    for title, score, beat in [("patch-1", 10.0, "security"),
                               ("patch-2", 9.9, "security"),
                               ("patch-3", 9.8, "security"),
                               ("free-tool", 8.0, "ai"),
                               ("patch-4", 9.7, "security")]:
        row = sheet_row(title, score, beat=beat)
        row[COL["url"]] = f"https://site-{title}.example/{title}"
        rows.append(row)
    monkeypatch.setattr(draft, "fetch_article", lambda url: ("text", "", None))
    monkeypatch.setattr(draft, "resolve_paper", lambda page: (None, None))
    args = SimpleNamespace(evergreen=None, url=None, row=None, run=False,
                           dry_run=True)

    taken = [c["item"]["title"]
             for c in draft.settled_candidates(args, rows, COL, None, {}, 4)]
    assert taken == ["patch-1", "patch-2", "free-tool", "patch-3"]


# ---------------------------------------------------------- the editor
# 2026-11-20: 218 of 280 fresh queued rows were lifted by relevance and 228
# sat at 8 or above, so the Drop was settled by the tie-break, not by which
# story mattered. One call now ranks the finalists side by side.

def editor_queue(monkeypatch, reply):
    from types import SimpleNamespace
    rows = [HEADER]
    for title, score in [("minor-patch", 10.0), ("big-scam", 9.0),
                         ("spec-sheet", 9.5)]:
        row = sheet_row(title, score, beat="security")
        row[COL["url"]] = f"https://site-{title}.example/{title}"
        rows.append(row)
    monkeypatch.setattr(draft, "fetch_article", lambda url: ("text", "", None))
    monkeypatch.setattr(draft, "resolve_paper", lambda page: (None, None))
    monkeypatch.setattr(draft, "recent_drop_beats", lambda: frozenset())
    calls = []

    def generate(prompt, key, model, temperature=0.2):
        calls.append(prompt)
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(draft.llm, "generate", generate)
    args = SimpleNamespace(evergreen=None, url=None, row=None, run=False,
                           dry_run=True)
    picks = list(draft.settled_candidates(args, rows, COL, None, {}, 1,
                                          editor=("key", "model")))
    return picks, calls


def test_the_editor_picks_over_the_top_score(monkeypatch):
    # Score order is minor-patch (1), spec-sheet (2), big-scam (3).
    picks, calls = editor_queue(monkeypatch, json.dumps(
        {"ranking": [3, 1, 2], "why": {"3": "Readers will get this text."}}))
    assert len(calls) == 1
    item = picks[0]["item"]
    assert item["title"] == "big-scam"
    assert item["picked_because"] == "Readers will get this text."


def test_a_failed_editor_leaves_the_score_in_charge(monkeypatch):
    picks, _ = editor_queue(monkeypatch, RuntimeError("503"))
    assert picks[0]["item"]["title"] == "minor-patch"
    assert "picked_because" not in picks[0]["item"]


def test_a_malformed_editor_reply_leaves_the_score_in_charge(monkeypatch):
    picks, _ = editor_queue(monkeypatch, "I would pick the scam story.")
    assert picks[0]["item"]["title"] == "minor-patch"


def test_the_editor_ranking_drops_bad_numbers_and_keeps_every_item():
    ranked, why = draft.editor_ranking(json.dumps(
        {"ranking": [9, "2", 2, "x"], "why": {"2": " ok ", "7": "no"}}), 3)
    assert ranked == [2, 1, 3]
    assert why == {2: "ok"}
    with pytest.raises(ValueError):
        draft.editor_ranking(json.dumps({"ranking": [0, 4]}), 3)


def test_the_finalists_are_not_all_one_beat():
    """2026-11-20: all eight finalists were security items at 10."""
    pool = [(10.0, n, sheet_row(f"flaw-{n}", 10.0, beat="security"))
            for n in range(2, 10)]
    pool += [(8.0, 10, sheet_row("model", 8.0, beat="ai")),
             (7.5, 11, sheet_row("tool", 7.5, beat="software"))]
    picked = draft.finalists(pool, COL, count=5, per_beat=3)
    assert [c[1] for c in picked] == [2, 3, 4, 10, 11]
    # Too few other beats to fill it: the cap gives way, in score order.
    picked = draft.finalists(pool, COL, count=6, per_beat=3)
    assert [c[1] for c in picked] == [2, 3, 4, 5, 10, 11]


def test_the_editor_order_falls_through_a_rejected_finalist():
    """A duplicate among the finalists goes to the editor's next choice."""
    rows = [HEADER, sheet_row("a", 10.0, beat="ai"),
            sheet_row("b", 9.0, beat="ai"), sheet_row("c", 8.0, beat="ai")]
    n, _ = draft.pick_row(rows, COL, None, skip={4}, order=(4, 3, 2))
    assert n == 3


def test_a_row_named_by_hand_ignores_the_preference():
    rows = [HEADER, sheet_row("fossil", 9.0, beat="science"),
            sheet_row("agents", 9.5, beat="ai")]
    n, item = draft.pick_row(rows, COL, 2)
    assert (n, item["title"]) == (2, "fossil")


def test_a_short_row_from_a_narrower_sheet_still_reads():
    rows = [HEADER[:-1], sheet_row("chip", 8.0, topic="tech")[:-1]]
    col = {name: i for i, name in enumerate(HEADER[:-1])}
    _, item = draft.pick_row(rows, col, None)
    assert item["title"] == "chip"


def test_each_signal_item_carries_the_subject_its_row_was_on():
    """watch.py says when a Signal item fell back to science; it can only
    read that off the item. An item with no row records nothing."""
    tech, science, unrowed = (pick("https://example.org/a", PAPER),
                              pick("https://example.org/b", PAPER, row=2),
                              pick("https://example.org/c", PAPER, row=3))
    tech["item"]["beat"] = "ai"
    science["item"]["topic"] = "biology"
    post = draft.validate_signal(reply(3), [tech, science, unrowed])
    assert [i.get("beat") for i in post["items"]] == ["ai", "biology", None]


# ------------------------------------------------------------- announcements
# 2026-10-07: the first launch drafted under the relevance lift — OpenAI's
# GPT-6 Astra page, no paper behind it — rendered "Preprint — not yet
# peer-reviewed" on its cover. Not peer-reviewed was true; preprint was not.

def drop_reply(**over):
    return {"post_type": "drop", "domain": "AI models", "colorway": "signal",
            "hooks": ["OpenAI launched a new model"],
            "what_happened": "It happened.", "why_it_matters": "It matters.",
            "the_catch": "Only some users have it.", "caption": "New? Try it?",
            "keywords": ["ai"], "hashtags": ["#gummietech"],
            "alt_text": "A carousel about a launch.", "attribution": "OpenAI",
            "peer_reviewed": False, "announcement": True} | over


def drop_item(url="https://openai.com/index/a-launch"):
    return {"url": url, "source": "OpenAI", "title": "A launch",
            "summary": "A launch."}


@pytest.mark.parametrize("post_type, steps, kept", [
    ("drop", "Update  Chrome to 157.", "Update Chrome to 157."),
    ("drop", "  ", None),          # the source gives no step: no slide
    ("run", "Update Chrome to 157.", None),   # try_it is a run's action slide
])
def test_what_to_do_is_kept_only_on_a_drop_that_has_a_step(post_type, steps,
                                                            kept):
    """2026-11-05: a step the source does not give is a false claim on the
    slide a reader acts on, so "" leaves the slide out rather than empty."""
    run = ({"try_it": "Needs a GPU."} if post_type == "run" else {})
    item = drop_item() | ({"summary": "Code: https://github.com/a/b"}
                          if run else {})
    post = draft.validate(drop_reply(post_type=post_type, what_to_do=steps,
                                     **run), item, None)
    assert post.get("what_to_do") == kept


def test_a_launch_with_no_paper_is_an_announcement_not_a_preprint():
    post = draft.validate(drop_reply(), drop_item(), None)
    assert post["announcement"] is True and post["peer_reviewed"] is False
    assert render.preprint_claims(post) == 0
    assert render.post_preprint_flag(post) is False


def test_an_announcement_is_never_peer_reviewed():
    post = draft.validate(drop_reply(peer_reviewed=True), drop_item(), None)
    assert post["peer_reviewed"] is False


def test_a_resolved_paper_overrules_the_models_announcement():
    """Code knows better than the model here: a paper is a study, and
    calling it an announcement would hide a preprint flag."""
    preprint = PAPER | {"is_preprint": True}
    post = draft.validate(drop_reply(), drop_item(), preprint)
    assert "announcement" not in post
    assert render.preprint_claims(post) == 1


def test_a_preprint_server_is_never_an_announcement():
    post = draft.validate(drop_reply(), drop_item("https://arxiv.org/abs/2610.00001"),
                          None)
    assert "announcement" not in post
    assert render.post_preprint_flag(post) is True


def test_an_older_post_with_no_announcement_field_reads_as_before():
    post = draft.validate(drop_reply(announcement=False),
                          drop_item("https://example.org/a-story"), None)
    assert "announcement" not in post
    assert render.post_preprint_flag(post) is True


# ------------------------------------------------------------- freshness
# 2026-10-07: the queue held 3,227 rows, mostly from September, ranked by
# score alone. A launch drafted from one — GPT-6 Astra, 34 days old and
# already replaced — said "just launched" on its cover.

def test_a_stale_row_loses_to_a_fresh_one_however_it_scored():
    rows = [HEADER, sheet_row("old launch", 9.5, beat="ai", age_days=34),
            sheet_row("this week", 7.5, beat="ai", age_days=2)]
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "this week"


def test_a_queue_with_nothing_fresh_stops_rather_than_drafting_old_news():
    rows = [HEADER, sheet_row("old launch", 9.5, beat="ai", age_days=34)]
    with pytest.raises(SystemExit, match="last 3 days"):
        draft.pick_row(rows, COL, None)


def test_a_four_day_old_zero_day_is_not_news_any_more():
    """2026-12-11: an Exchange zero-day published 12-07 reached the gate on
    12-11 at the top of the queue, and was turned down as last week's."""
    rows = [HEADER, sheet_row("exchange zero-day", 10, beat="security",
                              age_days=4),
            sheet_row("today", 8, beat="security", age_days=0.5)]
    _, item = draft.pick_row(rows, COL, None)
    assert item["title"] == "today"


def test_a_row_named_by_hand_ignores_its_age():
    rows = [HEADER, sheet_row("old launch", 9.5, beat="ai", age_days=34)]
    _, item = draft.pick_row(rows, COL, 2)
    assert item["title"] == "old launch"


def test_a_row_that_cannot_show_its_date_is_not_drafted_as_news():
    rows = [HEADER, sheet_row("undated", 9.5, beat="ai", published="")]
    with pytest.raises(SystemExit):
        draft.pick_row(rows, COL, None)


# ---------------------------------------------------------------- wording
# 2026-10-07, fact-checked test drafts in the new voice: "OpenAI just
# launched GPT-6 Astra" on a 34-day-old launch, and "models you can run"
# about weights Mistral had only promised for the end of the month.

def test_a_cover_line_that_dates_the_story_is_dropped():
    post = draft.validate(drop_reply(hooks=[
        "OpenAI just launched GPT-6 Astra",
        "OpenAI says its model can fill out online forms"]), drop_item(), None)
    assert post["hook"] == "OpenAI says its model can fill out online forms"
    assert "hooks" not in post


def test_an_announcement_cover_line_that_promises_the_reader_is_dropped():
    post = draft.validate(drop_reply(hooks=[
        "Mistral says its model has 1.05 trillion parameters",
        "The open models you can run are getting larger"]), drop_item(), None)
    assert post["hook"] == "Mistral says its model has 1.05 trillion parameters"
    assert "hooks" not in post


def test_an_announcement_cover_line_with_the_makers_figure_as_fact_is_dropped():
    """2026-10-08, Groq: every announcement's third hook stated the maker's
    benchmark as fact, two rounds running ("JPEG XL offers 30-50% better
    compression than JPEG"); the fact-check flagged each one."""
    post = draft.validate(drop_reply(hooks=[
        "EmbeddingGemma 2 improves code performance by 9.92 points.",
        "Google says EmbeddingGemma 2 scores 9.92 points higher on code."]),
        drop_item(), None)
    assert post["hook"] == ("Google says EmbeddingGemma 2 scores 9.92 points "
                            "higher on code.")


def test_you_is_fine_outside_an_announcement():
    post = draft.validate(drop_reply(announcement=False, hooks=[
        "A chip as thin as your fingernail", "Another line"]),
        drop_item("https://example.org/story"), None)
    assert post["hook"] == "A chip as thin as your fingernail"


def test_one_cover_line_is_always_kept():
    """Three lines that all say "just" still make a post: proof.py reports
    the word at the gate, where "just three atoms" can be told apart."""
    post = draft.validate(drop_reply(hooks=["Just three atoms thick",
                                            "Just one layer"]), drop_item(), None)
    assert post["hook"] == "Just three atoms thick"


# ------------------------------------------------- maker announcements
# 2026-10-07. The Signal could not carry a launch: it labels only what code
# can, and only papers and preprint hosts were code's to label. And a launch
# has no DOI, so the twenty rows about GPT-6 Astra — OpenAI's page, InfoQ,
# Hacker News, NVIDIA's blog — were twenty different stories to the guard.

ASTRA = "https://openai.com/index/gpt-6-astra"


def test_the_feeds_declare_where_openai_announces():
    """The prefixes are measured, in the YAML; this keeps them there."""
    assert draft.maker_page(ASTRA)
    assert draft.maker_page("https://www.apple.com/newsroom/2026/10/x/")
    assert not draft.maker_page("https://www.infoq.com/news/2026/09/astra/")
    assert not draft.maker_page("https://openai.com/index")       # the index itself


def test_a_launch_linked_to_its_product_page_is_still_its_makers():
    """2026-10-17: the Signal walked 25 rows and gave up, skipping Claude
    Haiku 5.5, Gemini 4 Argon and Apple HomeView because Hacker News linked
    each maker's product page, not its /news/ or /blog/ post."""
    assert draft.maker_page("https://www.anthropic.com/claude-haiku-5-5")
    assert draft.maker_page("https://deepmind.google/models/gemini/")
    assert draft.maker_page("https://www.apple.com/apple-homeview/")


def test_a_maker_page_with_no_paper_is_an_announcement_whatever_the_model_says():
    post = draft.validate(drop_reply(announcement=False), drop_item(ASTRA), None)
    assert post["announcement"] is True and post["peer_reviewed"] is False


def test_a_maker_blog_describing_a_paper_is_the_paper():
    post = draft.validate(drop_reply(announcement=False),
                          drop_item("https://research.google/blog/a-method/"), PAPER)
    assert "announcement" not in post


def test_a_signal_may_carry_a_launch_and_labels_it():
    post = draft.validate_signal(reply(2), [pick(ASTRA), pick("https://example.org/a", PAPER)])
    first, second = post["items"]
    assert first["announcement"] is True and first["peer_reviewed"] is False
    assert "announcement" not in second
    assert render.preprint_claims(post) == 0


def test_an_outlet_is_credited_once():
    """2026-11-07: every Signal item read 'BleepingComputer, BleepingComputer
    (2026)' — the outlet in both slots of the citation template."""
    post = draft.validate_signal(
        reply(1, items=[{"claim": "A flaw.",
                         "attribution": "BleepingComputer, BleepingComputer (2026)"}]),
        [pick(DECODER)])
    assert post["items"][0]["attribution"] == "BleepingComputer (2026)"
    drop = draft.validate(drop_reply(attribution="Ars Technica, Ars Technica"),
                          drop_item(DECODER), None)
    assert drop["attribution"] == "Ars Technica"
    assert draft.plain_credit("Alvarez et al., Nature (2026)") == \
        "Alvarez et al., Nature (2026)"


def test_a_signal_still_refuses_a_source_nothing_can_label():
    with pytest.raises(SystemExit):
        draft.validate_signal(reply(1), [pick("https://example.org/no-paper")])


# 2026-10-17. Technology only left a queue of launch coverage with no DOI:
# the Signal walked 25 rows, skipping the-decoder and arstechnica one after
# another, and found four items. A declared outlet's page is now a news
# report, labelled by code as the other three are.

DECODER = "https://the-decoder.com/gemini-4-argon-is-now-available-worldwide/"


def test_a_declared_outlet_with_no_paper_is_a_news_report():
    assert draft.news_report(None, DECODER)
    assert draft.news_report(None, "https://arstechnica.com/ai/2026/10/x/")
    assert not draft.news_report(PAPER, DECODER)          # the paper wins
    assert not draft.news_report(None, ASTRA)             # a maker's page
    assert not draft.news_report(None, "https://research.meta.ai/blog/x")


def test_a_signal_labels_coverage_as_a_news_report():
    post = draft.validate_signal(reply(1), [pick(DECODER)])
    item = post["items"][0]
    assert item["news_report"] is True and item["peer_reviewed"] is False
    assert "announcement" not in item
    assert render.preprint_claims(post) == 0


def test_a_drops_coverage_label_is_codes_not_the_models():
    """The model calls launch coverage an announcement; the host says report."""
    post = draft.validate(drop_reply(announcement=True), drop_item(DECODER), None)
    assert post["news_report"] is True and post["peer_reviewed"] is False
    assert "announcement" not in post


def test_coverage_of_a_posted_launch_is_a_duplicate(tmp_path, monkeypatch):
    """InfoQ's Astra story links OpenAI's page with tracking parameters;
    the post has it without a trailing slash."""
    monkeypatch.setattr(draft, "POSTS_DIR", tmp_path)
    (tmp_path / "2026-10-08-astra.json").write_text(json.dumps(
        {"post_type": "drop", "source_url": ASTRA, "attribution": "OpenAI"}))
    seen = draft.covered_papers()
    page = '<a href="https://openai.com/index/gpt-6-astra/?utm_source=infoq">x</a>'
    links = draft.announced_links(page)
    assert draft.already_covered(None, "https://www.infoq.com/news/x/", seen, links)
    assert draft.already_covered(None, ASTRA + "/", seen)
    assert not draft.already_covered(None, "https://www.infoq.com/news/y/", seen)


def test_sharing_a_maker_is_not_sharing_a_story(tmp_path, monkeypatch):
    """Attribution "OpenAI" is on every OpenAI post; it must not make the
    next OpenAI launch a duplicate of the last."""
    monkeypatch.setattr(draft, "POSTS_DIR", tmp_path)
    (tmp_path / "2026-10-08-astra.json").write_text(json.dumps(
        {"post_type": "drop", "source_url": ASTRA, "attribution": "OpenAI"}))
    seen = draft.covered_papers()
    assert not draft.already_covered(None, "https://openai.com/index/gpt-6-1-sol", seen)


# ---------------------------------------------------------------- the limits

NATURE_PAGE = """<html><body>
<p>Thank you for visiting nature.com. You are using a browser version with
limited support for CSS. To obtain the best experience, use a newer browser.</p>
<p>The clock shows a fractional frequency instability approaching 10^-15
over one day of operation, and we use it to constrain dark matter models.</p>
<p>Although the clock reaches instabilities in the low 10^-14 range within a
continuous run, we observed that the reproducibility between runs on different
days was limited to approximately 5 x 10^-13. However, the uncertainty of the
line centre is well understood from statistical fluctuations alone.</p>
</body></html>"""


def test_the_catch_gets_the_limit_the_abstract_left_out():
    """2026-10-08: drafted from the abstract alone, the nuclear-clock post
    invented "not mini-scaled". The paper's own limit — day-to-day
    reproducibility — was in the body. Page furniture that says "limited"
    and a sentence that only hedges ("uncertainty", "however") stay out."""
    found = papers.limit_sentences(NATURE_PAGE)
    assert "reproducibility between runs on different days" in found
    assert "browser" not in found
    assert "statistical fluctuations" not in found


def test_the_limits_skip_the_abstract_and_keep_to_the_budget():
    sentence = ("Our results are limited to a single crystal grown under one "
                "set of conditions in this laboratory.")
    page = "<p>" + " ".join([sentence] * 40) + "</p>"
    assert papers.limit_sentences(page, abstract=sentence) == ""
    assert len(papers.limit_sentences(page)) <= papers.LIMITS_CHARS


def test_a_doi_is_fetched_as_a_page_and_arxiv_as_its_full_text():
    """doi.org asked with the feeds' RSS Accept header redirects to
    Crossref's API (HTTP 406), not the paper; arXiv's DOI lands on /abs/,
    which is the abstract again."""
    assert papers.PAGE_HEADERS["Accept"].startswith("text/html")
    assert papers.full_text_url("10.48550/arXiv.2509.04664") == \
        "https://arxiv.org/html/2509.04664"
    assert papers.full_text_url("10.1038/s41586-026-11084-4") == \
        "https://doi.org/10.1038/s41586-026-11084-4"


def test_the_limits_reach_the_prompt_only_when_found():
    facts = {"doi": "10.1/x", "title": "T", "authors": ["A"], "journal": "J",
             "year": 2026, "abstract": "The abstract.", "is_preprint": False}
    assert "Limits, quoted" not in papers.source_text(facts, "coverage", "")
    facts["limits"] = "It was limited to one crystal."
    assert "It was limited to one crystal." in \
        papers.source_text(facts, "coverage", "")


def test_a_hollow_reply_is_asked_for_again(monkeypatch):
    """2026-10-09: Groq returned valid JSON with every drafted field empty
    for row 15374, the Friday Drop failed, and the same prompt came back
    whole on the next call. One hollow reply is retried; two stop the run."""
    whole = json.dumps({"domain": "computing", "caption": "A caption."})
    replies = iter(['{"post_type": "drop", "domain": "", "caption": ""}', whole])
    monkeypatch.setattr(draft.llm, "generate", lambda *a, **k: next(replies))
    assert draft.drafted_reply("prompt json", "key", "model")["domain"] == \
        "computing"

    monkeypatch.setattr(draft.llm, "generate", lambda *a, **k: "{}")
    monkeypatch.setattr(draft.llm, "_failover", None)
    monkeypatch.setattr(draft.llm, "_untried", [])      # no provider left
    with pytest.raises(SystemExit, match="hollow draft twice"):
        draft.drafted_reply("prompt json", "key", "model")


def test_twice_hollow_moves_to_the_next_provider(monkeypatch):
    """2026-10-16: the Drop died twice on a hollow gpt-oss draft with the
    Gemini and OpenRouter keys unused. Twice hollow now fails over."""
    whole = json.dumps({"domain": "computing", "caption": "A caption."})
    state = {"switched": False}
    monkeypatch.setattr(draft.llm, "generate",
                        lambda *a, **k: whole if state["switched"] else "{}")
    monkeypatch.setattr(draft.llm, "fail_over",
                        lambda reason: state.update(switched=True))
    assert draft.drafted_reply("prompt json", "key", "model")["domain"] == \
        "computing"


def test_a_short_signal_goes_out_rather_than_failing_the_day():
    """2026-10-17: four labelled items, the budget spent on the fifth, and
    Saturday's run failed. Three or more go out; fewer still stop."""
    rope = draft.MAX_DUPLICATE_SKIPS * draft.SIGNAL_ITEMS
    assert draft.check_budget(rope, draft.SIGNAL_ITEMS, found=4) is True
    assert draft.check_budget(rope - 1, draft.SIGNAL_ITEMS, found=4) is False
    with pytest.raises(SystemExit):
        draft.check_budget(rope, draft.SIGNAL_ITEMS, found=2)
    with pytest.raises(SystemExit):                       # a Drop never shrinks
        draft.check_budget(draft.MAX_DUPLICATE_SKIPS, 1, found=0)


def test_a_maker_with_no_feed_still_announces():
    """2026-10-17: Meta's Muse Spark Open, linked from Hacker News, was
    skipped by the Signal: Meta publishes no feed to hang `announces` on."""
    assert draft.maker_page("https://research.meta.ai/blog/muse-spark-open")
    assert draft.maker_page("https://qwen.ai/blog?id=qwen3.8-omni-flash")
    assert not draft.maker_page("https://about.fb.com/news/2026/10/x/")


# ---------------------------------------------------------------- hashtags

@pytest.mark.parametrize("tags,expected", [
    # 2026-09-17's Drop shipped #brown_dwarf.
    (["#jwst", "#brown_dwarf", "#starformation", "#gummietech"],
     ["#jwst", "#browndwarf", "#starformation", "#gummietech"]),
    # Every Signal to 2026-10-10 shipped mixed case, up to six tags and no
    # #gummietech at all.
    (["#ScienceNews", "#TechTrends", "#SpaceTech", "#SmartFabric", "#Origami",
      "#Biotech"],
     ["#sciencenews", "#techtrends", "#spacetech", "#smartfabric",
      "#gummietech"]),
    # The brand tag moves to the end; a repeat or an empty tag is dropped.
    (["#gummietech", "#AI", "#ai", "#"], ["#ai", "#gummietech"]),
    (None, ["#gummietech"]),
])
def test_hashtags_are_lowercase_capped_and_end_on_the_brand(tags, expected):
    from formats import hashtags
    assert hashtags(tags) == expected


@pytest.mark.parametrize("readme, try_it, post_type", [
    ("## Usage\n`./run.sh`", "Run `./run.sh`.", "run"),
    # 2026-11-11: the repo was a write-up with no code; the model left
    # try_it "" and the refusal cost Wednesday's post.
    ("## How to Reproduce\nMention a trip to Gemini.", "", "drop"),
    ("", "Needs a GPU.", "drop"),      # no README read: never a run post
])
def test_a_readme_with_nothing_to_run_drafts_a_plain_drop(readme, try_it,
                                                          post_type):
    drafted = drop_reply(try_it=try_it)
    draft.settle_run(drafted, readme)
    assert drafted["post_type"] == post_type
    assert ("try_it" in drafted) == (post_type == "run")
