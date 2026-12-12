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

Before auditing each entry, note which checks apply and which regressions already cover them. Record the starting state, action, and expected result for each gap. Across all eight entries, consider acquisition and target legality, the normal episode path, replacement and modifier preservation, scoring and triggers, Joker and Boss interactions, RNG and callbacks, deck identity and observation through restore and the next blind, and any effect on later offers. Checkboxes record verified coverage.

- **Bonus**. Check +30 Chips on each scored trigger, including retriggers, debuff, and replacement.
  - [x] Added Chips, replacement, and retriggers.
- **Mult**. Check +4 Mult on each scored trigger, including retriggers, debuff, replacement, and order relative to ?Mult.
  - [x] Added Mult, replacement, and retriggers.
- **Wild**. Check overlapping suit matches in Flush-family hands and interactions with suit-sensitive Jokers and Bosses. Cover debuffed fallback and the base suit after replacement or removal.
  - [x] Resolve suit-sensitive scoring on an active Wild card.
  - [x] Use the base suit for flush classification when Wild is debuffed, and apply all four static suit Boss debuffs.
- **Glass**. Check ?2 Mult and both seeded shatter outcomes, retriggers, destruction callbacks, removal of the correct physical copy, and the retained deck.
  - [x] Justice conversion, scoring, shatter, snapshot restore, cash-out reshuffle, and Pillar history. A seeded original Nine shatters while its identical copy survives.
- **Steel**. Check ?1.5 Mult while held, Red Seal and Mime repeats, held-card order, debuff, and moving the card from held to played.
  - [x] Held multiplier, retriggers, and effect order.
- **Stone**. Check +50 Chips and always-scoring membership in Stone-only and mixed hands with one or more Stones. Cover rank, suit, and face exclusions and exceptions, hidden base fields, ordering, copying, destruction, changing the base face, and revealing it on removal. Check Stone-dependent shop eligibility.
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
- **Gold**. Check $3 while held at round end, Red Seal and Mime repeats, debuff, played or discarded cards, and payout order relative to interest and other round-end effects.
  - [x] Pay held Gold and its Red Seal and Mime repeats before interest, including when Blue Seal Planet generation is capped.
- **Lucky**. Check seeded +20 Mult and $20 rolls separately, including neither, either, or both landing. Cover retriggers, debuff, Lucky Cat eligibility and growth, and Bull seeing money earned during scoring.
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
