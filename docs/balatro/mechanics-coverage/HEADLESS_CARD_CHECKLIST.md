# Balatro cards and modifiers checklist

[Back to the progress overview](HEADLESS_MECHANICS_CHECKLIST.md)

A checked box marks the specific behavior verified within the stated scope.
Unchecked boxes show the remaining work for Red Deck / White Stake.


## Tarot

- **The Fool**
  - [x] Copy the last Tarot or Planet into a free held slot. Held and immediate Arcana use verified within capacity guards.
- **The Magician**
  - [x] Apply Lucky to one visible card in an open Arcana pack.
  - [ ] Two-card Arcana selection and held use.
- **The High Priestess**
  - [x] Generate up to two Planets. Held and immediate Arcana use verified within capacity guards.
- **The Empress**
  - [x] Apply Mult to one visible card in an open Arcana pack.
  - [ ] Two-card Arcana selection and held use.
- **The Emperor**
  - [x] Generate up to two Tarots. Held and immediate Arcana use verified, including visible-offer suppression.
- **The Hierophant**
  - [x] Apply Bonus to one visible card in an open Arcana pack.
  - [ ] Two-card Arcana selection and held use.
- **The Lovers**
  - [x] Apply Wild to one visible card in an open Arcana pack, including after restoring a Tower pick.
  - [ ] Held use.
- **The Chariot**
  - [x] Apply Steel to one selected card. Immediate Arcana use verified for supported targets.
  - [ ] Held use remains open.
- **Justice**
  - [x] Apply Glass to one selected card. Immediate Arcana use verified on supported added cards.
  - [ ] Original-card shatter passed CI. Held use remains open.
- **The Hermit**
  - [x] Double money up to a gain of $20. Held and immediate Arcana use verified.
- **The Wheel of Fortune**
  - [x] Verified seeded held and immediate use on an exact editionless base Joker pool, including odds, price, and no Negative result.
- **Strength**
  - [ ] Raise up to two cards by one rank. Audit target order, Ace wrap, and the resulting deck.
- **The Hanged Man**
  - [ ] Destroy up to two selected cards. Audit permanent removal and dependent callbacks.
- **Death**
  - [ ] Convert the left card into the right card. Audit selection order and copied attributes.
- **Temperance**
  - [x] Pay Joker sell value up to $50. Held and immediate Arcana use verified with exact sell values.
- **The Devil**
  - [x] Apply Gold to one selected card. Immediate Arcana use verified for supported targets.
  - [ ] Held use remains open.
- **The Tower**
  - [ ] Apply Stone to one selected card. **Active.** Conversion from an open Mega Arcana Pack and snapshot coverage passed CI. Charm entry still needs exact pack variant authority. Held use remains guarded. Conversion on supported edited or sealed targets passed CI.
- **The Star**
  - [ ] Convert up to three cards to Diamonds. Audit target counts, retained identity, and suit-dependent effects.
- **The Moon**
  - [ ] Convert up to three cards to Clubs. Audit target counts, retained identity, and suit-dependent effects.
- **The Sun**
  - [ ] Convert up to three cards to Hearts. Audit target counts, retained identity, and suit-dependent effects.
- **Judgement**
  - [x] Generate a Joker in a vacant slot. Held and immediate Arcana use verified for supported generated Jokers.
- **The World**
  - [ ] Convert up to three cards to Spades. Audit target counts, retained identity, and suit-dependent effects.

## Spectrals

- **Familiar**
  - [x] Guarded immediate use: Destroy one card and create three enhanced face cards.
  - [ ] Glass shatter and card callbacks.
- **Grim**
  - [x] Guarded immediate use: Destroy one card and create two enhanced Aces.
  - [ ] Glass shatter and card callbacks.
- **Incantation**
  - [x] Guarded immediate use: Destroy one card and create four enhanced numbered cards.
  - [ ] Glass shatter and card callbacks.
- **Talisman**
  - [x] Guarded immediate use: Apply or replace Gold Seal.
  - [ ] Held targeting and downstream payouts.
- **Aura**
  - [x] Guarded immediate use: Apply a seeded edition to one editionless card.
  - [ ] Held targeting and edition interactions.
- **Wraith**
  - [x] Guarded immediate use: Generate a supported Rare Joker and set cash to zero.
  - [ ] Unsupported Joker outcomes and editions.
- **Sigil**
  - [x] Guarded immediate use: Convert hand suits to one seeded suit.
  - [ ] Unsupported targets and suit interactions.
- **Ouija**
  - [x] Guarded immediate use: Convert hand ranks and reduce hand size.
  - [ ] Unsupported targets and capacity interactions.
- **Ectoplasm**
  - [x] Guarded immediate use: Apply Negative and increase the hand-size penalty.
  - [ ] Capacity limits, pricing, and Joker variants.
- **Immolate**
  - [x] Guarded immediate use: Destroy up to five seeded hand cards and pay $20.
  - [ ] Glass shatter and destruction callbacks.
- **Ankh**
  - [x] Guarded immediate use: Copy a supported unedited Joker and destroy other non-Eternal Jokers.
  - [ ] Edition and removal variants and full-area cases.
- **Deja Vu**
  - [x] Guarded immediate use: Apply or replace Red Seal.
  - [ ] Held targeting and retrigger combinations.
- **Hex**
  - [x] Guarded immediate use: Apply Polychrome and destroy other non-Eternal Jokers.
  - [ ] Edited removals and unsupported lifecycles.
- **Trance**
  - [x] Guarded immediate use: Apply or replace Blue Seal.
  - [ ] Held targeting and round-end Planet generation.
- **Medium**
  - [x] Guarded immediate use: Apply or replace Purple Seal.
  - [ ] Held targeting and discard Tarot generation.
- **Cryptid**
  - [x] Guarded immediate use: Add two permanent copies of a supported card.
  - [ ] Unsupported sources and acquisition callbacks.
- **The Soul**
  - [x] Guarded immediate use: Seeded Legendary acquisition, admitting unedited Triboulet.
  - [ ] Remaining Legendary outcomes and editions.
- **Black Hole**
  - [x] Guarded immediate use: Level all twelve hands.
  - [ ] Audit remaining acquisition paths and interactions.
- [ ] Audit held-use parity across the Spectral pool. Wraith already has guarded held use.

## Planets and poker hands

- **Pluto**
  - [x] Level High Card through supported Mega Celestial picks and held Planet use.
- **Mercury**
  - [x] Level Pair through supported Mega Celestial picks and held Planet use.
- **Uranus**
  - [x] Level Two Pair through supported Mega Celestial picks and held Planet use.
- **Venus**
  - [x] Level Three of a Kind through supported Mega Celestial picks and held Planet use.
- **Saturn**
  - [x] Level Straight through supported Mega Celestial picks and held Planet use.
- **Jupiter**
  - [x] Level Flush through supported Mega Celestial picks and held Planet use.
- **Earth**
  - [x] Level Full House through supported Mega Celestial picks and held Planet use.
- **Mars**
  - [x] Level Four of a Kind through supported Mega Celestial picks and held Planet use.
- **Neptune**
  - [x] Level Straight Flush through supported Mega Celestial picks and held Planet use.
- **Planet X**
  - [x] Level Five of a Kind through supported Mega Celestial picks and held Planet use.
- **Ceres**
  - [x] Level Flush House through supported Mega Celestial picks and held Planet use.
- **Eris**
  - [x] Level Flush Five through supported Mega Celestial picks and held Planet use.
- [ ] Verify secret-hand unlocks, Observatory, and pack entry.

## Seals

See the [technical coverage](HEADLESS_MECHANICS_CHECKLIST.md#technical-coverage) for the admitted transitions.

- **Gold**
  - [x] Pay once per active scoring trigger and include that payout in Bull and round-end interest.
  - [x] Preserve the seal on a Glass original and its DNA copy so both pay independently.
- **Red**
  - [x] Repeat played card effects and editions, including seeded Lucky rolls.
  - [x] Repeat held Steel and held Joker effects in activation order, including when Mime also retriggers the card.
- **Blue**
  - [x] Generate the last hand's Planet at round end, respecting capacity and Mime repeats.
  - [x] Select Mercury for the final Pair even when an original Glass card shatters.
  - [x] Restore duplicate generated Planets and use each in order.
- **Purple**
  - [x] Generate Tarot on ordinary and Hook-forced discards, subject to capacity and debuff.
  - [x] Resample a duplicate Tarot when two Purple Glass cards are discarded without a shatter roll.
  - [x] Restore the generated Tarot inventory and its pool suppression, then use the Hermit.

## Enhancements

### Checks to plan before testing

Use this list for every enhancement in Red Deck / White Stake. Mark a check
as applicable, already covered by a named regression or CI run, or
inapplicable with a reason. For each applicable gap, write down the starting
state, action, and expected result before adding a test. The boxes farther
down record verified coverage.

| Area | Cases to check |
| --- | --- |
| Acquisition and targeting | Every source that can grant the enhancement in the audited scope. Check pack or held use, legal counts and target order, targetless and invalid actions, already-matching cards, ownership, and what the player can see. Check the source's availability in the normal episode path. |
| Applying, replacing, and removing | Apply to a base card and replace an existing enhancement. Check what happens when another effect overwrites or removes it. Preserve the underlying rank, suit, physical identity, edition, seal, and permanent bonus unless the effect changes one of them. |
| Hand detection and scoring | Scoring versus non-scoring played cards, held cards, and discarded cards. Check rank and suit matching, scoring order, Chips and Mult, always-scoring rules, debuffs, and repeated triggers where relevant. |
| Joker, Boss, seal, and edition interactions | Check each distinct dependency such as rank, suit, face status, scoring membership, held effects, discard, destruction, or round-end triggers. Check combined modifiers where order matters. Reuse existing coverage for interactions owned by the same rule. |
| RNG, removal, and money | Check exact RNG stream, draw count, and success/failure for random effects. Check retriggers, debuffs, and invalid actions that must consume no RNG. Where relevant, check money timing, destruction order, callbacks, and removal of the correct physical copy. |
| Persistence and observation | Follow the card across pack close, draw, play or discard, blind completion, cash-out, next blind, and snapshot restore where relevant. Check physical versus public deck composition, ordering, hidden fields, and information available to the policy. |
| Effect on later offers | Check first gain, last loss, duplicate suppression, and refill if eligibility depends on owning that enhancement. Check that unrelated pools and offers are unaffected. |

### Cases specific to each enhancement

| Enhancement | Checks beyond the shared list |
| --- | --- |
| Bonus | +30 Chips on each qualifying scored trigger. Cover retriggers, debuff, and replacement. |
| Mult | +4 Mult on each qualifying scored trigger. Cover retriggers, debuff, replacement, and order relative to multiplication. |
| Wild | Suit matching for Flush-family hands, suit-sensitive Jokers, and suit Bosses. Check debuffed fallback to base suit, overlapping suit matches, and what remains after removal. |
| Glass | ?2 Mult when scored and the seeded shatter decision. Check retriggers, destruction callbacks, physical-copy identity, and the retained deck after both outcomes. |
| Steel | ?1.5 Mult while held. Check Red Seal and Mime repeats, held-card order, debuff, and moving the card from held to played. |
| Stone | +50 Chips and always-scoring membership. Check Stone-only and mixed hands, multiple Stones, rank/suit/face exclusions and exceptions, visible versus hidden base attributes, ordering, copying, destruction, base-face changes, and revealing the base face after replacement or removal. Check Stone-dependent Joker availability. |
| Gold | $3 while held at round end. Check Red Seal and Mime repeats, payout timing relative to interest and other end-of-round effects, debuff, and played or discarded cards. |
| Lucky | Separate seeded +20 Mult and $20 rolls. Check misses, each success, both successes, rerolls from retriggers, debuffs, Lucky Cat eligibility and growth, and Bull seeing money earned during scoring. |

### Verified coverage

These boxes track the remaining lifecycle audits. See the [technical coverage](HEADLESS_MECHANICS_CHECKLIST.md#technical-coverage) for effects already verified in isolation.

- **Bonus**
  - [x] Added Chips, replacement, and retriggers.
- **Mult**
  - [x] Added Mult, replacement, and retriggers.
- **Wild**
  - [x] Resolve suit-sensitive scoring on an active Wild card.
  - [x] Use the base suit for flush classification when Wild is debuffed, and apply all four static suit Boss debuffs.
- **Glass**
  - [x] Justice conversion, scoring, shatter, snapshot restore, cash-out reshuffle, and Pillar history. A seeded original Nine shatters while its identical copy survives.
- **Steel**
  - [x] Held multiplier, retriggers, and effect order.
- **Stone**
  - [x] Deal ordering, draw, discard identity, and single-Stone Play without Jokers in Small/Big Blinds, The Wall, and Violet Vessel.
  - [x] Base Joker +4 Mult and Raised Fist's held-card selection with one Stone.
  - [x] Splash, Photograph, and Scary Face scoring with one Stone.
  - [x] Even Steven, Fibonacci, Odd Todd, and Scholar ignore the underlying rank of one Stone.
  - [x] Greedy, Lusty, Wrathful, and Gluttonous Joker ignore the underlying suit of one Stone.
  - [x] The Psychic's five-card requirement and The Flint's base score reduction with one Stone.
  - [x] The Needle clears or ends the round on its only hand with one Stone.
  - [x] The Water scores one Stone and redraws while discards stay at zero.
  - [x] The Eye and The Mouth enforce hand-type restrictions on Stone-only High Card.
  - [x] Stone survives blind clear, snapshot restore, and cash-out in the permanent deck.
  - [x] 8 Ball skips the Tarot roll for a Stone with base rank 8.
  - [x] Stone ignores suit debuffs. The Plant applies and clears its face debuff using effective face status. Single-Stone Play scores with no Jokers.
  - [x] Stone facing and scoring under The Mark, The House, and The Fish.
  - [x] Single-Stone Play regressions for The Wheel, The Hook, The Manacle, The Pillar, and Verdant Leaf.
  - [x] Single-Stone tactical Joker scoring and callback regressions from CI run 48326198235.
  - [x] Two-Stone Play, DNA copy identity, and Mail-In Rebate's all-Stone fallback.
  - [x] Mixed-hand scoring ignores a Stone's underlying rank when checking for a Pair.
  - [x] Cryptid keeps Stone on both copies through pack cleanup.
  - [x] Immolate permanently removes a selected Stone.
  - [x] Supported Arcana picks replace Stone with Steel, Gold, or Glass on an eligible target.
  - [x] Standard Pack Stone offers expose visible modifiers while concealing rank and suit.
  - [x] Owned Stone observations conceal the base rank, suit, and original-suit metadata.
  - [x] Sigil and Ouija can change the concealed base card while keeping Stone.
  - [x] Familiar, Grim, and Incantation permanently remove a selected Stone.
  - [x] Vampire removes Stone and reveals the retained face. Policy scoring reports incomplete projections when the face is hidden.
  - [x] Acquire a plain Stone in Standard Pack, restore a snapshot, and score it in the next blind (CI 48731917212).
  - [x] Convert an eligible card with The Tower in an open Mega Arcana Pack.
  - [x] Restore an in-progress Arcana snapshot after The Tower.
  - [x] Score owned Stone with Foil, Holographic, Polychrome, Gold Seal, or Red Seal.
  - [x] Trigger Purple Seal on discard and Blue Seal at round end on owned Stone.
  - [x] Acquire unsealed Foil, Holographic, and Polychrome Stone from Standard Pack.
  - [x] Acquire unedited Gold Seal and Red Seal Stone from Standard Pack.
  - [x] Verify Tower conversion preserves supported editions and seals.
  - [x] Acquire Blue and Purple Seal Stone and resolve their callbacks.
  - [x] Acquire a Stone with both an edition and a seal and preserve both through restore and Play.
  - [x] Refresh Stone Joker pool eligibility when the permanent deck gains its first Stone or loses its last.
  - [x] Suppress duplicate Stone Joker offers during shop slot generation and extra-slot refill.
- **Gold**
  - [x] Pay held Gold and its Red Seal and Mime repeats before interest, including when Blue Seal Planet generation is capped.
- **Lucky**
  - [x] Seeded Mult and money rolls, including Red Seal retriggers and debuffed cards.
  - [x] Include the current hand?s Lucky payout in Bull scoring.
  - [x] Update Lucky Cat pool eligibility from the owned deck.

## Editions

These boxes track the remaining lifecycle audits. See the [technical coverage](HEADLESS_MECHANICS_CHECKLIST.md#technical-coverage) for effects already verified in isolation.

- **Foil**
  - [x] Apply Foil Chips on playing-card triggers, including Red Seal retriggers.
  - [x] Verify seeded base Joker shop pricing, Foil scoring, and sale.
  - [x] Preserve Foil on an Ankh copy of the base Joker.
- **Holographic**
  - [x] Apply Holographic Mult on playing-card triggers, including Red Seal retriggers.
  - [x] Verify base Joker shop and Buffoon acquisition, scoring, and sale.
- **Polychrome**
  - [x] Apply Polychrome after a playing card adds its own Mult.
  - [x] Verify base Joker pricing, scoring after its additive effect, sale, and Madness destruction.
- **Negative**
  - [x] Fill a sixth slot with a Negative base Joker and release it on sale.
  - [x] Release capacity on destruction and clear Negative on an Ankh copy.
  - [x] Restore the edition, slot grant, and Joker order.
  - [x] Keep Ectoplasm hand penalties through pack exit, deal, cash-out, and sale.
  - [x] Exclude Negative from Standard Pack playing-card offers.
  - [ ] Negative consumables and Perkeo remain with their owning lifecycle.
