# Tech-first selection

Moved verbatim from `CLAUDE.md` on 2026-09-28. `CLAUDE.md` keeps the
rule in a line; this keeps the reasoning and the measurements behind it.
Section names below ("see **X**") refer to `CLAUDE.md`'s headings.

**The account is tech-first, and the score is not where that lives.**
AI, software, automation, ML and robotics come first; science fills in.
Taking the single top score never got there — measured on 2026-09-27 over
8,095 rows, the `ai` feeds averaged 4.88 against biology's 6.74 and 1 of 195
reached the 8.75 where the queue's top starts, so September shipped almost no
AI with 777 tech candidates queued. So `score.py` names each item's `beat`
in the same call (a column appended to the sheet — `topic` is the *feed's*,
and Phys.org carries AI while Tech Xplore carries batteries), and
`draft.pick_row()` takes the best row whose beat is in `PRIORITY_BEATS`
before any other. A row scored before `beat` existed falls back to its feed's
topic rather than being re-scored, which would spend days of quota. A Signal
inherits the rule, since it walks `pick_row` five times; `--row`, `--url` and
`--evergreen` are overrides and ignore it. Do not move the preference into
the score: a topic bonus would make the number stop meaning "worth posting".

**Technology only, from 2026-10-16.** The owner dropped science
("ciencia ya no"). On 2026-10-17 the beats were settled with them: ai,
software, automation, robotics, computing (and, from 2026-11-16, `security`,
split out of computing so the pick can see a streak: see
`voice-and-selection.md`) and a new `engineering` (energy,
batteries, materials and manufacturing for technology) come first; new
`quantum` (quantum computing) and `space` (rockets, satellites, the hardware)
are `SECONDARY_BEATS`, taken when no priority row is left; `science` —
biology, medicine, physics, astronomy, climate — is never queued.
`score.queue_status()` writes it `rejected` with its score intact, so the
number still means "worth posting" and a later change of mind is a status
change, not a rescore. The pure-science feeds were removed (listed in
`feeds/tier1_primary.yaml`); mixed tech outlets stayed, filtered by beat.
The queue's existing rows were re-named with `score.py --beats --again`
and every queued `science` row marked `rejected`, never deleted (see
`sheet-growth.md`).

**Known technology first, from 2026-12-04.** In one week the pick drafted a
Ford recall (`engineering`), a construction loader that learned stunts
(`robotics`), a graphite process (`engineering`), a Tech Xplore storage
prototype, an arXiv slide generator and a one-person YouTube extension from
GitHub. The owner rejected the first three and named all four kinds as the
problem: off-topic, security everywhere, dry papers and press releases,
obscure repositories. What they want instead: launches from products people
know, open models that matter, security only when millions are exposed, and
the stories tech is talking about. So `automation`, `robotics` and
`engineering` moved to `SECONDARY_BEATS`, and feeds can be marked
`secondary: true` — read and scored as before, but taken only when no other
feed has a priority row left. Marked: Tech Xplore, Science Daily - Top Tech,
MIT News, Nature Materials, Show HN 100+ and all of tier 2. It is a pick
preference, not a filter, so a dry week still drafts; removing the key
undoes it. A run day narrows to rows that link code inside this preference,
so with arXiv and Show HN second it falls back to a plain Drop more often.
The scoring half is in `voice-and-selection.md`.
