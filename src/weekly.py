#!/usr/bin/env python3
"""
The weekly carousels Claude writes: Tuesday's glossary term, Thursday's
Breakdown, and on Sunday, in turn by ISO week, "Can I run it?", the
Incident Report, "Step by step" or "Kit for…". What weekly.yml decides in code, around
the one step a model does.

    python src/weekly.py due <kind>             # exit 0 if this week still owes one
    python src/weekly.py brief <kind> [menu]           # the writer's instructions
    python src/weekly.py finish <kind> <draft> [menu]  # refuse a bad draft, or file it

    due and finish take --day YYYY-MM-DD: the day a late cron firing was for.

[menu] is a JSON file: the brief saves an incident's recent candidates
there, and finish checks the pick and copies its credit from it.

<kind> is a key of KINDS: glossary, breakdown, reference, incident, guide
or kit.

Neither is drafted by draft.py's free-tier model. A definition and a
mechanism are exactly where a model invents a confident one, and docs §4
gives both to Claude. Until 2026-10-06 a person ran that Claude session; now
weekly.yml does, once a week each. Everything that can be decided without a
model is decided here, before and after it writes:

  - whether this week's slot is already filled (`due`)
  - what the post is built from: a term's example is a published post the
    writer picks from a list; a Breakdown's subject is a published Drop this
    file picks, tech first, that has no Breakdown yet; a reference's model
    is a fresh published AI post, or Signal item, the writer picks from a
    list; an incident is a recent post-mortem the writer picks from a list
    code fetched from feeds/incidents.yaml, or else the next evergreen row
    marked as one; a guide's tool is a recent published post, or Signal
    item, the writer picks from a list; a kit is built on no post, so what
    code decides is which tools earlier kits already used
  - a repeated term, a missing field, a mechanism of the wrong length
  - the credit. source_url, doi, attribution, peer_reviewed,
    announcement and news_report are copied
    from the post it is built from, never typed by the model. A retyped
    credit is the one way a correct explanation still goes out wrong.

Standard library, formats.py and evergreen.py only: `due` runs in the gate job, before
anything is installed, and watch.py reads KINDS. The one exception is
recent_incidents(), which imports verify_feeds inside itself; the write job
installs requirements.txt before the brief.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

import evergreen
from formats import FORMATS, LADDER, MAX_RUNG_WORDS, PAIR, hashtags, unpaired

REPO_ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = REPO_ROOT / "posts"

# The credit fields copied from the post a draft is built from. The model's
# draft never supplies them; finish() overwrites whatever it wrote.
# `announcement` travels with the rest: a Breakdown of a launch is about an
# announcement too, and without it the slides would call it a preprint.
CREDIT = ("source_url", "doi", "attribution", "peer_reviewed", "announcement",
          "news_report", "incident_report")

# Every technology beat a published Drop may carry: draft.PRIORITY_BEATS plus
# the automation, robotics and engineering it moved to SECONDARY_BEATS on
# 2026-12-04 (a published one is still worth explaining). Restated rather
# than imported: draft.py pulls in the LLM clients and gspread, and this
# runs before pip install. Posts drafted
# before score.py named a beat have none, so the signal colorway — AI,
# computing, software, robotics — stands in for it.
TECH_BEATS = frozenset({"ai", "software", "security", "automation", "robotics",
                        "computing", "engineering"})

# How recent a Sunday reference's model must be. It was ingest's
# MAX_STORY_AGE_DAYS restated, and stayed at 10 when that went to 3
# (2026-12-11) on purpose: a Drop is news, stale in days, but "can I run
# it?" is still asked a week or two after a model's launch. Not a month:
# "can I run the model that came out last month" is a question nobody is
# asking any more.
FRESH_DAYS = 10

# An Incident Report's timeline entry is "<time>: <Sentence>". incident.html
# sets the time as the slide's glass, broken over as many lines as set it
# largest, so it must be a time and not a clause: at most this many words.
MAX_TIME_WORDS = 4

# The benchmark lines after the ladder: docs' Benchmark Decoder, sharing the
# post rather than taking a Sunday of its own.
BENCHMARK_LINES = (2, 3)

# A guide's steps, one slide each: fewer is not a walkthrough, more is a
# manual nobody finishes on a phone. Its menu reaches back GUIDE_DAYS, not
# FRESH_DAYS: a useful free tool is still useful a month on, and a week's
# posts are mostly news, not tools.
GUIDE_STEPS = (3, 5)
GUIDE_DAYS = 30

# A kit's tools, one slide each: three is the least that is a kit, five the
# most a reader swipes through. Each tool's line ends on what its free plan
# covers, after KIT_FREE, which kit.html sets bold.
KIT_TOOLS = (3, 5)
KIT_FREE = " Free: "


class Kind(NamedTuple):
    """One weekly carousel Claude writes.

    `slot` is what fills the week: docs §1 has the Cheat Sheet, written by a
    person, take the glossary's place every sixth Tuesday, so a sheet counts.
    """
    post_type: str
    slot: tuple[str, ...]
    weekday: int            # date.weekday(): Monday is 0


SUNDAY = ("reference", "incident", "guide", "kit")

KINDS: dict[str, Kind] = {
    "glossary":  Kind("term", ("term", "sheet"), 1),      # Tuesday
    "breakdown": Kind("breakdown", ("breakdown",), 3),    # Thursday
    # One Sunday, one post: any of its kinds fills it. 2026-11-29: no candidate
    # for the reference had downloadable weights, so weekly.yml wrote the
    # incident instead, and the reference's later firings must see Sunday
    # as filled rather than fail again.
    "reference": Kind("reference", SUNDAY, 6),
    "incident":  Kind("incident", SUNDAY, 6),
    "guide":     Kind("guide", SUNDAY, 6),
    "kit":       Kind("kit", SUNDAY, 6),
}


def scheduled(day: date) -> str:
    """The kind written on this day, or "" for a day with none.

    Four kinds share Sunday, and they take turns by ISO week, in KINDS
    order. 2026-12-07: the kit made it four, chosen so week 50 (2026-12-13),
    the first guide, is still one (50 is 2 modulo 3 and 4); week 51 is the
    first kit. Weeks 42 and 46 were references under three kinds. The gate in
    weekly.yml and watch.check_weekly() both ask here, so they agree about
    whose Sunday it is.
    """
    names = [n for n, k in KINDS.items() if k.weekday == day.weekday()]
    return names[day.isocalendar().week % len(names)] if names else ""


def read(path: Path) -> dict | None:
    try:
        post = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"  skipped {path.name}: {exc}", file=sys.stderr)
        return None
    return post if isinstance(post, dict) else None


def posts(directory: Path) -> list[tuple[Path, dict]]:
    return [(path, post) for path in sorted(directory.glob("*.json"))
            if (post := read(path)) is not None]


def every_post(directory: Path) -> list[dict]:
    """posts/ and posts/rejected/: a subject turned down at the gate once
    should not come back next week unchanged — draft.covered_papers()'s
    reason for reading rejected/ too."""
    return [post for folder in (directory, directory / "rejected")
            for _, post in posts(folder)]


def due(kind: Kind, today: date, directory: Path = POSTS_DIR) -> list[Path]:
    """This week's post in the kind's slot, if any. Empty means still owed.

    Asked by filename date from Monday, the window watch.check_weekly() uses,
    so the gate and the watcher agree about which week a post fills.
    """
    monday = today - timedelta(days=today.weekday())
    found = []
    for path, post in posts(directory):
        try:
            drafted = date.fromisoformat(path.name[:10])
        except ValueError:
            continue
        if monday <= drafted <= today and post.get("post_type") in kind.slot:
            found.append(path)
    return found


def published(directory: Path) -> list[tuple[str, dict]]:
    """Published posts with one source of their own, newest first."""
    return [(path.stem, post) for path, post in reversed(posts(directory))
            if post.get("published_at")
            and post.get("post_type") not in ("signal", "term", "sheet",
                                              "reference", "kit")]


def is_tech(post: dict) -> bool:
    beat = str(post.get("beat", "")).strip().lower()
    return beat in TECH_BEATS if beat else post.get("colorway") == "signal"


# ------------------------------------------------------------ the glossary

def defined_terms(directory: Path = POSTS_DIR) -> list[str]:
    return [str(p["term"]).strip() for p in every_post(directory)
            if p.get("post_type") == "term" and p.get("term")]


def examples(directory: Path = POSTS_DIR) -> list[tuple[str, dict]]:
    """Published posts a new term may point to, newest first.

    One already used as some term's example is left out, so the glossary
    walks across the archive instead of defining five words from one paper.
    """
    used = {str(p.get("example_post", "")).strip() for p in every_post(directory)
            if p.get("post_type") == "term"}
    return [(stem, post) for stem, post in published(directory)
            if stem not in used]


# ----------------------------------------------------------- the breakdown

# HTTP statuses that mean the site refuses a robot, not that it is down. On
# 2026-12-04 the week's subject was a Tech Xplore Drop: techxplore.com
# answered 403 to every fetch, the writer rightly wrote nothing, and every
# re-run would have picked the same Drop. A network error is not here: the
# writer may still get through, and a subject is not skipped on a blip.
BLOCKED = frozenset({401, 403, 451})


def readable(url: str) -> bool:
    """False when the source answers a browser's request with BLOCKED."""
    import urllib.error
    import urllib.request
    from verify_feeds import HEADERS          # the feeds' browser User-Agent
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS),
                                    timeout=20):
            return True
    except urllib.error.HTTPError as exc:
        return exc.code not in BLOCKED
    except (urllib.error.URLError, OSError, ValueError):
        return True


def subject(directory: Path = POSTS_DIR,
            skip: frozenset[str] = frozenset()) -> tuple[str, dict] | None:
    """The published Drop this week's Breakdown explains, or None.

    A Drop says what happened; a Breakdown explains how, and the account
    deepening a story it already told is how the one on hallucination came
    about. Its paper has already passed a fact-check and the gate. Skipped:
    any paper a Breakdown already covers, by DOI or by source URL, and any
    stem in `skip`, whose source would not let the writer in (readable()).
    Tech first, as draft.pick_row() is; then newest.
    """
    covered = set()
    for post in every_post(directory):
        if post.get("post_type") == "breakdown":
            covered |= {str(post.get(f, "")).strip().lower()
                        for f in ("doi", "source_url")} - {""}
    drops = [(stem, post) for stem, post in published(directory)
             if post.get("post_type") in ("drop", "run")
             and str(post.get("source_url", "")).strip()
             and stem not in skip
             and not {str(post.get(f, "")).strip().lower()
                      for f in ("doi", "source_url")} & covered]
    tech = [d for d in drops if is_tech(d[1])]
    return (tech or drops or [None])[0]


# ----------------------------------------------------- the reference sheet

def item_ref(stem: str, n: int) -> str:
    """How a reference names one Signal item: its post's stem and its 1-based
    place, so the credit can be read back from exactly that item."""
    return f"{stem}#{n}"


def sources(today: date, directory: Path = POSTS_DIR) -> list[tuple[str, dict]]:
    """What this Sunday's "Can I run it?" may be built on, newest first.

    Each entry is a published, fact-checked source, so its credit can be
    copied the way a term's is. Fresh AI posts come first: Drops and run
    posts dated within FRESH_DAYS, and the items of Signals dated within it,
    since a week's model launches mostly reach this account as Signal items.
    Code cannot tell from a record whether a model's weights can be
    downloaded, so the writer chooses from this list and reads the source.
    Older run posts follow the fresh ones, so they stand in when no fresh
    one has weights: their repos are already verified, and running the
    model is what each is about. 2026-11-15: the one fresh post was a
    Gemini privacy Drop, the run posts were hidden behind it, and the
    writer had nothing it could build on. Any
    source a reference already covers is skipped, by DOI or by source URL.
    """
    covered = set()
    for post in every_post(directory):
        if post.get("post_type") == "reference":
            covered |= {str(post.get(f, "")).strip().lower()
                        for f in ("doi", "source_url")} - {""}

    def fresh_ai(record: dict, stem: str) -> bool:
        try:
            drafted = date.fromisoformat(stem[:10])
        except ValueError:
            return False
        beat = str(record.get("beat", "")).strip().lower()
        ai = beat == "ai" if beat else record.get("colorway") == "signal"
        return ai and 0 <= (today - drafted).days <= FRESH_DAYS

    def uncovered(record: dict) -> bool:
        keys = {str(record.get(f, "")).strip().lower()
                for f in ("doi", "source_url")} - {""}
        return bool(str(record.get("source_url", "")).strip()) and not keys & covered

    fresh, runs = [], []
    for path, post in reversed(posts(directory)):
        if not post.get("published_at"):
            continue
        if post.get("post_type") == "signal":
            for n, item in enumerate(post.get("items") or [], start=1):
                if (isinstance(item, dict) and fresh_ai(item, path.stem)
                        and uncovered(item)):
                    fresh.append((item_ref(path.stem, n), item))
        elif post.get("post_type") in ("drop", "run") and uncovered(post):
            if fresh_ai(post, path.stem):
                fresh.append((path.stem, post))
            elif post.get("post_type") == "run":
                runs.append((path.stem, post))
    return fresh + runs


def guide_sources(today: date,
                  directory: Path = POSTS_DIR) -> list[tuple[str, dict]]:
    """What this Sunday's "Step by step" may be built on, newest first.

    Published Drops, run posts and Signal items from the last GUIDE_DAYS,
    on any beat, whose source no guide covers yet (posts/rejected/ too, so
    a tool turned down at the gate does not come back). Code cannot tell
    from a record whether a story is about a free tool anyone can use, so
    the writer chooses from this list and reads the maker's own page.
    """
    covered = {str(post.get("source_url", "")).strip().lower()
               for post in every_post(directory)
               if post.get("post_type") == "guide"} - {""}

    def fits(record: dict, stem: str) -> bool:
        try:
            drafted = date.fromisoformat(stem[:10])
        except ValueError:
            return False
        url = str(record.get("source_url", "")).strip().lower()
        return (bool(url) and url not in covered
                and 0 <= (today - drafted).days <= GUIDE_DAYS)

    found = []
    for path, post in reversed(posts(directory)):
        if not post.get("published_at"):
            continue
        if post.get("post_type") == "signal":
            found += [(item_ref(path.stem, n), item) for n, item
                      in enumerate(post.get("items") or [], start=1)
                      if isinstance(item, dict) and fits(item, path.stem)]
        elif post.get("post_type") in ("drop", "run") and fits(post, path.stem):
            found.append((path.stem, post))
    return found


# ---------------------------------------------------------------- the kit

def kit_tools(directory: Path = POSTS_DIR) -> dict[str, str]:
    """Every tool page an earlier kit used, lowercased, with that kit's hook.

    posts/rejected/ too, so a kit turned down at the gate does not come back
    as next month's. A tool is a page, not a name: one maker's two products
    are two tools, and the fact-check reads the page. Only dated files:
    posts/era-kit.json is check.yml's fixture, not a kit, and would
    otherwise bar its four tools from every real one.
    """
    return {str(e.get("source_url", "")).strip().lower(): str(p.get("hook", ""))
            for folder in (directory, directory / "rejected")
            for path, p in posts(folder)
            if re.match(r"\d{4}-\d{2}-\d{2}", path.name)
            and p.get("post_type") == "kit"
            for e in p.get("tools") or [] if isinstance(e, dict)
            and str(e.get("source_url", "")).strip()}


def resolve(ref: str, directory: Path = POSTS_DIR) -> dict:
    """The record a reference is built on: a post, or one Signal item."""
    stem, _, n = ref.partition("#")
    post = read(directory / f"{stem}.json") or {}
    if not n:
        return post
    items = post.get("items") or []
    at = int(n) - 1 if n.isdigit() else -1
    return items[at] if 0 <= at < len(items) and isinstance(items[at], dict) else {}


# --------------------------------------------------------- the incident

# 2026-11-09: the first Incident Reports told evergreen rows (Ariane 5,
# Knight Capital 2012), and the owner wanted a failure readers may have
# felt. So a recent post-mortem comes first, and the queue is the fallback.
#
# Two weeks, the rotation's own cadence: an incident Sunday comes every
# other week, so a post-mortem published the Monday after one is still in
# the window for the next.
INCIDENT_FRESH_DAYS = 14

INCIDENT_FEEDS = REPO_ROOT / "feeds" / "incidents.yaml"

# A shortlist, not a judgement: status pages post every degraded minute,
# and these are the words of an entry that says why. Whether the operator
# stated a cause and a fix is the writer's call, after reading it.
POSTMORTEM_RE = re.compile(r"post-?mortem|post-incident|incident report|"
                           r"root cause|availability report|caused by|"
                           r"\boutage\b", re.I)


def reads_like_postmortem(feed: dict, text: str) -> bool:
    """Whether an entry belongs on the shortlist. A feed that publishes
    nothing but incident write-ups declares `all_incidents: true` and skips
    the keywords: 2026-11-11, Fly.io's infra log titles say what broke
    ("…went read-only after etcd hit its space quota"), and only 3 of its
    last 6 matched POSTMORTEM_RE. Widening the pattern instead would let
    every degraded minute on the status pages through."""
    return bool(feed.get("all_incidents")) or bool(POSTMORTEM_RE.search(text))

# A status page's state, prefixed to its incident's title: "RESOLVED:" on
# Google Cloud, "Incident:" on Slack. It is the page's state when the feed
# was read, not the incident's name, and on 2026-11-09 the first recent
# credit read "Google Cloud, “RESOLVED: Multiple services were…”".
STATUS_PREFIX_RE = re.compile(r"^(?:(?:resolved|update[d]?|incident|"
                              r"investigating|identified|monitoring)\s*:\s*)+",
                              re.I)


def incident_title(title: str) -> str:
    """A feed entry's title as the credit names it: one line, without the
    status page's state in front."""
    return STATUS_PREFIX_RE.sub("", " ".join(title.split())).strip()


# The draft's `source_pick` when no recent entry qualified.
EVERGREEN = "evergreen"


def covered_urls(directory: Path = POSTS_DIR) -> set[str]:
    """Every source URL in posts/ and posts/rejected/, Signal items too."""
    covered = set()
    for post in every_post(directory):
        for record in (post, *(i for i in post.get("items") or []
                               if isinstance(i, dict))):
            if url := str(record.get("source_url", "")).strip().lower():
                covered.add(url)
    return covered


def recent_incidents(today: date, directory: Path = POSTS_DIR,
                     feeds: Path = INCIDENT_FEEDS) -> list[dict]:
    """Uncovered entries from feeds/incidents.yaml in the last
    INCIDENT_FRESH_DAYS that read like a post-mortem, newest first.

    Each is {url, title, date, publisher}: what the credit is built from, so
    the brief saves this list and finish() checks the pick against it. A
    feed that cannot be fetched is skipped with a warning — the evergreen
    row is still there.
    """
    import requests                                       # requirements.txt
    import yaml
    from verify_feeds import HEADERS, TIMEOUT, parse_feed  # browser UA

    try:
        entries = (yaml.safe_load(feeds.read_text()) or {}).get("feeds", [])
    except (OSError, yaml.YAMLError) as exc:
        print(f"  cannot read {feeds}: {exc} — telling an evergreen row "
              f"instead. Restore the file.", file=sys.stderr)
        return []
    covered = covered_urls(directory)
    found: dict[str, dict] = {}
    for entry in entries:
        try:
            response = requests.get(entry["url"], headers=HEADERS,
                                    timeout=TIMEOUT)
            response.raise_for_status()
        except requests.RequestException as exc:
            print(f"  skipped {entry.get('name')}: {exc} — run python "
                  f"src/verify_feeds.py --file feeds/incidents.yaml -v",
                  file=sys.stderr)
            continue
        for item in parse_feed(entry, response.content).entries:
            stamp = item.get("published_parsed") or item.get("updated_parsed")
            link = str(item.get("link", "")).strip()
            if not (stamp and link) or link.lower() in covered:
                continue
            day = date(*stamp[:3])
            text = f"{item.get('title', '')} {item.get('summary', '')}"
            if (0 <= (today - day).days <= INCIDENT_FRESH_DAYS
                    and reads_like_postmortem(entry, text)):
                found[link] = {
                    "url": link,
                    "title": incident_title(str(item.get("title", ""))),
                    "date": day.isoformat(),
                    "publisher": entry.get("publisher") or entry.get("name"),
                }
    return sorted(found.values(), key=lambda c: c["date"], reverse=True)


def read_menu(path: Path | None) -> list[dict]:
    """The recent incidents the brief offered, as it saved them."""
    if path is None or not path.exists():
        return []
    try:
        menu = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"  cannot read {path}: {exc} — only the evergreen row "
              f"counts as offered.", file=sys.stderr)
        return []
    return [c for c in menu if isinstance(c, dict) and c.get("url")]


def incident(directory: Path = POSTS_DIR,
             queue: Path = evergreen.QUEUE) -> evergreen.Row | None:
    """The evergreen row this Sunday's Incident Report falls back on, or None.

    The first row marked `**Kind** — incident`, in the file's score order,
    whose source no post in posts/ or posts/rejected/ already carries,
    whether it was drafted as an Incident Report, a Drop or a Signal item.
    """
    covered = covered_urls(directory)
    try:
        text = queue.read_text()
    except OSError as exc:
        raise SystemExit(f"Cannot read {queue}: {exc}. The Incident Report "
                         f"is picked from it; restore the file.")
    for row in evergreen.rows(text):
        if (row.fields.get("kind", "").strip().lower() == "incident"
                and evergreen.source_url(row.fields).lower() not in covered):
            return row
    return None


def incident_credit(row: evergreen.Row) -> dict:
    """The credit an Incident Report carries, from its row: the row's
    primary, the person or body it says to attribute, and the label that
    says what such a source is."""
    return {"source_url": evergreen.source_url(row.fields),
            "attribution": evergreen.credit(row.fields),
            "peer_reviewed": False,
            "incident_report": True}


def recent_credit(pick: dict) -> dict:
    """The credit of a recent incident: the operator, its page's own title
    and date, from the feed — never typed by the writer."""
    day = date.fromisoformat(pick["date"])
    return {"source_url": pick["url"],
            "attribution": f"{pick['publisher']}, “{pick['title']}”, "
                           f"{day.day} {day:%b %Y}",
            "peer_reviewed": False,
            "incident_report": True}


# ---------------------------------------------------------------- the brief

def incident_brief(recent: list[dict], row: evergreen.Row | None) -> str:
    if not recent and row is None:
        raise SystemExit("No recent post-mortem in feeds/incidents.yaml, and "
                         "every evergreen row marked `**Kind** — incident` is "
                         "already covered. Run the evergreen-scout agent for "
                         "more, or write this Sunday's by hand.")
    menu = "\n".join(f"  - {c['url']}  —  {c['publisher']}, {c['date']}: "
                     f"{c['title']}" for c in recent) or "  (none)"
    if row is None:
        fallback = ("If none of them qualifies, say so in your final message "
                    "and write nothing: the evergreen queue has no incident "
                    "left.")
    else:
        fallback = INCIDENT_FALLBACK.format(
            rank=row.rank, title=row.title, row=row.body.strip(),
            source_url=evergreen.source_url(row.fields), evergreen=EVERGREEN)
    if not recent:
        fallback = "None is recent, so: " + fallback[0].lower() + fallback[1:]
    return INCIDENT_BRIEF.format(days=INCIDENT_FRESH_DAYS, menu=menu,
                                 fallback=fallback, evergreen=EVERGREEN,
                                 words=MAX_TIME_WORDS)


def brief(name: str, directory: Path = POSTS_DIR,
          today: date | None = None, menu: Path | None = None) -> str:
    """The writer's whole instruction, with the menu code already chose.

    An incident's menu of recent post-mortems is also saved to `menu`, for
    finish() to check the pick and copy its credit from."""
    if name == "reference":
        found = sources(today or date.today(), directory)
        if not found:
            raise SystemExit("No published AI post from the last "
                             f"{FRESH_DAYS} days, and no run post, is left "
                             "without a reference. Write this Sunday's by "
                             "hand, or skip it.")
        menu = [f"  - {ref}  —  {rec.get('hook') or rec.get('claim', '')}  "
                f"({rec.get('source_url', '')})" for ref, rec in found]
        ladder = "\n".join(f"  {n}. {rung}" for n, rung in
                           enumerate(LADDER, start=1))
        return REFERENCE_BRIEF.format(menu="\n".join(menu), ladder=ladder,
                                      rungs=len(LADDER), words=MAX_RUNG_WORDS,
                                      lo=BENCHMARK_LINES[0],
                                      hi=BENCHMARK_LINES[1])
    if name == "guide":
        found = guide_sources(today or date.today(), directory)
        if not found:
            raise SystemExit(f"No published post from the last {GUIDE_DAYS} "
                             "days is left without a guide. Write this "
                             "Sunday's by hand, or skip it.")
        menu = [f"  - {ref}  —  {rec.get('hook') or rec.get('claim', '')}  "
                f"({rec.get('source_url', '')})" for ref, rec in found]
        return GUIDE_BRIEF.format(menu="\n".join(menu), lo=GUIDE_STEPS[0],
                                  hi=GUIDE_STEPS[1])
    if name == "kit":
        used = kit_tools(directory)
        hooks = sorted(set(used.values()))
        return KIT_BRIEF.format(
            kits="\n".join(f"  - {h}" for h in hooks) or "  (none)",
            used="\n".join(f"  - {u}" for u in sorted(used)) or "  (none)",
            lo=KIT_TOOLS[0], hi=KIT_TOOLS[1], free=KIT_FREE.strip())
    if name == "incident":
        recent = recent_incidents(today or date.today(), directory)
        if menu is not None:
            menu.write_text(json.dumps(recent, indent=2, ensure_ascii=False))
        return incident_brief(recent, incident(directory))
    if name == "glossary":
        terms = [f"  - {t}" for t in defined_terms(directory)] or ["  (none)"]
        menu = [f"  - {stem}  —  {post.get('hook', '')}"
                for stem, post in examples(directory)] or ["  (none)"]
        return GLOSSARY_BRIEF.format(terms="\n".join(terms),
                                     menu="\n".join(menu))
    blocked: set[str] = set()
    while (found := subject(directory, frozenset(blocked))) is not None \
            and not readable(found[1].get("source_url", "")):
        print(f"  skipped {found[0]}: {found[1].get('source_url')} refuses "
              "automated reads, so the writer could not read it", file=sys.stderr)
        blocked.add(found[0])
    if found is None:
        raise SystemExit("No published Drop is left without a Breakdown"
                         + (" whose source can be read" if blocked else "")
                         + ". Write this week's by hand, or publish more Drops.")
    stem, post = found
    # finish() reads the choice back instead of probing the sites again: a
    # second probe could answer differently and credit another Drop.
    if menu is not None:
        menu.write_text(json.dumps([{"url": post.get("source_url", ""),
                                     "stem": stem}], indent=2))
    return BREAKDOWN_BRIEF.format(stem=stem, hook=post.get("hook", ""),
                                  source_url=post.get("source_url", ""))


SHARED_RULES = """\
Rules:
  - Every claim comes from the source or from the post you build on. Do not
    add a number, a name or a claim that is in neither.
  - Write in the voice docs/voice.md describes: read it first. Where it and
    these rules disagree, these rules win.
  - hook within 12 words; every other slide field within 25 words.
  - colorway is signal, orbit, bloom or ember, by CLAUDE.md's colorway
    table: AI; software and quantum; data and infrastructure; hardware.
  - caption ends in a question that takes one word or one memory to
    answer: a choice between two things, or the reader's own experience.
    Never "how will this change...".
  - Do NOT write source_url, doi, attribution, peer_reviewed, announcement,
    news_report, es or published_at. Code copies the credit after you; the rest is not
    yours.
  - WebFetch hands you a model's summary of a page, not the page. To read a
    source in full, fetch it with curl into /tmp/weekly (`curl -fsSL
    --max-time 30 -A "Mozilla/5.0" -o /tmp/weekly/source.html <url>`) and
    Read that file; for a GitHub repo, curl its README from
    raw.githubusercontent.com. A PDF saved there is read with Read.
  - Write /tmp/weekly/draft.json and no other file, beyond the sources you
    save in /tmp/weekly.
"""

GLOSSARY_BRIEF = """\
Write this week's glossary term for @gummietech, an Instagram account on
science and technology, tech first.

Read first:
  - docs/gummietech_content_system.md, the Glossary under §1
  - src/formats.py, the "term" entry
  - posts/2026-10-06-glossary-hallucination.json, a term that passed the
    gate: match its shape and its register

Terms already defined (do not define these again):
{terms}

Published posts you may use as example_post (stem, then hook):
{menu}

Then:
  1. Pick one example post above and read its JSON in posts/. Prefer an AI,
     computing or software post. Pick a term a curious non-specialist meets
     in the news and would want to keep the meaning of, which that post
     shows in action.
  2. Read the post's source_url. The definition must agree with how that
     source uses the word. If it cannot be read, pick another post rather
     than defining from memory.
  3. Write /tmp/weekly/draft.json with exactly these fields: post_type
     ("term"), domain, colorway, hook, term, definition, example, the_catch,
     example_post (the stem, no .json), caption, keywords, hashtags,
     alt_text.

  - example says what that post showed, in that post's own facts.
  - the_catch is the common mistake people make with the word: a misreading,
    not a weakness of the paper.

{rules}
Finish by printing the term, the example post, and one line on why.
""".replace("{rules}", SHARED_RULES)

BREAKDOWN_BRIEF = """\
Write this week's Breakdown for @gummietech, an Instagram account on science
and technology, tech first. A Breakdown explains how something works, in
8 slides; it does not report news.

It explains the story of posts/{stem}.json, a Drop this account already
published ("{hook}"). Its source is {source_url}.

Read first:
  - docs/gummietech_content_system.md, "The Breakdown — 8–10 slides"
  - src/formats.py, the "breakdown" entry
  - posts/2026-09-27-why-language-models-hallucinate.json, a Breakdown that
    passed the gate: match its shape and its register
  - posts/{stem}.json, the Drop
  - the source itself, in full: for a paper, the paper and not only its
    abstract — prefer the arXiv HTML or the publisher's full text; for a
    write-up, the whole write-up and what it links as its own evidence. If
    you cannot read past an abstract or a summary, say so in your final
    message and write nothing: a mechanism explained from an abstract is
    the failure this format exists to avoid.

Write /tmp/weekly/draft.json with exactly these fields: post_type
("breakdown"), domain, colorway, hook, the_question, the_intuition,
mechanism (a list of 2 or 3 steps, one slide each), why_it_matters,
the_catch, caption, keywords, hashtags, alt_text. No recap.

  - the_question opens on a concrete case from the source.
  - the_intuition is the common first guess, which the mechanism corrects.
  - mechanism is how it works, in order, each step a slide on its own.
  - the_catch is the limits the source itself states. Not a weakness you
    infer: a caveat the source does not state is the error the fact-check
    blocks most.
  - If the Drop's peer_reviewed is false, the_catch says what that means:
    a preprint not yet peer-reviewed, or — when the Drop carries
    "announcement": true — the maker's own announcement, not a study, or —
    with "news_report": true — a news outlet's report, not a study.

{rules}
Finish by printing the hook and one line on what the mechanism is.
""".replace("{rules}", SHARED_RULES)


REFERENCE_BRIEF = """\
Write this Sunday's "Can I run it?" for @gummietech, an Instagram account on
technology. It is a cheat sheet about one AI model that came out recently:
whether it runs on machines readers own, and what its benchmark numbers mean
in plain words. The point is a sheet people save.

Read first:
  - src/formats.py, the "reference" entry
  - docs/voice.md

Published posts and Signal items you may build on (ref, then cover line or
claim, then source). Fresh ones come first:
{{menu}}

Then:
  1. Pick the first one above that is a model whose weights anyone can
     download (an open-weights release on Hugging Face, or a repo with the
     weights). Read its source in full. If none of them has downloadable
     weights, say so in your final message and write nothing.
  2. Find what memory it needs. In order of preference: the model card's own
     requirements table, the quantization table of the repo that ships the
     quantized files (for example a GGUF repo on Hugging Face), or a named
     VRAM calculator. Write down the URL of each figure you use.
  3. Write /tmp/weekly/draft.json with exactly these fields: post_type
     ("reference"), domain, colorway, hook, items, the_catch, source_post
     (the ref above, exactly as written), figure_sources, caption, keywords,
     hashtags, alt_text.

  - items is a list of strings, each "Term: line". The first {{rungs}} are this
    hardware ladder, in this order, with these exact terms:
{{ladder}}
    Each rung's line says the largest size and quantization of this model
    that fits on that machine, and its memory, or "No" and the smaller model
    to use instead. For example "MacBook Air, 16 GB: Yes, 8B at Q4, about 6
    GB". At most {{words}} words after the colon: all five share one slide.
    Tokens per second only when a source measured them on that machine.
  - Then {{lo}} or {{hi}} benchmark lines, each a benchmark the model card
    reports, turned into the task it measures, with the number. For example
    "MMLU 78: Answers 78 of 100 university-exam questions right". Every
    line after the colon starts with a capital letter. When the
    card compares models, say how big a gap is noise and how big is a real
    difference.
  - hook is the verdict, not the model's name: "Yes, it runs on a MacBook
    Air", "You need 24 GB, not 8". It must be true of the ladder below it.
  - One line of the sheet should surprise: a small size winning something,
    or the context window costing more memory than the model. If the source
    gives you no surprise, say so in your final message.
  - the_catch is the limit of these benchmarks that the headline leaves out:
    the maker's own numbers, English only, a test the model may have seen in
    training. It must be stated or plainly shown by the source. A caveat you
    infer yourself is the error the fact-check blocks most.
  - figure_sources is a list of strings, one per hardware figure: "<rung>:
    <url>". A figure you computed rather than read says "about … ,
    estimated" in its line, and its figure_sources entry names the
    calculator or the arithmetic. No figure without an entry.
  - caption ends in a one-word question, such as "What do you run models on?"

{{rules}}
Finish by printing the ref you built on and the hook.
""".replace("{{rules}}", SHARED_RULES).replace("{{", "{").replace("}}", "}")


INCIDENT_BRIEF = """\
Write this Sunday's Incident Report for @gummietech, an Instagram account on
technology. It tells one real failure in production: what broke, when, why,
how it was fixed, and what people usually get wrong about it. A recent one
comes first: a failure readers may have felt, explained by the people who
ran the system.

Failures from the last {days} days, from the operators' own blogs and status
pages (url, then publisher, date and title). Code shortlisted them by
keyword only — most status-page entries are not post-mortems:
{menu}

  1. Pick the one most readers will have noticed (a big platform, a long or
     wide outage) whose page is the operator's own account and states both
     what caused it and what was changed afterwards. A status entry that
     only says "investigating" or "resolved", coverage of an outage, or a
     post that only mentions one does not qualify.
  2. {fallback}
  3. Read the source in full. A timeline written from a summary is the
     failure this format exists to avoid. If you cannot read it, say so in
     your final message and write nothing.

Read first:
  - src/formats.py, the "incident" entry
  - docs/voice.md

Write /tmp/weekly/draft.json with exactly these fields: post_type
("incident"), source_pick (the url you picked, exactly as listed above, or
"{evergreen}"), domain, colorway, hook, what_broke, timeline (a list of 2
or 3 entries, one slide each), root_cause, the_fix, the_catch, caption,
keywords, hashtags, alt_text.

  - hook: check every word of it against the source.
  - what_broke is what people saw: the outage, the loss, the explosion, in
    the report's own figures.
  - timeline entries are in order, each "<time>: <Sentence>": the time as
    the source gives it, at most {words} words ("About 37 seconds in",
    "09:30 ET", "Lift-off"), a colon, then a sentence starting with a
    capital. The time is also set large on the slide. No time the source
    does not state.
  - root_cause is the mechanism the report names, at the level a reader can
    follow. the_fix is what was changed afterwards, per the source.
  - the_catch is what people usually get wrong about this incident (for a
    recent one, what a reader would likely assume), and the source must
    support it. An evergreen row's own "The catch" is a good start.

{rules}
Finish by printing source_pick, the hook and one line on the root cause.
""".replace("{rules}", SHARED_RULES)

GUIDE_BRIEF = """\
Write this Sunday's "Step by step" for @gummietech, an Instagram account on
technology. It shows one free, practical tool anyone can use (an app, a
setting, an open-source utility) and how to start using it, one step per
slide. The point is a post people save and then follow on their own phone
or computer.

Read first:
  - src/formats.py, the "guide" entry
  - docs/voice.md

Published posts and Signal items you may build on (ref, then cover line or
claim, then source), newest first:
{{menu}}

Then:
  1. Pick the first one above that is about a tool a reader can use today
     for free (a free tier that covers every step counts), without writing
     code: privacy, security and everyday-use tools first. A cloud feature
     behind a subscription, a product announced but not out yet, a library
     for developers, or a story that only mentions a tool does not qualify.
     If none of them qualifies, say so in your final message and write
     nothing.
  2. Find the maker's own instructions: its help page, its README or its
     store listing, and read it in full. The steps come from there and
     nowhere else; a step from memory or from coverage is the error the
     fact-check blocks most. If you cannot read the maker's own
     instructions, pick the next one rather than writing from coverage.
  3. Write /tmp/weekly/draft.json with exactly these fields: post_type
     ("guide"), domain, colorway, hook, what_it_does, steps, the_catch,
     source_post (the ref above, exactly as written), steps_source,
     caption, keywords, hashtags, alt_text.

  - hook says what the reader gets, not the tool's name alone: "Stop apps
    tracking you across iPhone apps in four taps".
  - what_it_does is what the tool does for the reader, in the source's
    own facts, and on which platforms.
  - steps is a list of {{lo}} to {{hi}} strings, one slide each, in order.
    Each starts with a capital and a verb ("Open Settings, then Privacy")
    and names the buttons and menus as the maker's page names them.
  - steps_source is the URL of the maker's page the steps come from.
  - the_catch is a limit the source states: what it cannot do, what costs
    money, which platforms it does not support. A caveat you infer is the
    error the fact-check blocks most.
  - caption ends in a one-word question, such as "Already using it?"

{{rules}}
Finish by printing the ref you built on, steps_source and the hook.
""".replace("{{rules}}", SHARED_RULES).replace("{{", "{").replace("}}", "}")

KIT_BRIEF = """\
Write this Sunday's "Kit for…" for @gummietech, an Instagram account on
technology. It names one everyday job a reader has ("lock down your
accounts", "edit a video", "study for an exam") and {{lo}} to {{hi}} free
tools for it, one slide each. The point is a post people save, then open
the tools from.

Read first:
  - src/formats.py, the "kit" entry
  - docs/voice.md

Kits already published or turned down (do not repeat the job):
{{kits}}

Tool pages earlier kits used (weekly.py refuses these):
{{used}}

Then:
  1. Pick a job most people have, not a developer's: privacy, security and
     everyday tools first. Pick {{lo}} to {{hi}} tools for it that are free
     for that job (a free plan that does it counts), out now, and from
     makers millions of people know or would trust. No paid-only tools, no
     waitlists, nothing that needs code to install.
  2. For each tool, read its maker's own page (the product page, pricing
     page or help centre), in full. What it does and what its free plan
     covers come from there and nowhere else; a free plan from memory is
     the error the fact-check blocks most, because plans change. If you
     cannot read a maker's page, pick another tool.
  3. Write /tmp/weekly/draft.json with exactly these fields: post_type
     ("kit"), domain, colorway, hook, what_for, tools, the_catch, caption,
     keywords, hashtags, alt_text.

  - hook names the job, not the tools: "A free kit to lock down your
    accounts".
  - what_for says what the kit does for the reader, in one or two
    sentences.
  - tools is a list of {{lo}} to {{hi}} objects, one slide each, each with
    exactly: "tool", "attribution" (the maker, as it names itself) and
    "source_url" (the maker's page you read). "tool" is
    "<Name>: <What it does, starting with a capital.> {{free}} <what the free
    plan covers>." — for example "Bitwarden: A password manager that
    remembers a different password for every site. {{free}} unlimited
    passwords on unlimited devices."
  - the_catch is a limit a maker's page states: a cap on the free plan, a
    platform it skips, what it does not do. A caveat you infer is the error
    the fact-check blocks most.
  - caption ends in a one-word question, such as "Missing one?"

{{rules}}
Finish by printing the hook and each tool's source_url.
""".replace("{{rules}}", SHARED_RULES).replace("{{", "{").replace("}}", "}")

INCIDENT_FALLBACK = """\
If none of them qualifies, tell evergreen row #{rank} of
     docs/evergreen_queue.md instead, "{title}", and set source_pick to
     "{evergreen}". Its source is {source_url}; read "Before drafting any of
     these" in that file first, since the numbers not to add apply to you.

{row}
"""


# ---------------------------------------------------------------- finishing

# The longest a post's stem may be. telegram.py carries it in a button's
# callback_data, which Telegram caps at 64 bytes (telegram.CALLBACK_LIMIT),
# after its longest prefix, "held:" or "reel:". Restated, not imported:
# telegram.py needs `requests`, and this runs before pip install;
# tests/test_weekly.py holds the two equal. 2026-10-18: the first reference,
# "2026-10-18-reference-" plus a 40-character slug, came to 65 bytes and
# review.yml could not send it.
STEM_LIMIT = 64 - len("held:")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "post"


def required(kind: Kind) -> list[str]:
    spec = FORMATS[kind.post_type]
    fields = [*spec.record, *(s.field for s in spec.sections if not s.optional),
              "domain", "colorway", "caption"]
    return [f for f in fields if f not in CREDIT]


def problems(name: str, post: dict, directory: Path = POSTS_DIR,
             today: date | None = None,
             menu: list[dict] | None = None) -> list[str]:
    """Why this draft is not one weekly.yml may commit. Empty means fine.

    `menu` is the recent incidents the brief offered (read_menu())."""
    kind = KINDS[name]
    found = []
    if post.get("post_type") != kind.post_type:
        found.append(f"post_type is {post.get('post_type')!r}, "
                     f"not {kind.post_type!r}")
    if post.get("published_at"):
        found.append("it carries published_at — only the human gate adds that")
    if "es" in post:
        found.append("it carries an es block — translate.py writes that")
    if missing := [f for f in required(kind) if not post.get(f)]:
        found.append(f"missing {', '.join(missing)}")
    if name == "glossary":
        term = str(post.get("term", "")).strip().lower()
        if term and term in {t.lower() for t in defined_terms(directory)}:
            found.append(f"{post['term']!r} is already defined")
        stem = str(post.get("example_post", "")).strip()
        if stem and stem not in {s for s, _ in examples(directory)}:
            found.append(f"example_post {stem!r} is not one of the published "
                         f"posts the brief offered")
    if name == "reference":
        found.extend(reference_problems(post, directory, today))
    if name == "incident":
        pick = str(post.get("source_pick", "")).strip()
        if pick == EVERGREEN:
            if incident(directory) is None:
                found.append("source_pick is \"evergreen\", but no evergreen "
                             "incident row is left")
        elif pick not in {c["url"] for c in menu or []}:
            found.append(f"source_pick {pick!r} is neither one of the recent "
                         f"incidents the brief offered nor \"{EVERGREEN}\"")
        steps = post.get("timeline")
        if not (isinstance(steps, list) and 2 <= len(steps) <= 3
                and all(isinstance(s, str) and s.strip() for s in steps)):
            found.append("timeline must be a list of 2 or 3 non-empty "
                         "entries — one slide each")
        else:
            for n, step in enumerate(steps, start=1):
                when, sep, what = step.partition(PAIR)
                if not (sep and when.strip() and what.strip()):
                    found.append(f"timeline[{n}] must be \"<time>: <Sentence>\"")
                elif len(when.split()) > MAX_TIME_WORDS:
                    found.append(f"timeline[{n}]'s time is at most "
                                 f"{MAX_TIME_WORDS} words: {when!r}")
                elif what.strip()[:1].islower():
                    found.append(f"timeline[{n}]'s sentence starts with a "
                                 f"capital: {what.strip()[:30]!r}")
    if name == "guide":
        found.extend(guide_problems(post, directory, today))
    if name == "kit":
        found.extend(kit_problems(post, directory))
    if name == "breakdown":
        steps = post.get("mechanism")
        if not (isinstance(steps, list) and 2 <= len(steps) <= 3
                and all(isinstance(s, str) and s.strip() for s in steps)):
            found.append("mechanism must be a list of 2 or 3 non-empty steps "
                         "— docs §1's 8 to 10 slides")
    found.extend(over_budget(post))
    return found


def over_budget(post: dict) -> list[str]:
    """render.py's word budget, refused here rather than warned at render.

    2026-11-09: the first recent incident left the writer with a 26-word
    root_cause against 25. review.yml's auto-fix then refused the
    fact-check's correction to a different field, because the post as a
    whole was still over budget, and the false timeline line went to the
    chat. A weekly draft has a rewrite to spend on it; an auto-fix has
    none. Imported here, not at the top: render.py needs jinja2 and
    playwright, which the write job installs before finish, and `due`
    runs without them.
    """
    try:
        from render import word_budget
    except ImportError as exc:
        print(f"  word budget not checked ({exc}) — run after "
              f"pip install -r requirements.txt", file=sys.stderr)
        return []
    return [f"{where} is {count} words; the limit is {limit}. Shorten it by "
            f"deleting words, never by adding a claim"
            for where, count, limit in word_budget(post) if count > limit]


def reference_problems(post: dict, directory: Path,
                       today: date | None = None) -> list[str]:
    """Why a "Can I run it?" draft is not this Sunday's sheet."""
    found = []
    ref = str(post.get("source_post", "")).strip()
    if ref and ref not in {r for r, _ in sources(today or date.today(),
                                                 directory)}:
        found.append(f"source_post {ref!r} is not one of the posts the brief "
                     f"offered")
    items = post.get("items")
    if not (isinstance(items, list)
            and all(isinstance(i, str) for i in items)):
        return [*found, "items must be a list of \"Term: line\" strings"]
    terms = [i.partition(PAIR)[0].strip() for i in items]
    if tuple(terms[:len(LADDER)]) != LADDER:
        found.append(f"items must open on the hardware ladder, in order: "
                     f"{'; '.join(LADDER)}")
    lo, hi = BENCHMARK_LINES
    if not lo <= len(items) - len(LADDER) <= hi:
        found.append(f"after the ladder come {lo} or {hi} benchmark lines, "
                     f"not {len(items) - len(LADDER)}")
    if bad := unpaired(post):
        found.append(f"no \"Term: line\" split in {', '.join(bad)}")
    if low := [t for t, line in (i.split(PAIR, 1) for i in items if PAIR in i)
               if line.strip()[:1].islower()]:
        found.append(f"each line starts with a capital, as the sheet sets "
                     f"them: {', '.join(low)}")
    figures = post.get("figure_sources")
    if not (isinstance(figures, list) and figures
            and all(isinstance(f, str) and f.strip() for f in figures)):
        found.append("figure_sources must list where each hardware figure "
                     "comes from")
    return found


def guide_problems(post: dict, directory: Path,
                   today: date | None = None) -> list[str]:
    """Why a "Step by step" draft is not this Sunday's guide."""
    found = []
    ref = str(post.get("source_post", "")).strip()
    if ref and ref not in {r for r, _ in guide_sources(today or date.today(),
                                                       directory)}:
        found.append(f"source_post {ref!r} is not one of the posts the brief "
                     f"offered")
    lo, hi = GUIDE_STEPS
    steps = post.get("steps")
    if not (isinstance(steps, list) and lo <= len(steps) <= hi
            and all(isinstance(s, str) and s.strip() for s in steps)):
        found.append(f"steps must be a list of {lo} to {hi} non-empty "
                     f"strings — one slide each")
    elif low := [n for n, s in enumerate(steps, start=1)
                 if s.strip()[:1].islower()]:
        found.append(f"each step starts with a capital: steps "
                     f"{', '.join(map(str, low))}")
    where = str(post.get("steps_source", "")).strip()
    if where and not re.match(r"https?://\S+$", where):
        found.append(f"steps_source must be the URL of the maker's page the "
                     f"steps come from, not {where[:40]!r}")
    return found


def kit_problems(post: dict, directory: Path) -> list[str]:
    """Why a "Kit for…" draft is not this Sunday's kit."""
    lo, hi = KIT_TOOLS
    tools = post.get("tools")
    if not (isinstance(tools, list) and lo <= len(tools) <= hi
            and all(isinstance(e, dict) for e in tools)):
        return [f"tools must be a list of {lo} to {hi} objects — one slide each"]
    found = []
    used = kit_tools(directory)
    for n, entry in enumerate(tools, start=1):
        name, sep, line = str(entry.get("tool", "")).partition(PAIR)
        what, free_sep, free = line.partition(KIT_FREE)
        if not (sep and name.strip() and line.strip()):
            found.append(f"tools[{n}].tool must be \"<Name>: <line>\"")
        elif not (free_sep and what.strip() and free.strip()):
            found.append(f"tools[{n}].tool must end on \"{KIT_FREE.strip()} "
                         f"<what the free plan covers>\"")
        elif what.strip()[:1].islower():
            found.append(f"tools[{n}].tool's line starts with a capital: "
                         f"{what.strip()[:30]!r}")
        if not str(entry.get("attribution", "")).strip():
            found.append(f"tools[{n}] has no attribution — the maker's name")
        url = str(entry.get("source_url", "")).strip()
        if not re.match(r"https?://\S+$", url):
            found.append(f"tools[{n}].source_url must be the URL of the "
                         f"maker's page, not {url[:40]!r}")
        elif url.lower() in used:
            found.append(f"tools[{n}] ({url}) is already in the kit "
                         f"{used[url.lower()]!r} — pick another tool")
    return found


def built_from(name: str, post: dict, directory: Path,
               menu: list[dict] | None = None) -> tuple[str, dict]:
    """The published post (or Signal item) whose credit this draft carries:
    its name, for the log, and its record."""
    if name == "glossary":
        stem = str(post["example_post"]).strip()
    elif name in ("reference", "guide"):
        ref = str(post["source_post"]).strip()
        return ref, resolve(ref, directory)
    elif name == "kit":
        # Built on no post: its credit is each tool's own, which the writer
        # read and the fact-check reads again.
        return "each maker's own page", {}
    elif name == "incident":
        pick = str(post.get("source_pick", "")).strip()
        for candidate in menu or []:
            if candidate["url"] == pick:
                return pick, recent_credit(candidate)
        row = incident(directory)
        return ((f"evergreen #{row.rank}", incident_credit(row)) if row
                else ("", {}))
    else:
        chosen = [c["stem"] for c in menu or [] if c.get("stem")]
        found = None if chosen else subject(directory)
        stem = chosen[0] if chosen else (found[0] if found else "")
    return stem, read(directory / f"{stem}.json") or {}


def finish(name: str, draft: Path, today: date,
           directory: Path = POSTS_DIR, menu: list[dict] | None = None) -> int:
    """Refuse a bad draft, or stamp its credit and file it in posts/.

    The writer drafts outside the repo and this names the file, so the model
    never chooses a path in posts/ and the commit has one file to add. A
    Breakdown's subject is recomputed rather than taken from the draft: the
    same checkout gives the same answer, and the writer cannot move it.
    """
    post = read(draft)
    if post is None:
        print(f"{draft} is not a JSON object. Nothing has been committed; read "
              f"the writer's output in this log.", file=sys.stderr)
        return 1
    if bad := problems(name, post, directory, today, menu):
        print(f"Refusing {draft.name}:", file=sys.stderr)
        for line in bad:
            print(f"  - {line}", file=sys.stderr)
        print(f"Nothing has been committed. Dispatch weekly.yml with "
              f"kind={name} and force to write another.", file=sys.stderr)
        return 1
    stem, source = built_from(name, post, directory, menu)
    # Spent: the credit below is what records where an incident came from.
    post.pop("source_pick", None)
    for field in CREDIT:
        if field in source:
            post[field] = source[field]
        else:
            post.pop(field, None)
    # Not credit, but the same rule: a Breakdown or a term is about the
    # subject of the post it is built from, and learn.py groups by it.
    if source.get("beat"):
        post["beat"] = source["beat"]
    # A tool's page is its maker's, not a study: code's label, as an
    # incident's is, so no slide or archive page calls a tool a preprint.
    if name == "kit":
        for entry in post["tools"]:
            entry["peer_reviewed"] = False
            entry["announcement"] = True
    post["hashtags"] = hashtags(post.get("hashtags"))
    words = post["term"] if name == "glossary" else post["hook"]
    prefix = {"glossary": "glossary-", "reference": "reference-",
              "incident": "incident-", "guide": "guide-",
              "kit": "kit-"}.get(name, "")
    filed = f"{today.isoformat()}-{prefix}{slug(words)}"[:STEM_LIMIT].rstrip("-")
    path = directory / f"{filed}.json"
    path.write_text(json.dumps(post, indent=2, ensure_ascii=False) + "\n")
    if name == "kit":
        print(f"Built from {stem}; each tool keeps its own credit: "
              f"{', '.join(e['attribution'] for e in post['tools'])}.")
    else:
        print(f"Built from {stem}; credit {post.get('attribution')!r} copied "
              f"from it.")
    print(f"Wrote {path.relative_to(REPO_ROOT)}")
    return 0


def main(argv: list[str]) -> int:
    # `--day YYYY-MM-DD` is the day the cron firing was for (firing.py),
    # which a late firing's runner clock is not: due asks about that day's
    # week and finish dates the file by it, so Sunday's post written on
    # Monday still fills Sunday's week.
    day = date.today()
    if "--day" in argv:
        at = argv.index("--day")
        day = date.fromisoformat(argv[at + 1])
        argv = argv[:at] + argv[at + 2:]
    command, name = (argv[1:3] + ["", ""])[:2]
    if name not in KINDS:
        print(__doc__, file=sys.stderr)
        return 2
    if command == "due":
        found = due(KINDS[name], day)
        if found:
            print(f"This week already has one: {', '.join(p.name for p in found)}")
            return 1
        print(f"This week has no {name} yet.")
        return 0
    # The optional last argument is where the brief saves an incident's
    # menu and where finish reads it back; the other kinds ignore it.
    if command == "brief" and len(argv) in (3, 4):
        print(brief(name, menu=Path(argv[3]) if len(argv) == 4 else None))
        return 0
    if command == "finish" and len(argv) in (4, 5):
        menu = read_menu(Path(argv[4]) if len(argv) == 5 else None)
        return finish(name, Path(argv[3]), day, menu=menu)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
