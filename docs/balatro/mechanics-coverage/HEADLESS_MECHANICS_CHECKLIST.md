# Balatro mechanics progress

**Current scope is Red Deck / White Stake.** We are verifying that the agent can
observe the information a player sees, choose legal actions, and get the
correct outcome. Other decks and higher stakes are on hold. Training stays paused.

## Where we are now

**The Tower is the active task.** The simulator already handles Stone-aware
face detection and the audited rank-sensitive Joker effects. The next step is
verifying that a Stone card survives deal, play, and discard with the correct
identity, ordering, and effects. The Tower pick remains guarded until then.

The latest verified checkpoint logged **4,269 passed and 1,621 deselected**.
[CI run](https://github.com/LeafStardust/game-ai-framework/actions/runs/47789066992)

## Detailed checklists

| Area | Progress at a glance | Open the list |
| --- | --- | --- |
| Jokers | 58 of 150 have verified generated shop acquisition for supported variants. Effects, callbacks, and interactions have their own coverage. | [All 150 Jokers](HEADLESS_JOKER_CHECKLIST.md) |
| Tarot | Several immediate Arcana effects are verified. The Tower is active, and multi-card and held effects still need audits. | [All 22 Tarots](HEADLESS_CARD_CHECKLIST.md#tarot) |
| Spectrals | All 18 have guarded immediate effects. Held use and additional variants remain open. | [All 18 Spectrals](HEADLESS_CARD_CHECKLIST.md#spectrals) |
| Planets and poker hands | Immediate Mega Celestial picks are verified. Secret-hand and other interactions still need audits. | [All 12 Planets and hands](HEADLESS_CARD_CHECKLIST.md#planets-and-poker-hands) |
| Card modifiers | Individual effects have evidence. Interactions across scoring, targeting, copying, and removal still need coverage. | [Seals](HEADLESS_CARD_CHECKLIST.md#seals), [Enhancements](HEADLESS_CARD_CHECKLIST.md#enhancements), [Editions](HEADLESS_CARD_CHECKLIST.md#editions) |
| Run systems | Includes packs, Tags, Vouchers, economy, Bosses, progression, and the agent interface. | [Run systems checklist](HEADLESS_SYSTEMS_CHECKLIST.md), [Voucher audit](BALATRO_VOUCHER_REDEMPTION_AUDIT.md), [Boss audit](../live-agent-design/BALATRO_BOSS_MECHANICS_AUDIT.md) |
| Future decks and stakes | Includes deck-specific rules and Eternal, Perishable, and Rental Jokers. | [On-hold checklist](HEADLESS_SYSTEMS_CHECKLIST.md#future-deck-and-stake-coverage-on-hold) |

## How to read progress

Read each item in context. A verified shop acquisition, immediate pack effect,
or scoring rule establishes that specific behavior. The detailed checklists
show the remaining uses and interactions where they are known. The
[roadmap](../../../ROADMAP.md) is the source of truth for the active task, and the
[coverage inventory](HEADLESS_MECHANICS_COVERAGE.md) records technical boundaries.

Once mechanics coverage is ready, the [Strategy Catalogue](../strategy-books/BALATRO_STRATEGY_CATALOGUE.md)
and [Strategy Contributions](../strategy-books/BALATRO_STRATEGY_CONTRIBUTIONS.md) guide evaluation
by average actual Antes cleared per strategy.
