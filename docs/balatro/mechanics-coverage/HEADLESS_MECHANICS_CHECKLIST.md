# Balatro mechanics progress

**Current scope is Red Deck / White Stake.** We are verifying that the agent can
observe the information a player sees, choose legal actions, and get the
correct outcome. Other decks and higher stakes are on hold. Training stays paused.

## Current task

See the [roadmap](../../../ROADMAP.md#exact-active-task) for the active task and
verified implementation checkpoint.

See the [section order](../../../ROADMAP.md#mechanics-progression) for what comes after Enhancements.

## Detailed checklists

| Area | Progress at a glance | Open the list |
| --- | --- | --- |
| Jokers | 58 of 150 have verified generated shop acquisition for supported variants. Effects, callbacks, and interactions have their own coverage. | [All 150 Jokers](HEADLESS_JOKER_CHECKLIST.md) |
| Tarot | Several immediate Arcana effects are verified. Multi-card and held effects still need audits. | [All 22 Tarots](HEADLESS_CARD_CHECKLIST.md#tarot) |
| Spectrals | All 18 have guarded immediate effects. Held use and additional variants remain open. | [All 18 Spectrals](HEADLESS_CARD_CHECKLIST.md#spectrals) |
| Planets and poker hands | Immediate Mega Celestial picks are verified. Secret-hand and other interactions still need audits. | [All 12 Planets and hands](HEADLESS_CARD_CHECKLIST.md#planets-and-poker-hands) |
| Card modifiers | Individual effects have evidence. Interactions across scoring, targeting, copying, and removal still need coverage. | [Seals](HEADLESS_CARD_CHECKLIST.md#seals), [Enhancements](HEADLESS_CARD_CHECKLIST.md#enhancements), [Editions](HEADLESS_CARD_CHECKLIST.md#editions) |
| Run systems | Includes packs, Tags, Vouchers, economy, Bosses, progression, and the agent interface. | [Run systems checklist](HEADLESS_SYSTEMS_CHECKLIST.md), [Voucher audit](BALATRO_VOUCHER_REDEMPTION_AUDIT.md), [Boss checklist](HEADLESS_BOSS_CHECKLIST.md), [Boss audit](../live-agent-design/BALATRO_BOSS_MECHANICS_AUDIT.md) |
| Future decks and stakes | Includes deck-specific rules and Eternal, Perishable, and Rental Jokers. | [On-hold checklist](HEADLESS_SYSTEMS_CHECKLIST.md#future-deck-and-stake-coverage-on-hold) |

## How to read progress

Read each item in context. A verified shop acquisition, immediate pack effect,
or scoring rule establishes that specific behavior. The detailed checklists
put audit notes alongside the existing entries. Before testing a mechanic,
record which cases apply, which have named evidence, and the expected result
of each remaining case. The notes describe the audit scope. Checked boxes and
linked CI runs record verification. The
[roadmap](../../../ROADMAP.md) is the source of truth for the active task, and the
[technical coverage](#technical-coverage) below records implementation boundaries.

Once mechanics coverage is ready, the [Strategy Catalogue](../strategy-books/BALATRO_STRATEGY_CATALOGUE.md)
and [Strategy Contributions](../strategy-books/BALATRO_STRATEGY_CONTRIBUTIONS.md) guide evaluation
by average actual Antes cleared per strategy.

## Technical coverage

Parity reference for the supported transitions and their code owners.
See the [pinned vanilla source](https://github.com/GladdonT/balatro-source-code/tree/895ab3a25bc6f513fa80885eb59951bf8e76bc55).

### Jokers

**Implemented.** The [Joker checklist](HEADLESS_JOKER_CHECKLIST.md) verifies 58 of 150 generated shop acquisitions for their supported variants.

**Boundaries and evidence.** 92 are outside verified acquisition support. Generation, effects, callbacks, and downstream combinations must be tracked independently.

### Cards and modifiers

**Implemented.** [Play](../../../games/balatro/env/play_transition.py), [discard and tactical dispatch](../../../games/balatro/env/tactical_transition.py), and [card removal](../../../games/balatro/env/card_removal.py) own admitted state changes.

**Boundaries and evidence.** End-to-end enhancement, edition, seal, retrigger, and modifier combinations still need an item-level audit across scoring, creation, and destruction.

### Consumables

**Implemented.** [Generation](../../../games/balatro/env/consumable_generation.py) and shop acquisition own admitted pools. [Strategic use](../../../games/balatro/env/consumable_use.py) supports guarded held Planets, The Hermit, Temperance, The Fool, The Emperor, The High Priestess, Judgement, and Wraith.

**Boundaries and evidence.** Other Tarot and Spectral use and targeting remain outside that action boundary. Generation or purchase does not verify use.

### Packs

**Implemented.** [Pack transitions](../../../games/balatro/env/pack.py) own paid ordinary Buffoon and free Mega Buffoon Tag entry, admitted picks, and the guarded skip path. Mega Buffoon offers expose four Jokers and two picks. [Mega Standard generation](../../../games/balatro/env/standard_pack_generation.py) produces five exact seeded playing-card offers. Observation v12 exposes all five in order, and action v3 supports the fifth pick index. [Normal Spectral generation](../../../games/balatro/env/spectral_inventory.py) produces two ordered seeded offers for Ethereal.

**Boundaries and evidence.** Standard Tag opens a free Mega Standard Pack and admits Base, Gold, Bonus, Mult, Steel, Wild, and Lucky picks with no edition, Foil, Holographic, or Polychrome and with no seal or any of the four verified seals. Added Glass cards have verified scoring and permanent removal on a seeded break. Stone scoring order is verified in isolation. Stone acquisition still requires exact rank comparison and card lifecycle coverage. Other Standard modifiers, non-Standard/non-Buffoon pack transitions, Joker editions, and resource-mutating Buffoon acquisitions remain outside the admitted transition surface.

Ethereal's [temporary hand draw and return](../../../games/balatro/env/round_zones.py) are verified for the retained pre-blind physical deck. Observation v13 exposes the hand and both ordered Spectral offers, including the Soul and Black Hole.

Immediate Black Hole, Wraith, and The Soul effects are verified in isolation. The Soul admits unedited Triboulet. Talisman, Deja Vu, Trance, and Medium apply or replace seals on the temporary hand. Aura applies a seeded edition to one visible editionless card. Cryptid adds two permanent copies within its supported card and callback boundary. Immolate destroys up to five seeded hand cards and adds $20 within its guarded destruction boundary. Familiar, Grim, and Incantation replace a seeded hand card with enhanced cards in exact creation order. Sigil and Ouija convert the temporary hand while preserving original suit and creation order. Ouija reduces hand size.

Ectoplasm adds Negative to a seeded editionless Joker and escalates the hand-size penalty within supported capacity. Hex applies seeded Polychrome and removes other non-Eternal Jokers within the verified removal boundary.

Ankh copies supported unedited Jokers and uses the same destruction boundary. [Mega Celestial generation](../../../games/balatro/env/celestial_pack_generation.py) has five seeded offers with Telescope, suppression, and Black Hole. Observation v14 exposes both Mega Celestial pick states, including Black Hole.

Immediate Planet and Black Hole picks are verified through the pack engine. [Mega Arcana generation](../../../games/balatro/env/arcana_pack_generation.py) produces five seeded offers with held-card suppression, The Soul, and Omen Globe. Observation v15 exposes their ordered offers and both pick states.

Immediate Hermit, Temperance, Fool, Emperor, High Priestess, Judgement, The Soul, and supported targeted and untargeted Omen Globe picks are verified in the pack engine.

The Meteor center resolver accepts authoritative variant results. Headless entry remains guarded because the global draw is unavailable.

Guarded Ethereal entry, skip, and supported untargeted and single-card targeted picks are available. Action v4 exposes the offer and visible hand indices. Owned-Joker snapshots remain unavailable.

### Vouchers

**Implemented.** [Voucher capabilities](../../../games/balatro/env/voucher_capabilities.py) list exact consequences by boundary. Voucher Tag supports up to two extra shop offers with a separate RNG stream and visible-offer suppression.

**Boundaries and evidence.** Larger stacks exceed the current schema. Blank fallback after Tag suppression requires retained metadata. See the [32-Voucher audit](BALATRO_VOUCHER_REDEMPTION_AUDIT.md) for redemption coverage.

### Tags

**Implemented.** [Tag selection](../../../games/balatro/env/tag_selection.py) owns generation. [Skip](../../../games/balatro/env/skip_blind.py) admits Small and Big Blinds with Economy, Speed, Handy, Garbage, Double, Investment, Juggle, D6, Coupon, Voucher, Boss, Top-up, Uncommon, Rare, or guarded Ethereal. Orbital applies an authoritative retained target. Top-up acquires supported Common Jokers when slots are available. Uncommon and Rare replace main-shop offers with free Jokers in Tag order, retaining unused copies for later fills. Foil, Holographic, Polychrome, and Negative Tags make eligible unedited Joker offers free. Edition purchases remain guarded.

**Boundaries and evidence.** Handy and Garbage require retained run counters. Orbital target generation is open. Oversized Juggle and Voucher stacks and unsupported Top-up results stay outside the mask. Forced offers still use the existing Joker purchase gates. Pending Juggle and retained Orbital target are available in backend info, with PPO encoding open.

### Bosses

**Implemented.** [Blind selection](../../../games/balatro/env/select_blind.py) dispatches every vanilla Boss name through guarded owners.

**Boundaries and evidence.** Name coverage alone does not prove every modifier interaction, disable path, or resource mutation through play and cash-out.

### Economy

**Implemented.** [Reroll](../../../games/balatro/env/shop_reroll.py), ordinary [round end](../../../games/balatro/env/round_end.py), and [Boss cash-out](../../../games/balatro/env/boss_cash_out.py) own admitted pricing and payouts. D6 changes reroll prices and Coupon makes the original main offers and Boosters free once per shop.

**Boundaries and evidence.** Chaos free rerolls and unowned payout interactions need explicit ownership. Money Tree live parity remains held. PPO reroll-price encoding remains open.

### Round progression

**Implemented.** [Blind progression](../../../games/balatro/env/blind_progression.py), [round lifecycle](../../../games/balatro/env/round_lifecycle.py), and [backend dispatch](../../../games/balatro/env/episode_backend.py) own the supported normal run through Ante 8, including both ordinary skip boundaries for admitted Tags.

**Boundaries and evidence.** Unsupported Tag effects and other progression paths require exact ownership.

### Agent interface and recent effects

The agent's [action contract](../../../games/balatro/env_contract.py) and
[public observation](../../../games/balatro/env/observation_encoding.py) are
independent gates. A mechanic can be represented in game state while still
having no legal agent action. Treat rows without item-level evidence as open.

Mega Arcana supports The Chariot and The Devil on admitted targets and Justice on added cards. The Tower's first Arcana acquisition slice is pending CI. Baron and Shoot the Moon ignore the underlying rank of held Stone cards, including retriggers. The Mark and The Plant share Stone-aware face detection, and audited rank-sensitive Jokers use effective rank.
