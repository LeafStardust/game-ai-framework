# ROADMAP - SINGLE SOURCE OF TRUTH

Authoritative development state for Balatro Red Deck / White Stake competence
in `LeafStardust/game-ai-framework`, branch
`feat/v1.0-red-white-competence`. The scoped mechanics pass ends at
`8f2748bf`. Its history and the original checkpoint references are retained.

GitHub Actions [run 53324314174](https://github.com/LeafStardust/game-ai-framework/actions/runs/53324314174)
verified implementation `5995630b` with 6,735 passed and 1,618 deselected.

## Objective

Build the Red Deck / White Stake agent around human-authored strategy books.
A book defines a playable plan. Bonds describe its mechanics and evidence.
Track many plans at once using public information, including missing pieces,
valid alternatives, optional upgrades, compatible decks and shared components.
Do not force a commitment or count a Joker twice because two plans want it.

Use deterministic headless runs to compare the highest Ante actually cleared,
Boss defeats and strategy changes. Report discovery cases separately from
fresh seeds. Training stays paused. Future RL may refine decisions about
when to pursue, switch or abandon a build after the symbolic policy is measured.

## Exact active task

**Current task.** Test whether the gain from draw recovery v5 holds
on a second independent set of eight natural Red/White deals, 1752-1759.
Use `--compare-draw-recovery` with v4 as the reference, one seed per
report so long searches cannot lose finished pairs. Record mean Antes
cleared, individual gains and losses, matched blinds and first changed
actions. Review regressions before changing policy. Keep the straight,
pair-flush and cycle-width trials separate. Keep symbolic v7 and all
historical checkpoints unchanged. No training or live run is required.

**Pair and flush draw.** [Results and command](docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md#keeping-a-pair-and-a-flush-draw).
On 1744 the earlier discard comparison kept both Kings and four Spades,
moving from zero to five Antes. On fresh seeds 1748-1751 both cleared
2, 4, 0, 1 Antes. Only 1751 changed a selection. Full reports for
1744 and the straight discovery case 1723 reproduced exactly on
`5995630b`. All evaluations through 1751 are complete. No promotion.

**Straight reserve.** [Evidence and command](docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md#open-ended-straight-reserve).
With two discards left, 1723 lost its 5-6-7-8 draw because the shortlist
omitted it. Adding the legal option changed the result from zero to four
Antes. On 1725 the existing discard kept J-10-9-8 and a second Eight.
The trial did not change the choice. Both scored zero Antes. Fresh deals
1744-1747 tied at 1.25 Antes on average with identical selections.

**Draw recovery v5.** [Results by seed](docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md#discards-and-replacement-draws).
On 1732-1739 the mean rose from 2.375 to 2.625 Antes. Total blinds
cleared rose from 71 to 76. The first changed action on both gains
was a discard. The six ties include 1737 and 1738. Eight deals give
a positive signal but insufficient evidence for promotion. The two
discovery gains and two fresh gains reproduced. The pre-optimization
and optimized 1737 runs matched on both episode records, play histories,
switch counts and paired comparisons. All eight pairs are complete.

**Cycle width v6.** [Run 53307121661](https://github.com/LeafStardust/game-ai-framework/actions/runs/53307121661)
verified `9a57ba87` with 6,724 passed and 1,618 deselected. Both policies
cleared 1, 2, 4, 4 Antes on 1740-1743. No broader gain. The first changed
play or discard is now available separately from the first different play.

**Reference evaluation cost.** [Run 53308620473](https://github.com/LeafStardust/game-ai-framework/actions/runs/53308620473)
verified `10e3abd5` with 6,729 passed and 1,618 deselected. The base
planner now shares D1's isolated terminal score evaluation. Six actions
on the first Sun target of 1737 gave identical values with both methods
(0.333 s for deep copies versus 0.026 s for the isolated state in one
local comparison with fresh planners). This measures the preview only.
The full decision still took about 693 seconds with Misprint. No change
to the distribution, hand ranking, proof thresholds or search budget.

**Early losses on natural final singles v4.** Both remaining plays matched
the highest immediate score among legal one-to-five-card combinations in
hand order. All projections were complete. No discards remained on either
play. This does not establish that the chosen cards maximized redraw odds.

| Seed | Round | Needed with two hands | First score | Final score | Shortfall | Combinations per hand |
| --- | --- | --- | --- | --- | --- | --- |
| 1723 | 3 | 366 | 34 | 32 | 300 | 218 |
| 1724 | 2 | 246 | 36 | 60 | 150 | 218 |
| 1725 | 3 | 331 | 60 | 44 | 227 | 119 |
| 1729 | 2 | 330 | 56 | 84 | 190 | 218 |

**Last-hand forecast.** On 1727, with 278 points left, v3 played Tens
for 248. A single Diamond could clear. On the same 32 simulated orders
for each shortlisted play, checking legal visible alternatives raised
modeled clear frequencies to 100% for all three. The planner was dropping
winning options. [Final singles v4](docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md#last-hand-forecast-checks)
includes visible legal single cards at the last hand with no discards,
both in forecasts and at decision time. It kept the Ace and cleared three
Antes on 1727. On 1728-1731 both v3 and v4 cleared 4, 0, 1, 3 (mean 2.00)
and identical blind counts. Only play 22 on 1731 was the first difference
in its pair. No promotion.

**Independent sampling validation.** The [comparison](docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md#confirming-close-plays-on-the-same-draws)
on 1720-1727 completed three paired checks, on 1720, 1726 and 1727.
All eight trial replays reproduced the saved plays and outcomes. Only
1727 changed (play 16). Reference depth averaged 1.875 versus 1.750
for the trial. No extra matched clears and one lost. Do not promote.
On the Ante 3 Big Blind the reference kept the Ace, with three plans
tied at 87.5% under mixed budgets. The trial played the Ace with three
Twos and finished at 2,970 of 3,000. Even at 512 shared samples the
planner favored spending the Ace (81.25% vs 62.5% for three Twos).
Those are model estimates, not measured win rates.

**Paired confirmation.** Natural paired v3 uses fresh simulated orders
for all shortlisted plays on sampled confirmation with two hands and no
discards. The initial choice must still win and meet the 75% floor.
The Hook now carries the exact forced discard slots into each branch.
The corrected redraw path on 1720 previously rejected the shortened hand.
It now clears four Antes in both arms.

On the 1719 diagnostic hand, across 32 sampling seeds (8-39) the
four-card play was chosen 23 times under redraw v2 and 27 under paired
v3. The ordinary seed replay now keeps the Queen and clears the blind.
On natural deals 1720-1723 both arms cleared 4, 3, 3, 0 (mean 2.50).
All plays matched. A single diagnostic recovery does not prove improvement.

**Natural starts.** [Run the comparison](docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md#compare-replacement-draws-from-an-ordinary-start).
For 1716-1719 symbolic v7 cleared 3, 4, 2, 3 Antes (3.00) versus
3, 4, 2, 0 (2.25) with only corrected slots. First differing plays were
8, 3, 1, 3. One matched blind gained and two lost. No promotion.
On 1719 with 140 of 300 points, the reference predicted a guaranteed
clear from two pair by retaining played cards. The trial also played a
Queen with the Aces and Threes and lost the blind. At 512 public samples
the estimates were 74.8% with the Queen and 73.2% without. The outcome
does not establish a general advantage for either choice.

**Replacement draws.** On 1710 play 15 the scoring copy lost object
identity. The v1 planner retained all eight cards and requested zero
replacements despite twenty cards remaining. Redraw v2 resolves selections
before copying and keeps the corresponding projected slots out of hand.
The Queen, three Twos and both together drew 1, 3 and 4 respectively in
the projection. Adaptive v3 also applies the strategy preference during
lookahead. Both estimated a best sampled 50% clear chance, below the 75%
floor. Both still chose the Queen. No changes to future draw visibility.

The [controlled commands](docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md#replacement-draws-and-adaptive-switching)
on 1712-1715 gave v1 and v2 three Antes each on all deals. V2 lost one
matched blind on 1715. V3 cleared 4, 3, 3, 3 (mean 3.25), gaining two
matched blinds over v2 with none lost. All repeated v2 traces matched.
These are four pre-owned deals, insufficient for promotion. The older
live hand-action planner suite had four beam-size and discard-structure
failures on both 3bf0164e and this implementation outside the CI selector.

**Scope of v1.** The controlled preference reaches immediate candidate
selection. In `live/hand_action_policy.py`, `_adaptive_planner` constructs
a separate planner without it. On 1710 the horizon-two attempt found no
clear. The immediate recovery list admitted the Queen for 280 over three
Twos for 120. The final estimates therefore do not compare future draws.
This is a limit of the experiment. Preserve the results under their
original labels and keep training paused.

**Independent validation.** On 1708-1711 both four-Joker policies cleared
1, 3, 3, 2 Antes (mean 2.25). First differing plays were 9, 1, 15 and 13.
The pivot gained zero matched clears and lost one. On 1710 it lost the
Ante 4 Big Blind with 1,160 points needed over the last two hands. The
Queen scored 280 and drew a Jack worth another 280. The reference played
three Twos for 120, drew a Jack, King and Ace, then scored 2,866 playing
the Ace. This draw does not establish which play had better odds.

The catalogue records three shop-eligible pairs. All fit four of five
slots and passed ownership and target checks. Natural shop frequency
and ranking remain unverified. Do not promote the pivot on these results.

**Controlled comparison.** See the [commands and interpretation](docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md#compare-play-with-the-same-starting-jokers).
Seeds 1704-1707 with Baron + Mime alone cleared 3, 1, 2, 3 Antes in both
arms. All selected plays matched. Repeating 1704-1706 reproduced all 102
plays across both arms and all blind outcomes.

With Photograph + Hanging Chad also owned, the held-King reference cleared
4, 3, 2, 2 versus 4, 3, 4, 3 using the pivot (2.75 vs 3.50). Two extra
matched clears and none lost. First differing plays were absent, 9, 13
and 16 respectively. Seed 1707 reproduced exactly. Hanging Chad is absent
from the default shop pool, so this is a controlled result only.
Reserve 1704-1715 for controlled tests.

**Verified checkpoint.** The [catalogue](docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md)
records all 46 Bonds. Registration, realization coverage and seed 0 reset
agree (35 R0, 11 locked). This checks structure, not every weight. The
tracker follows five authored builds together at blind selection and in
shops. It records alternatives, support, missing pieces, usable targets,
order, conflicts, sales and first offers. The opt-in completion comparison
prefers only approved additions costing no more than the ordinary buy.

- Seeds 1688-1695 cleared 4, 3, 3, 3, 3, 2, 2, 0 Antes in both arms
  (mean 2.50). No changed buy or assembled plan. Controlled fixtures
  verify changed purchases for Photograph and Baron.
- Only 1693 offered every role of one build. Buying Mime before or after
  Zany Joker in separate replays produced Baron + Mime. Both still cleared
  two Antes. Keep this discovery case separate from fresh comparisons.
- On the same post-Zany purchase replay, the held-King experiment cleared
  Ante 3 against The Water. The original six candidates all spent both
  Kings. Keeping Tens and Sixes in the shortlist let the scorer choose
  3,645 points instead of 800 with 1,489 left. See the catalogue for
  controlled checks and the opt-in command.
- Fresh seeds 1696-1703 cleared 3, 3, 2, 0, 2, 4, 5, 0 in both arms
  (mean 2.375). No assembled Baron + Mime. No promotion, ranking or training. Preserve historical checkpoints.

The 13-section mechanics pass is complete within the admitted scope.
The Hook investigation is parked. Of eight first Hook Bosses in 1624-1687,
seven fell. Seed 1644 lost with 504 points. The evidence does not support
a fixed discard limit. Money Tree and other decks and stakes stay on hold.

See the [documentation index](docs/balatro/README.md) and [held work](#held-work).

## Required development workflow

For every continuation:

1. Fetch `origin/feat/v1.0-red-white-competence` and read this file from that
   remote branch before acting.
2. Treat the latest remote HEAD as authoritative; synchronize the local branch
   without discarding unrelated local changes.
3. Work only the exact active task above and inspect its canonical owners and
   tests first.
4. Fix the earliest incorrect owner. Do not add rescue layers, duplicated
   mechanics, or learner-only approximations.
5. Keep unsupported or ambiguous mechanics absent from the action mask and
   fail closed.
6. Add focused deterministic regressions for each exact behavior.
   Before a mechanics audit, record applicable checks, existing coverage, and
   each remaining test's starting state, action, and expected result in the
   relevant entry of the [mechanics checklists](docs/balatro/mechanics-coverage/HEADLESS_MECHANICS_CHECKLIST.md#detailed-checklists).
7. Push coherent commits directly to this branch.
8. Use GitHub Actions as the test gate and report the exact passed/deselected
   counts from the actual job log.
   Check the run 12 minutes after each push, then once per minute if pending.
   Continue developing and reviewing the next eligible part of the active task
   while CI runs. Repair failures as they surface. Stop when an issue blocks
   further independent work or when there is insufficient context to proceed.
9. Update and verify this roadmap after every meaningful green checkpoint.
   For Joker acquisition work, update the [headless Joker checklist](docs/balatro/mechanics-coverage/HEADLESS_JOKER_CHECKLIST.md)
   in the same checkpoint. Record the verified total, the current Joker's
   status, and the next Joker from the roadmap. Count support after CI passes.
10. Request a live Balatro run only for genuinely live-only validation, and
    provide the exact commands. The held Money Tree live check remains on hold.
11. If context is insufficient, synchronize this roadmap and stop rather than
    guessing.

Pinned vanilla source:
`GladdonT/balatro-source-code@895ab3a25bc6f513fa80885eb59951bf8e76bc55`.

Authoritative CI workflow: `.github/workflows/balatro-l3.yml`.

## Non-negotiable technical contract

- Preserve exact Balatro mechanics, legality, Boss rules, economy, seeded RNG,
  and public-information boundaries.
- Permanent deck truth is `G.playing_cards`; never substitute `G.deck.cards`.
- Hidden draw order and face-down card/Joker identity-to-position mappings are
  not policy-visible. Never infer private state from later balances.
- Python `random` is not Balatro RNG.
- Training code must consume canonical environment mechanics, not redefine
  them.
- Simulator shortcuts require behavioral equivalence plus regression/parity
  coverage.
- Model checkpoints are artifacts, not strategy source of truth.
- The only canonical attempt-count interface is `--attempt N`; do not restore
  legacy attempt flags.

## Historical checkpoints

<details>
<summary>Preserved training, mechanics and symbolic evaluation evidence</summary>

**Red Deck / White Stake.** Fresh games receive four discards. The
pinned source starts with three and grants Red Deck one extra
(functions/misc_functions.lua 1868-1872, game.lua 628, 2056, 2061 and
2152, back.lua 209-210). Both retained R5 captures show four. The
[reset checklist](docs/balatro/mechanics-coverage/HEADLESS_SYSTEMS_CHECKLIST.md#blinds-bosses-and-progression)
also covers the first observation and saved allowances.
CI 52549486962 verified 67da31c5 (4,941 passed and 1,618 deselected).

Historical three-discard results stay separate. PPO training contracts
v25 and v26 bind four discards, observation v24 and action v14.
Historical v23 and v24 retain observation v23 and action v13.
Historical v21 and v22 retain observation v22 and action v12.
Historical v19 and v20 retain observation v21 and action v11.
Historical v17 and v18 retain observation v20 and action v11.
Historical v15 and v16 retain observation v19 and action v11.
Historical v13 and v14 retain observation v19 and action v10.
Historical v11 and v12 retain observation v18 and action v9.
The v7 through v10 contracts retain observation v17 and their own
discard rules for historical reads and fixture replay.
Historical training sessions cannot collect under the new rules.
Observation versions and training contract versions are independent.
Snapshots retain their own counters. The local paired check on seeds 0
through 15 matched hands and RNG through three discards. Only fresh
four-discard games could discard again after restore.

The first BLIND_SELECT observation also shows four remaining discards.
Vanilla sets both counters before the initial shuffle on fresh runs
(game.lua 2380-2383). Loading a save keeps both counters independent.
CI 52550731067 verified 704b7208 (5,005 passed and 1,618 deselected).

The original training directories under `$env:TEMP` were empty when
checked. The linked revisions retain the code that produced their
respective observation formats. No weights were recovered or migrated.
If an original checkpoint is found, preserve its bytes and check its
contract and observation schema against the corresponding revision.

- [459830ec](https://github.com/LeafStardust/game-ai-framework/tree/459830ecd683747e1742afb070b62853315e5291) used observation v8 for the pilot. Its former path was
  `balatro-ppo-v8-pilot-459830ec/checkpoint.json`.
- [102c05d5](https://github.com/LeafStardust/game-ai-framework/tree/102c05d5a5cf81502ab54355d92236016c42f2e5) used observation v3 and training contract v4 for the original
  `balatro-ppo-first-batch-v12-102c05d5` directory.
- Test sessions created under those two revisions restored under the
  same revision. The current loader rejected both older contract digests,
  as expected for different observation formats.
- A local cross-revision check created a test session and a game snapshot
  using 161c6a12 (observation v17). Both restored and serialized identically.
  New collection on the historical session was rejected. This check did
  not use either original model.

Historical three-discard results follow.

- The saved v8 control stopped at 23 batches and 50,191 collected transitions.

- On the 16-seed Psychic holdout, saved v8 averaged 1.0 actual Antes
  cleared and the symbolic promotion baseline averaged 0.625 with shared
  tactics. Saved v8 averaged 0.9375 on the fresh first-shop holdout.
- The fixed D1 root shortlist respects The Psychic's scoring condition.
  No recent shop substitution became production policy.
- Use the current headless legality owners and canonical public observation.
  See the [headless Joker checklist](docs/balatro/mechanics-coverage/HEADLESS_JOKER_CHECKLIST.md)
  for verified acquisition coverage.

## Mechanics progression

Finish one section before starting the next. For each section, verify its
applicable acquisition, action legality, effects, lifecycle, and agent
visibility. Check interactions from other sections only when they are
required to finish the current section. Keep the item checklists updated
from CI evidence, and record any genuinely blocked cases under Held work.

1. **Enhancements.** Verified for the admitted Red/White lifecycle, including
   Stone conversion, original Glass shatter, and snapshot restore.
2. **Seals.** Verified scoring, retriggers, discard, round-end effects, and
   snapshots of generated rewards within the admitted Red/White mechanics.
3. **Editions (verified within scope).** Base Joker editions and Negative slot capacity.
4. **Tarot.** Verified within the admitted Red/White scope. See held work for dependencies.
5. **Spectral.** Verified within the admitted Red/White scope. See held work for dependencies.
6. **Planets and poker hands.** Verified within the admitted Red/White scope. See held work for dependencies.
7. **Jokers.** All 150 rows verified within the listed boundaries.
8. **Booster packs.** Paid variants verified within the listed boundaries.
9. **Vouchers.** All 32 have verified cases, including ordinary offer retention.
10. **Tags.** All 24 checked within the admitted scope. See input limits below.
11. **Shop and economy.** Pricing and settlement verified within scope. Money Tree live parity stays held.
12. **Blinds and Bosses.** 28 named lifecycle checks verified within scope.
13. **Run progression.** Verified within the Red/White boundaries below.

Check public observations and legal actions as part of each section.
Red Deck / White Stake remains the scope. Other decks, higher stakes,
and training remain on hold.

## Completed mechanics pass

Use the [mechanics checklist and technical coverage](docs/balatro/mechanics-coverage/HEADLESS_MECHANICS_CHECKLIST.md)
to track supported boundaries and open item-level audits.

**13 of 13 sections verified within the admitted Red Deck / White Stake scope.**
This ends the scheduled mechanics pass. The [systems checklist](docs/balatro/mechanics-coverage/HEADLESS_SYSTEMS_CHECKLIST.md)
records progression evidence. The [Boss checklist](docs/balatro/mechanics-coverage/HEADLESS_BOSS_CHECKLIST.md)
records 28 lifecycle cases and exclusions. The fixtures force hand levels
where needed to exercise transitions. They do not measure strategy strength.

### Earlier strategy experiments

Depth is now reported separately. Seeds 1444 and 1470 defeated 3 and 4
Bosses but cleared only through Antes 2 and 3. On 1616-1623 both measures
averaged 1.625. Strategy Catalogue documents the fields and results.

At `993480a9` the strategy evaluator records the active Bond composition
before each selected blind, including losses and empty builds. On 1608-1615
it counted 27 Boss clears in eight losses. Four first Bosses were cleared
before the first recognized composition. See Strategy Catalogue for details.

The bounded-hand audit found a missed trigger on 953. Forced purchases
did not generalize on 1352-1607. Preserve the current probe budget and
do not award value merely because an example can trigger a Joker.

Judgement improved the original seed 954 but none of three fresh qualifying
seeds. No policy change. See Strategy Contributions for the full screen.

The Hermit and Temperance use the actual payout calculations in shop
estimates and held timing. Symbolic v7 uses the existing timing policy
before exiting the shop and leaves Perkeo copy choices alone. The six
diagnostics tied v6 at 22 total Antes. Fresh seeds 1088-1095 tied at 21.
See Strategy Contributions. Historical checkpoints remain unchanged.

Symbolic v6 models eight generated enhancement Tarots and values their
transformation and build paths. Across nine diagnostics, v5 cleared 13 Antes
and v6 cleared 27. Seeds 952-959 tied at four total each. See Strategy
Contributions for selection and individual results.

Symbolic v5 uses a sole legal Planet when about to leave the first shop
without Jokers or vouchers. Six selected runs improved from 6 to 11 total
Antes. On fresh seeds 560-567 both v4 and v5 cleared 16. See Strategy
Contributions for the first-shop competition and Planet comparisons.

Symbolic v3 `7a58171a` tested a single Ace for High Card. Symbolic v4
`82fb8b20` measures repeated Two Pair and counts a hand requirement once.
On 16 diagnostic seeds, ordinary v2/v3/v4 play cleared 23/32/42 Antes.
On untouched seeds 360-367, v2 and v4 each cleared 17 Antes, identical
per seed. No general improvement established. See Strategy Contributions.

Seeds 24-103 produced 11 eligible pairs. Ordinary play cleared 21 Antes,
forced purchases 26. Without seed 103 they tied. Separately, both eligible
Half Joker and both Spare Trousers cases on seeds 104-359 improved when
bought. See Strategy Contributions for individual results and the command.
Seed 68 completed after mapping public playing-card offers without private
creation order. Historical checkpoints are unchanged.

Seeds 16-23 cleared 0, 0, 3, 1, 1, 3, 3 and 5 Antes respectively (mean 2).
None met the first-shop comparison criteria. Keep this group in the baseline
and exclude it from paired estimates. See Strategy Contributions.

### Integration and strategy baseline

Integration `5f371cea` passed CI 53127656242. The temporary mechanics branch
was deleted locally and remotely after verifying ancestry through `8f2748bf`.
Historical checkpoints and counters remain unchanged.

Symbolic v2 `1e18a189` passed CI 53130292603 (6,612 passed and 1,618 deselected).
Seed 15 exposed retained face-down cards from The Mark during The Fish.
After `1deae5a6`, both groups completed. Across seeds 0-15, v1 cleared
5 Antes and v2 cleared 15 (means 0.3125 and 0.9375). No wins. The Strategy
Catalogue records the first compositions. Strategy Contributions records
five separate first-purchase replays. Three improved, two tied. The sample
was selected from losses and does not justify changing the policy.

### Section 13 evidence and boundaries

- CI 53118521333 verified 5aeadce0 (6,566 passed and 1,618 deselected).
  At the Ante 8 threshold and one point short, terminal observation IDs
  11 and 12 preserve existing policy indices, shape and empty action masks.
- CI 53118973853 verified b943e0c0 (6,583 passed and 1,618 deselected).
  Ordinary held Immolate refills an empty hand from the physical deck.
  An empty hand and deck end the round after Play, Discard or Immolate.
  Unused hands remain intact. The tests include Mr. Bones and destruction.
- CI 53121911512 verified `a3ed14dd` (6,603 passed and 1,618 deselected). Fresh runs retain the
  initial shuffle and known zero inflation. Shops preserve the pre-blind
  deck. Buffoon, Standard, Ethereal, Charm and Meteor pack returns use
  exact eligibility and observed variants. Old snapshots with no retained
  deck never infer its order from the public view. The new tests compare
  legal masks, visible observations and restored continuations.
- This pass changed no historical checkpoint files. It does change which
  actions are available on fresh runs. Keep older study results separate.

### Section 12 evidence and boundaries

CI 53118328036 verified `3234457b` (6,564 passed and 1,618 deselected). See the
[Boss checklist](docs/balatro/mechanics-coverage/HEADLESS_BOSS_CHECKLIST.md)
for 28 named lifecycles and scope limits. The Eye and The Mouth retain
inert history after disable and clear it on exit (337323e0). The Plant
uses shared tactical validation (243d5217). Crimson Heart gates Green
Joker growth and decay (d7486b71). Seed 2 replays ordinary clears or
two skips through The Pillar and reaches Ante 2 with $30 or $37.


CI 53116387174 verified `c08277cb` (6,502 passed and 1,618 deselected).
The Arm preserves previous level loss on disable and through the next blind.
Invalid plays and discards cannot lower levels. CI 53116680796 verified
`c14219d7` (6,512 passed and 1,618 deselected), including targeted Tarot
conversions after disabling the four suit Bosses.

CI 52994479080 verified `c52d12f8` (6,469 passed and 1,618 deselected).
CI 52995278048 verified `16aab68c` (6,487 passed and 1,618 deselected).
CI 52995755408 verified `cb6047bd` (6,494 passed and 1,618 deselected). The
[seeded matrix](tests/balatro/test_balatro_env_r4_boss_lifecycle_matrix.py)
covers legal draws, entry, restore, last-hand loss and forced victory for
all 28 Bosses active and disabled. Regular wins reach the Ante 8 shop.
Showdowns reach the victory guard. Elevated hand levels isolate mechanics
and provide no evidence of agent competence.

- The Ox retains the previous Ante's target. Missing tie order stays unknown.
  The Serpent redraws three after Play or Discard. Cerulean Bell enforces
  selection. Crimson Heart and Amber Acorn have bounded Joker support.
- Clearance Sale, Liquidation, Glow Up and Antimatter carry validated effects
  through Boss cash-out. Inconsistent prices, rates and slot counts fail closed.
- A visible supported Joker can be sold through the tactical action during
  Verdant Leaf. Evidence uses the public index. Sale clears Stone debuffs
  before the next Play. Unsupported sale inverses remain unavailable.
- Multiple Stone rank comparisons, hidden-card evidence, broader Joker
  interactions and individual Boss edge cases remain separate checks.

### Section 11 evidence and boundaries

CI 52988981468 verified `6394a100` (6,393 passed and 1,618 deselected). Gold and Red Seal pay before
interest, including debt and cap boundaries. Golden Joker and Investment
pay afterwards. Ordinary and Boss cash-outs reject repeat collection.
Negative Misprint keeps its correct sale price and extra slot through
inflation, Clearance Sale, Liquidation, free or paid purchase and restore.

### Section 10 evidence and boundaries

CI 52985032531 verified `e155f904` (6,371 passed and 1,618 deselected). All 24 Tag positions are checked
against Ante and discovery gates. Scope includes the recorded unkeyed
variants and observed hand order only. Unknown variants, missing targets
and unsupported editions stay blocked.

Riff-raff grants Drunkard's discard after the round reset and preserves
one-shot bonuses. Held Hex and Ectoplasm support Even Steven. An owned
edition price must match observed pricing or meet the discounted minimum
when inflation is unknown.

The agent sees the current reroll price in every shop. A free Chaos
reroll reveals the previously scheduled price once spent. With zero,
one or two sets of Coupon, D6 and Investment, four successive shops
confirm separate expiry and a single Boss payment per Investment.

Hologram, Castle, DNA and Obelisk accept all four edition Tags on free
offers. Empty eligible pools use the base Joker even on repeated draws.
Nonempty pools still suppress duplicates and carry later Tags to rerolls.
Unverified combinations remain outside the purchase mask.

All 61 Common centers passed direct acquisition, restore, one-card Play
and sale with no edition, Foil, Holographic, Polychrome and Negative.
The 305 cases use controlled descriptors. The 56
starting entries and five conditional entries retain their eligibility
rules. To Do List still needs observed order. Egg keeps its edition when
repriced, Juggler contributes hand capacity and extinction removes the
Negative slot from Gros Michel and Cavendish.

CI 52972753525 verified `5d0e3d24` (6,304 passed and 1,618 deselected).
Opening Small and Big Tags use the same selection code as later Antes.
Orbital caches all three choices per Ante when Lua hand order is known.
Charm and Meteor require a recorded variant per opening, including copies.
Top-up checks capacity again after each acquisition, including Negative.
Green Joker and Misprint have verified edition cases. Direct-deal tests
clear the skipped selection prompt. Candidate tests choose SELECT_BLIND
explicitly and baseline traces include legal opening skips.
PPO now sees pending Tag counts, upcoming Big Tag, visible Orbital targets,
shop reroll price, extra Voucher offers and larger Juggle hands. Counts
alone do not tell a policy the order of different queued Tags.

### Section 9 evidence and boundaries

CI 52966322816 verified `9c8c1625` (6,268 passed and 1,618 deselected).
The ordinary Voucher is reserved on reset, persists across shops until
redeemed and is replaced after Boss defeat. Four-shop and eight-Ante
regressions cover its lifetime. Historical tactical tests explicitly
supply their old opening offer where needed.

CI 52965002036 verified `f6f884d8` (6,261 passed and 1,618 deselected).
All 32 Vouchers have supported redemption paths under explicit preconditions.
Magic Trick adds four shop weight. Illusion draws for every type poll and
only rolls editions for playing cards. BUY_CARD preserves physical creation
order across reversed purchases, discounts, Coupon, restore and the next blind.
Career purchases accrue in ordinary profiles. The main menu checks Illusion,
so a twentieth purchase cannot unlock it mid-run. The tenth Blank checks
Antimatter immediately with explicit profile authority. Legacy unknowns
stay guarded. PPO v23/v24 use observation v23 (5,343) and action v13 (6,104).
The historical v21/v22 contract digests and synthetic model shapes were
verified. No original weights were used.

CI 52950779075 verified `188d007b` (6,218 passed and 1,618 deselected).
Telescope, Observatory and Omen Globe use retained unlocks and ownership.
Purchases update discovery and eligibility without granting locked upgrades.
At that checkpoint Blank required known usage below nine. The profile
threshold is covered above. Missing historical counts stay unknown.

Director's Cut and Retcon expose paid Boss rerolls at blind selection.
Observation v22 appends the offered Boss and reroll flag (5,279 inputs).
Action v12 appends REROLL_BOSS (6,100 slots). Historical prefixes remain
fixed. Compatibility tests use synthetic states, not original weights.

### Section 8 evidence and boundaries

CI 52942974723 verified `f98f9b25` (6,185 passed and 1,618 deselected).
All 32 paid centers passed duplicate-slot discovery, restore, skip and
shop return. Mega Standard picks prepend to the retained draw pile but
append to creation order. Gold and Steel/Foil survived the next pack
and blind. Mega Arcana restored staged three-card targeting and used
the shifted two-target offer. Unverified card effects remain masked.

Normal, Jumbo and Mega Spectral packs use the same temporary hand.
Observation v21 appends two Spectral centers after the 5,275 v20 inputs.
The 6,099 action slots are unchanged. Historical checks used synthetic
fixtures and frozen contract digests. Original weights were untouched.

Generated Buffoon picks now use the shop acquisition owner. Resource
changes apply once. Only editions accepted by the Joker lifecycle owner
are legal. Blueprint and Brainstorm copy Hallucination, with capacity
reserved per hit. Debuffed Red Card does not grow on skip.

CI 52939644437 verified `0966a0e6` (6,118 passed and 1,618 deselected).
The earlier Celestial run exposed a stale shop mask. The second slot now
offers the affordable Mega Celestial action. Tests cover the exact Planet
order, Coupon and Astronomer prices, pick, skip, restore and shop return.
Jumbo and Mega Buffoon retain four ordered offers and remove picked slots.

### Section 7 evidence and boundaries

All 150 [Joker rows](docs/balatro/mechanics-coverage/HEADLESS_JOKER_CHECKLIST.md)
pass their listed checks. The shop covers 145 ordinary Jokers and The Soul
covers five Legendaries. This does not certify every combination.

CI 52925582697 verified `c7ec5a93` (6,086 passed and 1,618 deselected).
CI 52926414055 verified `29296eb3` (6,093 passed and 1,618 deselected).
CI 52926820339 verified `c90df4bc` (6,097 passed and 1,618 deselected).
CI 52930863669 verified `6e1bfbc8` (6,106 passed and 1,618 deselected).
The last run includes `9964e440` and the Hanged Man fixture correction.
The earlier run 52927292275 failed one case because the fixture omitted
the required To Do List target.

Five live captures across three runs agreed on visible hand order, including
a relaunch that recorded all twelve keys. No further capture is pending.
To Do List requires the original table order supplied to
`pristine_red_white_reset` as `joker_hand_order`. Filter it by visibility at
each draw and exclude the current target on rotation. Seed alone cannot
establish that order. Without it, purchase stays masked. Seed 5 draws Pair,
pays $4 on a match ($8 with Blueprint) and rotates to Flush in the fixture.
Observation v20 appends three shop and four Buffoon targets to the 5,268
v19 inputs for 5,275 total. Action v11 is unchanged. Historical contract
checks use fixtures and do not establish recovery of original weights.

CI 52918581052 verified `1a798aee` (6,086 passed and 1,618 deselected).
Ankh and Invisible Joker copy each Legendary in the tested inventories.
Ankh releases the destroyed Negative slot. Canio retains growth. Copying
Chicot when an enabled Boss needs disabling remains unavailable.

The direct run 52917678155 timed out at 65%. Run 52918581052 on
7ac465ac verified the same code and tests after only documentation and
the timeout changed. Held Wraith also timed out in 52916729082, then
passed with the ordering fixes in 52917137214 (6,076 passed and 1,618
deselected). No training or original model migration was performed.

CI 52917314355 verified `f6f08a56` (6,076 passed and 1,618 deselected).
Madness triggers in area order and skips queued targets. Invisible Joker
copies a remaining card after sale. Both draw in creation order.

Run 52917314355 tested 5870a8ca, a documentation-only update on top of
f6f08a56. It includes the held Wraith changes in 398343e7.
Held Wraith checks all public outcomes before taking a private draw.
Seed 62 grants DNA on the opening hand. Ante 2 seed 3 grants Campfire
inside an Arcana or Spectral pack without spending a pick.

CI 52916142869 verified `1b90234d` (6,067 passed and 1,618 deselected).
Wraith covers all 20 Rare centers in all four editions. Sales restore
capacity. Stuntman destruction outside supported callbacks stays guarded.

CI 52915985648 verified `20dccb81` (5,987 passed and 1,618 deselected).
Ectoplasm, Hex and Ankh use creation order after filtering. Tests cover
Legendary editions, Negative removal and copied Yorick progress.

The first run 52915199017 timed out at 74%. Both 940cb9fe and 587d52e7
changed docs only. Runs 52915476644 and 52915985648 each verified the
same implementation with 5,987 passed and 1,618 deselected. After two
timeouts the suite keeps the same selection with a 40-minute limit.

CI 52914728064 verified `ab4f46d8` (5,977 passed and 1,618 deselected).
The Soul covers all five Legendaries in all four editions. Tests check
price, observation, restored scoring, slot grants, sale and destruction.

CI 52913245473 verified `72d3b2d9` (5,957 passed and 1,618 deselected).
To Do List advances its keyed stream once on creation, even if unsold.
Without captured order, seed 5 slot 1 remains masked. A forced purchase leaves the save unchanged.
Buffoon and Top-up creation preserve the input state.

CI 52912639937 verified `59b43f70` (5,954 passed and 1,618 deselected).
The prior run 52912107399 timed out without a final count. This green
run includes the copied Certificate test repair and the diagnostic. The
diagnostic verifies two matching samples on fixtures. Live order was still pending at that checkpoint.

Troubadour and Turtle Bean adjust resources. Spare Trousers, Vampire,
Wee Joker and Yorick retain growth. Vagabond checks cash before payouts.
Walkie Talkie, Wily Joker, Wrathful Joker and Zany have scoring coverage.
Yorick comes from The Soul and counts forced discards. Castle skips
debuffed discards. Certificate covers copied openings and supported Boss
draws. Facing and unverified special Boss order remain guarded. Showman
preserves supported duplicates. Oops doubles Wheel odds.
Successful Wheel rolls target eligible Jokers in creation order.

Main-shop held consumable sales support Campfire and Perkeo. Action v11
appends 183 sales after all 5,916 v10 columns. Observation v19 retains
5,268 inputs. Tests used constructed models. Original weights were untouched.

CI 52906803015 verified `b8a752d7` (5,878 passed and 1,618 deselected).
The Tribe and The Trio require unlocked offers. Triboulet remains exclusive
to The Soul. Scoring covers stronger hands, copies, retriggers, Stone and
suit debuffs. Verified shop counts exclude all five Legendaries.

CI 52906207076 verified `5d0940a2` (5,870 passed and 1,618 deselected).
Trading Card pays $3 per active copy for a single card on the first discard.
The Hook shares the discard callback without spending a discard. Destruction
runs once, with Glass Joker, Canio, Purple Seal and Burnt Joker covered.

CI 52901237990 verified `6e3053a7` (5,862 passed and 1,618 deselected).

Seltzer counts hands, including blocked hands. Copies add retriggers
without extra decay. The saved `rounds_remaining` field retains its name.
Shoot the Moon pays held Queen Mult in order with Steel, Red Seal and Mime.

Shortcut supports separated ranks with either Ace endpoint. Sixth Sense
can destroy the selected copy while the original Six survives. Sly Joker
pays once per qualifying hand. Smeared shares suit rules across scoring,
Flush detection and static Boss debuffs.

Smiley Face and Sock and Buskin resolve each scored face, including
Pareidolia and Splash kickers. Space Joker rolls before base scoring.
Blueprint can add a second level. Rejected hands consume no space roll.

Square Joker grows before scoring and only once per four-card play.
Steel and Stone count permanent cards through copying, replacement and
removal. Joker Stencil counts physical slots before Blueprint copies.

Stuntman adjusts hand size before The Manacle. Blueprint copies the
Chips only. Supernova includes the current play. Superposition uses the
`sup` stream when a Straight includes a scoring Ace. Seance and
Superposition rewards consume available slots in trigger order.

A Stone Ace cannot trigger Superposition. The build analyzer retains its
independent Straight and Ace probes. This supersedes the failed checks
on `95128683` and `1c3700e4` without changing their policy expectations.
Episode 140 retains its original 15 actions and loss. Seltzer is now
legal alongside Mad Joker. Superposition is legal alongside Golden Joker.

Swashbuckler totals other sell values after Gift Card and Egg growth.
Throwback reflects skips before and after acquisition. Golden Ticket
requires an unlocked record and a Gold card. Its scored dollars reach
Bull before settlement. To the Moon multiplies capped interest units.

Vanilla builds a visible hand array with `pairs(G.GAME.hands)` at creation
and excludes the previous target at round end (card.lua 311-324 and
2975-2981). From the repository root, run the read-only diagnostic at
a stable blind selection or shop in VS Code PowerShell for future parity checks.

```powershell
python -B -m games.balatro.live.joker_generation_pool_state | Tee-Object -FilePath "$env:TEMP\balatro-hand-order.jsonl" -Append
```

CI 52895241531 verified `2a92ef13` (5,808 passed and 1,618 deselected).
Scary Face and Scholar award each qualifying scoring trigger. Blueprint
copies Seance generation up to capacity. Seeing Double assigns Wild cards
after natural suits, including black suits merged by Smeared.

CI 52894877635 verified `8e2d5724` (5,803 passed and 1,618 deselected).
Satellite initializes from recorded Planet uses in both shops and Buffoon
packs. Each distinct Planet contributes $1, including those used before
purchase. Black Hole does not count. Inconsistent history is rejected.

CI 52894162345 verified `099111e7` (5,799 passed and 1,618 deselected).
Rocket upgrades before paying on a Boss win. Invalid payout sequences
fail closed. Rough Gem reserves Diamond earnings until settlement. Bull
sees them immediately. Runner grows once before copied scoring.

CI 52893564556 verified `b4e7a403` (5,791 passed and 1,618 deselected).
Showman reopens visible Joker, Tarot and Planet centers, retaining the
other eligibility rules. Arcana, Celestial and Ethereal packs allow repeated
offers. Selling the last Showman suppresses matching offers even after a
later sale or use. Removing the final Showman with duplicate ordinary held
Spectrals stays guarded.

CI 52893182462 verified `5b21cbe1` (5,786 passed and 1,618 deselected).
ETH-55 can award Perkeo. Shop exits process active triggers in order,
including Blueprint and repeated Negative copies. Copies keep distinct
targets, prices and capacity through save and use. Held consumable sales came
later with action v11. Historical model files remain untouched.
Photograph and Raised Fist resolve scoring and held-card order. Popcorn
and Ramen decay at round end and on discard respectively. Red Card grows
on pack skips. Reserved Parking uses held faces. Ride the Bus counts scored
faces and is available through shop and Judgement. Riff-raff reserves
vacancies before the deal. Unowned outcomes and ambiguous queues remain
guarded. This includes the Perkeo blind-start and Ride the Bus fixes.

CI 52887585652 verified `ff2f2a68` (5,743 passed and 1,618 deselected).
Observation v19 has 5,268 inputs. Action v10 has 5,916 outputs.
The original 3,465 features and 1,416 actions retain their order.
All 183 slots have identity, price, sale value and Negative visibility
plus direct and targeted actions. The bound covers three ordinary
slots and six triggers at each of up to 30 Red/White shops.
PPO contracts v13/v14 applied at that checkpoint. The six v7 through v12 contracts
remain readable with their own model and rollout widths. Historical
sessions cannot collect under the expanded interface. No training ran.

CI 52803588874 verified `26c99943` (5,737 passed and 1,618 deselected).
Saved policy evaluation checks masks against its own output columns.
Unfinished rollouts restore both widths from the recorded contract.
The regression simulates an extra action. Historical masks still load
and masks from the wider interface are rejected. That checkpoint preceded
the inventory expansion and Perkeo gameplay.

CI 52802539936 verified `e1556980` (5,736 passed and 1,618 deselected).
At that checkpoint ETH-55 rejected The Soul when it drew Perkeo.
The new acquisition test supersedes that rejection.

PPO v7 through v12 retain their exact contract digests, action v9 and
all 1,416 policy columns. Observation v17 has 3,462 inputs and v18 has
3,465. No checkpoint was converted. The tests exercise constructed
historical sessions, not the original training weights.

CI 52801446512 verified `4072f8d9` (5,728 passed and 1,618 deselected).
Merry Andy through Pareidolia added eight verified ordinary purchases.
Fresh Red Deck starts at four discards. Wasteful and Merry Andy raise
that to eight. Historical three-discard starts round-trip unchanged.
Once the starting counters cease to prove the baseline, the save records
it separately. Later counters alone never establish the starting value.

Copied Mime retriggers held cards. Misprint rolls per scoring slot.
Mr. Bones saves a failed last hand at 25% or more without changing the
score or requirement. A saved round pays no blind reward. Mystic Summit
uses zero remaining discards. Obelisk compares previous hand counts,
resets on a tie for first and grows only once before copies score.
Both held and pack Wraith can draw Obelisk. Pack Wraith now covers Vagabond.

Odd Todd and Onyx Agate count individual scoring triggers. Oops! All 6s
doubles supported odds per active copy. Guaranteed rolls still consume
RNG. Wheel of Fortune with unsupported editions stays guarded. Revisit
Reserved Parking and Space Joker at their audits. The Order covers both
Ace endpoints, Four Fingers and Shortcut. Pareidolia covers Business
Card, Faceless Joker, Midas Mask, Canio, The Plant and The Mark.
The Hanged Man can select a visible Stone without previewing its rank.

CI 52792473008 verified `110b41fd` (5,657 passed and 1,618 deselected).
Matador pays $8 on a supported Boss trigger, including a rejected
hand. A debuffed kicker alone pays nothing. Blueprint independently
copies the payout and Bull sees only earlier rewards. The Arm uses
the hand level before reduction. A disabled Boss gives no trigger.
CI 52793681602 on the later Merry Andy change recorded 5,664 passed,
1,618 deselected and nine setup errors from historical discard replays. The later
Merry Andy through Pareidolia checkpoint resolves those errors.

CI 52791669955 verified `c87093c6` (5,649 passed and 1,618 deselected).
Marble Joker adds a permanent Stone before the opening shuffle.
Seed 0 draws the Seven of Diamonds as a Stone in the opening eight.
Copies generate separately and each addition triggers Hologram.
Unknown destruction and disable queue order remains guarded.

CI 52785481044 verified `6d6c1ac5` (5,641 passed and 1,618 deselected).
Lucky Cat gains X0.25 once when either or both rolls succeed on one
scoring activation. Seed 10 with Red Seal grows twice and pays $40.
Blueprint copies the multiplier without adding growth. Losing the last
permanent Lucky card removes Lucky Cat from the eligible pool. Lusty
Joker, Mad Joker, Madness and Mail-In Rebate have focused effect tests.
Campfire, Castle and Certificate received follow-up checks above.

CI 52784463840 verified `02ad4fa2` (5,627 passed and 1,618 deselected).
Selling a visible Luchador during supported Boss play restores the
affected resources, card state or requirement before the next action.
The Wall and Violet Vessel can clear immediately without spending a
hand. Hidden Amber Acorn targets and Crimson Heart remain guarded.
The tactical transition accepts a visible index or the Joker object
from its own observation. No policy tuning was performed.

CI 52782793265 verified `b56bf21b` (5,604 passed and 1,618 deselected).
Joker, Jolly Joker and Juggler have focused effect coverage, including
Paint Brush and Manacle hand sizes. Loyalty Card counts plays across
blinds. X4 applies every sixth hand. Blueprint shares the payout and
separate copies keep independent counts. A blocked sixth play consumes
that turn. Unsupported debuffed Joker play stays guarded.

CI 52781450132 verified `a2839eaf` (5,593 passed and 1,618 deselected).
Invisible Joker stays ready after two active round ends. Sale with
another eligible Joker rolls once in creation order. A copy keeps its
growth, loses Negative and resets its own Invisible counter. Empty rows
skip the roll. Every possible target must support the inventory-only
copy path before a ready sale is legal. Unknown candidates stay blocked.

CI 52780442157 verified `8c670695` (5,586 passed and 1,618 deselected).
The Idol uses the permanent non-Stone cards in creation order for
each seeded draw, with the next Ante on Boss clear. An all-Stone deck
defaults to the Ace of Spades without consuming RNG. A missing historical
target cannot be inferred. Tests cover the unlocked offer at seed 119,
restore, visible owned target, suit matches, debuff, copies and repeats.

CI 52778889658 verified `3f783d6c` (5,579 passed and 1,618 deselected).
Hologram gains X0.25 per permanent card from DNA, Certificate, each
supported creation Spectral, Cryptid and Standard Pack picks. Conversions,
moves and destruction do not add growth. Ice Cream starts at +100 Chips
and loses five after each hand, even when The Psychic blocks scoring.
Blueprint scores the current bonus without a second decrement. The final
+5 resolves before removal and pool return. No sale reward is issued.

CI 52777000868 verified `72631a1f` (5,561 passed and 1,618 deselected).
Hit the Road gains X0.5 for each eligible discarded Jack. The Hook
can increase its multiplier before the current hand scores. Strength,
Stone and debuff change eligibility. Blueprint uses the same multiplier.
The active effect resets at ordinary and Boss round end before release
of the Crimson Heart debuff.

CI 52776355490 verified `74aaff9a` (5,552 passed and 1,618 deselected).
Hiker adds five permanent Chips per scoring activation. Earlier triggers
count on later ones in the same hand. Chips survive redraw, sale of
Hiker, Tarot conversion and save. DNA copies before scoring. Seed 2
redraws the Red Seal Queen of Diamonds in the next blind with 15 Chips
of permanent growth. Invalid amounts stay guarded.

CI 52775120581 verified `17801767` (5,543 passed and 1,618 deselected).
Hallucination now resolves on all supported paid and Tag pack openings.
At seed 11 the Charm pack already contains The High Priestess, so the
queued reward is The Devil. Pack options stay unchanged. Full slots and
debuffed effects skip the roll. Unknown odds and metadata stay guarded.

CI 52774523322 verified `7c6adb20` (5,530 passed and 1,618 deselected).
Gift Card now costs $6 at seed 66. Each active copy adds $1 to each
held Joker and consumable at round end before Blue Seal rewards.
Egg keeps its own growth. Discounts, use, sale of Jokers, Temperance,
Dagger, restore and invalid metadata are covered. A held consumable
sale action remains outside this checkpoint.
Observation v18 appends three sell values to the 3,462 inputs of v17.
The 3,465-input model initializes those weights to zero. Tests restore
synthetic v7 through v10 learners and pending rows at their saved width,
reject mixed widths and prevent historical collection. The original
trained weights were neither modified nor exercised.
Gluttonous through Gros Michel, Half Joker, Hack and Hanging Chad have
focused effects tests. Retriggers stack by scoring card with seals,
Dusk and Blueprint. A debuffed first card never shifts Chad's target.

CI 52763421663 verified `2ada182b` (5,497 passed and 1,618 deselected).
Clearance Sale and Liquidation reprice verified owned Jokers. Egg retains
its growth and Constellation retains its multiplier. A local replay
at that checkpoint checked both discounts,
restore, RNG and sale for all 90 verified ordinary purchases.

CI 52762387026 verified `5b82f301` (5,495 passed and 1,618 deselected).
Egg through Four Fingers added five ordinary purchases. Erosion uses
permanent deck size, The Family accepts larger matching groups and
Flower Pot counts printed suits on debuffed scoring cards. Fortune
Teller uses verified Tarot history. Four Fingers accepts overlapping
Straight and Flush subsets. The later Pareidolia checks cover Faceless Joker.
The two updated PPO fixtures verify Erosion alongside Crafty and Golden
Joker. Neither scripted purchase changed.

CI 52758147439 verified `5bbf1cfd` (5,475 passed and 1,618 deselected).
Banner through Dusk added 21 ordinary purchases. Chicot is a separate
Legendary draw from The Soul. Credit Card changes affordability and Chaos
grants a free reroll. Dusk stacks with Red Seal and copied triggers.
The PPO regressions retain the previous legal purchase sequences and check
each action against the current mask. Training and checkpoints are unchanged.
Campfire sales, Castle discards and supported Certificate Boss draws
were checked later in Section 7.

CI 52747596269 verified `fe12e90a` (5,383 passed and 1,618 deselected).
8 Ball and Abstract now have scoring checks. Acrobat triples only the final
play. The scenario analyzer supplies the committed hand flag. Ancient Joker
retains its seeded suit through saves and excludes it on wins. Old saves
without a target remain readable but cannot buy Ancient Joker. Arrowhead
scores Spades per trigger. Astronomer reprices Planets and Celestial packs,
including sales and Crimson Heart. Paid Celestial entry stays in Section 8.
The Hanged Man fixture uses explicit unlocked profiles.

CI 52743748031 verified `be9ed1d5` (5,361 passed and 1,618 deselected).
Seed 24 offers Constellation for $6. Held and immediate Planets add X0.1
per use. Black Hole and debuffed uses leave growth unchanged. Tests cover
purchase, discovery, duplicate suppression, Joker order, visible X Mult,
restore between uses, invalid growth and sale.

### Section 6 evidence and boundaries

CI 52723236736 verified 0b9095a5 with 5,324 passed and 1,618 deselected.

- Fresh runs expose nine hands. First accepted secret plays reveal
  Five of a Kind, Flush House or Flush Five and admit Planet X, Ceres
  or Eris respectively. Merely raising a hand level does neither.
  Duplicate suppression, source order, Telescope and restore are covered.
- All twelve examples check classification, scoring cards, base values
  and two level increases against game.lua 2002-2013. Mismatched Planet
  identities cannot spend a card or level another hand.
- Observatory applies X1.5 per matching held Planet after Jokers.
  It requires Telescope in the headless environment. Consuming a copy
  removes that multiplier and levels its hand.
- The three-discard fixtures restore their historical empty visibility
  list. The Droll and Odd Todd replay retains its original 15 actions.

CI 52723781677 verified 97c4d530 with 5,328 passed and 1,618 deselected.
Meteor opens either authoritative Mega Celestial variant. Both picks,
Black Hole, skip, public offers and restore are covered. Automatic
selection remains unavailable without Lua's unkeyed variant result.

CI 52725955833 verified ddf4eacc with 5,340 passed and 1,618 deselected.
At seed 48, a normal or Coupon purchase of Neptune restores as a usable
Planet. Spending Mercury from the second tactical slot levels Pair
without spending a hand. The two historical voucher replays use the
exact action and slot sequences from 97c4d530. Overstock still finishes
at 612 and Hieroglyph at 708. These check transitions under the original
actions. Current policy choices can differ.

CI 52726813102 verified 56e74380 with 5,346 passed and 1,618 deselected.
A held Planet spends no pack pick in any of the five supported families.
Restore keeps the offers, hand and remaining choices. A pending Arcana
selection blocks use until resolved.

CI 52727286839 verified 5c1c1c58 with 5,354 passed and 1,618 deselected.
Royal Flush is a public display label. Neptune and the underlying
Straight Flush category stay unchanged. The structural cards determine
the label before Splash or Stone scoring. Hidden faces stay private.

### Section 5 evidence and boundaries

Familiar, Grim, Incantation and Immolate
now resolve removal in both Spectral packs and Omen Globe Arcana packs.
At seed 4 each creation effect removes the Glass King and brings Canio
to X2. At seed 15 Immolate shatters two Glass faces, pays $20 and brings
Canio to X3. Glass Joker stays at X1 because removal precedes the delayed
shatter. In a Spectral pack, using a held Hanged Man still adds 0.75
to Glass Joker's X Mult for each Glass card it destroys.
See card.lua 1292-1370, 2079-2081 and 2672-2717 and
functions/common_events.lua 362. Original suit order survives the next
deal. CI 52778889658 later verified Hologram creation callbacks.
CI 52692946792 verified 9007737e (5,185 passed and 1,618 deselected).

Held Talisman, Deja Vu, Trance and Medium now target one visible
card in either open pack hand. Spending the held card preserves the
pack picks, the last Tarot or Planet and the RNG state.
CI 52693667322 verified 09288112 (5,201 passed and 1,618 deselected).

During active play, held Talisman, Deja Vu, Trance and Medium now
target one face-up card. Stone can be selected without revealing its
base. Hidden cards remain unavailable. Applying a seal consumes the
held item and preserves RNG and the last Tarot or Planet. The new
seal survives restore. Gold pays on scoring, Red repeats the card,
Blue generates the final hand's Planet and Purple generates a Tarot
on discard when there is room.

At seed 48 with 160 of 300 chips and one hand left, the frozen planner
uses Deja Vu on a King. After restore, Two Pair clears at 304.
Without the seal the same play ends at 284. This regression covers
one deterministic decision.
CI 52706850150 verified 5e848a7e (5,217 passed and 1,618 deselected).

- Held Aura applies one private edition roll to a visible editionless
  card. Cryptid creates two physical copies with the source modifiers.
  Both work in Arcana and Spectral packs and supported active hands.
- Held Familiar, Grim, Incantation, Immolate, Sigil and Ouija work in
  both pack types and ordinary blinds with exact history. Sigil and
  Ouija preserve earlier changes and removals. Each Ouija reduces
  permanent hand size by one alongside Ectoplasm and vouchers.
- Held Ankh, Hex and Ectoplasm require support for every possible
  Joker target before selection. Shop, pack and ordinary blind tests
  cover supported inventories. Ankh at capacity is blocked by the
  pinned check_use guard (card.lua 1582-1586).

- Aura (e6adc153, CI 52713367026), 5,229 passed and 1,618 deselected.
- Cryptid (e9546044, CI 52713756618), 5,238 passed and 1,618 deselected.
- Familiar, Grim, Incantation and Immolate (43c1a152, CI 52714347906), 5,253 passed and 1,618 deselected.
- Sigil and Ouija (4d820f2e, CI 52714909672), 5,261 passed and 1,618 deselected.
- Ankh, Hex and Ectoplasm (fb188f29, CI 52715570189), 5,276 passed and 1,618 deselected.

- Wraith and restored Trance (86b5a732, CI 52717441783), 5,279 passed and 1,618 deselected.

All 16 regular Spectrals restore from both Seance and Sixth Sense.
The Soul and Black Hole are special pack outcomes. Held Wraith is
shop-only. The mixed-inventory test verifies that restored Trance
requires a target, keeps the other item and consumes no RNG.

### Section 4 evidence and boundaries

Reusing any of the eight enhancement Tarots
on an unplayed matching card is legal. Held and offered Arcana use,
mixed pairs and replay passed CI 50034281126 (4,626 passed, 1,622 deselected)
after correcting stale rejection assertions in 446a6813.

All four suit Bosses suppress debuffed Lucky, Mult and Glass on Play.
Held Steel and Gold stay inactive through Boss clear and cash-out.
The enhancements survive cleanup (CI 50035403978, 4,646 passed and
1,622 deselected).

After repeated Empress use, The Fool copies Empress after restore. Fortune
Teller gains one Mult per use in a separate run without restore (CI
50037890530, 4,648 passed and 1,622 deselected). Fortune Teller snapshots remain unsupported.
Keep their verification with the Joker lifecycle.

With two Empress copies, the generation pool restores Empress exactly once
when the final copy leaves inventory (CI 50038351040, 4,649 passed and
1,622 deselected).

The tactical planner can use The Fool with a full inventory and project
a known Tarot or Planet copy. Missing, self and Spectral history stay
unavailable (CI 50039173008, 4,655 passed and 1,622 deselected).

The Emperor and The High Priestess can be used in a tactical hand.
They generate one or two cards after releasing their slot. The public
planner sees eligibility without sampling the private draw. CI 50044657317 logged 4,663 passed and 1,622 deselected.

Wheel of Fortune is available during an active hand for an exact
editionless base Joker pool. A miss, Foil, Holographic and Polychrome
are verified through restore, repricing and the next Play. CI 50045433172 logged 4,669 passed and 1,622 deselected.

Generation requires an integer Ante. Both generators and Wheel reject
invalid inflation before advertising an action or rolling RNG. CI 50045877778 logged 4,682 passed and 1,622 deselected.

Magician, Empress and Hierophant now have mixed-target coverage under
all four suit Bosses and The Pillar. The planner and execution agree on
the selected cards, their debuffs, history and individual Plays after restore. CI 50094176379 logged 4,697 passed and 1,622 deselected.

Playing both enhanced cards as a Pair is verified with sevens and aces.
Suit debuffs suppress one card. The Pillar releases the previously played
target after conversion. The checks include Lucky hit and miss streams,
both cards' history after redraw and another snapshot restore. CI 50094726684 logged 4,697 passed and 1,622 deselected.

Under The Plant, a debuffed Queen still determines High Card when
played with a seven. The seven contributes no Chips, Mult or Lucky
rolls as a kicker. Magician, Empress and Hierophant passed on both
individual cards and the combined hand after restore. CI 50095279533 logged 4,700 passed and 1,622 deselected.

Under The Plant, enhancements from Chariot, Justice and Devil survive
restore. A debuffed Queen skips all three effects. An unaffected seven
triggers Steel while held, rolls once for Glass when played, or pays
Gold before interest. CI 50099955747 logged 4,707 passed and 1,622 deselected.

Under The Plant, Red Seal repeats Steel, scoring Glass and Gold on
the unaffected seven. Glass rolls for shatter once across both
triggers. The debuffed Queen triggers none of them. CI 50100750952
logged 4,720 passed and 1,622 deselected for 71a81598.

Under The Pillar, Chariot, Justice and Devil clear only the selected
card's history. The other debuff stays on the correct card after
Glass shatters. Cash-out clears the debuffs. CI 50101325832 logged 4,732 passed and 1,622 deselected.

With a Red Seal under The Pillar, the previously played Queen scores
25 after Lovers and 105 after Tower. The seal and enhancement remain
after cash-out. CI 50102589190 logged 4,734 passed and 1,622 deselected.

In both explicit Charm variants, Tower from inventory preserves both
picks, offers and RNG. Taking the offer spends one pick. After restore,
skipping retains Stone and Lovers replaces it with Wild on the original
Ace of Spades through the next deal. CI 50111408927 logged 4,740 passed and 1,622 deselected.

Restoring the Charm pack preserves the encoded observation and hides
the Stone's rank and suit. The spent inventory action disappears.
Taking Tower from the pack moves Devil into its slot, where a second
selection applies Gold to the same Ace. CI 50112160285 logged 4,744 passed and 1,622 deselected.

Under The Plant, Lovers raises the off-suit Ace hand from 16 to
228. The debuffed Jack still scores High Card for 5 and the debuffed
King still counts toward the printed-suit Flush for 184. CI 50115098144 logged 4,747 passed and 1,622 deselected.

Played Glass now increments the public destruction count once on
shatter. Hanged Man can destroy Glass without a scoring roll on an
exact deck with no Jokers. The count survives restore and the next
deal. The first job on 6a4fe9b7 was cancelled after pytest finished.
The same code and tests passed on 4e404b2b. CI 50117621748 logged 4,754 passed and 1,622 deselected.

The Hanged Man can shatter Glass with the ordinary +4 Mult Joker.
Held use, inventory use in Arcana and the pack offer preserve the
Joker and record one removal. Playing the next King scores 75. CI 50233764925 logged 4,757 passed and 1,622 deselected.

Foil, Holographic, Polychrome and Negative base Jokers survive Glass
removal and restore. With those editions the next King scores 325, 225,
112 and 75 respectively. Unknown editions and malformed Joker states
stay blocked. CI 50234405817 logged 4,769 passed and 1,622 deselected.

Under The Plant, The Pillar and The Club, Hanged Man shatters only
the selected Glass Queen. After restore the other Queen remains debuffed
and scores 25 with the base Joker. Only destroying the original updates
the original-card ledger. CI 50236070401 logged 4,775 passed and 1,622 deselected.

The four held suit Tarots each lifted the selected debuff, left
unselected cards alone and recorded two changes from three targets.
After the 15-minute timeout, 3b893309 raised the Balatro job limit to
25 minutes. The unchanged suite passed in CI 50240011538 with 4,779
passed and 1,622 deselected.

With one hand left, no discards and 200 required, the production
planner cleared with Sun (320), World (336), Star (292) and Moon (324).
Controls scored 52, 52, 28 and 56. These are constructed scenarios. CI 50240132821 logged 4,783 passed and 1,622 deselected.

The Sun result was timing-sensitive in CI 50242241684. The headless
planner now respects its node budget without adding a 0.75-second
cutoff for Sun or initial Play candidates. A simulated slow clock
reproduced the failure and now yields 320. Live deadlines remain in
force. Local planner and deadline suites passed 256 tests. CI 50244754454 logged 4,784 passed and 1,623 deselected.

The House and The Lovers, seed 0. Exchanging the hidden ten and eight
preserves the encoded observation through visible use, restore and Play.
Only index 7 is previewable. At this earlier checkpoint, direct use at
hidden index 0 failed without mutation. A synthetic Wild edit at that slot changes two permanent-deck
fields. CI 52500550907 verified e393c593 (4,792 passed, 1,618 deselected).

The House, seed 0. The public observation now hides physical draw membership
and deal history while a hand or discard position is concealed. It exposes
the draw count and permanent collection. A hidden ten versus undrawn nine
cannot be distinguished before or after a visible Tarot, including restore.
The separate Remaining view requires the history described below.

The production and path-aware planners rank immediate visible Plays
without sampling unknown slots. A visible two scores 7 and a visible Stone
scores 55. With a fully concealed hand, the planner takes the largest legal
Discard if available, otherwise the largest legal Play, in public order.
It does not predict a score. This choice has no strategy benchmark yet.

The discard evaluator now ignores hidden ranks and suits. In the mixed
seed 0 hand with 200 required it sees a best Play of 7 and no guaranteed
clear. In one constructed 1,600-point House replay the training planner
scored 711 and the path-aware planner scored 664. Both lost.
In fixed episode 413 the planner clears The House at 612, then loses on
Ante 2 at 660 after 15 decisions. These are individual cases.
Average actual Antes cleared by strategy remains unmeasured for this change.
Training stays paused.

CI 52505518380 on c2101edd verified the combined changes (4,816 passed,
1,618 deselected). All 15 held targeted Tarots passed the paired hidden-card
check. The earlier episode 413 script ended two decisions too early after
the corrected planner cleared The House.

The House, seed 0. After one Play the agent has 43 physical draw slots,
50 unplayed cards and 52 owned cards. Discarding the concealed ten leaves
49 unplayed. Playing it instead reveals it and leaves 48. Disabling the
Boss after Discard leaves 42, even though the ten is still face down.
Seven flags survive the tested Boss cash-out, shop restore and shop exit.
Selecting the next Small Blind clears them and leaves 44 unplayed.

`HeadlessRunState.wheel_flipped` holds private physical card references.
`require_unplayed_cards()` checks the active hand partition and returns
members in permanent order. Snapshot v5 stores references in private zones.
The reader accepts v4 snapshots and keeps missing history unknown until
a reset or disable. Snapshots from 6c56a0a6 for all four facing Bosses
retained their encoded observations and RNG when loaded by the new reader.
The fixed PPO observation still sees only the physical draw count while
cards are hidden. Its schema has not changed.

CI 52512987160 verified 50627cac (4,829 passed, 1,618 deselected).
A local audit checked 60 Tarot/Boss combinations and restored all 1,224
visible target groups without changing the concealed member identities or RNG.

The seed 0 Lovers audit compared a hidden ten and eight exchanged between
positions. The initial observation and legal targets matched. Synthetic
Wild replacements changed only two enhancement fields in the full collection.
Neither hand position was revealed. Both unplayed sets had 49 cards and
excluded the Wild. After Discard the sets had 48 and the discard was still
masked. Playing the card instead revealed its face and reached 30 or 28.
Disabling The House revealed the hand and left 43 unplayed. These checks
use hypothetical final states. They did not exercise a committed action.

Planner previews now recheck a target's visibility against the current hand.
Swapping a hidden card into a formerly visible position, or losing facing
evidence, withdraws that group before it can mutate a preview. Other
visible groups stay available.

All eight enhancement Tarots now share the committed action's checks when
listing visible targets. A single legality pass checks the active blind
and generation pool without copying a run or applying the Tarot. In the
seed 0 House hand, moving a +1 permanent bonus between concealed positions
cannot change the choices. Play rejects the entire unsupported collection
before target inspection. CI 52523831875 verified d754440f.

The planner separates scored previews from unscored commitments on a
face-up Stone. Its base remains masked before selection. CI 52524681960
verified ce93e1f7 (4,848 passed, 1,618 deselected). In The House, moving
a Stone with Foil and a Red Seal between the hand and draw pile cannot
change the offered visible groups. A debuff, a permanent bonus or forced
selection blocks the entire unsupported Play context. CI 52525273240
verified 83af1cd4 (4,852 passed, 1,618 deselected).

The tactical observation and evidence now carry Remaining separately from
the physical draw count. It is a sorted public collection without private
IDs, positions, history or Stone faces. Unknown v4 history supplies no
collection. The view is derived on observation and never saved in a
snapshot. The PPO input remains unchanged. CI 52526150829 verified 86ce0c58.

Lovers now accepts a committed face-down selection in The House with known
Remaining history. At seed 0 the opening hand offers eight unscored slots.
After one Play it offers seven and allows only the visible two in score
previews. A first use, The Fool and a second Lovers on the same back leave
49 cards in Remaining. The hand order, facing and RNG stay unchanged.
Both production planners still selected Discard in these two test hands.
This is mechanics coverage. It does not show a strategy improvement.

The Mark, The Fish and The Wheel share the verified Lovers rule with
The House (CI 52529584842). The Fish has no hidden opening targets at
seed 0. A replacement after Play is concealed. Other Boss draw rules and
the RNG stream were unchanged by the committed use.

All eight enhancement Tarots passed the concealed group checks under the
four facing Bosses. When there are backs, the public collection omits
original suit tie-breakers and physical IDs and is sorted after masking.
The internal order is retained for redraw. The duplicate-sevens regression
covers both Wild and a rank change. CI 52531552056 verified db36db8c.
A local audit checked 699 preview groups and 485 unscored commitments.
The latter included 153 two-back pairs and 156 mixed pairs.

Strength and all four suit Tarots have verified unscored commitments.
They require an order that can represent every possible face change.
Seed 0 under The Fish verifies a concealed Ace wrapping to two without
another draw. The paired duplicate-sevens test now commits Strength.
Neither the original suits nor the physical order distinguish the encoded
results. The original suits are retained internally for hand sorting.

Death and The Hanged Man passed CI 52535743067 (4,897 passed and 1,618
deselected). Death copies right to left only when prior-play history is
known and clear for every possible target. The Hanged Man checks Glass
removal and callbacks for every possible target. Moving a card between a
back and the draw pile cannot change the public choices on its own.

All 15 targeted Tarots have verified choices under The House, The Fish,
The Wheel and The Mark. The local audit counted 2,602 visible groups and
replayed 2,326 unscored commitments across 120 scenarios.

The [held Tarot checks](docs/balatro/mechanics-coverage/HEADLESS_CARD_CHECKLIST.md)
now cover the 23 Boss names admitted by Play. Individual restrictions
still apply. On active Joker-free Verdant Leaf the local audit used 616
groups across all 15 Tarots. Debuffs persisted through restore and Play
and cleared at Boss defeat. CI 52537121085 verified a5150673.

The Hanged Man now supports Glass removal with the base Joker, Banner,
Abstract Joker, Blue Joker and Bull. The last four require their base
edition. Acquisition metadata must reproduce the scorer exactly. The
checks cover held, staged and offered use, paired hidden locations,
shatters, physical order, restore and subsequent Play. See CI 52539566481.
Keep unverified stateful scorers guarded. Glass Joker and Canio now use
the removal checks below.

Death followed by The Hanged Man preserves original identities and
Remaining membership when the copied Glass card, donor or both are
destroyed. The five pairs of Chips and Mult Jokers for Pair, Three of
a Kind, Two Pair, Straight and Flush survive removal and restore.
CI 52549542539 verified c977da9c (4,967 passed and 1,618 deselected).

The Hanged Man now preserves the 12 suit, rank and face scorers and
seven conditional or held effects listed in the [Tarot checklist](docs/balatro/mechanics-coverage/HEADLESS_CARD_CHECKLIST.md).
These bring verified Glass removal and snapshot coverage to 34 Joker
centers. This count is specific to The Hanged Man.

Resource and cash-out Jokers now preserve the four-discard baseline,
Juggler's extra hand slot, Drunkard's fifth discard and payouts for
Cloud 9, Golden Joker and To the Moon. CI 52551456958 verified 25865cc3 (5,019 passed and 1,618 deselected).
DNA, Midas Mask, Faceless Joker, 8 Ball, Diet Cola and Hallucination
trigger only on their own events. CI 52552738542 verified a19b1981 (5,026 passed and 1,618 deselected).

Before the two destruction callbacks, The Hanged Man could remove Glass
with 56 of the 58 Joker centers then admitted by ordinary Play. This count covers individual types. It does not certify
all combinations or all 150 Jokers.

- CI 52554599428 verified the first 45 (5,082 passed and 1,618 deselected).
- CI 52558089885 verified Green Joker, Flash Card and Runner (5,089 passed
  and 1,618 deselected). Earlier item-only records retain their format.
- Egg retains its sale value and Rocket its Boss upgrades. Gros Michel
  rolls only at round end. Campfire, Madness and Vampire retain X Mult.
  Castle and Mail-In Rebate use the saved round targets. Snapshots reject
  missing targets, invalid growth and inconsistent Joker state.
  CI 52561684870 verified 46187401 (5,110 passed and 1,618 deselected).

Local JSON round trips with Green Joker, Castle and Mail-In Rebate also
preserved three-discard saves. Only the fresh four-discard controls could
discard again. These were constructed tests without trained weights.

Glass Joker gains X0.75 once per shattered card. Canio gains X1 per
eligible destroyed face. Both grow after scoring on Play. The Hanged
Man applies growth at removal. Debuffed Jokers stay inert. Ordinary
Discard triggers neither. A played Glass six destroyed by Sixth Sense
counts once even if its Glass roll succeeds. Glass Joker requires an
unlocked offer and Canio comes from The Soul. At this checkpoint coverage reached
58 of 60 individual Joker types for this removal check, including
Canio. The ordinary shop checklist separately covers 59 of 150.
CI 52686719604 verified 8cce31e4 (5,138 passed and 1,618 deselected).

Held Tower now refreshes The Plant after changing the enhancement.
Every possible Stone ID is negative and none equals a face rank
(card.lua 365, 957-969 and blind.lua 624-630). No unkeyed value is
invented. All four suit Tarots preserve original and copied Glass faces
through removal and restore. CI 52687904359 verified 6574bc4e
(5,150 passed and 1,618 deselected).

Other enhancement Tarots can replace a concealed Stone under The Plant.
They offer identical unscored choices for concealed Queens and Tens,
reveal only the committed card and recheck the debuff after use.
CI 52688188364 verified 4d5a7336 (5,156 passed and 1,618 deselected).

The Hanged Man now supports Glass removal with all 60 individual
Joker types admitted for this check. Sixth Sense at seed 4 generates
Trance. Seance at seed 1004 generates Medium. Both rewards restore
with their center, price, capacity and discovery constraints. Saving
a reward does not enable an unsupported held action.
CI 52689592084 verified 95285967 (5,160 passed and 1,618 deselected).

The source selects a group by count, replaces abilities in place and
clears the selection (game.lua 534-549, card.lua 1097-1150 and 1564-1567).
The four facing Bosses check new cards on draw. Replacing an ability calls
the debuff check, without another draw (blind.lua 605-648, card.lua 365).

The pinned source allows hand selection by count and hides the hand preview
when a back is highlighted (cardarea.lua 113-180, card.lua 1564-1567).
During hand selection the deck menu offers Remaining and Full Deck
(functions/button_callbacks.lua 1408-1419, functions/UI_definitions.lua
3105-3125). Both views copy the card base and enhancement, with different
greying and count rules (functions/common_events.lua 2156-2180,
functions/UI_definitions.lua 3264-3296). Use these settled views
independently of any transient animation.

Do not assume the player saw the front during the flips. Event delays use
game speed while width changes use capped frame time (game.lua 2495-2509,
2622-2632, engine/moveable.lua 434-442, card.lua 4126-4141). For example,
at 4x and a steady 399 frames/s with a queue backlog large enough to process
each frame, three blocking delays can take 21 + 11 + 16 frames. Closing
a full-width card takes 50 frames. This timing example follows engine/event.lua 49-56 and 171-191.
It has not been observed live.

For the two-flip enhancement sequence at the pinned source,
cardarea.lua 38-42 sets wheel_flipped on a concealed hand draw. The first
flip reveals the card and clears that flag. The second hides it again
without restoring the flag (card.lua 1108, 1143-1148, 4113-4122).
The full collection still includes the card. The unplayed view counts
draw-pile cards and flagged cards, so it excludes this newly hidden
card (functions/UI_definitions.lua 513, 3264, 3295). Facing alone cannot
reconstruct that view. Keep unsupported Joker callbacks and automatic Charm entry unavailable.

Keep active-hand Judgement unavailable until every eligible Joker outcome
can resolve through acquisition and subsequent Play. Checking only the
seeded result would disclose private draw information through legality.

For later strategy work, use seed 0, one hand, no discards,
200 required, last Tarot Lovers and a held Fool. The production planner
played for 52. Forcing only The Fool first let the planner use Lovers
and clear with 316. This was a single constructed decision.

<details>
<summary>Earlier card mechanics checkpoints</summary>

The Tower's Stone lifecycle regressions verify deal order, draw, and discard
identity. With one Stone and no Jokers, Play is verified in Small/Big Blinds,
The Wall, and Violet Vessel. CI run 47797073949 logged 4,274 passed and
1,621 deselected.

The base Joker adds +4 Mult with a single Stone (CI run 47800066434,
4,275 passed and 1,621 deselected). Raised Fist skips the held Stone and
selects the next eligible card (CI run 47800703122, 4,276 passed and
1,621 deselected). Splash scores the kicker and the Stone once
(CI run 47803180536, 4,278 passed and 1,621 deselected). Photograph and
Scary Face respond to the scored face card while skipping the Stone
(CI run 47803900881, 4,280 passed and 1,621 deselected).

Even Steven, Fibonacci, Odd Todd, and Scholar ignore a Stone's underlying
rank (CI run 47811452257, 4,284 passed and 1,621 deselected).
Greedy, Lusty, Wrathful, and Gluttonous Joker ignore a Stone's underlying
suit (CI run 48252938897, 4,288 passed and 1,621 deselected).
The Psychic counts a Stone toward five cards, and The Flint halves the base
score before adding Stone's full bonus (CI run 48261413329, 4,290 passed and
1,621 deselected). The Needle verifies clear and loss with a Stone on its
only hand (CI run 48264158665, 4,292 passed and 1,621 deselected). The Water preserves zero discards after Stone scores and redraws
(CI run 48265665594, 4,293 passed and 1,621 deselected). The Eye and The Mouth apply their
hand-type restrictions to Stone-only High Card (CI run 48268155496,
4,295 passed and 1,621 deselected).

The Arm reduces High Card level before Stone
scores (CI 48274385215, 4,296 passed), and The Tooth charges $1 for the Stone
(CI 48274853811, 4,297 passed). Stone deal, draw, and discard now also pass
with inferred base-suit metadata (CI 48275911425, 4,298 passed). All three
runs deselected 1,621 tests. A played Stone survives blind clear and cash-out
in the permanent deck (CI run 48278230980, 4,299 passed and 1,621 deselected).
Snapshot recovery preserves Stone identity before cash-out (CI run
48288105869, 4,300 passed and 1,621 deselected). CI run 48302906377 logged
4,301 passed and 1,621 deselected for 8 Ball's Stone exclusion and the
corrected Tower rejection test. All four suit-debuff Blinds preserve Stone
scoring (CI 48308252076, 4,305 passed). The Plant now applies and clears the
correct debuff pattern for a Stone, including Pareidolia (CI 48308620263,
4,307 passed). Both runs deselected 1,621 tests. Single-Stone Play against The Plant with no Jokers passed
(CI 48311700398, 4,308 passed and 1,621 deselected). The Mark deals Stone face up
(CI 48313916595, 4,309 passed), The House hides it until Play
(CI 48314642993, 4,310 passed), and The Fish hides a redrawn Stone until
Play and reveals it before scoring (CI 48321911071, 4,311 passed). All three
runs deselected 1,621 tests. The Wheel, The Hook, The Manacle, The Pillar, and Verdant Leaf have
verified single-Stone Play cases (CI 48324903590, 4,317 passed and 1,621
deselected). The tactical Joker batch widened single-Stone support
(CI 48326198235, 4,324 passed and 1,622 deselected).
Multiple-Stone Play, DNA copying, and Mail-In Rebate's all-Stone fallback
passed CI run 48552465195 (4,325 passed and 1,622 deselected). Mixed-hand scoring also passed
(CI 48616563475, 4,326 passed and 1,622 deselected). Cryptid preserves Stone through copy creation and pack cleanup
(CI 48716673813, 4,327 passed and 1,622 deselected). Immolate removes a seeded Stone from the permanent deck
(CI 48718740423, 4,328 passed and 1,622 deselected). Steel and Gold replace Stone
on supported targets, and Glass does so on added cards (CI 48720025399,
4,331 passed and 1,622 deselected). The Plant scores a Stone with the base Joker (CI 48722479889, 4,332 passed
and 1,622 deselected). Splash scores Stone while a debuffed face contributes no Chips
(CI 48725433825, 4,333 passed and 1,622 deselected). Eight rank- and suit-scoring Joker regressions passed against The Plant
(CI 48727510256, 4,341 passed and 1,622 deselected). Raised Fist ignores
a held Stone and uses the lowest eligible card against The Plant
(CI 48729164562, 4,342 passed and 1,622 deselected).

Count-based Joker coverage against The Plant passed (CI 48730008393,
4,346 passed and 1,622 deselected). Standard Pack Stone offers conceal
their base face while retaining visible modifiers (CI 48730256910, 4,347
passed and 1,622 deselected). Plain Standard Pack Stone acquisition, snapshot
restore, and next-blind scoring passed (CI 48731917212, 4,359 passed and 1,622
deselected).
Face-scoring Joker coverage against The Plant passed (CI 48730396749,
4,350 passed and 1,622 deselected). Owned Stone observations also conceal
base identity (CI 48730638752, 4,351 passed and 1,622 deselected).

An open Mega Arcana pack supports The Tower on unedited, unsealed
targets in a supported deck. It checks conversion, pack cleanup, and
next-blind Play. A face-down discard is fully masked, including its
enhancement. The corrected discard evidence and open Arcana snapshot passed
CI 48734144919 (4,364 passed, 1,622 deselected). Owned Stone scoring with
Foil, Holographic, Polychrome, Gold Seal, and Red Seal passed CI 48734460426
(4,369 passed, 1,622 deselected). Purple and Blue Seal callbacks passed CI
48734601591 (4,371 passed, 1,622 deselected).
Standard Pack acquisition of unsealed Foil, Holographic, and Polychrome
Stone passed CI 48790386192 (4,374 passed, 1,622 deselected). Gold and Red
Seal Stone acquisition passed CI 48790488250 (4,376 passed, 1,622 deselected).
Blue and Purple Seal acquisition and callbacks passed CI 48790743319
(4,378 passed, 1,622 deselected). Mixed Foil/Red scoring and Foil/Gold
acquisition and restore passed CI 48790931872 (4,380 passed, 1,622 deselected).
The Tower preserves supported editions and seals through conversion, snapshot
restore, scoring, and payout (CI 48792667813, 4,382 passed, 1,622 deselected). Unsupported modifiers and unowned deck shapes remain guarded.
The next Stone interaction is its Joker pool gate. Vanilla checks for Stone
across permanent playing cards when building the pool, including when the
last Stone is removed or changed. The pool candidate re-evaluates that
condition for the deterministic PPO profile at generation and observation.
First acquisition, final loss, used-center suppression, exact Uncommon
resampling, and observation isolation passed CI 48793998627 (4,387 passed,
1,622 deselected). Duplicate suppression before shop slots are published passed CI
48794674597 (4,388 passed, 1,622 deselected). The extra-slot refill passed
CI 48794813033 (4,389 passed, 1,622 deselected). Stone Joker purchase and
scoring are separate lifecycle work.
Gold with Blue and Red Seals and Mime preserves held payouts before
interest when Planet capacity caps Blue Seal generation. CI 48796389267
logged 4,390 passed and 1,622 deselected. The Lucky candidate makes Bull read the scored
card payout buffer during the same hand. Seeded coverage exercises a Red
Seal retrigger that pays Lucky money and adds Mult before Joker scoring.
The same canonical pool owner now evaluates the equivalent Lucky Cat and
Steel Joker gates. CI checks first acquisition, final replacement, and
exact base cost. These gates affect generation eligibility.
Independent regressions cover Steel with Mime and Raised Fist, and Bonus
and Mult retriggers and replacement. Glass now has a bounded original-card
candidate for sixes. Justice can create those cards and the existing
permanent-six removal authority owns their shatter, snapshot restore, and
cash-out reshuffle. A Pillar regression checks survivor debuff history.
The next Glass candidate records removed originals by rank and suit in the
retained creation order, and permits all original Glass ranks in an exact
deck. Seeded Justice coverage shatters an original Nine while preserving
its identical added copy. Two original Glass Eights can shatter during
one hand without losing survivor order at cash-out. Pillar retains the
debuff history of surviving cards, and a simultaneous Sixth Sense and
Glass shatter removes the card once while preserving both RNG effects.
Snapshot restore accepts existing six-only history and rejects conflicting
old and new histories.
The Stone Joker fixture correction passed CI 48801928307 with 4,401
passed and 1,622 deselected. That run also verified Bonus and Mult
replacement and retriggers, Steel held order, and Bull?s Lucky payouts.
Original-card CI 48803010198 logged 2 failed, 4,403 passed, and 1,622
deselected. Its two deal tests expected original Glass to be rejected.
The repair preserves unsupported rank mutation and permanent bonus guards,
and verifies The Plant can disable an original Glass card without consuming
the shatter RNG stream. The repaired suite passed CI 48816823129 with
4,406 passed and 1,622 deselected. Enhancements is complete within the
admitted Red/White mechanics boundary.
A Gold-sealed original and its DNA copy pay independently before shatter
(CI 48817316191, 4,407 passed, 1,622 deselected). Purple Glass discard
resampling and Blue Seal selecting the final Pair's Planet after a Glass
shatter passed CI 48817872005 (4,409 passed, 1,622 deselected).
Seal snapshots preserve generated Tarot and exact Planet inventory. CI
48820440301 logged 4,411 passed and 1,622 deselected, covering duplicate
Planet use, pool suppression, restored Hermit use, and invalid discovery
or capacity. This closes the admitted Seals lifecycle.
The active Editions candidate covers the base Joker with Foil, Holographic,
or Polychrome. It verifies seeded normal shop generation and edition Tags,
purchase price, scoring, cash-out, and the inventory-only sale inverse.
Shop CI 48828254075 logged 1 failed, 4,413 passed, and 1,622 deselected.
The failing fixture still expected Foil base Joker acquisition to fail.
The replacement asserts that an unowned edited Joker remains unavailable.
Shop and Buffoon acquisition, scoring, sale, and Madness destruction of
non-capacity base Joker editions passed CI 48850488492 (4,416 passed and
1,622 deselected). The Negative
base Joker candidate grants a slot at acquisition and releases it on
sale or destruction. A full five-Joker shop can admit its sixth Joker
with Negative, while the current action and observation schema keeps a
seventh Joker unavailable. Separate regressions cover a full-board
Buffoon selection, scoring without an edition bonus, and capacity release
on Madness destruction. Clearance Sale reprices an already-owned edited
base Joker and updates its sell value without changing its slot grant.
Latest Negative CI 48851773982 logged 2 failed, 4,419 passed, and 1,622
deselected. The repair keeps edition ownership specific to the base Joker
center and retains rejection coverage for unsupported Joker destruction.
The repair and capacity tests passed CI 48856318609 (4,421 passed and
1,622 deselected).
Ankh now copies non-capacity editions from an admitted base Joker and
clears Negative on the copy while retaining the original's slot grant.
The edited base Joker snapshot candidate preserves pricing, edition,
capacity, debuff status, and both Joker orders. Its lifecycle test
restores after shop acquisition and then scores and sells the Joker.
The copy and snapshot suite passed CI 48856976184 (4,424 passed and
1,622 deselected).
The Ectoplasm candidate carries the cumulative hand-size penalty into
blind start and cash-out. Round-start shuffle accepts a retained deck
only after it is proven complete. Selling the resulting Negative base
Joker releases the Joker slot and keeps the permanent hand penalty.
CI 48857704742 logged 4,426 passed and 1,622 deselected.
The final verified Editions checkpoint gives held and immediate Wheel of Fortune
one canonical owner. It rolls the 1-in-4 chance, selects an editionless
base Joker on success in physical order, then rolls the guaranteed
non-Negative edition using the same keyed stream. It preserves price
and sale semantics and rejects any inexact candidate pool before RNG.
Negative playing-card offers remain excluded. Section 7 covers
Perkeo and Negative consumables. Other unsupported edited outcomes
remain guarded.
Immediate single-card uses of The Lovers, The Empress, The Hierophant,
and The Magician passed deterministic CI. The Lovers regression covers
a restored Mega pack after The Tower. Two-card selections, held use,
and normal episode entry into Arcana remain open.

Single-card suit conversion, Strength rank advancement, and guarded
Hanged Man removal in open Arcana packs passed deterministic CI. The
suite covers same-suit picks, Ace wrap, retained card identity, and
removal while an identical copy survives.

Paid Normal, Jumbo, and Mega Arcana entry after ordinary cash-out passed
CI. The suite verifies priced and Coupon offers, temporary hand draw and
return, legal picks and skips, observations, snapshots, and a complete PPO
rollout through paid entry. Paid picks that would leave an unsupported
next-blind deck composition stay unavailable. Boss cash-out shops and paid
Hallucination callbacks remain outside this checkpoint.

The Magician, The Empress, and The Hierophant now expose two-card immediate
choices in the public mask. CI verified atomic application, one use and pick,
unchanged RNG, action ordering and snapshot replay. Action schema v6 preserves
the first 140 indices and adds 1,155 pair choices. Older PPO checkpoints require
migration or retraining before they can use v6.

Two-card Strength passed CI for open Arcana. It advances both eligible
targets, including Ace wrap, with one pick and one usage event. Paid
picks that exceed the supported next-blind deck composition remain guarded.

Hanged Man removes only selected physical cards. Glass is supported on
exact decks without Jokers or with the verified base Joker. Unowned callbacks and paid outcomes outside
exact next-blind support stay guarded.

Death's ordered two-card copy and suit conversion on up to three eligible
cards passed CI at the pack transition. Two-card suit actions are in the
public mask. Death preserves physical identity and original suit ordering.
Unsupported card history and paid next-blind deck outcomes stay guarded.

Public three-card suit targeting passed CI (48989187625, 4,475 passed,
1,622 deselected). The staged choice advances through ordered highlights
and commits one pick after the third card. Action v7 and observation v16
append 27 actions and three features while preserving existing indices.
Earlier PPO checkpoints need migration or retraining before use.

Every targeted Tarot has a verified ordinary-hand execution path within
its current guards. CI verified rank and suit changes, Death, and Hanged
Man when the result preserves exact base-deck authority, including eligible
playing-card copies. The planner receives only executable visible targets.
Arbitrary changes to original-card composition remain unavailable in the
episode path until Play, Discard, dealing, and Boss lifecycles own them.

The active Tarot audit covers remaining held contexts. Held Lovers passed CI
in The Wall and Violet Vessel (48993721330), and in The Water and The Manacle
(48993928414). The Needle, The Flint, The Tooth, The Psychic, The Eye,
The Mouth, The Arm, The Hook and The Mark passed after restoring the
existing Needle Play diagnostics (49065035991). The new tests cover exact
resources, hand restrictions, forced discards and visibility.

The Fish, The Wheel, and The House mixed-facing redraws passed CI
(49065064056). The visible targets and resulting redraw agree with the
existing Boss transitions. Held Lovers, Tower, and Hierophant now have
CI evidence across all four suit Bosses (49065372737), including planner
projection, retained debuffs and next-Play scoring. Bounded suit Boss deck
changes and Hanged Man copy destruction passed CI (49065600735).
Tarot enhancement replacement now clears the affected card's prior Ante
history, including active Pillar debuff authority (CI 49065887686). The
Plant's face-debuff changes passed (49065996231), and bounded held
Strength, suit changes, and Death passed in The Pillar (49066215610).
The Pillar's retained copy removal and subsequent Play passed CI
(49066378295). Held economy Tarot in Arcana passed (49066731363), followed
by Fool, Emperor, High Priestess, Judgement, and Wheel (49066976328).
Single-card held Arcana passed CI (49067290935). Staged two- and
three-card targeting, original Hanged Man removals in ordinary blinds and
paid Arcana, and the following suit-Boss deal passed after correcting
stale test expectations (49112338752). At that checkpoint, action v9 had 1,416 slots
and observation v17 had 3,462 features. Original Hanged Man removals passed across admitted Bosses
(49112470313, 49112552708, 49112712216). Retained-copy changes into Boss
deals and conversions after earlier original removals passed
(49112952041, 49113184761). Tactical Hermit and Temperance passed
(49113466783). Original Strength in an ordinary hand now retains its
creation identity, survives restore and removal, and deals into The Plant
and The Pillar (CI 49983240755). Original suit and Death changes,
active Boss conversions, paid and free Arcana originals, and held no-target
Tarot in other packs passed CI 49985585464. The updated seeded replay now
reaches The Flint after clearing the Big Blind (2fc4b7ce).

Held targeting in Ethereal passed CI 49985975853 (4,580 passed and
1,622 deselected). Reapplying an enhancement clears observed Ante play
history, including The Pillar's owned debuff (CI 49986213889).

The tactical planner filters mixed hidden groups before simulation
(CI 49987423708, 4,585 passed). Temperance payouts survive Ethereal,
Standard and Buffoon exit (49988274376, 4,588 passed). All 15 targeted
Tarots now have Ethereal tests that compare the permanent card order
through pack exit (49988578741, 4,599 passed). Each run deselected 1,622.

Charm skip and free Mega Arcana entry with an explicitly known variant passed
CI (48992886957). This verifies discovery, blind progression, pack restore,
and cleanup. The strategic skip mask still requires a source for the unkeyed
variant before automatic Charm entry can be admitted.
Tower now has coverage from explicit Charm entry through the next deal.
The agent can also acquire a Stone in a Standard Pack.
Sigil and Ouija now have verified Stone regressions covering physical base
changes without exposing the base face to the agent. Vampire projections
with a hidden Stone face fail closed. Vampire reveals the retained face in
the authoritative transition (CI 48731394374). Familiar, Grim, and Incantation
permanently remove a selected Stone (CI 48731124464). Public deck sorting
uses visible Stone modifiers (CI 48731472497). The Mega Arcana snapshot candidate
preserves a Tower-created Stone between picks. Standalone Boss work remains deferred.
For multiple Stones, vanilla's get_X_same stores groups under the returned
rank ID and enumerates only positive slots. The other inspected direct ID
consumers compare against normal ranks, check effective face status, or label
a five-card Royal Flush before Stone scoring. First-shop Buffoon and Meteor
read the unkeyed RNG for pack art variants. Their existing owners require the
variant as input. Charm also uses the unkeyed RNG and its pack entry is
guarded. Keep exact live variants separate from fixed PPO profile inputs
and continue auditing other unkeyed consumers. Held Tower under The Plant
has an exact face test regardless of the random negative ID. Higher
stakes and training remain on hold.

The Mark and The Plant share effective face detection, including
Pareidolia. Rank-sensitive scoring owners now exclude the underlying
Stone rank. CI run `47789066992` logged 4,269 passed and 1,621 deselected.

</details>

<details>
<summary>Earlier verified mechanics checkpoints</summary>

Baron and Shoot the Moon now use effective rank for held cards and
retriggers. A Stone's retained base rank does not activate either Joker.
Vanilla Stone get_id draws a negative value from global Lua RNG. The
headless comparison owner must preserve effective behavior within its
admitted boundary. CI run `47786811600` logged 4,260 passed and 1,621 deselected.

The Chariot and The Devil apply Steel and Gold to supported targets.
Justice applies Glass to added cards covered by the existing removal
owner. Original-card Justice and Tower checks followed later.
CI run `47772460840` logged 4,259 passed and 1,621 deselected.

Action v5 supports targeted Omen Globe picks in all five Arcana positions.
Both picks share Aura, Cryptid, and the seal Spectral effects.
CI run `47754086825` logged 4,256 passed and 1,621 deselected.

Supported untargeted Omen Globe Spectrals now share their existing effect
owners in Mega Arcana. Both pick states and hand return are verified.
CI run `47746696068` logged 4,250 passed and 1,621 deselected.

Arcana Soul shares the guarded Legendary acquisition path on either pick.
CI run `47745404459` logged 4,248 passed and 1,621 deselected.

Arcana Judgement acquires supported seeded Jokers with a vacant slot on
either pick. CI run `47737933458` logged 4,246 passed and 1,621 deselected.

The Fool, The Emperor, and The High Priestess now use free held capacity
from Arcana picks. Random generation excludes visible pack offers, and
The Fool retains its forced-key behavior.
CI run `47734089147` logged 4,244 passed and 1,621 deselected.

The Hermit and Temperance share the held economy effects and Tarot history.
Both picks and the temporary hand return are verified.
CI run `47731830790` logged 4,241 passed and 1,621 deselected.

Observation v15 exposes ordered Mega Arcana offers and remaining picks,
including The Soul and Omen Globe Spectrals. CI run `47678902711`
logged 4,240 passed and 1,621 deselected.

Mega Arcana generation is verified for five seeded offers, including
held-card suppression, The Soul, and Omen Globe.
CI run `47651468856` logged 4,237 passed and 1,621 deselected.

Meteor's center resolver accepts either authoritative variant. Vanilla
draws the variant with global Lua math.random(1,2), outside the keyed
headless streams. CI run `47650477900` logged 4,233 passed and 1,621 deselected.

Immediate Planet and Black Hole picks are verified through the pack engine.
A Planet updates Constellation and Planet history. Black Hole preserves
both. Both picks preserve held inventory.
CI run `47639198117` logged 4,226 passed and 1,621 deselected.

Observation v14 exposes ordered Mega Celestial offers and remaining picks,
including Black Hole. It requires a v14-compatible policy.
CI run `47638265410` logged 4,225 passed and 1,621 deselected.

Mega Celestial generation is verified for five ordered offers, including
Telescope, duplicate suppression, and the Black Hole roll.
CI run `47629952865` logged 4,221 passed and 1,621 deselected.

Action v4 adds visible targets for Aura, Cryptid, Talisman, Deja Vu,
Trance, and Medium. The original action indices are retained. The new
action width requires a v4-compatible policy.
CI run `47628719051` logged 4,216 passed and 1,621 deselected.

Ethereal opens the guarded fixed normal Spectral Pack. Entry, observation,
serialization, skip, and supported untargeted picks are verified.
CI run `47627495452` logged 4,208 passed and 1,621 deselected.

Ankh's seeded copy of a supported unedited Joker and destruction of other
non-Eternal Jokers are verified. CI run `47624929595` logged 4,206 passed and 1,621 deselected.

Hex's seeded Polychrome edition, pricing, and supported Joker destruction
are verified. It preserves Eternal Jokers and restores removed pool entries.
CI run `47621494629` logged 4,204 passed and 1,621 deselected.

Ectoplasm's seeded Negative edition, repricing, slot gain, and escalating
hand-size penalty are verified within supported capacity and Joker bounds.
CI run `47613899012` logged 4,202 passed and 1,621 deselected.

Sigil and Ouija convert the temporary hand while retaining original suit
and creation order. Ouija reduces the next deal's hand size.
CI run `47612300806` logged 4,200 passed and 1,621 deselected.

Familiar, Grim, and Incantation now share seeded destruction and
enhanced-card creation. The new cards retain their creation order
and support the next deal. CI run `47610103932` logged 4,197 passed and 1,621 deselected.

Immolate's seeded removal and $20 reward are verified, including a short
hand and the next deal from the resulting permanent deck.
CI run `47609165432` logged 4,193 passed and 1,621 deselected.

Cryptid's immediate effect is verified for bounded supported card variants.
It adds two distinct permanent copies and returns them with the pack hand.
CI run `47607311369` logged 4,191 passed and 1,621 deselected.

Aura's immediate effect is verified. It uses the unsuffixed aura stream
to add Foil, Holographic, or Polychrome to one visible editionless card.
CI run `47556878844` logged 4,189 passed and 1,621 deselected.

Talisman, Deja Vu, Trance, and Medium apply or replace a seal on one
visible owned card. The seal persists when the card returns to the deck.
CI run `47552461565` logged 4,185 passed and 1,621 deselected.

The Soul's Legendary pool and RNG streams are verified. Unedited Triboulet
is the admitted acquisition, and other Legendary outcomes remain guarded.
CI run `47530396024` logged 4,175 passed and 1,621 deselected.

Pack and held Wraith now share the verified Rare Joker effect. Pack use
resets cash, records Spectral use, and keeps held inventory intact.
CI run `47519461801` logged 4,173 passed and 1,621 deselected.

Black Hole's immediate effect is verified. It levels all 12 poker hands
and records Spectral use and discovery while preserving held inventory and
Tarot/Planet history. CI run `47518356039` logged 4,170 passed and 1,621 deselected.

Observation v13 exposes the temporary hand and both ordered Spectral
offers, including the Soul and Black Hole. The two new features require
a v13-compatible model. CI run `47515057927` logged 4,168 passed and 1,621 deselected.

The temporary hand draw and return are verified for a retained pre-blind
physical deck. Round-end cleanup now prepends returned cards in vanilla
order. CI run `47513684309` logged 4,162 passed and 1,621 deselected.

The fixed two-offer Spectral Pack generator is verified. It suppresses
occupied identities, rolls Soul then Black Hole on the shared rare stream,
and falls back to the seeded regular pool. CI run `47509396763` logged 4,159 passed and 1,621 deselected.

Wraith is verified for held shop use. It forces the Rare pool, uses its
center and edition streams, and settles cash to zero after acquisition.
It records Spectral usage and preserves last Tarot or Planet history.
Unsupported generated Jokers or editions remain unavailable.
CI run `47507033753` logged 4,155 passed and 1,621 deselected.

Judgement is verified for held shop use. It generates one free Joker with
the seeded Judgement rarity, identity, and edition streams and skips the
shop sticker roll. Discovery, duplicate suppression, and acquisition
callbacks use the shared owners. Full inventory and unsupported results
stay outside the action mask.
CI run `47497907278` logged 4,148 passed and 1,621 deselected.

The Emperor and The High Priestess are verified for held shop use. Each
generates up to two cards through its own Tarot or Planet stream, subject
to inventory room after use. The used center stays suppressed through the
draws and is restored after settlement.
CI run `47495798744` logged 4,144 passed and 1,621 deselected.

The Fool is verified for held shop use. It copies the previous Tarot or
Planet by center key into the freed slot without a draw and can create a
duplicate. The consumed Fool becomes the last-used card, blocking another
Fool until a new target is recorded. CI run `47494092124` logged 4,140
passed and 1,621 deselected.

The Hermit and Temperance are verified for held shop use. The Hermit gains
up to $20 from the current balance. Temperance pays authoritative Joker
sell costs up to $50. The shared use path records history, synchronizes
Fortune Teller's retained count, and restores the consumed center.
CI run `47492527834` logged 4,135 passed and 1,621 deselected.

Lucky is verified for Standard Pack acquisition and independent seeded
Mult and cash rolls on each scoring trigger. Debuffed cards consume
neither stream. Mult resolves before card editions and cash uses the
post-scoring settlement path. Lucky Cat and probability modifiers remain
outside the admitted surface. CI run `47490593912` logged 4,128 passed and
1,621 deselected.

Added Glass cards from Standard Packs score Ãƒâ€”2 per trigger and roll on the
seeded `glass` stream once per active scoring card. A break removes the
authoritative object from the played pile and permanent deck. Non-scoring
and debuffed cards do not roll. Original-deck Glass conversion remains
unavailable. CI run `47467967518` logged 4,125 passed and 1,621 deselected.

The evaluator preserves each Stone card's played position in scoring order.
The deterministic single-Stone regression covers rank comparison, chip
bonus, edition order, and debuff suppression. Stone acquisition remains
held. CI run `47466065942` logged 4,120 passed and 1,621 deselected.

Wild is verified for Standard Pack picks, flush classification, suited
Joker scoring, and all four suit-debuff Bosses. Debuffed Wild cards use
their underlying suit for flush detection. DNA and Sixth Sense preserve
the exact copy and removal outcomes.
CI run `47463599246` logged 4,119 passed and 1,621 deselected.

Purple Seal is verified for Standard Pack picks, voluntary and Hook
discards, debuff suppression, and capacity reservations. Both discard paths
use the canonical Tarot identity stream shared with 8 Ball. Held-consumable
snapshots remain outside the admitted paths.
CI run `47405636285` logged 4,111 passed and 1,621 deselected.

Blue Seal is verified for Standard Pack picks, ordinary and Boss cash-out,
and shop use of the forced-key Planet. Active held seals and Mime
retriggers fill available consumable slots without an identity RNG draw.
The existing held-consumable snapshot limit still applies.
CI run `47401300215` logged 4,106 passed and 1,621 deselected.

Gold Seal is verified for Standard Pack acquisition and pays $3 per scored
trigger. Debuffed and non-scoring cards pay nothing. The queued payment
settles after hand scoring and before cash-out interest.
CI run `47392309513` logged 4,099 passed and 1,621 deselected.

Red Seal is verified for Standard Pack acquisition, played-card edition
retriggers, held Steel and Gold effects, Boss debuffs, and deck lifecycle.
DNA preserves the seal when copying a card. CI run `47388567408` logged
4,095 passed and 1,621 deselected.

Steel is verified for unsealed Standard Pack picks, deal and redraw, and
held-card scoring in hand order, including Raised Fist and Boss debuffs.
DNA copies the enhancement and Sixth Sense removes the original six.
CI run `47377274443` logged 4,091 passed and 1,621 deselected.

Playing-card Polychrome is verified for unsealed Standard Pack picks,
headless deal and play, Boss debuffs, DNA, and Sixth Sense. The scorer
applies Ãƒâ€”1.5 on each valid scoring trigger before later additive effects.
CI run `47371546186` logged 4,087 passed and 1,621 deselected.

Foil and Holographic playing cards are verified for unsealed Standard Pack
picks with admitted enhancements, headless deal and play, and Boss debuffs.
The scorer applies +50 chips or +10 Mult per scoring trigger. DNA copies
the edition and Sixth Sense still removes the original played six.
CI run `47357869124` logged 4,083 passed and 1,621 deselected.

Bonus and Mult are verified for unsealed, unedited Standard Pack picks and
headless deal and play. They add 30 chips or 4 Mult when scored and are
suppressed on Boss-debuffed cards. DNA and Sixth Sense preserve the copy and
removal outcomes. CI run `47353059031` logged 4,075 passed and 1,621 deselected.

Standard Tag opens the fixed free Mega Standard Pack. Each copy offers five
cards and two picks, and Double copies open sequentially. Supported Base
and Gold picks enter the draw pile and permanent deck in creation order.
Snapshots preserve the open pack and remaining picks. See Section 7 for
subsequent Hallucination and Hologram checks on supported pack paths.
CI run `47309364340` logged 4,067 passed and 1,621 deselected.

Observation v12 appends five ordered face-up Standard Pack card slots to
the v11 prefix (3,443 features). Action v3 appends the fifth pack pick at
index 29 without shifting earlier actions. CI run `47296916872` logged
4,066 passed and 1,621 deselected.

Mega Standard offer generation is verified for Red Deck / White Stake.
It produces five seeded Base or Enhanced cards with rank, suit, edition,
and seal, using the voucher-adjusted edition rate and excluding Negative.
CI run `47294935467` logged 4,065 passed and 1,621 deselected.

The remaining pack Tag entry audit found:

- Standard opens fixed `p_standard_mega_1` with five playing cards and two
  picks. Seeded generation and guarded entry are verified.
- Ethereal opens fixed `p_spectral_normal_1` with two Spectrals and one pick.
  Guarded headless entry, observation, skips, and targeted and untargeted picks are verified.
- Charm and Meteor open five-offer, two-pick Mega Arcana and Mega Celestial
  Packs. Both choose the center variant with unkeyed `math.random(1,2)`.
  Exact center discovery requires variant authority as well as family support.

Buffoon Tag opens the fixed free Mega Buffoon Pack at the next blind choice.
Each pack shows four Jokers and allows two picks through the existing
acquisition guards. Double copies open sequentially. Snapshots support the
generated pack before acquisition subject to the existing owned-Joker limit.
CI run `47275281292` logged 4,063 passed and 1,621 deselected.

Observation v11 extends the v10 prefix from 3,357 to 3,373 features with
the two additional Mega Buffoon Joker slots. Existing action indices are
unchanged. CI run `47273516642` logged 4,062 passed and 1,621 deselected.

Orbital target generation requires recorded runtime hand order. Vanilla
builds the visible-hand pool with Lua `pairs` and caches a draw from the
shared `orbital` stream by Ante and blind type when building the blind-choice
UI, even for choices without an Orbital Tag. A run seed alone does not
establish the pool order. The retained-target path remains verified and
unknown targets stay outside the action mask.

Foil, Holographic, Polychrome, and Negative Tag offers are verified. Each
copy applies to an eligible unedited Joker, including a forced-rarity
offer, and makes it free at the shop. Copies wait through ineligible
offers and survive rerolls. Edition purchases remain guarded.
CI run `47262358576` logged 4,061 passed and 1,621 deselected.

Uncommon and Rare Tags are verified. They replace main-shop slots in Tag
order, use forced-rarity Joker streams, and set purchase price to zero while
retaining the original price for sell value. Unused copies persist through
rerolls, and the empty-pool Joker fallback retains its Common rarity.
CI run `46923611813` logged 4,056 passed and 1,621 deselected.

Top-up Tag is verified. Each copy generates up to two Common Jokers directly
into vacant slots using the Top-up streams and canonical acquisition callbacks.
A full inventory consumes no Joker RNG. Unsupported generated combinations
stay outside the action mask. CI run `46399228032` logged 4,053 passed and
1,621 deselected.

Boss Tag is verified for Small and Big skips. Each copy rerolls for free
through the canonical Boss stream, retains previous usage counts, and sets
the rerolled flag. The public Boss choice is updated when it is selected.
CI run `46391597223` logged 4,051 passed and 1,621 deselected.

Observation v24 and action v14 address 32 total Voucher slots. The older
v10 observation and v2 action supported two extras. Extra offers follow
the ordinary Voucher and precede Coupon. CI run `46386581960` logged
4,047 passed and 1,621 deselected for that earlier extension.

Voucher Tag's generation owner is verified. It uses `Voucher_fromtag` and
its resample nodes, suppresses visible offers in their original pool positions,
and appends the selected Voucher at canonical pricing. All-ineligible
fallback remains fail-closed. That first version exposed one Voucher slot.
CI run `46378336938` logged 4,046 passed and 1,621 deselected.

Coupon is verified. One copy per shop makes the original main offers and
Boosters free. Vouchers retain their price. Rerolls replace the free main
offers and preserve the free Boosters. CI run `46376690568` logged 4,045
passed and 1,621 deselected after preserving the seeded Droll lifecycle fixture.

D6 is verified. One copy activates per shop, starting rerolls at $0 and
then advancing by $1. Reroll Vouchers can lower the displayed price without
resetting the D6 counter. Later shops return to persistent pricing when
no copy remains. CI run `46372622347` logged 4,043 passed and 1,621 deselected.

Orbital's retained-target effect is verified. Each copy adds three levels
to the same displayed hand without drawing RNG at skip time. Generated
offers stay unavailable until vanilla's Lua `pairs(G.GAME.hands)` ordering
and cached per-Ante, per-blind `orbital` stream can be reproduced exactly.
CI run `46364374317` logged 4,041 passed and 1,621 deselected.

Juggle Tag is verified for ordinary skips. Each copy adds three cards of
capacity for the next played blind and expires on round cleanup. Stacks
beyond the current hand representation are unavailable. Pending count is
exposed in backend info and observation v24. CI run `46362529124` logged 4,039 passed and
1,621 deselected after tightening the phase guard and updating fixtures.

Observation v9 has 3,341 features. It preserves the v8 feature prefix and
adds pending Investment count and the offered Speed, Handy, or Garbage
payout with a presence flag. Saved v8 policies require their original schema.
CI run `46358421425` logged 4,037 passed and 1,621 deselected.

Investment Tag is verified for Small and Big skips. Copies persist across
ordinary rounds and pay $25 each at Boss cash-out without increasing that
cash-out's interest. Pending Investment count is available in backend info.
CI run `46357022057` logged 4,036 passed and 1,621 deselected.

Double Tag acquisition is verified. It adds one pending tag, keeps existing
Double Tags, and survives snapshot restore until a supported payout consumes it.
CI run `46340643285` logged 4,033 passed and 1,621 deselected.

Big-to-Boss skips are verified for Economy, Speed, Handy, and Garbage.
The transition reuses the retained Boss choice without consuming RNG.
CI run `46287591436` logged 4,032 passed and 1,621 deselected.

Handy and Garbage are verified for Small Blind. New runs count committed
Plays and unused discards at successful rounds. Older snapshots with missing
history keep the corresponding payout unavailable. CI run `46285181148`
logged 4,028 passed and 1,621 deselected.

The mechanics branch bootstrap CI run `46271497600` logged 4,020 passed
and 1,621 deselected.

Speed Tag Small Blind payout is verified. It pays $5 per skip including
the current one, with the same payout for each pending Double copy.
Run `46284288391` logged 4,023 passed and 1,621 deselected after the two
seeded lifecycle fixtures were kept on their original decision paths.

</details>

</details>

## Held work

- Meteor and Charm require the observed unkeyed variant for each opening.
  Keep additional Boss and unverified phase interactions guarded.

- The [Spectral checklist](docs/balatro/mechanics-coverage/HEADLESS_CARD_CHECKLIST.md#spectrals) tracks
  edition and removal limits. Rare and Legendary editions have seeded coverage.
  Held Wraith requires exact outcomes for every eligible reward. Unverified Boss interactions remain guarded.

- Automatic Charm entry requires the unkeyed pack variant. Keep both
  explicit variants available. Active-hand Judgement needs every eligible
  Joker outcome to be playable without revealing a private draw. Keep
  unverified Boss timing guarded. Fortune Teller restore is covered.

- Stone acquisition needs exact coverage for vanilla's unkeyed random
  negative IDs in rank comparisons between Stone cards, along with Boss
  face checks, card callbacks, and standard-offer identity visibility.

- Orbital stays unavailable without a recorded target or observed Lua hand order.
- Money Tree live parity remains on hold.
- Training remains paused. If training is explicitly resumed for a short
  comparison, use eight batches per setup.
- The old Ante 8 promotion and PPO study records are available in Git history.
  The [PPO evidence fixtures](docs/balatro/ppo-training-and-evaluation/)
  include the inputs used by regression tests and the reports whose hashes
  are required by Boss analysis. Older study outputs remain at `f48c5dad`.
