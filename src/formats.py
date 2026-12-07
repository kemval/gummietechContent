#!/usr/bin/env python3
"""
What each carousel format is made of, and nothing else.

Its own module for the reason llm_errors.py is: every layer needs this
answer and one of them cannot pay for it. telegram.py runs on publish.yml's
poll, the most frequent workflow here,
under `requests` and `python-dotenv` alone and must never import render.py,
which pulls in Jinja and Playwright at module load — so the table cannot
live there, and a second copy in telegram.py would be a second place for the
formats to drift.

Standard library only, on purpose. Importing this costs nothing.
"""

from __future__ import annotations

from typing import NamedTuple


# Required of most formats. attribution is a legal and reputational
# requirement, not a nicety; alt_text is the only thing a screen-reader user
# gets. A Signal moves the first three onto each of its five entries, because
# a roundup has five sources and not one — see FORMATS.
RECORD = ("hook", "attribution", "alt_text", "source_url", "peer_reviewed")


class Section(NamedTuple):
    """One body field of a carousel, and what to call it.

    `en`/`es` are the labels the web archive prints. The slide templates carry
    their own copy of these words because there they are typeset display,
    sized and positioned per format — "The catch" on a Drop is "The limits" on
    a Breakdown for the same field. The archive is prose and asks here.

    `pair` marks a list whose every piece is "Term: line" (PAIR), split at
    the first separator where it is laid out.

    `many` marks a field holding one entry per slide. `key` marks one whose
    entries are objects rather than strings, and names the one that is prose:
    a Signal's items each carry a claim, a source and a peer-review flag, and
    only the claim is translated or measured.
    """
    field: str
    en: str
    es: str
    many: bool = False
    optional: bool = False
    key: str = ""
    pair: bool = False


# The separator in a `pair` piece. A colon and a space, because a term can
# hold a colon of its own only with no space after it ("p:value" is not one).
PAIR = ": "


def unpaired(post: dict) -> list[str]:
    """Which `pair` pieces have no "Term: line" split, as 'items[3]'.

    Refused rather than guessed at: a piece with no separator would lay out
    as a term with no definition, and a wrong split would set half a
    sentence as the term.
    """
    out = []
    for section in sections(post):
        if section.pair:
            for n, piece in enumerate(pieces(post, section), start=1):
                term, sep, line = piece.partition(PAIR)
                if not (sep and term.strip() and line.strip()):
                    out.append(f"{section.field}[{n}]")
    return out


class Format(NamedTuple):
    """A carousel format, whole.

    `record` is what the post itself must carry; `entries` is what each object
    inside a `key` section must carry. `catch` says whether the format has a
    slide that drops to --night — the dark slide *is* the catch, so a format
    with no single caveat has none. `by_hand` says draft.py does not write
    it — a person does, or for a term or a Breakdown weekly.yml — so it is
    never a Drop day's Drop, and "Another story" cannot draft another in its
    place.

    `en`/`es` are what the web archive calls the format, on each post's tag
    and on the filter that lists every post of it.

    `instructions` says the post tells the reader what to do, so "you" is
    its voice even when its credit is a maker's release: wording.py's
    reader rule guards against promising access, and a guide's tool is one
    the fact-check has checked is free and out.
    """
    template: str
    sections: tuple[Section, ...]
    record: tuple[str, ...] = RECORD
    entries: tuple[str, ...] = ()
    catch: bool = True
    by_hand: bool = False
    en: str = ""
    es: str = ""
    instructions: bool = False


# The hardware ladder of Sunday's "Can I run it?": the same machines, in this
# order, every week, so the sheet is recognisable at a glance and two weeks
# can be compared. sheet.html gives it its own slides. It is
# code's, not the writer's: weekly.problems() refuses a sheet that reorders,
# renames or skips a rung. Each is a machine a reader may own, not a spec
# they would have to translate: "6 GB of VRAM" makes them do sums.
LADDER = (
    "Flagship phone",
    "Laptop, 8 GB, no GPU",
    "MacBook Air, 16 GB",
    "RTX 4060, 8 GB",
    "RTX 4090, 24 GB",
)

# A rung's line, after its colon, in words. sheet.html sets all five rungs on
# one slide at the sheet's type size, which holds five one-line entries and
# not five two-line ones: the 2026-10-18 sample fitted with lines of four to
# eight words. Counted by render.word_budget(), the one budget, so the
# writer's finish(), review.yml's auto-fix and proof.py all hold it.
# 2026-11-15: it lived in weekly.py alone, the auto-fix lengthened every rung
# to 12 words, and slide 2 overflowed its frame at the gate.
MAX_RUNG_WORDS = 8


# What each carousel format is made of, in the order a reader meets it.
#
# One table, because six places need the answer and none of them should be
# asking `if post_type ==`: render.py refuses a record missing a field,
# proof.py measures the word budget and the preprint flags, translate.py
# knows what to translate, site.py what to print, telegram.py what to show at
# the gate, and the slide template what to lay out.
#
# A Breakdown shares `why_it_matters` and `the_catch` with a Drop rather than
# inventing synonyms: the job of those two slides is identical and docs §1
# calls them the account's entire competitive advantage in both formats. What
# it adds is the question, the intuition and the mechanism; what it drops is
# `what_happened`, because a Breakdown explains rather than reports.
#
# A Signal is the one that does not fit that shape at all. It is five items
# with five sources, so `attribution`, `source_url` and `peer_reviewed` are
# properties of an entry rather than of the post — §7.3 makes credit
# mandatory and §7.2 makes the preprint label mandatory, and both are per
# item or they are wrong. It also has no catch: the dark slide is where a
# post's caveat goes, and a roundup has five of them or none.
FORMATS: dict[str, Format] = {
    # `what_to_do` (2026-11-05) is the step the source tells readers to take
    # — update to a named version, turn a setting off, change a password —
    # on its own slide before the catch. Only when the source states one:
    # draft.py drops it when the model returns "", and a Drop without it is
    # the five slides it always was. The owner asked for security news that
    # says what to do; a step the source does not give is a false claim on
    # the one slide a reader acts on, so the fact-check checks it word for
    # word against the source.
    "drop": Format("drop.html", (
        Section("what_happened",  "What happened",  "Qué pasó"),
        Section("why_it_matters", "Why it matters", "Por qué importa"),
        Section("what_to_do",     "What to do",     "Qué hacer",
                optional=True),
        Section("the_catch",      "The catch",      "El detalle"),
    ), en="Drop", es="Drop"),
    "breakdown": Format("breakdown.html", (
        Section("the_question",   "The question",   "La pregunta"),
        Section("the_intuition",  "The intuition",  "La intuición"),
        Section("mechanism",      "The mechanism",  "El mecanismo", many=True),
        Section("why_it_matters", "Why it matters", "Por qué importa"),
        Section("the_catch",      "The limits",     "Los límites"),
        # Off by default: the hook is already the one-line summary, and a
        # recap is one more synthesised sentence for fact-check to verify.
        # Kept because it is a JSON field, not an architecture decision —
        # learn.py can settle whether it earns its slide.
        Section("recap",          "In one line",    "En una línea",
                optional=True),
    ), by_hand=True, en="Breakdown", es="Breakdown"),
    "signal": Format(
        "signal.html",
        (Section("items", "This week", "Esta semana", many=True, key="claim"),),
        record=("hook", "alt_text", "items"),
        entries=("claim", "attribution", "source_url", "peer_reviewed"),
        catch=False,
        en="Signal", es="Signal",
    ),
    # The glossary: one term, defined, then shown in a post this account
    # already published. `example_post` names that post's stem, and
    # render.load_post() refuses one that is not in posts/ with a
    # published_at — the example is ours or it is not an example. Its credit
    # is read from that post, never retyped here. The catch is the common
    # misuse of the word.
    "term": Format(
        "term.html",
        (Section("term",       "Term",               "Término"),
         Section("definition", "What it means",      "Qué significa"),
         Section("example",    "Where we saw it",    "Dónde lo vimos"),
         Section("the_catch",  "The common mistake", "El error común")),
        record=(*RECORD, "example_post"),
        by_hand=True,
        en="Glossary", es="Glosario",
    ),
    # The cheat sheet: several terms, one line each, from one source. Each
    # entry is one string, "Term: line" — `pair` — rather than an object, so
    # the term travels with its line through translation, the archive and
    # the gate, which read prose as strings; a Signal's `key` would carry
    # only one of the two. The credit is the post's: the entries are lines
    # from one source, not sources. A reference has no single caveat, so no
    # catch either.
    "sheet": Format(
        "sheet.html",
        (Section("items", "The sheet", "La chuleta", many=True, pair=True),),
        catch=False,
        by_hand=True,
        en="Cheat sheet", es="Chuleta",
    ),
    # Sunday's "Can I run it?": a cheat sheet about one fresh model, and the
    # one sheet with a catch. Its items are the hardware ladder (LADDER,
    # above), then two or three lines decoding its benchmarks, and
    # the catch is the limit of those benchmarks the source states. It shares
    # sheet.html. `source_post` names the published post, or Signal item
    # ("stem#3"), that it is built on, and weekly.finish() copies the credit
    # from there. `figure_sources` says where each hardware figure comes from
    # so the fact-check can follow it. It is never rendered: a figure with
    # no source is the error this format would otherwise publish weekly.
    "reference": Format(
        "sheet.html",
        (Section("items",     "Can I run it?", "¿Lo puedo correr?",
                 many=True, pair=True),
         Section("the_catch", "The catch",     "El detalle")),
        record=(*RECORD, "source_post", "figure_sources"),
        by_hand=True,
        en="Can I run it?", es="¿Lo puedo correr?",
    ),
    # Sunday's Incident Report: something in production broke, and the
    # people who ran it said why. The timeline is one slide per entry, as a
    # Breakdown's mechanism is, and the catch is what people usually get
    # wrong about the incident, not a weakness of the report. Its subject is
    # a recent post-mortem from feeds/incidents.yaml, or else an evergreen
    # row marked `**Kind** — incident`, offered by weekly.py, which copies
    # the credit. Its source is a post-mortem or an
    # official finding, so it says so (`incident_report`), not "preprint".
    "incident": Format("incident.html", (
        Section("what_broke", "What broke",  "Qué se rompió"),
        Section("timeline",   "Timeline",    "Cronología", many=True),
        Section("root_cause", "Root cause",  "La causa"),
        Section("the_fix",    "The fix",     "El arreglo"),
        Section("the_catch",  "The catch",   "El detalle"),
    ), by_hand=True, en="Incident report", es="Informe de incidente"),
    # Sunday's "Step by step" (2026-11-29): one free, practical tool anyone
    # can use (an app, a setting, an open-source utility), what it does, and
    # how to start, one step per slide. It is built on a published post or
    # Signal item (`source_post`, whose credit weekly.finish() copies), but
    # the steps come from the maker's own instructions, `steps_source`, which
    # is never rendered: it is what the fact-check reads every step against,
    # because a step the maker does not give is the error this format would
    # otherwise publish weekly. The catch is a limit the source states: what
    # it cannot do, what costs money, which platforms it skips.
    "guide": Format("guide.html", (
        Section("what_it_does", "What it does", "Qué hace"),
        Section("steps",        "Step by step", "Paso a paso", many=True),
        Section("the_catch",    "The catch",    "El detalle"),
    ), record=(*RECORD, "source_post", "steps_source"),
        by_hand=True, en="Step by step", es="Paso a paso", instructions=True),
    # Sunday's "Kit for…" (2026-12-07): three to five free tools for one
    # everyday job ("lock down your accounts"), one slide each. Not built on
    # a published post: the writer picks the job and the tools, and each tool
    # carries its own maker's credit, as a Signal item carries its source,
    # because a kit has as many sources as tools. Each tool is "Name: line",
    # and the line ends on "Free: <what the free plan covers>", which
    # kit.html sets bold and the fact-check reads against the maker's page.
    # weekly.finish() labels every tool an announcement (code's label): a
    # maker's own page, not a study.
    "kit": Format("kit.html", (
        Section("what_for",  "What it's for", "Para qué"),
        Section("tools",     "The kit",       "El kit", many=True, key="tool",
                pair=True),
        Section("the_catch", "The catch",     "El detalle"),
    ), record=("hook", "alt_text", "tools"),
        entries=("tool", "attribution", "source_url", "peer_reviewed"),
        by_hand=True, en="Kit", es="Kit", instructions=True),
    # A Drop whose paper ships its code, with one slide on running it. The
    # repo is required, and it is code_link()'s, never the model's: a run
    # post pointing at an invented repo is the worst wrong credit there is.
    "run": Format("run.html", (
        Section("what_happened",  "What happened",    "Qué pasó"),
        Section("try_it",         "Run it yourself",  "Córrelo tú"),
        Section("why_it_matters", "Why it matters",   "Por qué importa"),
        Section("the_catch",      "The catch",        "El detalle"),
    ), record=(*RECORD, "code_url"), en="Run it", es="Córrelo"),
}
DEFAULT_FORMAT = "drop"


def format_name(post_type: str | None) -> str:
    """Which entry of FORMATS a post belongs to.

    An unknown type falls back with a warning rather than exiting, for the
    same reason an unknown colorway does: the draft cost an LLM call, and a
    Drop of it is still a post a person can judge at the gate.

    post_type comes from the model, and this is the only thing that turns it
    into a template path — a lookup in a table this file owns, never a
    filename built from the string.
    """
    name = str(post_type or "").strip().lower()
    if name in FORMATS:
        return name
    if name:
        print(f"  warning: unknown post_type {name!r} — rendering as a "
              f"{DEFAULT_FORMAT}. Valid: {', '.join(FORMATS)}")
    return DEFAULT_FORMAT


def by_hand(post: dict) -> bool:
    """Whether this post is outside draft.py, so it is no day's Drop.

    A hand-written post is dated the day it was written and can share a Drop
    day's date without being its Drop: on 2026-09-28 a Breakdown did, and
    daily.yml's gate reported the Drop as drafted, so none was. The gate,
    watch.owes() and draft.reject() all ask this.
    """
    return spec(post).by_hand


def spec(post: dict) -> Format:
    """The whole format record for this post."""
    return FORMATS[format_name(post.get("post_type"))]


def template_for(post_type: str | None) -> str:
    """The template file a post renders with."""
    return FORMATS[format_name(post_type)].template


def sections(post: dict) -> tuple[Section, ...]:
    """The body fields of this post, in reading order, skipping the optional
    ones it does not carry."""
    return tuple(s for s in spec(post).sections
                 if not s.optional or post.get(s.field))


def required(post: dict) -> list[str]:
    """Every field this post must have to be renderable."""
    return [*spec(post).record,
            *(s.field for s in sections(post) if not s.optional)]


# The one field a draft may hand over deliberately empty. A free-tier model
# asked for a limitation the source does not state invents one: the 2026-10-08
# voice test came back with three, all false ("only Chrome supports it" —
# Safari has since 2023), and 9 of the 15 drafts since 2026-09-20 had their
# catch rewritten by fix.yml. So draft.py's prompt asks for "" instead, and an
# empty catch is held at the gate (proof.py's BLOCK, the fact-check's
# replacement) rather than refused here, which would kill the run before
# anyone could press Apply the fixes. Present and empty only: a missing key
# is still a broken record.
UNSTATED = "the_catch"


def unstated(post: dict) -> bool:
    """Did the draft say its source states no limitation?"""
    return isinstance(post.get(UNSTATED), str) and not post[UNSTATED].strip()


def missing_fields(post: dict, fields: list[str] | tuple[str, ...]) -> list[str]:
    """Which of `fields` this post lacks, by the rule draft.py and render.py
    share: presence for peer_reviewed, because False is the whole point of
    the field; truthiness for the rest, except an empty catch (UNSTATED)."""
    return [f for f in fields
            if post.get(f) is None
            or (f != "peer_reviewed" and not post.get(f)
                and not (f == UNSTATED and unstated(post)))]


def entries(post: dict) -> list[dict]:
    """The objects inside this post's `key` section, if it has one."""
    for section in sections(post):
        if section.key:
            return [e for e in post.get(section.field) or []
                    if isinstance(e, dict)]
    return []


def missing_from_entries(post: dict) -> list[str]:
    """Which entry is short of which field, as 'items[2]: source_url'.

    Per entry rather than per record, because a Signal's credit and preprint
    label belong to the item they describe. §7.2 and §7.3 are not satisfied
    by one of five items carrying them.
    """
    wanted = spec(post).entries
    if not wanted:
        return []
    out = []
    for n, entry in enumerate(entries(post), start=1):
        for field in wanted:
            value = entry.get(field)
            absent = (value is None if field == "peer_reviewed"
                      else not str(value or "").strip())
            if absent:
                out.append(f"items[{n}]: {field}")
    return out


def body_text(record: dict, field: str, key: str = "") -> list[str]:
    """A field's prose as a list of pieces: one per slide for a list field
    like a Breakdown's `mechanism`, one in total for the rest.

    `key` pulls the prose out of a list of objects — a Signal's items carry a
    source and a flag alongside the claim, and only the claim is prose.

    Takes a field name rather than a Section so it also reads an `es` block,
    which carries the same fields as plain strings and knows nothing about
    the table.
    """
    raw = record.get(field)
    if isinstance(raw, list):
        out = []
        for value in raw:
            text = value.get(key, "") if key and isinstance(value, dict) else value
            if str(text or "").strip():
                out.append(str(text).strip())
        return out
    return [str(raw).strip()] if str(raw or "").strip() else []


def pieces(record: dict, section: Section) -> list[str]:
    """A section's prose from a post record, honouring its `key`."""
    return body_text(record, section.field, section.key)


def preprint(record: dict) -> bool:
    """Whether a source — a post, or one Signal item — is a preprint.

    The one definition every label reads: the slides, proof.py, the reel,
    the archive and the gate. Not peer-reviewed is not the same thing. An
    announcement — a company, project or person describing their own
    release, with no study behind it — is not peer-reviewed either, and
    labelling one "Preprint" is a false claim about the source: on
    2026-10-07 the first launch drafted under the relevance lift, OpenAI's
    GPT-6 Astra, rendered with "Preprint — not yet peer-reviewed" on its
    cover. It says so the other way instead: see `announcement`, and
    `news_report` for an outlet's coverage.

    A missing `peer_reviewed` reads as unreviewed here, as it always did;
    render.py refuses such a record before this is asked.
    """
    return (not record.get("peer_reviewed", False)
            and not record.get("announcement") and not record.get("news_report")
            and not record.get("incident_report"))


def announcement(record: dict) -> bool:
    """Whether a source is its maker's own announcement rather than a study.

    Only ever true alongside peer_reviewed false: draft.py never writes it
    for a source with a resolved paper or on a preprint server.
    """
    return bool(record.get("announcement")) and not record.get("peer_reviewed")


def news_report(record: dict) -> bool:
    """Whether a source is a news outlet's report rather than a study.

    Written only by draft.py, only for a declared outlet's page with no
    paper behind it (draft.news_report), so it is code's label, never the
    model's. Absent on every post before 2026-10-17.
    """
    return bool(record.get("news_report")) and not record.get("peer_reviewed")


def incident_report(record: dict) -> bool:
    """Whether a source is an incident's own report — a post-mortem, an
    inquiry board's, a regulator's finding — rather than a study.

    Written only by weekly.py, for an Incident Report, so it is code's
    label. Without it a Cloudflare post-mortem would
    have had two labels to choose from and both were false: "Preprint" on
    the slides, and "Peer-reviewed" on the archive page.
    """
    return bool(record.get("incident_report")) and not record.get("peer_reviewed")


def post_preprint_flag(post: dict) -> bool:
    """Whether the post itself carries one "not yet peer-reviewed" label.

    False for a Signal whatever its items say, because a Signal has no
    post-level `peer_reviewed` at all — `record` moved it onto the entries,
    and `post.get("peer_reviewed", False)` on a record that never had the
    field reads as an unreviewed post. render.py handed that straight to the
    templates, so every Signal set the global flag and announced "preprint
    flag ON (peer_reviewed is false)" at the gate about five peer-reviewed
    papers. Only signal.html ignoring the variable kept it off the slides.
    """
    return not spec(post).entries and preprint(post)


def preprint_claims(post: dict) -> int:
    """How many slides must carry a "not yet peer-reviewed" label.

    One per unreviewed source, which is one per post for every format but the
    Signal and one per item for that. §7.2 is not a per-post rule; it is a
    per-claim one, and a roundup makes the difference visible.
    """
    if spec(post).entries:
        return sum(1 for e in entries(post)
                   if e.get("peer_reviewed") is False and preprint(e))
    return int(post_preprint_flag(post))


# The account's own tag, always last, and the cap §6 sets: "3–5 hashtags
# maximum". Both were asked of the model and both went missing: the Signal
# prompt asked for 5–8 mixed-case tags and every Signal shipped without
# #gummietech (#ScienceNews, #TechTrends), and a Drop shipped #brown_dwarf.
BRAND_TAG = "#gummietech"
MAX_HASHTAGS = 5


def hashtags(tags: object) -> list[str]:
    """The model's tags as Instagram should get them: lowercase, letters and
    digits only, no repeats, at most MAX_HASHTAGS, BRAND_TAG last.

    A tag left empty by the cleaning is dropped rather than guessed at.
    """
    out: list[str] = []
    for tag in tags if isinstance(tags, list) else []:
        word = "".join(c for c in str(tag).lower() if c.isascii() and c.isalnum())
        if word and f"#{word}" != BRAND_TAG and f"#{word}" not in out:
            out.append(f"#{word}")
    return [*out[:MAX_HASHTAGS - 1], BRAND_TAG]


def es_fields(post: dict) -> tuple[str, ...]:
    """The fields the web archive shows in Spanish, for this post's format."""
    return ("domain", "hook", *(s.field for s in sections(post)))
