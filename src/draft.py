#!/usr/bin/env python3
"""
Layer 3: turn the top queued item into a post JSON that render.py accepts.

Takes the highest-scoring row with status "queued", fetches the source
article, resolves the paper behind it, and asks the LLM for the strict JSON
contract in CLAUDE.md. Writes posts/<date>-<slug>.json and marks the row
"drafted".

`--signal` walks five rows instead of one and writes a Signal — the weekly
roundup. It is the same walk, the same Crossref detour and the same code
ownership of the credit and the preprint flag, applied per item rather than
per post, and one LLM call writes all five claims. The queue is where those
items come from because it already holds far more rows above the scoring
threshold than ever get drafted, and every one that is not picked stays
there (docs §1, The Signal). The order the sources go into the prompt is
the queue's score order and the model is told not to change it: that index
is the only thing tying a claim to its attribution.

Usage:
    python src/draft.py
    python src/draft.py --row 47            # draft a specific sheet row
    python src/draft.py --url https://...   # draft an evergreen source
    python src/draft.py --signal            # the weekly roundup, top 5 rows
    python src/draft.py --dry-run           # print the JSON, write nothing
    python src/draft.py --reject posts/X.json --reason "..."
                                            # retire a waiting draft (redraft.yml)

Environment: same as score.py (LLM_PROVIDER, GEMINI_API_KEY / GROQ_API_KEY,
GOOGLE_SHEET_ID, GOOGLE_SHEETS_CREDENTIALS).

Most feeds are news coverage, not papers. Coverage simplifies the mechanism,
overstates what the result overturns, and quotes whoever gave the interview —
who is often a senior author and sometimes not an author at all. So before
drafting, this pulls the DOI off the page and asks Crossref who actually
wrote the thing; the abstract, when Crossref has one, goes to the model as
the primary source with the coverage demoted to context.

Three things are decided in code rather than left to the model, because
they are the fields that damage the account if they are wrong:

  - source_url is copied from the sheet. A model asked for a URL will
    produce a plausible one that 404s.
  - attribution is built from the Crossref author list when the paper
    resolves. Failing that it must come from the fetched text, falling back
    to the outlet name rather than inventing a citation.
  - peer_reviewed follows the Crossref record type, which catches a preprint
    reported on a news domain — the case the host check below cannot see —
    and a preprint host then forces it False regardless.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import Counter
from collections.abc import Iterator
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import llm                       # forwards per LLM_PROVIDER, failing over (llm.py)
from evergreen import QUEUE, credit, source_url
from evergreen import rows as queue_rows
from formats import by_hand, format_name, hashtags
from formats import entries as format_entries
from formats import (missing_fields, missing_from_entries,
                     required as format_required)
from ingest import (COLUMNS, MAX_STORY_AGE_DAYS, check_unmoved, open_sheet,
                    story_age_days)
from papers import (CONTENT_RE, SCRIPT_RE, TAG_RE, citation, fetch_article, fetch_limits,
                    fetch_readme, resolve_paper, source_text)
from render import (COLORWAYS, DEFAULT_COLORWAY, HOOK_WORD_LIMIT, WORD_LIMIT,
                    post_order, recent_colorways, vary, warn_on_length)
from score import axes_mean
from verify_feeds import (announcement_prefixes, report_prefixes,
                          secondary_sources, url_key)
from wording import problems as wording_problems

REPO_ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = REPO_ROOT / "posts"
EVERGREEN_QUEUE = QUEUE
# How every post sounds. A doc rather than prompt text so a person can edit
# the voice without touching code; weekly.py's brief points Claude at the
# same file. See docs/decisions/voice-and-selection.md.
VOICE_GUIDE = REPO_ROOT / "docs" / "voice.md"

# docs §1: five items, one slide each. A Signal is five sources in one
# prompt, so each gets a fraction of a Drop's budget — one sentence per item
# needs the result, not the whole article, and five full ones would be 30k
# characters against a free tier for five lines of output.
SIGNAL_ITEMS = 5
# The fewest a Signal goes out with when the queue runs out of rope before
# SIGNAL_ITEMS. On 2026-10-17 the walk found four labelled items, spent its
# budget on the fifth and failed the day's run; four items is still a
# roundup, and a missed Saturday is not. Below this it still stops.
SIGNAL_MIN_ITEMS = 3
SIGNAL_SOURCE_CHARS = 1500
# An item claim is a hook, not a body field: signal.html sets it in 66px
# display type, where WORD_LIMIT's 25 words overflow the frame. proof.py
# measures the rendered box either way; this is what keeps the model from
# writing past it in the first place.
CLAIM_WORD_LIMIT = HOOK_WORD_LIMIT

# peer_reviewed is False for these no matter what Crossref or the model says.
PREPRINT_HOSTS = ("arxiv.org", "biorxiv.org", "medrxiv.org", "chemrxiv.org",
                  "ssrn.com", "researchsquare.com", "preprints.org",
                  "osf.io", "hal.science")

# Where each company publishes its own announcements: the `announces`
# prefixes in feeds/*.yaml. The twin of PREPRINT_HOSTS — a page on a
# preprint server is a preprint whatever the model says, and a page under
# one of these with no paper behind it is its maker's announcement. See
# maker_announcement().
MAKER_PREFIXES = announcement_prefixes()
# Where news outlets publish their reporting: the `reports` prefixes, the
# third twin. A page under one of them with no paper is a news report. See
# news_report().
REPORT_PREFIXES = report_prefixes()
HREF_RE = re.compile(r"""href=["']([^"']+)["']""", re.I)
CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.I)


def lead_cve(page: str) -> str:
    """The first CVE id a page's text names, upper-cased, or "".

    A security fix has no DOI and its vendor's advisory is rarely the page
    drafted from, so two outlets' reports of one patch shared no key. On
    2026-11-16 "Another story" drafted November's Patch Tuesday from Krebs,
    then a Chrome zero-day, then the same Patch Tuesday from
    BleepingComputer. Both reports lead with CVE-2026-124194, the exploited
    Outlook bug; the Chrome story leads with its own.

    The first id only, and from the raw page: BleepingComputer sets its CVEs
    in styled paragraphs that papers.paragraphs() skips, and a roundup names
    other makers' fixes after its own — the first two ids on Krebs's page
    would have claimed the Chrome story too. A site whose header carried a
    CVE ahead of the article would key every story on it; a wrong match
    only skips a row, like announced_links().

    Text, not markup: scripts and tags are dropped first. The same day the
    redraft after that took Chrome's zero-day from BleepingComputer, which
    the gate had turned down from Malwarebytes that morning. Malwarebytes
    writes its WordPress tags into the article's class attribute and its
    JSON-LD keywords ahead of the text, and one tag was a typo,
    "tag-cve-2026-12350" for CVE-2026-125350, so the two reports of one
    flaw kept different keys.
    """
    found = CVE_RE.search(TAG_RE.sub(" ", SCRIPT_RE.sub(" ", page or "")))
    return found.group(0).upper() if found else ""

# What a *draft* needs on top of what render.py will refuse to render
# without. formats.py owns the rest, per format, and is asked for it —
# this used to name a Drop's body fields, which made it a fourth copy of
# that table and the reason a Signal could not come out of this file at all.
#
#   domain   — required here though formats.py has it optional: drop.html
#              prints it on every slide and the archive translates it, so a
#              drafted post without one is a post with a hole in it.
#   caption  — needed to *post*, not to render. render.py is right not to
#              care; this is the file that writes caption.txt.
DRAFTED = ("post_type", "domain", "caption")

# owner/repo on the three hosts papers link code from. Deeper paths are
# dropped: a slide prints the repo, and /tree/main/... is noise on it.
# huggingface.co/papers/<id> is the paper again, not code.
CODE_URL_RE = re.compile(
    r"https?://(?:www\.)?(?:github\.com|gitlab\.com|huggingface\.co)"
    r"/(?!papers/)(?:(?:datasets|spaces)/)?[\w.-]+/[\w.-]+", re.I)
# How many cover lines the model offers. Three, because the gate message
# lists them and hook.yml's input is a choice of that many.
HOOK_CHOICES = 3
OG_TITLE_RE = re.compile(r"<meta[^>]*og:title[^>]*>", re.I)
TITLE_TAG_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)

# The alt_text line is specific about what the slides are not, because the
# model otherwise writes what a science post's images would normally be —
# "JWST images of IC 348 with highlighted candidates and spectra" — and
# drop.html has no <img> and no background-image. That is a screen-reader user
# being told about a photograph that is not there, and it had to be corrected
# by hand (3c1b29d) before this line existed.
PROMPT = """You write posts for @gummietech, an Instagram account explaining \
science, technology and engineering to a smart non-expert audience.

Write a five-slide carousel about the item below (six when what_to_do is \
not empty). Return ONLY a JSON object, \
no prose and no code fences, with exactly these keys:

{{
  "post_type": "drop",
  "domain": "<2-3 word field label, e.g. AI research, chips, databases>",
  "colorway": "<the palette family whose subject matches this story: signal \
(AI, agents, models), orbit (software, programming, developer tools, quantum \
computing), bloom (data, cloud, infrastructure, security, the web), ember \
(hardware, chips, robotics, energy, materials, space). Use exactly one of \
those four words. If none clearly fits, use signal>",
  "hooks": ["<three cover lines for the same story, each at most \
{hook_limit} words, each a different angle, each in everyday words a reader \
would say out loud. 1: a sentence that starts from the product, object or \
habit the story is actually about, named concretely — never an analogy or \
comparison the text does not draw itself. If the text names no such thing, \
hook 1 is what happened instead. 2: what happened, said the way you would \
tell a friend. 3: a sentence built on the key number, exactly \
as the text states it, with its scope and baseline, and in a maker's \
announcement as the maker's claim ('Google says') — never converted \
('half', 'as thin as') or read as something it is not. If no number reads \
plainly without a specialist, a sentence on what the result shows instead. \
Every hook is a whole sentence, never a bare name or figure. No questions, no 'scientists say', no hype, no jargon, and no \
claim the text does not support — a person picks one of these for the cover>"],
  "what_happened": "<at most {word_limit} words. What happened, in plain \
words, starting from what the reader knows. A technical term only if the \
same sentence says what it means>",
  "why_it_matters": "<at most {word_limit} words. What the text says this \
changes or makes possible, in plain words and no stronger than the text puts \
it: what people can do or use if the text says so, otherwise what the \
result shows. Concrete, never 'implications for the field', and never a use \
the text does not name>",
  "what_to_do": "<at most {word_limit} words, or an empty string. Only when \
the text itself tells readers a concrete step to protect themselves or fix \
something: update to a version it names, turn off a setting it names, change \
a password, check for a sign it describes, avoid a message it describes. \
Written as the step, plainly ('Update Chrome to version 157'), with every \
version, setting and name exactly as the text gives them. Never a step the \
text does not give, never general advice ('use strong passwords', 'stay \
safe'), and never a step for a product the reader cannot get. If the text \
gives no such step, return an empty string: the slide is left out>",
  "the_catch": "<at most {word_limit} words. A real limitation stated in the \
source: sample size, conditions, what was not tested. For a company's or \
project's own announcement: what the maker says it cannot do yet, where it \
falls short, or what it was not tested on — never its price, its rollout or \
its schedule, which are not limitations of the work. If something the story \
depends on is only promised for later — weights, a paper, wider access — \
that is the catch. Never invent one, and never overstate it. If the text you \
were given states no limitation at all, return an empty string here: an empty \
catch is held and written from the full source, an invented one is a false \
claim on the credibility slide>",
{extra}  "caption": "<two sentences. The first states the finding and carries the \
words a reader would actually search for, spelled out in plain prose — \
Instagram indexes caption text, so the keywords earn their place here and \
not only in the hashtags. The second is a question to the reader about the \
finding that takes one word or one memory to answer: a choice between two \
things ('local or in the cloud?') or their own experience ('has a deploy \
ever done this to you?'), never 'how will this change...'. It suggests no \
use the text does not name, and the caption ends on it>",
  "keywords": ["<3 short topic keywords>"],
  "hashtags": ["#<4 hashtags, lowercase, last one #gummietech>"],
  "alt_text": "<one sentence describing the carousel for screen readers. \
The slides carry no photographs, charts or diagrams: each one is a flat \
colour field with the post's own words on it. Say what the carousel says, \
never what it depicts>",
  "attribution": "<'Surname et al., Journal (Year)' if the text names authors \
and a journal; 'Surname et al., Outlet (Year)' if it names authors and no \
journal, as a company blog post signed by its engineers does; otherwise the \
publishing organisation's name. Use only names that appear in the text \
below. Never guess>",
  "peer_reviewed": <true if this is published in a peer-reviewed journal, \
false otherwise>,
  "announcement": <true only if the text reports no study at all: a company, \
project or person announcing their own product, model, release or work. \
false if it reports a paper, a preprint or any research study, even one \
covered by a news site>
}}

Rules:
- Every claim must be supported by the text below. If the text does not say \
it, do not write it.
- No numbers that do not appear in the text.
- Where a PAPER section appears below, it outranks the coverage. Coverage \
simplifies mechanisms, overstates what a result overturns, calls a shared \
result the first, and quotes researchers who did not write the paper. \
"First", "only" and "record" come from the paper or not at all. Never credit the work to a name \
that is not in the paper's author list, and never describe the method in \
terms the paper contradicts.
- Every hook is held to the rules below, not only the first: any one of \
them may end up on the cover.
- the_catch is the credibility slide. Prefer a limitation the paper states \
about itself. A weak but true limitation beats a strong invented one, and \
an empty the_catch beats both when the text states none. Do not supply one \
from general knowledge — what other products do, what labs usually lack, \
what is typical of the field.
- When the source is its maker's own announcement (announcement true), every \
figure and every comparison on every slide, hook and caption is the maker's \
own claim and must say so: "OpenAI says", "in Mistral's tests", "Google \
says". A maker's number stated as plain fact is a false claim of \
independence.
- No word that dates the story: never "just", "today", "now", "new", \
"latest", "lately" or "this week". You do not know today's date.
- Plain words never cost a qualifier. Keep every hedge the source uses \
("expects", "may", "aims to"), every scope ("in simulations", "on one \
benchmark", "per task", "from Chrome 155") and every baseline ("than \
GPT-5.6 Sol"). A number without its scope and baseline is a different claim.
- Never explain what a number means ("meaning...", "so...") and never join \
two facts with "because", "so" or "letting" unless the source itself makes \
that link.
- A promise is not a release. What the maker says will come later stays in \
the future tense, and nothing may read as available that is not available \
yet. "You" and "your" only for what any reader can actually do.
- Write every field in the voice below. Where it and these rules ever \
disagree, these rules win.

VOICE GUIDE:
{voice}

Source: {source}
Title: {title}
URL: {url}

{text}"""


SIGNAL_PROMPT = """You write posts for @gummietech, an Instagram account \
explaining science, technology and engineering to a smart non-expert audience.

Write this week's Signal: a ranked roundup of {count} results, one slide \
each. Return ONLY a JSON object, no prose and no code fences, with exactly \
these keys:

{{
  "domain": "<2-3 word label for the carousel as a whole, e.g. This week, \
Research roundup>",
  "colorway": "<the palette family matching the week's dominant subject: \
signal (AI, agents, models), orbit (software, programming, developer tools, \
quantum computing), bloom (data, cloud, infrastructure, security, the web), \
ember (hardware, chips, robotics, energy, materials, space)>",
  "hook": "<the cover line, {hook_limit} words maximum: the one result a \
reader who uses technology every day would most want to hear about, from \
whichever source that is, as a teaser, then how many more follow. e.g. 'A \
brain implant decoded speech and gesture — plus {more} more'. It must be \
supported by that one source alone, in everyday words: a cover full of \
jargon is scrolled past. A cover that says the same thing every week is a \
cover nobody stops for>",
  "items": [
    {{"claim": "<the result in one sentence, {claim_limit} words maximum>",
      "attribution": "<who did the work: 'Surname et al., Journal (year)'>"}}
  ],
  "caption": "<2-3 sentences for the Instagram caption, ending in a question \
that takes one word or one memory to answer: a choice between two of the \
results, or the reader's own experience — never 'which will reshape...'>",
  "keywords": ["<3-5 search terms>"],
  "hashtags": ["#<4 hashtags, lowercase, mixing broad and niche, last one #gummietech>"],
  "alt_text": "<one sentence describing the carousel for a screen reader. \
It is text on flat colour fields — there are no photographs, charts or \
diagrams on these slides. Describe what the slides say, not what a science \
post's images would normally be.>"
}}

Rules:
- "items" must have exactly {count} entries, in the SAME ORDER as the \
sources below. Do not reorder, merge, drop or add. Item 1 is source 1.
- Each claim is one specific result, in plain words, with the number in it \
where there is one. "A brain implant decoded speech and gesture from one \
253-electrode array", not "researchers made progress on brain implants".
- No claim may overstate what its source says. This is a reference carousel; \
a reader saves it to look something up later.
- Write "attribution" from the source text as 'Surname et al., Journal \
(year)'. Never invent one — if the text does not say who did the work, name \
the outlet once, as 'Outlet (year)': never 'Outlet, Outlet (year)'.
- Do not write a caveat slide. This format has no catch slide; a roundup has \
five caveats or none.
- Write the hook, every claim and the caption in the voice below. Where it \
and these rules ever disagree, these rules win.

VOICE GUIDE:
{voice}

{sources}"""


def voice() -> str:
    """docs/voice.md from its first `##` heading on, pasted into every prompt
    this file sends. What comes before is a note to the person editing it."""
    try:
        text = VOICE_GUIDE.read_text()
    except OSError as exc:
        sys.exit(f"Could not read {VOICE_GUIDE.relative_to(REPO_ROOT)} "
                 f"({exc.strerror}). It is the voice every draft is written "
                 "in; restore it from git (`git checkout -- docs/voice.md`).")
    start = text.find("\n## ")
    return (text[start:] if start >= 0 else text).strip()


def signal_sources(picks: list[dict]) -> str:
    """The numbered source block a Signal is drafted from.

    Numbered because the index is the only thing tying a claim back to its
    credit and its URL — validate_signal refuses a reply of the wrong length
    for the same reason. The paper comes first where Crossref resolved one,
    exactly as it does for a Drop, and is trimmed hard: this is one prompt
    carrying five sources and it buys five sentences.
    """
    blocks = []
    for n, pick in enumerate(picks, start=1):
        item = pick["item"]
        text = source_text(pick["paper"], pick["article"], item["summary"])
        # The Drop prompt's rule on a maker's claims, per item: only code
        # knows which of five sources is an announcement.
        kind = ("Kind: the maker's own announcement, not a study. Every "
                "figure and comparison in its claim is the maker's: say so "
                "('OpenAI says', 'in Mistral's tests').\n"
                if maker_announcement(pick["paper"], item["url"])
                else "Kind: a news outlet's report, not a study. Credit the "
                "outlet. A figure the report attributes to a company is "
                "that company's claim: say so ('Google says').\n"
                if news_report(pick["paper"], item["url"]) else "")
        blocks.append(f"--- SOURCE {n} ---\n"
                      f"{kind}"
                      f"Outlet: {item['source']}\n"
                      f"Headline: {item['title']}\n"
                      f"URL: {item['url']}\n\n"
                      f"{text[:SIGNAL_SOURCE_CHARS]}")
    return "\n\n".join(blocks)


def parsed(reply: str) -> dict:
    """The model's JSON, or a stop that says to re-run."""
    try:
        post = json.loads(reply.strip())
    except json.JSONDecodeError:
        sys.exit(f"The model did not return JSON:\n{reply[:400]}\n"
                 "Re-run to try again.")
    if not isinstance(post, dict):
        sys.exit(f"The model returned {type(post).__name__}, not a JSON "
                 "object. Re-run to try again.")
    return post


# A reply can be valid JSON and still hollow: on 2026-10-09 Groq's
# gpt-oss-120b returned every drafted field empty for row 15374, and the same
# prompt on the same row came back whole minutes later. It is the model, not
# the story, so one more call is the fix; a second hollow reply stops the run
# with what the model said, because "left these empty" alone told nobody why.
# A hollow reply on every call is not this flake: on 2026-10-16 it was
# groq_llm.py's reasoning_effort, and the note there says which.
# Twice hollow now moves to the next provider instead of ending the run: the
# 2026-10-16 Drop died that way twice with two other free providers unused.
HOLLOW_FIELDS = ("domain", "caption")    # written by the model in every format
HOLLOW_RETRIES = 1


def drafted_reply(prompt: str, api_key: str, model: str) -> dict:
    """The model's post, asked for again once if it came back hollow, then
    from the next free provider (llm.fail_over) rather than failing the day.
    llm.fail_over stops the run once no provider is left."""
    while True:
        for attempt in range(HOLLOW_RETRIES + 1):
            reply = llm.generate(prompt, api_key, model, temperature=0.4)
            post = parsed(reply)
            hollow = missing_fields(post, HOLLOW_FIELDS)
            if not hollow:
                return post
            print(f"  warning: the model left {', '.join(hollow)} empty "
                  f"(attempt {attempt + 1} of {HOLLOW_RETRIES + 1}). It "
                  f"said:\n  {reply[:400]}")
        llm.fail_over("The model returned a hollow draft twice in a row. "
                      "Re-run later; if it keeps happening, try another "
                      "GROQ_MODEL.")


def slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug[:40].rstrip("-") or "post"


def page_title(page: str) -> str:
    """The publisher's own headline for a page, og:title first."""
    og = OG_TITLE_RE.search(page)
    if og:
        content = CONTENT_RE.search(og.group(0))
        if content:
            return " ".join(html.unescape(content.group(1)).split())
    tag = TITLE_TAG_RE.search(page)
    if tag:
        return " ".join(html.unescape(TAG_RE.sub(" ", tag.group(1))).split())
    return ""


def outlet(url: str) -> str:
    """'physics.stackexchange.com' — what the prompt calls the source."""
    return urlparse(url).netloc.lower().removeprefix("www.") or url


# Each rejected candidate costs a page fetch and a Crossref call inside a job
# with a 15-minute timeout, so the guard gives up rather than walking a queue
# of 1440 rows. Five is enough for a story covered by every feed at once.
MAX_DUPLICATE_SKIPS = 5

# A Signal takes at most this many items from one site. The walk ranks by
# score alone, and on 2026-10-31 all four items were apple.com pages about
# one launch event; on 10-24 three of four were about Anthropic. A roundup
# of one maker's press kit is not a roundup. The site is what code knows,
# not the company: coverage of Anthropic on the-decoder.com counts as the
# Decoder's. A row skipped here stays queued, and costs no fetch.
SIGNAL_PER_SITE = 2
# And prefers items whose beat has fewer than this many already. A
# preference, not a cap: the weeks 45 and 46 Signals were five security items
# each, from three sites, which SIGNAL_PER_SITE let through, but a queue that
# holds nothing else still fills the roundup rather than cutting it short.
SIGNAL_PER_BEAT = 2

# A Drop prefers a beat that none of the last VARY_LAST_DROPS Drops had. The
# pick ranks by score, so whatever score.py's prompt favours fills every
# slot: October's Drops were back-to-back launches, and from 2026-11-06 all
# five were security, because relevance lifts a flaw with a fix to 9 or 10.
# The 11-05 note said a streak should be fixed in the pick, not the score.
# This is the fix: a preference inside the queue, which every queued row
# has already cleared, and dropped when no other beat is queued.
VARY_LAST_DROPS = 2


# The account is tech-first: AI, software, automation, ML and robotics are
# what it is for, and science fills in only when none of those is queued.
# Taking the single highest score regardless of subject never gets there:
# measured over 8,095 rows on 2026-09-27, the `ai` feeds averaged 4.88
# against biology's 6.74, and 1 of 195 AI items reached the 8.75 the top of
# the queue starts at — so September shipped almost no AI while 777 tech
# candidates sat above the threshold. The score stays topic-blind; the
# preference is applied here, where one row is chosen from many.
PRIORITY_BEATS = frozenset({"ai", "software", "security", "computing"})
# Technology too, but taken only when no priority row is left (2026-10-17,
# the owner's call). Science is not here: score.py never queues it.
# Automation, robotics and engineering joined on 2026-12-04: a Ford recall,
# a construction loader and a graphite process were drafted in one week and
# the owner turned all three down as off-topic.
SECONDARY_BEATS = frozenset({"automation", "robotics", "engineering",
                             "quantum", "space"})
# Feeds marked `secondary: true` (verify_feeds.secondary_sources()): their
# rows wait with the secondary beats whatever their own beat. 2026-12-04:
# the owner found Tech Xplore's press releases, arXiv papers and one-person
# Show HN repositories dry next to launches people already use.
SECONDARY_SOURCES = secondary_sources()
# Rows scored before score.py named a beat have none. Their feed's topic is
# the fallback — coarser, since a feed is not a subject, but it costs no
# call, and re-scoring a queue of ~2,400 rows would spend days of quota.
PRIORITY_TOPICS = frozenset({"ai", "tech", "robotics"})


def row_cell(row: list[str], col: dict, name: str) -> str:
    """A cell, lowercased, or blank when the sheet or the row is narrower."""
    idx = col.get(name)
    return row[idx].strip().lower() if idx is not None and idx < len(row) else ""


def is_priority(row: list[str], col: dict) -> bool:
    """Is this row about one of the subjects the account puts first, from
    a feed the account does not keep for last?"""
    idx = col.get("source")
    if idx is not None and idx < len(row) and row[idx].strip() in SECONDARY_SOURCES:
        return False
    beat = row_cell(row, col, "beat")
    return (beat in PRIORITY_BEATS if beat
            else row_cell(row, col, "topic") in PRIORITY_TOPICS)


def is_secondary(row: list[str], col: dict) -> bool:
    """Technology the account takes second: a secondary beat, or a priority
    beat from a secondary feed."""
    beat = row_cell(row, col, "beat")
    return beat in SECONDARY_BEATS or (beat in PRIORITY_BEATS
                                       and not is_priority(row, col))


def links_code(row: list[str], col: dict) -> bool:
    """Does this row's feed summary link a repository? For an arXiv row the
    summary is the abstract, which is where authors write "code is available
    at". The paper's own abstract is not known until the row is fetched, so
    this is a cheaper, earlier version of code_link()'s question."""
    idx = col.get("summary")
    return bool(idx is not None and idx < len(row)
                and CODE_URL_RE.search(row[idx]))


def recent_drop_beats(count: int = VARY_LAST_DROPS) -> frozenset[str]:
    """The beats of the last `count` Drops in posts/, in render.post_order().

    A run post is Wednesday's Drop, so it counts. A post drafted before
    beats existed has none and adds nothing. post_order, not the filenames:
    posts/era*.json are undated fixtures that sort after every real post.
    """
    beats = []
    for path in reversed(post_order(POSTS_DIR)):
        try:
            post = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if post.get("post_type") not in ("drop", "run"):
            continue
        beats.append(str(post.get("beat") or "").lower())
        if len(beats) == count:
            break
    return frozenset(b for b in beats if b)


def pick_row(rows: list[list[str]], col: dict, wanted: int | None,
             skip: set[int] = frozenset(),
             prefer_code: bool = False,
             now: datetime | None = None,
             avoid: frozenset[str] = frozenset(),
             order: tuple[int, ...] = ()) -> tuple[int, dict]:
    """The highest-scoring queued row on a priority subject, or the one the
    caller asked for.

    `order` is the editor's ranking of the finalists (editor_order()): the
    first of them still in the pool is taken ahead of the score, and when
    none is left the score decides as before.
    """
    pool = ranked_pool(rows, col, wanted, skip, prefer_code, now, avoid)
    numbers = {c[1]: c for c in pool}
    score, n, row = next((numbers[n] for n in order if n in numbers), pool[0])
    return n, {name: row[idx] for name, idx in col.items()
               if idx < len(row)} | {"score": score}


def ranked_pool(rows: list[list[str]], col: dict, wanted: int | None,
                skip: set[int] = frozenset(),
                prefer_code: bool = False,
                now: datetime | None = None,
                avoid: frozenset[str] = frozenset()
                ) -> list[tuple[float, int, list[str]]]:
    """Every row pick_row() could take, best first, as (score, row, cells).

    A secondary row (is_secondary()) is taken only when no priority row is
    left, and anything else only when neither is — see PRIORITY_BEATS.
    A row named with --row is the override and ignores the preference.

    `skip` holds rows this run has already rejected as duplicates. Their
    status is updated in the sheet too, but `rows` is the snapshot read
    before that, so without this the next pass would pick the same one.

    A queued row older than MAX_STORY_AGE_DAYS is not a candidate.

    `avoid` holds beats to pass over when another is left in the pool —
    the last Drops' (VARY_LAST_DROPS), or a Signal's full ones
    (SIGNAL_PER_BEAT). It narrows inside the subject preference, last, so
    tech first and a run day's code both still hold.
    """
    now = now or datetime.now(timezone.utc)
    candidates = []
    stale = 0
    for n, row in enumerate(rows[1:], start=2):
        if n in skip:
            continue
        if wanted and n != wanted:
            continue
        if not wanted and row[col["status"]] != "queued":
            continue
        if not wanted:
            age = story_age_days(row, col, now)
            if age is None or age > MAX_STORY_AGE_DAYS:
                stale += 1
                continue
        try:
            score = float(row[col["score"]] or 0)
        except ValueError:
            score = 0.0
        candidates.append((score, n, row))

    if not candidates:
        if wanted:
            sys.exit(f"Row {wanted} is not in the sheet.")
        sys.exit(f"Nothing to draft: no queued row is from the last "
                 f"{MAX_STORY_AGE_DAYS} days ({stale} older ones are still "
                 "queued). Check that ingest.yml is running and scoring, or "
                 "pass --row to draft an older story on purpose.")

    preferred = [c for c in candidates if is_priority(c[2], col)]
    if not preferred:
        preferred = [c for c in candidates if is_secondary(c[2], col)]
        if not wanted:
            print("  note: no queued row on a priority subject — taking the "
                  "best " + ("secondary row" if preferred
                             else "row left") + " instead")
    # A "run it" day narrows the pool to rows that link code, inside the
    # subject preference rather than over it: tech first still holds.
    if prefer_code and not wanted:
        with_code = [c for c in preferred or candidates if links_code(c[2], col)]
        if with_code:
            preferred = with_code
        else:
            print("  note: no queued row links its code — drafting a plain "
                  "Drop today")
    if avoid and not wanted:
        pool = preferred or candidates
        varied = [c for c in pool if row_cell(c[2], col, "beat") not in avoid]
        if varied:
            preferred = varied
        else:
            print(f"  note: every candidate is on {', '.join(sorted(avoid))} "
                  "— repeating the beat")
    # A tie goes to the stronger axes, then to the newest row. The axes: the
    # relevance lift sets the score of nearly every security item to 9 or 10,
    # and on 2026-11-16 "Windows Server 2016 reaches end of support" (axes
    # 3.5) tied a free open-source app (8.25) at 9.00. The newest: ingest.py
    # appends, so a higher row number was fetched later, and on 2026-10-02
    # taking the first of a tie drafted a September story over that week's.
    notes = col.get("notes")
    return sorted(
        preferred or candidates, reverse=True,
        key=lambda c: (c[0], axes_mean(c[2][notes]) if notes is not None
                       and notes < len(c[2]) else 0.0, c[1]))


# The score cannot choose among the top of the queue any more: measured on
# 2026-11-20, 218 of the 280 fresh queued rows were lifted by relevance and
# 228 sat at 8 or above, so the Drop was decided by pick_row()'s tie-break
# (the axes, which include "is it easy to make slides of", then the newest
# row) rather than by which story mattered. Seven of the eight Drops from
# 11-01 won on the lift. Scoring rows one at a time on Flash Lite cannot fix
# that — it never sees two stories side by side — so the finalists are
# compared once, in one call to the drafting model, which is already
# configured and costs one request a Drop. Any failure falls back to the
# score order: the editor reorders the queue, it never empties it.
FINALISTS = 8
# And at most this many from one beat while others are queued: on the first
# live run (2026-11-20) all eight finalists were security items at 10, so the
# editor compared flaws with flaws and never saw a story of another kind.
FINALISTS_PER_BEAT = 3
EDITOR_SUMMARY_CHARS = 300


def finalists(pool: list[tuple[float, int, list[str]]], col: dict,
              count: int = FINALISTS,
              per_beat: int = FINALISTS_PER_BEAT
              ) -> list[tuple[float, int, list[str]]]:
    """The top of the pool for the editor, in score order, at most
    `per_beat` from one beat — filled past the cap only when the pool holds
    too few other beats to reach `count`."""
    taken, held, beats = [], [], Counter()
    for c in pool:
        beat = row_cell(c[2], col, "beat")
        if beats[beat] < per_beat:
            beats[beat] += 1
            taken.append(c)
        else:
            held.append(c)
        if len(taken) == count:
            return taken
    chosen = {c[1] for c in taken + held[:count - len(taken)]}
    return [c for c in pool if c[1] in chosen]

EDITOR_PROMPT = """You are the editor of @gummietech, an Instagram account \
that explains technology to people who use it: one post a day. Below are \
{count} stories that all passed the account's filters. Rank them for today's \
post.

The question that decides the ranking: if this story is not posted today, \
what would the reader miss? Put first what changes something for many \
people in products and platforms they already know — a launch or feature \
in a product millions use, an open model from a major lab, a flaw or scam \
in something millions use, the story the whole tech world is talking \
about. Put last what changes nothing for them: a maker praising its own \
product, spec sheets, funding, personnel news, a minor update few people \
use, a one-person project, a lab prototype nobody can use, or news only \
people in one niche would notice. Several items may report the \
same event; rank the one that reports it best and put the rest last. How \
easy a story is to illustrate does not count.

{items}

Return only JSON, no prose, no code fences:
{{"ranking": [<every item number, best first>], \
"why": {{"<item number>": "<one sentence: what the reader would miss>"}}}}
Give "why" for your top three."""


def editor_items(finalists: list[tuple[float, int, list[str]]],
                 col: dict) -> str:
    """The finalists as the editor reads them: numbered from 1."""
    blocks = []
    for i, (_, _, row) in enumerate(finalists, start=1):
        cell = lambda name: (row[col[name]].strip() if name in col
                             and col[name] < len(row) else "")
        summary = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ",
                                             cell("summary"))).strip()
        blocks.append(f"[{i}] {cell('title')}\n"
                      f"source: {cell('source')} · beat: {cell('beat') or '?'}"
                      f" · published: {cell('published')[:10] or '?'}\n"
                      f"{summary[:EDITOR_SUMMARY_CHARS]}")
    return "\n\n".join(blocks)


def editor_ranking(reply: str, count: int) -> tuple[list[int], dict[int, str]]:
    """The editor's reply as 1-based item numbers, best first, and its
    reasons. Numbers out of range or repeated are dropped; any item the
    reply left out keeps its score order after the ranked ones. Raises
    ValueError on a reply that is not the shape asked for."""
    data = json.loads(reply.strip())
    if not isinstance(data, dict) or not isinstance(data.get("ranking"), list):
        raise ValueError(f"no ranking list in {reply[:200]!r}")
    ranked: list[int] = []
    for value in data["ranking"]:
        try:
            i = int(value)
        except (TypeError, ValueError):
            continue
        if 1 <= i <= count and i not in ranked:
            ranked.append(i)
    if not ranked:
        raise ValueError(f"the ranking named no item: {reply[:200]!r}")
    ranked += [i for i in range(1, count + 1) if i not in ranked]
    why = data.get("why") if isinstance(data.get("why"), dict) else {}
    reasons = {}
    for key, text in why.items():
        try:
            i = int(key)
        except (TypeError, ValueError):
            continue
        if 1 <= i <= count and isinstance(text, str) and text.strip():
            reasons[i] = text.strip()
    return ranked, reasons


def editor_order(finalists: list[tuple[float, int, list[str]]], col: dict,
                 api_key: str, model: str) -> tuple[tuple[int, ...],
                                                    dict[int, str]]:
    """Sheet row numbers in the editor's order, and its reason per row.
    Empty on any failure, which leaves the score order in charge."""
    if len(finalists) < 2:
        return (), {}
    prompt = EDITOR_PROMPT.format(count=len(finalists),
                                  items=editor_items(finalists, col))
    try:
        ranked, reasons = editor_ranking(
            llm.generate(prompt, api_key, model, temperature=0.2),
            len(finalists))
    except Exception as exc:       # network, quota, a malformed reply: all one
        print(f"  warning: the editor did not rank the finalists ({exc}) — "
              "taking the top score instead")
        return (), {}
    rows = [finalists[i - 1][1] for i in ranked]
    print("  editor: " + " > ".join(f"row {n}" for n in rows[:3])
          + (f" — {reasons[ranked[0]]}" if ranked[0] in reasons else ""))
    return tuple(rows), {finalists[i - 1][1]: text
                         for i, text in reasons.items()}


# The queue's shape — the row regexes and why each exists — is
# evergreen.py's, shared with weekly.py.
def evergreen_candidate(rank: int, skip: frozenset[int] = frozenset()) -> dict:
    """
    A row from the evergreen queue as a draftable item, rank 0 meaning the
    highest-scoring one left. The brief becomes the summary, which is what the
    model drafts from, and the Source line's first link becomes source_url.

    `skip` holds ranks this run rejected as already covered. It applies to
    rank 0 only: asking for a numbered candidate is naming one by hand, and a
    named candidate is drafted whatever posts/ says.
    """
    if not EVERGREEN_QUEUE.exists():
        sys.exit(f"No evergreen queue at "
                 f"{EVERGREEN_QUEUE.relative_to(REPO_ROOT)}. Run the "
                 "evergreen-scout agent to fill it, then draft from it.")

    candidates = queue_rows(EVERGREEN_QUEUE.read_text())
    if not candidates:
        sys.exit(f"No candidates found in "
                 f"{EVERGREEN_QUEUE.relative_to(REPO_ROOT)}. Rows must look "
                 "like '### 1 · 8.50 · `orbit` — Title'; re-run "
                 "evergreen-scout if the file has drifted.")

    if rank:
        picked = next((r for r in candidates if r.rank == rank), None)
        if picked is None:
            ranks = ", ".join(str(r.rank) for r in candidates)
            sys.exit(f"No candidate #{rank} in the queue. Available: {ranks}.")
    else:
        # The file is written in score order, so the first candidate this run
        # has not rejected is the best one still worth drafting.
        picked = next((r for r in candidates if r.rank not in skip), None)
        if picked is None:
            sys.exit(f"Every candidate in "
                     f"{EVERGREEN_QUEUE.relative_to(REPO_ROOT)} is already "
                     f"covered by a post in posts/. Run the evergreen-scout "
                     f"agent to refill the queue, or pass --evergreen N to "
                     f"draft one of them anyway.")

    fields, body = picked.fields, picked.body
    missing = [f for f in ("hook", "source", "why it matters", "the catch")
               if f not in fields]
    if missing:
        sys.exit(f"Candidate #{picked.rank} is missing "
                 f"{', '.join(missing)}. Fix the row in "
                 f"{EVERGREEN_QUEUE.relative_to(REPO_ROOT)} and re-run.")

    url = source_url(fields)
    if not url:
        print("  warning: the Source line has no URL, so source_url will be "
              "empty — the web archive prints it, so add one at the gate")

    lines = [f"{label.title()}: {value}" for label, value in fields.items()]
    if who := credit(fields):
        print(f"  credit: the queue says attribute to {who!r} — check the "
              "field below says that and not the page's publisher")
        lines.insert(0, f"Attribution to use, overriding every rule below "
                        f"about organisations: {who}")

    # The scout writes "peer_reviewed: false" into a row that is not settled
    # science; everything else in the queue is established by the queue's own
    # entry criterion. The model cannot tell: the brief names no journal, so
    # it reads that as unpublished and returns False, which would put a
    # "not yet peer-reviewed" flag on a textbook result.
    return {
        "url": url,
        "rank": picked.rank,
        "source": f"evergreen queue #{picked.rank}",
        "title": picked.title,
        "summary": "\n".join(lines),
        "score": picked.score,
        "colorway": picked.colorway,
        "peer_reviewed": "peer_reviewed: false" not in body.lower(),
    }


def covered_papers() -> dict[str, str]:
    """Every paper posts/ already covers, keyed by DOI, citation and URL.

    The sheet is deduplicated by URL, and a story is not a URL: 45 feeds
    cover one press release, each copy arrives as its own row with its own
    score, and the siblings of the one that gets drafted stay queued
    forever. On 2026-09-17 the highest-scoring row in a queue of 1440 was
    the paper published that same morning, and another was a story from two
    weeks earlier.

    Older posts carry no `doi` — it was not written until this guard needed
    it — so the citation is the key that works on all of them. Both come
    from the same Crossref record, so they agree.

    `source_url` is the third key, and it is the only one an evergreen
    candidate has. That path never fetches a page, so resolve_paper gets
    nothing to work with and neither of the other two keys can ever be
    formed — which meant `--evergreen` would happily re-draft a subject
    already posted. The tides candidate is still #1 in the queue and was
    published on 2026-09-15; before this key it came back up clean. Matched
    as written, so a URL that differs by a query string or a trailing slash
    is a miss — the fact-check agent reads posts/ and catches what a key
    cannot.
    """
    seen: dict[str, str] = {}
    # A draft turned down at the gate still covered its paper: the story was
    # judged and passed on, and it must not come back through a sibling
    # feed's row. See reject().
    for path in sorted([*POSTS_DIR.glob("*.json"),
                        *(POSTS_DIR / REJECTED_DIR).glob("*.json")]):
        try:
            post = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue          # site.py skips a malformed post; so does this
        # A Signal carries none of these at the top level: its record moves
        # all three onto its five items. Without the second loop a roundup
        # covered five stories that this guard could not see, and the next
        # Signal would have picked the same rows straight back out of the
        # queue — which is the whole failure this function exists for.
        records = [post, *format_entries(post)]
        for record in records:
            for key in (record.get("doi"), record.get("attribution"),
                        record.get("source_url"), record.get("cve")):
                if key and str(key).strip():
                    seen.setdefault(" ".join(str(key).lower().split()),
                                    path.name)
            # The URL once more, as identity rather than as written: the
            # same launch page arrives with and without a trailing slash,
            # and coverage links it with tracking parameters.
            if record.get("source_url"):
                seen.setdefault(url_key(record["source_url"]), path.name)
    return seen


# Where reject() moves a draft. A subdirectory, not a deletion and not a
# field: every other reader of posts/ — site.py, resolve-post, watch.py,
# learn.py's post groups, daily.yml's gate — globs posts/*.json without
# recursing, so a moved draft leaves all of them at once, while
# covered_papers() above reads it on purpose.
REJECTED_DIR = "rejected"


def reject(path: Path, reason: str, today: str) -> Path:
    """Retire a waiting draft at the gate, keeping it as dedup memory.

    For redraft.yml: the story on the waiting draft was not worth posting,
    so it leaves the queue and the next one is drafted in its place. The
    sheet row stays `drafted`, which already keeps pick_row() off it.
    Refuses a dated post — that one is live — and a Breakdown, which a
    person wrote and nothing here can draft again.
    """
    try:
        post = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        sys.exit(f"Cannot read {path}: {exc}. Check the path, or leave "
                 f"redraft.yml's post input blank to take the waiting one.")
    if post.get("published_at"):
        sys.exit(f"{path.name} has published_at {post['published_at']} — it "
                 f"is live, and a live post is not rejected. Nothing moved.")
    if by_hand(post):
        sys.exit(f"{path.name} is a {format_name(post.get('post_type'))}, "
                 f"which is written by hand; "
                 f"nothing can draft another in its place. Edit it instead. "
                 f"Nothing moved.")
    post["rejected"] = {"at": today, "reason": reason.strip()}
    dest = path.parent / REJECTED_DIR / path.name
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(post, indent=2, ensure_ascii=False) + "\n")
    path.unlink()
    return dest


def maker_page(url: str) -> bool:
    """Whether a URL is under a prefix where a company announces its work."""
    key = url_key(url)
    return any(key.startswith(prefix + "/") for prefix in MAKER_PREFIXES)


def maker_announcement(paper: dict | None, url: str) -> bool:
    """Whether code alone can say a source is its maker's announcement.

    A maker's page, no paper resolved, not a preprint server. Decided here
    rather than by the model, so a Signal may carry one (it labels only
    what code can) and a Drop's label does not rest on the model's answer.
    A company blog that describes a paper resolves the paper, and the paper
    wins: Google Research and NVIDIA's developer blog often do.
    """
    return (not paper and maker_page(url)
            and not any(host in url.lower() for host in PREPRINT_HOSTS))


def news_report(paper: dict | None, url: str) -> bool:
    """Whether code alone can say a source is a news outlet's report.

    An outlet's page (`reports` in feeds/*.yaml), no paper resolved, not a
    preprint server. Added 2026-10-17: after the account went technology
    only, most of the queue was coverage of launches with no DOI, which
    nothing could label, and the Signal walked 25 rows to find four items.
    The label, "News report — not a peer-reviewed study", says what the
    source is and nothing about the work behind it, so it is true whatever
    the story covers. Only declared outlets get it: an undeclared host may
    be a maker's own page, and calling that a news report would be false.
    """
    key = url_key(url)
    return (not paper
            and any(key.startswith(prefix + "/") for prefix in REPORT_PREFIXES)
            and not any(host in url.lower() for host in PREPRINT_HOSTS))


def announced_links(page: str) -> list[str]:
    """The maker announcement pages a page links to, in document order.

    Read only from coverage: a story about a launch that links the launch's
    own page is that launch, and if the page is already posted, so is the
    story. Never used to pick a source or a credit — measured on
    2026-10-07, coverage links the wrong announcement as readily as the
    right one (Mistral's docs page linked four older launches and not the
    one it documents). A wrong match here only skips a row.
    """
    links: list[str] = []
    for match in HREF_RE.finditer(page or ""):
        if maker_page(match.group(1)) and match.group(1) not in links:
            links.append(match.group(1))
    return links


def already_covered(paper: dict | None, url: str,
                    seen: dict[str, str],
                    announced: list[str] | tuple = (),
                    cve: str = "") -> str | None:
    """The post that already covers this candidate, if there is one.

    The paper's own keys first, then the URL the candidate came from — which
    is all an evergreen brief ever has, since that path fetches no page and
    so resolves no paper. Coverage with no DOI and a URL nobody has posted
    from is left to the fact-check agent, which reads posts/ and can see a
    duplicate the keys cannot.
    """
    keys = [paper.get("doi"), citation(paper)] if paper else []
    keys.append(url)
    # A launch has no DOI, so its identity is its maker's page: the URL
    # itself, and any maker page the coverage links to.
    keys += [url_key(url), *(url_key(link) for link in announced)]
    # A security fix has neither: its identity is the flaw it leads with.
    keys.append(cve)
    for key in keys:
        if key:
            hit = seen.get(" ".join(str(key).lower().split()))
            if hit:
                return hit
    return None


def peer_review_flag(paper: dict | None, url: str,
                     fallback: bool | None = None) -> bool | None:
    """Whether a source is peer-reviewed.

    Crossref's record type first — it catches a preprint reported on a news
    domain, which the host check below cannot see — then the host, which can
    only ever force the flag down: a reader on arxiv.org is reading a
    preprint whatever Crossref says about a later version.

    `fallback` is what stands when neither of those knows: the model's own
    answer for a Drop, an evergreen row's for a named candidate, and None
    for a Signal item — which is not a value but a question, and
    settled_candidates rejects the candidate rather than letting the model
    answer it. Returning None rather than guessing is what makes that
    possible.
    """
    flag = fallback
    if paper:
        flag = not paper["is_preprint"]
    if any(host in url.lower() for host in PREPRINT_HOSTS):
        flag = False
    return flag


# The one key a "run it" post adds to the Drop's prompt, and where its
# words may come from. A requirement the README does not state is the run
# slide's invented catch: a reader who buys a GPU on our word.
RUN_KEY = """  "try_it": "<at most {word_limit} words. What a reader needs to run the \
code: hardware, language or framework, data, and the entry point or command. \
Put each command a reader types between backticks, like `./setup.sh`. \
Only what the REPOSITORY README below states. Never invent a requirement, \
and never promise it runs on less than the README says. Return "" when the \
README gives no way to run anything>",
"""


def run_text(text: str, repo: str, readme: str) -> str:
    """The source text with the repository's README after it, labelled so
    the prompt can say where try_it comes from and nothing else does."""
    return (f"{text}\n\nREPOSITORY README ({repo}) — the source for try_it, "
            f"and for nothing else:\n{readme}")


def settle_run(drafted: dict, readme: str) -> None:
    """Make the reply a run post only when the README gave it something to run.

    Written by code, never the model: which format this is follows from
    whether a README was read *and* the model found steps in it. "" is the
    model's honest answer for a repo that is a write-up, not code
    (2026-11-11: a reproduction guide for a Gemini privacy story), and that
    is a plain Drop, said out loud, exactly like a story that links no code
    — never a refused draft, which cost a Wednesday.
    """
    steps = " ".join(str(drafted.get("try_it") or "").split())
    if readme and not steps:
        print("  warning: the README gives no way to run anything — drafting "
              "a plain Drop")
    if readme and steps:
        drafted["post_type"], drafted["try_it"] = "run", steps
    else:
        drafted["post_type"] = "drop"
        drafted.pop("try_it", None)


def finish(post: dict, order: list[str]) -> dict:
    """The checks every format shares, then the key order.

    Everything in here reads formats.py rather than a list of a Drop's
    fields, which is what lets a Signal come out of the same function.
    """
    # A colour that does not suit the topic is a cosmetic miss, not a
    # credibility one, so an invented family name falls back instead of
    # killing a draft that is otherwise fine.
    if post.get("colorway") not in COLORWAYS:
        if post.get("colorway"):
            print(f"  warning: model returned colorway "
                  f"{post['colorway']!r} — using {DEFAULT_COLORWAY}")
        post["colorway"] = DEFAULT_COLORWAY

    # The topic picks the family; the post before it can veto the hue. See
    # render.vary() for why a topic mapping alone is not enough. This asks
    # about the end of posts/ because the file is written after finish()
    # returns, and the end is where it lands.
    varied = vary(post["colorway"], recent_colorways())
    if varied != post["colorway"]:
        print(f"  colorway: {post['colorway']} would repeat the post before "
              f"it — using {varied}")
        post["colorway"] = varied

    # render.py's own rule, from the same table (formats.missing_fields). A
    # Signal's record carries none of the three source fields, so this asks
    # about `items` there and about the entries below.
    wanted = (*DRAFTED, *format_required(post))
    missing = missing_fields(post, wanted)
    missing += missing_from_entries(post)
    if missing:
        sys.exit(f"Refusing to write. The model left these empty: "
                 f"{', '.join(missing)}. Re-run to try again.")
    if "peer_reviewed" in wanted and not isinstance(post["peer_reviewed"], bool):
        sys.exit("Refusing to write. peer_reviewed came back as "
                 f"{post.get('peer_reviewed')!r}, not true or false. "
                 "An unlabelled preprint is a credibility risk.")

    # Code's, not the model's: see formats.hashtags() for the tags that
    # shipped when only the prompt asked.
    post["hashtags"] = hashtags(post.get("hashtags"))

    warn_on_length(post)
    return {k: post[k] for k in order if k in post}


DROP_KEYS = ["post_type", "domain", "colorway", "hook", "hooks",
             "what_happened", "try_it", "why_it_matters", "what_to_do",
             "the_catch", "caption",
             "keywords", "hashtags", "alt_text", "source_url", "code_url", "doi", "cve", "attribution",
             "peer_reviewed", "announcement", "news_report", "beat",
             "picked_because"]


def row_subject(item: dict) -> str:
    """What a drafted row was about, recorded for watch.py.

    A Drop or a Signal item that fell back to science means the tech pool ran
    dry, and the only other place that is said is a run log nobody reads. The
    scorer's beat, else the feed's topic for a row scored before beats
    existed — the order pick_row judges it in. An evergreen or --url draft
    has no row and records nothing.
    """
    return item.get("beat") or item.get("topic") or ""


def code_link(paper: dict | None, item: dict) -> str | None:
    """The repository the paper itself points to, if it points to one.

    Read from the paper's own abstract first, then the feed item's summary —
    for an arXiv row that summary *is* the abstract, and it is where authors
    write "code is available at". Never from the fetched page: an
    aggregator's sidebar links other projects' repos exactly as its
    related-stories rail carries other papers' DOIs (see DOI_CUES), and a
    wrong repo under a result on slide 5 is a wrong credit.
    """
    for text in ((paper or {}).get("abstract", ""), item.get("summary", "")):
        if found := CODE_URL_RE.search(text or ""):
            return found.group(0).rstrip(".,;:)")
    return None


def hook_choices(post: dict) -> dict:
    """`hook` and `hooks` from whichever shape the model replied in.

    The model writes three cover lines and a person picks one at the gate —
    hook.yml swaps it. The first is the one rendered until then. A reply in
    the old single-`hook` shape is still a draft: it just has no choices.
    """
    raw = post.pop("hooks", None)
    options = raw if isinstance(raw, list) else []
    if post.get("hook"):
        options.insert(0, post["hook"])
    hooks: list[str] = []
    for option in options:
        text = " ".join(str(option).split())
        if text and text not in hooks:
            hooks.append(text)
    hooks = hooks[:HOOK_CHOICES]
    if not hooks:
        return {}              # finish() reports the missing hook
    return {"hook": hooks[0], **({"hooks": hooks} if len(hooks) > 1 else {})}


def check_hooks(post: dict) -> None:
    """Drop the cover lines wording.py refuses from `hook` and `hooks`.

    A dropped line is said, and one is always kept: three cover lines that
    all say "just" still make a post, and proof.py reports the word at the
    gate where a person can tell "just launched" from "just three atoms".
    """
    hooks = post.get("hooks") or ([post["hook"]] if post.get("hook") else [])
    flagged = bool(post.get("announcement"))
    kept = [h for h in hooks if not wording_problems(h, flagged)] or hooks[:1]
    for hook in hooks:
        if hook not in kept:
            print(f"  hook dropped: {hook!r} — "
                  f"{'; '.join(wording_problems(hook, flagged))}")
    if not kept:
        return                 # finish() reports the missing hook
    post["hook"] = kept[0]
    if len(kept) > 1:
        post["hooks"] = kept
    else:
        post.pop("hooks", None)


def validate(post: dict, item: dict, paper: dict | None,
             cve: str = "") -> dict:
    """Fill the fields we own, then refuse anything render.py would reject."""
    url = item["url"]
    post["source_url"] = url                  # never the model's version
    # For covered_papers(): the flaw a security story leads with. See
    # lead_cve(). The model never supplies it.
    post.pop("cve", None)
    if cve:
        post["cve"] = cve

    # An evergreen row settles the preprint flag itself — see
    # evergreen_candidate for why the model cannot. Retraction has no field in
    # the contract at all; flag that one by hand at the gate.
    post["peer_reviewed"] = peer_review_flag(
        paper, url,
        item["peer_reviewed"] if "peer_reviewed" in item
        else post.get("peer_reviewed"))

    # Attribution comes from Crossref when the paper resolved. It is a field
    # the model gets wrong in a repeatable way: coverage quotes whoever gave
    # the interview, who may be the senior author or — as in the
    # Moon-formation draft that prompted this — an outside commentator who
    # did not write the paper at all.
    if post.get("attribution"):
        post["attribution"] = plain_credit(str(post["attribution"]))
    if paper:
        cite = citation(paper)
        if cite:
            if post.get("attribution") and post["attribution"] != cite:
                print(f"  attribution: model wrote {post['attribution']!r}, "
                      f"using Crossref's {cite!r}")
            post["attribution"] = cite
        # Written for covered_papers() above, and for a person reading the
        # JSON at the gate. The model never supplies it.
        post["doi"] = paper["doi"]

    # An announcement is the third thing a source can be: not peer-reviewed,
    # and not a preprint either. The model proposes it; code overrules it
    # wherever code knows better — a resolved paper or a preprint server is
    # a study whatever the model says, and an announcement is never
    # peer-reviewed. Kept only when true, so every older post reads as it
    # always did. See formats.preprint() and the fact-check agent.
    proposed = (post.pop("announcement", None) is True
                or maker_announcement(paper, url))
    on_preprint_host = any(host in url.lower() for host in PREPRINT_HOSTS)
    # A news report is the fourth, and code's alone: a declared outlet's page
    # is a report whatever the model proposed, launch coverage included.
    if news_report(paper, url) and not maker_announcement(paper, url):
        post["news_report"] = True
        post["peer_reviewed"] = False
    elif proposed and not paper and not on_preprint_host:
        post["announcement"] = True
        post["peer_reviewed"] = False

    if subject := row_subject(item):
        post["beat"] = subject

    # The editor's reason for this story (editor_order()), for the person at
    # the gate. Code's alone: whatever the drafting model wrote is dropped.
    post.pop("picked_because", None)
    if item.get("picked_because"):
        post["picked_because"] = item["picked_because"]

    # Written by code, never by the model: a repo link the model supplies is
    # a URL nobody can tell from an invented one. See code_link().
    post.pop("code_url", None)
    if link := code_link(paper, item):
        post["code_url"] = link

    # The step a reader can take, on its own slide — only a Drop has one, and
    # only when the source states it. "" is the model's answer when it does
    # not, and a Drop without the key is the five-slide Drop. A run post has
    # its own action slide (try_it) and no room for a second.
    steps = " ".join(str(post.pop("what_to_do", "") or "").split())
    if steps and post.get("post_type") == "drop":
        post["what_to_do"] = steps

    post.update(hook_choices(post))
    check_hooks(post)
    return finish(post, DROP_KEYS)


def plain_credit(text: str) -> str:
    """'BleepingComputer, BleepingComputer (2026)' → 'BleepingComputer (2026)'.

    The 'Surname et al., Journal (year)' template has two slots, and for a
    news story with no named author the model fills both with the outlet:
    every item of 2026-11-07's Signal shipped that way, on the slides, the
    archive and the newsletter. The prompt now says to name the outlet once;
    this is the check for when it does not.
    """
    text = text.strip()
    match = re.fullmatch(r"(.+?), (.+?)( \(\d{4}\))?", text)
    if match and match[1].casefold() == match[2].casefold():
        return match[1] + (match[3] or "")
    return text


SIGNAL_KEYS = ["post_type", "domain", "colorway", "hook", "items", "caption",
               "keywords", "hashtags", "alt_text"]
ITEM_KEYS = ["claim", "attribution", "source_url", "doi", "cve", "peer_reviewed",
             "announcement", "news_report", "beat"]


def validate_signal(post: dict, picks: list[dict]) -> dict:
    """Same idea as validate(), once per item.

    `picks` is the candidate list in the order it went into the prompt, and
    the model is told not to reorder. That order is the only thing tying a
    claim to its source, so a reply of the wrong length is refused outright
    rather than zipped against whatever happens to line up: silently pairing
    claim 3 with paper 4 would credit the wrong authors on a public slide,
    which is the single worst thing this file can emit.
    """
    post["post_type"] = "signal"
    items = post.get("items")
    if not isinstance(items, list) or len(items) != len(picks):
        sys.exit(f"Refusing to write. {len(picks)} sources went in and "
                 f"{len(items) if isinstance(items, list) else 'not a list'} "
                 "came back. The order is the only thing that links a claim "
                 "to its credit. Re-run to try again.")

    out = []
    for item, pick in zip(items, picks):
        paper, url = pick["paper"], pick["item"]["url"]
        built = {"claim": str(item.get("claim", "")).strip(),
                 "attribution": plain_credit(str(item.get("attribution", ""))),
                 "source_url": url,
                 "peer_reviewed": peer_review_flag(paper, url)}
        # Code's call, never the model's: a Signal labels only what code can.
        if maker_announcement(paper, url):
            built["announcement"], built["peer_reviewed"] = True, False
        elif news_report(paper, url):
            built["news_report"], built["peer_reviewed"] = True, False
        if subject := row_subject(pick["item"]):
            built["beat"] = subject
        if paper:
            if cite := citation(paper):
                built["attribution"] = cite
            built["doi"] = paper["doi"]
        if pick.get("cve"):
            built["cve"] = pick["cve"]
        if not paper and built["peer_reviewed"] is None:
            # settled_candidates(labelled_only=True) rejects these before the
            # model is reached, so getting here means the picks did not come
            # from that walk. Still a stop: §7.2 is a per-claim rule, and an
            # unlabelled claim on a slide is the risk the rule exists for.
            sys.exit(
                f"Refusing to write. Nothing could settle peer_reviewed for "
                f"{url} — no DOI resolved and the host is not a known "
                "preprint server. An unlabelled claim on a slide is a "
                "credibility risk.")
        out.append({k: built[k] for k in ITEM_KEYS if k in built})

    post["items"] = out
    return finish(post, SIGNAL_KEYS)


def check_budget(rejected: int, wanted: int, found: int = 0) -> bool:
    """Give up rather than walking a 1440-row queue inside a 15-minute job.

    Each rejected candidate costs a page fetch and a Crossref call. Five is
    enough for a story covered by every feed at once, and a Signal asking
    for five items gets five times the rope for the same reason.

    True means stop walking and use what was found: a Signal that already
    holds SIGNAL_MIN_ITEMS. Anything short of that is still a stop.
    """
    if rejected < MAX_DUPLICATE_SKIPS * wanted:
        return False
    if wanted > 1 and found >= SIGNAL_MIN_ITEMS:
        print(f"  note: out of rope after {rejected} rejected rows — the "
              f"Signal goes out with {found} items instead of {wanted}")
        return True
    sys.exit(f"Rejected {rejected} rows in a row and gave up — the queue's "
             "top scores are all stories already posted, or sources nothing "
             "can resolve. Run `python src/ingest.py` for fresh items, or "
             "pass --row to draft a specific one anyway.")


def settled_candidates(args, rows: list[list[str]], col: dict, worksheet,
                       seen: dict[str, str], wanted: int,
                       labelled_only: bool = False,
                       editor: tuple[str, str] | None = None
                       ) -> Iterator[dict]:
    """Candidates that survive the duplicate guard, in queue order.

    A candidate is only settled once its paper has been resolved, which is
    after the page has been fetched, so rejecting one means going back for
    another. Each pass costs one fetch and one Crossref call and no LLM
    call — the model is not reached until `wanted` of them survive.

    A Drop asks for one and a Signal for five, and the walk down the queue is
    the same either way, which is why it is one function rather than two.
    Only the plain sheet path ever asks for more than one: --row, --url and
    --evergreen each name a single candidate, and naming one is the override.

    `editor` is (api_key, model): a Drop drawn from the sheet asks the
    editor once, before the walk, to rank the top FINALISTS, and walks them
    in that order — a duplicate among them falls to the editor's next, not
    to the score's. A Signal, --row, --url and --evergreen never ask.

    Yields {"row", "item", "article", "paper"}.
    """
    # Rows this run has rejected as duplicates or already handed out, and
    # evergreen ranks likewise. pick_row reads a snapshot taken before any of
    # them were marked, so without this it would return the same one again.
    skipped: set[int] = set()
    skipped_ranks: set[int] = set()
    rejected = 0
    # `--evergreen` with no number asks for the best candidate left, which is
    # a question this loop can ask again after a rejection. `--evergreen N`
    # names one, and naming one is the override.
    auto_evergreen = args.evergreen == 0
    found = 0
    sites: Counter[str] = Counter()     # items taken per site, SIGNAL_PER_SITE
    beats: Counter[str] = Counter()     # items taken per beat, SIGNAL_PER_BEAT
    # A Drop varies from the last Drops; a Signal from its own items so far.
    recent = recent_drop_beats() if wanted == 1 else frozenset()
    order: tuple[int, ...] = ()
    reasons: dict[int, str] = {}
    if (editor and wanted == 1 and args.row is None and not args.url
            and args.evergreen is None):
        try:
            pool = ranked_pool(rows, col, None, prefer_code=args.run,
                               avoid=recent)
        except SystemExit:
            pool = []              # pick_row() below says why, and stops
        order, reasons = editor_order(finalists(pool, col), col, *editor)

    while found < wanted:
        row_number = None
        if args.evergreen is not None:
            item = evergreen_candidate(args.evergreen, frozenset(skipped_ranks))
        elif args.url:
            item = {"url": args.url, "source": outlet(args.url),
                    "title": "", "summary": "", "score": "—"}
        else:
            try:
                avoid = (recent if wanted == 1 else frozenset(
                    b for b, n in beats.items() if b and n >= SIGNAL_PER_BEAT))
                row_number, item = pick_row(rows, col, args.row, skipped,
                                            prefer_code=args.run, avoid=avoid,
                                            order=order)
                if row_number in reasons:
                    item["picked_because"] = reasons[row_number]
            except SystemExit:
                # The queue ran dry mid-Signal: the same short roundup as
                # running out of budget, for the same reason.
                if wanted > 1 and found >= SIGNAL_MIN_ITEMS:
                    print(f"  note: the queue ran out — the Signal goes out "
                          f"with {found} items instead of {wanted}")
                    return
                raise
            site = outlet(item["url"])
            if wanted > 1 and sites[site] >= SIGNAL_PER_SITE:
                print(f"  skipping row {row_number}: the Signal already has "
                      f"{SIGNAL_PER_SITE} items from {site}")
                skipped.add(row_number)
                continue

        where = f"row {row_number}" if row_number else item["source"]
        print(f"{'Item ' + str(found + 1) if wanted > 1 else 'Drafting'} "
              f"{where} · {item['score']} · "
              f"{item['title'][:60] or item['url']}")

        # An evergreen candidate is drafted from its brief alone. Its Source line
        # names a general reference rather than a report of one result, and
        # fetching that is what produced the two wrong drafts described above.
        if args.evergreen is not None:
            article, page, warning = "", "", None
        else:
            article, page, warning = fetch_article(item["url"])

        # The headline names the post file and goes into the prompt. A --url
        # draft has no feed headline, so it takes the publisher's own.
        if not item["title"]:
            item["title"] = page_title(page) or item["url"]
        if warning:
            # Only a feed item has a summary to fall back to; a --url draft that
            # cannot fetch has nothing, and the guard below stops it.
            print(f"  warning: {warning} — "
                  + ("drafting from the feed summary, so " if item["summary"] else "")
                  + "check the slides against the source before posting")

        # A feed item always carries a summary, so a blocked fetch still leaves
        # the model something true to work from. A --url draft does not: with the
        # page gone there is nothing but the URL, and the model answers from
        # memory in the confident voice of the prompt. On the tides candidate
        # that produced the textbook two-bulge myth the post exists to debunk —
        # the exact inversion of the hook. Refuse instead.
        if not article and not item["summary"]:
            sys.exit(f"No source text: {item['url']} gave nothing readable. "
                     "Drafting from a URL alone makes the model invent the "
                     "content, so this is a stop. Use a source that is not "
                     "behind a bot check, or put the passage in the sheet as "
                     "the summary and draft that row.")

        paper, paper_warning = resolve_paper(page)
        if paper_warning:
            print(f"  warning: {paper_warning}")
        elif paper:
            print(f"  paper: {citation(paper) or paper['doi']}  [{paper['doi']}]")
            if not paper["abstract"]:
                print("  warning: Crossref has no abstract for that DOI — the "
                      "attribution is the paper's, the slides are the coverage's, "
                      "so check the mechanism before posting")

        settled = {"row": row_number, "item": item, "article": article,
                   "paper": paper, "cve": lead_cve(page)}

        # A Signal picks five from a queue of a thousand, so it can afford to
        # want every item labelled by Crossref or by its host rather than by
        # the model. A Drop cannot: it must draft the row it was handed, and
        # its own peer_reviewed comes back in the reply. That is the whole
        # difference, and it is why this is a skip rather than a stop — the
        # row stays queued, because an unresolvable paper is still a fine
        # Drop tomorrow.
        if (labelled_only and peer_review_flag(paper, item["url"]) is None
                and not maker_announcement(paper, item["url"])
                and not news_report(paper, item["url"])):
            print(f"  skipping {where}: no DOI resolved, and "
                  f"{outlet(item['url'])} is not a preprint host, a maker's "
                  f"announcement page or a declared news outlet, so nothing "
                  f"but the model could label it")
            if row_number is not None:
                skipped.add(row_number)
            rejected += 1
            if check_budget(rejected, wanted, found):
                return
            continue

        covered = already_covered(
            paper, item["url"], seen,
            announced_links(page)
            if not paper and not maker_page(item["url"]) else (),
            settled["cve"])

        if not covered:
            yield settled
            found += 1
            sites[outlet(item["url"])] += 1
            beats[str(item.get("beat") or "").lower()] += 1
            # Taken, not rejected: it must not come back on the next pass of
            # a Signal, and it is not a duplicate so it does not count as one.
            if row_number is not None:
                skipped.add(row_number)
            continue

        # An evergreen candidate is matched on its URL alone — see
        # covered_papers — and the queue keeps a subject listed after it has
        # been posted, so a hit here is the expected case rather than a
        # surprise. Walking on costs nothing: this path fetches no page and
        # calls no API, so there is no budget to spend and no cap to respect.
        if auto_evergreen:
            print(f"  skipping evergreen #{item['rank']}: {covered} already "
                  f"covers it")
            skipped_ranks.add(item["rank"])
            continue

        # A --row, a --url and a numbered evergreen candidate were all chosen
        # by a person. Say the post exists and draft it anyway: overriding is
        # the point of naming a candidate by hand.
        if row_number is None or args.row:
            print(f"  warning: {covered} already covers this")
            yield settled
            found += 1
            continue

        # `paper` is None when the match came from the URL rather than from a
        # resolved DOI, which is why this names the post and not the citation.
        print(f"  skipping row {row_number}: {covered} already covers "
              f"{citation(paper) if paper else item['url']}")
        if not args.dry_run:
            check_unmoved(worksheet, {row_number: item["url"]}, col)
            worksheet.update_cell(row_number, col["status"] + 1, "duplicate")
        skipped.add(row_number)
        rejected += 1
        if check_budget(rejected, wanted, found):
            return


def main() -> int:
    ap = argparse.ArgumentParser()
    picked = ap.add_mutually_exclusive_group()
    picked.add_argument("--row", type=int, help="draft this sheet row instead")
    picked.add_argument("--url", help="draft this page instead of a sheet row")
    picked.add_argument("--evergreen", type=int, nargs="?", const=0, metavar="N",
                        help="draft from docs/evergreen_queue.md: the "
                             "highest-scoring candidate, or candidate N")
    picked.add_argument("--signal", type=int, nargs="?", const=SIGNAL_ITEMS,
                        metavar="N",
                        help=f"draft a Signal — the weekly roundup — from the "
                             f"top {SIGNAL_ITEMS} queued rows, or the top N")
    picked.add_argument("--reject", type=Path, metavar="POST",
                        help="move a waiting draft to posts/rejected/ and "
                             "draft nothing — redraft.yml's first step")
    ap.add_argument("--run", action="store_true",
                    help="a \"run it\" post: prefer a story whose paper links "
                         "its code, and add a slide on running it from the "
                         "repo's README; a plain Drop when there is none")
    ap.add_argument("--reason", default="",
                    help="with --reject: why, kept for learn.py")
    ap.add_argument("--dry-run", action="store_true",
                    help="print the JSON without writing or marking the row")
    args = ap.parse_args()

    # Before llm.config() and the sheet: rejecting needs neither.
    if args.reject:
        dest = reject(args.reject, args.reason, date.today().isoformat())
        print(f"Rejected {args.reject} → {dest}")
        return 0

    if args.run and (args.signal is not None or args.evergreen is not None):
        sys.exit("--run is a Drop with a code slide; it does not combine with "
                 "--signal or --evergreen. Drop one of them.")

    if args.signal is not None and args.signal < 2:
        sys.exit(f"--signal {args.signal} is not a roundup. "
                 f"docs §1 says five items; two is the fewest that reads as "
                 f"a list.")

    api_key, model = llm.config()

    # Read once, before the loop: what posts/ already covers.
    seen = covered_papers()

    # Neither of the off-sheet paths has a row to mark afterwards, so neither
    # opens the sheet — which also means they need no Google credentials.
    worksheet, rows, col = None, [], {}
    if args.evergreen is None and not args.url:
        worksheet = open_sheet()
        rows = worksheet.get_all_values()
        if not rows:
            sys.exit("The sheet is empty. Run `python src/ingest.py` first.")
        col = {name: rows[0].index(name) for name in COLUMNS if name in rows[0]}

    wanted = args.signal or 1
    picks = list(settled_candidates(args, rows, col, worksheet, seen, wanted,
                                    labelled_only=bool(args.signal),
                                    editor=(api_key, model)))

    if args.signal:
        drafted = drafted_reply(
            SIGNAL_PROMPT.format(count=len(picks), more=len(picks) - 1,
                                 hook_limit=HOOK_WORD_LIMIT,
                                 claim_limit=CLAIM_WORD_LIMIT,
                                 voice=voice(),
                                 sources=signal_sources(picks)),
            api_key, model)
        post = validate_signal(drafted, picks)
        title = f"signal-week-{date.today().isocalendar().week:02d}"
    else:
        pick = picks[0]
        item, paper = pick["item"], pick["paper"]
        # Only for the one paper being drafted, never for the candidates
        # walked past or a Signal's five: it is one more fetch, and the
        # limits are for the catch slide a Signal does not have.
        if paper and paper.get("abstract"):
            paper["limits"], limits_warning = fetch_limits(paper)
            if limits_warning:
                print(f"  warning: {limits_warning}")
            else:
                print(f"  limits: {len(paper['limits'])} characters quoted "
                      "from the paper's body")
        text = source_text(paper, pick["article"], item["summary"])
        # A "run it" post needs the repo the paper links and that repo's own
        # README; without either it is a plain Drop, said out loud.
        repo = code_link(paper, item) if args.run else None
        readme = ""
        if args.run and not repo:
            print("  warning: this story's paper links no code — drafting a "
                  "plain Drop")
        elif repo:
            readme, readme_warning = fetch_readme(repo)
            if readme_warning:
                print(f"  warning: {readme_warning}")
            else:
                print(f"  code: {repo} — README read, drafting a run post")
                text = run_text(text, repo, readme)
        drafted = drafted_reply(
            PROMPT.format(hook_limit=HOOK_WORD_LIMIT, word_limit=WORD_LIMIT,
                          source=item["source"], title=item["title"],
                          url=item["url"], text=text, voice=voice(),
                          extra=RUN_KEY.format(word_limit=WORD_LIMIT)
                          if readme else ""),
            api_key, model)
        settle_run(drafted, readme)
        post = validate(drafted, item, paper, pick["cve"])
        title = slugify(item["title"])

    print(json.dumps(post, indent=2, ensure_ascii=False))

    marks = [p["row"] for p in picks if p["row"] is not None]
    if args.dry_run:
        print("\nDry run — nothing written"
              + (f", {len(marks)} row(s) left queued" if marks else ""))
        return 0

    # Before the post file exists, so a moved row stops the run with nothing
    # half-written: no draft on disk for a row that will not be marked.
    check_unmoved(worksheet, {p["row"]: p["item"]["url"] for p in picks
                              if p["row"] is not None}, col)
    POSTS_DIR.mkdir(exist_ok=True)
    out = POSTS_DIR / f"{date.today():%Y-%m-%d}-{title}.json"
    out.write_text(json.dumps(post, indent=2, ensure_ascii=False) + "\n")

    # Mark the rows so the next run picks different stories. An evergreen
    # draft has no row to mark; the queue doc is edited by hand at the gate.
    for row_number in marks:
        worksheet.update_cell(row_number, col["status"] + 1, "drafted")

    print(f"\nWrote {out.relative_to(REPO_ROOT)}")
    print(f"Render it:  python src/render.py {out.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
