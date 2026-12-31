# Balatro run systems checklist

[Back to the progress overview](HEADLESS_MECHANICS_CHECKLIST.md)

White Stake work is listed first. The future deck and stake section remains on hold.

## Booster packs

For each Arcana, Celestial, Spectral, Standard, and Buffoon variant, check source eligibility, known center and size, paid price or Tag entry, seeded offers and duplicate rules, option/pick counts, unsupported offers, snapshot mid-pack, skip before or after a pick, and return to the correct phase. Check Hallucination on opening and Red Card on skipping, with capacities and event order.

- [x] Open Normal, Jumbo, and Mega Arcana from ordinary shops. Verify pricing, Coupon, retained hand, observation, restore, pick or skip, and return to the same shop (CI 48944206786).
- [x] Restore a paid Mega Arcana selection before each of three targets, then use a two-card offer in the shifted slot. Reject unsupported next-blind deck changes.
- [x] Open free Mega Arcana from Charm when its exact variant is supplied. Verify skip progression, discovery, snapshot restore, and return (CI 48992886957).
- [x] Require supplied Charm and Meteor variants. Section 10 owns automatic entry and the missing unkeyed draw.
- [x] Buy Normal, Jumbo and Mega Celestial packs. Check Planet order, Coupon and Astronomer pricing, mid-pack restore, picks, skips and shop return (CI 52939644437).
- [x] Buy Normal, Jumbo and Mega Buffoon packs. Check ordered offers, capacity, restore and removal after each pick (CI 52939644437).
- [x] Verify all 32 paid pack centers with duplicate shop offers. Opening one discovers both. Restore and skip without advancing RNG and return to the original shop (CI 52942974723).
- [x] Open paid Spectral packs of all sizes, retain the temporary hand and restore between Mega picks. Observe four offers and reject invalid duplicates.
- [x] Check copied Hallucination rolls, debuffs and available capacity on opening. Red Card grows once on a skip unless debuffed.
- [x] Verify Standard modifiers and two physical insertions through another pack and the next blind. The first card drawn stays at the tail.
- [x] Check generated Buffoon resource changes, Stuntman editions and Negative capacity. Unsupported edition combinations stay unavailable.

## Vouchers

See the [32-Voucher audit](BALATRO_VOUCHER_REDEMPTION_AUDIT.md) for individual effects and prerequisites.

- [x] Preserve locked upgrades on purchase. Retain Blank metadata after Voucher Tag suppression.
- [x] Check Telescope, Observatory and Omen Globe against their pack and scoring consumers.
- [x] Check Director's Cut and Retcon against Boss selection, cost, repeated use and restore.
- [x] Track known Blank usage before the unlock threshold without changing older saves.
- [x] Verify ordinary Voucher retention, redemption and replacement on Boss defeat.
- [x] Cover Magic Trick and Illusion in shop generation, purchase and permanent deck changes. Check reverse purchases, Coupon, discount, save and the next draw.
- [x] Check the tenth Blank with profile unlocks enabled, disabled and unknown. Only the enabled case unlocks Antimatter.

## Tags

- [x] Open Charm and Meteor automatically with one recorded variant per copy. Missing evidence blocks the skip.

For every Tag, check first-eligible Ante, seeded generation, visible choice, skip timing, duplicate stacking, exact trigger, consumption order, persistence, and the next shop or blind boundary where relevant.

- [x] Generate Orbital targets with observed Lua hand order and cache all three choices per Ante.
  - Check authoritative visible-hand order, seeded target caching, hidden-hand exclusion and the three-level award on the retained hand.
- [x] Pay Handy and Garbage from retained cumulative hands and discards. Block missing counters.
- [x] Extend Juggle to the 82-card tactical limit and Voucher to 32 total offers. Reject larger stacks.
  - Check the next-round hand-size increase and expiry for Juggle. Check additional Voucher offers, unlocks, duplicate suppression and fallback for Voucher Tag.
- [ ] Cover unsupported Top-up acquisitions and purchase paths for edition and forced-rarity offers.
  - [x] Top-up checks zero, one and two vacancies, Common draws and the extra slot after a Negative first draw.
  - [ ] Audit remaining Common outcomes against acquisition and edition support. Block unsupported results.
  - Uncommon and Rare need seeded forced rarity, duplicate rules, fallback and carryover. Foil, Holographic, Polychrome and Negative need editionless eligibility, next eligible shop offer, free acquisition and slot or sale effects.
- [ ] Check other Tag families in their existing lifecycle. Investment, Economic, Speed, Handy and Garbage need payout basis, cap or counters, timing and no double payment. Coupon needs eligible free offers and normal pricing after expiry. D6 needs the first reroll price and later progression. Boss needs the replacement pool and existing progression. Double needs exclusions, repeated effects and queue order. Charm, Meteor, Buffoon, Ethereal and Standard use the pack checks above.

## Economy

- [ ] Implement Chaos the Clown's free rerolls.
- [ ] Verify remaining payout interactions through round end and Boss cash-out.
  - Check ordinary and Boss rewards, last-hand wins, hands-left payout, Gold and Blue Seal order, interest caps and debt, Joker and Tag awards, and payout exactly once. For shop actions check buy and sell rounding, edition adjustments, discount plus inflation, free offers, insufficient funds, reroll escalation and next-shop reset.
- [ ] Money Tree live parity check remains on hold.

## Blinds, Bosses, and progression

See the [Boss checklist](HEADLESS_BOSS_CHECKLIST.md) for per-Boss verification.

- [x] Fresh Red Deck / White Stake starts with four available discards and four per round, matching both R5 captures. Historical snapshots keep their own counters. CI 52550731067 passed.
  - Start seed 0 from the episode reset and first Small Blind fixture. Check four hands and four discards before drawing, after dealing, after restore and on the next normal blind. A discard spends one. The Water still suppresses discards and removal of its effect restores the owned allowance.
  - With Banner, use The Hanged Man on the Glass Ace of Hearts and play the King. Expect 135 with four discards and 105 with three. Keep a saved three-discard state unchanged on restore. Recheck seeded episode expectations and isolate historical training evidence before comparing results.
- [ ] Audit remaining Boss modifier combinations, disable paths, and resource changes through play and cash-out.
- [ ] Verify progression and return phases for unsupported Tag and pack paths.
  - Check Small, Big and Boss select or skip legality, loss versus clear, cash-out to shop, end-shop to blind selection, Ante changes and resource reset, Ante 8 win, and restore at each exposed boundary.

## Agent observations and actions

- [ ] Expose reroll price, pending Juggle, and Orbital's retained target to the policy where needed.
- [ ] Verify observation, legal actions, and execution together for newly admitted mechanics.
  - Check visible IDs, target order and counts, no hidden draw order or RNG, rejection without mutation, legal-mask encoding and round-trip, action/observation schema compatibility, and identical continuation after snapshot restore.

## Future deck and stake coverage (on hold)


### Other decks

- [ ] Audit each deck's starting cards, resources, passive rules, and pool changes. Verify interactions with generation, legality, observations, scoring, and progression.
  - Red, Blue and Yellow need extra discard, extra hand and starting cash, respectively. Green needs the alternate unused-hand/discard payouts and no interest. Black needs an extra Joker slot and one fewer hand per round.
  - Magic needs Crystal Ball and two Fools. Nebula needs Telescope and reduced consumable capacity. Ghost needs a starting Hex and weighted Spectral shop access. Zodiac needs its starting shop-size and Tarot/Planet rate Vouchers and their stacked effects.
  - Abandoned and Checkered need exact starting ranks and suits, order, face-card and Flush interactions. Erratic needs seeded composition and restore.
  - Painted needs hand size and Joker slots. Anaglyph needs Double Tag after each Boss. Plasma needs Chips/Mult balancing order and blind scaling.


### Higher stakes

- [ ] Red Stake. Small Blind reward removal.
- [ ] Green and Purple Stakes. Faster Blind score scaling.
- [ ] Black Stake. Eternal Joker generation, sale and destruction restrictions, and sticker inheritance when copied.
- [ ] Blue Stake. Reduced discards.
- [ ] Orange Stake. Perishable Joker generation, countdown, and debuff.
- [ ] Gold Stake. Rental Joker generation, purchase price, and recurring charges.
- [ ] Test cumulative stake rules and their interactions with deck rules, editions, and acquisition paths.
  - Check each sticker's eligible sources, RNG, incompatible or coexisting stickers, visible metadata, and retained state after restore. Check expiry and charge timing, disabled effects, and remaining restrictions after copying or acquisition by a different source.
