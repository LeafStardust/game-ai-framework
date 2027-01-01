# Balatro run systems checklist

[Back to the progress overview](HEADLESS_MECHANICS_CHECKLIST.md)

White Stake work is listed first. The future deck and stake section remains on hold.

## Booster packs

For each Arcana, Celestial, Spectral, Standard, and Buffoon variant, check source eligibility, known center and size, paid price or Tag entry, seeded offers and duplicate rules, option/pick counts, unsupported offers, snapshot mid-pack, skip before or after a pick, and return to the correct phase. Check Hallucination on opening and Red Card on skipping, with capacities and event order.

- [x] Open Normal, Jumbo, and Mega Arcana from ordinary shops. Verify pricing, Coupon, retained hand, observation, restore, pick or skip, and return to the same shop (CI 48944206786).
- [x] Restore a paid Mega Arcana selection before each of three targets, then use a two-card offer in the shifted slot. Reject unsupported next-blind deck changes.
- [x] Open free Mega Arcana from Charm when its exact variant is supplied. Verify skip progression, discovery, snapshot restore, and return (CI 48992886957).
- [x] Require supplied Charm and Meteor variants. One recorded unkeyed result is needed per automatic opening, including copies.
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
- [x] Retain Clearance Sale, Liquidation, Glow Up and Antimatter through Boss cash-out. Reject stale effects and missing prerequisites.

## Tags

- [x] Open Charm and Meteor automatically with one recorded variant per copy. Missing evidence blocks the skip.

For every Tag, check first-eligible Ante, seeded generation, visible choice, skip timing, duplicate stacking, exact trigger, consumption order, persistence, and the next shop or blind boundary where relevant.

- [x] Generate Orbital targets with observed Lua hand order and cache all three choices per Ante.
  - Check authoritative visible-hand order, seeded target caching, hidden-hand exclusion and the three-level award on the retained hand.
- [x] Pay Handy and Garbage from retained cumulative hands and discards. Block missing counters.
- [x] Extend Juggle to the 82-card tactical limit and Voucher to 32 total offers. Reject larger stacks.
  - Check the next-round hand-size increase and expiry for Juggle. Check additional Voucher offers, unlocks, duplicate suppression and fallback for Voucher Tag.
- [x] Verify Top-up and representative free purchases from edition and forced-rarity Tags.
  - [x] Top-up checks zero, one and two vacancies, Common draws and the extra slot after a Negative first draw.
  - [x] Acquire all 61 Common centers with and without each edition. Restore, play, and sell. Keep unknown metadata and missing targets blocked.
  - [x] Uncommon and Rare preserve queue order and skip duplicate centers. Empty pools fall back to Joker. Foil, Holographic, Polychrome and Negative wait for eligible offers. Buy, restore and sell Hologram, Castle, DNA and Obelisk with each edition.
- [x] Pin all 24 positions at Antes 0, 1 and 2 across discovery gates.
- [x] Economy uses the updated balance and cap. Speed includes the current skip. Handy and Garbage use cumulative counters.
- [x] Coupon and D6 use one copy per shop. Investment pays once per copy at Boss cash-out. Check four shops with zero, one and two sets.
- [x] Boss rerolls sequentially. Double excludes itself, copies eligible effects and preserves pending order. Pack Tags use the checks above.

## Economy

- [x] Chaos grants a free reroll per active copy and preserves the scheduled paid price. Verify observation after restore.
- [x] Verify ordinary and Boss payouts through debt, thresholds and interest caps, with zero or three hands remaining.
  - [x] Gold and Red Seal pay before interest. Blue Seal respects remaining capacity. Golden Joker and Boss-only Investment pay afterwards. Reject a second cash-out.
  - [x] Apply inflation and edition charges before discounts. Check free offers in debt, unaffordable purchases, paid and free rerolls, shop reset, sale rounding and Negative slot release.
- [ ] Money Tree live parity check remains on hold.

## Blinds, Bosses, and progression

See the [Boss checklist](HEADLESS_BOSS_CHECKLIST.md) for per-Boss verification.

- [x] Fresh Red Deck / White Stake starts with four available discards and four per round, matching both R5 captures. Historical snapshots keep their own counters. CI 52550731067 passed.
  - Start seed 0 from the episode reset and first Small Blind fixture. Check four hands and four discards before drawing, after dealing, after restore and on the next normal blind. A discard spends one. The Water still suppresses discards and removal of its effect restores the owned allowance.
  - With Banner, use The Hanged Man on the Glass Ace of Hearts and play the King. Expect 135 with four discards and 105 with three. Keep a saved three-discard state unchanged on restore. Recheck seeded episode expectations and isolate historical training evidence before comparing results.
- [x] Verify the named Boss modifiers, disable paths and resource changes through Play and cash-out within the [tested boundaries](HEADLESS_BOSS_CHECKLIST.md).
- [x] Verify Red/White round progression and return phases for the five
  admitted pack Tags. [CI 53121911512](https://github.com/LeafStardust/game-ai-framework/actions/runs/53121911512)
  verified `a3ed14dd` with 6,603 passed and 1,618 deselected.
  - Check Small, Big and Boss select or skip legality, loss versus clear, cash-out to shop, end-shop to blind selection, Ante changes and resource reset, Ante 8 win, and restore at each exposed boundary.

  - [x] At reset and shop exit, retain the physical deck. Open Buffoon,
    Standard, Ethereal and observed Charm/Meteor variants where eligible.
    Restore and skip each pack to the next blind. Reject unknown variants
    and ineligible Ante 1 Ethereal offers without spending RNG.
  - [x] Replay two ordinary clears and a Boss clear from saved choices.
    Check exact cash-out and shop exits, round counters and next Ante.
    Repeat with both skips. Reject a Boss skip without consuming RNG.
  - [x] At Ante 8 compare exact clear and one point short. Check final
    outcome, observation, empty terminal mask and restore.
  - [x] With two to five held cards, use Immolate. Verify the empty-hand
    transition against the pinned source, including no draw pile and
    destruction callbacks. Keep unsupported states unavailable.

## Agent observations and actions

- [x] Expose the shop reroll price, pending Juggle and retained Orbital target in observation v24.
- [x] Verify observation, legal actions, and execution together for newly admitted mechanics.
  - Check visible IDs, target order and counts, no hidden draw order or RNG, rejection without mutation, legal-mask encoding and round-trip, action/observation schema compatibility, and identical continuation after snapshot restore.

  - [x] Reverse private draw order inside a pack. Public encoding and legal
    slots stay identical. Restore, skip and compare exact continuations.
    At run end both loss and victory expose an empty mask. Terminal phase
    IDs 11 and 12 leave existing decision IDs and the 6,442 features intact.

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
