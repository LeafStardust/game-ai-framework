# Red Deck / White Stake headless mechanics coverage

This inventory records which transitions the agent can reach. An exact
implementation of one effect does not establish support for its generation,
acquisition, lifecycle, or interaction with another mechanic. Use the
[roadmap](../../ROADMAP.md) for the active batch and the
[pinned vanilla source](https://github.com/GladdonT/balatro-source-code/tree/895ab3a25bc6f513fa80885eb59951bf8e76bc55)
for parity.

| Area | Current exact boundary | Partial or missing coverage |
| --- | --- | --- |
| Jokers | The [Joker checklist](HEADLESS_JOKER_CHECKLIST.md) verifies 58 of 150 generated shop acquisitions for their supported variants. | 92 are outside verified acquisition support. Generation, effects, callbacks, and downstream combinations must be tracked independently. |
| Cards and modifiers | [Play](../../games/balatro/env/play_transition.py), [discard and tactical dispatch](../../games/balatro/env/tactical_transition.py), and [card removal](../../games/balatro/env/card_removal.py) own admitted state changes. | End-to-end enhancement, edition, seal, retrigger, and modifier combinations still need an item-level audit across scoring, creation, and destruction. |
| Consumables | [Generation](../../games/balatro/env/consumable_generation.py) and shop acquisition own admitted pools. [Strategic use](../../games/balatro/env/consumable_use.py) supports the guarded held-Planet path. | Tarot and Spectral strategic use and targeting are outside that action boundary. Generation or purchase does not verify use. |
| Packs | [Pack transitions](../../games/balatro/env/pack.py) own paid ordinary Buffoon and free Mega Buffoon Tag entry, admitted picks, and the guarded skip path. Mega Buffoon offers expose four Jokers and two picks. [Mega Standard generation](../../games/balatro/env/standard_pack_generation.py) produces five exact seeded playing-card offers. | Standard and other non-Buffoon pack transitions, Joker editions, and resource-mutating Buffoon acquisitions remain outside the admitted transition surface. Owned-Joker snapshots remain unavailable. |
| Vouchers | [Voucher capabilities](../../games/balatro/env/voucher_capabilities.py) list exact consequences by boundary. Voucher Tag supports up to two extra shop offers with a separate RNG stream and visible-offer suppression. | Larger stacks exceed the current schema. Blank fallback after Tag suppression requires retained metadata. See the [32-Voucher audit](BALATRO_VOUCHER_REDEMPTION_AUDIT.md) for redemption coverage. |
| Tags | [Tag selection](../../games/balatro/env/tag_selection.py) owns generation. [Skip](../../games/balatro/env/skip_blind.py) admits Small and Big Blinds with Economy, Speed, Handy, Garbage, Double, Investment, Juggle, D6, Coupon, Voucher, Boss, Top-up, Uncommon, or Rare. Orbital applies an authoritative retained target. Top-up acquires supported Common Jokers when slots are available. Uncommon and Rare replace main-shop offers with free Jokers in Tag order, retaining unused copies for later fills. Foil, Holographic, Polychrome, and Negative Tags make eligible unedited Joker offers free. Edition purchases remain guarded. | Handy and Garbage require retained run counters. Orbital target generation is open. Oversized Juggle and Voucher stacks and unsupported Top-up results stay outside the mask. Forced offers still use the existing Joker purchase gates. Pending Juggle and retained Orbital target are available in backend info, with PPO encoding open. |
| Bosses | [Blind selection](../../games/balatro/env/select_blind.py) dispatches every vanilla Boss name through guarded owners. | Name coverage alone does not prove every modifier interaction, disable path, or resource mutation through play and cash-out. |
| Economy | [Reroll](../../games/balatro/env/shop_reroll.py), ordinary [round end](../../games/balatro/env/round_end.py), and [Boss cash-out](../../games/balatro/env/boss_cash_out.py) own admitted pricing and payouts. D6 changes reroll prices and Coupon makes the original main offers and Boosters free once per shop. | Chaos free rerolls and unowned payout interactions need explicit ownership. Money Tree live parity remains held. PPO reroll-price encoding remains open. |
| Round progression | [Blind progression](../../games/balatro/env/blind_progression.py), [round lifecycle](../../games/balatro/env/round_lifecycle.py), and [backend dispatch](../../games/balatro/env/episode_backend.py) own the supported normal run through Ante 8, including both ordinary skip boundaries for admitted Tags. | Unsupported Tag effects and other progression paths require exact ownership. |

The agent's [action contract](../../games/balatro/env_contract.py) and
[public observation](../../games/balatro/env/observation_encoding.py) are
independent gates. A mechanic can be represented in game state while still
having no legal agent action. Treat rows without item-level evidence as open.
