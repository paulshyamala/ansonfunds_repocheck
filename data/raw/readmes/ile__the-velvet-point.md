# The Velvet Point

A multiplayer backgammon club on a rainy night, built on Spawn (engine 6.0.0). Members play the house (named hosts at
tables graded by difficulty) or each other, for chips earned through play, in single games or matches of 1, 3, 5 or 7
points. The house players and the move review run on a JavaScript port of GNU Backgammon's evaluator.

Address: `@ilkkah/the-velvet-point`. Licence: GPL v3 or later (see `COPYING.md`).

Last brought up to date: 2026-11-27 (world v239). Status: the GNU evaluator, bear-off tables, match equity table and
gnubg-style mistake marks are in the build room (dev) only; they are not published.

(This file lives in `docs/` because Spawn reserves a root `README.md` for a git clone's own guide.)

---

## 1. What a player does

- **Arrive.** Computers stand in the 3D club (`places/main`). Phones are routed to a bare copy of the club
  (`places/phone`) and play on a flat landscape HUD.
- **Play the house.** `PLAY THE HOUSE` or a host's face picks a free house table. Each table is named for its host's
  difficulty (Beginners' → World Class). Stakes are chips; 0 is practice.
- **Find a player.** `FIND A PLAYER` lists members waiting at member tables; one tap on a list item joins the match
  directly. A waiting member picks match length and stake first.
- **The game.** Standard rules, doubling cube (click the cube to double or take; the offered cube sits tilted on the
  taker's side at its new value), Crawford rule in matches, gammons and backgammons. Forfeit loses the current game,
  not the match.
- **After each move.** The move review lists the best plays for the roll with yours highlighted, and marks the move
  the way gnubg does (section 5.4).
- **Record.** Every finished game moves the member's rating (Elo-style, from 1500) and their rolling PR.
- **Chat.** Seated members at the same table share a table chat (Spawn's moderated chat, table scope).
- **Economy.** Chips are earned through play and a daily bonus; Spoins buy looks or a voluntary tip, never chips.

---

## 2. Software architecture

### 2.1 Places

| Place | What it is |
| --- | --- |
| `places/main` | The authored 3D club: host and member tables, keyed back-room door, the Long Room (tables added as members arrive, movable far end), armchairs, 59 procedural bookcases. `sim.js` is its referee. |
| `places/phone` | A minimal 3D room for phones: the same table, chair and host ids as stand-ins (`ph_table_*`, `ph_chair_*`, `ph_host_*`), nothing heavy drawn. Still `mode: 3d` (see section 7). |

### 2.2 Entry and players

- `world.config.yaml`: default place `phone`, arrival policy, player template, chat scopes, HUD (`scripts/ui.js`),
  chips and cosmetics services.
- `scripts/arrival.js`: keeps an active house or member game across arrival; `scripts/bg.js` then moves computers to
  `main` and keeps coarse-pointer devices in `phone`.
- `templates/player.js`: the player's behavior stack: walking and sitting (`scripts/humanoid-locomotion.js`,
  `scripts/player.js`), the house game (`scripts/bg.js`), the member game (`scripts/bg-pvp.js`).
- `templates/camera.js` + `scripts/camera.js`: first-person camera, phone view, member-table waiting view.

### 2.3 Game logic

| File | Owns |
| --- | --- |
| `scripts/bg.js` | The house game. All of it lives in the player's own `state.bg` (local, per player): board, dice, cube, match score and length, Crawford flags, settlement. Host move and cube decisions, host chat (in-character replies), daily chips, help, music toggle, review state. Calls `gnWarm` to build the bear-off tables. |
| `scripts/bg-pvp.js` | The member game. Shared match and waiting offer live in `world.state.pvp[tableId].m` / `.wait` (via `bgtable.js`), so phones and computers meet at the same tables. Each participant settles their own chips and rating. |
| `scripts/lib/backgammon.js` | Pure rules: board transforms between the stored frame and each player's frame, legal plays (all dice used where possible), `bestPlay` (the house move picker), `outlook` (equity averaged over all 36 rolls, used by the cube). |
| `scripts/lib/bgtable.js` | Table registry: fixed tables from `scripts/lib/data/club.yml`, dynamic Long Room tables from `main`'s `place.state.hall`; seat helpers, phone stand-in mapping, access to `world.state.pvp`. |
| `scripts/lib/hallspec.js` | Specs for dynamic Long Room tables, chairs and hosts. |
| `places/main/sim.js` | Long Room population and cleanup, the back-room door, the far end. |
| `scripts/lib/rating.js` | Rating, titles, table tiers, PR, move review (section 5). |
| `scripts/lib/met.js` | Kazaross-XG2 match equity table and match-score helpers. |
| `scripts/lib/chips.js` | Top Chips board (`world.state.board`); member chip totals in the SQL `chips` table. |
| `scripts/chat.js` | Table chat scope: posts and history only for players seated at the same table. |

### 2.4 Evaluators

| File | Role |
| --- | --- |
| `scripts/lib/bgnet.js` | The one interface everything calls: `netOut(P)` → `[win, winGammon, winBackgammon, loseGammon, loseBackgammon]` for the side that just moved. Uses gnubg once its weights have loaded; before that, the legacy house net; before that, a pip-count guess. |
| `scripts/lib/gnubg.js` | The GNU Backgammon port: input encoding, the three nets, race-backgammon adjustment, sanity rules, and the bear-off tables built at runtime. |
| `scripts/lib/data/gnubg-weights.js` | gnubg's contact, race and crashed net weights (base64 float32), loaded after the player stands. |
| `scripts/lib/data/gnubg-racebg.js` | gnubg's race-backgammon table (`bearoffgammon.c`), loaded after the player stands. |
| `scripts/lib/data/bgnet-weights.js` + `scripts/lib/bgfeat.js` | Legacy house net (TD self-play, 800k games), the fallback while gnubg loads. |
| `scripts/lib/wildbg.js` + weights | wildbg port, kept on file for benchmarking, not loaded in play. |

### 2.5 UI

- `scripts/ui.js`: the HUD (chips, rating, daily bonus, shop, Top Chips, lobby buttons), on desktop and phone.
- `scripts/ui-bg.js`: the SVG board, house and member panels, cube, match score, move review, table chat panel,
  music and review toggles. Phones get a flat landscape board.

### 2.6 Data files

- `scripts/lib/data/backgammon.yml`: every host's rating, skill, lookahead, cube thresholds and lines.
- `scripts/lib/data/club.yml`: fixed tables, stakes, labels, positions.
- `scripts/lib/data/books.js`: bookshelf registry.

### 2.7 State scopes (keep them separate)

- House match: the player's own `state.bg`. Nobody else reads it.
- Member match and waiting offer: `world.state.pvp[tableId]`, shared by every place in the room.
- Rating and PR: the player's own state (`rating`, `rated`, `prErr`, `prDec`, `lastRated`).
- Chips: the player's state, mirrored to SQL for Top Chips.
- Bear-off tables: module memory on each player's machine, rebuilt per session (not saved).

---

## 3. GNU Backgammon in this game

Ported from GNU Backgammon 1.08 (`eval.c`, `lib/inputs.c`, `lib/neuralnet.c`, `lib/sigmoid.h`, `bearoffgammon.c`),
GPL v3 or later, credited in the file headers and `COPYING.md`. Approved by @ilkkah on 2026-11-26 ("Ok, let's go GPL
and gnubg's net").

### 3.1 What is ported

- **Position classes:** gnubg's `ClassifyPosition`: over, bear-off, race, crashed, contact.
- **Inputs:** gnubg's base inputs plus the full contact/crashed feature set (escapes, shots, pip loss, timing,
  backbone, back games, mobility, …) and the race inputs.
- **Nets:** contact, crashed and race nets with gnubg's own weights, its table sigmoid and output scaling.
- **Sanity rules:** gnubg's `SanityCheck` on the five outputs.
- **Race backgammon:** gnubg's `EvalRaceBG` with its race-backgammon table.
- **Bear-off:** one-sided and two-sided bear-off probabilities equivalent to gnubg's databases, built at runtime
  (section 3.2).

### 3.2 Bear-off tables (built in the browser)

gnubg ships its bear-off databases as files. This game works out the same tables itself on each player's machine,
in slices, after they arrive (`gnWarm(15)` per frame from `scripts/bg.js`):

1. **One-sided** (gnubg's `gnubg_os0.bd`): every home board of up to 15 checkers (54,264 boards), the distribution of
   turns to bear off, each roll played for the fewest expected turns; plus the 15-checker "first checker off"
   distributions for gammons. 69,768 boards in all.
2. **Two-sided** (gnubg's `gnubg_ts0.bd`): every pair of home boards with 6 or fewer checkers each (853,776 pairs),
   the exact chance the side on roll wins, each roll played for the best winning chance. Since 2026-11-27 this table
   ships prebuilt (`scripts/lib/data/gnubg-ts0-a.js` + `-b.js`, uint16 / 65535 like gnubg's file, split in two for
   Spawn's 2 MiB script cap) and loads after arrival; the in-browser build stays as the fallback if it fails to load.

Both orders of a non-double roll are tried (6-1 played 6 first or 1 first can leave different boards).

Until both tables are complete, bear-off positions are read by gnubg's race net instead. Offline timing: about 3.2
seconds of work, worst single call about 10 ms; in game this is spread over roughly 100 seconds after arrival
(estimate, not a measured browser time).

### 3.3 The legacy fallback

While `gnubg-weights.js` is loading (a moment after arrival), `bgnet.js` uses the small house net, and before that a
pip-count guess. A host move made in that window is weaker than gnubg.

---

## 4. The house players

Each host in `backgammon.yml` has:

- **rating** (fixed): the yardstick members' ratings move against; it also names their table (section 5.1).
- **skill** (0–1): noise on move choice. Each candidate play's equity gets a uniform random offset of up to
  ±0.6 × (1 − skill). Skill 1 = always the evaluator's best.
- **look**: how many of the top plays are re-checked one roll deeper (each candidate scored by the opponent's best
  reply averaged over all 21 rolls). 0 = the evaluator's static read only.
- **cube thresholds**: `offerEq`, `takeEq`, `tooGood` for money play.

| Host | Rating | Skill | Look |
| --- | --- | --- | --- |
| Hal | 1350 | 0.86 | 0 |
| Sol | 1400 | 0.90 | 0 |
| Teo | 1450 | 0.92 | 0 |
| Ruth | 1500 | 0.95 | 1 |
| Connie | 1550 | 0.96 | 2 |
| Lena | 1600 | 0.97 | 2 |
| Yuki | 1650 | 0.98 | 2 |
| Esther | 1700 | 1 | 3 |
| Bea | 1700 | 0.99 | 3 |
| Dmitri | 1750 | 1 | 3 |
| Omar | 1800 | 1 | 4 |
| Marcel | 1850 | 1 | 6 |

**Match play:** move choice weighs gammons by their match value (Kazaross-XG2 MET, `met.js`); cube decisions compare
match winning chances for take, drop and double, with two tuned adjustments (`CUBE_VIG` for cube ownership,
`CUBE_DEAD` for a cube that covers the doubler's whole need). Tuned on 2,950 cube spots against gnubg: average error
0.049 → 0.019 per spot.

**Money play:** a host doubles when its cubeless equity is at least `offerEq` and below `tooGood`, and takes when it
is at least `takeEq`. A host never doubles a player who can't cover the take.

---

## 5. Ratings, PR and the move review

### 5.1 Rating (Elo, FIBS-style)

- Start: **1500**.
- Expected score: `1 / (1 + 10^((opp − me) / 2000))` (FIBS's curve).
- Change: `K × (result − expected)`, `K = 16 × max(1, 3 − games/15) × sqrt(min(7, value))`: tripled for a new member,
  easing to 16 by game 30; a match counts its length as value, a single game its cube × gammon value.
- Titles: Newcomer < 1500, Member 1500, Club player 1600, Strong club player 1700, Expert 1800, World class 1900.
- House tables: Beginners' < 1400, Novice 1400, Club 1500, Strong Club 1600, Experts' 1700, World Class 1800.

### 5.2 PR (Performance Rating)

- Per decision: the equity lost against the best play for that roll, from the evaluator's cubeless read.
- A decision is a turn with at least two distinct resulting boards (forced moves don't count).
- **PR = 500 × total equity lost ÷ decisions** (XG's scale).
- Shown after each game; the member's running PR weighs each older game 0.85 of the next.
- Bands: ≤3 World class, ≤6 Expert, ≤10 Strong club, ≤15 Intermediate, above that Beginner.
- Only the member's own moves are graded, never a host's.

### 5.3 Move review

After each move: every distinct play for that roll, ranked by cubeless equity (one static read per play), the top 8
listed, the member's own play highlighted (and appended if it ranked lower).

### 5.4 Mistake marks (gnubg's names and default thresholds)

From gnubg's `play.c` (`aszSkillType`) and `gnubg.c` (`arSkillLevel`):

| Equity lost | Mark |
| --- | --- |
| only one play possible | FORCED |
| ≤ 0.0005 | BEST PLAY |
| ≤ 0.04 | CLOSE TO BEST (gnubg marks nothing) |
| > 0.04 | DOUBTFUL ?! |
| > 0.08 | BAD ? |
| > 0.16 | VERY BAD ?? |

---

## 6. Differences from GNU Backgammon

What matches gnubg, and where this game still differs.

### 6.1 Matches gnubg (on the tested samples)

- **Contact, crashed and race positions:** the ported nets matched Python gnubg on an 11,838-position sample.
- **Bear-offs:** after the both-orders fix and the two-sided table, 4,000 new positions compared to Python gnubg:
  mean difference 0.000008–0.000028, worst 0.00046, none above 0.001. These are samples, not proof for every position.

### 6.2 Differences that remain

1. **Bear-off tables are computed, not loaded.** For the first ~100 seconds after arrival, bear-offs use the race net
   (gnubg always has its database). Stored values are float32; gnubg stores rounded 16-bit values, the likely source
   of the tiny remaining differences.
2. **Two-sided bear-off covers 6 checkers per side**, like gnubg's default `gnubg_ts0.bd`. Larger two-sided databases
   (which gnubg can optionally use) are not built.
3. **Race-backgammon after async load:** the race-backgammon table now loads after arrival. The race-backgammon
   comparison was last run with a static import (worst 0.0001) and not re-run since.
4. **Lookahead.** gnubg plays and analyses at chosen plies with move filters (e.g. 2-ply world class). Our hosts use the
   static read (look 0) or one roll deeper on their top N plays. Marcel's look 6 is roughly gnubg's 1-ply with a
   6-candidate filter, not gnubg's 2-ply.
5. **Noise.** Weaker hosts get uniform equity noise per play; gnubg's noisy play uses its own noise model.
6. **Cubeless vs cubeful.** gnubg evaluates cubeful equity (and match winning chances in matches). Here:
   - money cube decisions use cubeless equity with fixed thresholds;
   - match cube decisions use Kazaross-XG2 MWC with tuned adjustments, not gnubg's cubeful evaluation;
   - the move review, PR and mistake marks use cubeless money equity, even inside a match.
   So a borderline move can land one mark off gnubg's, and match-score effects aren't graded.
7. **Analysis depth.** gnubg's analysis evaluates deeper than one static read per play; our review is a static
   (0-ply) ranking. Deep tactical errors may be under- or over-rated.
8. **Cube errors aren't graded.** PR and the marks cover checker plays only; gnubg's PR also counts cube decisions.
9. **Error rate (ER).** gnubg reports error per move; we show PR only (ER = PR / 500 per decision).
10. **Match equity table.** Kazaross-XG2 for pre-Crawford scores; post-Crawford handling hasn't been audited against
    gnubg.
11. **Rating formula.** The expected-score curve is FIBS's, but FIBS scales the rating difference by √(match length)
    and its K differently; ours scales K by √(value) instead.
12. **Pruning nets and rollouts** aren't ported.

### 6.3 Benchmarks

- 500 games, Marcel vs gnubg, both reading one roll ahead (run before the bear-off fix): Marcel won 257 games,
  +25 points, about 0.0013 equity lost per move by gnubg's read. Near even; the two settings weren't independently
  logged.
- Paired wildbg vs gnubg run stopped at 368 of 600 games.

---

## 7. Open work

- Phones still run a minimal 3D place; a true no-3D phone mode is requested and not built.
- Seating guarantee for 100 waiting members: not demonstrated.
- Rating changes over a complete match and the match-length weighting: not verified in play.
- PR/review: cubeful and match-aware grading, cube-error grading (section 6.2).
- Browser and phone timing of the bear-off warm-up: not measured in game.
- Arrival size of `main` is 479 KB against a 450 KB budget.
- Publishing the evaluator work: waiting on @ilkkah.

---

## 8. Credits

- GNU Backgammon: Gary Wong, Joern Thyssen, Oystein Johansen, Joseph Heled and the GNU Backgammon authors. GPL v3+.
- wildbg: Carsten Wenderdel, MIT / Apache-2.0.
- Kazaross-XG2 match equity table: Neil Kazaross.
- Hosts and tables adapted from @ilkkah's Mayhem Protocol.
