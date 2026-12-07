# Balatro mechanics checklist

Scope is the deterministic headless agent on Red Deck / White Stake. Higher stakes are on hold. The
[roadmap](../../ROADMAP.md) sets the active task. The
[coverage inventory](HEADLESS_MECHANICS_COVERAGE.md) records verified behavior
and its limits. An open checkbox represents work or an audit still to complete.
The checklist groups known gaps. Individual interactions still need an audit.

## Active task — immediate Mega Arcana enhancements

- [x] The Chariot applies Steel to one eligible visible card.
- [x] Justice applies Glass to one supported added card.
- [ ] Verify shatter lifecycle for Justice on an original deck card.
- [x] The Devil applies Gold to one eligible visible card.
- [ ] The Tower applies Stone within the supported rank, sorting, and card lifecycle boundary.

## Jokers

- [ ] Finish the 92 remaining generated shop acquisitions. The [150-Joker checklist](HEADLESS_JOKER_CHECKLIST.md) names every center and records the 58 verified acquisitions.
- [ ] Audit each Joker's effect, timing, scaling, and callbacks through play, discard, pack use, shop, and cash-out where applicable.
- [ ] Audit Joker editions, resource changes on acquisition or removal, selling, destruction, copying, and supported combinations.
- [ ] Support snapshots with owned Jokers.

## Cards and consumables

- [ ] Audit enhancements, editions, seals, and retriggers across scoring, creation, copying, and destruction.
- [ ] Complete Stone acquisition and downstream rank comparison and lifecycle handling.
- [ ] Finish remaining immediate Tarot effects, including multi-card selection, target order, conversion, copying, and destruction.
- [ ] Audit remaining held Tarot and Spectral use, targeting, capacity, and unsupported effect variants.

## Packs and Tags

- [ ] Finish Mega Arcana picks and their observation, legality, and hand return.
- [ ] Obtain authoritative pack-variant results for Charm and Meteor and verify their guarded entry paths.
- [ ] Audit remaining paid pack variants and close their offer, pick, skip, and cleanup gaps.
- [ ] Audit remaining Mega Standard modifiers and Buffoon edition or resource-changing picks.
- [ ] Implement Orbital target generation and audit remaining Tag outcomes.
- [ ] Verify Handy and Garbage wherever retained counters are required.
- [ ] Extend exact Juggle and Voucher stacks beyond their current supported bounds.
- [ ] Cover unsupported Top-up acquisitions and purchase paths for edition and forced-rarity offers.

## Vouchers and economy

- [ ] Audit outstanding redemption effects and their downstream consumers in the [32-Voucher audit](BALATRO_VOUCHER_REDEMPTION_AUDIT.md).
- [ ] Retain metadata for Blank fallback after Voucher Tag suppression.
- [ ] Implement Chaos the Clown's free rerolls.
- [ ] Verify remaining payout interactions through round end and Boss cash-out.
- [ ] Money Tree live parity check remains on hold.

## Bosses, progression, and agent interface

- [ ] Audit remaining Boss modifier combinations, disable paths, and resource changes through play and cash-out.
- [ ] Verify progression and return phases for unsupported Tag and pack paths.
- [ ] Expose reroll price, pending Juggle, and Orbital's retained target to the policy where needed.
- [ ] Verify observation, legal actions, and execution together for newly admitted mechanics.

## After mechanics coverage

- [ ] Use the [Strategy Catalogue](BALATRO_STRATEGY_CATALOGUE.md) and [Strategy Contributions](BALATRO_STRATEGY_CONTRIBUTIONS.md) to evaluate average actual Antes cleared by strategy.
