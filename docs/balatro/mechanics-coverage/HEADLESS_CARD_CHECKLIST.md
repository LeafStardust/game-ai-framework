# Balatro cards and modifiers checklist

[Back to the progress overview](HEADLESS_MECHANICS_CHECKLIST.md)

Each row describes the current headless boundary and the next verification needed. **Verified in a pack** means the effect has evidence in that context. Held use and full run coverage are tracked separately.

## Tarot

| Card | Effect to verify | Headless status |
| --- | --- | --- |
| The Fool | Copy the last Tarot or Planet into a free held slot | Held and immediate Arcana use verified within capacity guards. |
| The Magician | Apply Lucky to up to two selected cards | Immediate and held targeting audit open. |
| The High Priestess | Generate up to two Planets | Held and immediate Arcana use verified within capacity guards. |
| The Empress | Apply Mult to up to two selected cards | Immediate and held targeting audit open. |
| The Emperor | Generate up to two Tarots | Held and immediate Arcana use verified, including visible-offer suppression. |
| The Hierophant | Apply Bonus to up to two selected cards | Immediate and held targeting audit open. |
| The Lovers | Apply Wild to one selected card | Immediate and held targeting audit open. |
| The Chariot | Apply Steel to one selected card | Immediate Arcana use verified for supported targets. Held use remains open. |
| Justice | Apply Glass to one selected card | Immediate Arcana use verified on supported added cards. Original-card shatter and held use remain open. |
| The Hermit | Double money up to a gain of $20 | Held and immediate Arcana use verified. |
| The Wheel of Fortune | Roll a Joker edition | Audit eligible Jokers, RNG, odds, edition pricing, and capacity effects. |
| Strength | Raise up to two cards by one rank | Audit target order, Ace wrap, and the resulting deck. |
| The Hanged Man | Destroy up to two selected cards | Audit permanent removal and dependent callbacks. |
| Death | Convert the left card into the right card | Audit selection order and copied attributes. |
| Temperance | Pay Joker sell value up to $50 | Held and immediate Arcana use verified with exact sell values. |
| The Devil | Apply Gold to one selected card | Immediate Arcana use verified for supported targets. Held use remains open. |
| The Tower | Apply Stone to one selected card | **Active.** Acquisition remains guarded pending deal, play, and discard verification. |
| The Star | Convert up to three cards to Diamonds | Audit target counts, retained identity, and suit-dependent effects. |
| The Moon | Convert up to three cards to Clubs | Audit target counts, retained identity, and suit-dependent effects. |
| The Sun | Convert up to three cards to Hearts | Audit target counts, retained identity, and suit-dependent effects. |
| Judgement | Generate a Joker in a vacant slot | Held and immediate Arcana use verified for supported generated Jokers. |
| The World | Convert up to three cards to Spades | Audit target counts, retained identity, and suit-dependent effects. |

## Spectrals

All 18 centers have a guarded immediate effect. The remaining work includes held-use parity and cases outside the current guards.

| Card | Effect verified in the admitted slice | Remaining focus |
| --- | --- | --- |
| Familiar | Destroy one card and create three enhanced face cards | Glass shatter and card callbacks. |
| Grim | Destroy one card and create two enhanced Aces | Glass shatter and card callbacks. |
| Incantation | Destroy one card and create four enhanced numbered cards | Glass shatter and card callbacks. |
| Talisman | Apply or replace Gold Seal | Held targeting and downstream payouts. |
| Aura | Apply a seeded edition to one editionless card | Held targeting and edition interactions. |
| Wraith | Generate a supported Rare Joker and set cash to zero | Unsupported Joker outcomes and editions. |
| Sigil | Convert hand suits to one seeded suit | Unsupported targets and suit interactions. |
| Ouija | Convert hand ranks and reduce hand size | Unsupported targets and capacity interactions. |
| Ectoplasm | Apply Negative and increase the hand-size penalty | Capacity limits, pricing, and Joker variants. |
| Immolate | Destroy up to five seeded hand cards and pay $20 | Glass shatter and destruction callbacks. |
| Ankh | Copy a supported unedited Joker and destroy other non-Eternal Jokers | Edition and removal variants and full-area cases. |
| Deja Vu | Apply or replace Red Seal | Held targeting and retrigger combinations. |
| Hex | Apply Polychrome and destroy other non-Eternal Jokers | Edited removals and unsupported lifecycles. |
| Trance | Apply or replace Blue Seal | Held targeting and round-end Planet generation. |
| Medium | Apply or replace Purple Seal | Held targeting and discard Tarot generation. |
| Cryptid | Add two permanent copies of a supported card | Unsupported sources and acquisition callbacks. |
| The Soul | Seeded Legendary acquisition, admitting unedited Triboulet | Remaining Legendary outcomes and editions. |
| Black Hole | Level all twelve hands | Audit remaining acquisition paths and interactions. |

## Planets and poker hands

Mega Celestial immediate picks and guarded held Planet use have evidence. Verify secret-hand unlocks, Observatory, and pack entry separately.

| Planet | Hand |
| --- | --- |
| Pluto | High Card |
| Mercury | Pair |
| Uranus | Two Pair |
| Venus | Three of a Kind |
| Saturn | Straight |
| Jupiter | Flush |
| Earth | Full House |
| Mars | Four of a Kind |
| Neptune | Straight Flush |
| Planet X | Five of a Kind |
| Ceres | Flush House |
| Eris | Flush Five |

## Seals

| Seal | What remains to check across the lifecycle |
| --- | --- |
| Gold | Scored-card payout, retriggers, and copied seals. |
| Red | Played and held retriggers, including Joker and edition combinations. |
| Blue | Round-end Planet, last-hand authority, and held capacity. |
| Purple | Discard Tarot generation, capacity, and pool suppression. |

## Enhancements

| Enhancement | What remains to check across the lifecycle |
| --- | --- |
| Bonus | Added Chips, replacement, and retriggers. |
| Mult | Added Mult, replacement, and retriggers. |
| Wild | Suit matching under Boss debuffs and suit-sensitive Jokers. |
| Glass | Scoring and shatter, especially permanent removal of an original card. |
| Steel | Held multiplier, retriggers, and effect order. |
| Stone | Active deal, play, and discard audit. Face detection and audited rank-sensitive Jokers already use effective rank. |
| Gold | Held round-end payout and callback order. |
| Lucky | Seeded Mult and money rolls and downstream Joker callbacks. |

## Editions

| Edition | What remains to check across the lifecycle |
| --- | --- |
| Foil | Card and Joker Chip scoring, creation, pricing, and copy order. |
| Holographic | Card and Joker Mult scoring, creation, pricing, and copy order. |
| Polychrome | Multiplier timing, pricing, copying, and destruction. |
| Negative | Added capacity, eligible item types, pricing, copying, and removal. |
