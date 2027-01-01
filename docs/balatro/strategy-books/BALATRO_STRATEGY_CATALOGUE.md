# Balatro Strategy Catalogue

See the [strategy architecture](../../../ARCHITECTURE.md#balatro-strategy-architecture) for runtime ownership and [Strategy Contributions](BALATRO_STRATEGY_CONTRIBUTIONS.md) for weights.

## Status

The catalogue is now frozen at **46 Bonds** pending runtime evidence. Post-freeze additions are allowed only for genuine mechanical omissions discovered by Joker-coverage review. No Face Cards and Vampire were admitted under that rule.

Rank vocabulary remains `LOCKED`, `R0`, `R1` Emerging, `R2` Established, `R3` Committed, `R4` Power-engine-capable, `R5` Capstone. Rank is structural development, not score or survival.

## Accepted Bonds

1. Burnt — Burnt-Joker-defined hand-level specialization.
2. Held Cards — payoff from intentionally retained cards.
3. Held Retrigger — repeated held-card effects; Mime-centered.
4. Steel — Steel density and payoff.
5. Pair — Pair specialization.
6. High Card — High Card specialization; Stuntman is a major contributor.
7. Aces — Ace density/payoff.
8. No-Discard — value from avoiding discards.
9. Cash — bankroll economy/scoring infrastructure.
10. Lucky — Lucky-card density/payoff/scaling.
11. Glass — Glass density/payoff/scaling.
12. Face Cards — face-card density/payoff.
13. Two Pair — Two Pair specialization; Square Joker is a low/moderate four-card bridge.
14. Three of a Kind — Three-of-a-Kind specialization.
15. Four of a Kind — Four-of-a-Kind specialization; Flower Pot explicitly gives no quota.
16. Straight — Straight specialization.
17. Flush — Flush specialization plus suit-density infrastructure.
18. Played Retrigger — retriggering played/scoring cards.
19. Stone — Stone density/creation/payoff.
20. Gold Economy — Gold-card-specific economy.
21. Deck Thinning — persistent deck reduction/concentration; Erosion is a major payoff contributor.
22. Deck Growth — persistent card addition as an engine.
23. Full House — Full House specialization.
24. Straight Flush — Straight Flush specialization.
25. Five of a Kind — extreme single-rank concentration.
26. Flush House — suited pair/trips concentration.
27. Flush Five — same-rank/same-suit concentration.
28. Hearts — Hearts specialization.
29. Spades — Spades specialization.
30. Clubs — Clubs specialization.
31. Diamonds — Diamonds specialization.
32. Low Ranks (2-5) — 2-5 rank-family specialization.
33. Kings — King density/payoff.
34. Queens — Queen density/payoff.
35. Jacks — Hit-the-Road-centered Jack specialization.
36. Tarot — persistent Tarot-generation/access deck-shaping engine.
37. Planet — persistent Planet-generation/access hand-level engine.
38. Discard — discard-payoff axis.
39. Blind Skip — Throwback-defined skip-scaling axis.
40. Sell Value — Swashbuckler-defined sell-value scoring axis.
41. Joker Sacrifice — Dagger/Madness-defined sacrifice scaling.
42. Card Destruction — current destruction payoff/engine.
43. Hand Repetition — Card Sharp/Supernova repeated-hand payoff.
44. Enhanced Cards — Driver's-License-defined enhanced-density XMult axis.
45. No Face Cards — Ride-the-Bus-defined avoidance/scaling axis; face depletion develops it.
46. Vampire — Vampire-defined enhancement-consumption scaling axis; enhancement feedstock and renewable creation develop it.

## Joker coverage corrections

- **Square Joker -> Two Pair +3**. Exactly-four-card play strongly aligns with natural Two Pair execution, but Square alone cannot establish Two Pair.
- **Erosion -> Deck Thinning +7**. Erosion directly converts permanent deck reduction into Mult, so it is a major thinning payoff.
- **Vampire -> new Vampire Bond**. Vampire is the hard unlock. Midas Mask is the strongest renewable-feed bridge; current enhanced-card density and accumulated Vampire consumption deepen the Bond.
- Campfire, Obelisk and Flash Card remain intentionally unassigned at Bond level for now; their mechanics are handled tactically/support-side unless later evidence justifies otherwise.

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

`Vampire x Enhanced Cards` is a conflict because Driver's License wants enhanced-card density retained while Vampire consumes scoring-card enhancements for permanent scaling.

All unlisted pairs default to neutral. Complex super-additive packages belong to motifs.

## Removed / demoted mechanics

```text
Tens        -> Low Ranks/card-rank support
Wild Cards  -> suit/flush/tactical support
Mult Cards  -> enhancement/card valuation support
Bonus Cards -> enhancement/card valuation support
Spectral    -> consumable/tactical transformation
Hand Size   -> Held Cards/draw/tactical support
Flower Pot  -> tactical/motif valuation
```

## Current stage

The live agent has migrated to canonical Bond contributions, realization,
relationships/motifs, `BuildValue`, and projected `StrategyDelta`. Keep the
46-Bond catalogue stable while collecting runtime evidence and auditing
realization/contribution calibration. Do not reintroduce categorical strategy
tiers, commitment controllers, pivot FSMs, or prescription overlays.

## Paired Red Deck / White Stake comparison

Each Ante counts once when its Boss falls. Each episode belongs to the first
eligible Bond composition seen before selecting a blind. Runs without one
remain in the denominator. The symbolic v1 control at `5f371cea` bought no
Jokers. Version 2 at `1deae5a6` used the same strategy weights and modeled
legal public Joker offers.

| Seeds | v1 mean Antes | v2 mean Antes | v2 Joker purchases |
| --- | ---: | ---: | ---: |
| 0-7 | 0.125 | 1.000 | 10 |
| 8-15 | 0.500 | 0.875 | 11 |
| All 16 | 0.3125 | 0.9375 | 21 |

| First v2 composition | Seeds | Mean Antes cleared |
| --- | --- | ---: |
| Two Pair | 3 | 4 |
| No Discard | 4 | 4 |
| Clubs | 9 | 2 |
| Straight | 10 | 1 |
| Face Cards | 13 | 2 |
| Aces | 15 | 2 |
| None | 0, 1, 2, 5, 6, 7, 8, 11, 12, 14 | 0 |

No wins. Each named group has one run, so these results cannot establish a
ranking. See [first shop decisions](BALATRO_STRATEGY_CONTRIBUTIONS.md#first-shop-decisions-on-seeds-0-through-15)
for the separate replay experiment. Reproduce the v2 groups from the repository root.

```powershell
python -m games.balatro.env.strategy_book_evaluation --seeds 0 1 2 3 4 5 6 7
python -m games.balatro.env.strategy_book_evaluation --seeds 8 9 10 11 12 13 14 15
```

## Which strategy was active at each blind?

Run the symbolic evaluator from the repository root.

```powershell
python -m games.balatro.env.strategy_book_evaluation --seeds (1608..1615)
```

Read `episodes[].blinds` in play order. Each entry records the Ante, blind,
Boss name if applicable, sorted active Bonds before the choice, and whether
the blind fell. Empty Bonds mean the catalogue recognized no composition.
Skips are absent. A loss counts as an attempt and awards no clear.

Use `by_first_composition` for one assignment per episode and
`by_active_composition` for attempts and clears while each combination was
present. These describe what the agent held. A Bond appearing later cannot
explain earlier clears. Neither view establishes a causal ranking.

| Seed | First recognized | At last defeated Boss | Bosses cleared | Lost at |
| --- | --- | --- | ---: | --- |
| 1608 | Pair | Low Ranks + Pair + Two Pair | 4 | Big |
| 1609 | Spades | Face Cards + Spades | 4 | The Needle |
| 1610 | Clubs | Aces + Clubs + Face Cards + Low Ranks | 4 | The Window |
| 1611 | Spades | Spades | 3 | Small |
| 1612 | Aces | Aces + Low Ranks | 3 | Big |
| 1613 | Low Ranks | Low Ranks + Pair | 3 | The Arm |
| 1614 | Flush | Flush | 3 | The Needle |
| 1615 | Pair | Pair | 3 | Small |

At `993480a9`, eight runs averaged 3.375 Boss defeats. Seeds 1608, 1611,
1614 and 1615 beat the first Boss without a recognized composition.
These seeds were not compared against another policy.

Use `furthest_ante_cleared` for depth and `average_furthest_ante_cleared`
for mean progression. The historical `antes_cleared` field counts all Boss
defeats. The paired report keeps `delta` for this count and adds `depth_delta`.
Neither a failed Boss nor a skipped blind increases depth.

| Seed | Boss Antes defeated in order | Boss defeats | Furthest cleared |
| --- | --- | ---: | ---: |
| 1444 | 1, 2, 2 | 3 | 2 |
| 1470 | 1, 2, 2, 3 | 4 | 3 |

On seeds 1616-1623, depth was 1, 1, 0, 0, 3, 3, 3, 2 (mean 1.625).
No repeated Ante affected these runs. The two opening losses were to The
Hook. The Face Cards run spent four discards at 216 points and finished
at 496. The Diamonds run spent four at 360 and finished at 524. Both
needed 600. This common decision pattern warrants a tactical comparison
before attributing failure to the builds.

Do not infer depth from the defeat count when an Ante repeats.
