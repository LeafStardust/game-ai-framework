# Balatro mechanics checklist

Scope is the deterministic headless agent on Red Deck / White Stake. Higher stakes are on hold. The
[roadmap](../../ROADMAP.md) sets the active task. The
[coverage inventory](HEADLESS_MECHANICS_COVERAGE.md) records verified behavior
and its limits. An open checkbox represents work or an audit still to complete.
The checklist groups known gaps. Individual interactions still need an audit.

## Red Deck / White Stake

The active task is The Tower's Stone lifecycle.

### Jokers

- [ ] Finish the 92 remaining generated shop acquisitions. The [150-Joker checklist](HEADLESS_JOKER_CHECKLIST.md) names every center and records the 58 verified acquisitions.
- [ ] Audit each Joker's effect, timing, scaling, and callbacks through play, discard, pack use, shop, and cash-out where applicable.
- [ ] Audit Joker editions, resource changes on acquisition or removal, selling, destruction, copying, and supported combinations.
- [ ] Support snapshots with owned Jokers.

### Tarot

- [x] The Chariot applies Steel to one eligible visible card.
- [x] Justice applies Glass to one supported added card.
- [ ] Verify shatter lifecycle for Justice on an original deck card.
- [x] The Devil applies Gold to one eligible visible card.
- [ ] The Tower applies Stone within the supported rank, sorting, and card lifecycle boundary.

- [x] Guarded immediate Arcana picks for The Hermit, Temperance, The Fool, The Emperor, The High Priestess, and Judgement.
- [ ] Audit the remaining Tarot effects by card, including multi-card target counts and order, conversion, copying, and destruction.
- [ ] Verify held Tarot use independently of immediate pack use.

### Spectrals

- [x] Guarded immediate use of all 18 Spectral centers through Ethereal and supported Omen Globe picks.
- [ ] Audit remaining held Spectral use, capacity changes, and variants outside the immediate-use guards.
- [ ] Verify The Soul's remaining Legendary outcomes and Ectoplasm, Hex, and Ankh edge cases.

### Planets and poker hands

- [x] Guarded immediate Planet picks and Black Hole in Mega Celestial.
- [ ] Audit held and pack use, secret-hand unlocks, hand levels, and Observatory interactions end to end.
- [ ] Audit poker-hand detection, scoring order, and retriggers across Joker and card modifiers.

### Seals

- [ ] Gold, Red, Blue, and Purple. Verify application and replacement, copying and removal, and each seal's scoring, retrigger, or generation effect.

### Enhancements

- [ ] Bonus, Mult, Wild, Glass, Steel, Stone, Gold, and Lucky. Verify application, replacement, scoring, held effects, and creation and removal interactions.
- [x] Baron and Shoot the Moon ignore held Stone cards' underlying rank, including retriggers.
- [x] The Mark and The Plant use shared effective face detection. Audited rank-sensitive scoring Jokers ignore Stone's underlying rank.
- [ ] Finish Stone rank comparison, sorting, and lifecycle for The Tower and pack acquisition.
- [ ] Finish original-card Glass shatter and downstream deck tracking.

### Editions

- [ ] Foil, Holographic, Polychrome, and Negative. Audit eligibility by card type, generation and application, scoring, pricing, copying, removal, and Negative capacity.

### Booster packs

- [ ] Finish Mega Arcana picks and their observation, legality, and hand return.
- [ ] Obtain authoritative pack-variant results for Charm and Meteor and verify their guarded entry paths.
- [ ] Audit remaining paid pack variants and close their offer, pick, skip, and cleanup gaps.
- [ ] Audit remaining Mega Standard modifiers and Buffoon edition or resource-changing picks.
### Tags

- [ ] Implement Orbital target generation and audit remaining Tag outcomes.
- [ ] Verify Handy and Garbage wherever retained counters are required.
- [ ] Extend exact Juggle and Voucher stacks beyond their current supported bounds.
- [ ] Cover unsupported Top-up acquisitions and purchase paths for edition and forced-rarity offers.

### Vouchers

- [ ] Audit outstanding redemption effects and their downstream consumers in the [32-Voucher audit](BALATRO_VOUCHER_REDEMPTION_AUDIT.md).
- [ ] Retain metadata for Blank fallback after Voucher Tag suppression.
### Economy

- [ ] Implement Chaos the Clown's free rerolls.
- [ ] Verify remaining payout interactions through round end and Boss cash-out.
- [ ] Money Tree live parity check remains on hold.

### Blinds, Bosses, and progression

- [ ] Audit remaining Boss modifier combinations, disable paths, and resource changes through play and cash-out.
- [ ] Verify progression and return phases for unsupported Tag and pack paths.
### Agent observations and actions

- [ ] Expose reroll price, pending Juggle, and Orbital's retained target to the policy where needed.
- [ ] Verify observation, legal actions, and execution together for newly admitted mechanics.

## Future deck and stake coverage (on hold)

### Other decks

- [ ] Audit each deck's starting cards, resources, passive rules, and pool changes. Verify interactions with generation, legality, observations, scoring, and progression.

### Higher stakes

- [ ] Red Stake. Small Blind reward removal.
- [ ] Green and Purple Stakes. Faster Blind score scaling.
- [ ] Black Stake. Eternal Joker generation, sale and destruction restrictions, and sticker inheritance when copied.
- [ ] Blue Stake. Reduced discards.
- [ ] Orange Stake. Perishable Joker generation, countdown, and debuff.
- [ ] Gold Stake. Rental Joker generation, purchase price, and recurring charges.
- [ ] Test cumulative stake rules and their interactions with deck rules, editions, and acquisition paths.

## After mechanics coverage

- [ ] Use the [Strategy Catalogue](BALATRO_STRATEGY_CATALOGUE.md) and [Strategy Contributions](BALATRO_STRATEGY_CONTRIBUTIONS.md) to evaluate average actual Antes cleared by strategy.
