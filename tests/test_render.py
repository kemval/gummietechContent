"""
render.py — the rhythm, and which template a post gets.

The colour tokens and the slide rhythm are locked in CLAUDE.md. Generalising
the rhythm from five slides to any number is only safe if five still produces
exactly what it produced before, so that is asserted first and hardest.
"""
from __future__ import annotations

import pytest

import render


@pytest.mark.parametrize("name,pair", sorted(render.COLORWAYS.items()))
def test_five_slides_still_give_the_locked_drop_rhythm(name, pair):
    """lead · cream · support · dark · lead, for every family. If this moves,
    every post on the grid changes at once."""
    lead, support = pair
    assert render.rhythm(lead, support, 5) == [lead, "cream", support,
                                               "dark", lead]


@pytest.mark.parametrize("count", [4, 5, 6, 8, 9, 10])
def test_the_invariants_hold_at_every_length(count):
    fields = render.rhythm("pink", "olive", count)
    assert len(fields) == count
    assert fields[0] == fields[-1] == "pink", "the bookends share the lead"
    assert fields[1] == "cream", "slide 2 is the rest slide"
    assert fields[-2] == "dark", "the catch goes dark"
    assert fields.count("dark") == 1, "only the catch is dark"
    assert fields.count("cream") == 1, "only the rest slide is cream"


def test_a_longer_format_only_extends_the_middle():
    """A Breakdown is a Drop with more mechanism in it, not a different
    grid."""
    short = render.rhythm("pink", "olive", 5)
    long = render.rhythm("pink", "olive", 9)
    assert long[:2] == short[:2]
    assert long[-2:] == short[-2:]


def test_a_template_too_short_to_carry_the_rhythm_is_clamped():
    """Below four there is nowhere to put the bookends, the rest slide and
    the catch. render.py refuses such a template outright; this only makes
    sure the rule itself cannot return a broken list."""
    assert len(render.rhythm("pink", "olive", 2)) == render.MIN_SLIDES


def test_an_unknown_colorway_falls_back_rather_than_failing(capsys):
    lead, fields = render.slide_fields("chartreuse")
    assert lead == render.COLORWAYS[render.DEFAULT_COLORWAY][0]
    assert "chartreuse" in capsys.readouterr().out


def test_no_colorway_at_all_is_silent():
    """era.json predates the field; a missing one is not a mistake to report."""
    render.slide_fields(None)
    assert render.slide_fields(None)[0] == \
        render.COLORWAYS[render.DEFAULT_COLORWAY][0]


# ------------------------------------------------------------- the template

def test_a_drop_gets_the_drop_template():
    assert render.template_for("drop") == "drop.html"


def test_an_unknown_type_falls_back_with_a_warning(capsys):
    assert render.template_for("explainer") == "drop.html"
    out = capsys.readouterr().out
    assert "explainer" in out and "drop" in out


@pytest.mark.parametrize("post_type", ["../../etc/passwd", "drop/../x", "..",
                                       "dr op", "breakdown.html"])
def test_post_type_cannot_become_any_path(post_type):
    """post_type comes from the model. It is only ever a key in FORMATS, so
    nothing it contains can reach the filesystem — the template name comes
    from the table, never from the string."""
    assert render.template_for(post_type) == "drop.html"


def test_the_type_lookup_is_case_and_space_insensitive():
    assert render.template_for("  Breakdown ") == "breakdown.html"


def test_a_missing_type_is_silent(capsys):
    assert render.template_for(None) == "drop.html"
    assert capsys.readouterr().out == ""


def test_every_format_in_the_table_has_its_template_on_disk():
    """The table names the file; nothing checks at render time, so a typo
    here would be a TemplateNotFound at the gate."""
    for name, fmt in render.FORMATS.items():
        assert (render.TEMPLATE_DIR / fmt.template).is_file(), name


# A minimal record of every format, enough for its template to render.
MINIMAL = {
    "drop": {"what_happened": "W.", "why_it_matters": "Y.", "the_catch": "C."},
    "breakdown": {"the_question": "Q?", "the_intuition": "I.",
                  "mechanism": ["M1.", "M2."], "why_it_matters": "Y.",
                  "the_catch": "C."},
    "signal": {"items": [{"claim": "C 2x.", "attribution": "A",
                          "source_url": "https://x.org", "peer_reviewed": True}]},
    "term": {"term": "Overfitting", "definition": "D 2x.", "example": "E.",
             "the_catch": "C.", "example_post": "2026-09-01-the-example"},
    "sheet": {"items": ["Preprint: Posted 2x before review.", "DOI: An ID."]},
    "reference": {"items": ["MacBook Air, 16 GB: Yes, 8B at Q4.",
                            "MMLU 78: 78 of 100 exam questions."],
                  "the_catch": "C.", "source_post": "2026-09-01-the-example",
                  "figure_sources": ["MacBook Air, 16 GB: https://x.org"]},
    "incident": {"what_broke": "W 2x.", "timeline": ["T1.", "T2."],
                 "root_cause": "R.", "the_fix": "F.", "the_catch": "C."},
    "guide": {"what_it_does": "W 2x.", "steps": ["S1.", "S2.", "S3."],
              "the_catch": "C.", "source_post": "2026-09-01-the-example",
              "steps_source": "https://x.org/help"},
    "kit": {"what_for": "W 2x.", "the_catch": "C.",
            "tools": [{"tool": "T: Does it. Free: all of it.",
                       "attribution": "A", "source_url": "https://x.org",
                       "peer_reviewed": False, "announcement": True}]},
    "run": {"what_happened": "W.", "try_it": "A GPU 2x.", "why_it_matters": "Y.",
            "the_catch": "C.", "code_url": "https://github.com/a/b"},
}


@pytest.mark.parametrize("name", sorted(render.FORMATS))
def test_every_format_in_the_table_renders(name, tmp_path, monkeypatch):
    """2026-10-06: the glossary's template used `typeset` outside a
    slide_parts macro, and render_html() registered the filters after
    fetching the template — Jinja resolves a filter at compile time, so the
    format could not load at all. Every format is rendered here, the
    templates' own filters included."""
    example = tmp_path / "2026-09-01-the-example.json"
    example.write_text('{"hook": "H", "attribution": "A", '
                       '"published_at": "2026-09-01"}')
    monkeypatch.setattr(render, "POSTS_DIR", tmp_path)
    post = {"post_type": name, "hook": "Hook 2x.", "domain": "d",
            "attribution": "A", "alt_text": "T", "source_url": "https://x.org",
            "peer_reviewed": True, **MINIMAL[name]}
    assert set(MINIMAL) == set(render.FORMATS)
    assert not [f for f in render.required(post) if post.get(f) is None]
    assert 'class="slide' in render.render_html(post)


# ------------------------------------------------- where the catch falls

def test_the_catch_defaults_to_second_from_last():
    """A Drop ends catch then CTA, and so does a Breakdown with no recap."""
    assert render.rhythm("pink", "olive", 8)[-2] == "dark"


def test_a_format_can_move_the_catch_back_for_a_recap_slide():
    """docs §1 ends a Breakdown limits -> recap -> CTA. The limits slide is
    half of what that section calls the account's competitive advantage, so
    it is the one that goes dark either way."""
    fields = render.rhythm("pink", "olive", 9, catch=7)
    assert fields[6] == "dark"
    assert fields.count("dark") == 1


@pytest.mark.parametrize("count", [5, 8, 9, 10])
@pytest.mark.parametrize("offset", [1, 2])
def test_no_two_neighbouring_slides_ever_share_a_field(count, offset):
    """A counter put lead next to the final lead whenever the middle came
    out an odd length, which reads as a duplicated slide rather than a
    beat."""
    fields = render.rhythm("pink", "olive", count, catch=count - offset)
    assert all(a != b for a, b in zip(fields, fields[1:])), fields


@pytest.mark.parametrize("asked", [1, 2, 99, -3])
def test_an_impossible_catch_position_is_clamped_not_honoured(asked):
    """Slide 1 is the hook, slide 2 the rest slide and the last is the CTA;
    none of them can be the catch."""
    fields = render.rhythm("pink", "olive", 9, catch=asked)
    assert fields.count("dark") == 1
    assert fields[0] != "dark" and fields[1] != "dark" and fields[-1] != "dark"


def test_catch_zero_means_the_format_has_none():
    """A Signal. The dark slide is where a post's caveat goes, and a roundup
    of five sources has five of them or none."""
    assert "dark" not in render.rhythm("pink", "olive", 7, catch=0)


# ------------------------------------------------------- formats

def test_a_drop_and_a_breakdown_need_different_fields():
    drop = render.required({"post_type": "drop"})
    breakdown = render.required({"post_type": "breakdown"})
    assert "what_happened" in drop and "what_happened" not in breakdown
    assert "mechanism" in breakdown and "mechanism" not in drop
    # attribution is a legal requirement, not a format's choice.
    for fields in (drop, breakdown):
        assert {"hook", "attribution", "alt_text", "source_url"} <= set(fields)


def test_a_breakdown_shares_the_two_slides_that_are_the_differentiator():
    """docs §1 calls why_it_matters and the_catch the account's entire
    competitive advantage, in both formats. Sharing the field names is what
    lets site.py, translate.py and the gate treat them identically."""
    breakdown = render.required({"post_type": "breakdown"})
    assert "why_it_matters" in breakdown and "the_catch" in breakdown


def test_an_optional_section_is_not_required_but_is_rendered_when_present():
    without = {"post_type": "breakdown"}
    with_recap = {"post_type": "breakdown", "recap": "One line."}
    assert "recap" not in render.required(without)
    assert "recap" not in [s.field for s in render.sections(without)]
    assert "recap" in [s.field for s in render.sections(with_recap)]


@pytest.mark.parametrize("steps, count", [("", 5), ("Update Chrome to 157.", 6)])
def test_a_drop_grows_a_what_to_do_slide_only_when_it_has_one(steps, count):
    """2026-11-05: security Drops say what to do, on their own slide, and a
    Drop without a step stays the locked five — catch second to last, the
    dark slide, either way."""
    import re
    post = {"post_type": "drop", "hook": "Hook.", "domain": "d",
            "attribution": "A", "alt_text": "T", "source_url": "https://x.org",
            "peer_reviewed": False, "news_report": True,
            **MINIMAL["drop"], **({"what_to_do": steps} if steps else {})}
    html = render.render_html(post)
    fields = re.findall(r'<div class="slide ([a-z-]+)" id="slide-\d+"', html)
    assert fields == render.rhythm("pink", "olive", count)
    assert fields[count - 2] == "dark"
    assert ("Update Chrome to 157." in html) == bool(steps)
    assert ("What to do" in html) == bool(steps)


def test_es_fields_follow_the_format():
    assert "mechanism" in render.es_fields({"post_type": "breakdown"})
    assert "mechanism" not in render.es_fields({"post_type": "drop"})
    # domain and hook are on every page, whatever the format.
    assert render.es_fields({"post_type": "drop"})[:2] == ("domain", "hook")


def test_body_text_reads_a_list_field_one_slide_at_a_time():
    post = {"mechanism": ["Step one.", "Step two.", "  "]}
    assert render.body_text(post, "mechanism") == ["Step one.", "Step two."]


def test_body_text_reads_a_plain_field_as_one_piece():
    assert render.body_text({"the_catch": "A caveat."}, "the_catch") == \
        ["A caveat."]


def test_body_text_of_a_field_that_is_not_there():
    assert render.body_text({}, "recap") == []


def test_the_word_budget_measures_each_mechanism_step_separately():
    """docs §1's rule is per slide. Three steps measured as one string would
    pass a budget none of them meets."""
    post = {"post_type": "breakdown", "hook": "Short hook.",
            "the_question": "A question.", "the_intuition": "An intuition.",
            "mechanism": ["one " * 30, "two " * 5],
            "why_it_matters": "It matters.", "the_catch": "A limit."}
    over = [where for where, count, limit in render.word_budget(post)
            if count > limit]
    assert over == ["mechanism[1]"]


def test_the_word_budget_holds_a_reference_rung_to_its_one_line():
    """2026-11-15: the rung cap lived only in weekly.finish(), so the
    auto-fix's --budget guard let every rung grow to 12 words and slide 2
    overflowed at the gate. Benchmark lines keep the ordinary budget."""
    long_rung = "Yes, Pac-Man firmware uses about 460 KB of RAM on a Pico 2 W"
    items = [f"{rung}: Yes, about 460 KB, estimated" for rung in render.LADDER]
    items[2] = f"{render.LADDER[2]}: {long_rung}"
    items.append(f"Breakout 99.99: {long_rung}")
    post = {"post_type": "reference", "hook": "Short hook.", "items": items,
            "the_catch": "A limit."}
    over = [where for where, count, limit in render.word_budget(post)
            if count > limit]
    assert over == ["items[3]"]


# ---------------------------------------------------------- the Signal

SIGNAL = {
    "post_type": "signal",
    "hook": "5 things you missed this week",
    "alt_text": "A roundup.",
    "items": [
        {"claim": "One thing happened.", "attribution": "A et al. (2026)",
         "source_url": "https://example.org/1", "peer_reviewed": True},
        {"claim": "Another thing happened.", "attribution": "B et al. (2026)",
         "source_url": "https://example.org/2", "peer_reviewed": False},
    ],
}


def test_a_signal_needs_no_record_level_source():
    """A roundup has five sources, not one. attribution, source_url and
    peer_reviewed move onto each item — §7.3 is not satisfied by crediting
    one of five."""
    fields = render.required(SIGNAL)
    assert "items" in fields
    for moved in ("attribution", "source_url", "peer_reviewed"):
        assert moved not in fields


def test_every_item_must_carry_its_own_credit_and_flag():
    short = {**SIGNAL, "items": [{"claim": "Only a claim."}]}
    missing = render.missing_from_entries(short)
    assert missing == ["items[1]: attribution", "items[1]: source_url",
                       "items[1]: peer_reviewed"]


def test_a_complete_signal_is_missing_nothing():
    assert render.missing_from_entries(SIGNAL) == []


def test_peer_reviewed_false_is_not_read_as_absent():
    """`False` is the whole point of the field; a truthiness test would
    report it missing and refuse to render a correctly labelled preprint."""
    assert "items[2]: peer_reviewed" not in render.missing_from_entries(SIGNAL)


def test_a_signal_needs_one_flag_per_unreviewed_item():
    """§7.2 is a per-claim rule. One of these two items is a preprint."""
    assert render.preprint_claims(SIGNAL) == 1


def test_a_single_source_format_claims_one_flag_or_none():
    assert render.preprint_claims({"post_type": "drop",
                                   "peer_reviewed": False}) == 1
    assert render.preprint_claims({"post_type": "drop",
                                   "peer_reviewed": True}) == 0


def test_a_signal_has_no_post_level_preprint_flag():
    """A Signal's record has no `peer_reviewed`, so reading one off the post
    defaults to absent and reads as unreviewed.

    render.py passed `not post.get("peer_reviewed", False)` to every
    template, so a Signal of five peer-reviewed papers set the global flag
    and announced "preprint flag ON" at the gate. Only signal.html ignoring
    the variable kept the label off the slides — the first format to read it
    would have shipped one.
    """
    assert render.post_preprint_flag(SIGNAL) is False
    reviewed = {**SIGNAL,
                "items": [{**SIGNAL["items"][0]}, {**SIGNAL["items"][1],
                                                   "peer_reviewed": True}]}
    assert render.post_preprint_flag(reviewed) is False
    assert render.preprint_claims(reviewed) == 0


def test_a_single_source_format_still_carries_its_own_flag():
    assert render.post_preprint_flag({"post_type": "drop",
                                      "peer_reviewed": False}) is True
    assert render.post_preprint_flag({"post_type": "breakdown",
                                      "peer_reviewed": True}) is False


def test_only_the_claim_of_an_item_is_prose():
    """The source and the flag beside it are not translated or measured: a
    journal name is the same in both languages and a translated DOI is
    wrong."""
    section = render.sections(SIGNAL)[0]
    assert render.pieces(SIGNAL, section) == ["One thing happened.",
                                              "Another thing happened."]


def test_an_es_block_holds_the_same_section_as_plain_strings():
    es = {"items": ["Pasó una cosa.", "Pasó otra cosa."]}
    assert render.body_text(es, "items") == ["Pasó una cosa.",
                                             "Pasó otra cosa."]


# ── No two posts running in the same field ────────────────────────────────
#
# The post-mortem: 2026-09-18 (materials), 09-19 (biohybrid robotics) and
# 09-20 (applied thermodynamics) all mapped to `ember` and shipped as three
# amber posts in a row. The topic mapping was working exactly as documented;
# what was missing was any memory of the post before. rhythm() already
# refuses two neighbouring slides in one field — these are that rule between
# posts.


@pytest.mark.parametrize("name", sorted(render.COLORWAYS))
def test_a_repeat_is_replaced_by_something_that_is_not_the_repeat(name):
    """The only thing vary() must guarantee: never hand back `previous`."""
    assert render.vary(name, [name]) != name


@pytest.mark.parametrize("name", sorted(render.COLORWAYS))
def test_the_substitute_is_a_real_family(name):
    assert render.vary(name, [name]) in render.COLORWAYS


@pytest.mark.parametrize("name", sorted(render.COLORWAYS))
def test_the_topic_keeps_its_family_when_the_field_is_free(name):
    """vary() fires on collision only — otherwise the topic mapping stands,
    which is what keeps the colour meaning anything at all."""
    others = [o for o in render.COLORWAYS
              if render.COLORWAYS[o] != render.COLORWAYS[name]]
    assert render.vary(name, []) == name
    for previous in others:
        assert render.vary(name, [previous]) == name


def test_vary_is_deterministic():
    """Same queue, same render. A random substitute would make a re-render
    of an approved post come back a different colour."""
    recent = ["signal", "orbit", "ember"]
    assert render.vary("ember", recent) == render.vary("ember", recent)


def test_three_ember_topics_in_a_row_do_not_ship_three_amber_posts():
    """The failure itself, replayed: feed a run of one family through the
    rule and no two neighbours may share a field."""
    shipped = []
    for topic_family in ["ember", "ember", "ember", "ember"]:
        shipped.append(render.vary(topic_family, shipped))
    assert all(a != b for a, b in zip(shipped, shipped[1:])), shipped


def test_a_tech_run_uses_every_family_not_just_orbit():
    """09-27 to 10-14: tech-first, so almost every topic mapped to signal,
    and vary() always substituted the next family in order — orbit. Sixteen
    posts went out 8 pink, 6 sky, 2 blush, none olive-led. The substitute is
    now the family the reader has gone longest without seeing."""
    shipped: list[str] = []
    for _ in range(8):
        shipped.append(render.vary("signal", shipped))
    assert set(shipped) == set(render.COLORWAYS), shipped
    assert all(a != b for a, b in zip(shipped, shipped[1:])), shipped


def test_the_substitute_is_the_least_recently_seen():
    assert render.vary("signal", ["bloom", "orbit", "ember", "signal"]) == "bloom"
    assert render.vary("signal", ["orbit", "signal"]) == "bloom"


def test_two_families_in_one_pair_are_still_a_repeat():
    """On 2026-09-30 ember briefly wore signal's pink/olive. vary() compared
    names, so a signal post then an ember post would have shipped two pink
    posts in a row while every name differed. It holds whenever two
    families share a pair."""
    for chosen in render.COLORWAYS:
        for previous in render.COLORWAYS:
            got = render.vary(chosen, [previous])
            assert render.COLORWAYS[got] != render.COLORWAYS[previous], (chosen, previous, got)


def test_post_order_is_what_a_reader_meets(posts_dir):
    """published_at when there is one, the filename's date when there is
    not, so a drafted post sits where it will land."""
    directory, write = posts_dir
    write("2026-09-19-b.json", colorway="orbit", published_at="2026-09-20")
    write("2026-09-19-a.json", colorway="bloom", published_at="2026-09-19")
    write("2026-09-25-draft.json", colorway="ember")          # undated
    assert [p.name for p in render.post_order(directory)] == [
        "2026-09-19-a.json", "2026-09-19-b.json", "2026-09-25-draft.json"]


def test_the_era_fixtures_are_not_posts(posts_dir):
    """posts/era*.json have no date prefix and no published_at, and sort
    after every real draft — resolve-post's filter, needed here too."""
    directory, write = posts_dir
    write("era.json", colorway="ember")
    write("2026-09-19-real.json", colorway="orbit", published_at="2026-09-19")
    assert [p.name for p in render.post_order(directory)] == [
        "2026-09-19-real.json"]


def test_previous_is_the_predecessor_not_the_newest_other_post(posts_dir):
    """The bug this function had when it was first written: asked about a
    post with successors after it, it answered with one of them — comparing
    a post against one nobody has seen yet."""
    directory, write = posts_dir
    write("2026-09-20-before.json", colorway="ember",
          published_at="2026-09-20")
    middle = write("2026-09-21-this.json", colorway="ember")
    write("2026-09-22-after.json", colorway="signal")
    assert render.recent_colorways(middle, directory)[-1] == "ember"


def test_a_new_draft_is_compared_against_the_end(posts_dir):
    """draft.py asks before the file exists, so a `before` that is not on
    disk lands at the end, which is where a new draft goes."""
    directory, write = posts_dir
    write("2026-09-20-a.json", colorway="ember", published_at="2026-09-20")
    write("2026-09-21-b.json", colorway="bloom")
    assert render.recent_colorways(None, directory)[-1] == "bloom"


def test_a_malformed_neighbour_does_not_disable_the_rule(posts_dir):
    """One bad file must not silently turn the check off — site.py's rule."""
    directory, write = posts_dir
    write("2026-09-19-good.json", colorway="ember", published_at="2026-09-19")
    (directory / "2026-09-20-bad.json").write_text("{not json")
    assert render.recent_colorways(None, directory)[-1] == "ember"


def test_no_colorway_at_all_is_stepped_over(posts_dir):
    """A record with no colorway renders as the default but must not be the
    answer here — it would compare the next post against nothing."""
    directory, write = posts_dir
    write("2026-09-19-good.json", colorway="orbit", published_at="2026-09-19")
    write("2026-09-20-none.json", hook="no colorway field")
    assert render.recent_colorways(None, directory)[-1] == "orbit"


# ------------------------------------------------ the Drop's emphasis devices
#
# 2026-09-28, the Drop redesign. Each case below is something the design
# prototype got wrong before these helpers existed.

REAL_HOOK = "4B model's Postgres plans ran 81% faster — best of 15 tries"
REAL_CATCH = ("81% is the fastest of up to 15 plans per query; the model's "
              "own picks gave 1.40x. Tested only on the IMDb-based Join "
              "Order Benchmark.")


def test_the_cover_figure_never_travels_without_the_hooks_qualifier():
    """The prototype set a bare "81%" at 300px — the best-of-15 result as
    the loudest thing in the post."""
    assert render.cover_figure(REAL_HOOK) == {"value": "81%",
                                              "qualifier": "best of 15 tries"}


def test_a_hook_with_two_figures_gets_no_cover_figure():
    """"rose 8% to 60%" would have set 8% — the number it moved away from."""
    hook = "Artificial beaver dams: one creek's juvenile coho survival rose 8% to 60%."
    assert render.cover_figure(hook) is None


def test_a_hedged_figure_gets_no_cover_figure():
    """2026-10-23: "an estimated 70%" was set large as "70% of websites" —
    the hedge sits before the figure, where the qualifier never looked."""
    hook = "AI helped find PHP flaws; it runs an estimated 70% of websites."
    assert render.cover_figure(hook) is None
    assert render.cover_figure("Uses up to 40% less power, says Arm") is None


def test_the_cover_never_sets_a_number_large():
    """2026-10-24, the day after the hedge: "Anthropic says AI halted attacks
    in 67% of cases" set "67% OF CASES" at 440px without "Anthropic says",
    and the figure cover had a layout no other cover had. The hook is plain
    type, unboxed, as covers were before; only a glossary's term is large."""
    post = {"post_type": "drop", "domain": "d", "attribution": "A",
            "alt_text": "T", "source_url": "https://x.org", "peer_reviewed": True,
            "hook": "Anthropic says AI halted attacks in 67% of cases, plus 3 more",
            **MINIMAL["drop"]}
    assert render.cover_figure(post["hook"])
    html = render.render_html(post)
    cover = html.split('id="slide-1"', 1)[1].split('id="slide-2"', 1)[0]
    assert 'class="giant' not in cover
    assert 'class="sel"' not in cover
    assert "67% of cases" in cover


def test_the_catch_becomes_a_diff_only_when_it_corrects_the_cover_figure():
    diff = render.catch_diff(REAL_CATCH, render.cover_figure(REAL_HOOK))
    assert [(r["sign"], r["value"]) for r in diff] == [("−", "81%"), ("+", "1.40×")]
    assert diff[0]["label"] == "the fastest of up to 15 plans per query"
    assert diff[1]["label"] == "the model's own picks"
    # A catch that names the figure but offers no second one is plain text.
    quasar = render.cover_figure("Quasar winds are 100× more powerful than thought")
    assert render.catch_diff("The 100× rests on assuming a shock", quasar) is None


@pytest.mark.parametrize("text,out", [
    ("ran 1.81x faster", "ran 1.81× faster"),
    ("0x1F and 4x4 and Qwen", "0x1F and 4x4 and Qwen"),
])
def test_typeset_changes_a_glyph_never_a_word(text, out):
    assert render.typeset(text) == out


def test_a_backticked_command_is_pulled_out_of_its_prose():
    """2026-10-14: RemoveMacAI's curl line set in the prose's 60px read as
    one sentence with a URL broken through it."""
    try_it = ("On macOS, run `curl -fsSL https://raw.githubusercontent.com/"
              "omlahore/RemoveMacAI/main/install.sh | bash -s app` or "
              "download the zip and open the app.")
    assert render.commands(try_it) == [
        (False, "On macOS, run"),
        (True, "curl -fsSL https://raw.githubusercontent.com/omlahore/"
               "RemoveMacAI/main/install.sh | bash -s app"),
        (False, "or download the zip and open the app."),
    ]


@pytest.mark.parametrize("text", [
    "git clone https://github.com/Niko1221/Strata, then ./setup.sh.",
    "Run `./setup.sh and it's done.",
])
def test_try_it_without_balanced_backticks_stays_prose(text):
    assert render.commands(text) == [(False, text)]


def test_a_boxed_keyword_is_widened_to_the_whole_word():
    """"Bunsen burner" boxed inside "Bunsen burners" left the "s" to wrap
    onto the next line on its own."""
    assert render.emphasis("Researchers tested Bunsen burners by",
                           ["Bunsen burner"]) == "Bunsen burners"


def test_a_range_is_one_figure():
    """"at least 1–10 %" boxed only the "10 %"."""
    assert render.emphasis("efficiency of at least 1–10 %, meeting", []) == "1–10 %"


def test_a_boxed_figure_does_not_take_a_linking_word_with_it():
    """"20% of" was boxed on a Breakdown step: the next word travels with a
    figure only when it says something ("81% faster")."""
    assert render.figure_phrase("if 20% of birthdays appear once") == "20%"
    assert render.figure_phrase("ran 81% faster") == "81% faster"


def test_an_announcement_item_carries_no_preprint_flag():
    """2026-10-07, the GPT-6 Astra cover: unreviewed is not preprint. The
    Signal counts flags per item by the same rule as a Drop's cover."""
    assert render.preprint_claims(SIGNAL) == 1      # item 2 is a preprint
    items = [SIGNAL["items"][0], {**SIGNAL["items"][1], "announcement": True}]
    assert render.preprint_claims({**SIGNAL, "items": items}) == 0


def test_a_news_report_is_not_a_preprint():
    """2026-10-17: the fourth label. Unreviewed is not preprint here either:
    the cover says "News report — not a peer-reviewed study" instead."""
    record = {"peer_reviewed": False, "news_report": True}
    assert not render.preprint(record) and render.news_report(record)
    items = [SIGNAL["items"][0], {**SIGNAL["items"][1], "news_report": True}]
    assert render.preprint_claims({**SIGNAL, "items": items}) == 0


def test_an_incident_report_is_neither_a_preprint_nor_peer_reviewed():
    """2026-10-18: a Cloudflare post-mortem had two labels to choose from and
    both were false — "Preprint" on the slides if peer_reviewed was false,
    "Peer-reviewed" on the archive page if it was true. The fifth label is
    what it is."""
    record = {"peer_reviewed": False, "incident_report": True}
    assert not render.preprint(record) and render.incident_report(record)
    post = {"post_type": "incident", "hook": "H", "domain": "d",
            "attribution": "A", "alt_text": "T", "source_url": "https://x.org",
            **record, **MINIMAL["incident"]}
    html = render.render_html(post)
    assert "Incident report — not a peer-reviewed study" in html
    assert "Preprint" not in html


def test_an_empty_catch_renders_held_but_a_missing_one_is_refused():
    """2026-10-08: three Groq drafts, three invented catches ("only Chrome
    supports it" — Safari has since 2023). draft.py now asks for "" when the
    source states none. That has to reach the gate as a hold, so render.py
    lets the empty one through with a slide that says so; a record with no
    catch at all is still broken."""
    post = {"post_type": "drop", "hook": "H", "domain": "d", "attribution": "A",
            "alt_text": "T", "source_url": "https://x.org", "peer_reviewed": True,
            **MINIMAL["drop"], "the_catch": ""}
    assert render.missing_fields(post, render.required(post)) == []
    assert "No limitation found in the drafted text" in render.render_html(post)
    del post["the_catch"]
    assert render.missing_fields(post, render.required(post)) == ["the_catch"]


def test_an_auto_applied_catch_over_budget_is_refused(capsys):
    """2026-10-23: the fact-check's replacement catch was 33 words against 25,
    and nothing between the applier and the chat counted them."""
    post = {"post_type": "drop", "hook": "AI helped find PHP flaws.",
            "what_happened": "x", "why_it_matters": "x",
            "the_catch": ("Patching is slow: experts quoted say it could take "
                          "months or years before all the stragglers are "
                          "weeded out, because each site must be found, its "
                          "owner located, and the risk assessed first.")}
    assert render.over_budget(post) == 1
    assert "the_catch is 33 words" in capsys.readouterr().out
    post["the_catch"] = "Patching could take months or years."
    assert render.over_budget(post) == 0


def test_a_free_standing_dash_is_not_a_word():
    """2026-10-31: fix.yml refused a 12-word Signal hook as 13, because the
    " — " before "plus 3 more" was counted as a word."""
    post = {**SIGNAL,
            "hook": "Apple says its MacBook Pro screen hits 2000 nits — plus 3 more"}
    assert dict((w, c) for w, c, _ in render.word_budget(post))["hook"] == 12
    assert render.over_budget(post) == 0
