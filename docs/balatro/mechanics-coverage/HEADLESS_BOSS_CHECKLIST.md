# Headless Boss mechanics checklist

[Back to mechanics coverage](HEADLESS_MECHANICS_CHECKLIST.md)

This checklist tracks Red Deck / White Stake. Checked subentries record
specific CI evidence. Each Boss's main checkbox covers the full lifecycle,
including entry from a legal pool, score requirement and active state,
Play and Discard legality, defeat or loss, disable and cleanup, and
cash-out or next-blind restore. For every Boss, resolve its specific
checks below with a triggering case and a non-triggering or disabled
case. Where a Boss hides information or uses RNG, verify public
observation and the exact seeded result.

**28/28 baseline lifecycles verified.** [CI 52995755408](https://github.com/LeafStardust/game-ai-framework/actions/runs/52995755408)
covers [seeded entry, restore, loss and forced victory](../../../tests/balatro/test_balatro_env_r4_boss_lifecycle_matrix.py)
with each Boss active and disabled. Regular wins reach the next shop.
Showdowns reach the Ante 8 victory boundary. The main boxes below also
require the named effects and their exceptions.

**28/28 named lifecycle cases verified within scope.** [CI 53118328036](https://github.com/LeafStardust/game-ai-framework/actions/runs/53118328036)
covers the matrix above and the [restored Pillar route](../../../tests/balatro/test_balatro_env_ppo_backend_collector.py).
The boxes cover the named behaviors and their tested controls. They do
not establish every Joker combination or policy strength.

- The four suit Bosses share debuff checks for Wild, Stone, a new DNA
  copy, held Tarot changes, disable, and next-Ante cleanup.
- Facing tests compare the physical and public hands after Play, Discard,
  restore and disable. Hidden earlier discards stay hidden.
- Resource tests check one-time restoration. The Water blocks tactical
  Discard at zero. Tactical actions are internal to blind settlement.
- The Ox uses an authoritative target. Unknown hand ordering stays unavailable.
  Gold Seal checks distinguish reset or charge from payout. The Tooth counts
  kickers. Invalid selections never reach its payment callback.
- Crimson Heart permits the base Joker, the ten static hand-pattern Jokers
  and Green Joker in active Play. Other rosters still fail closed. Verdant
  Leaf allows only sales with an exact inverse. Amber Acorn hides positions.

## Regular Bosses

- [x] **The Arm**. Level loss timing, level-one floor, rejected hands, and resulting Chips and Mult.
  - [x] Reduces High Card level before adding the Stone bonus.
  - [x] Reject invalid selections without spending RNG. Discard, disable and
    enter the next Small Blind without losing another level (CI 53116387174).
- [x] **The Club**. Club debuff eligibility, Wild and Stone, cards added or changed while active, and restoration.
  - [x] Suit debuffs skip Stone, which retains its scoring bonus.
- [x] **The Eye**. Each accepted hand type recorded once, repeats rejected, and history inert on disable and cleared on exit.
  - [x] Stone-only High Card scores once and repeats score zero.
- [x] **The Fish**. Face-down draws after Play versus Discard, hidden observation, reveal timing, and disabled draws.
  - [x] Redrawn Stone stays hidden until played, then reveals and scores.
  - [x] The Mark into The Fish on seed 15. The Fish, House, Mark and Wheel accept observed face-down cards retained in both deck views and recompute facing on draw.
- [x] **The Flint**. Base Chips and Mult halving and rounding before all card and Joker effects.
  - [x] Halve the base score before the Stone bonus.
- [x] **The Goad**. Spade debuff eligibility, Wild and Stone, cards added or changed while active, and restoration.
  - [x] Suit debuffs skip Stone, which retains its scoring bonus.
- [x] **The Head**. Heart debuff eligibility, Wild and Stone, cards added or changed while active, and restoration.
  - [x] Suit debuffs skip Stone, which retains its scoring bonus.
- [x] **The Hook**. Seeded forced-card selection, short hand, discard callbacks and refill without charging a voluntary discard.
  - [x] Stone in the seeded fixture. Forced discard and refill.
- [x] **The House**. Initial hand concealed, later draws distinguished, and reveal on play or disable.
  - [x] Opening Stone stays hidden until played, then reveals and scores.
- [x] **The Manacle**. Capacity reduction, modifiers and bounds, refill and early disable, then restoration once.
  - [x] Stone in the seeded fixture. Reduced capacity and restoration.
- [x] **The Mark**. Effective face checks including Pareidolia and Stone, redraws, and hidden observation.
  - [x] A Stone with a face rank is dealt face up and scores normally.
  - [x] Stone stays face up after Play and Discard redraws without Pareidolia.
  - [x] Check Pareidolia and hidden observations on redraw.
- [x] **The Mouth**. First accepted hand sets the lock, other types score zero, then disable enforcement and clear history on exit.
  - [x] Stone-only High Card sets the lock when accepted and scores zero under a Pair lock.
- [x] **The Needle**. One available hand, win or loss threshold, modifiers and restored allowance.
  - [x] Clear or lose on the one available hand.
- [x] **The Ox**. Most-played hand target and tie resolution, cash reset timing relative to payouts, and debt.
  - [x] Stone in the seeded fixture. Cash reset for the tracked hand.
- [x] **The Pillar**. This-Ante play history, skipped blinds, physical copies, debuff cleanup and next-Ante reset.
  - [x] Stone in the seeded fixture. Previously played card debuff.
  - [x] Skip Small and Big before The Pillar. Check that neither skip
    marks a card played. Restore at each choice and deal a clean hand.
- [x] **The Plant**. Effective face debuff including Pareidolia and Stone, state changes, and cleanup.
  - [x] Entry and cleanup use Stone's effective face status, including Pareidolia.
  - [x] Single-Stone Play scores with no Jokers and rejects a corrupted debuff pattern.
  - [x] The base Joker adds flat Mult to Stone scoring.
  - [x] Splash scores Stone and skips Chips from a debuffed face card.
  - [x] The eight audited rank- and suit-scoring Jokers ignore Stone's underlying rank or suit.
  - [x] Raised Fist ignores a held Stone and uses the lowest eligible card.
  - [x] Abstract, Banner, Blue, and Half Joker score a Stone with their existing count-based effects.
  - [x] Test each of 106 centers from the seeded pool separately with Stone.
    Compare 103 ordinary outcomes against the disabled control, then check
    Pareidolia, Chicot and Vampire separately. Exposing a face or a matching
    suit by removing Stone immediately rechecks the card before scoring.
- [x] **The Psychic**. Exactly five played cards, including nonscorers, rejection, and disable path.
  - [x] Stone counts toward five played cards.
- [x] **The Serpent**. Three-card refill after Play and Discard, hand/deck bounds, and disable.
  - [x] Stone in the seeded fixture. Three-card replacement draw.
- [x] **The Tooth**. $1 charge per played card, including rejected hands, debt, payout order, and disable.
  - [x] Charges $1 for playing one Stone.
- [x] **The Wall**. Adjusted score requirement, threshold clear, normalization after disable, and next blind.
  - [x] Single-Stone scoring with inflated target.
- [x] **The Water**. Zero discard allowance, modifier ordering, legal action mask, and restoration.
  - [x] Score and refill with zero discards.
- [x] **The Wheel**. Seeded face-down roll and order for each applicable draw, hidden observation and reveal.
  - [x] Stone in the seeded fixture. Seeded facing on draws.
- [x] **The Window**. Diamond debuff eligibility, Wild and Stone, cards added or changed while active, and restoration.
  - [x] Suit debuffs skip Stone, which retains its scoring bonus.

## Showdown Bosses

- [x] **Amber Acorn**. Seeded Joker shuffle and concealed positions, scoring order, policy view, and reveal or disable.
  - [x] Stone in the seeded fixture. Joker shuffle and order.
- [x] **Cerulean Bell**. Seeded forced selection, Play and Discard legality, reselection, and cleanup.
  - [x] Stone in the seeded fixture. Forced card selection.
- [x] **Crimson Heart**. Seeded Joker disable and re-enable per hand, one or no Joker, and lifecycle-aware effects.
  - [x] Stone in the seeded fixture. Disabled Joker selection and scoring.
  - [x] Start with Green Joker and Joker. While Green is disabled, discard
    and play without changing its Mult. After rotation, verify decay on
    Discard and growth before scoring. Disable the Boss and check both effects.
- [x] **Verdant Leaf**. Debuff all cards until a qualifying Joker sale, with price, timing, and continued play.
  - [x] Stone in the seeded fixture. Card debuffs and the Joker sale that removes them.
- [x] **Violet Vessel**. Showdown score multiplier, threshold clear, normalization after disable, and next blind.
  - [x] Single-Stone scoring with inflated target.
