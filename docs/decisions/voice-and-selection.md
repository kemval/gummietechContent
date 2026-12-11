# Voice and selection: what gets picked, and how it is told

Decided 2026-10-07. CLAUDE.md states the rules; this is why.

## What prompted it

The owner reads The Rundown AI, Ben's Bites, TLDR AI and Techpresso, and asked
for gummietech to feel like them. Asked what exactly, they named two things:
**the information** those digests choose, and **how they tell it**. They tell
it plainly, close to the reader, so the reader feels a step ahead.

The account was built to do the opposite on both counts:

- **Selection.** `score.py` scored "product launches with no technical
  substance" at 3 or below on every axis, and its four axes (novelty, visual,
  explain, surprise) never asked whether a reader would care. The week this
  was decided, TLDR AI led with Mistral Large 4, an OpenAI API, Gemini 4 and
  GPT-6.1. A launch like those could not reach the queue. A reverse-engineered
  iPod headset protocol could.
- **Voice.** The prompt said "smart non-expert" and nothing else about how to
  sound, so the free-tier model wrote abstracts. The Drop of 2026-10-05 opened
  with "Hemant reverse-engineered Mikey's I2C resistive button protocol…".
  Every word of that was true, and almost nobody would stop scrolling for it.

## What changed

**Relevance, as a lift.** `score.py` asks in the same call for `relevance`:
"would a curious person who uses technology want to know this today?" It is
not averaged in. At `LIFT_AT` (8) or above it *is* the item's score; below
that, the mean of the four original axes stands. So it can raise a launch
and never sink a finding. The threshold is still 7.0. It is stored in
`notes` next to the axes (`n6 v3 e7 s6 r8`), so the sheet needed no new
column.

Two other shapes were measured first on 2026-10-07, on the same rows with
Groq's `gpt-oss-120b`, and both were rejected:

| shape | 60 recent rows queued | lab launches past 7 |
|---|---|---|
| old prompt | 10–19 | 1 of 40 |
| relevance as a fifth averaged axis | 2 | 1 of 40, while customer stories rose to 6–6.4 |
| relevance in place of `visual` | 1 | 0 of 40 |
| **relevance as a lift (chosen)** | **5** | JPEG XL in Chrome lifted in; no marketing lifted |

The model gives nearly everything a relevance of 4–7, so any average with it
drags the queue down without letting launches through. As a lift, only the
8s count.

What the lift run also showed: six narrow biophysics preprints fell out of
the queue. The formula does not touch them; the model scores their other
axes lower once the prompt talks about relevance. That is the direction the
owner asked for, so it stays, but nothing was designed to do it.

**Scores are noisy, and the batch matters.** The same OpenAI GPT-6 Astra
announcement got relevance 8 in a batch of four and 2 in a batch of fifteen
customer stories, where the model read everything as marketing. Production
batches are mixed feeds, which is the case that worked. Rows scored before
2026-10-07 keep their old score. `score.py` only ever scores `new` rows, so
the 3,227-row queue of that date turns over only as ingest adds new items.

**Launches are news.** A model, feature or tool people can use scores on what
it does and how many people it reaches, as long as the item states a concrete
capability. These stay at 3 or below: funding and acquisitions, hiring,
firings and personnel news, lawsuits and company drama, opinion, listicles,
awards, conferences, and announcements that name no capability (marketing).

**Drama stays out on purpose.** The digests cover firings and lawsuits. We do
not: they are the stories we can least verify against a primary source,
they go stale fastest, and they are the ones a wrong detail costs the most
on.

**Primary sources for launches.** A lab's own announcement is what
fact-check verifies a launch against, so the labs' feeds are the intake:
Mistral was added (`feeds/tier1_primary.yaml`). Anthropic and Meta AI publish
no feed. That was checked on 2026-10-07 and recorded in that file's header,
and their launches still arrive through Hacker News 200+. With no DOI,
`draft.py` drafts from the announcement with its usual warning: paper-first
degrades, it does not fail.

**Footnotes are not the paper.** The first launch drafted under this
change was credited to "Gotham et al., Digital Libraries for Musicology
(2023)". `openai.com/index/gpt-6-astra` said "citation" in its markup.
`doi_candidates()` treated that as a cue and took the first DOI after it:
footnote 7, 135k characters later, a dataset the model was evaluated on.
Launch pages cite in footnotes, so a weak cue now only names a DOI within
`WEAK_CUE_REACH` (2,000 characters) of it. With that, the page falls back
to drafting from the announcement, credited to OpenAI.

**Unreviewed is not preprint.** The same draft's cover said "Preprint —
not yet peer-reviewed". `peer_reviewed` had two values, and a company
launch is neither a paper nor a preprint. Before this change almost no
launch reached a draft, so nobody noticed. Now every launch would have been
mislabelled. The fix is a third state, `announcement`, decided by one
function (`formats.preprint()`) that the slides, proof, reel, archive and
gate all read. The model proposes it; code drops it for a resolved paper or
a preprint host; fact-check checks it both ways. The cover then says what
the source is ("Announcement — not a peer-reviewed study"), not only what
it is not.

**Only fresh news is drafted.** The fact-check of that first draft also
caught "just launched" on a launch from September 3, which OpenAI had
already replaced. `pick_row()` ranked the queue by score alone, and the
queue held 3,227 rows, mostly from September. So a launch reached a draft
a month late, and a reader who follows us to be ahead would have been
behind. A queued row whose story is older than `MAX_STORY_AGE_DAYS` (10)
is no longer chosen. The age is read from `published`, else `fetched_at`,
and a row with neither is too old. The rows stay queued, and `--row` is
still the override. 10 days rather than ingest's 7-day window, because the
window measures the story at fetch and this measures it at drafting. The
rule lives in `ingest.py` next to that window, so `draft.py` and
`watch.py`'s queue check count the same rows. On the live sheet that day,
760 of 3,230 queued rows were fresh, and the pick moved from a September
row to a story published that morning. The voice guide also gained "no
time words", since the model cannot know today's date.

**Three days, not ten (2026-12-11).** Ten days still let week-old news
through. On 2026-12-11 the Drop drafted an Exchange zero-day published
12-07, then a Chrome patch from 12-09 on "Another story", and the owner
turned both down as last week's news. Neither was a repeat of a post:
security and launch coverage is everywhere within a day or two, so four
days late already reads as a repeat. `MAX_STORY_AGE_DAYS` is now 3. The
cost is a thinner pool: a Saturday Signal can come out short
(`SIGNAL_MIN_ITEMS`), and a quiet stretch can leave a Drop day with
nothing fresh, which `pick_row()` says rather than drafting old news.
Same-story siblings from other outlets were already held off by the lead
CVE (`lead_cve()`): BleepingComputer's report, its CISA follow-up and
Krebs's Patch Tuesday all lead with CVE-2026-145693.

**What the model would not follow, code enforces.** The voice was tested
on the production models before it shipped. Three launches were drafted on
Gemini and each draft was fact-checked, in three rounds; rules were moved
from the guide into the prompt's own rules between rounds. Attribution
("OpenAI says") and the time words were fixed by moving them into the
prompt. Lost qualifiers, invented causes and "you can" kept coming back in
new places each round: one BLOCK and two FIXes in the second round, and
visible errors in the third. A free-tier model does not follow fifteen
rules reliably, and more rules gave less each time. So the rules a word
list can check live in `src/wording.py`. `draft.py` drops a cover line with
a dating word, or with "you" in an announcement; `proof.py` reports any
left on a slide or in the caption as a FIX, which reaches the gate. A
question is exempt from the "you" rule, because every caption ends by
asking the reader one; the first version of the check flagged all three
captions. The word list is narrower than the guide's. Run over the 35 posts
in `posts/`, the guide's full list flagged 9, nearly all wrongly: "ice can
now be 3D printed", "today's quantum computers", and the Signal's own "this
week". Without "now", "today" and "new", and with "this week" allowed in a
roundup, it flags 2: "AI code generation just beat human experts", which
is right, and "just 100 Myr after the Big Bang", where "just" means "only".
That is why it is a FIX. A third rule joined them on 2026-10-08: in an announcement, a
sentence with a percentage, a multiple or a points gain and no "says" or
"reports". Every announcement in two Groq rounds broke it, though the
prompt says it twice; run over those drafts it flagged exactly the lines
the fact-check did and nothing else, and plain counts ("740 million
parameters", "Chrome 155") are left alone because the fact-check passes
them. Writing it also fixed the sentence split, which broke at the full
stop in "9.92" and ".jxl". Everything else is judgement and stays with fact-check, which
caught every error in all three rounds before anything reached a slide.

**Code labels a launch when it can.** The announcement state started as
the model's proposal. That left the Signal unable to carry a launch,
because it labels only what code can, and it left a launch's label resting
on the model. Each newsroom feed now declares the URL prefixes where its
company announces (`announces`, measured from the sheet). A page under one
of them with no paper is an announcement by code, the twin of
`PREPRINT_HOSTS`. On the live sheet, every recent maker-page row without a
paper was labelled so, and the two that describe a paper (PNAS, Science
Robotics) stayed papers. The Signal prompt marks those sources, so each
item attributes its maker's numbers. The same prefixes give a launch its
duplicate key: see `dedup.md`.

**A launch's own page can sit outside its newsroom.** On 2026-10-17, after
the switch to tech only, the queue was mostly coverage with no DOI, and the
Signal found four labellable items in 25 rows and gave up. Four of the skipped rows
were the maker's own product pages linked from Hacker News
(anthropic.com/claude-haiku-5-5, deepmind.google/models/gemini/,
apple.com/apple-homeview/), outside the measured /news/ and /blog/
prefixes. Anthropic, DeepMind and Apple now announce on their whole host,
and Google's AI blog, Apple ML Research and Anthropic Research were added as
newsrooms. Coverage of a launch is still not labellable by code. Whether a
Signal may carry it is the owner's decision, not this note's.

**Coverage is a news report (2026-10-17, the owner's decision).** The
fourth label, beside peer-reviewed, preprint and announcement, and like
them decided by code: a page under an outlet's `reports` prefix (measured
from the sheet, in `feeds/*.yaml`) with no paper behind it. The cover says
"News report — not a peer-reviewed study"; a Signal item's credit ends
"— news report". It says what the source is and nothing about the work, so
it is true whatever the story covers, and a resolved paper still wins.
Only declared outlets: an undeclared host may be a maker's own page
(research.meta.ai has no feed to declare it), and "news report" would be
false there. Following the coverage's link to the maker's page was not
taken: coverage links the wrong announcement as readily as the right one
(see above). Both Drops and Signals, at the owner's call; on a Drop it
replaces the model's guess.

**The voice lives in `docs/voice.md`.** It is a doc rather than prompt text
so a person can change how the account sounds without touching code.
`draft.voice()` pastes it into the Drop, run and Signal prompts, from its
first `##` heading on. Pasting it was not enough on its own: the Drop
prompt's field instructions ("name the bottleneck it removes", "the
assumption it breaks") outranked it, and the first test drafts came back in
the old register. Those instructions were rewritten in the same voice. The rewrite then contradicted the prompt's own fact rules, and the 2026-10-08 Groq round showed where: hook 2 ("start from something the reader knows") came back as analogies ("ticks like a tiny atom"), hook 3 ("the number made concrete, 'as thin as'") as converted or misread figures, and `why_it_matters` ("what changes for a person") as uses a physics paper never names, three BLOCKs on one draft. The field instructions now ask for the thing the story is about, the number as stated, and what the text says it changes; nothing was added to the rules. The next round drew no BLOCK outside an empty catch. `weekly.py`'s brief tells Claude to read it before
writing a term or a Breakdown. A missing file stops the draft with the
command that restores it, rather than drafting in no voice at all.

## What did not change

- **Facts.** Every prompt rule that says a claim must come from the source
  still outranks the voice, and both prompts say so in those words. The
  relatable angle has to be in the source too. "Do not invent a reader
  consequence" is the voice's own first exception, because "what changes for
  you" is exactly where a model invents.
- **The catch, fact-check, the human gate, and `pick_row()`'s tech-first
  preference.** The account is still credible first. It is now credible
  about the things its readers actually follow.
- **Word limits.** Plainer is not longer.

## Settled by

`learn.py`. Saves and shares on Drops drafted after 2026-10-07 against the
ones before. If launches drag the numbers down, the threshold or the
relevance wording is the thing to change, not the voice file.

## Useful over newsworthy (2026-11-05)

**What prompted it.** The owner said the posts no longer felt relevant or
useful. The posts agreed: of the 18 published from 10-12 to 11-01, nine were
a company's own announcement, several of them spec sheets ("Apple says
iPhone Duo's inner screen is 50 percent larger", "Google says Gemini 4
Carbon is its strongest model yet"). The Signal of week 44 was four
apple.com pages about one event; week 43 was three items about Anthropic.
Asked what they wanted instead, the owner named practical guides, security
and free tools: "something relevant that can be applied and that helps".

**Relevance asks whether the reader can act.** The question was "would a
curious person who uses technology want to know this today?", and a launch
event answers yes to it. It is now "can they do, change, protect or decide
something after reading it?": 9-10 for a flaw with a fix to apply, a scam
going around, a free tool or open model to download, a setting millions can
turn on or off. A maker's own figures (faster, brighter, more parameters, a
benchmark it ran) are marketing unless the item says what a person can now
do. Still a lift at `LIFT_AT`, for the reasons above.

**The feeds had nothing to act on.** No security source was wired in, so a
patch to install could not reach the queue whatever the prompt said.
Added: BleepingComputer, Krebs on Security and Malwarebytes Labs
(`tier1_primary.yaml`, as `reports`), and Show HN at 100 points
(`tier3_signal.yaml`) for free tools.

**Measured before shipping**, on 56 real rows from the last five days plus
the new feeds' current items, scored with both prompts in mixed batches
(Gemini 3.5 Flash Lite, which overloaded partway and failed over to Groq
`gpt-oss-120b`, so part of the run is the drafting model's):

| prompt | queued | from the new feeds |
|---|---|---|
| "want to know today" | 13 of 56 | 3 |
| "can act on it" | 14 of 56 | 10 |

In: a Zyxel zero-day with its fix, a backdoored Linux web server, the fake
Apple Cash reward scam, 1.3 million backdoored TV boxes, a tool that prices
a pre-built PC part by part, an open speech model. Out: a gut-inspired
biobattery, an aerogel, an MIT vaccination system, "Google wants video AI to
understand what people need". The queue kept its size. Two arXiv robotics
rows also rose past 7 on the axes, with relevance 2: noise, not the change.

**A Signal takes at most `SIGNAL_PER_SITE` (2) items from one site**
(`draft.settled_candidates`). The site is what code knows, not the company,
so coverage of a maker on a news site counts as that site's.

**The risk this leaves.** Security now scores highest, and `pick_row()`
takes the top score, so a run of breach stories is possible. Watch the
next two weeks; if every Drop is a breach, the place to fix it is the
pick, not the score.

## What to do, on its own slide (2026-11-05)

The same day, the owner asked that a security Drop say what to do. It is an
optional `what_to_do` section of the Drop (`formats.py`), not a new
`post_type`: everything that reads the table (word budget, translation,
archive, gate) picked it up unchanged, and a new type would have meant a new
archive filter and a second answer to "was today's Drop drafted". The slide
goes before the catch, so the catch stays second to last and dark, and the
rhythm is `rhythm(6)`, the one `run.html` already uses.

It exists only when the source states a step. The prompt asks for `""`
otherwise and `draft.validate()` drops the key, rather than holding an empty
slide the way an empty catch is held: a Drop without a step is a whole post,
and a step the source does not give is the worst claim this account could
make, on the slide a reader acts on with their own device. The fact-check's
§7e BLOCKs one.

Tried on Malwarebytes' "Chrome 157 fixes 213 security issues" on Groq: the
step came back as "Open Chrome Settings → About Google Chrome and click
Relaunch to install version 157", which is the article's own instruction.
The six slides passed `proof.py` but for the empty catch, which is the
existing hold.

The reel takes it as a sixth scene, timed exactly as the other five: the
same `--scene` (3.5s), the same fade and rise, the cover's return moved one
scene later (`--scenes` on the stage). Nothing the owner approved on the
five-scene reel changed. The Chrome 157 draft rendered at 21.5s, passed
every frame's safe-zone and flag checks, and its first and last frames
match at 44 dB PSNR, so the loop has no seam.

## The pick varies (2026-11-16)

**What prompted it.** The streak the 11-05 note warned about came. From
11-06 every Drop was security or privacy (D-Link zero-days, Outlook and
DMARC, Gemini and Drive, CastleRAT, then Patch Tuesday after the car
tracking draft and a Chrome patch were turned down at the gate), and both
Signals since were five security items each. October had done the same
with launches. The owner asked how the choosing could improve.

**Why the pick and not the score.** On the live sheet that day, 216 rows
were fresh and queued, and 36 of the top 45 scored exactly 9.00, nearly
all security. Once relevance lifts a row, it is the row's whole score, so
the axes stop counting and a tie went to the newest row: in practice the
latest BleepingComputer item (41 of the 216). "Windows Server 2016 reaches
end of support" (`n2 v2 e8 s2 r9`) tied a free open-source app
(`n8 v8 e9 s8 r9`). And nothing about the pick knew what had gone out.

**What changed, all in `draft.pick_row()`:**

- **A tie goes to the stronger axes**, read back from the row's note
  (`score.axes_mean()`), then to the newest row as before.
- **A Drop passes over the beats of the last `VARY_LAST_DROPS` (2)
  Drops** (`recent_drop_beats()`, run posts included, in
  `render.post_order()` because `posts/era*.json` are undated fixtures).
  **A Signal passes over a beat it already has `SIGNAL_PER_BEAT` (2) of.**
  Both are preferences: when nothing else is queued, the beat repeats with
  a note in the log, rather than the Drop going undrafted or the Signal
  going out short. Every queued row has cleared `THRESHOLD`, so the row
  taken instead is still one score.py called worth posting.
- **`security` is a beat**, split out of `computing`, because a streak the
  beats cannot name is one this rule cannot see. Rows already queued keep
  the beat they were given; `score.py --beats --again` re-names them, and
  without it they age out of the 10-day window by about 11-26.

**Not changed, on purpose.** The score and the relevance prompt. Much of
what scores 10 is enterprise gear the reader does not own (Barracuda ESG,
N-able, Check Point, Cisco BroadWorks, the D-Link DGS-3130 that went out);
asking relevance whether the reader owns the thing is a prompt change, so
it waits for a measured re-score on real rows, as the 10-07 and 11-05
changes did.

**Settled by** the next two weeks of Drops: if every one is still a single
subject under a different beat name, the beat rule is the thing to tighten.

## An editor ranks the finalists (2026-11-20)

**What prompted it.** The owner said some picks were not interesting. The
first guess was that `visual` and `explain`, two axes that ask how easy a
story is to make slides of, were carrying dull stories. The sheet said
otherwise. Of the eight Drops and run posts from 11-01 to 11-18, seven won
on the relevance lift, where the axes do not count, and the winners' `visual`
was low (2 to 6). The real problem was saturation: of the 280 fresh queued
rows, 218 were lifted and 228 sat at 8 or above, mostly security at 9 or
10. The score had stopped choosing. The tie-break did (the axes mean, then
the newest row), and Flash Lite scoring rows one at a time never sees two
stories side by side.

An outside proposal suggested a weighted six-axis score. That was not
taken: it averages relevance in, which is what gutted the queue on 10-07.
Its finalist evaluator was taken.

**What changed.** For a Drop drawn from the sheet, `settled_candidates()`
takes the top `FINALISTS` (8) of `ranked_pool()`, at most
`FINALISTS_PER_BEAT` (3) per beat while other beats are queued, and asks the
drafting model once to rank them by "if this is not posted today, what would
the reader miss?" (`EDITOR_PROMPT`). The walk then takes the editor's order,
so a duplicate among the finalists falls to the editor's next pick, not the
score's. The reason for the pick is written as `picked_because`, code's
alone, and shown at the gate as **Why this story**.

- One request a Drop, on the provider already configured. No new key, no
  new quota.
- Any failure (network, quota, a reply that is not the ranking) prints a
  warning and leaves the score order exactly as it was.
- A Signal, `--row`, `--url` and `--evergreen` never ask the editor.

The per-beat cap came from the first live run: all eight finalists were
security items at 10, so the editor only ever compared flaws with flaws.

**Settled by** the Drops of the next two weeks and the owner's read at the
gate. If **Why this story** is often a reason the owner disagrees with, fix
the prompt. If the editor keeps picking what the score would have picked,
it is not earning its call.

## Known over niche (2026-12-04)

**What prompted it.** The watch reported 21 of one day's 35 queued rows let
in by relevance alone, and the week's drafts were a Ford recall, malware in
GGUF files, a one-person "YouTube Ad Punisher" repository, a Tech Xplore
storage prototype and an arXiv slide generator. The owner did not like them
and named every kind: too much security, off-topic, dry papers, obscure
repositories. They asked for launches from products people know, open
models that matter, security only when millions are exposed, and the
stories tech is talking about.

**"Can the reader act" was too wide.** Almost any flaw, recall or free
repository has a step a reader could take, so the 11-05 question lifted
them all. The relevance question is now about reach: does this change
something for many people, in a product they know? 9–10 is a launch from a
maker millions use, an open model from a major lab, or a flaw or scam in
something millions use; 7–8 is a story the whole tech press is covering or
a major release of an established project; a personal project, a Show HN, a
niche flaw or breach and a prototype nobody can use are capped at 5; recalls
are 3 or below. The editor's prompt asks the same question.

**Measured before shipping** on the 82 rows queued 12-02 to 12-04, re-scored
read-only on Flash Lite with the new prompt: 32 stay queued at `LIFT_AT` 8,
and the top ten at 9 were Gemini 4 Live, Chrome's 21-flaw update, Android
17's fixes, Meta's AI labels on Instagram and Chrome's HTTPS push. Show HN
projects, papers, Tech Xplore, single-company breaches and enterprise
flaws (Veeam, Acronis, HPE) fell below 7. `LIFT_AT` 9, which the watch's
lift line had suggested, kept 20 and cut WhatsApp blocking old iPhones,
MiniMax-M4 and Nemotron (relevance 8) — so it stayed at 8. Rows already
queued keep their old scores until they age out of the fresh window (ten
days); the pick's half (`tech-first.md`) applies at once.
