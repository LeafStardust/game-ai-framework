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
  - [x] Suit debuffs skip Stone, which retains its scoring bonus.
- [ ] **The Eye**
  - [x] Stone-only High Card scores once and repeats score zero.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Fish**
  - [x] Redrawn Stone stays hidden until played, then reveals and scores.
  - [ ] Audit remaining modifier combinations.
- [ ] **The Flint**
  - [x] Halve the base score before the Stone bonus.
  - [ ] Audit the remaining lifecycle and modifier combinations.
- [ ] **The Goad**
  - [x] Suit debuffs skip Stone, which retains its scoring bonus.
- [ ] **The Head**
  - [x] Suit debuffs skip Stone, which retains its scoring bonus.
- [ ] **The Hook**
  - [ ] Audit Stone interaction. Forced discard and refill.
- [ ] **The House**
  - [x] Opening Stone stays hidden until played, then reveals and scores.
  - [ ] Audit remaining modifier combinations.
- [ ] **The Manacle**
  - [ ] Audit Stone interaction. Reduced capacity and restoration.
- [ ] **The Mark**
  - [x] A Stone with a face rank is dealt face up and scores normally.
  - [ ] Audit Stone redraw and remaining combinations.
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
  - [x] Entry and cleanup use Stone's effective face status, including Pareidolia.
  - [x] Single-Stone Play scores with no Jokers and rejects a corrupted debuff pattern.
  - [x] The base Joker adds flat Mult to Stone scoring.
  - [x] Splash scores Stone and skips Chips from a debuffed face card.
  - [x] The eight audited rank- and suit-scoring Jokers ignore Stone's underlying rank or suit.
  - [x] Raised Fist ignores a held Stone and uses the lowest eligible card.
  - [x] Abstract, Banner, Blue, and Half Joker score a Stone with their existing count-based effects.
  - [ ] Verify remaining Joker combinations.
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
  - [x] Suit debuffs skip Stone, which retains its scoring bonus.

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
