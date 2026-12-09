# Headless Boss mechanics checklist

[Mechanics progress](HEADLESS_MECHANICS_CHECKLIST.md) ? [Live-agent Boss audit](../live-agent-design/BALATRO_BOSS_MECHANICS_AUDIT.md)

This tracks Red Deck / White Stake. Checked boxes mark specific Stone
interactions verified in CI. Each Boss stays open for a full lifecycle audit,
including applicable entry, Play, Discard, cleanup, and card or Joker effects.

## Regular Bosses

- [ ] **The Arm**
  - [x] Reduces High Card level before adding the Stone bonus.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Club**
  - [ ] Audit Stone interaction. Club debuff with Stone.
- [ ] **The Eye**
  - [x] Stone-only High Card scores once and repeats score zero.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Fish**
  - [ ] Audit Stone interaction. Post-play facing.
- [ ] **The Flint**
  - [x] Halve the base score before the Stone bonus.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Goad**
  - [ ] Audit Stone interaction. Spade debuff with Stone.
- [ ] **The Head**
  - [ ] Audit Stone interaction. Heart debuff with Stone.
- [ ] **The Hook**
  - [ ] Audit Stone interaction. Forced discard and refill.
- [ ] **The House**
  - [ ] Audit Stone interaction. Opening hand facing.
- [ ] **The Manacle**
  - [ ] Audit Stone interaction. Reduced capacity and restoration.
- [ ] **The Mark**
  - [ ] Audit Stone interaction. Face-down deal and redraw.
- [ ] **The Mouth**
  - [x] Stone-only High Card sets the lock when accepted and scores zero under a Pair lock.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Needle**
  - [x] Clear or lose on the one available hand.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Ox**
  - [ ] Audit Stone interaction. Cash reset for the tracked hand.
- [ ] **The Pillar**
  - [ ] Audit Stone interaction. Previously played card debuff.
- [ ] **The Plant**
  - [ ] Audit Stone interaction. Face debuff and Pareidolia.
- [ ] **The Psychic**
  - [x] Stone counts toward five played cards.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Serpent**
  - [ ] Audit Stone interaction. Three-card replacement draw.
- [ ] **The Tooth**
  - [x] Charges $1 for playing one Stone.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Wall**
  - [x] Single-Stone scoring with inflated target.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Water**
  - [x] Score and refill with zero discards.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Wheel**
  - [ ] Audit Stone interaction. Seeded facing on draws.
- [ ] **The Window**
  - [ ] Audit Stone interaction. Diamond debuff with Stone.

## Showdown Bosses

- [ ] **Amber Acorn**
  - [ ] Audit Stone interaction. Joker shuffle and order.
- [ ] **Cerulean Bell**
  - [ ] Audit Stone interaction. Forced card selection.
- [ ] **Crimson Heart**
  - [ ] Audit Stone interaction. Disabled Joker selection and scoring.
- [ ] **Verdant Leaf**
  - [ ] Audit Stone interaction. Card debuffs and the Joker sale that removes them.
- [ ] **Violet Vessel**
  - [x] Single-Stone scoring with inflated target.
  - [ ] Audit the remaining lifecycle and modifier combinations.
