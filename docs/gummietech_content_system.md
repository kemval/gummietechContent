# gummietech — Content System & Automation Plan

**Account:** @gummietech (Instagram)
**Niche:** Technology only — AI and agents, software, hardware, data, robotics and engineering (since 2026-10-16; see §0.1)
**Goal:** Daily publishing, automated pipeline, audience growth through saves and shares
**Budget:** $0/month. Every tool in this document is free. See §4.
**Owner location:** Costa Rica (UTC−6) — relevant for posting-time decisions
**Version:** 1.2 — October 2026 (technology only)

---

## 0. Strategic premise

The instinct to "post first, before every other creator" is the wrong north star, and building the system around it wastes effort.

Instagram is not a real-time platform. The feed is not chronological, and a post from six hours ago routinely outperforms one from six minutes ago. Speed matters only *relative to other tech Instagram pages*, and even then it is not what drives growth. **Saves and shares are.**

The corrected target:

> Fast enough to feel current. Explained better than anyone else. Designed to be saved.

Four constraints that shape every decision below:

1. **Depth beats speed.** The differentiator is the "why it matters" and the "here's the catch," not the headline.
2. **Evergreen content is not optional.** Most days there is no news worth posting. A library of timeless posts is what makes daily publishing survivable.
3. **Credibility is the whole asset.** In tech content, where every launch arrives wrapped in its maker's claims, one confidently-wrong post costs more than ten good posts earn. This is why the human approval gate is non-negotiable.
4. **Zero budget.** Free tools only. This is a real constraint, not a preference, and it changes almost nothing about what is achievable — the paid tools on the original plan bought convenience, not capability.

### 0.1 Scope — technology only

Decided by the owner on 2026-10-16 ("ciencia ya no"), with the beats settled on 2026-10-17. Tech had been first since 2026-09-27 and science filled the gaps; science is now out.

| | beats (`score.py`) | what it covers |
|---|---|---|
| **Priority** | `ai`, `software`, `security`, `computing` | AI and agents, programming and tools, flaws, patches, scams and privacy, data engineering and data science, chips |
| **Secondary** | `automation`, `robotics`, `engineering`, `quantum`, `space` | robots, energy, batteries, materials, vehicles and manufacturing (secondary since 2026-12-04), quantum computing, and space as technology (rockets, satellites): drafted only when no priority row is left |
| **Out** | `science` | biology, medicine, physics, astronomy, climate, ecology, chemistry, mathematics: never queued |

Mixed tech outlets (Ars Technica, MIT Technology Review, Tech Xplore, New Atlas) stay, and the beat filters out the science they carry. Pure-science sources were removed from `feeds/` (listed in `feeds/tier1_primary.yaml`). The mechanics are in `docs/decisions/tech-first.md`.

**Known technology first (2026-12-04).** In one week the account drafted a Ford recall, a construction loader, a graphite process, a Tech Xplore storage prototype, an arXiv slide generator and a one-person YouTube extension from GitHub, and the owner did not want any of them. What the account posts first: launches in products people already know, open models from major labs, security only when millions are exposed, and the stories the tech world is talking about. Robots, materials and vehicles went to the secondary beats, and university press releases, papers and Show HN projects are kept for last: their feeds are marked `secondary: true` (Tech Xplore, ScienceDaily, MIT News, Nature Materials, Show HN and all of Tier 2), still read and scored, but drafted only when no other feed has a priority row left.

---

## 1. Content formats

Lock these before automating anything. Automation amplifies whatever format it is fed.

### Post types

This table is canonical. `gummietech_project_instructions.md` carries a copy
because it is pasted into a project's Instructions field; if the two ever
disagree again, this one wins and the other is corrected to match.

| Type | Frequency | Purpose | Format | Drafted by |
|---|---|---|---|---|
| **The Drop** | 3×/week | Reach | Carousel, 5 slides | `draft.py`, on a cron |
| **The Build** | 2×/week | Trust → conversion | Reel, 30–60s | a person, start to finish |
| **The Breakdown** | 1×/week, Thursday | Depth | Carousel, 8–10 slides | Claude, on a cron (`weekly.yml`), then the pipeline |
| **The Signal** | 1×/week, Saturday | Reference value | Carousel, 5 items | `draft.py --signal`, on a cron |
| **The Drop reel** | on request | Reach past followers | Reel, ~20s, silent | nothing new — a published Drop's own words, animated by `src/reel.py` |
| **Run it** | Wednesday's Drop | Reach → trust | Carousel, 6 slides | `draft.py --run`, on a cron |
| **The Glossary** | 1×/week, Tuesday | Saves | Carousel, 5 slides | Claude, on a cron (`weekly.yml`), then the pipeline |
| **The Cheat Sheet** | every sixth Tuesday, in the Glossary's place | Saves | Carousel, 4+ slides | a person, then the pipeline |
| **Can I run it?** | Sunday, ISO week ≡ 0 (mod 3) | Saves | Carousel, 6 slides | Claude, on a cron (`weekly.yml`), then the pipeline |
| **Incident Report** | Sunday, ISO week ≡ 1 (mod 3), and any Sunday the other two have no subject | Saves, shares | Carousel, 8–9 slides | Claude, on a cron (`weekly.yml`), then the pipeline |
| **Step by step** | Sunday, ISO week ≡ 2 (mod 3) | Saves | Carousel, 7–9 slides | Claude, on a cron (`weekly.yml`), then the pipeline |

**The column is about the words, not the rest of the work.** §4 splits
drafting by stakes: the free LLM tier writes the formats whose sentences are
hooks, and a person writes the one where the explanation has to be
excellent. Everything after drafting is identical for all three carousels —
render, proof, fact-check, the gate, the archive — so "a person, then the
pipeline" means a hand-written JSON file going through exactly the machinery
a Drop does. The Build is the one row that never touches `src/` at any
stage.

The Signal moved from "a person, then the pipeline" to `draft.py --signal`
on 2026-09-19. A roundup is not where the explanation lives — its per-item
claim is a hook, not a mechanism — and the sourcing a person would do by
hand for five items is exactly what `resolve_paper` already does for one.
The Breakdown stays out of the free tier; that is the row §4's split is
actually about. Since 2026-10-06 Claude writes it on a cron rather than in a
session a person opens — see the Breakdown below.

Fixed 2026-09-19, replacing a 4–5×/week Drop with no Build at all. The account
is an inbound-demand funnel for software and AI-automation build services
(see `gummietech_project_instructions.md`), and The Build is the only pillar
whose job is conversion rather than reach — a tech feed that never shows
the work behind it is a magazine, which is the thing this is explicitly not.

**The Build is deliberately outside the pipeline.** It is video: recorded,
cut and captioned by a person. Nothing in `src/` will ever produce one, and
the automation's job is to cost so little attention that the two reels a week
are affordable.

`docs/build_episodes.md` is the list to film from: ten episodes, each a
dated post-mortem from this repo with its measured number, cover line and
what to screen-record. Added 2026-09-27, when none had been made.

**A Drop reel is not a Build,** and that sentence still holds for The Build.
Added 2026-09-27: a Drop reel is a published Drop's five slides animated into
a silent 9:16 video by `src/reel.py`, made only when asked for from the chat.
It has no new words — every claim in it passed the carousel's fact-check and
gate — no camera and no conversion job; its job is the Drop's, reach, aimed
at the non-followers Instagram shows reels to. Audio is chosen in the
Instagram app at upload, by a person. It stays on request until a handful
have been measured against their own carousels; what earns it a cadence is
§8's decision, not this one.

**That handful is now** (2026-10-12): one reel per Drop for four weeks,
each set against its carousel's reach. With 29 measured posts at 0 saves and
the one recorded reach at 83, the carousels are not reaching anyone to save
them; reels are what Instagram shows to non-followers. Two habits ride along,
neither in code: the same carousel goes to LinkedIn as a document
(`carousel.pdf`, sent at the gate), where the build services' clients are;
and when a post covers someone active online, a person sends it to them —
§7.3 already credits them, and their reshare is reach from an audience that
already cares.

**Run it, the Glossary and the Cheat Sheet were added 2026-10-06,** for
one reason: 24 measured posts had a median of **zero saves**, in every
format, colorway, domain and weekday (`learn.py`, that day). Saves are §0's
primary growth driver, and nothing the account posted was being kept. All
three are built to be kept — a reference, not a story:

- **Run it** (`post_type: "run"`) is a Drop whose paper links its code, with
  one more slide: the repo as a `git clone` line and what it takes to run,
  from the repo's own README. `daily.yml` asks for it on Wednesdays; with no
  queued row that links code, or no readable README, the day is a plain
  Drop. Its job leans toward the Build's: it shows the account reads code.
- **The Glossary** (`"term"`) is one word: what it means, where this
  account already showed it (`example_post`, a published post — refused
  otherwise), and the common mistake on the dark slide.
- **The Cheat Sheet** (`"sheet"`) is several `"Term: line"` entries, three to
  a slide, then all of them on one slide — the one a reader screenshots.
  After every five Glossary terms, the next Tuesday is the Cheat Sheet
  gathering them, in place of a sixth term (decided 2026-10-06) — so it
  costs no new research and the week gets no extra post.

The Cheat Sheet is written by hand like the Breakdown (`formats.by_hand`):
a definition is exactly where a free-tier model invents a confident one.
**The Glossary term is written by Claude** in `weekly.yml` every Tuesday
(2026-10-06), not by the free-tier model — the same reason, and the same
quota `fix.yml` already spends. The model writes the words only: which posts
may be the example, refusing a repeated term, and the credit (copied from
the example post) are code in `src/weekly.py`, and a separate fact-check
grades it before the gate. Automating the Cheat Sheet is open: the format
credits one source, and five terms gathered from five posts have five. Settled by: saves per post against the Drop's
median, over their first four of each.

**Can I run it? was added 2026-10-18,** the first of the four Sunday formats
the reach plan of 2026-10-12 proposed (Hype Check, Incident Report and True
or false? are not built). Until then Sunday had no post, and on 2026-10-18
the status report went out alone because the plan had never been built.
It is one sheet (`"reference"`) about one fresh AI model with downloadable
weights:

- **The subject is the week's launch,** not an archive pick: a published AI
  post or Signal item from the last ten days (`weekly.FRESH_DAYS`, longer
  than the Drop's three: a model stays worth running for a week or two
  after the news about it has gone stale), then an older Run it post if
  nothing fresh is left. Its credit is copied
  from that post, as a term's is.
- **The same five machines every week,** in code (`formats.LADDER`): a
  flagship phone, an 8 GB laptop with no GPU, a 16 GB MacBook Air, an 8 GB
  RTX 4060 and a 24 GB RTX 4090. Each line says what fits, or "No" and the
  smaller model to use. Then two or three benchmark lines translated into
  tasks, which is the Benchmark Decoder.
- **The cover is the verdict** ("Yes, it runs on a MacBook Air"), not the
  model's name, and the dark slide is the benchmark limit the headline
  leaves out.
- **Every hardware figure names its source** (`figure_sources`) or says
  "estimated". These figures are rarely in the paper, and the fact-check
  blocks a figure with no source.

**The Incident Report was added the same day,** the second Sunday format.
Sundays now alternate by ISO week (`weekly.scheduled()`): even weeks are Can
I run it?, odd weeks the Incident Report. It tells one famous production
failure: what broke, a 2–3 slide timeline, the root cause, the fix, and on
the dark slide what people usually get wrong about it.

- **The subject is recent when it can be (since 2026-11-09).** The owner
  wants a failure readers may have felt, not a famous one from years ago.
  `weekly.py` lists the last 14 days of uncovered entries from
  `feeds/incidents.yaml` (operators' blogs and status pages) and the writer
  picks the one most readers noticed whose page states a cause and a fix.
  Official post-mortems are rare, so expect many Sundays to fall back.
- **The fallback is the next evergreen row marked `**Kind** — incident`**
  that no post covers yet, in score order. Five rows were marked
  (Ariane 5, Knight Capital, xz, Cloudflare's regex, CrowdStrike). The Uber
  fatality (#9) is left unmarked on purpose.
- **Its credit is copied by code** — the feed entry's operator, title and
  date, or the row's — as a term's is copied from its post.
- **A fifth source label: "Incident report — not a peer-reviewed study".**
  A post-mortem is neither a preprint nor peer-reviewed, and both existing
  labels would have been false about it.

**Step by step was added 2026-11-29,** the third Sunday format, asked for
by the owner after a Sunday with no open-weights model left Can I run it?
with nothing to say. It shows one free, practical tool anyone can use (an
app, a setting, an open-source utility, privacy and security first) and
how to start, one step per slide (3–5), with the catch on the dark slide.
Sundays now take turns over three ISO weeks.

- **Built on a published post**, as Can I run it? is, so the credit is
  copied, never typed. Code lists the last 30 days of published posts and
  Signal items no guide covers; the writer picks one about a tool that is
  free and out now.
- **The steps are the maker's**, from its help page, README or store
  listing (`steps_source`), and the fact-check reads each one against it.
- **"You" is its voice.** wording.py's reader rule does not apply to it.

**Kit for… was added 2026-12-07,** the fourth Sunday format, in Hype
Check's place: one everyday job and three to five free tools for it, one
slide each, each credited to its maker, each ending on what its free plan
covers. Sundays now take turns over four ISO weeks; the first kit is
2026-12-20.

Settled by: saves and shares per post against the Drop's median, over the
first four of each format.

### The Status Report — the second pillar

A daily 1080×1350 single slide of relatable-dev humour under a
`STATUS REPORT #NN` eyebrow. Frequency and personality, on the days no paper
is worth posting; the carousels stay the reach and credibility pillar.

**It is not a row in the table above, and that is deliberate.** That table is
post types the pipeline renders, and every one of them must name a source —
`formats.RECORD` requires `attribution`, `source_url` and `peer_reviewed`,
and `render.load_post()` refuses a record without them. A status report has
no source to name. It also uses a different, locked design system: warm cream
and Instrument Serif, not the field hues and Archivo of §5. So it gets
`src/series.py` and its own queue, and nothing in `src/` renders it.

Its strategy, numbering contract, design tokens and sibling-series shortlist
are in `gummietech_status_reports.md`; its mechanics are in `CLAUDE.md`
§"The status-report pillar".

### The Drop — 5-slide template (the reach engine)

1. **Hook** — the claim in huge type, one visual. *"A robot just learned to fold laundry from watching 3 videos."*
2. **What happened** — 25 words maximum.
3. **Why it matters** — the part every other page skips. **This is the brand.**
4. **The catch** — limitation, unproven claim, reason for skepticism. Rare on tech IG; builds trust fast.
5. **CTA + source** — "Follow @gummietech" + paper name / DOI / link.

Slides 3 and 4 are the entire competitive advantage. Anyone can rewrite a headline. Almost nobody adds the *why* and the *but*.

**The hook is chosen, not accepted.** Added 2026-09-27, after 22 posts earned 0 saves: `draft.py` asks for three cover lines per Drop — the finding stated plainly, the belief it corrects, and what it changes for the reader — and renders the first. The gate message lists all three, and `hook.yml` swaps in another, re-translates it, and sends the post back through the full review, since a new hook is a new claim. The two hooks that read best in the archive so far both broke the old "state the finding plainly" rule. Whether choosing moves saves is §8's question: compare `learn.py` before and after.

**The concrete thing goes first** (2026-10-12). The three are now: the product, object or habit the story is about, named — then what happened — then the key number; with no such thing in the source, the first is what happened. The hooks the evergreen queue carries ("The panda that became a gibbon", "The regex that took down Cloudflare") each name a thing, and the drafted covers that named a category ("the current limits of quantum hardware") were the ones nobody could picture. The Signal's cover takes the result an everyday reader would most want, from whichever source, not source 1 by rank.

**The caption's question takes one word or one memory to answer** (2026-10-12): a choice between two things, or the reader's own experience — never "how will this change…", which nobody answers. Hashtags are normalised in code (`formats.hashtags()`): lowercase, at most five, `#gummietech` last — every Signal until then shipped without it.

### The Breakdown — 8–10 slides

Cover → the question → the intuition → the mechanism (2–3 slides) → the surprising implication → the limits → recap → CTA.

Built 2026-09-19 as `templates/breakdown.html`. The slide count follows the post: `mechanism` is a list with one slide per step, and the recap is optional. Eight slides is two mechanism steps and no recap, ten is three steps and a recap.

**The recap is off by default.** The cover is already the one-line summary, so a recap repeats it — and it is one more synthesised sentence for the fact-check to verify against the source, which is where drafted posts go wrong most often. Where it earns its slide is save-ability, which is a claim to test rather than assume: turn it on for a post or two and let `src/learn.py` compare. That is the §8 decision this section has always asked for.

The limits slide is the dark one either way. With a recap it moves back a place, because the limits are half of what this section calls the competitive advantage and they are not a slide to render in a field colour.

A Breakdown is not drafted by `draft.py` — §4 splits the work by stakes and this is the format where the explanation has to be excellent. Since 2026-10-06 Claude writes it in `weekly.yml` every Thursday, where a person used to open the session. It explains a Drop this account already published, so its paper has been through a fact-check and the gate once: `src/weekly.py` picks the Drop (tech first, newest, never a paper a Breakdown already covers) and copies its credit; Claude reads the source in full and writes the slides, and writes nothing if it cannot get past an abstract. Everything after drafting is identical: render, proof, fact-check, the gate, the archive.

**It goes out on Thursday** (fixed 2026-10-06), the one weekday with no other carousel — Drops on Mon/Wed/Fri, the Glossary Tuesday, the Signal Saturday. `watch.py` asks for it from Friday, once Thursday has passed without one — which now means `weekly.yml` failed.

### The Signal — weekly

Five items, one slide each, ranked. Highest save rate of the three formats because it functions as a reference.

Built 2026-09-19 as `templates/signal.html`: cover + one slide per item + CTA, so five items is seven slides and the count follows the post.

**The cover teases item 1.** Until 2026-09-27 it read "5 results you missed this week" every week, and a cover that never changes is one a follower learns to scroll past. `draft.py --signal` now asks for source 1's result plus "N more".

**It is the format that least resembles the other two.** A roundup has five sources, so `attribution`, `source_url` and `peer_reviewed` belong to each item rather than to the post — §7.3 is not satisfied by crediting one of five, and §7.2 is not satisfied by one preprint label for five claims. Each item slide therefore carries its own credit line, and its own flag when it needs one.

**It has no dark slide.** The dark slide is where a post's caveat goes; a roundup has five caveats or none, and making one item dark would say something about that item the post does not say.

Where the items come from is the cheap part: the scoring queue already holds far more rows above the ≥7 threshold than get drafted, and every one that is not picked stays there. A Signal is a week of those.

Built 2026-09-19 as `draft.py --signal`, which is that paragraph as code: it walks the queue five times instead of once, resolves each candidate's paper through Crossref exactly as a Drop's is resolved, and takes each item's `attribution` and `peer_reviewed` from that record rather than from the model. One LLM call writes all five claims. The index into the prompt is the only thing tying a claim to its credit, so the model is told not to reorder and a reply of the wrong length is refused rather than zipped. Because it is choosing five from a thousand rather than drafting the row it was handed, it also skips any candidate whose peer-review status nothing but the model could settle — the row stays queued, since an unresolvable paper is still a fine Drop tomorrow.

---

## 2. Pipeline architecture

Seven layers. Build in order. Do not attempt the whole thing at once.

```
[1] INGEST → [2] SCORE → [3] DRAFT → [3b] FACT-CHECK → [4] DESIGN → [4b] PROOF → [5] HUMAN GATE → [6] PUBLISH → [7] LEARN
  every 2h    free LLM     LLM        against source    HTML→PNG    the render    10 min/day     Business Suite   weekly
```

### Layer 1 — Ingest (every 2 hours)

A Python script using `feedparser` pulls all sources into one sheet or table with columns:
`title · url · source · source_tier · raw_text · published_at · score · status · attribution`

No aggregation service required — parsing RSS directly in code costs nothing and gives full control over filtering. Runs on GitHub Actions (see §4).

### Layer 2 — Filter & rank (LLM scoring)

Every item scored 1–10 on four axes, plus relevance, which can lift it. Only items scoring ≥7 total surface in the morning queue.

- **Novelty** — genuinely new, or a rehash?
- **Visual potential** — is there an image, diagram, or video? No visual = hard to post. A diagram of how a system works, a benchmark chart or a before/after of a model's output counts — software is not text-only by default.
- **Explainability** — can a smart non-expert get it in 5 slides?
- **Surprise** — does it violate an intuition? This is the share driver.
- **Relevance** (a lift, not an axis) — does this change something for many people, in a product or platform they already know? 9–10 is a launch from a maker millions use, an open model from a major lab, or a flaw or scam in something millions use; 7–8 a story the whole tech press is covering, or a major release of an established project; a personal project, a Show HN, a niche flaw or breach and a prototype nobody can use stay at 5 or below; vehicle and appliance recalls at 3 or below. (Since 2026-12-04. From 2026-11-05 it asked "can the reader act on this?", which lifted every flaw, recall and free repository; before that, "would they want to know this today?", which lifted makers' spec sheets.) At 8 or above it *is* the item's score; below, the mean of the four axes stands. It can raise a launch, never sink a finding.

Reject automatically: funding rounds and acquisitions, hiring, firings and company drama, customer stories, opinion pieces, listicles, announcements that state no concrete capability, anything already covered by three or more large accounts. A release that publishes how it works — technical report, paper, method — scores on what it shows.

**Launches are news (2026-10-07).** A new model, product feature or tool that people can use scores on what it does and how many people it reaches; until this date it scored ≤3 by rule. The owner reads The Rundown, TLDR AI and Techpresso for exactly that information — what is happening in tech this week — and the account was filtering it out. Relevance is what lets it in, as a lift rather than a fifth averaged axis, which was measured and moved nothing; the lab's own announcement is the source fact-check verifies against. How it is told lives in `docs/voice.md`. See `docs/decisions/voice-and-selection.md`.

**Technology only (2026-10-16; tech first since 2026-09-27).** The same call names each item's *beat* (see §0.1), and drafting takes the best-scoring row on a priority beat, then on a secondary one. A `science` item keeps its score but is never queued. The score itself stays topic-blind. Before the beat existed, September shipped almost no AI: AI items averaged ~2 points below biology and never reached the top of a 2,400-row queue, though 777 of them sat above the threshold.

Run this on a free-tier LLM (Gemini Flash or Groq). Scoring is a cheap, high-volume task — it does not need a frontier model. Batch the calls and sleep between them to respect rate limits.

### Layer 3 — Draft

Feed the winning item plus full source text to an LLM with a locked prompt returning strict JSON:

```json
{
  "post_type": "drop | breakdown | signal",
  "domain": "2-3 word field label, e.g. AI research, chips, robotics",
  "colorway": "signal | orbit | bloom | ember",
  "hook": "...",
  "what_happened": "...",
  "why_it_matters": "...",
  "the_catch": "...",
  "caption": "...",
  "keywords": ["..."],
  "hashtags": ["..."],
  "alt_text": "...",
  "source_url": "...",
  "attribution": "...",
  "peer_reviewed": true
}
```

JSON output is the key architectural move — it plugs straight into the design layer with zero copy-paste.

Split the work by stakes: free-tier LLM for routine Drops, this Claude project for Breakdowns and anything where the explanation has to be excellent.

### Layer 3b — Fact-check (before it costs a render)

Layer 3 is an LLM reading a fetched article, and when that fetch is blocked or thin it drafts from the feed summary instead. What comes back is fluent, plausible and sometimes wrong: a number that is not in the paper, a limitation nobody stated, a citation crediting the press office instead of the authors. None of that is visible in the JSON. Only the source settles it.

`.claude/agents/fact-check.md` defines a read-only agent that re-fetches `source_url`, finds the underlying paper behind the news coverage, and checks each slide claim against it — every number and name must appear in the source, `the_catch` must be a limitation the source itself states, the hedges ("suggests", "in mice", "in simulation") must survive onto the slide, and `attribution` must name the paper's first author rather than the university that wrote the release. It returns BLOCK / FIX / PASS per claim with the quoted sentence, and a source it cannot read is UNVERIFIED — a hold, not a pass.

It reports; it never edits the JSON, renders, or dates a post. That keeps §7.1 intact: this layer makes the gate cheaper to run, it does not stand in for it.

Deterministic checks stay in code, where they already are — `draft.py` and `render.py` hard-fail on missing `attribution` or `alt_text`, on a non-boolean `peer_reviewed`, and on a preprint host claiming peer review. The agent exists for the one question code cannot answer: *does the source actually say this.* One case is worth calling out because the host check structurally cannot see it — coverage on a journal or news domain reporting work that is itself a preprint. Its mirror image matters since launches became news (2026-10-07): a company's own announcement is not peer-reviewed but is not a preprint either. It carries `"announcement": true` and its cover says "Announcement — not a peer-reviewed study"; the agent checks that no paper hides behind that label, and that a maker's numbers read as the maker's claims.

Run it before Layer 4 rather than after. A render that has to be thrown away costs Playwright time and a Business Suite upload; a caught claim costs nothing.

### Layer 4 — Design (automated rendering)

**HTML/CSS template rendered to PNG via Playwright.** Free, headless, perfect typography, infinitely customizable, and it produces better output than the template tools anyway.

Fonts from Google Fonts (free, self-hostable). Icons from Lucide or Tabler (free, open source). Diagrams and charts drawn in SVG inside the same template.

Output: 1080×1350 PNG per slide.

*Note: Canva's Bulk Create is a Pro feature and is not available on the free plan. Canva free is still useful for one-off manual designs, but the automated path is HTML→PNG. Figma's free tier works for designing the template visually before translating it to HTML.*

### Layer 4b — Proof the render (before the gate spends attention on it)

`render.py` screenshots each slide at a fixed 1080×1350 but never inspects the
result, and it sizes the hook from a character count rather than a measured
layout. A long compound word, a body slide a few words over the 25-word rule,
or a colorway rotation that lands pale ink type on a washed-out field can
overflow the frame, fail contrast, or push the "Preprint — not yet
peer-reviewed" flag off slide 4 — with no error, because nothing in code
looks at the pixels.

`src/proof.py` now measures the geometry half of that — frame, overflow,
contrast, rhythm, the flag count — on every post in `review.yml`.
`.claude/agents/slide-proof.md` is the read-only agent for the half a
measurement cannot see: it runs proof.py, renders stills to a scratch
directory, reads every slide against the record, and reports BLOCK / FIX /
PASS on a word dropped or changed, a selection box or cover figure that says
the wrong thing, a hook that dies at thumbnail size, bad breaks, fallback
glyphs, and decoration that vanished. It never edits the JSON, never
renders into `output/`, and never dates a post. It is the visual counterpart
to Layer 3b: 3b checks whether the words are true, 4b checks whether they are
legible on the slide. Run both before Layer 5 so the ten-minute review goes to
judgement, not to spotting clipped text.

### Layer 5 — Human gate (DO NOT SKIP)

A 10-minute morning review in the sheet: approve / edit / kill. Approve flips status to `approved`. Read the Layer 3b report alongside the slides — it tells you which claims were verified against the source and which were not, so the ten minutes go to judgement rather than to re-reading the paper.

A fully autonomous tech account will eventually post something wrong or embarrassing. In this niche that is unrecoverable. The gate stays.

### Layer 6 — Publish

**Route A — Meta Business Suite (start here, free, no API).**
Once the Instagram account is Professional and linked to a Facebook Page, Meta's own Business Suite Planner schedules Instagram posts including carousels, with a calendar view, at no cost and with no post cap. This is Meta's first-party tool, which is why it has none of the free-tier limits third-party schedulers impose (Buffer free caps queued posts; Later free caps monthly posts).

Daily flow: approve in the sheet → upload the rendered PNGs to Business Suite → paste caption and alt text → schedule. About 5 minutes.

**Route B — Instagram Graph API (later, also free, but gated by setup).**
The API itself costs nothing. The friction is approval and configuration, not money.

- Requires a Facebook Business account, a linked Facebook Page, an Instagram **Professional** account (personal accounts have no API access), a Meta developer app, and approved content-publishing permission. App review runs roughly 2–4 weeks per permission.
- Publishing is two calls: `POST /{ig-user-id}/media` to create a container, then `POST /{ig-user-id}/media_publish`.
- **There is no native scheduling endpoint** — no `scheduled_publish_time` parameter like the Facebook Pages API has. Scheduling must be built with cron or a task queue.
- Limit: **50 API-published posts per rolling 24 hours.** A carousel counts as one.
- Media must be hosted at a publicly accessible URL at publish time — GitHub Pages or Cloudflare R2's free tier both work.

Move to Route B only once the format is proven and the manual scheduling step is genuinely the bottleneck.

### Layer 6b — The archive (the link in bio)

Instagram does not make caption URLs clickable. `source_url` is drafted, rendered into `caption.txt`, and printed on slide 5 as flat text — and then dies there. Nobody can reach the paper.

`src/site.py` builds `posts/*.json` into a static site on GitHub Pages: an index plus one permalink per carousel, showing the same five slide texts as readable HTML with a real link to the source, the code, the attribution, and the preprint label. Slide 5 carries "Full sources → link in bio".

**This is deliberately not a blog.** A blog is a second content product — original long-form writing per post, forever, competing for the 20 minutes/day §8 budgets. The archive costs nothing per post because it is a pure function of the drafting JSON. If the appetite for writing long-form ever appears, that is a separate decision, not an extension of this.

**The archive is bilingual; the feed is not.** Every page carries English and Spanish and shows one, switched by the globe in the masthead and remembered for the whole archive. `src/translate.py` writes each post's Spanish into an `es` block on the same JSON — the same free LLM tier as scoring, ~$0 and one call per post — so the rule above holds: still a pure function of the drafting JSON, still nothing written per post by hand. The slides, the caption and the hashtags stay English. This is the cheap half of the §10 Spanish question: it tests whether a Spanish-reading audience actually arrives before anything commits to producing Spanish *posts*, which would double the §8 daily budget.

Machine-written Spanish on a permalink carries the same credibility risk as an unlabelled preprint, so it passes the same gate: run `translate.py` and read what it prints *before* adding `published_at`. A post whose translation is missing or incomplete stays English and loses its toggle rather than mixing the two.

A post reaches the site only when it has a `published_at` date, added by hand when it actually goes live on Instagram. `draft.py` writes into `posts/` *before* approval, so without that gate an unreviewed draft would land on a public permalink — §7.1 applies to the web at least as hard as it applies to the feed.

Secondary benefit: Route B needs media at a publicly accessible URL, and this puts that hosting in place already.

### Layer 7 — Learn (weekly)

Instagram Insights (native, free) gives saves, shares and profile visits per post. Track **saves and shares**, not likes. After 30 posts, cut the weakest format and double the winner.

Built 2026-09-19, and not as the manual sheet this section used to ask for. Three days after a post goes live, `src/telegram.py confirm` — the same poll that already watches for the publish tap — asks that post for its three numbers in the approval chat. You reply `120 14 33`, and they land in the post's own JSON as a `metrics` block, next to `published_at`. No second database, nothing to open on a laptop, and the numbers sit beside the post they describe.

`python src/learn.py` reads them back: medians by post type, colorway, domain and weekday, then every measured post ranked by saves. It holds back any group under three posts rather than ranking noise, and it computes no per-impression rate — impressions need the Professional-account API §4 rules out on cost, and a ratio invented from these three numbers would look rigorous and mean nothing.

This is what makes the cut-the-weakest-format decision above executable rather than remembered. Until there are thirty measured posts, `learn.py` says so on every run.

---

## 3. Source map

All sources below are free. Anything paid is flagged.

### Tier 1 — Primary sources (where news is born)

Journalists write *from* these. Reading them directly puts you level with reporters and ahead of aggregators.

**Company newsrooms** — for AI and tech, news drops here first: OpenAI, Google DeepMind, Google Research, Google's AI blog, Anthropic (news and research), Mistral, Cohere, Microsoft Research, NVIDIA (newsroom and developer blog), Apple (newsroom and Machine Learning Research), AWS Machine Learning, GitHub (AI blog and Copilot changelog), Hugging Face, Cloudflare, Waymo. Each declares where it `announces`, so its own page is labelled an announcement by code. Meta AI, Qwen, Z.ai, Xiaomi MiMo and, since 2026-12-04, xAI publish no live feed; their launches arrive through Hacker News.

**Institutions and journals, tech only:** MIT News, NASA Technology, IEEE Spectrum, Nature Materials (MIT News and Nature Materials kept for last since 2026-12-04, see §0.1). The research-institution, journal and science-press feeds were removed on 2026-10-16 (Caltech, Berkeley, Max Planck, CERN, Fermilab, NASA and ESA science, Nature News, Science, Cell, PNAS, PLOS, Quanta, Scientific American, Phys.org).

Most expose RSS at `/news/feed`, `/rss`, or `/feed`. Verify each URL loads before saving — publishers move these.

### Tier 2 — Preprints (genuinely ahead of the news cycle)

Built 2026-09-19 as `feeds/tier2_preprints.yaml`. Since 2026-10-16 it is
technology only: arXiv `cs.RO`, `cs.CL`, `cs.LG`, `cs.AI`, `cond-mat.mtrl-sci`,
`quant-ph` and `physics.app-ph`, plus Hugging Face Daily Papers. Since
2026-12-04 every Tier 2 feed is `secondary: true`: a Drop takes a paper only
when no other feed has a priority row left (§0.1). The
astronomy, biophysics and bioRxiv feeds were removed, and `quant-ph`'s physics
is named `science` by the beat and never queued. The history below is how the
tier was first built. This is the tier where the plan and the build diverge
most, so what follows is what was wired in and why — the measurements behind
each choice are in the feed file's header and are not repeated here.

- **arXiv, over `rss.arxiv.org`, not the API.** The API this section
  originally named (`export.arxiv.org/api/query`, `sortBy=submittedDate`) was
  tried first and abandoned: every category query came back `HTTP 429 Rate
  exceeded` or tarpitted to the timeout, and it stayed throttled across a
  five-minute gap, so it is a penalty an unattended 2-hourly job cannot
  carry. The daily announcement feed is static, answers in under a second,
  and costs nothing but the weekend — arXiv announces nothing Saturday or
  Sunday and says so in `<skipDays>`.
- **Categories: `cs.RO`, `cond-mat.mtrl-sci`, `quant-ph`, `astro-ph.EP`,
  `astro-ph.SR`, `physics.app-ph`, `physics.bio-ph`.** Not `cs.AI` and
  `cs.LG`, which this section named first. They are 241 submissions a day
  between them, Tier 1 already carries seven AI feeds from the labs
  themselves, and they are the worst fit for the `visual` scoring axis. What
  preprints usefully add is the half Tier 1 covers worst: materials, planets,
  applied physics, robots and biophysics.
- **bioRxiv, three subjects, not `subject=all`.** Bioengineering, biophysics
  and synthetic biology. The subject slug is the volume control; `all` is two
  days of mostly molecular biology with nothing to photograph.
- **medRxiv is deliberately not wired in.** It is unreviewed clinical
  research, and a wrong medical claim on a public slide is the highest-harm
  mistake this account can make. Layer 3b verifies a post against its source;
  here the source itself is the thing that has not been checked.
- **Not yet wired in:** Papers with Code and Hugging Face Daily Papers (free,
  pre-filtered for traction, would cut arXiv's noise) and the Semantic
  Scholar API (free key, exposes citation velocity). Both remain worth
  adding; neither is a feed, so each is code rather than a YAML entry.

⚠️ **Preprints are not peer-reviewed.** Always label them as such on-slide. See §7.
Every host in this tier is in `draft.py`'s `PREPRINT_HOSTS`, so an item from
it is `peer_reviewed: false` whatever Crossref or the model says, and the
template is required to show the flag.

### Tier 3 — Community signal (where things go viral first)

- **Hacker News Algolia API** — free, no key. `search_by_date` with `points>150`. Best early-warning system for tech.
- **Reddit** — r/technology, r/MachineLearning, r/programming, r/LocalLLaMA, r/EngineeringPorn. Append `.rss` to any subreddit URL. Free.
- **GitHub Trending** — daily, filtered by language. Free.
- **Product Hunt API** — free tier; new tools, feeds a weekly "3 tools you should know."
- **Bluesky** — real, free, open API. Build a list of ~200 researchers and labs and pull the firehose. Many researchers and engineers moved here, and unlike X it costs nothing to read programmatically.

*Not used: the X/Twitter API. Its read tiers are paid and the free tier does not support this use case.*

### Tier 4 — Curated newsletters (read by hand, not ingested)

**The Gmail-API bridge this section used to prescribe is retired, unbuilt.**
The plan was to subscribe with a dedicated Gmail and pull that inbox in so
newsletters became just another feed. Transport was never the constraint, so
no transport fixes it.

Two things went wrong with the original reasoning. The first is that "humans
doing Layer 2 filtering for free" was worth more when Layer 2 cost something;
it runs on a free tier already, so curation quality is the only thing left on
offer here, not saved budget. The second is the one that actually decides it:

> **A newsletter is ingestible only while one item is one story** — and that
> is a property of the item, not of the publication.

Most of the names below fail that test. Measured 2026-09-22:

| newsletter | newest item | |
|---|---|---|
| TLDR | "Googlebooks 💻, Grok 4.7 🤖, Google infiltrates hackers 👨‍💻", `description` empty, link to the issue page | digest |
| Import AI | "Import AI 473: The US's superintelligence strategy; …" — four papers, semicolons | digest |
| Ahead of AI | "GPT-6 Astra, Looped Transformers, and Hidden Reasoning" | digest |
| Interconnects | 69k chars, interview transcript | not a finding |
| The Pragmatic Engineer | `description` 144–200 chars — paywall truncation, as §Tier 5 warns | unusable |

An item carrying four papers cannot be scored on the four axes, cannot be
drafted from, and cannot be credited to one author — §7.3 is not satisfied by
naming one of four any more than a Signal's is. `ingest.py` would write one
row per issue and `draft.py` would draft a carousel from a table of contents.
TLDR has a perfectly good RSS feed at `tldr.tech/api/rss/tech`; it makes no
difference, which is the proof that the Gmail inbox would not have either.

So this tier stays a **reading list**: open it, take the idea, and run the
idea through the normal path. That is the same intake `evergreen-scout` does
for Tier 6, and it is where these belong — the digests are genuinely good at
telling a person what happened this week, which is not the same job as
supplying a row to `score.py`.

**AI:** Import AI (Jack Clark), The Batch (Andrew Ng), AlphaSignal, TLDR AI, Last Week in AI, Ahead of AI (Sebastian Raschka)
**Tech/Engineering:** IEEE Spectrum Tech Alert, Benedict Evans, Stratechery (free tier), The Pragmatic Engineer (free tier), Hacker Newsletter
**Space:** Payload, Rocket Report (Ars Technica)

The ones that *do* pass the test are essays rather than digests, and two of
them are wired in — see Tier 5.

### Tier 5 — Depth layer: Medium, Substack, Stack Exchange

**Not breaking-news sources.** They publish *after* the news. Their value is supplying the understanding and the angle that makes slide 3 better than everyone else's.

**Two of them are now feeds as well as reading.** Built 2026-09-22 as
`feeds/tier5_depth.yaml`: **Construction Physics** and **Practical
Engineering**, which pass Tier 4's one-item-one-story test every time or
nearly. Both are engineering and infrastructure, the half Tier 1 covers
worst — the same argument that picked Tier 2's arXiv categories. Together
they are 2.5 items/week, ~1.5 after the drop below, against the 45–100/day
of the tech-news sites `feeds/tier1_primary.yaml` records as rejected.

Construction Physics alternates essays with a recurring links column — 11 of
20 items on 2026-09-22 were "Reading List *date*" — so `reading list` is in
`ingest.DROP_PATTERNS` alongside the other recurring non-story columns, and
those never reach the LLM.

**A feed can answer 200 with a full item list and still be finished**, and
this section is where that was learned. `ingest.py` drops anything older than
`MAX_AGE_DAYS`, so a feed frozen last year contributes nothing forever while
every check that asks only whether entries came back passes it.
**SemiAnalysis** was the first choice here and died on it — 10 single-topic
essays on datacenters and fabs, exactly the gap this tier was opened for, and
a `lastBuildDate` of 23 Sep 2025. So did **Asianometry** (609 days) and
**The Gradient** (215).

Both checks measure it now, added 2026-09-22 in response: `verify_feeds.py`
prints each feed's newest-entry age and marks anything past
`STALE_AFTER_DAYS`, and `watch.py`'s `feeds` check reports it as a FIX on the
daily sweep. The bar is 60 days rather than `MAX_AGE_DAYS`' 7 because the
watcher must not cry wolf — measured across all 65 feeds the same day, the
live set ran median 0d, p90 5d, max 7d, and the three dead ones were 215d,
371d and 609d.

⚠️ **An essay is neither a paper nor coverage of one, and three of
`draft.py`'s guarantees quietly stop applying.** There is no DOI, so
`covered_papers()` cannot tell that an essay is about a paper already posted
— only the `fact-check` agent's step 8 can. `attribution` is written by the
model rather than taken from Crossref, which is §7.3's requirement in the one
case where the author being credited is the essayist themselves. And
`peer_reviewed` is the model's too, so an essay about preprint work can come
back claiming peer review with nothing in code to contradict it. The feed
file's header carries this at length. These are the rows where the
fact-check agent is doing real work rather than confirming Crossref.

**Medium** — RSS works and is free; insert `/feed` immediately after `medium.com`:
```
medium.com/feed/@username                     → author
medium.com/feed/tag/artificial-intelligence   → topic
medium.com/feed/[publication-slug]            → publication
medium.com/feed/[publication]/tagged/[tag]    → publication + tag
customdomain.com/feed                         → custom-domain publications
```
The `@` in profile feeds is mandatory. Custom-domain publications still proxy back to medium.com. **Paywalled posts are truncated to a preview in RSS — never full text.**

Follow specific authors and engineering publications, never raw tags — Medium's tag feeds are overwhelmingly low-effort SEO content, especially anything tagged AI. Worth following: Netflix Tech Blog (`netflixtechblog.com/feed`), Towards Data Science, Better Programming, Google Developers, Airbnb Engineering, Pinterest Engineering.

**Substack** — better than Medium by a wide margin, and RSS is free on every publication: `https://[publication].substack.com/feed`, or append `/feed` on custom domains.

Recommended: Import AI, Interconnects (Nathan Lambert), Understanding AI (Timothy Lee), Astral Codex Ten, **Construction Physics** (Brian Potter — outstanding for engineering), Noahpinion, Semianalysis, Payload, Exponential View. Also check **Substack Notes** manually as a discovery layer.

**Stack Exchange** — reframe entirely: this is not news, it is a live map of what people are confused about, which makes it the best source of educational post ideas available.

API — free, ~300 requests/day unauthenticated, ~10,000 with a free key, no OAuth for public reads:
```
https://api.stackexchange.com/2.3/questions?order=desc&sort=votes&tagged=machine-learning&site=stackoverflow
```
Per-tag RSS: `https://stackoverflow.com/feeds/tag/[tag]`

The sites that matter for gummietech are Stack Overflow's siblings:

| Site | Goldmine |
|---|---|
| stackoverflow.com | "Why does X happen?" in code, with expert answers |
| ai.stackexchange.com / stats.stackexchange.com | Conceptual ML, not code |
| cs.stackexchange.com | The idea behind an algorithm or a data structure |
| engineering.stackexchange.com | Real-world design tradeoffs |
| space.stackexchange.com | Spacecraft and launch hardware (secondary) |

**The play:** query each site sorted by all-time votes, pull the top 200 questions → a 200-post content calendar of questions people genuinely want answered, with expert answers already attached. Sort by `activity` instead to see what's hot this week.

**Similar platforms, all free:**

| Platform | Feed / API | Why |
|---|---|---|
| Dev.to | `dev.to/feed`, `/feed/tag/[tag]`, Forem API | Higher signal than Medium, no paywall |
| Hashnode | GraphQL API | Dev writing, clean data |
| Lobste.rs | `lobste.rs/rss` | Smaller, much higher quality than HN |
| LessWrong / Alignment Forum | GraphQL API | Deep AI thinking pre-mainstream |
| Ghost blogs | `[site]/rss` | Most independent tech blogs run Ghost |
| The Gradient, Quanta, Asterisk | RSS | Long-form, excellent carousel material |

### Tier 6 — Evergreen library (NOT a news pipeline)

Educational content, fun facts, and ideas are time-independent and non-competitive. This is what actually builds a following, because it gets saved and re-shared for years. Build it as a **separate batch-produced library** — a buffer so no day is ever missed.

Doubly important on a zero budget: evergreen posts have no API cost, no rate limits, and no deadline.

Technology only since 2026-10-16, like the rest of the account (tech first since 2026-09-27). The library is what a slow news day falls back on, so a science subject here would bring science back on exactly the days nothing else decides it. The science rows still in `docs/evergreen_queue.md` are waiting on the owner's decision.

| Source | What you get |
|---|---|
| Software post-mortems (`danluu/post-mortems`) | The failure is the story and the published report is the source — Retraction Watch for software |
| AI Incident Database | Documented failures of deployed AI, each with its citations |
| IEEE Milestones | Dated engineering and computing firsts, the tech counterpart of Nature Milestones |
| Foundational CS/ML papers (Papers We Love; the papers that named backprop, attention, dropout…) | Ideas that stay true; explainers like Distill and 3Blue1Brown supply the angle, the paper the credit |
| Stack Overflow / CS / AI / Cross Validated top questions | "Why does X happen?" with an expert answer attached |
| Hacker News all-time top stories | Essays and explanations people have already chosen to keep |
| Trendshift yearly repositories (quarterly skim, last among these) | Open-source tools that kept a year's attention; the README, pinned to a commit, is the source, the idea it makes usable is the post |
| 3Blue1Brown / Real Engineering / Computerphile back catalogs | Proven-viral tech concepts, reformattable for IG |
| Practical Engineering, Asianometry | Infrastructure and semiconductors, absent from IG |

**Batch-produce 30 of these in one sitting.** Target: never fewer than 15 approved evergreen posts in the queue.

`.claude/agents/evergreen-scout.md` is the intake for this tier: given a topic
family, it mines the sources above into a ranked shortlist of candidates —
each with a real source, a colorway, and a "why it matters" / "the catch"
angle — scored on the same four axes as `score.py`. It stops at the idea; a
person picks from the list and runs it through the normal draft → fact-check →
gate path. It never writes to `posts/` or drafts slide copy.

### Aggregation — do it in code, not with a service

Feedly Pro+ with Leo AI and Inoreader Pro are the convenient options, but both are **paid**. On a zero budget, skip them entirely: `feedparser` in Python does the same ingestion, and the LLM scoring layer (Layer 2) does the same filtering, better and for free.

- **RSSHub** — free and self-hostable; generates RSS for sources that killed theirs. Public instances exist but are rate-limited and unreliable; self-host if you need it.
- **NewsAPI / GNews / Currents** — free tiers exist but several prohibit production use on the free plan. Read the terms before depending on them. Not needed given Tiers 1–5.

### Not yet available: EurekAlert! (less relevant since 2026-10-16)

Embargoed access is reserved for people whose primary occupation is journalism at accredited outlets, working on daily/weekly/monthly deadlines. Applicants need **at least three months of published content consisting primarily of original journalistic reporting on science topics**; opinion-based blogs and new media outlets are not eligible. Registrants must digitally sign an embargo agreement.

A new Instagram page does not qualify, and this is a credentialing barrier rather than a paywall — there is no workaround. **Revisit at month 6+** once there is a body of original work. AlphaGalileo has similar requirements.

---

## 4. Tool stack — $0/month

| Layer | Free tool | Notes |
|---|---|---|
| Orchestration | **GitHub Actions** (cron for a Python script) | Unlimited minutes on public repos; 2,000 min/month private |
| Orchestration (alt) | **n8n self-hosted on Oracle Cloud Always Free** | 4 ARM cores + 24GB RAM, permanent, not a trial. Use if the visual editor is worth the setup. |
| Database / queue | **Google Sheets** (~10M cells) or **Supabase free** (500MB Postgres) | |
| Feed ingestion | **`feedparser`** in Python | No service needed |
| LLM scoring | **Gemini API free tier** (Flash) or **Groq free tier** | High volume, low stakes |
| Drafting | Free-tier LLM for routine posts; **this Claude project** for Breakdowns | |
| Image rendering | **Playwright → PNG** | Free and open source |
| Fonts / icons | **Google Fonts**, **Lucide** or **Tabler** | Free, self-hostable |
| Link in bio / archive | **GitHub Pages** | Free and unlimited on public repos; built and deployed by Actions |
| Image hosting | **GitHub Pages** or **Cloudflare R2 free tier** | Only needed for Graph API path |
| Design | **Figma free tier**, Canva free (manual only) | |
| Reels / video | **CapCut free**, **DaVinci Resolve free** | |
| Publishing | **Meta Business Suite Planner** | Free, first-party, carousels supported, no post cap |
| Analytics | **Instagram Insights** + Google Sheet | |
| Version control | **GitHub free** | Private repos included |

**Total: $0/month.**

### Free-tier edges to plan around

These are real limits, not obstacles to route around — knowing them up front prevents building on sand.

- **Airtable free caps at 1,000 records per base.** With ~40 feeds ingesting every 2 hours, that fills in roughly a week. This is why the stack uses Google Sheets or Supabase instead.
- **Gemini free tier is rate-limited** (roughly 15 requests/minute on Flash). Fine for scoring a few hundred items — batch the calls with a sleep between them rather than firing in parallel.
- **GitHub Actions scheduled runs can be delayed 10–30 minutes** during peak load on the free tier, and GitHub disables scheduled workflows after 60 days of repository inactivity. A monthly commit resets the clock. Neither matters for a 2-hour ingest cycle.
- **Canva Bulk Create is Pro-only.** Not worth working around; HTML→PNG is better output at zero cost.
- **Buffer free caps queued posts (~10) and Later free caps monthly posts (~30).** Meta Business Suite has neither cap, which is why it is Route A.
- **The X/Twitter API has no usable free read tier.** Bluesky replaces it for following researchers and engineers.

---

## 5. Design system

Locked before any automation, because everything downstream depends on it.

- **Canvas:** 1080×1350 (4:5 portrait — maximum feed real estate)
- **Type:** one variable grotesk for hooks and body (Archivo — its width axis lets a figure or a word be fitted to the column), one monospace for labels (IBM Plex Mono). Both free, from Google Fonts, self-hosted for rendering. Hook text must be readable as a thumbnail.
- **Color:** a set of field hues that rotate per post by topic family (since 2026-10-17 each family is a tech subject: `signal` AI, `orbit` software, `bloom` data and infrastructure, `ember` hardware) — and never twice in a row, which is the constraint that outranks the topic when the two disagree, because two posts in the same hue read as one post in the grid. Over a constant neutral and near-black. What makes the grid recognizable is *not* a fixed sequence of colors — it is the type (fitted display type, mono corner labels), the recurring devices (the selection box around a post's key phrase, the catch set as a diff when it corrects the cover's figure), and the slide rhythm (cream rest slide, dark "catch" slide, matching first and last slides), all of which hold while the hues change. The drawn `--ink` frame that did this job until 2026-09-28 is retired; see `docs/decisions/rendering.md`, "Design v2". See the colorway table in `CLAUDE.md`.
- **Fixed elements:** four mono corner labels on every slide — account and format, field, @gummietech, position (`02 / 05`); a `[source]` line on the final slide, and on every Signal item.
- **Rule:** if a slide has more than 25 words, it is two slides.

Design the template in Figma's free tier if it helps to see it, then translate to HTML/CSS — the HTML file is the production asset, not the Figma file.

*Direction chosen: playful/bright fields with an editorial type system. Field hues vary per post to suit the subject; the type, the corner labels and the slide rhythm carry the consistency. (Design v2, 2026-09-28 — the ink frame and the Outfit/Figtree pair were the v1 answer.)*

---

## 6. Captions, hashtags, discoverability

Hashtags matter far less than they used to — Instagram removed hashtag following and now leans on search keywords and content understanding.

- **First line = SEO.** Put the actual searchable terms in it: "AI agents," "quantum computing," "humanoid robot." Instagram indexes caption text.
- **3–5 hashtags maximum**, mixed: one broad (#technology), two niche (#machinelearning #robotics), one branded (#gummietech).
- **One link, and it is the archive.** `https://kemval.github.io/gummietechContent/` — newest post first, so the bio link always lands on what was posted today. A custom domain would cost ~$12/year and is the only thing in this plan that would break the $0 constraint; the default URL is fine until it isn't.
- **The newsletter is the audience nobody else owns** (2026-10-12). Substack, free: no subscriber cap, its own discovery network, and no cut until a subscription is paid — which needs Stripe, unavailable from Costa Rica, so free is not a sacrifice. No free tier anywhere sends RSS-to-email (Kit and beehiiv keep it paid), so the week is pasted by hand: `python src/site.py --newsletter`. The archive also carries `feed.xml` and a downloadable PDF per month — the "keep this" a reader can take away.
- **Always write alt text.** Accessibility win and a ranking signal. Already in the JSON schema.
- **End every caption with a question.** Comments are the strongest early-stage signal.
- **Reply to every comment in the first hour.** Non-negotiable, non-automatable.

---

## 7. Guardrails

These override efficiency, always.

1. **The human approval gate stays.** No post publishes without a person reading it.
2. **Preprints get labeled on-slide:** "Preprint — not yet peer-reviewed." A finding that fails to replicate after being posted as fact costs the credibility the whole account depends on. The transparency itself becomes a reason people trust @gummietech over pages that skip it.
3. **Attribution is a required field.** Turning someone's 3,000-word Substack essay into a carousel without credit is an IP problem and a fast way to make enemies in exactly the community whose support matters most. Use sources for the *idea and the understanding*; write every slide in original words; put "via @author" on the final slide and a link in the caption. Tag them — writers routinely reshare posts that credit them well, which is free reach from an audience that already cares.
4. **No fabricated numbers, dates, quotes, or study details.** If it isn't in the source, it doesn't go on the slide. Layer 3b checks this claim by claim against the fetched source; a claim it could not verify is held, not published.
5. **Never claim certainty the source doesn't have.** "Suggests," "early results indicate," "in mice" — keep the hedges the researchers used.
6. **Distinguish demo from product.** A lab demo is not a shipping capability.
7. **Free does not mean unverified.** A tool being on the free stack is not a guarantee it still is — check current terms before building a dependency on any free tier, and prefer open-source or first-party tools, which are least likely to change under you.

### What stays manual, permanently

Automate research, drafting, and design. **Never** automate: the approval gate, comment replies, DMs, or Stories. Stories are where followers become fans, and they need to sound like a person.

---

## 8. 30-day rollout

**Week 1 — Manual.** Post 7 days by hand using the 5-slide template. No automation. Find the voice, prove the format. Convert the account to Professional and link a Facebook Page (required for Business Suite scheduling). Decide the brand direction.

**Week 2 — Ingest + score.** Create the GitHub repo. Write the Python ingest script with ~40 feeds across Tiers 1–5 writing to Google Sheets. Add free-tier LLM scoring. Schedule it as a GitHub Action every 2 hours. Still writing and designing manually, but now opening a ranked list each morning instead of hunting.

**Week 3 — Auto-draft + auto-design.** Add the JSON drafting step and the Playwright PNG renderer. Morning becomes: review 5 candidates → approve 1 → edit copy → render. **Target: 20 minutes/day.** Batch-produce 30 evergreen posts.

**Week 4 — Publish + measure.** Schedule approved posts through Meta Business Suite (~5 min/day). Start the metrics sheet tracking saves and shares per post from Instagram Insights. After 30 posts, cut the weakest format and double the winner.

**Month 2+.** Consider the Graph API only if manual scheduling has become the real bottleneck. Begin building the original-reporting body of work that could eventually qualify for EurekAlert!.

---

## 9. Success metrics

| Metric | Why | Target by day 30 |
|---|---|---|
| **Saves per post** | Primary growth driver | Rising trend |
| **Shares per post** | Secondary growth driver | Rising trend |
| Follower growth rate | Lagging indicator | — |
| Comments in first hour | Early algorithmic signal | ≥5 |
| Time from source → published | Pipeline health | <45 min for a Drop |
| Days missed | Consistency | 0 |
| Evergreen queue depth | Buffer health | ≥15 approved |
| Monthly spend | Constraint | $0 |

Explicitly **not** a primary metric: likes.

---

## 10. Open decisions

- [x] Brand direction: playful/bright, with field hues rotating per post by topic (see §5)
- [ ] Instagram account converted to Professional + linked Facebook Page
- [ ] Orchestration: GitHub Actions (simpler) vs. n8n on Oracle Cloud (visual editor)
- [ ] Database: Google Sheets (simpler) vs. Supabase (scales better)
- [ ] Posting time locked (test 3 slots, pick by save rate)
- [~] Reels. **Decided for Drop reels** (2026-09-27): on request, from a published Drop, measured before they get a cadence (§1). **The Build** is still a person's, start to finish, and still unmade.
- [ ] **Proposed series, 2026-09-27** — not adopted. Each is a claim to test, with the number that settles it:
  - **The Catch, weekly.** A carousel of only the catches: the week's five most-hyped AI claims, one slide each, stating what the source does not support. It is slides 3–4's competitive advantage made into a whole post, and the most shareable thing the account could say. Cost: hand-written like a Breakdown, since a roundup of caveats is exactly where a free-tier model invents one. Settled by: shares per post against the Signal's median over four weeks.
  - **Measured, not claimed.** The pipeline's own data as posts: cron lateness, the 503 rate, what 8,000 scored headlines say about which beats score high. It is original data no other page has, and the start of the original-reporting body of work §8 names. The first is drafted: `posts/2026-09-28-the-cron-that-runs-late.json`. Settled by: saves and profile visits against the Breakdown median. Profile visits matter most here, because this is the Build's funnel job done in carousel form.
  - **Spanish slides, one test.** Render one Breakdown with its `es` block as the slides and post it as its own carousel. The archive already carries the Spanish, so the cost is a template switch and one gate. Settled by: reach from non-followers on that post against its English twin, read by eye from Insights, since `metrics` does not record reach. That is the only number that says whether a Costa Rica / Latin America audience is there. **Built 2026-10-12:** `python src/render.py posts/<breakdown>.json --lang es` (a Drop or a Breakdown) writes `output/<stem>-es/`; the caption stays the English one, so write the Spanish caption at the gate.
- [~] Spanish-language variant — Costa Rica base is an underserved-market advantage worth considering. **Decided for the archive** (2026-09-11): every archive page is bilingual, translated by `src/translate.py` at no cost and no per-post writing (§6b). **Still open for the feed:** Spanish slides or a second account are a per-post cost against the §8 budget, so the archive runs first and the traffic decides.
