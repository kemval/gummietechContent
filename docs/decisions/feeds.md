# Feeds

Moved verbatim from `CLAUDE.md` on 2026-09-28. `CLAUDE.md` keeps the
rule in a line; this keeps the reasoning and the measurements behind it.
Section names below ("see **X**") refer to `CLAUDE.md`'s headings.

**Fetch feeds with a browser User-Agent.** Publishers behind Cloudflare return
403s or HTML block pages to unfamiliar agents, and feedparser reports the
latter as a confusing "not well-formed" XML error rather than a network
failure. `src/verify_feeds.py` has working headers — reuse them everywhere
a feed is fetched.

**Feed URLs move constantly.** Never hardcode a URL from memory. Run
`python src/verify_feeds.py -v` after any change to `feeds/`, and treat
that as a required step before wiring a feed into ingest. The `feed-scout`
agent (`.claude/agents/feed-scout.md`) does the legwork — it runs the
checker, finds where a dead feed moved, and proposes the corrected YAML with
evidence — but it only proposes; you still run `verify_feeds.py` and commit.

**And a feed can be live and finished at the same time.** A publication that
stops does not take its feed down: the URL answers 200 for years and
feedparser returns a full item list, so every question of the form "did
entries come back" says yes. What changes is downstream — `ingest.py` drops
each of those items on `MAX_AGE_DAYS`, so the feed contributes no rows at
all. SemiAnalysis was wired into `feeds/tier5_depth.yaml` on 2026-09-22 on
the strength of a clean OK and 10 entries, none newer than Sep 2025, and only
a dry-run ingest caught it. Both checks now measure the newest entry's age
against `verify_feeds.STALE_AFTER_DAYS`: the checker prints it and marks
anything past the bar, and `watch.py` reports it as a FIX. The bar is 60 days
rather than `MAX_AGE_DAYS`' 7 because `watch.py` sends to a chat and a
watcher that cries wolf is one nobody reads — measured over all 65 feeds that
day, the live set ran median 0d, p90 5d, max 7d, and the dead ones 215d, 371d
and 609d. An undated feed has no age and is never reported, which is
`ingest.py`'s own decision about undated rows one layer up.

**A newsroom feed declares where its company announces (2026-10-07).**
`announces` on an entry in `feeds/tier1_primary.yaml` lists the URL prefixes
of that company's own announcements. They are measured from the URLs its
rows actually carry in the sheet, never typed from memory, and re-measured
when a feed moves. `verify_feeds.announcement_prefixes()` is the one reader, and
`draft.py` uses it twice: to label a paperless page under a prefix as its
maker's announcement, and to key a launch's duplicates (see
`voice-and-selection.md` and `dedup.md`). A prefix that is too broad labels
a third party's page as the maker's; one that is too narrow just leaves a
page to the model, so err narrow. Meta AI, `blog.google` and
`developer.chrome.com` have no feed here and so no prefix: their launches
fall back to the model's proposal and the fact-check. Anthropic, xAI and
Cohere publish no feed either, and since 2026-10-09 come in through a
third-party mirror (github.com/Olshansk/rss-feeds) whose links point at the
maker's own pages, so their prefixes work; the mirror can stop silently, and
the 60-day staleness check is the only alarm.

**Prefixes are checked, not trusted.** A site redesign that moves a
newsroom's pages leaves its feed live and its `announces` prefixes silently
wrong. `verify_feeds.announces_drift()` compares each newsroom's newest 10
links with its prefixes and reports the feed when fewer than half fit.
`verify_feeds.py` prints it and `watch.py` makes it a FIX. On 2026-10-07
healthy feeds sat at 9 or 10 of 10; Microsoft Research's one miss was a
podcast.

**A feed can be JSON (2026-10-09).** `kind: hf_daily_papers` marks Hugging
Face's daily papers, which has no RSS — only a free JSON API.
`verify_feeds.parse_feed()` is the one place a feed's bytes become entries,
for both `ingest.py` and the checker, so a new format is one function there
and one `kind`, never a second fetch loop. The papers become
`arxiv.org/abs/<id>` rows, the arXiv feeds' exact URLs, so URL dedupe holds
and `PREPRINT_HOSTS` flags them; a third-party RSS of the same list
(papers.takara.ai) linked its own pages and would have skipped the flag.
`min_upvotes` (10) leaves a paper out until it has the votes — ingest polls
every two hours and stores nothing below the bar, so a paper that climbs is
picked up later. A paper already ingested from arXiv keeps its arXiv row:
the sheet does not learn it was popular.

**The vote does not go to the scorer, on purpose (measured 2026-10-09).**
Of 33 papers with 10+ votes that day, 7 were already in the sheet, all
`rejected` at 5.5–6.25. They were re-scored on Gemini 3.5 Flash Lite twice
without the vote and twice with a "Hugging Face votes: N" line and a rule
to weigh it in relevance only. Relevance stayed at 4–6 either way; 2 of 14
crossed THRESHOLD without the vote (noise: the same paper scored 7.00 and
6.75 on identical runs) and 0 of 14 with it. The scorer and the voters do
not disagree for lack of information — they disagree on the audience: a
paper researchers upvote is still one field's news to someone who uses
technology. Do not build a column and a reopen path for it. Telling the
model that 10+ votes means relevance 8 would make it a fixed rule in
disguise; if that is ever wanted, it is an editorial decision and belongs
in code, not the prompt.

### A newsroom's customer stories: `skip_tags` (2026-10-17)

OpenAI publishes its startup case studies under `openai.com/index/`, the
same prefix as its launches, and their summaries name the models the
customer used. score.py's rule puts customer stories at 3 or below, and it
held for every case study whose summary named no model (Itaú, Block,
SentinelOne: 2–2.75). It did not hold for the ones that did: Amp 9,
Higgsfield 8, Third Moment 6.75, Stack Overflow 6.5. Amp then took the
`announces` label and reached the 2026-10-17 Signal; fact-check could not
read the page (OpenAI 403s every bot), and read by hand it said Ultrafast
was only being tested.

The feed tags those posts `Startup`; launches carry `Product` or
`Research`. `skip_tags` on a feed entry drops an entry carrying any listed
tag (case-insensitive) in `ingest.fetch_feed()`, before it costs a score.
The tag is the publisher's own word for the page, so this is not a keyword
filter on titles. OpenAI's enterprise case studies arrive untagged and stay
with score.py, which has scored every one of them 3 or below so far.

**xAI became a feedless newsroom (2026-12-04).** The mirror's scrape of
x.ai/news stopped on 2026-10-10, its newest item 2026-09-28, and x.ai
answers 403 to every robot, so there is no second route. The 60-day check
caught it at 67 days, as this note says it would. Its `announces` prefix
moved to `feedless_newsrooms`, so a launch Hacker News links is still
labelled xAI's own; nothing is fetched for it.
