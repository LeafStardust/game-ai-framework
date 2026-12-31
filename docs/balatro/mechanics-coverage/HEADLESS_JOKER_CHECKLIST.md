# Headless Joker checklist

**145 of 145 ordinary Jokers have verified shop acquisition.** All five Legendaries come from The Soul.

**150 of 150 rows have all listed checks complete.** Coverage applies to the specified variants. To Do List requires the original hand order for acquisition and rotation.

CI 52985032531 verified direct acquisition, restore, Play and sale for all 61 Common Jokers across five edition states. This includes conditional entries with their prerequisites supplied. Unknown To Do List hand order remains blocked.

CI 52985032531 verified free Hologram, Castle, DNA and Obelisk purchases across all four edition Tags, including sale values and Negative slot reversal.

CI 52747596269 verified 8 Ball, Abstract, Acrobat, Ancient Joker, Arrowhead and Astronomer. Paid pack opening remains separate.

CI 52758147439 verified Banner through Dusk for the checked cases below. Chicot is a Soul draw.

CI 52762387026 verified Egg through Four Fingers for the checked cases below.

CI 52774523322 verified Gift Card through Half Joker and Hanging Chad for the checked cases below.

CI 52775120581 verified Hallucination across supported paid and Tag pack openings.

CI 52776355490 verified Hiker growth, permanent card identity, redraw after sale and copy timing.

CI 52777000868 verified Hit the Road, including The Hook and both cash-out paths.

CI 52778889658 verified Hologram and Ice Cream plus the updated later-shop mask.

CI 52780442157 verified The Idol, including initial and round-end targets.

CI 52781450132 verified Invisible Joker sales for supported inventory copies.

CI 52782793265 verified Joker through Loyalty Card.

CI 52784463840 verified Luchador sales during supported Boss play.

CI 52785481044 verified Lucky Cat through Mail-In Rebate for the checked cases below.

CI 52791669955 verified Marble Joker acquisition and pre-shuffle Stone creation.

CI 52792473008 verified Matador acquisition, scored debuffs, rejected hands and payout order.

CI 52801446512 verified the checked cases from Merry Andy through Pareidolia, including earlier face effects.

CI 52802539936 verified the Perkeo rejection case and saved PPO contracts v7 through v12.

CI 52803588874 verified saved policy evaluation and rollout restoration with a wider active interface in tests.

CI 52887585652 verified the expanded inventory interface and historical sessions.

CI 52893182462 verified Perkeo shop exits, Negative copy use and the checked effects from Photograph through Riff-raff.

CI 52893564556 verified Showman purchase, duplicate offers and final sale with supported inventories.

CI 52894162345 verified Rocket, Rough Gem and Runner.

CI 52894877635 verified Satellite payouts, purchase and inherited Planet history.

CI 52895241531 verified Scary Face, Scholar, Seance and Seeing Double.

CI 52901237990 verified the checked effects from Seltzer through To the Moon.

CI 52906207076 verified Trading Card, including single-card Hook triggers and destruction callbacks.

CI 52906803015 verified The Tribe, Triboulet and The Trio through acquisition, play and sale.

CI 52912639937 verified the listed checks from Troubadour through Zany, Castle, Certificate, Showman, Oops, Campfire and Perkeo.

CI 52930863669 verified To Do List with explicit hand order, public targets, purchase, scoring, rotation, restore and sale. Seed-only purchase stays masked.

CI 52913245473 verified the To Do List creation draw and masked purchase. No target was inferred.

CI 52914728064 verified Legendary editions for the checked cases.

CI 52915985648 verified Spectral target order for the checked cases.

CI 52916142869 verified Rare editions for the checked cases.

CI 52917314355 verified Madness and Invisible Joker order for the checked cases.

CI 52918581052 verified Legendary copies for the checked cases.

Glass Joker requires an unlocked offer. Canio, Chicot, Perkeo, Triboulet and Yorick have separate Legendary acquisition through The Soul. None counts as an ordinary shop purchase. CI 52686719604 verified unedited Glass Joker and Canio. CI 52692946792 verified immediate Spectral removal before the delayed shatter in both packs. Canio counts active faces. Glass Joker grows from The Hanged Man even inside a Spectral pack, but gains nothing from the four destruction Spectrals.

The 58-item shop acquisition baseline is from `be2f431d` for Red Deck / White Stake. The [baseline CI run](https://github.com/LeafStardust/game-ai-framework/actions/runs/46011926776) reported **3,997 passed, 1,621 deselected**.

A checked acquisition box covers the indicated source and variant. An open effect box means the full set of checks listed for that Joker still needs verification, even if some individual cases already have evidence. Training and promotion follow the [roadmap](../../../ROADMAP.md).

Sources: [Joker catalogue](../../../games/balatro/env/joker_centers.py) and [shop acquisition](../../../games/balatro/env/shop_items.py).

For each Joker, check eligible sources, pool and duplicate rules, exact pricing and capacity, removal, observation and restore, and the effect below with both a trigger and a non-trigger. Where applicable, cover Joker order, copies, debuff, editions, and later lifecycle events. The acquisition and effect boxes track those checks independently.

- `j_8_ball`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy 8 Ball at seed 31. A scoring 8 at seed 5 generates The Star when Wheel is held. Verify seed 0 misses, a non-scoring 8 and full inventory skip the roll, and retriggers and debuffs respect capacity.
- `j_abstract`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy Abstract at seed 311. Check +3 Mult alone, +6 with another Joker, then +3 after selling that Joker. Restore at each step.
- `j_acrobat`
  - [x] Buy the unlocked seed 29 Acrobat for $6. Check fresh lock, capacity, discovery, unsupported editions, sale and pool return.
  - [x] Effects. At seed 48, compare two Aces with one or two hands left. Only the last play should triple 64 to 192. Check the next play after consuming a hand, restore and a debuffed copy.
- `j_ancient`
  - [x] Buy the seed 216 Ancient Joker for $8. Check suit authority, observed target, sale, removal and restore. Reject acquisition from snapshots without a retained target.
  - [x] Effects. Draw from Spades, Hearts, Clubs and Diamonds at reset. Exclude the last suit at each win, including after Boss Ante advance. Check matching and off-suit cards, Wild, debuff and Red Seal triggers.
- `j_arrowhead`
  - [x] Keep Arrowhead locked by default. Buy the unlocked seed 32 offer for $7 and check discovery, restore, sale and pool return.
  - [x] Effects. Add 50 Chips for each scoring Spade and each retrigger. Check Wild, off-suit, non-scoring and debuffed cards.
- `j_astronomer`
  - [x] Buy the unlocked seed 17 Astronomer for $8. Verify default lock, discovery, restore, sale and pool return.
  - [x] Effects. Check existing and newly generated Planets and Celestial packs, held Planets, coupons, discounts and restoration of prices after sale. Check Crimson Heart debuff and cleanup. Keep Tarot and other packs unchanged. Pack opening belongs to Section 8.
- `j_banner`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Compare four, zero and five discards with Drunkard. Verify +30 Chips per remaining discard on the same pair.
- `j_baron`
  - [x] Buy seed 62 Baron for $8. Check discovery, restore, sale and pool return.
  - [x] Effects. Held Kings give X1.5 each. Check played Kings, held order, Red Seal, Mime, Steel and debuffs.
- `j_baseball`
  - [x] Buy seed 39 Baseball Card for $8. Check discovery, restore, sale and pool return.
  - [x] Effects. Each Uncommon gives X1.5 in Joker order. Check numeric rarity, invalid metadata, Common, Rare, debuffs and copied effects.
- `j_blackboard`
  - [x] Buy seed 214 Blackboard for $6. Check discovery, restore, sale and pool return.
  - [x] Effects. All held cards must count as Spades or Clubs. Check a remaining red card, empty hand, Wild and debuff.
- `j_bloodstone`
  - [x] Verify fresh lock and buy the unlocked seed 112 Bloodstone for $7. Check discovery, restore, sale and pool return.
  - [x] Effects. Roll once per scored Heart and retrigger. Check seeded success and miss, Wild, non-scoring and debuffed cards, and restored RNG.
- `j_blue_joker`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Compare +2 Chips per card left before redraw at the opening hand and after a discard. Check a shortened deck.
- `j_blueprint`
  - [x] Verify fresh lock, unlocked seed 230 purchase for $10, restore, discovery and sale.
  - [x] Effects. Copy the right neighbor. Test order changes, compatible scoring, incompatible and missing neighbors, copy chains and cycles. Guard unverified callbacks.
- `j_bootstraps`
  - [x] Verify fresh lock, unlocked seed 110 purchase for $7, restore, discovery and sale.
  - [x] Effects. Apply +2 Mult for each full $5 including pending scoring payouts. Check below and at a threshold and debt.
- `j_brainstorm`
  - [x] Verify fresh lock, unlocked seed 66 purchase for $10, restore, discovery and sale.
  - [x] Effects. Copy the leftmost Joker. Check self, debuff, incompatible targets, chains with Blueprint, order and cycles.
- `j_bull`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Apply +2 Chips per dollar, including pending payouts from Gold Seals. Check zero and debt.
- `j_burglar`
  - [x] Buy the seed 60 Burglar for $6. Check discovery, restore, sale and pool return.
  - [x] Effects. Add three hands and remove discards on Blind selection. Check reset counters, The Water and The Needle order.
- `j_burnt`
  - [x] Check fresh lock and unlocked seed 66 Burnt Joker for $8. Verify restore, discovery and sale.
  - [x] Effects. Level the first manually discarded poker hand immediately. Check later discards, round counters, invalid levels, Hook exclusion and no Planet growth.
- `j_business`
  - [x] Buy the seed 70 Business Card for $4. Check discovery, restore, sale and pool return.
  - [x] Effects. Seed each scored face and retrigger independently. Check non-scoring faces, debuffs, pending dollars and Bull.
- `j_caino`
  - [x] Use The Soul with a free slot and an exact Canio draw. Verify discovery, X1, the $10 sell value, duplicate suppression and restoration. Reject a full inventory and ordinary shop purchase.
  - [x] Gain X1 per eligible destroyed face. A Glass face counts once. Ordinary discard and debuffed faces do not count. CI 52686719604.
- `j_campfire`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Check Joker sales, debuff, destruction, save and Boss reset. In the main shop sell a held Tarot, Planet or Spectral. Verify exact proceeds, +0.25 XMult per active Campfire, no use triggers and invalid price rejection.
- `j_card_sharp`
  - [x] Buy the seed 277 Card Sharp for $6. Verify purchase, restore, discovery and sale.
  - [x] Effects. Triple the second and subsequent plays of the same hand in the round. Check a different hand and round reset.
- `j_cartomancer`
  - [x] Check fresh lock and seed 337 unlocked offer for $6. Verify discovery, restore and sale.
  - [x] Effects. Generate one Tarot on Blind selection. Check suppression, full slots, restore, no duplicate event and guarded removal order.
- `j_castle`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Verify seeded target rotation and +3 Chips per matching discard. Include Wild, Stone, non-matches, The Head, forced discards and restored scoring.
- `j_cavendish`
  - [x] Check fresh exclusion and seed 40 offer after Gros Michel extinction. Verify $4 purchase, discovery, restore, sale and pool return.
  - [x] Effects. Check X3, one in 1000 round-end extinction at seed 400, survival, debuff and preservation of the Gros Michel flag.
- `j_ceremonial`
  - [x] Buy the seed 441 Ceremonial Dagger for $6. Check discovery, restore, visible permanent Mult and sale.
  - [x] Effects. At blind selection destroy only the immediate right neighbor for twice its sell price. Check Egg value, no sale events, empty or protected slots, queued removal, order, resource changes and stale metadata.
- `j_certificate`
  - [x] Verify fresh lock, seed 45 unlocked purchase for $6, discovery, sale and restore.
  - [x] Effects. After the first ordinary draw add a sealed card to hand and the permanent deck. Check all four seals, original suit, hand sorting, physical identity, unchanged draw pile, capacity, debuff and no second creation on redraw. Check Blueprint, The Plant, suit debuffs, The Pillar, resource and requirement Boss openings. Keep facing, special Boss order and unverified acquisition callbacks guarded.
- `j_chaos`
  - [x] Verify seed 105 purchase for $4, discovery, restore and sale.
  - [x] Effects. Track free rerolls separately from the paid price. Check zero cash, multiple copies, after a paid reroll, D6, removal, stale counters, Flash Card and the next shop.
- `j_chicot`
  - [x] The Soul only. Check seed 1, vacancy, price, discovery, restore, sale, pool return and rejection as an ordinary offer.
  - [x] Effects. Verify queued disable after Blind resource changes. Check Water, Needle, score requirements, hidden draw constraints and unsupported duplicate requests.
- `j_clever`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Add 80 Chips for Two Pair, including a Full House. No bonus for a single Pair.
- `j_cloud_9`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Pay $1 for each 9 in the permanent deck. Check creation, removal, rank changes and Stone.
- `j_constellation`
  - [x] Buy an unedited generated Uncommon with a free slot. Verify its price, discovery, initial X1, duplicate suppression and sale. Check full slots and insufficient money.
  - [x] Two held Planets on an already materialized Constellation give X1.1 then X1.2. Immediate Planet use also grows it. Black Hole leaves it unchanged. CI 52723236736.
  - [x] Score before and after growth, including Joker order and debuff. Save between uses, verify public Mult and restore, then sell and verify removal. CI 52743748031.
- `j_crafty`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Check +80 Chips with a natural Flush and a Wild card. Reject a mixed hand.
- `j_crazy`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Check +12 Mult with a natural Straight, Shortcut gaps, invalid gaps and Ace wrap.
- `j_credit_card`
  - [x] Buy the seed 41 Credit Card for $1. Check cost before ownership, discovery, save and sale while in debt.
  - [x] Effects. Allow $20 debt per active copy. Compare exact limit and one dollar short for Jokers, consumables, packs, rerolls and vouchers. Check stacking, debuff and free offers below the limit.
- `j_delayed_grat`
  - [x] Buy seed 116 Delayed Gratification for $4. Check discovery, sale, pool return and restore.
  - [x] Effects. Pay $2 per remaining discard only if none were used. Check zero, ordinary reset and debuff.
- `j_devious`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Add 100 Chips for Straight. Check natural, invalid gap, Ace wrap and Shortcut.
- `j_diet_cola`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 54 sale grants Double Tag once. Check the pending queue, destruction and repeat sale rejection.
- `j_dna`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 66 copies the first single played card into hand, preserving seal and enhancement, physical identity and deck size. Check later plays and first multi-card Play.
- `j_drivers_license`
  - [x] Verify fresh lock, unlocked seed 147 purchase for $7, discovery, sale and restore.
  - [x] Effects. Triple Mult at 16 enhanced owned cards. Compare 15 and 16 including Stone and a removed or replaced enhancement.
- `j_droll`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Add 10 Mult for a Flush including Wild. Compare mixed suits and a Straight Flush.
- `j_drunkard`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Verify seed 2 purchase alters the reset allowance. Check sale, next round and Boss overrides.
- `j_duo`
  - [x] Verify fresh lock and unlocked seed 66 purchase for $8, discovery, sale and restore.
  - [x] Effects. Double Mult for a Pair and stronger hands containing a Pair. No bonus on High Card.
- `j_dusk`
  - [x] Buy the seed 104 Dusk for $5. Check discovery, sale, pool return and restore.
  - [x] Effects. Retrigger each scoring card once on the last hand. Check Red Seal stacking, Gold Seal payouts and a non-scoring kicker.
- `j_egg`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy Egg at seed 60. Verify $2 initial sale, $5 after one round, $8 after two, no growth when debuffed, restore and current Temperance payout.
- `j_erosion`
  - [x] Buy seed 17 for $6, verify discovery, restore, pool removal and sale. Reject missing deck authority.
  - [x] Effects. Compare a 52-card deck, a Certificate addition and a Hanged Man removal. Gain +4 Mult per missing card, never a penalty for extra cards.
- `j_even_steven`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. At seed 1 score a pair of 2s with and without Red Seal. Check 10, odd cards, a non-scoring even card and a Stone card hiding an even rank.
- `j_faceless`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. At seed 4 compare discarding two and three Jacks for $0 and $5. Check Stone, debuff and separate actions.
- `j_family`
  - [x] Verify fresh lock, [The Family price and rarity](https://teemo.dev/game-design/balatro/wiki/jokers/the-family/), unlocked seed 39 purchase for $8, discovery, restore, duplicate suppression and sale.
  - [x] Effects. At seed 45 compare three and four Aces. Verify X4 on four with and without a kicker and on a five-card group. Check copied scoring.
- `j_fibonacci`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy at seed 122. Score A, 2, 3, 5 and 8 for +8 Mult per trigger. Compare Stone, a non-scoring card and a Red Seal.
- `j_flash`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy at seed 82. Check +2 Mult after paid and free rerolls, restore and scoring in the next round.
- `j_flower_pot`
  - [x] Verify fresh lock, [price and rarity](https://teemo.dev/game-design/balatro/wiki/jokers/flower-pot/), unlocked seed 171 purchase for $6, discovery, restore and sale.
  - [x] Effects. Use seed 45 four Aces. Require four distinct scoring cards. Check X3, missing suits, Wild assignment, debuffed printed suits, Stone and kickers.
- `j_fortune_teller`
  - [x] Buy at seed 59 for $6. Verify discovery, pool return, save, sale and rejection of missing or conflicting usage counts.
  - [x] Effects. Use a Tarot before purchase and one afterward. Verify +1 Mult each, restored scoring, and no growth from Planets or Spectrals.
- `j_four_fingers`
  - [x] Buy seed 92 for $7. Verify discovery, pool exclusion, sale and restore.
  - [x] Effects. Check four-card Straight and Flush, overlapping Straight Flush subsets, invalid hands and ordinary rules after removal.
- `j_gift`
  - [x] Seed 66 offers Gift Card in slot 0 for $6. Check the purchase mask, discovery, initial $3 sale, duplicate suppression, save and sale.
  - [x] At ordinary and Boss round end, each active copy adds $1 to itself and every other owned Joker and held consumable. Check repeated rounds, two copies, debuff, no change to shop offers and no payout on a loss.
  - [x] CI 52763421663 verified [discount repricing](https://teemo.dev/game-design/balatro/wiki/mechanics/sell-value/) for owned cards. Clearance Sale takes Constellation from $6/$3 to $4/$2 and Liquidation to $3/$1. Keep its Mult, Egg growth, edition, RNG and original state intact. Reject unverifiable owned prices.
  - [x] With Egg, keep its own +$3 separate from the gift. Verify a $2 Egg reaches $6, then $10. Check discounts, sale after Gift Card leaves, Temperance and Ceremonial Dagger against the current sell price.
  - [x] Preserve the bonus for held Tarot, Planet and Spectral cards through repricing and save/restore. Check removal on use, new items starting at zero and rejection of stale or invalid values. Consumable selling has no headless action yet.
  - [x] Reject negative, boolean or misplaced bonuses, stale Joker sale prices and width mismatches. Verify old v7-v10 learner digests, pending transitions and read-only restore. New inputs must start with zero weights and preserve the v17 feature order.
  - [x] Verify the agent can observe each current sell price without changing historical checkpoint meanings. Compare pre-Gift snapshots and round trips with nonzero bonuses.
- `j_glass`
  - [x] Generated shop acquisition. Glass Joker stays locked on a fresh profile. With an unlocked pool entry and Glass in the permanent deck, verify a $6 offer, purchase, discovery, X1 observation, $3 sale and eligibility after the last Glass leaves. Reject unsupported editions and malformed growth.
  - [x] Gain X0.75 per shattered Glass after scoring or during The Hanged Man. Sixth Sense counts a Glass six once, even when the Glass roll also succeeds. CI 52686719604.
- `j_gluttenous_joker`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy at seed 9. Play three Jacks at seed 4 with one Club. Check +3 Mult, Red Seal, a Wild second suit, a debuffed Club and a non-scoring kicker.
- `j_golden`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy seed 141. Compare $4 ordinary payout with a debuffed copy and an empty row. Verify payout does not contribute to same-round interest.
- `j_greedy_joker`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy at seed 147. Play three Jacks at seed 4 with one Diamond. Check +3 Mult, Red Seal, a second Wild, a debuffed Diamond and a non-scoring kicker.
- `j_green_joker`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Top-up. Check Green Joker growth before edition scoring, sale values and Negative capacity.
  - [x] Effects. Buy seed 98. Score a Pair at +1 immediately, restore and Play again for +2. Lose one per discard action with a floor at zero.
- `j_gros_michel`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy seed 37. Verify +15 Mult, extinction at seed 0, survival at 48, debuff with no roll, removal and Cavendish pool entry.
- `j_hack`
  - [x] Buy seed 337 for $6. Check discovery, save, sale and pool return.
  - [x] Effects. At seed 1 repeat the scored 2s. Check 3, 4, 5, an off-rank, a kicker, Stone, Red and Gold Seals, Dusk and Blueprint.
- `j_half`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy seed 12. Compare three and four played cards on the same Pair. Count non-scoring cards and Stone toward the limit.
- `j_hallucination`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Check opening rolls with an active Joker, vacancy, full slots and debuff on paid and Tag Buffoon packs. Verify Tarot creation order and restore.
  - [x] At seed 4 open each supported Tag pack and paid Arcana with space. Keep choices identical to the same opening without Hallucination. Exclude visible Tarot choices from the held draw. Two active effects must reserve only available slots. Reject unverified state before publishing a pack or changing RNG.
  - [x] Resolve Blueprint and Brainstorm copies on pack opening. Stop rolling when the final free slot is reserved. A debuffed copier contributes no roll.
- `j_hanging_chad`
  - [x] Check fresh lock, seed 13 unlocked purchase for $4, discovery, save, sale and pool return.
  - [x] Effects. Retrigger the first scoring card twice. Check an earlier non-scoring kicker, a debuffed first card, Red Seal, Hack and copied effects.
- `j_hiker`
  - [x] Buy seed 35 slot 1 for $5. Verify discovery, sale and restore.
  - [x] Effects. Gain +5 permanent Chips per scoring trigger. Check same-hand repeats, identity after redraw, copies, Stone, debuff and save.
  - [x] With seed 48, DNA copies an Ace before Hiker adds Chips. Preserve prior Chips on copies, through Tarot conversion and removal of the Joker. Show visible bonuses, hide face-down values and reject negative, non-integer or off-step bonuses. Keep newly generated Standard Pack cards at zero.
- `j_hit_the_road`
  - [x] Check fresh lock and seed 62 unlocked offer for $8, discovery, sale and restore.
  - [x] Effects. Add X0.5 per discarded Jack, once per card. At seed 4 discard two Jacks then one. Verify X2 then X2.5, restore, Blueprint scoring and reset after ordinary and Boss rounds. Exclude Stone, debuffed and rank-changed Jacks. Check The Hook and reject malformed growth.
- `j_hologram`
  - [x] Buy seed 35 slot 0 for $7. Check discovery, sale and restore.
  - [x] Effects. Add X0.25 per permanent addition. Check DNA, Certificate, Spectral cards and packs. Moving, converting or removing cards must not count.
  - [x] Verify seed 48 DNA adds one before scoring, Certificate adds one before Play, Cryptid adds two and Familiar, Grim and Incantation add three, two and four. Opening a Standard Pack adds zero, each pick adds one. Check debuff, invalid saved growth and restored observation.
- `j_ice_cream`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 25 slot 1 costs $5. Play a Pair for +100 Chips, save at 95, then play again. Verify Blueprint uses the same bonus, a discard costs nothing, The Psychic still causes decay and the last +5 removes only Ice Cream. Check pool return, sale, invalid counters and the later PPO shop mask.
- `j_idol`
  - [x] Generated shop acquisition.
  - [x] Effects. Fresh lock, then seed 119 slot 1 for $6 when unlocked. Verify initial target and round resets from permanent non-Stone cards, fallback when none qualify, rank, suit and Wild matches, debuff, Red Seal, copies, hidden deck order, observation and restore.
- `j_invisible`
  - [x] Generated shop acquisition.
  - [x] Effects. Fresh lock, then seed 281 slot 0 for $8 when unlocked. Count two active round ends. Compare early and ready sales. Check empty, full and edited rows, original and copied counters, target RNG and duplicate suppression.
  - [x] Seed 281. Move Ice Cream away from its creation position before selling the ready Invisible Joker. Copy the second-created eligible card and retain its chips through restore.
- `j_joker`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 225 gives +4 Mult. Compare a Pair before and after a multiplier and check disabled and re-enabled scoring.
- `j_jolly`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 23 gives +8 Mult on Pair, Two Pair and Full House. Compare a High Card and Stone kicker.
- `j_juggler`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 4 gives one extra hand slot until sold. Verify nine-card opening, redraw, Paint Brush and The Manacle.
- `j_loyalty_card`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 84 slot 1 costs $5. Play through six hands across rounds. Check X4 on the sixth, copies, disabled or blocked hands, reset and save.
- `j_luchador`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 100 gives a $5 Luchador. Check acquisition, ordinary sale, save, no disable on selection, and a tactical sale against an active Boss.
  - [x] At seed 0 sell during The Psychic. Confirm the $2 return, Joker order, pool restoration, public action target and scoring on fewer than five cards. Continue Discard and Play without a second penalty. Check resource, requirement, suit-debuff and facing cleanup. Reject hidden targets and any unverified disable inverse.
- `j_lucky_cat`
  - [x] Generated shop acquisition.
  - [x] Effects. With a permanent Lucky card, buy seed 122 slot 0 for $6. Check pool return after sale and exclusion after the last Lucky card leaves.
  - [x] On a single Lucky card verify no growth at seed 1, +20 Mult at 8, $20 at 33, both at 0. Any success gives X0.25 once per activation before scoring Joker Mult. Seed 10 with Red Seal activates twice. Check copies, kickers, debuff, restore and invalid counters.
- `j_lusty_joker`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 54 slot 1. Score a Pair at seed 48. Check one Heart, Wild, Red Seal, debuff and a non-scoring Heart kicker.
- `j_mad`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 79 slot 0. Check +10 Mult for Two Pair and Full House, no bonus on one Pair or Three of a Kind.
- `j_madness`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 29. Verify X0.5 at Small and Big blind selection with and without a victim, a protected neighbor, restore and no destruction at Boss selection.
  - [x] Seed 4 with reversed creation order. Destroy the first-created eligible Joker and release its Negative slot. At seed 41 exclude a queued victim before the second roll. Keep trigger order physical.
- `j_mail`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 36. Verify the retained target, $5 per eligible discarded card and fallback Ace if all permanent cards are Stone.
- `j_marble`
  - [x] Generated shop acquisition.
  - [x] Seed 10 slot 0 costs $6. Verify purchase, discovery, duplicate exclusion, sale and pool return.
  - [x] Effects. Select Small, Big and Boss Blinds. Verify one permanent Stone per active trigger before the opening shuffle. Verify the hidden base card, RNG stream, retained deck and save/restore with a fixed seed.
  - [x] Check the opening hand stays at normal size and contains only cards drawn by the shuffle. Verify Hologram grows once per addition, Blueprint order, debuff, deck capacity and no mutation on rejection. Selling Marble must leave existing Stones and stop future additions.
- `j_matador`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 29 slot 0 costs $7 once unlocked. Check $8 exactly once when a played hand triggers a Boss, including rejected hands and multiple debuffed cards. Compare an inert Boss and a Luchador-disabled Boss. Verify Blueprint and economic timing.
- `j_merry_andy`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 115 slot 1 costs $7 once unlocked. Check +3 discards and -1 hand size through acquisition, redraw, sale, restoration and round reset. Verify The Water and The Manacle.
  - [x] At Boss cash-out, verify Red Deck starts from four discards. Wasteful raises that to five and Merry Andy to eight in combination. Reject stale counters without rewriting restored snapshots.
- `j_midas_mask`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. The Stone and Vampire-order regressions cover physical identity. Verify conversion of played scoring faces and kickers, exclusions for debuffs and Stone, save and later sale.
- `j_mime`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Verify held Steel and Raised Fist with Red Seal in hand order. Check held Gold, Blue Seal capacity at round end, Blueprint, debuffed cards and removal. Existing held-card and end-of-round tests cover the basic payouts.
- `j_misprint`
  - [x] Generated shop acquisition.
  - [x] Top-up seed 8 grants Foil Misprint after Juggler. All four editions preserve a single seeded roll, sale value and capacity.
  - [x] Effects. Buy an eligible $4 Common Misprint. Verify the exact seeded +0 through +23 Mult, independent copy rolls, save and replay, no roll on rejected hands and no further rolls after sale.
- `j_mr_bones`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 253 slot 0 costs $5. On the last hand check just below, exactly at and just above 25%, plus a normal clear, a debuff and duplicate copies. Only the first active save consumes a Joker.
  - [x] Preserve the actual score and requirement. Verify no blind reward on a save, normal interest and held payouts, pool return, save/restore, advancement once, Boss cleanup, Ante 8 outcome and terminal evidence. Keep unsupported end-of-round combinations guarded.
- `j_mystic_summit`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 11 slot 0 costs $5. Compare +15 Mult at zero discards with one remaining, including The Water, copies, removal and round reset.
- `j_obelisk`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 220 slot 0 costs $8. Verify the first hand, X0.2 growth before scoring a less-played hand, reset on any most-played tie, copies, rejected hands, sale, restore and stale history.
- `j_odd_todd`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 91 slot 1 costs $4. Verify +31 Chips on each odd rank and Ace, no face, even, debuffed, Stone or kicker bonus, with Red Seal and copies.
- `j_onyx_agate`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 45 slot 0 costs $7. Verify +7 Mult per scored Club including Wild, skip a debuffed Club and kicker, and check Red Seal, copies, restore and sale.
- `j_oops`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 51 slot 0 costs $4. Check normal odds with one and two active copies, debuff, sale, guaranteed outcomes and exact RNG consumption. Include Lucky, Glass, Bloodstone, Business Card, 8 Ball, Hallucination, both banana extinctions and The Wheel Boss.
  - [x] Wheel of Fortune with Oops. Test one and two active copies, guaranteed hits, misses, creation-order selection, Foil, Holographic and Polychrome prices, save, score and sale. Keep other unsupported outcomes masked.
- `j_order`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 66 slot 1 costs $8. Verify X3 on Straights and Straight Flushes, high and low Ace, invalid wraps, Four Fingers, Shortcut, Blueprint, sale and restore.
- `j_pareidolia`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 374 slot 0 costs $5. Check ranks and Stone for scoring, discard, destruction, Gold conversion and Boss targeting, including The Plant and The Mark. Revisit Business Card, Faceless Joker and Midas Mask.
- `j_perkeo`
  - [x] Legendary acquisition from The Soul only. Verify vacancy, discovery, restore and sale. Keep it excluded from ordinary shop purchases.
  - [x] ETH-55 offers Sigil, The Soul and Skip. The Soul grants Perkeo without changing the source offer. Verify blind start and round end retain the Joker.
  - [x] Effects. At shop exit, an empty inventory consumes no roll. Otherwise each active trigger selects from the held cards using the perkeo stream. Verify original identity, Negative copy, capacity, sale value, ordering, Blueprint and repeated shop exits.
  - [x] Preserve the six existing PPO training contract digests and all action v9 column meanings before changing the inventory interface.
  - [x] Check Negative edition, price, Gift Card value, distinct copies and slot release on use. Selling Perkeo leaves existing copies intact.
  - [x] At the next shop, sell a Negative copy or its original by physical index. Check capacity, Gift Card proceeds, pool suppression and save. Preserve every existing action index and prior contract digest.
  - [x] Verify a fourth item and repeated copies remain observable and individually usable for untargeted, single-target and multi-target actions. Never truncate inventory or overwrite earlier slots.
  - [x] Simulate a wider active policy. Evaluate old models with their own output width and restore unfinished rollouts with the recorded action and observation sizes. Reject mixed masks.
  - [x] Version both policy inputs and actions. Check old session restore, masks, carryover and replay without mixing old rollouts into the new contract. Verify each added action round-trips with the selected card and the original target order.
- `j_photograph`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. First scored face only, including Pareidolia, Stone, debuff, Red Seal, copies and kickers. Check the effect ends on sale.
- `j_popcorn`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 50 slot 0 costs $5. Start at +20 Mult. Check each round deducts four after scoring, Blueprint does not duplicate decay, debuffs, restore and removal at zero without sale rewards.
- `j_raised_fist`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Check twice the lowest eligible held rank, ties, debuffed cards, Stone exclusion, Mime, Red Seal, Blueprint, ordering and an empty hand.
- `j_ramen`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 230 slot 1 costs $6. Verify X2 and decay by X0.01 per discarded card, including The Hook. Check the last trigger, multiple discards, sale, restore, copy and removal without proceeds.
- `j_red_card`
  - [x] Generated shop acquisition.
  - [x] Effects. Buy seed 26 slot 0 for $5. Skip a fresh pack or the last pick after a partial choice for +3 Mult once. Completing the pack gives nothing. Check debuff, Blueprint, sale and restored growth.
  - [x] Suppress Red Card growth on a debuffed pack skip.
- `j_reserved_parking`
  - [x] Generated shop acquisition.
  - [x] Effects. Buy seed 153 slot 0 for $6. Check the parking stream for each held face, Red Seal, Mime, Blueprint and Pareidolia. Oops guarantees $1 per trigger without skipping the roll. Debuffed cards and played faces do not roll. Check pending cash and sale.
- `j_ride_the_bus`
  - [x] Generated shop acquisition.
  - [x] Effects. Buy seed 7 slot 0 for $6. No scored faces adds one before scoring. Ignore kickers and debuffed faces. Reset on a scored face including Pareidolia. Verify Blueprint does not grow twice, restore and sale.
- `j_riff_raff`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 10 slot 1 costs $6. On blind selection reserve at most two slots per trigger. Test zero, one and two vacancies, Blueprint, debuff, sale, duplicate suppression, discovery, saved order and the rif edition stream. Reject unsupported outcomes and uncertain queue order atomically.
- `j_ring_master`
  - [x] Generated shop acquisition.
  - [x] Verify two distinct Sigils from seed 12 survive final sale, save and Crimson Heart suppression. Restore visibility rules on reactivation. Reject unverified duplicates.
  - [x] Effects. Buy unlocked seed 224 slot 1 for $5. Reopen owned and visible Jokers, Tarot and Planet centers without lifting softlocks. Check duplicate purchases and pack choices, then restore suppression on last sale while keeping other copies. Verify held generation, Spectrals, saved pools and first versus last Showman removal.
- `j_rocket`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Ordinary rounds pay the current amount. Each Boss raises it by $2 before paying. Reject impossible growth on cash-out and restore.
- `j_rough_gem`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 180 with Rough Gem unlocked costs $7. Reserve $1 for each scored Diamond, Wild, repeat or copy. Bull sees that money before settlement. Check non-scoring cards and sale.
- `j_runner`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 58 slot 1 costs $5. A Straight or Straight Flush adds 15 Chips before scoring. Copies see the new amount without growing the original twice. Check non-Straights, save and sale.
- `j_satellite`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 122 slot 0 with Satellite unlocked costs $6. Pay $1 per distinct Planet used, including before purchase. Repeats and Black Hole add nothing. Check visible dollars, saved history, sale and rejection of inconsistent counts.
- `j_scary_face`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy seed 13 slot 1 for $4. Each scored face adds 30 Chips on every trigger. Compare ordinary Stone with Pareidolia, Red Seal and sale.
- `j_scholar`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy seed 27 slot 1 for $4. Each scored Ace adds 20 Chips and 4 Mult on every trigger. Check Red Seal, Stone and sale.
- `j_seance`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Buy seed 145 for $6. A Straight Flush generates a seeded Spectral per trigger up to capacity. Check Blueprint, duplicate suppression, restore, full slots and no RNG for other hands.
- `j_seeing_double`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 104 slot 1 costs $6. Check X2 for a scored Club and another suit. Assign each Wild once after natural suits. A single black card can supply both under Smeared. Check kickers, copies and sale.
- `j_selzer`
  - [x] Generated shop acquisition.
  - [x] Effects. Buy seed 6 for $6. Retrigger scored cards for ten hands, including the last. Blueprint copies the retrigger only. Check Red Seal, blocked hands, debuffs, save, sale and expiry without proceeds.
- `j_shoot_the_moon`
  - [x] Generated shop acquisition.
  - [x] Effects. Buy unlocked seed 12 for $5. Add 13 Mult per held Queen in order. Verify Steel, Red Seal, Mime, Blueprint, played Queens, debuffs and sale.
- `j_shortcut`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 248 slot 1 allows repeated one-rank gaps. Check low and high Aces, invalid wrap and four-card Straights with Four Fingers.
- `j_sixth_sense`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 115 slot 1 costs $6. First hand of one Six destroys only the selected original or copy. Generate a Spectral when space exists. Full slots, later plays, Glass and DNA have separate tests.
- `j_sly`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 29 slot 1 costs $3. Check +50 Chips once on Pair or Two Pair, no benefit on High Card and removal on sale.
- `j_smeared`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 51 slot 0 with Smeared unlocked costs $7. Check red Flush detection, black suit scoring, Wild, static Boss debuffs, removal and inactive state.
- `j_smiley`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 57 costs $4. Add 5 Mult per scored face including repeats and Pareidolia. Ordinary Stone hides rank. Check sale.
- `j_sock_and_buskin`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 122 costs $6. Retrigger each scored face once, including Pareidolia. Verify Blueprint, Red Seal, debuffs, kickers, sale and discovery.
- `j_space`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 112 slot 1 costs $5. Roll space once per active trigger before base scoring. Check miss, hit, Blueprint, Oops, rejected hands, saved levels, sale and absence of Planet use.
- `j_splash`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 25 costs $3. Score every eligible selected card. Check kickers, Stone, face retriggers, debuffs, rejected hands and sale.
- `j_square`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 99 costs $4. Add 4 Chips before the current score on exactly four played cards. Copies use the same growth. Check three, four and five cards, sale and restored Chips.
- `j_steel_joker`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 82 costs $7 with Steel present. Verify X1.2 with one permanent Steel, X1.4 after copying and X1 after replacement. Check loss, sale and pool re-entry.
- `j_stencil`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 32 costs $8. Each physical Stencil ignores occupied Stencil slots. Check Blueprint counts as occupied, extra capacity, two Stencils and sale.
- `j_stone`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 39 slot 1 costs $6 with Stone present. Add 25 Chips per permanent Stone in any zone. Check copies, sale, replacement and loss of the last Stone.
- `j_stuntman`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 62 costs $7. Add 250 Chips and reduce hand size by two. Check Blueprint, shop sale, opening draw and The Manacle. Guard unsupported pack resource mutations.
- `j_supernova`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 70 slot 1 costs $5. Use the inclusive run-wide count of the scored hand. Verify repeat hands, restore and sale.
- `j_superposition`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 50 slot 1 costs $4. Only a scored Ace plus Straight creates a seeded Tarot. Verify Ace low and high, no Ace, Blueprint, full slots and mixed Spectral rewards.
- `j_swashbuckler`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 23 costs $4. Sum the other physical sell values after Egg and Gift growth, sale and reorder. Verify Blueprint copies the source total. Keep unsupported edition variants guarded.
- `j_throwback`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 92 slot 1 costs $6. Verify X1.25 after one prior skip, X1.5 after another skip, disabled Boss skipping and exact saved growth.
- `j_ticket`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 72 costs $5 only with unlock and Gold in the deck. A scored Gold pays $4 per trigger. Check Bull, copies, debuffs, repeats, sale and loss of the last Gold.
- `j_to_the_moon`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Each copy adds one dollar per interest unit. Verify debt, $4/$5 threshold, cap, multiple copies and held Gold before interest.
- `j_todo_list`
  - [x] Generated shop acquisition with captured hand order.
  - [x] Seed 5 offers To Do List at slot 1 for $4. Keep purchase masked while target selection is unresolved. Reject a forced purchase without changing the save or RNG.
  - [x] Advance the to_do stream once for a fresh offer, Buffoon or Top-up descriptor, including an unpurchased shop offer. Leave the source run unchanged.
  - [x] Compare both initial blind selections and first shops across two fresh Red/White runs. All four samples matched in this order: Full House, Flush, Pair, High Card, Straight Flush, Straight, Two Pair, Three of a Kind, Four of a Kind.
  - [x] The post-relaunch capture matched the same nine visible hands. Flush House occupied position 1, Flush Five position 9 and Five of a Kind position 10. All three were hidden.
  - [x] Capture the full table at a stable blind selection or shop. Reject incomplete, repeated or changing keys. Filter the retained order by current visibility at each draw. Never infer order from the seed.
  - [x] Replay the twelve captured keys at seed 5. Filter hidden hands before drawing Pair, then exclude Pair on rotation. Preserve the order and offer through save. Unknown order stays masked.
  - [x] Expose the target for every shop and Buffoon Joker slot. Keep the v19 prefix and historical v15/v16 training contract digests. Check an absent target, a hidden hand and a mismatched center.
  - [x] Verify the initial target drawn from the original order, visibility in the shop and inventory, purchase, sale and save restoration.
  - [x] At round end draw from visible hands excluding the old target. Check newly revealed secret hands, copies, debuffs, $4 on a matching scoring hand and no payment on a different hand.
- `j_trading`
  - [x] Generated shop acquisition.
  - [x] Seed 45 shop slot 0 costs $6. Verify discovery, sale and save. Judgement seed 7 now creates Trading Card for free. Seed 34 still rejects To Do List.
  - [x] First discard of one card earns $3. Remove the exact selected card from the hand and permanent deck. Do not also append it to the discard pile. Check original and copy identities and the replacement draw.
  - [x] Check Glass destruction, Canio, Purple Seal at full and open capacity, Burnt Joker, and The Hook. Compare later or multiple-card discards, debuff, and Blueprint incompatibility.
- `j_tribe`
  - [x] Unlocked shop purchase, discovery, restore, sale and pool return.
  - [x] Effects. Double Flushes, including Wild and Straight Flush. Check Blueprint and a non-Flush.
- `j_triboulet`
  - [x] The Soul only. Verify vacancy, discovery, save and sale. Exclude this Legendary from ordinary shop purchases.
  - [x] The Soul effect verified for unedited Triboulet in [CI](https://github.com/LeafStardust/game-ai-framework/actions/runs/47530396024). Available from guarded Ethereal pack entry when The Soul resolves to this variant.
  - [x] Effects. Scored Kings and Queens, including repeats, debuffs, and Stone exclusion.
- `j_trio`
  - [x] Unlocked shop purchase, discovery, restore, sale and pool return.
  - [x] Effects. Triple Three of a Kind, Full House and Four of a Kind. Check Blueprint and a Pair.
- `j_troubadour`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 3. Add two draw slots and subtract one hand per round. Check missing or exhausted counters, opening draw, restore and sale.
- `j_trousers`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 63 slot 1. Add 2 Mult before scoring Two Pair or Full House. Check Blueprint, persistence, Four of a Kind exclusion and sale.
- `j_turtle_bean`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 439. Start with five extra draw slots, lose one per round end and expire after five. Verify restore, sale, refill and pool return.
- `j_vagabond`
  - [x] Generated shop acquisition.
  - [x] Effects. Seed 230. Create a Tarot at $4 or less before payouts. Check Blueprint, full inventory, shared capacity and RNG order.
- `j_vampire`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 69. Strip active scoring cards once per hand, retaining original hand predicates. Verify Stone reveal, Midas Mask order, copies and debuffs.
- `j_walkie_talkie`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 77. Add 10 Chips and 4 Mult per scored 4 or 10. Check repeats, Stone and debuffs.
- `j_wee`
  - [x] Generated shop acquisition.
  - [x] Effects. Unlocked seed 66 slot 1. Add 8 permanent Chips per scored 2 before payout. Check retriggers, Blueprint, sale, restore and debuffs.
- `j_wily`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 17 slot 1. Add 100 Chips for Three of a Kind, Full House or Four of a Kind. Exclude Pair.
- `j_wrathful_joker`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 43 slot 1. Add 3 Mult per scored Spade, including Wild, debuffs and retriggers.
- `j_yorick`
  - [x] The Soul only. Verify vacancy, discovery, save and sale. Exclude this Legendary from ordinary shop purchases.
  - [x] Effects. ETH-574 option 1. Add X1 every 23 discarded cards. Verify bulk carryover, Blueprint, forced discards, both observed counters and invalid saves.
- `j_zany`
  - [x] Generated shop acquisition for the supported variant.
  - [x] Effects. Seed 78. Add 12 Mult for Three of a Kind, Full House or Four of a Kind. Exclude Pair.
