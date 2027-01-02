# Balatro Strategy Catalogue

See the [strategy architecture](../../../ARCHITECTURE.md#balatro-strategy-architecture) for runtime ownership and [Strategy Contributions](BALATRO_STRATEGY_CONTRIBUTIONS.md) for weights.

## Human-authored builds and their Bonds

A build names a way to play. A Bond measures one property the build may use.
Several builds may share a component. Count one owned Joker once in the roster,
even when it advances multiple plans. A complete shopping list cannot guarantee
the next hand, retrigger order or survival.

## Starter books

These five authored examples exercise different mechanics. They are not
a ranking or a complete library. A slash within a role means either choice
fills it. Copy support means Blueprint or Brainstorm. It never substitutes
for an absent payoff. Placement and legal targets still matter.

| Build | Required | Optional | What to do |
| --- | --- | --- | --- |
| Photograph + Hanging Chad | Photograph and Hanging Chad | Sock and Buskin, copy support | Score a face first. A Glass face offers more upside at risk of breaking. |
| Triboulet + royal retriggers | Triboulet and Sock and Buskin / Hanging Chad | Copy support | Score Kings or Queens. Chad repeats only the first scored card. |
| Baron + Mime | Baron and Mime | Steel Joker, copy support | Hold Kings, preferably Steel. Playing a King for Triboulet spends that held target. |
| Hack + Fibonacci | Hack and Fibonacci | Hanging Chad, copy support | Score 2, 3 or 5. These ranks trigger both. |
| Midas Mask + Vampire | Midas Mask before Vampire | Pareidolia | Score faces. The order allows Vampire to consume the newly applied Gold. |

### Which builds can appear in shops?

The initial headless Red Deck profile includes all required roles for
Baron + Mime, Hack + Fibonacci and Midas Mask + Vampire. Photograph is
available but Hanging Chad is absent. Triboulet and both listed retrigger
options are absent from the ordinary starting shop pool. Other sources
and live profiles can differ. Count pre-owned fixtures separately.

Each of the following pairs can fit in four of five starting slots. These
are the sum of ordinary base prices before discounts, editions or rerolls.
Availability says nothing about which offers will appear together.

| Plans | Base cost | Target interaction |
| --- | ---: | --- |
| Baron + Mime and Hack + Fibonacci | $27 | Hold Kings while scoring 2, 3 or 5. |
| Baron + Mime and Midas Mask + Vampire | $27 | Queens and Jacks can feed Vampire without spending a King. Keep Midas first. |
| Hack + Fibonacci and Midas Mask + Vampire | $28 | A low rank and a face normally need separate scoring cards. |

These pairs have passed ownership and target checks. The controlled face
experiment below uses a different lineup and cannot rank these pairs.

### Compare play with the same starting Jokers

```powershell
python -m games.balatro.env.strategy_book_evaluation --controlled-books --markdown --seeds (1704..1707)
python -m games.balatro.env.strategy_book_evaluation --controlled-pivots --markdown --seeds (1704..1707)
```

Each command resets both arms independently for each seed. Starting Jokers
are granted before blind selection with no purchase cost. Normal deals,
shop unlocks, subsequent purchases and blind settlement use existing rules.
Omit `--markdown` to inspect each play's selected positions, visible ranks,
eligible targets and each blind result.

- **Controlled books** compares symbolic v7 against reserving a held-King
  option. Both own Baron and Mime.
- **Controlled pivots** adds Photograph and Hanging Chad to both sides.
  Its reference already reserves a held-King option. The trial prefers
  combining both plans, for example scoring a Queen first while holding
  Kings. Otherwise it offers the alternative to the leading play when
  possible. The existing planner chooses the play and can reject it.

In version 1 the preference applies to the immediate play shortlist.
The separate adaptive search uses its ordinary candidate selection.
If it finds no clear path, the immediate decision can switch targets.
The comparison measures the entire resulting run. It does not establish
whether looking ahead with the same strategy would help.

A switch means two successive single-plan observations use different
targets. Plays serving both or neither are ignored in that count. This
describes chosen cards, not a claim about intent or guaranteed triggers.
Extra and lost clears compare the matching blind sequence until it diverges.
Depth covers the entire episode. Reusing deals across both commands does
not produce independent samples.

### Replacement draws and adaptive switching

Use the same four starting Jokers for each command. These are controlled
experiments. Neither changes the normal agent or historical comparisons.

```powershell
python -m games.balatro.env.strategy_book_evaluation --controlled-redraw --markdown --seeds (1712..1715)
python -m games.balatro.env.strategy_book_evaluation --controlled-adaptive --markdown --seeds (1712..1715)
```

| Version | How it chooses candidates | How it handles replacement cards |
| --- | --- | --- |
| Face pivot v1 | Immediate shortlist only | Historical identity matching can miss selected cards after scoring copies the hand. |
| Redraw v2 | Same as v1 | Removes selected slots from the projected hand before counting replacements. |
| Adaptive v3 | Also offers the strategy candidate during lookahead | Same as v2. |

The first command compares v1 with v2. The second compares v2 with v3.
The repeated v2 run is a reproducibility check. Count each deal once.

On the saved public decision at play 15 of seed 1710, there were twenty
cards in the deck. Scoring copied the eight-card hand, and the original
planner counted no replacements for any play. The corrected planner
requested one for a Queen, three for three Twos, and four for both together.
The best two-hand estimate rose from zero to a sampled 50% clear chance.
That was below the existing 75% threshold, so the policy still chose the
Queen. A better forecast does not guarantee a better outcome on one deal.

| Controlled seeds 1712-1715 | Antes cleared | Mean | Matched gains / losses vs preceding row |
| --- | --- | ---: | --- |
| Face pivot v1 | 3, 3, 3, 3 | 3.00 | n/a |
| Redraw v2 | 3, 3, 3, 3 | 3.00 | 0 / 1 |
| Adaptive v3 | 4, 3, 3, 3 | 3.25 | 2 / 0 |

The repeated v2 traces matched for every seed. One adaptive gain recovered
the blind lost on 1715. Only 1712 improved Ante depth. All four Jokers
were present at reset. These results do not measure finding the build.

### Compare replacement draws from an ordinary start

```powershell
python -m games.balatro.env.strategy_book_evaluation --compare-redraw --markdown --seeds (1716..1719)
```

Both arms begin with the standard Red Deck and no Jokers. The reference is
symbolic v7. Only the trial resolves played and discarded cards by original
hand slot during projection. Neither arm enables a strategy preference.
Omit `--markdown` for selected card positions, visible ranks, purchases and
blind outcomes. Compare these deals separately from pre-owned experiments.

### Confirming close plays on the same draws

```powershell
python -m games.balatro.env.strategy_book_evaluation --compare-sampling --markdown --seeds (1720..1723)
```

Both policies start empty and use corrected redraws. The reference
rechecks the leading sampled play. In the trial, with two hands and no
discards left, a sampled clear candidate triggers a fresh comparison
of the entire play shortlist. Every play gets the same confirmation
budget. A four-card redraw uses the first four cards of the simulated
order used for a five-card redraw. These orders come from public card
counts. The actual order of the deck stays hidden.

The trial accepts a sampled clear only if the leading play survives
confirmation and meets the existing probability floor. Otherwise the
ordinary decision rules still apply. Exact draws use enumeration as
before. This comparison does not change the default agent.

The report counts completed paired checks, excluding interrupted searches.
On 1720-1727 only three deals reached this comparison. Redraw v2 cleared
4, 3, 3, 0, 0, 0, 2, 3 Antes. Paired v3 matched the first seven but cleared
two on 1727. Mean depth fell from 1.875 to 1.750. The more repeatable
choice on the diagnostic hand at 1719 did not yield better fresh results.

### Last-hand forecast checks

```powershell
python -m games.balatro.env.strategy_book_evaluation --compare-final-singles --markdown --seeds (1728..1731)
```

Natural final singles v4 keeps paired confirmation and adds legal single-card
plays on a visible final hand with no discards. The same rule applies to
simulated next hands. It preserves boss selection constraints and uses the
normal scorer. Earlier comparisons keep their original candidate lists.

On 1727 the narrow search missed a winning Diamond. Checking all visible
plays on the same 32 sampled orders found a possible clear in every sample
for each of the three shortlisted plays. The three original estimates were
75%, 71.875% and 65.625%. This describes those samples only.

With the new candidates the agent kept the Ace, beat the Big Blind and
cleared three Antes instead of two. On independent seeds 1728-1731, v3
and v4 both cleared 4, 0, 1, 3 Antes and 17, 1, 5, 11 blinds respectively.
Only 1731 changed a play. Neither trial is the default agent.

## Discards and replacement draws

```powershell
python -m games.balatro.env.strategy_book_evaluation --compare-draw-recovery --markdown --seeds (1732..1739)
```

Natural draw recovery v5 compares against final singles v4. When no current
play meets pace, the strategy policy still decides whether to play or
discard. It can compare the last discard options, or plays with equal
immediate expected scores when two hands and no discards remain. It keeps
an agreed setup discard. Each candidate uses the same public draw model
and shared sample orders. No hidden deck order is read.

The search looks one scoring hand ahead. A different discard must improve
expected progress without reducing the chance of clearing. A different
play must improve both. These estimates do not qualify a move as a
confirmed clear. A timed-out comparison keeps the original choice.

Read the first changed action separately from the first changed play.
Positions in Markdown start at one. JSON records zero-based hand slots.
A discard can change the next hand even if both policies later select
the same play positions. Later outcomes include every following decision.

On discovery seeds 1723, 1724, 1725 and 1729 the reference cleared zero
Antes on each. The trial cleared 0, 3, 0 and 3. The first change on 1724
was discarding five cards instead of two, leading to a full house. On
1729 the agent played an Ace alongside two Nines to draw another card.
Those diagnostic results are excluded from fresh comparisons.

### Fresh comparison

| Seed | v4 Antes | v5 Antes | v4 blinds | v5 blinds |
| --- | ---: | ---: | ---: | ---: |
| 1732 | 1 | 1 | 5 | 5 |
| 1733 | 2 | 3 | 8 | 11 |
| 1734 | 3 | 3 | 11 | 11 |
| 1735 | 2 | 2 | 8 | 8 |
| 1736 | 0 | 1 | 2 | 4 |
| 1737 | 3 | 3 | 10 | 10 |
| 1738 | 4 | 4 | 14 | 14 |
| 1739 | 4 | 4 | 13 | 13 |

Mean Antes cleared increased from 2.375 to 2.625. On 1733 the first
difference was discarding five cards instead of one in round 9. On
1736 it was two instead of one in round 3. Both gained an Ante. Across
matched blind boundaries there were two extra clears and no lost clears.
The other three extra blinds came later in the longer trajectories.
These eight deals do not establish a general advantage.

## Additional play sizes

```powershell
python -m games.balatro.env.strategy_book_evaluation --compare-cycle-width --markdown --seeds (1740..1743)
```

Natural cycle width v6 compares against v5. With two hands left and no
discards, the immediate planner considers a legal play for each missing
selection size that keeps the leading hand type and scoring cards. It
prefers lower-cost extra cards. The scorer evaluates the result before
the policy compares draws. Masked hands and count-only decks are excluded.

On 1725, playing both low cards with the Jacks kept three Diamonds.
On 512 shared simulated orders this cleared 168 times versus 94 for
playing one low card. The actual deal still lost. Both 1723 and 1725
finished at zero Antes under both policies.

On fresh seeds 1740-1743 both approaches cleared 1, 2, 4, 4 Antes
(mean 2.75) and 3, 8, 13, 13 blinds. Only 1742 changed a selection,
in round 14. The wider shortlist remains experimental.

## Open-ended straight reserve

```powershell
python -m games.balatro.env.strategy_book_evaluation --compare-straight-reserve --markdown --seeds (1744..1747)
```

The reference is draw recovery v5. With two discards remaining, the
trial can include one more legal discard that leaves four consecutive
ranks with both ends present in the public draw pile. It excludes
masked hands, count-only decks, Shortcut and altered straight sizes.
The usual policy still ranks the choices.

On 1723 the original discard threw away the Eight from 5-6-7-8.
On 512 shared simulated orders, keeping the Eight lifted expected
blind progress after the next scoring hand from 39.4% to 46.6%.
Each choice cleared immediately just once in those samples. The actual
trial drew into a straight and reached four Antes cleared. On 1725 both
policies kept the open-ended ranks plus a duplicate Eight and lost.

On fresh seeds 1744-1747 both cleared 0, 0, 0, 5 Antes and 2, 2, 2, 17
blinds respectively. No play or discard changed. The discovery gain
has yet to generalize.

On 1744 the remaining pile had four Jacks and no Sixes, so 7-8-9-10
was one-ended. Discarding the Ten of Clubs, Eight of Diamonds and
Seven of Hearts would retain both Kings and four Spades. Across 512
common draw orders, that alternative reached 79.1% expected blind
progress after the next scoring hand versus 65.8% for discarding one
King. The immediate ranking still selected the lone King when offered
both. This is a diagnostic comparison only.

## Keeping a pair and a flush draw

```powershell
python -m games.balatro.env.strategy_book_evaluation --compare-pair-flush --markdown --seeds (1748..1751)
```

This separate trial compares against draw recovery v5. When two discards
remain, it can keep four cards of one suit with distinct ranks and a
fifth card pairing one of them. A matching replacement must remain in
the public pile. The normal suit rules and Boss selection rules apply.
When the policy chooses discard recovery, it compares eligible options
against its original choice using shared draw orders. A switch requires
higher expected progress without a lower modeled clear probability.

On discovery seed 1744, keeping the Kings with four Spades improved
expected progress over the original single discard in five additional
sets of 128 orders each (sampling seeds 3, 11, 31, 59, 101). The agent
selected that option and cleared five Antes instead of zero. A second
run reproduced the complete comparison report.

On fresh seeds 1748-1751 both cleared 2, 4, 0, 1 Antes (mean 1.75)
and 7, 14, 2, 4 blinds respectively. Only 1751 changed a discard,
in Ante 2 round 5. The change did not improve the final outcome.

### Read the tracker

```powershell
python -m games.balatro.env.strategy_book_evaluation --books --markdown --seeds 1691
```

The report starts with all plans and prints changes at later decisions.
It separates missing core roles, optional upgrades, usable deck targets,
debuffs, ordering problems and shop choices. The JSON form (omit
`--markdown`) retains every decision, all visible offer slots, active Bonds,
Glass face counts and Steel King counts. Unknown order during Amber Acorn
cannot prove the Midas sequence. Assembled means the pieces, order and a
potential deck target exist. It does not mean the next hand can execute it.

### Compare with the control

```powershell
python -m games.balatro.env.strategy_book_evaluation --compare-books --seeds (1688..1695)
```

Ordinary play uses the unchanged symbolic policy. In the experimental
arm, if the policy already buys a Joker, prefer a purchase that completes
a book when it is approved by the shop, costs no more and requires no sale.
Keep a completing ordinary purchase. Break ties by existing shop value.
Shared items advance several books without receiving multiple bonuses.
A declined completion is visible in the trace. Compare changes and actual
depth, including unchanged episodes. A matched run without a changed
choice cannot demonstrate a benefit.

Add `--markdown` for a table per policy. Started means at least one core
role was present. Offered counts a legal purchase that would finish the
build. Approved means the shop also endorsed that addition. Assembled
requires usable pieces and targets at an observed decision. Mean depth
uses only those assembled runs and stays blank (n/a) with no examples.
Each column counts runs once per book. Overlapping rows cannot be summed.

First sightings are retrospective. Seeing every role at different times
does not prove they could have been bought together. On seeds 1688-1695,
both arms averaged 2.50 Antes cleared. No decision changed. Only 1693
showed both roles of a book in legal offers. Mime was passed in Ante 1
and Baron bought in Ante 3. Buying Mime earlier could change the rest
of the run, including whether Baron appears.

In two separate diagnostic replays of 1693, buying Mime for $5 before
Zany Joker or immediately after it led to Baron + Mime in Ante 3. The
ordinary run and both variations cleared two Antes. These interventions
were chosen after seeing the seed. They do not justify a general rule to
buy Mime early.

### Keeping Kings in hand

```powershell
python -m games.balatro.env.strategy_book_evaluation --compare-held-kings --markdown --seeds (1696..1703)
```

This comparison leaves purchases alone. With active Baron and Mime and a
visible hand, the experiment can reserve the last of six candidate slots
for the highest ranked legal option holding every usable King. It preserves
immediate guaranteed clears identified before that step. The scoring model
still decides which play to use.

On 1693 after buying Mime following Zany Joker, the final hand against The
Water had 218 legal plays. The first cut kept 20 including two Tens and two
Sixes. All six finalists spent both Kings. The experiment retained the Tens
and Sixes, held the Kings and cleared Ante 3. Ordinary buying never acquired
Mime here. On fresh seeds 1696-1703 neither arm assembled the build and both
averaged 2.375 Antes cleared.

A separate check reused the last hand's public scoring conditions, with
1,489 points needed. For each group, Python Random(1693) sampled Kings then
other cards without replacement from a pristine Red Deck (reset 0). With
two Kings, the best guaranteed score in the shortlist met the target in
30 of 128 hands versus 16 ordinarily. With one King it met the target in
63 of 512 versus 62. No previous clear disappeared in these samples.
These are synthetic shortlist checks. They cannot establish whole-run
performance, draw probabilities or which play the agent ultimately picks. The normal comparison still respects a shop HOLD.

## Audit of all 46 Bonds

Each ID below has a registered evaluator and realization function. The start
column was checked on a fresh Red Deck / White Stake reset at seed 0. Eleven
require an unlock. The remaining 35 start at R0. None forms a starting build.
The last column records the distinction to preserve when authoring builds.
It is not proof of complete interaction coverage or calibrated weights.

Keep all 46 IDs for compatibility. No pair is interchangeable. Hand names,
resource counters and retriggers are useful signals, but none individually
describes a complete plan. Missing from this layer are explicit combinations,
alternative pieces, placement and competing uses of the same cards. Express
those in builds rather than adding a Bond for each combination.

R1 through R5 describe structural development. Ranks do not measure win
probability. The old labels Burnt, Gold Economy and Vampire refer to
`hand_leveling`, `gold_cards` and `enhancement_consumption`. Use canonical IDs
in new plans. After a sale, recheck unlocks and real effects. Do not turn
historical growth or unavailable triggers into current value.

| Bond ID | Role | Start | What to check |
| --- | --- | --- | --- |
| `aces` | Rank | R0 | Count playable Aces. An Ace payoff can share a deck with low ranks but uses different targets. |
| `blind_skip` | Economy | Locked | Check skip rewards against lost shops and hands before skipping. |
| `card_destruction` | Engine | Locked | Count destruction triggers separately from the size of the remaining deck. |
| `cash` | Economy | R0 | Preserve bankroll when it powers chips or Mult. Money alone proves no payoff. |
| `clubs` | Suit | R0 | Match Club payoffs to scoring cards and check suit debuffs. |
| `deck_growth` | Engine | R0 | Separate cards added this run from the present size of the deck. |
| `deck_thinning` | Deck | R0 | Check concentration after removals. A small deck need not have a destruction engine. |
| `diamonds` | Suit | R0 | Track Diamond scoring and Wild access separately from a Flush plan. |
| `discard` | Action | Locked | Check available discards and trigger timing. Competes with No Discard. |
| `enhanced_cards` | Deck | Locked | Check the current enhanced population, particularly after Vampire consumes cards. |
| `enhancement_consumption` | Engine | Locked | Vampire needs feedstock. Midas Mask can renew it when ordered before Vampire. |
| `face_cards` | Rank | R0 | Count eligible faces and check Pareidolia and debuffs. Conflicts with avoiding faces. |
| `five_kind` | Hand | R0 | Needs duplicated ranks. Five matching suits alone cannot qualify. |
| `flush` | Hand | R0 | Distinguish a same-suit hand from bonuses on individual suit cards. |
| `flush_five` | Hand | R0 | Requires both matching ranks and suits. Check copies before pursuing it. |
| `flush_house` | Hand | R0 | Verify a full house in one suit. Do not infer availability from Flush rank. |
| `four_kind` | Hand | R0 | Track four matching ranks and distinguish contained pairs from a Pair hand. |
| `full_house` | Hand | R0 | Check triple and pair access together. It may also activate Two Pair effects. |
| `glass` | Card | R0 | Track usable Glass separately from its destruction and replacement risk. |
| `gold_cards` | Card | Locked | Check held Gold income. Midas production and bankroll are separate evidence. |
| `hand_leveling` | Engine | Locked | Burnt Joker is one route. Separate level gains from Planet use. |
| `hand_repetition` | Action | Locked | Check consecutive or repeated hand conditions for the actual payoff. |
| `hearts` | Suit | R0 | Check Heart count and per-card payoff. Bloodstone triggers are probabilistic. |
| `held_cards` | Zone | R0 | Reserve cards left in hand. Played-card retriggers do not satisfy this role. |
| `held_retrigger` | Trigger | R0 | Check Mime and held effects. Repetition needs a payoff to multiply. |
| `high_card` | Hand | R0 | A short play can exploit Half Joker. Check scoring cards and unused slots separately. |
| `jacks` | Rank | R0 | Count Jacks for exact rank payoffs. They cannot stand in for Kings. |
| `joker_sacrifice` | Engine | Locked | Account for which Joker leaves, when, and what the remaining build loses. |
| `kings` | Rank | R0 | Separate Kings held for Baron from Kings played for Triboulet. |
| `low_ranks` | Rank | R0 | Check the actual rank intersection. Hack and Fibonacci overlap on 2, 3 and 5. |
| `lucky` | Card | R0 | Separate Lucky activations from Lucky cards owned. Do not assume a hit. |
| `no_discard` | Action | R0 | Check the actual avoidance payoff and whether spending a discard breaks it. |
| `no_face_cards` | Action | Locked | Ride the Bus depends on scoring faces. A face held in hand is different. |
| `pair` | Hand | R0 | Separate Pair hand level from effects that accept any hand containing a pair. |
| `planet` | Resource | R0 | Separate owning, using and holding a Planet. Check Observatory and copy value. |
| `played_retrigger` | Trigger | R0 | Check the first scored card for Chad and each scoring face for Sock and Buskin. |
| `queens` | Rank | R0 | Distinguish held Queen Mult from played King or Queen scoring effects. |
| `sell_value` | Economy | Locked | Use observed resale values, not purchase price or current cash. |
| `spades` | Suit | R0 | Check scoring Spades and suit-specific Boss restrictions. |
| `steel` | Card | R0 | Count usable Steel held in hand. A played Steel card loses its held effect. |
| `stone` | Card | R0 | Stone has no ordinary rank or suit. Exclude it from natural target counts. |
| `straight` | Hand | R0 | Check rank sequences and active rule modifiers. Suit density is not sufficient. |
| `straight_flush` | Hand | R0 | Verify both constraints through the hand evaluator, including rule modifiers. |
| `tarot` | Resource | R0 | Separate purchase, legal use and realized deck changes. |
| `three_kind` | Hand | R0 | Distinguish a triple contained in another hand from the named hand level. |
| `two_pair` | Hand | R0 | Check two distinct pairs and persistent scaling. Do not double-count scenario labels. |

## Sparse relationships

```text
Hand Leveling (Burnt) x No-Discard                 = CONFLICT
Discard x No-Discard               = CONFLICT
Face Cards x No Face Cards         = CONFLICT
Enhancement Consumption x Enhanced Cards           = CONFLICT
Hand Leveling (Burnt) <-> Discard                  = SYNERGY
Held Cards <-> Held Retrigger      = SYNERGY
Held Cards <-> Steel               = SYNERGY
Held Retrigger <-> Steel           = SYNERGY
Card Destruction <-> Deck Thinning = SYNERGY
```

`Enhancement Consumption x Enhanced Cards` is a conflict because Driver's License wants enhanced-card density retained while Vampire consumes scoring-card enhancements for permanent scaling.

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

## Historical strategy experiments

Earlier results below describe observed Bond compositions. They predate
the explicit build tracker and are controls for later comparisons.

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
