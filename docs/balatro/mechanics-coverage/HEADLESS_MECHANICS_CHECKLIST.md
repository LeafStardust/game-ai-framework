# Balatro mechanics progress

**Current scope is Red Deck / White Stake.** We are verifying that the agent can
observe the information a player sees, choose legal actions, and get the
correct outcome. Other decks and higher stakes are on hold. Training stays paused.

## Current task

All 13 sections have verified cases within the scope below. The remaining
holds and exclusions are listed in the [roadmap](../../../ROADMAP.md#held-work).
The tests establish mechanics coverage. They do not measure how far a policy plays.

See the [roadmap](../../../ROADMAP.md#exact-active-task) for the active task and
verified implementation checkpoint.

See the [development order](../../../ROADMAP.md#mechanics-progression) for the sequence of audits.

## Detailed checklists

| Roadmap section | Progress at a glance | Checklist |
| --- | --- | --- |
| 1. Enhancements | Verified within the admitted Red/White lifecycle. | [Enhancements](HEADLESS_CARD_CHECKLIST.md#enhancements) |
| 2. Seals | Verified scoring, retriggers, discard, round-end effects, and reward snapshots within scope. | [Seals](HEADLESS_CARD_CHECKLIST.md#seals) |
| 3. Editions | Base Joker editions and Negative slot capacity verified within scope. | [Editions](HEADLESS_CARD_CHECKLIST.md#editions) |
| 4. Tarot | Verified for admitted sources, targets and Boss contexts. Automatic Charm and active-hand Judgement remain guarded. | [All 22 Tarots](HEADLESS_CARD_CHECKLIST.md#tarot) |
| 5. Spectral | Verified within the admitted scope. All 16 regular rewards restore. The Soul and Black Hole are special offers. See held work for Joker and Boss dependencies. | [All 18 Spectrals](HEADLESS_CARD_CHECKLIST.md#spectrals) |
| 6. Planets and poker hands | Verified within the admitted scope. All 12 hands, Planet acquisition and use, Observatory, and known Meteor variants are covered. See held work for dependencies. | [All 12 Planets and hands](HEADLESS_CARD_CHECKLIST.md#planets-and-poker-hands) |
| 7. Jokers | 150 of 150 rows complete for listed variants. All 145 ordinary purchases verified with required inputs. The Soul covers five Legendaries. | [All 150 Jokers](HEADLESS_JOKER_CHECKLIST.md) |
| 8. Booster packs | All 32 paid centers verified for entry, restore, skip and return. Automatic Charm and Meteor variants belong to Section 10. | [Booster packs](HEADLESS_SYSTEMS_CHECKLIST.md#booster-packs) |
| 9. Vouchers | All 32 redemption paths have supported cases. Ordinary offers survive until redemption or Boss defeat. | [Vouchers](HEADLESS_SYSTEMS_CHECKLIST.md#vouchers) |
| 10. Tags | All 24 Tag positions checked. Common acquisitions, forced offer cases and payout timing verified with required inputs. | [Tags](HEADLESS_SYSTEMS_CHECKLIST.md#tags) |
| 11. Shop and economy | Pricing, rerolls and payouts verified within scope. Money Tree live parity held. | [Economy](HEADLESS_SYSTEMS_CHECKLIST.md#economy) |
| 12. Blinds and Bosses | 28/28 named Boss lifecycles verified within the listed boundaries. | [Headless Boss checklist](HEADLESS_BOSS_CHECKLIST.md) |
| 13. Run progression | Verified within scope. Includes exhausted decks, pack returns, terminal observations and restores. | [Progression](HEADLESS_SYSTEMS_CHECKLIST.md#blinds-bosses-and-progression) |

[Agent observations and actions](HEADLESS_SYSTEMS_CHECKLIST.md#agent-observations-and-actions) apply across sections. [Future decks and stakes](HEADLESS_SYSTEMS_CHECKLIST.md#future-deck-and-stake-coverage-on-hold) are on hold.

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

### Cards and modifiers

**Implemented.** [Play](../../../games/balatro/env/play_transition.py), [discard and tactical dispatch](../../../games/balatro/env/tactical_transition.py), and [card removal](../../../games/balatro/env/card_removal.py) own admitted state changes.

**Boundaries and evidence.** End-to-end enhancement, edition, seal, retrigger, and modifier combinations still need an item-level audit across scoring, creation, and destruction.

### Consumables

**Implemented.** [Generation](../../../games/balatro/env/consumable_generation.py) and shop acquisition own admitted pools. [Strategic use](../../../games/balatro/env/consumable_use.py) supports guarded held Planets, The Hermit, Temperance, The Fool, The Emperor, The High Priestess, Judgement, Wheel of Fortune, Wraith and the supported Joker effects of Ankh, Hex and Ectoplasm.

[Tactical use](../../../games/balatro/env/tactical_transition.py) supports held Planets without a target and the four seal Spectrals, Aura and Cryptid on a face-up card. Ten regular Spectrals have guarded no-target uses during ordinary blinds. The frozen planner can apply a Red Seal before playing its final hand. A Stone target is selectable without exposing its base.

**Boundaries and evidence.** Held Wraith covers the shop, supported ordinary hands and Arcana or Spectral packs with retained hands. Keep unsupported Joker outcomes and unverified Boss interactions unavailable. Generation or purchase does not verify use.

### Jokers

**Implemented.** The [Joker checklist](HEADLESS_JOKER_CHECKLIST.md) covers 145 ordinary shop acquisitions and five Legendaries through The Soul. Observation v20 exposes To Do List targets in shops and Buffoon packs. Action v11 retains main-shop sales across 183 held slots.

**Boundaries and evidence.** To Do List requires explicit hand order. Seed-only purchase stays masked. The Soul covers all five Legendaries with and without editions. Generation, effects, callbacks, and downstream combinations must be tracked independently.

### Packs

[Pack transitions](../../../games/balatro/env/pack.py) own entry, legal picks, skip, and return. The run-system checklist tracks [remaining pack work](HEADLESS_SYSTEMS_CHECKLIST.md#booster-packs). The card checklist tracks [Tarot](HEADLESS_CARD_CHECKLIST.md#tarot), [Spectral](HEADLESS_CARD_CHECKLIST.md#spectrals), and [Planet](HEADLESS_CARD_CHECKLIST.md#planets-and-poker-hands) effects.

- **Buffoon.** Paid Normal, Jumbo and Mega packs and the free Mega Buffoon Tag use the supported Joker acquisition and capacity rules.
- **Standard.** Paid Standard packs and the free Mega Standard Tag preserve deck insertion order and card modifiers. Supported modifiers and their downstream coverage are tracked under [seals, enhancements, and editions](HEADLESS_CARD_CHECKLIST.md#seals).
- **Spectral.** Paid Normal, Jumbo and Mega packs and the free Ethereal pack use a [temporary hand](../../../games/balatro/env/round_zones.py). Individual effects retain their card, Joker, and callback guards.
- **Celestial.** Paid Normal, Jumbo and Mega packs support Coupon and Astronomer pricing. [Celestial generation](../../../games/balatro/env/celestial_pack_generation.py) and immediate Planet and Black Hole picks are verified in the pack engine. Meteor opens both verified variants when the unkeyed result is available. Picks and skips survive restore.
- **Arcana.** Normal, Jumbo, and Mega packs can be bought from ordinary shops with exact offers and temporary-hand return. [Generation](../../../games/balatro/env/arcana_pack_generation.py) covers held-card suppression, The Soul, and Omen Globe within its supported inputs. Picks that would leave an unsupported next-blind deck stay guarded in paid packs. Charm requires an authoritative variant result.

### Vouchers

**Implemented.** [Voucher capabilities](../../../games/balatro/env/voucher_capabilities.py) list exact consequences by boundary. Voucher Tag supports up to 31 extra shop offers with a separate RNG stream and visible-offer suppression.

**Boundaries and evidence.** Larger stacks exceed the current schema. Blank fallback uses retained metadata. Unknown Blank counts or missing threshold authority block redemption. See the [32-Voucher audit](BALATRO_VOUCHER_REDEMPTION_AUDIT.md) for redemption coverage.

### Tags

**Implemented.** [Tag selection](../../../games/balatro/env/tag_selection.py) owns generation. [Skip](../../../games/balatro/env/skip_blind.py) admits Small and Big Blinds with Economy, Speed, Handy, Garbage, Double, Investment, Juggle, D6, Coupon, Voucher, Boss, Top-up, Uncommon, Rare, or guarded Ethereal. Orbital applies an authoritative retained target. Top-up acquires supported Common Jokers when slots are available. Uncommon and Rare replace main-shop offers with free Jokers in Tag order, retaining unused copies for later fills. Foil, Holographic, Polychrome, and Negative Tags make eligible unedited Joker offers free. Edition purchases remain guarded.

**Boundaries and evidence.** Handy and Garbage require retained run counters. Orbital caches Small, Big and Boss targets per Ante with observed hand order. Oversized Juggle and Voucher stacks and unsupported Top-up results stay outside the mask. Forced offers still use the existing Joker purchase gates. Observation v24 includes pending counts and visible Orbital targets. Queue order remains in backend info.

### Economy

**Implemented.** [Reroll](../../../games/balatro/env/shop_reroll.py), ordinary [round end](../../../games/balatro/env/round_end.py), and [Boss cash-out](../../../games/balatro/env/boss_cash_out.py) own admitted pricing and payouts. D6 changes reroll prices and Coupon makes the original main offers and Boosters free once per shop.

**Boundaries and evidence.** Chaos preserves the scheduled price and refreshes at the next shop. Observation v24 reports the effective price. Money Tree live parity remains held.

### Bosses

**Implemented.** [Blind selection](../../../games/balatro/env/select_blind.py) dispatches every vanilla Boss name through guarded owners.

**Boundaries and evidence.** The [seeded matrix](../../../tests/balatro/test_balatro_env_r4_boss_lifecycle_matrix.py) checks all 28 active and disabled through loss and victory. See the [Boss checklist](HEADLESS_BOSS_CHECKLIST.md) for verified interactions and exclusions.

### Round progression

**Implemented.** [Blind progression](../../../games/balatro/env/blind_progression.py), [round lifecycle](../../../games/balatro/env/round_lifecycle.py), and [backend dispatch](../../../games/balatro/env/episode_backend.py) own the supported normal run through Ante 8, including both ordinary skip boundaries for admitted Tags.

**Boundaries and evidence.** Five pack Tags return to the next choice after a skip. Fresh runs retain
the initial shuffle and shop exit preserves physical order. Unknown pack
variants stay unavailable. Exhausting the hand and draw pile settles the
round even with hands left. Both terminal outcomes encode with no legal
agent action.

### Agent interface and recent effects

The agent's [action contract](../../../games/balatro/env_contract.py) and
[public observation](../../../games/balatro/env/observation_encoding.py) are
independent gates. A mechanic can be represented in game state while still
having no legal agent action. Treat rows without item-level evidence as open.

See the card entries for verified targeted Tarot effects and the
[roadmap](../../../ROADMAP.md#exact-active-task) for the current action audit.
