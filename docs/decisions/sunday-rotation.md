# Sunday: "Can I run it?" and the rotation

Added 2026-10-18. The reach plan of 2026-10-12 had four phases. Phases 1–3
were PRs #34–#36. Phase 4, a post every Sunday that rotates through four
new formats, was planned and never built. On 2026-10-18 Sunday sent the
status report alone, and the owner remembered there had been a plan but
not what it was. It was found again in a session transcript. Its first
format is this one.

## What it is

`post_type: "reference"`: a cheat sheet about one model, with a catch. It
shares `sheet.html`, which adds the dark slide when the record has
`the_catch`. It is written by Claude in `weekly.yml` on Sunday, as the
term and the Breakdown are, and reviewed by `review.yml` like any post.

## Why each rule

- **Its own post_type, not `sheet` with a flag.** `sheet` has
  `catch=False`, and `proof.check_rhythm()` reads that from the table. A
  sheet also fills the glossary's Tuesday slot (`KINDS["glossary"].slot`),
  so a Sunday sheet would have counted toward the next week's Tuesday.
  `learn.py` groups by post_type, so its saves can be compared.
- **Built on a published post, not a queue row.** The owner asked for the
  week's fresh launch. The fresh launches reach this account as Drops and,
  mostly, as Signal items, and those have already passed a fact-check and
  the gate. Building on them keeps weekly.py's rule that credit is copied,
  never typed (`source_post`, "stem#N" for an item). Reading the sheet
  would also need gspread before the brief, and `weekly.py` is stdlib so
  that it runs before `pip install`.
- **Fresh means `FRESH_DAYS` (10)**, the Drop's `MAX_STORY_AGE_DAYS`. Older
  run posts are listed after the fresh posts: each repo is verified and
  running it is the subject. They are always listed, not only when nothing
  fresh is left (2026-11-15). Code cannot tell which fresh post has
  weights, so one fresh privacy Drop hid every run post and the writer
  had nothing to build on.
- **Claude picks from a menu.** No record says whether a model's weights
  can be downloaded, so code lists the candidates and the writer reads the
  sources. A pick from outside the menu is refused by `finish`.
- **The ladder is code** (`formats.LADDER`), checked term by term, so that
  every Sunday reads the same and two weeks can be compared. Machines, not
  VRAM figures: the owner's test was that a reader should not have to do
  sums.
- **`figure_sources`.** Memory and speed figures are rarely in the paper.
  They come from quantization tables or calculators, and that is where a
  confident wrong number gets in. Each figure names its URL, or its line
  says "estimated" and its entry names the arithmetic. The fact-check
  follows them, and treats a figure with no source as a BLOCK, by §7b's
  rule for run posts.
- **The cover is the verdict.** "Requirements of model X" is a label;
  "Yes, it runs on a MacBook Air" answers the question the reader came with.

## One slide for the ladder, and the rewrite

The owner picked all five machines on one slide over two slides of three
and two: the ladder is something to compare, and comparing across a swipe is
harder. Five entries fit at the sheet's type size only while each is one
line, so `MAX_RUNG_WORDS` (8) caps a rung's line and `finish` refuses a
longer one. Leaving it to `proof.py` would have held the post at the gate
instead. The cap is part of `render.word_budget()` (2026-11-15), not a
check of weekly.py's own. When only weekly.py held it, review.yml's
auto-fix lengthened every rung to 12 words and passed its `--budget`
guard, and slide 2 overflowed its frame at the gate.

A refusal used to end the run, and a person had to dispatch the whole post
again. Since this change, `weekly.yml` gives the writer one rewrite, with
`finish`'s reasons in `/tmp/weekly/finish.log`, for every kind and not only
this one. A draft refused twice fails the run as before, with the Telegram
failure notice.

## The watch

`watch.check_weekly()` asks about each kind within its own week, from the
day after its weekday. Sunday is the last day of the week, so that rule
would never ask about it. Sunday's kind is asked about on the Monday after,
once.

## The Incident Report, and the rotation

Built the same day, the second format. Two kinds share weekday 6, and
`weekly.scheduled()` gives Sunday to one of them by ISO week, in `KINDS`
order. The gate, `due` and `watch.check_weekly()` all ask it. Week 42, the
day the first reference went out, is even, which is why the reference comes
first in `KINDS`.

- **Its subject is an evergreen row, not a published post.** Incidents are
  evergreen and the queue already holds them with a primary and a credit.
  Rows are marked `**Kind** — incident` by a person, because "is this an
  incident with a stated cause and fix" is a judgement. #9 (Uber, Tempe) is
  a death, and the owner did not ask for one on a rotation.
- **`src/evergreen.py`** holds the row parser. `draft.py` had it, and
  `weekly.py` cannot import `draft.py` (gspread, before `pip install`). A
  second copy of the regexes would have been a second place for the
  queue's shape to drift.
- **`incident_report`, a fifth label.** These sources are post-mortems and
  official findings. With `peer_reviewed: false` the slides would have said
  "Preprint", and with `true` the archive page would have said
  "Peer-reviewed". Both are false. The label is code's (`weekly.py`),
  like `news_report`.

### The timeline slide

The owner went through five versions on 2026-10-18. The "1/3" ghost read
as the Breakdown's. Solid black, outlined, monospaced and light timestamps
were all off-brand. What stayed is the brand's glass: each entry is
"<time>: <Sentence>", the slide shows the whole entry as text, and the time
is set again as the glass ghost. One layout option carries it, in
`slides_layout.js`, opt-in:

- `data-fill`: the layout pass tries the phrase on 1–4 lines and keeps the
  break that sets it largest in the room under the text. "About 36 seconds
  in" fills the slide as "About 36 / seconds / in". The owner chose that
  over a smaller version with no single short word on its own line.
- Every bottom ghost, in every format, now sits clear of the grid's centre
  tick (y 1130–1240). The tick used to cut through the glass, and it did
  so in Breakdowns before this format existed.
- On cream (slide 2) the glass is shaded with the post's lead hue at 28%,
  not 9% ink. The ink shade read as grey glass. A strong lead (signal's
  pink) at 45% read as solid paint, and 28% keeps both looking like glass.

`finish` refuses an entry that is not "<time>: <Sentence>", a time over
`MAX_TIME_WORDS` (4) words, or a sentence that starts in lower case. The
writer gets one rewrite.

## Recent incidents first (2026-11-09)

The first two Incident Reports told evergreen rows, Ariane 5 (1996) and
Knight Capital (2012). The owner turned the second down: the point is a
recent, relevant failure. So `weekly.recent_incidents()` now lists the last
`INCIDENT_FRESH_DAYS` (14, the rotation's cadence) of entries from
`feeds/incidents.yaml` that read like a post-mortem (`POSTMORTEM_RE`) and
that no post carries yet. The writer picks the one most readers noticed
whose page is the operator's own and states a cause and a fix, or answers
`source_pick: "evergreen"` and tells the next row as before.

- **Code shortlists, the writer judges.** Status pages post every degraded
  minute, and whether one names a cause is reading, not a keyword.
- **A feed of nothing but post-mortems skips the keywords** (2026-11-11).
  Fly.io's infra log titles say what broke ("…went read-only after etcd
  hit its space quota"), so only 3 of its last 6 matched `POSTMORTEM_RE`.
  Its entry carries `all_incidents: true` (`reads_like_postmortem()`).
  Widening the pattern instead would let the status pages' every degraded
  minute through; set the flag only on a feed with nothing else in it.
- **The credit is still code's.** The brief saves its menu to
  `/tmp/weekly/menu.json` and `finish` copies the operator, the page's
  title and its date from it; a pick outside the menu is refused, so the
  rewrite gets one more go.
- **`ingest: false` on the file.** These feeds are not stories for the
  sheet: scoring every status entry would spend Gemini's daily cap on rows
  score.py rejects. verify_feeds.py and watch.py still sweep them.
- **Measured on 2026-11-09:** official post-mortems are rare. Cloudflare's
  post-mortem tag was 192 days quiet, GitHub's availability report is
  monthly, and Hacker News had one outage over 100 points in 30 days. Many
  incident Sundays will still fall back to the queue; that is expected,
  not a fault.
- **The write job installs requirements.txt before the brief** now, for
  feedparser and yaml. `due` still runs on the bare runner.

## A reference with no subject tells the incident (2026-11-29)

Week 48's six candidates were cloud features, app updates and two utilities,
with no model whose weights anyone can download. The writer, rightly,
wrote nothing, and the run failed. Its three later firings would have spent
Claude quota failing the same way, and Sunday went empty.

- **One Sunday, one post.** Both kinds' `slot` is `("reference",
  "incident")`, so either one fills the Sunday for `due` and for
  `watch.check_weekly()`.
- **The workflow switches, not the writer.** When a scheduled reference
  leaves no draft, `weekly.yml` writes the incident's brief, sets `KIND`
  to incident in `GITHUB_ENV` and runs a second writer. One brief per
  session keeps each writer's instructions single-minded. A reference
  dispatched by hand still fails, because a person asked for that kind.
- **The rotation does not move.** The next week is still whatever its ISO
  week says, so two incidents can run back to back.
- **Widening the reference past models was rejected.** On 2026-11-15
  tinyworldformer's ladder had five identical rungs and was held. A tool
  that runs anywhere gives a ladder that compares nothing.

## Step by step, the third kind (2026-11-29)

The owner asked, the same day, whether "Can I run it?" could take any
runnable tool. It could not (above), so the tool got a format of its own.

- **A third Sunday kind, `guide`.** `scheduled()` takes turns over three
  ISO weeks in KINDS order. Week 48 is a reference either way, and past
  Sundays are history, so nothing already posted changes its slot.
- **Its menu reaches back `GUIDE_DAYS` (30)**, any beat, Drops, run posts
  and Signal items no guide covers (rejected ones included). A useful
  free tool is still useful a month on; news is not.
- **`steps_source` is the maker's page**, never rendered, for the
  fact-check (its guide section) to read every step against: the menu
  names and the order are where a confident wrong guide gets in.
- **`instructions` on the Format** lifts wording.py's reader rule for it.
  That rule stops "you can" promising access to a maker's release; a
  guide's tool is checked to be free and out, and "Open Settings" is the
  format. The figure rule still holds.
- **It falls back to the incident too**, in the same workflow step as the
  reference.
- **`posts/era-guide.json` is its fixture** in check.yml.

## Kit for…, the fourth kind (2026-12-07)

Hype Check and True or false? were what was left of phase 4. Shown other
options, the owner picked "Kit for…": one everyday job ("lock down your
accounts") and three to five free tools for it, one slide each. It is the
format people save most, and it never runs out of subjects. The owner
approved the slides from a rendered prototype, and with them three rules:
the kit takes Hype Check's turn, Claude proposes the job and the tools,
and each tool's own page is its source.

- **A fourth Sunday kind, `kit`.** `scheduled()` takes turns over four ISO
  weeks. Four, not five, and in this order, because week 50 (2026-12-13),
  the first guide, stays a guide (50 is 2 modulo both 3 and 4); week 51 is
  the first kit. Past Sundays moved slots on paper, so
  `test_a_sunday_with_nothing_is_said_on_the_monday` now asks
  `scheduled()` instead of naming the kind.
- **Built on no post.** A guide's tool is in a published post; a kit's
  five are not, and requiring that would leave it nothing to build on. So
  its credit is per tool (`attribution`, `source_url`), as a Signal item's
  is, and `formats.entries` gives the archive one source line per maker.
- **Each tool is "Name: line", ending on "Free: …".** One prose string per
  tool, because `key` names one field and translate.py, proof.py and the
  archive read exactly that one. The PAIR split gives the name its line;
  the "Free:" split gives the slide its bold line. What the free plan
  covers is this format's claim, and plans change, so the fact-check
  reads it against the maker's page as it is that day.
- **Every tool is an announcement, by code.** `finish` sets
  `peer_reviewed: false, announcement: true` on each, so nothing calls a
  pricing page a preprint.
- **No tool page twice.** `finish` refuses a tool page any earlier kit
  used, rejected ones included, so the kits do not settle into the same
  four favourites. Only dated files count: `posts/era-kit.json` is
  check.yml's fixture, not a kit.
- **It falls back to the incident too**, in the same workflow step.

## Not built yet

True or false?, the last of phase 4. Hype Check was replaced by the kit.
A fifth kind would move every Sunday's turn again; check the next promised
one with `scheduled()` before adding it.
