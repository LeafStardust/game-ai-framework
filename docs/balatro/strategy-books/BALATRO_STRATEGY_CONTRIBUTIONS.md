# Balatro Strategy Contributions

Canonical contribution values for components and state. See the [strategy architecture](../../../ARCHITECTURE.md#balatro-strategy-architecture) and [Strategy Catalogue](BALATRO_STRATEGY_CATALOGUE.md).

## Rules

- One weighted contribution pool per Bond; contributors are additive alternatives, never sequential rank keys.
- Rank measures development only; realization and Build Health remain separate.
- Multi-Bond contribution is intentional only when a component genuinely develops each axis.
- Hard-unlock Bonds return `LOCKED` when the defining payoff is absent.
- Generic enabling mechanics do not receive quota merely because they can participate.
- R4/R5 remain high-authority states and must be reachable only through legitimate deep commitment.

## Shared audited structural bands

Normal/advanced poker-hand permanent level contribution: `2-3:+1, 4-6:+3, 7-10:+5, 11-15:+8, 16-24:+12, 25+:+18`.

Suit density for Hearts/Spades/Clubs/Diamonds: `13/17/21/26/32/40/46/50+ -> +1/+3/+5/+7/+9/+13/+17/+21`.

Rank density for Kings/Queens/Jacks: `4/6/9/13/18/24/32/40/44+ -> +1/+3/+5/+7/+9/+13/+17/+21/+23`.

## Bond contribution truth

**Burnt** `8/12/17/23/30` — hard unlock Burnt Joker. Burnt +8; Blueprint +5; Brainstorm +5; Telescope +4; Space Joker +2; Blue Seals +1/+3/+5/+6; selected High Card/Pair target level +1/+3/+5/+7; extra discards +1 each, +3 cap. Complex hands are never Burnt targets.

**Held Cards** `4/8/13/18/22` — Baron +6; Shoot the Moon +4; Raised Fist +2; Steel density +1/+3/+5/+7; hand size above 8 +1 each, +3 cap. Mime/Gold/Blue excluded.

**Held Retrigger** `4/8/13/17/21` — Mime +6; Red Seals +1/+3/+5/+7; Blueprint +4 and Brainstorm +4 only with Mime.

**Steel** `4/8/13/17/20` — Steel Joker +5; Steel density +1/+3/+6/+9/+12; Red-Seal Steel +1/+2/+3.

**Pair** `4/8/13/19/26` — The Duo +6; Jolly +4; Sly +4; Half Joker +2; audited hand levels.

**High Card** `4/8/13/19/26` — Stuntman +6; Half Joker +3; audited hand levels.

**Aces** `4/8/13/17/20` — Scholar +6; Fibonacci +3; Ace density +1/+3/+5/+7; DNA +4 with at least 6 Aces.

**No-Discard** `4/8/13/18/22` — Green +6; Burglar +6; Delayed Gratification +4; Ramen +4; Banner +2.

**Cash** `4/9/15/22/30` — Bull +5; Bootstraps +5; Rocket +4; Golden Joker +3; To the Moon +3; Satellite +3; Reserved Parking +2; bankroll +1/+3/+5/+7.

**Lucky** `4/8/12/15/17` — Lucky Cat +6; Oops! All 6s +4; Lucky density +1/+3/+5/+7.

**Glass** `4/8/12/16/19` — Glass Joker +6; Glass density +1/+3/+5/+7; accumulated Glass destruction while Glass Joker exists +1/+2/+4/+6.

**Face Cards** `4/9/15/22/30` — Pareidolia +6; Sock and Buskin +5; Photograph +4; Scary Face +4; Smiley Face +4; Business Card +2; face density +1/+3/+5/+7.

**Two Pair** `4/8/13/19/26` — Spare Trousers +7; **Square Joker +3**; Jolly +2; Sly +2; audited hand levels. Square alone remains R0.

**Three of a Kind** `4/8/13/19/26` — The Trio +6; Zany +4; Wily +4; audited hand levels.

**Four of a Kind** `4/8/13/19/26` — The Family +7; Mad +4; Clever +4; audited hand levels. Flower Pot +0.

**Straight** `4/8/13/19/26` — The Order +6; Crazy +4; Devious +4; Shortcut +5; Four Fingers +3; Runner +4; audited hand levels.

**Flush** `4/8/13/19/26` — The Tribe +6; Droll +4; Crafty +4; Smeared +5; Four Fingers +3; audited hand levels; dominant suit density +1/+3/+5/+7.

**Played Retrigger** `4/8/14/21/29` — Sock and Buskin +6; Hack +6; Hanging Chad +6; Dusk +4; Red Seals +1/+3/+5/+7.

**Stone** `4/8/13/17/20` — Stone Joker +6; Marble Joker +5; Stone density +1/+3/+6/+9.

**Gold Economy** `4/8/13/17/21` — Golden Ticket +5; Midas Mask +5; Reserved Parking +2; Gold density +1/+3/+6/+9.

**Deck Thinning** `4/7/10/13/16` — **Erosion +7**; Trading Card +5; Sixth Sense +4; permanent reduction from 52 +1/+3/+5/+7. Erosion is a direct payoff and can establish R2 structurally; actual thinning still governs realization/value.

**Deck Growth** `4/7/12/18/25` — Certificate +5; DNA +6; Marble Joker +3; Hologram +4; growth above 52 +1/+3/+5/+7.

**Full House** `4/8/13/19/22` — Duo +2; Trio +2; audited hand levels.

**Straight Flush** `4/8/13/19/26` — Four Fingers +4; Shortcut +3; Smeared +3; audited hand levels.

**Five of a Kind** `4/8/13/19/26` — DNA +4; rank concentration +2/+4/+6/+8; audited hand levels.

**Flush House** `4/8/13/19/23` — Smeared +3; Duo +1; Trio +1; audited hand levels.

**Flush Five** `4/8/13/19/26` — DNA +3; Smeared +2; same-rank/same-suit concentration +3/+5/+7; audited hand levels.

**Hearts** `4/9/15/22/30` — Bloodstone +7; Lusty +4; audited suit density.
**Spades** `4/9/15/22/30` — Arrowhead +6; Wrathful +4; audited suit density.
**Clubs** `4/9/15/22/30` — Onyx Agate +6; Gluttonous +4; audited suit density.
**Diamonds** `4/9/15/22/30` — Rough Gem +6; Greedy +4; audited suit density.

**Low Ranks (2-5)** `4/9/15/22/30` — Hack +6; Wee Joker +6; Fibonacci +5; Even Steven +3; Walkie-Talkie +2; 2-5 density +1/+3/+5/+7.

**Kings** `4/9/15/22/30` — Baron +7; Triboulet +6; audited King density.
**Queens** `4/9/15/22/30` — Shoot the Moon +6; Triboulet +5; audited Queen density.
**Jacks** `4/9/15/22/30` — Hit the Road +7; audited Jack density.

**Tarot** `4/9/15/22/28` — Cartomancer +6; Vagabond +5; Hallucination +4; Fortune Teller +4; Tarot Merchant +4; Tarot Tycoon +6.

**Planet** `4/9/15/22/30` — Constellation +6; Astronomer +4; Space Joker +3; Telescope +5; Planet Merchant +4; Planet Tycoon +6; Blue Seals +1/+3/+5/+7.

**Discard** `4/9/15/22/30` — hard unlock Yorick/Castle/Mail-In Rebate/Faceless Joker/Hit the Road; Burnt +3 and extra discards deepen only after unlock.

**Blind Skip** `4/8/12/15/18` — hard unlock Throwback; Throwback +7; Diet Cola +4 after unlock; skip history +1/+3/+5/+7.

**Sell Value** `4/9/15/20/25` — hard unlock Swashbuckler; Swashbuckler +7; Gift Card +6; Egg +5; sell-value state +1/+3/+5/+7.

**Joker Sacrifice** `4/9/14/18/23` — hard unlock Dagger or Madness; Dagger +7; Madness +6; Riff-Raff +3 after unlock; destroyed-Joker history +1/+3/+5/+7.

**Card Destruction** `4/9/15/20/26` — requires current Canio/Trading Card/Sixth Sense/Glass Joker engine; contributors +7/+5/+4/+3; destruction history +1/+3/+5/+7.

**Hand Repetition** `4/8/13/16/20` — hard unlock Card Sharp or Supernova; +7/+6; play history +1/+3/+5/+7.

**Enhanced Cards** `4/8/13/16/20` — hard unlock Driver's License; Driver +7; Midas +3; Marble +3; enhanced density +1/+3/+5/+7.

**No Face Cards** `4/8/10/12/14` — hard unlock Ride the Bus. Ride +7; observed natural J/Q/K count <=9/<=6/<=3/0 gives +1/+3/+5/+7. Empty/unknown deck state gives no density quota.

**Vampire** `4/8/13/17/21` — hard unlock Vampire. Vampire +7; Midas Mask renewable-feed bridge +5; Cartomancer feed access +2; current enhanced-card feedstock 1/3/6/10+ = +1/+3/+5/+7; accumulated Vampire consumption 3/8/15/25+ = +1/+2/+4/+6.

## Sparse relationships

```text
Burnt x No-Discard                 = CONFLICT
Discard x No-Discard               = CONFLICT
Face Cards x No Face Cards         = CONFLICT
Vampire x Enhanced Cards           = CONFLICT
Burnt <-> Discard                  = SYNERGY
Held Cards <-> Held Retrigger      = SYNERGY
Held Cards <-> Steel               = SYNERGY
Held Retrigger <-> Steel           = SYNERGY
Card Destruction <-> Deck Thinning = SYNERGY
```

Vampire conflicts with Driver's-License Enhanced Cards because one consumes enhancements while the other wants the enhanced-card population preserved. Midas Mask can still contribute to both because it creates enhancements; the conflict is at the Bond-plan level, not component ownership.

## First shop decisions on seeds 0 through 15

Keep the 46 Bonds and their weights unchanged. In the [paired comparison](BALATRO_STRATEGY_CATALOGUE.md#paired-red-deck--white-stake-comparison),
ten v2 runs never developed a Bond. Their first shops show where to investigate.

| Seeds | What happened |
| --- | --- |
| 6 | Lost before reaching a shop. |
| 0, 8 | No Joker on display. |
| 14 | Space Joker was displayed but had no legal buy action. |
| 5 | The build planner held on Crafty Joker. To Do List lacked a modeled candidate. |
| 1, 2, 7, 11, 12 | Bull, Drunkard, Ride the Bus, Mystic Summit and Half Joker respectively passed the build check. The shop valued each below holding cash. |

These are first decisions only. Seeds 3 and 10 also passed on the first shop's
Jokers and developed a Bond later. In five separate diagnostic replays, the only
intervention was to take the sole legal Joker at the first shop instead of
the normal choice. The same symbolic policy made every subsequent decision.

| Seed | First purchase | Normal Antes cleared | Replay Antes cleared |
| --- | --- | ---: | ---: |
| 1 | Bull | 0 | 0 |
| 2 | Drunkard | 0 | 0 |
| 7 | Ride the Bus | 0 | 2 |
| 11 | Mystic Summit | 0 | 4 |
| 12 | Half Joker | 0 | 4 |

All five still lost. Seed 12 cleared four Antes without a recognized Bond.
Test whether immediate scoring value is understated relative to cash on fresh
seeds before tuning. These five cases were selected after seeing their losses
and cannot estimate the effect of a general buying rule.

### Fresh first-shop check

Seeds 16-23 averaged 2 Antes cleared. The first observed compositions were
Held Cards (16 and 18, mean 1.5), none (17 and 19, mean 0.5), No Discard
(20, 1), Cash (21, 3), No Face Cards (22, 3) and Pair (23, 5).

Zero of eight first shops had exactly one modeled legal Joker that the build
planner accepted and the shop scored at or below holding cash. No intervention
was made. This group supplies baseline results only. Keep the eligibility rule
fixed and screen the first shops before running further paired episodes.

### Matched first-shop purchases at 9e3ec204

The evaluator screens the first shop only. One modeled legal Joker must
pass the build check but score no higher than holding cash. It plays the
ordinary episode first, then buys that same offer once and returns control
to the ordinary policy. Both columns count Bosses defeated. A dash means
no developed Bond. A first Bond describes the run, not necessarily the Joker.

```powershell
python -m games.balatro.env.strategy_book_evaluation --compare-first-shop --seeds (24..103)
```

| Seed | Offer | Ordinary | Purchase | First composition, ordinary to purchase |
| --- | --- | ---: | ---: | --- |
| 26 | Red Card | 1 | 1 | No Discard both |
| 42 | Hallucination | 4 | 3 | Pair both |
| 45 | Trading Card | 1 | 1 | - to Card Destruction + Deck Thinning |
| 52 | Bull | 2 | 4 | Pair to Cash |
| 62 | Baron | 3 | 3 | Pair to Held Cards + Kings |
| 65 | Droll Joker | 0 | 0 | - to Flush |
| 68 | Hiker | 4 | 5 | Diamonds both |
| 75 | Fortune Teller | 0 | 0 | - both |
| 85 | Campfire | 5 | 3 | Two Pair both |
| 93 | 8 Ball | 1 | 1 | Flush both |
| 103 | Spare Trousers | 0 | 5 | Three of a Kind both |

Of 80 seeds, 69 were excluded. The 11 pairs averaged 1.91 versus 2.36
Antes, with 3 improvements, 6 ties and 2 declines. Seed 103 explains the
entire net difference. Keep the cash threshold.

A separate screen of seeds 104-359 selected only qualifying offers for the
two hypotheses below. These are diagnostic results, outside the 11 pairs.

| Seed | Offer | Ordinary | Purchase | First composition, ordinary to purchase |
| --- | --- | ---: | ---: | --- |
| 189 | Spare Trousers | 0 | 3 | - to Aces |
| 216 | Spare Trousers | 0 | 7 | - to Two Pair |
| 296 | Half Joker | 0 | 4 | - to Face Cards |
| 305 | Half Joker | 2 | 3 | Face Cards both |

Half Joker received no direct value because every sample played five cards.
Spare Trousers gains persistent Mult, but single-hand estimates only see
the current trigger. Check natural purchases separately from forced buys.

### Natural purchase decisions with fixed weights

Version 3 used one Ace for High Card within the existing three-example
budget. Version 4 also measured repeated Two Pair on an isolated Joker copy.
When a scenario confirms the same hand requirement, both labels remain
available for inspection but the shop counts the requirement once.

| Diagnostic group | Seeds | v2 clears | v3 clears | v4 clears |
| --- | --- | --- | --- | --- |
| Half Joker | 12, 296, 305 | 0, 0, 2 | 4, 4, 3 | 4, 4, 3 |
| Spare Trousers | 103, 189, 216 | 0, 0, 0 | 0, 0, 0 | 0, 3, 7 |
| Remaining ten pairs above | 26, 42, 45, 52, 62, 65, 68, 75, 85, 93 | 21 total | 21 total | 21 total |
| Mean across all 16 | | 1.4375 | 2.0000 | 2.6250 |

The agent chose freely in all three versions. On seed 103, Spare Trousers
now beats holding cash (1.00 versus 0.35), but The Empress scores 1.45.
The two other Spare Trousers purchases led to Aces and Two Pair respectively.
These diagnostics include seed 12 from the original investigation.

On untouched seeds 360-367, both v2 (`9e3ec204`) and v4 (`82fb8b20`)
cleared 1, 3, 2, 1, 2, 2, 4 and 2 Antes (mean 2.125). First compositions
also matched. No Bond on 360 and 363, Face Cards on 361 and 365-367,
Low Ranks on 362 and Aces on 364. These results support a targeted fix only.

### Consumables competing with Jokers

In v4 a Joker can beat holding cash but still lose to a consumable. Compare
the ordinary choice with buying the only eligible Joker at the first shop
and following the same policy afterward. Seeds 103 and 218 are previous
cases. Seed 400 was the only qualifying case among seeds 368-495.

| Seed | Ordinary purchase | Alternative | Antes, ordinary to alternative |
| --- | --- | --- | --- |
| 103 | The Empress | Spare Trousers | 0 to 5 |
| 218 | Jupiter | Drunkard | 2 to 2 |
| 400 | The Tower | Superposition | 0 to 2 |

The tactical policy used The Empress on two cards in round 2. Jupiter
remained held through round 7 despite an available use action in the first
shop. These cases do not justify a general preference for Jokers.

### Opening Planet use

At `22fbd288`, v5 keeps purchase rankings unchanged. Before ending the
first shop with no Jokers or vouchers, it uses a sole canonical Planet
if exactly one legal use action targets it. This excludes Observatory,
Perkeo and competing held items. Other shops retain v4 behavior.

Seed 218 and five opening Planet purchases from 496-559 gave the following
ordinary results. Each v5 result also matched a one-action replay.

| Seed | Planet | v4 Antes | v5 Antes | First v5 composition |
| --- | --- | ---: | ---: | --- |
| 218 | Jupiter | 2 | 2 | Two Pair |
| 526 | Jupiter | 2 | 2 | Hearts |
| 535 | Uranus | 0 | 3 | Straight |
| 537 | Jupiter | 0 | 0 | None |
| 543 | Mars | 2 | 2 | Two Pair |
| 551 | Pluto | 0 | 2 | Aces + Two Pair |

The mean rose from 1.00 to 1.83 in this selected group. In a separate
check on seeds 560-567, both versions cleared 4, 3, 2, 2, 1, 0, 1 and 3
Antes (mean 2.00). This provides no evidence of a general increase.

### Enhancement Tarots and opening purchases

At `05ef1b73` the shop scores the modeled transformation and its paths
to Joker effects. Public prices, discounts, discovery and slots stay intact.
All eight enhancement Tarots use the same factories as the environment.
A Tarot in the shop has no guaranteed future target.

| Seeds | v5 first purchase | v6 first purchase | Antes cleared, v5 to v6 |
| --- | --- | --- | --- |
| 103 | The Empress | Spare Trousers | 0 to 5 |
| 400 | The Tower | Superposition | 0 to 2 |
| 725 | The Tower | Sly Joker | 0 to 3 |
| 837, 864 | Justice | Justice | 0 to 0, 1 to 1 |
| 884 | The Tower | Uranus | 0 to 4 |
| 892 | The Chariot | Temperance | 4 to 4 |
| 896 | The Devil | The Devil | 4 to 4 |
| 935 | The Lovers | Temperance | 4 to 4 |

Seed 725 was the only new case among 568-823 where a consumable beat
a sole Joker approved for purchase. The Tower went unused on 400 and 725.
The last six seeds came from screening 824-951 for first purchases of
enhancement Tarots. Means across all nine diagnostics were 1.44 and 3.00.
On separate seeds 952-959, both versions cleared 0, 0, 0, 3, 0, 1, 0, 0
Antes (mean 0.50). The targeted gains did not transfer to this sample.

### Economy Tarot timing

The Hermit doubles available cash up to a gain of $20. The estimate uses
cash after the purchase. The $10 timing threshold stays in place. Temperance
uses current Joker sell costs, with legacy sell values when costs are absent.
The gain caps at $50. Commit `bf0aca69` aligned payout calculations.
Symbolic v7 (`f8417e2a`) consults the existing timing policy for legal shop
uses before exiting. Perkeo copy decisions and modified held cards are excluded.

On 892 and 935 v6 held Temperance through defeat. The timing replays
collected $4 and $2. Both runs still cleared four Antes each. V7 matched
v6 on seeds 103, 400, 725, 884, 892 and 935 (22 total), though the first
composition on 935 changed from Aces to Straight. No first purchase of
either economy Tarot occurred in the 960-1087 screen. On separate seeds
1088-1095 both versions cleared 3, 5, 1, 5, 2, 2, 1 and 2 (mean 2.625).
Do not count additional cash alone as a competence improvement.

### Judgement in the first shop

At v7, compare ordinary play with buying the sole legal Judgement offer
and using it before returning to ordinary play. Eligibility used only public
offers and legal actions. No preview of the generated Joker influenced play.

| Seed | Ordinary Antes | Judgement Antes | First composition, ordinary to Judgement |
| --- | ---: | ---: | --- |
| 954, original case | 0 | 4 | None to Aces |
| 1190 | 1 | 1 | None to Deck Thinning |
| 1236 | 1 | 1 | None in both |
| 1287 | 3 | 3 | Face Cards to Low Ranks |

Only three of 256 fresh seeds (1096-1351) qualified. Both arms averaged
5/3 Antes there. Keep 954 separate and leave the general purchase rule
unchanged. The strategy label can change without improving progression.

### Hand conditions missing from the opening sample

Seed 953 played Two Pair and Straight. The third scoring example was High
Card. Zany Joker consequently had zero direct gain, though the Three of a
Kind example gave a relative gain of 4. These are conditional scoring
examples, not probabilities of drawing a hand.

Compare the sole legal Joker purchase with ordinary play when a standard
hand-dependent Chips or Mult Joker was declined and had zero direct gain.
All later decisions follow v7. The first row is the discovery case.

| Seed | Joker | Ordinary Antes | Purchased Antes | First composition change |
| --- | --- | ---: | ---: | --- |
| 953 | Zany | 0 | 3 | None to Three of a Kind |
| 1444 | Mad | 3 | 3 | Cash to Two Pair |
| 1470 | Crafty | 4 | 0 | Aces to Flush |
| 1564 | Wily | 4 | 4 | Face Cards to Three of a Kind |

The three qualifying seeds from 1352-1607 averaged 11/3 Antes normally
and 7/3 with the purchase. Keep the current valuation. First composition
alone cannot tell which strategy was active at the loss or each clear.
