# The GitHub Actions scheduler

Moved verbatim from `CLAUDE.md` on 2026-09-28. `CLAUDE.md` keeps the
rule in a line; this keeps the reasoning and the measurements behind it.
Section names below ("see **X**") refer to `CLAUDE.md`'s headings.

**GitHub Actions on the free tier** delays scheduled runs by 10–30 minutes at
peak and disables scheduled workflows after 60 days of repo inactivity.
Neither matters for a 2-hour cycle, but do not build anything that assumes
punctual execution.

**It also does not honour a high-frequency cron, and a cron is a request
rather than a promise.** `publish.yml` asks for `*/15 * * * *` and gets
roughly one run every two hours: measured on 2026-09-20, eight runs across
19.5 hours — 06:04, 10:52, 14:01, 17:15, 19:24, 21:31, 23:30, 01:36 UTC.
Read every "every 15 minutes" in this file as "a handful of times a day, on
GitHub's terms". What that changes: a tap is recorded within a couple of
hours rather than minutes, and anything rate-limited to one per poll drains
about eight times slower than the cron suggests. What it does not change:
nothing here is correctness-dependent on the interval — `confirm` is
idempotent, and a tap replays for 24 hours whatever the cadence.

**A once-a-day cron is not shed, it is delivered hours late — a different
failure with a different fix.** `daily.yml` has been honoured every single
time it asked (5/5 as of 2026-09-21) and never once near the minute it asked
for: a 12:17 UTC cron ran at 17:04, 17:04, 16:29, 15:55 and 18:12, between
3h38m and 5h55m late. `created_at` equals `run_started_at` on all five, so
this is the scheduler firing late rather than a run queueing behind a busy
runner. Do not confuse the two shapes: a `*/15` cron loses most of its
firings and keeps its punctuality, a daily cron keeps all of them and loses
its hour.

What it cost: on 2026-09-21 the Monday Drop reached Telegram at 12:15 local
against a comment promising 06:30, which reads as a broken pipeline rather
than a late one — nothing had failed, and no alert fires for a run that
simply has not started yet. `notify-failure` speaks for broken runs; it
cannot speak for absent ones, because a run that has not been created has no
runner to speak from. Nothing did, until `watch.yml` — a *different* run,
once a day, looking backwards at what the pipeline left behind. See
**Watching the pipeline**.

Since you cannot ask GitHub for less delay, only for an earlier hour,
`daily.yml` asks four times — `17 6,8,10,12 * * 1,3,5` — and its `gate` job
makes every firing after the first a no-op by asking whether `posts/` already
holds a post dated today. The worst case is the old behaviour; the best case
is a message waiting before the day starts. Any workflow that must land near
a particular hour needs the same shape. Do not tighten the interval instead:
that is the `*/15` mistake, and it buys shedding on top of lateness.

**A firing a whole day late is asked about by the day it was for
(2026-12-04).** By December the lateness had grown to a day: weekly.yml's
Tuesday firing landed Wednesday 02:44 UTC and Thursday's landed Friday 06:42,
and both gates asked "what is written today?", got nothing and stopped, so
the week's Breakdown was never written. daily.yml's Wednesday firing landed
Thursday and drafted a plain Drop where the run post was owed. The runner's
clock cannot tell a late firing from an on-time one, but
`github.event.schedule` names the cron line that fired, so each workflow now
has one line per weekday and `src/firing.py` turns the line into the day it
was for. weekly.yml asks `due` about that day's week and `finish` dates the
file by it, so Sunday's post written on Monday still fills Sunday's week.
daily.yml decides Drop, run or Signal by it, and checks for a sibling's Drop
under both that date and the runner's, because draft.py dates its file by
the runner's clock. A cron line with several weekdays is refused, not
guessed at.

**An outside timer asks on time; GitHub's cron is the backup (2026-12-08).**
By December the firings that were honoured landed 9–13 hours after their
00:17 request, some a day late, and on 2026-12-08 none had landed by noon —
the owner asked why nothing had reached Telegram. Asking earlier cannot fix
that: the first request is already at midnight. A `workflow_dispatch` runs
within seconds, so a free cron-job.org timer calls GitHub's dispatch API at
06:00 America/Costa_Rica (12:00 UTC, the same date on the runner):

| timer | days | body |
|---|---|---|
| `series.yml` | every day | `{"ref":"master"}` |
| `daily.yml` | Mon, Wed, Fri, Sat | `{"ref":"master"}` |
| `weekly.yml` | Tue, Thu, Sun | `{"ref":"master","inputs":{"kind":"auto"}}` |

Every gate already makes a second firing a no-op, so the timer and the cron
cannot both post. The timer leans on three things a change could break:

- **daily.yml's timer must keep to the Drop days.** A dispatch is for
  today and its gate only asks whether today already has a Drop, so a
  Tuesday dispatch would draft one on the glossary's day.
- **weekly.yml's `kind: auto`** asks `weekly.scheduled()` as a cron firing
  does, and like a cron firing may fall back to the incident on a Sunday
  (the gate's `picked` output). A kind named by a person still may not.
- **The token** is a fine-grained PAT on this repository only, with
  Actions: read and write and nothing else, held by cron-job.org. It can
  start workflows, not change code. It expires; when it does, the timer's
  runs fail with 401 in cron-job.org's history, and the cron alone carries
  the pipeline again, late.

If cron-job.org goes away, nothing breaks: the posts arrive late, as before.
