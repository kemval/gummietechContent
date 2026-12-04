#!/usr/bin/env python3
"""
Render a post to 1080x1350 PNGs, one per slide.

Reads a post JSON record, injects it into the template its `post_type` names,
and screenshots each .slide div individually with Playwright.

How many slides there are is the template's business, not this module's: a
Drop has five, a Breakdown eight to ten, a Signal one per item. So the slides
are discovered in the rendered page rather than listed here, and the template
asks for its own colour rhythm with `rhythm(n)`. This module owns what the
rhythm is; the template owns how long it is.

Usage:
    python src/render.py posts/2026-09-03-era.json
    python src/render.py posts/2026-09-03-era.json --outdir output/era
    python src/render.py posts/2026-09-03-era.json --colorway orbit

Guardrails enforced here, not by convention:
  - refuses to render without `attribution` and `alt_text`
  - forces the preprint flag when `peer_reviewed` is false
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import Page, sync_playwright

# The format table is its own module so telegram.py can read it without
# importing this one — see formats.py. Re-exported here because render.py
# is where the rest of the shared vocabulary already lives.
from formats import (DEFAULT_FORMAT, FORMATS, LADDER, MAX_RUNG_WORDS, PAIR, RECORD, Format, Section,  # noqa: F401
                     body_text, entries, es_fields, format_name,  # noqa: F401
                     announcement, incident_report, missing_fields,
                     missing_from_entries, news_report, pieces, post_preprint_flag, preprint, preprint_claims, required,
                     sections, spec, template_for, unpaired)

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = REPO_ROOT / "templates"
DEFAULT_OUT = REPO_ROOT / "output"
POSTS_DIR = REPO_ROOT / "posts"

# Every post draft.py writes is posts/YYYY-MM-DD-<slug>.json, so the prefix
# both identifies a real post and sorts it. See post_order().
DATED_NAME = re.compile(r"\d{4}-\d{2}-\d{2}-")

SLIDE_W, SLIDE_H = 1080, 1350

# Below this a post cannot carry the rhythm at all — the bookends, the rest
# slide and the catch are four slides on their own. A template rendering
# fewer is broken, not a new format.
MIN_SLIDES = 4


# The fields the web archive shows in Spanish live in FORMATS above, read
# through es_fields(): translate.py writes them, site.py renders them behind
# the page's language toggle. The slides are English only, so nothing there
# touches a render — the table lives in this module because it is the one
# both of those can import. site.py cannot be imported by name (the standard
# library owns `site`), and it must not pull in the LLM stack to build a page.

# Field hues by topic family: (lead, support). The five-slide sequence is
# always lead - cream - support - dark - lead: the hook and CTA bookend the
# post, slide 2 is the cream rest slide, and the catch always drops to --night.
# Only the hues vary per post. That is what lets the color suit the subject
# while the grid still reads as one account.
#
# render.py owns these, not the model. draft.py offers the names as a menu
# and resolves them through here, so an invented name degrades to the
# default instead of reaching the CSS.
COLORWAYS: dict[str, tuple[str, str]] = {
    # Topics since 2026-10-17 (technology only): see CLAUDE.md's table.
    "signal": ("pink",  "olive"),   # AI, agents, models
    "orbit":  ("sky",   "pink"),    # software, developer tools, quantum
    "bloom":  ("olive", "blush"),   # data, cloud, infrastructure, security
    # Owner's call, 2026-09-30: amber read as washed out as a lead under the
    # v3 backdrop. Ember wore signal's pink/olive for a few hours, which left
    # the grid three looks for four families; blush is the one lead no other
    # family uses, and amber survives as the support slide. vary() compares
    # pairs, not names, in case two families ever share one again.
    "ember":  ("blush", "amber"),   # hardware, chips, robotics, energy, space
}
DEFAULT_COLORWAY = "signal"

WORD_LIMIT = 25          # per §1 of the content system
HOOK_WORD_LIMIT = 12


def shown(path: Path) -> str:
    """Repo-relative for readability, absolute when --outdir points outside
    the repo — relative_to() raises rather than escaping with `..`."""
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def load_post(path: Path) -> dict:
    """Read and validate a post record."""
    try:
        post = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        sys.exit(f"{path} is not valid JSON: {exc}")

    # `peer_reviewed` is in RECORD rather than checked apart, so a missing
    # one is refused like any other field. Defaulting it to True would let an
    # unlabelled preprint through, which is the exact failure this guards —
    # so the test is presence, not truthiness (formats.missing_fields).
    missing = missing_fields(post, required(post))
    missing += missing_from_entries(post)
    if missing:
        sys.exit(
            f"Refusing to render a {format_name(post.get('post_type'))}. "
            f"Missing required field(s): {', '.join(missing)}.\n"
            "attribution and alt_text are mandatory and peer_reviewed must be "
            "explicit — an unlabelled preprint is a credibility risk. Add "
            "them to the JSON and re-run."
        )

    if bad := unpaired(post):
        sys.exit(f"Refusing to render a {format_name(post.get('post_type'))}: "
                 f"{', '.join(bad)} must read \"Term: line\" — the term, a "
                 "colon and a space, then its line. Fix the JSON and re-run.")
    if "example_post" in spec(post).record:
        example_post(post)
    return post


def example_post(post: dict) -> dict:
    """The published post a glossary term points to as its example.

    Refused unless it is in posts/ and carries published_at: "where we saw
    it" is a claim that this account showed it, and a draft or a rejected
    post was never shown. The stem is a lookup in posts/, never a path — a
    name with a separator in it is refused rather than followed.
    """
    stem = str(post.get("example_post", "")).strip()
    path = POSTS_DIR / f"{stem}.json"
    if not stem or Path(stem).name != stem or not path.is_file():
        sys.exit(f"example_post {stem!r} is not a post in posts/. Name the "
                 "stem of a published post, e.g. "
                 "2026-09-27-why-language-models-hallucinate.")
    try:
        example = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        sys.exit(f"example_post {stem}: {path.name} is not valid JSON: {exc}")
    if not example.get("published_at"):
        sys.exit(f"example_post {stem} has no published_at — only a post "
                 "that went live can be the example. Pick a published one.")
    return example


def count_words(text: str) -> int:
    """Words as a reader counts them: a free-standing dash or bullet is not one.

    2026-10-31: the applier shortened a Signal hook to 12 words, and
    str.split() counted its " — " as a thirteenth, so the budget refused a
    fix that was within it. Every writer — the drafting model, the fact-check,
    the applier — counts words, not punctuation.
    """
    return sum(1 for token in str(text).split()
               if any(ch.isalnum() for ch in token))


def word_budget(post: dict) -> Iterator[tuple[str, int, int]]:
    """(where, words, limit) for every piece of prose that has a budget.

    Walks the format's own sections, so a Breakdown's mechanism steps are
    measured one slide at a time — docs §1's rule is per slide, and a list of
    three steps measured as one string would pass a budget none of them meet.
    A reference's ladder rungs share one slide, so each is held to
    MAX_RUNG_WORDS after its colon.
    """
    yield "hook", count_words(post.get("hook", "")), HOOK_WORD_LIMIT
    ladder = post.get("post_type") == "reference"
    for section in sections(post):
        prose = pieces(post, section)
        for n, piece in enumerate(prose, start=1):
            where = (f"{section.field}[{n}]" if section.many and len(prose) > 1
                     else section.field)
            if ladder and section.field == "items" and n <= len(LADDER):
                yield where, count_words(piece.partition(PAIR)[2]), MAX_RUNG_WORDS
            else:
                yield where, count_words(piece), WORD_LIMIT


def warn_on_length(post: dict) -> None:
    """Word limits are a style rule, so warn rather than fail."""
    for where, count, limit in word_budget(post):
        if count > limit:
            print(f"  warning: {where} is {count} words (limit {limit}) — "
                  f"consider splitting across two slides")


def over_budget(post: dict) -> int:
    """The word budget as a gate, for an edit no person wrote.

    A draft over budget only warns, because a person reads it at the gate.
    review.yml's auto-fix applies a fact-check's replacement with nobody
    reading in between, and on 2026-10-23 the replacement for a catch was 33
    words against 25 — a slide that overflows reached the chat. 1 here
    sends the edit back instead of rendering it.
    """
    over = [(where, count, limit) for where, count, limit in word_budget(post)
            if count > limit]
    for where, count, limit in over:
        print(f"{where} is {count} words; the limit is {limit}. Shorten it by "
              f"deleting words, never by adding a claim.")
    return 1 if over else 0


def hook_size_class(hook: str) -> str:
    """Pick a display size so long hooks shrink instead of overflowing."""
    n = len(hook)
    if n < 45:
        return "xl"
    if n < 75:
        return "lg"
    if n < 110:
        return "md"
    return "sm"


# ---------- the Drop's typographic devices ----------
#
# Every word on a Drop slide is a field of the record, and nothing below
# rewrites one. On 2026-09-28 a hand-typed prototype dropped "than defaults"
# from what_happened and turned "default plans" into "own planner" — the
# design had quietly changed the claim. So these only ever *choose* a span
# of the record's own text to emphasise; `typeset` is the single change to a
# character the slides make, and it is a glyph, not a word.

# "1.81x" set as "1.81×". Only a digit followed by a bare x at a word end:
# "0x1F", "4x4" and "Qwen2-x" are left alone.
MULTIPLIER = re.compile(r"(\d)x\b")

# A figure: a number carrying % or ×/x, or a range of them ("1–10 %" is
# one figure, not a "10 %" to box on its own). "4B" and "15" are not
# figures — they are counts, and the cover does not put a count at 300px.
FIGURE = re.compile(r"\d[\d.,]*(?:[–-]\d[\d.,]*)?\s?(?:%|×|x\b)")


# Words before a figure that make it an estimate or a bound: a struck
# figure cannot carry them, so a hedged figure gets no catch diff.
HEDGE = re.compile(
    r"~|\b(?:estimated|estimate[sd]?|about|around|roughly|approximately|"
    r"nearly|almost|some|up to|over|under|more than|less than|fewer than|"
    r"at least|at most|as much as|as many as)\b", re.IGNORECASE)


LINKING_WORDS = {"of", "the", "a", "an", "to", "in", "on", "for", "and", "or",
                 "per", "at", "by", "with", "from", "than", "as", "is", "was"}


def typeset(text: str) -> str:
    return MULTIPLIER.sub(r"\1×", text or "")


def commands(text: str) -> list[tuple[bool, str]]:
    """A run post's try_it as (is_command, words) pieces: each `backticked`
    span is the line a reader types, and run.html sets it in a terminal box.
    Set in the prose's 60px it read as one sentence with a URL broken through
    it (2026-10-14). Unbalanced backticks mark nothing: the whole text is
    prose, so a stray one cannot box the rest of the sentence."""
    parts = (text or "").split("`")
    if len(parts) % 2 == 0:
        return [(False, text)]
    return [(i % 2 == 1, part.strip()) for i, part in enumerate(parts)
            if part.strip()]


def figure_phrase(text: str) -> str | None:
    """The first figure in `text` with the word after it — "81% faster"."""
    t = typeset(text)
    m = FIGURE.search(t)
    if not m:
        return None
    # The next word travels with the figure ("81% faster") unless it only
    # links it to what follows — a box around "20% of" reads as a typo.
    rest = re.match(r"\s*([\w-]+)", t[m.end():])
    if rest and rest.group(1).lower() in LINKING_WORDS:
        rest = None
    return t[m.start():m.end() + (rest.end() if rest else 0)].strip()


def cover_figure(hook: str) -> dict | None:
    """
    The hook's one figure, and the hook's own words that qualify it: what
    catch_diff() strikes. The cover no longer sets it large (2026-10-24):
    "Anthropic says AI halted attacks in 67% of cases" put "67% of cases"
    at 440px without "Anthropic says", the day after the hedge below, and a
    cover with a figure took a layout no other cover had. The history
    stays because the diff still needs a figure the hook states plainly.

    On 2026-09-28 the cover set "81%" at 300px with no context, where the
    hook said "81% faster — best of 15 tries": the design made the
    best-of-15 result the loudest thing in the post while the catch was
    there to say the model's own picks gave 1.40x. The figure is therefore
    never shown bare — it carries whatever the hook puts after its last
    em dash, or failing that the rest of the clause the figure opens,
    verbatim. And a hook with two figures gets none: "survival rose 8% to
    60%" would set "8%" large, the one number the hook is moving away from.

    A figure hedged before it gets none either. On 2026-10-23 "it runs an
    estimated 70% of websites" set "70%" over "of websites": the qualifier
    only looks after the figure, so the cover stated as fact the estimate
    the fact-check had made the hook say.
    """
    t = typeset(hook)
    found = list(FIGURE.finditer(t))
    if len(found) != 1:
        return None
    m = found[0]
    clause = re.split(r"[.;:,—]", t[:m.start()])[-1]
    if HEDGE.search(clause):
        return None
    if " — " in t:
        qualifier = t.rsplit(" — ", 1)[1]
    else:
        qualifier = re.split(r"[.;:,—]", t[m.end():], maxsplit=1)[0]
    qualifier = qualifier.strip(" .")
    if not qualifier:
        return None
    return {"value": m.group(0).replace(" ", ""), "qualifier": qualifier}


def catch_diff(the_catch: str, figure: dict | None) -> list[dict] | None:
    """
    The catch as a diff — the cover's figure struck through, the corrected
    one below it — but only when the catch names the cover's figure first
    and a second figure after it. Each row's label is the clause of the
    catch that figure sits in, with the figure and its linking verb taken
    out; nothing is paraphrased. Anything less regular gets no diff and the
    catch is shown as plain text, which is always correct.
    """
    if not figure:
        return None
    t = typeset(the_catch)
    found = [m.group(0).replace(" ", "") for m in FIGURE.finditer(t)]
    if len(found) < 2 or found[0] != figure["value"]:
        return None
    clauses = re.split(r"(?<=[;.])\s+", t)

    def label(value: str) -> str:
        clause = next((c for c in clauses if value in c), "")
        words = clause.replace(value, "", 1).strip(" ;.")
        return re.sub(r"^(?:is|was|gave|gives|are)\s+|\s+(?:is|was|gave|gives|are)$",
                      "", words).strip()

    return [{"sign": "−", "value": found[0], "label": label(found[0])},
            {"sign": "+", "value": found[1], "label": label(found[1])}]


def emphasis(text: str, keywords: list[str] | None = None,
             figures_only: bool = False) -> str | None:
    """The span a slide boxes: its first figure phrase, else the first of
    the post's keywords that appears in it, else nothing. A Signal claim
    passes `figures_only`: a boxed phrase cannot wrap, so a long keyword
    there ("Decorrelation stretch") holds the whole claim to its width.
    The cover's hook is never boxed (2026-10-24).

    A keyword match is widened to whole words — "Bunsen burner" inside
    "Bunsen burners" boxes "Bunsen burners", or the box ends mid-word and
    its last letter wraps onto the next line alone."""
    phrase = figure_phrase(text)
    if phrase or figures_only:
        return phrase
    t = typeset(text)
    for k in keywords or []:
        m = re.search(r"(?<!\w)" + re.escape(k) + r"\w*", t, re.IGNORECASE) if k else None
        if m:
            return m.group(0)
    return None


def rhythm(lead: str, support: str, count: int,
           catch: int | None = None) -> list[str]:
    """The field of every slide, from the invariants in CLAUDE.md.

    Written as a rule rather than a list per format, because the rule is what
    makes a longer post still read as the same account:

      - the first and last slides share the lead field — the hook and the CTA
        bookend the post
      - slide 2 is always --cream, the rest slide
      - the catch always drops to --night, and it is the only slide that does
      - everything else alternates support and lead, and no two neighbouring
        slides ever share a field

    At five slides this is lead · cream · support · dark · lead, which is the
    locked Drop rhythm, unchanged — a longer format only ever extends the
    middle, which is the only part it adds.

    `catch` is the 1-based slide the catch is on, defaulting to second from
    last, and 0 for a format that has none. It is a parameter because *where*
    the catch falls is the format's business and only the template knows it:
    a Drop ends catch then CTA, a Breakdown that keeps the recap slide from
    docs §1 ends catch, recap, CTA, and a Signal has no catch at all — the
    dark slide is where a post's caveat goes, and a roundup of five items has
    five of them or none. What is not the format's business is that the catch
    is the dark slide, which is why that is not a parameter.
    """
    count = max(count, MIN_SLIDES)
    if catch != 0:
        catch = count - 1 if catch is None else max(3, min(catch, count - 1))

    fields: list[str] = []
    for slide in range(1, count + 1):
        if slide in (1, count):
            fields.append(lead)                  # the bookends
        elif slide == 2:
            fields.append("cream")               # the rest slide
        elif slide == catch:
            fields.append("dark")
        else:
            # Alternating, expressed as "not what came before" rather than as
            # a counter. A counter puts lead next to the final lead whenever
            # the middle happens to be an odd length — at ten slides with a
            # recap it produced two identical fields in a row, which reads as
            # a duplicated slide rather than as a beat.
            fields.append(lead if fields[-1] == support else support)

    # Looking forward is not enough on its own: the last slide is a fixed
    # lead, and an even-length run before it ends on lead however it started.
    # A Signal of seven, which has no catch to break the run, came out
    # ... pink · pink. So the run is repaired from the right, where the fixed
    # end is, flipping only slides the rhythm leaves free — never a bookend,
    # never the cream rest slide, never the catch.
    free = {n for n in range(3, count)} - {catch}
    for i in range(count - 2, -1, -1):
        if fields[i] == fields[i + 1] and (i + 1) in free:
            fields[i] = support if fields[i] == lead else lead
    return fields


def colorway_pair(name: str | None) -> tuple[str, str]:
    """The (lead, support) hues of a colorway name.

    An unknown name warns and falls back rather than exiting: a wrong hue is
    cosmetic, unlike a missing attribution, and refusing to render would
    throw away the LLM call that produced the draft.
    """
    if name not in COLORWAYS:
        if name:
            print(f"  warning: unknown colorway {name!r} — using "
                  f"{DEFAULT_COLORWAY}. Valid: {', '.join(COLORWAYS)}")
        name = DEFAULT_COLORWAY
    return COLORWAYS[name]


def post_order(directory: Path | None = None) -> list[Path]:
    """Every real post, in the order a reader meets them.

    That order is `published_at` when there is one and the filename's date
    when there is not, so a drafted-but-ungated post sits where it will land
    rather than nowhere. Ties break on the filename, which is what two posts
    drafted the same day get.

    The date-prefix filter is the one resolve-post needs for the same reason:
    posts/era*.json are hand-built fixtures with neither a prefix nor a
    published_at, and they would sort after every real draft.
    """
    directory = directory or POSTS_DIR
    dated = []
    for path in sorted(directory.glob("*.json")):
        if not DATED_NAME.match(path.name):
            continue
        try:
            post = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue          # site.py skips a malformed post; so does this
        dated.append((post.get("published_at") or path.name[:10],
                      path.name, path))
    return [path for _, _, path in sorted(dated)]


def recent_colorways(before: Path | None = None,
                     directory: Path | None = None) -> list[str]:
    """The colorways a reader meets before `before`, oldest first.

    Strictly the predecessors, never merely "the newest other posts": a post
    being re-rendered sits inside posts/ with successors after it, and
    counting one of those would compare it against a post nobody has seen
    yet. A `before` that is not on disk — draft.py asking about the post it
    is about to write — is treated as landing at the end, which is where a
    new draft goes.

    Posts with no recognised colorway are stepped over rather than ending
    the walk, so one malformed neighbour cannot silently disable the rule.
    """
    order = post_order(directory)
    if before is None:
        cut = len(order)
    else:
        before = Path(before).resolve()
        cut = next((i for i, path in enumerate(order)
                    if path.resolve() == before), len(order))

    names = []
    for path in order[:cut]:
        try:
            name = json.loads(path.read_text()).get("colorway")
        except (OSError, json.JSONDecodeError):
            continue
        if name in COLORWAYS:
            names.append(name)
    return names


def vary(chosen: str, recent: Sequence[str]) -> str:
    """`chosen`, unless the post before it already had that field.

    `recent` is the colorways a reader met before this post, oldest first
    (recent_colorways()); its last entry is the post just before.

    rhythm() refuses to put the same field on two neighbouring slides. This
    is that rule one level up, and it exists for the same reason: two posts
    running in the same hue read as one post in the grid, and the grid is
    the whole point of the palette rotating at all.

    It cost three posts before it existed — 2026-09-18 materials, 09-19
    biohybrid robotics and 09-20 applied thermodynamics all mapped to
    `ember`, and shipped as three amber posts in a row. Topic alone cannot
    avoid this: a science feed clusters, and four families divided among
    everything published means neighbours collide often.

    The substitute is the family whose colours the reader has gone longest
    without seeing, among those whose pair differs from the previous post's.
    It used to be the next family in COLORWAYS order, and on a tech-first
    account that meant signal's substitute was always orbit: from 09-27 to
    10-14 the grid was 8 pink, 6 sky, 2 blush and no olive-led post at all
    (owner's call, 2026-10-15: all four families, the topics still tech).
    Ties, and a family never seen, break by COLORWAYS order from `chosen`.
    Deterministic, so the same queue always renders the same way and a test
    can say what it must do. The subject keeps its own family whenever the
    post before it leaves that family free — this only ever fires on a
    collision.
    """
    # Compared by the colours the reader sees, not the family name: two
    # families can wear the same pair (ember and signal, since 2026-09-30).
    previous = recent[-1] if recent else None
    if previous is None or COLORWAYS.get(chosen) != COLORWAYS.get(previous):
        return chosen
    pairs = [COLORWAYS.get(name) for name in recent]

    def last_seen(name: str) -> int:
        pair = COLORWAYS[name]
        return max((i for i, p in enumerate(pairs) if p == pair), default=-1)

    order = list(COLORWAYS)
    at = order.index(chosen) if chosen in COLORWAYS else 0
    cycle = [order[(at + step) % len(order)] for step in range(1, len(order))]
    free = [name for name in cycle if COLORWAYS[name] != COLORWAYS[previous]]
    return min(free, key=last_seen) if free else chosen
    order = list(COLORWAYS)
    at = order.index(chosen) if chosen in COLORWAYS else 0
    for step in range(1, len(order)):
        candidate = order[(at + step) % len(order)]
        if COLORWAYS[candidate] != COLORWAYS[previous]:
            return candidate
    return chosen


def slide_fields(name: str | None, count: int = 5,
                 catch: int | None = None) -> tuple[str, list[str]]:
    """Resolve a colorway to (lead hue, one field class name per slide)."""
    lead, support = colorway_pair(name)
    return lead, rhythm(lead, support, count, catch)


# The formats whose templates route every fixed word through `t`, and so can
# render as Spanish slides (--lang es). The rest would come out half English.
SPANISH_FORMATS = ("drop", "breakdown")


def translator(lang: str = "en"):
    """The templates' `t(en, es)`: fixed template copy in the slide's
    language. Every environment that loads slide_parts.html registers it."""
    return (lambda en, es: es) if lang == "es" else (lambda en, es: en)


def spanish(post: dict) -> dict:
    """The record with its `es` block's text in place of the English.

    Only the fields formats.es_fields() names — the ones translate.py writes
    — so the credit, the source and the flags stay as they are. Refused
    rather than half-done: a slide with one English paragraph left in is not
    a test of a Spanish carousel. translate.stale_reason() is the one
    definition of a usable block; imported here because translate.py
    imports this module at load.
    """
    from translate import stale_reason
    if (name := format_name(post.get("post_type"))) not in SPANISH_FORMATS:
        sys.exit(f"--lang es renders {', '.join(SPANISH_FORMATS)} only; this "
                 f"is a {name}, whose template still has English copy.")
    if reason := stale_reason(post):
        sys.exit(f"No usable Spanish: {reason}. Run `python src/translate.py "
                 f"<post>` first, and read what it prints.")
    es = post["es"]
    out = dict(post)
    for field in es_fields(post):
        if es.get(field):
            out[field] = es[field]
    # Highlight words chosen for the English text would never match the
    # Spanish; the figure in the hook still gets its box.
    out["keywords"] = []
    return out


def render_html(post: dict, colorway: str | None = None,
                template: str | None = None, lang: str = "en") -> str:
    """The post in its format's template, or in `template` when named.

    reel.py names reel.html: the same context — flag, hook size, lead, rhythm
    — so the reel cannot come out in different colours or without the flag.
    """
    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(["html"]),
    )

    lead, support = colorway_pair(colorway or post.get("colorway"))

    # Built as a dict rather than splatted as **post: a post JSON carrying a
    # key that collides with one of the computed values would otherwise raise
    # "got multiple values for keyword argument".
    context = dict(post)
    context.update(
        # Not `not post["peer_reviewed"]`: a Signal has no such field,
        # and formats.py is what knows that a roundup's flags belong to
        # its items. signal.html never reads this.
        show_preprint_flag=post_preprint_flag(post),
        # The cover says what an unreviewed source is when it is not a
        # preprint. Post-level only, like the flag; a Signal labels items.
        show_announcement=not spec(post).entries and announcement(post),
        show_news_report=not spec(post).entries and news_report(post),
        show_incident_report=not spec(post).entries and incident_report(post),
        hook_size=hook_size_class(post.get("hook", "")),
        font_dir=(REPO_ROOT / "fonts").as_uri(),
        lead=lead,
        support=support,
    )
    if "example_post" in spec(post).record:
        context["example_from"] = example_post(post)
    context["diff"] = catch_diff(post.get("the_catch", ""),
                                 cover_figure(post.get("hook", "")))
    env.filters["typeset"] = typeset
    env.filters["commands"] = commands
    env.filters["emphasis"] = (lambda text, figures_only=False:
                               emphasis(text, post.get("keywords"), figures_only))
    # The template calls this with its own slide count: it is the only thing
    # that knows how many it has, and this is the only thing that knows what
    # colour they go in.
    env.globals["PAIR"] = PAIR
    env.globals["LADDER"] = LADDER
    env.globals["t"] = translator(lang)
    context["lang"] = lang
    # signal.html labels each item by these, so a roundup cannot hold a
    # second opinion of what a preprint is.
    env.tests["preprint"] = preprint
    env.tests["announcement"] = announcement
    env.tests["news_report"] = news_report
    env.globals["rhythm"] = (lambda count, catch=None:
                             rhythm(lead, support, count, catch))
    # Fetched after the filters and globals are registered: Jinja resolves a
    # filter when it compiles a template, so a format that uses `typeset`
    # outside a slide_parts macro fails to load if it is fetched first.
    template = env.get_template(template or template_for(post.get("post_type")))
    return template.render(context)


@contextmanager
def open_page(html: str,
              size: tuple[int, int] = (SLIDE_W, SLIDE_H)) -> Iterator[Page]:
    """
    A Chromium page with the slides loaded and the webfonts settled.

    The page has to be loaded from file://, not injected with set_content():
    Chromium refuses local subresources on an about:blank page ("Not allowed
    to load local resource"), so the self-hosted fonts drop out silently and
    the slides render in a fallback face.

    proof.py measures the same page this screenshots, which is the point of
    it living here: a layout checked in a differently-built page is a layout
    nobody checked. reel.py opens it at the reel's 9:16 size for that reason.
    """
    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        page_file = Path(tmp) / "slides.html"
        page_file.write_text(html)

        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": size[0], "height": size[1]},
            device_scale_factor=1,
        )
        page.goto(page_file.as_uri(), wait_until="load")
        page.wait_for_timeout(600)          # let webfonts settle
        # A template with a layout pass (slides_layout.js) measures glyphs and
        # moves boxes after the fonts load; it sets window.__ready false at
        # parse and true when done. Templates without one never set it.
        page.wait_for_function("window.__ready !== false", timeout=15_000)
        error = page.evaluate("window.__layoutError || null")
        if error:
            raise RuntimeError(
                f"The template's layout pass failed, so the slides would "
                f"render half-laid-out. Fix templates/slides_layout.js:\n{error}")
        try:
            yield page
        finally:
            browser.close()


def shoot(html: str, outdir: Path) -> list[Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    with open_page(html) as page:
        # Document order, not a list of ids: the template decides how many
        # slides a format has, and a new one must not need editing here.
        slides = page.query_selector_all(".slide")
        if len(slides) < MIN_SLIDES:
            sys.exit(f"The template rendered {len(slides)} .slide element(s). "
                     f"A post needs at least {MIN_SLIDES} — the two bookends, "
                     f"the rest slide and the catch. Check the template.")
        for i, el in enumerate(slides, start=1):
            out = outdir / f"slide-{i}.png"
            el.screenshot(path=str(out))
            written.append(out)
            print(f"  wrote {shown(out)}")

    return written


# The stills as one PDF, a page per slide: LinkedIn posts a carousel as a
# document, and that is where the clients of the build services are. Named
# here and in telegram.CAROUSEL_PDF, which may not import this module.
CAROUSEL_PDF = "carousel.pdf"


def carousel_pdf(slides: list[Path], outdir: Path) -> Path | None:
    """Bind the rendered PNGs into outdir/carousel.pdf, or say why not.

    Built from the stills rather than by printing the slide page: print
    layout drops the WebGL backdrop and re-flows the layout pass, so a
    printed page would be a carousel nobody proofed. The PDF is a copy for
    another channel, never the gate's, so a failure here warns and the
    render still succeeds.
    """
    out = outdir / CAROUSEL_PDF
    pages = "".join(f'<img src="{s.resolve().as_uri()}">' for s in slides)
    html = ("<!doctype html><meta charset=utf-8><style>"
            f"@page{{size:{SLIDE_W}px {SLIDE_H}px;margin:0}}"
            "html,body{margin:0}"
            f"img{{display:block;width:{SLIDE_W}px;height:{SLIDE_H}px;"
            "break-after:page}</style>" + pages)
    try:
        with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
            # From file://, for open_page()'s reason: about:blank may not
            # load local images.
            page_file = Path(tmp) / "carousel.html"
            page_file.write_text(html)
            browser = p.chromium.launch()
            try:
                page = browser.new_page()
                page.goto(page_file.as_uri(), wait_until="load")
                page.pdf(path=str(out), width=f"{SLIDE_W}px",
                         height=f"{SLIDE_H}px", print_background=True,
                         margin={"top": "0", "right": "0",
                                 "bottom": "0", "left": "0"})
            finally:
                browser.close()
    except Exception as exc:          # a side copy must not fail the render
        print(f"  warning: no {CAROUSEL_PDF} ({exc}). The slides are fine; "
              f"bind the PNGs by hand if LinkedIn needs this one.")
        out.unlink(missing_ok=True)
        return None
    print(f"  wrote {shown(out)}")
    return out


# The moving backdrop (templates/slides_layout.js) loops every
# window.__backdropLoop ms. Each slide is filmed over exactly one loop, so
# the clip repeats seamlessly in the carousel.
MOTION_FPS = 30


def film(html: str, outdir: Path) -> list[Path]:
    """One looping MP4 per slide, beside its PNG, for a moving carousel.

    Frames are stepped, not recorded, for the reason reel.py gives: the same
    post gives the same video. JPEG frames rather than PNG because encoding
    was most of the time, and the video is lossy anyway. Only the slide being
    filmed is repainted each frame. No ffmpeg or no WebGL is a warning, not a
    failure: the still carousel is complete without motion.
    """
    encoder = shutil.which("ffmpeg")
    if not encoder:
        print("  warning: ffmpeg is not installed, so no motion clips. It is "
              "free: `brew install ffmpeg` or `sudo apt-get install -y ffmpeg`.")
        return []
    written: list[Path] = []
    with open_page(html) as page:
        loop = page.evaluate("window.__backdropLoop || 0")
        if not loop:
            print("  warning: the backdrop did not draw (no WebGL in this "
                  "browser), so no motion clips — the PNGs are unaffected.")
            return []
        for i, el in enumerate(page.query_selector_all(".slide"), start=1):
            out = outdir / f"slide-{i}.mp4"
            proc = subprocess.Popen(
                [encoder, "-y", "-loglevel", "error",
                 "-f", "image2pipe", "-framerate", str(MOTION_FPS), "-i", "-",
                 # JPEG frames are full-range; Instagram expects TV range,
                 # and left as yuvj420p the colours shift on upload.
                 "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p",
                 "-c:v", "libx264", "-crf", "18",
                 "-movflags", "+faststart", str(out)],
                stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            for f in range(loop * MOTION_FPS // 1000):
                page.evaluate("([t, el]) => window.__backdrop(t, el)",
                              [f * 1000 / MOTION_FPS, el])
                proc.stdin.write(el.screenshot(type="jpeg", quality=92))
            proc.stdin.close()
            if proc.wait() != 0:
                err = proc.stderr.read().decode(errors="replace").strip()
                sys.exit(f"ffmpeg failed on {out.name}: {err or 'no output'}. "
                         f"Check the ffmpeg install has libx264, or re-run "
                         f"with --no-motion for stills only.")
            written.append(out)
            print(f"  wrote {shown(out)}")
    return written


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("post", help="path to the post JSON")
    ap.add_argument("--outdir", default=None, help="where to write PNGs")
    ap.add_argument("--colorway", default=None, choices=sorted(COLORWAYS),
                    help="override the colorway in the JSON")
    ap.add_argument("--no-motion", action="store_true",
                    help="stills only: skip the looping MP4 per slide")
    ap.add_argument("--lang", default="en", choices=("en", "es"),
                    help="es: the slides in the post's Spanish (a Drop or a "
                         "Breakdown), into output/<stem>-es")
    ap.add_argument("--budget", action="store_true",
                    help="check the word budget only, render nothing: exit 1 "
                         "when a field is over its limit")
    args = ap.parse_args()

    post_path = Path(args.post)
    if not post_path.is_absolute():
        post_path = REPO_ROOT / post_path
    if not post_path.exists():
        sys.exit(f"No such post file: {post_path}")

    post = load_post(post_path)
    if args.lang == "es":
        post = spanish(post)
    if args.budget:
        return over_budget(post)
    warn_on_length(post)

    suffix = "-es" if args.lang == "es" else ""
    outdir = (Path(args.outdir) if args.outdir
              else DEFAULT_OUT / f"{post_path.stem}{suffix}")
    if not outdir.is_absolute():
        outdir = REPO_ROOT / outdir

    print(f"Rendering {post_path.name} → {outdir}")

    # draft.py applies vary() to what it writes, but a Breakdown is written
    # by hand and never passes through it — 2026-09-20's was the third amber
    # post in a row for exactly that reason. This is the same rule as a
    # warning rather than a rewrite, because render.py renders the record it
    # was given: say it, and let --colorway be the answer.
    used = args.colorway or post.get("colorway")
    recent = recent_colorways(post_path)
    if used and recent and used == (before := recent[-1]):
        print(f"  warning: {post_path.name} is the second {before} post in a "
              f"row — the post before it has the same field. Re-render with "
              f"--colorway {vary(used, recent)} to break the run.")
    # How many slides, not whether: a Signal flags per item, so "ON" alone
    # said nothing about which of five claims is unreviewed.
    if flags := preprint_claims(post):
        print(f"  preprint flag ON — {flags} slide{'s' * (flags != 1)} "
              f"must carry it")
    elif announcement(post):
        print("  announcement — the cover says it is not a peer-reviewed "
              "study; check that the source really has no paper behind it")
    elif news_report(post):
        print("  news report — the cover says it is not a peer-reviewed "
              "study; check the report against what it covers")
    elif incident_report(post):
        print("  incident report — the cover says it is the incident's own "
              "report, not a peer-reviewed study")

    html = render_html(post, args.colorway, lang=args.lang)
    written = shoot(html, outdir)
    carousel_pdf(written, outdir)
    # Stale clips from an earlier render must not ride along with new stills.
    for old in outdir.glob("slide-*.mp4"):
        old.unlink()
    clips = [] if args.no_motion else film(html, outdir)

    # The caption and alt text are needed at posting time, so drop them
    # next to the images rather than making you dig back into the JSON.
    # Hashtags ride with the caption so the top block pastes into Business Suite
    # in one go, rather than being retyped from the JSON.
    tags = " ".join(post.get("hashtags") or [])

    # One credit for a Drop or a Breakdown, one per item for a Signal —
    # §7.3 makes attribution mandatory per source, and a roundup has five.
    credits = ([f"{e['attribution']}\n{e['source_url']}"
                for e in entries(post)]
               or [f"{post['attribution']}\n{post['source_url']}"])

    sidecar = outdir / "caption.txt"
    sidecar.write_text(
        f"{post.get('caption', '')}\n"
        + (f"\n{tags}\n" if tags else "")
        + f"\n--- ALT TEXT ---\n{post['alt_text']}\n\n"
        + "--- ATTRIBUTION ---\n" + "\n\n".join(credits) + "\n"
    )
    print(f"  wrote {shown(sidecar)}")
    print(f"\nDone. {len(written)} slides"
          + (f", {len(clips)} motion clips." if clips else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
