# Most Misleading Launch: petabyt/clanker-rkqemu

clanker-rkqemu adds RK3588 chip support to the QEMU emulator. Its README says it was "Mostly done by GLM5.3", an LLM, and that the hardest parts of the chip "are basically no-ops." It drew more attention than 98% of the week's GitHub launches, yet it was one person's experiment that nobody else picked up.

## Attention and Follow-Through
It got 60 points (5th of 349 GitHub launches, 24th of 1,028 Show HN posts), 36 comments and 37 stars in two days. Then stars fell from 28 on launch day to zero by day 4. No outside contributors, 1 outside issue, no working forks; only the author committed, on 2 days. My after-window data covers only 3 days, so new outside contributors would change my mind.

## Reason for Attention
People upvoted the story, not the tool. None of the 33 non-author comments says they ran it; six doubt it ("not even reverse engineered", forks like this won't be maintained), and most others debate AI-written emulators. Asked about maintenance, the author said he would keep working on it "just as a personal tool." The points measured interest in what LLMs can build, not demand for this emulator.

## Other Candidates
Clanker has the third-largest gap between attention and follow-through among the 12 Inflated launches, with High confidence and all of its attention from HN. The two above it have measurement caveats:
- **hatchet-dev/brickie:** its biggest star day (75) came the day before the HN post, so much of its attention came from outside HN, and as a company product it may be developed in another repo.
- **ruairidhflint/news-blocklist:** it scores as inactive because bot commits don't count, but its bot is the weekly list refresh the README promises.

## The Method (Indicators)
Every repo is measured over the same 10 days after its post, using two kinds of indicators, trusted in proportion to how costly they are to fake:
- **Attention (cheap):** HN points, comments, and stars in the first 48 hours.
- **Follow-through (costly):** commit days, releases, outside contributors, merged outside pull requests, outside issues, forks someone worked in, and star retention. Owners, pre-launch committers, bots and AI coding agents never count as outside.

Each indicator is ranked against the rest of the week (1 = highest) and averaged into the two scores, which sort repos into **Genuine** (high attention, strong follow-through: 23), **Inflated** (high attention, weak follow-through: 12), **Underrated** (little attention, strong follow-through: 116) and **No signal** (198). High attention also needs 10+ points or 20+ launch stars. Confidence is High when four checks pass (complete data, indicator groups agree, label stable across five weightings, enough data), Medium with one failure and Low with more. Code produces every number and label; the LLM only writes descriptions and labels comments, which are never scored.

## Does It Work?
Of the five most-upvoted launches, three were Genuine and two Inflated, and HN points correlate with follow-through at −0.06. On held-back data from after day 10, HN points predicted whether a repo stayed active no better than a coin flip (AUC 0.50), while follow-through scored 0.81. The after-window is only 2–9 days, so this is early evidence, not proof.
