# Balatro Voucher Redemption Audit

Pinned source: `GladdonT/balatro-source-code@895ab3a25bc6f513fa80885eb59951bf8e76bc55`.

Purpose: classify all 32 vanilla Voucher redemption consequences before broadening headless `BUY_VOUCHER` legality. This document is mechanics ownership, not strategy ranking.

## Ownership rule

A Voucher is training-buyable only when every immediate and persistent run consequence is represented exactly in canonical `BalatroState` / `HeadlessRunState` and every downstream consumer uses that state. Mere generation/publication of a Voucher card is not sufficient.

`Card:redeem()` records the Voucher in `G.GAME.used_vouchers`, removes/pays for the shop card through the ordinary shop path, then `Card:apply_to_run()` performs the Voucher-specific effect. Dependency/unlock eligibility remains owned by the authoritative observed Voucher generation catalogue.

## Complete classification

For every Voucher, check offer eligibility and prerequisite visibility, purchase and removal at the exact price, immediate changes, effects in downstream phases, no duplicate redemption, and restore. A checked row covers redemption in supported states. The last column lists interactions to review when those states expand. A locked upgrade always requires an explicit unlock record.

| Voucher | Source effect / persistent consumer | Ownership category | Current redemption status | Interaction checks |
| --- | --- | --- | --- | --- |
| Overstock | `change_shop_size(1)` | main-shop capacity / future generation | [x] Supported | Fill additional slot, then verify refill and subsequent shop. |
| Overstock Plus | `change_shop_size(1)` | main-shop capacity / future generation | [x] Supported | Stack after Overstock and verify the two additional slots and refill. |
| Clearance Sale | `discount_percent = 25`, then reprice all cards | pricing + immediate repricing of every current card | [x] Supported | Reprice visible items, including free offers, then generate and sell at the new discount. |
| Liquidation | `discount_percent = 50`, then reprice all cards | pricing + immediate repricing | [x] Supported | Replace the previous discount and verify current/future prices and rounding. |
| Hone | `edition_rate = 2` | future Joker edition generation | [x] Supported | Verify weighted seeded edition polls before and after redemption. |
| Glow Up | `edition_rate = 4` | future Joker edition generation | [x] Supported | Verify the new edition rate and composition with other edition sources. |
| Reroll Surplus | subtract 2 from reset and current reroll cost | current + next-shop reroll economy | [x] Supported | Reduce current and future reroll costs without going below zero. |
| Reroll Glut | subtract 2 again | current + next-shop reroll economy | [x] Supported | Stack the cost reduction and test free reroll interaction and next shop. |
| Crystal Ball | consumable card limit `+1` | consumable capacity | [x] Supported | Fill the new slot through purchase, generation and use; then restore. |
| Omen Globe | no immediate mutation beyond used-Voucher ownership; Arcana packs consume ownership to allow Spectral generation | pack generation / RNG | [x] Supported | Verify Spectral branch odds, seeded offers, duplicates and off path. |
| Telescope | no immediate mutation beyond ownership; Celestial packs force first Planet toward most-played hand | pack generation / RNG | [x] Supported | Force the first Planet for an exact most-played hand, including ties and eligibility. |
| Observatory | no immediate mutation beyond ownership; held Planet cards contribute xMult during scoring | scoring + held consumable identity | [x] Supported | Matching held Planet XMult, repeats, order, and nonmatching cards. |
| Grabber | `round_resets.hands += 1`; current hands `+1` | current + next-round hand allowance | [x] Supported | Increment current and reset hands and check Boss and next-round consumption. |
| Nacho Tong | same `+1` hand effect | current + next-round hand allowance | [x] Supported | Stack hands and check immediate, next-round and restored values. |
| Wasteful | `round_resets.discards += 1`; current discards `+1` | current + next-round discard allowance | [x] Supported | Increment current and reset discards and check Boss/resource composition. |
| Recyclomancy | same `+1` discard effect | current + next-round discard allowance | [x] Supported | Stack discards and check immediate, next-round and restored values. |
| Tarot Merchant | `tarot_rate = 4 * (9.6/4) = 9.6` | future main-shop type RNG | [x] Supported | Verify Tarot weights, eligibility and seeded shop draws at the new rate. |
| Tarot Tycoon | `tarot_rate = 4 * (32/4) = 32` | future main-shop type RNG | [x] Supported | Replace the Tarot rate and verify coexistence with other type weights. |
| Planet Merchant | `planet_rate = 9.6` | future main-shop type RNG | [x] Supported | Verify Planet weights, eligibility and seeded draws at the new rate. |
| Planet Tycoon | `planet_rate = 32` | future main-shop type RNG | [x] Supported | Replace the Planet rate and verify coexistence with other type weights. |
| Seed Money | `interest_cap = 50` cents-equivalent source field ($10 interest cap) | round cashout economy | [x] Supported | Check interest at either side of the new cap, debt, and payout order. |
| Money Tree | `interest_cap = 100` ($20 interest cap) | round cashout economy | [x] Supported | Check the higher cap, stacking with interest Jokers, and restore. |
| Blank | no run-mechanics mutation in `apply_to_run`; redemption advances unlock/meta progression and ownership dependency | ownership/meta unlock | [x] Known count and explicit unlock mode at threshold | Check persistent ownership, unlock progression, replacement offer and avoidance of double counting. |
| Antimatter | Joker card limit `+1` | Joker capacity | [x] Already unlocked with Blank owned | Verify prerequisite and purchase, slot limit and interaction with Negative. |
| Magic Trick | `playing_card_rate = 4` | future main-shop playing-card generation | [x] Supported with profile and physical deck authority | Verify playing-card type weight and seeded generation, acquisition and permanent deck insertion. |
| Illusion | Enables enhancement and edition rolls on shop playing cards. No seal roll in this path. | future card generation / RNG | [x] Supported with profile and physical deck authority | Verify modifier odds, actual card variants, pricing and placement after purchase. |
| Hieroglyph | Ante `-1`; retained `blind_ante -1`; reset/current hands `-1` | Ante/blind progression + hand resource | [x] Supported | Verify Ante and blind Ante step, hand limits, blind schedule and restore. |
| Petroglyph | Ante `-1`; retained `blind_ante -1`; reset/current discards `-1` | Ante/blind progression + discard resource | [x] Supported | Verify Ante step, discard bounds, stacked voucher state and next round. |
| Director's Cut | ownership enables one $10 Boss reroll per Ante via `boss_rerolled` state | blind generation / economy / action vocabulary | [x] Supported | Verify exact reroll pool, once-per-Ante gate, price and flag reset. |
| Retcon | ownership enables repeatable $10 Boss rerolls | blind generation / economy / action vocabulary | [x] Supported | Verify repeat rerolls, charge each time and fail closed on unavailable target. |
| Paint Brush | hand card-area size `+1` | hand size | [x] Supported | Verify added capacity for deal, refill and temporary pack hands. |
| Palette | hand card-area size `+1` | hand size | [x] Supported | Verify stacking, capacity totals and composition with penalties. |

## Current boundaries

- CI 52965002036 verified `f6f884d8` with 6,261 passed and 1,618 deselected. See [the roadmap](../../../ROADMAP.md) for the active task.
- Blank needs a known count. From the tenth redemption, explicit profile unlock authority controls Antimatter. A missing mode cannot be inferred from the seed.
- Director's Cut permits one paid Boss reroll per Ante. Retcon repeats it while affordable. Querying availability leaves RNG unchanged.
- Illusion checks the career purchase count at the main menu. Buying the twentieth card in a shop does not immediately unlock the Voucher.
- The ordinary offer is reserved at reset and replaced on Boss defeat. A purchase clears the reservation. A Voucher Tag uses its own stream.
- Magic Trick and Illusion require exact shop, profile and deck metadata. Verify enhancement and edition rolls, discounts, Coupon, creation order, restoration and subsequent draws when expanding those boundaries.
