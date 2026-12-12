# Headless Joker checklist

**58 of 150 verified · 92 outside support**

Red Deck / White Stake snapshot through `be2f431d`. Hallucination is the latest verified acquisition. Its [CI run](https://github.com/LeafStardust/game-ai-framework/actions/runs/46011926776) reported **3,997 passed, 1,621 deselected**.

Supported means exact generated shop acquisition for the supported variant. Jokers outside support may already have some mechanics implemented. Training and promotion follow the [roadmap](../../../ROADMAP.md).

Sources: [Joker catalogue](../../../games/balatro/env/joker_centers.py) and [shop acquisition](../../../games/balatro/env/shop_items.py).

For each Joker, check eligible sources, pool and duplicate rules, exact pricing and capacity, removal, observation and restore, and the effect below with both a trigger and a non-trigger. Where applicable, cover Joker order, copies, debuff, editions, and later lifecycle events. The acquisition column records existing evidence. The effect notes define the audit scope.

| Joker center | Headless acquisition | Effect checks to plan |
| --- | --- | --- |
| `j_8_ball` | Supported | Each scored 8, chance success and miss, Tarot slot and duplicate suppression. |
| `j_abstract` | Supported | Owned Joker count at scoring, including itself, after buy or sell. |
| `j_acrobat` | Outside support | Last available hand only, including resource changes and hand consumption timing. |
| `j_ancient` | Outside support | Seeded suit rotation at round end and scored suit matches, including Wild. |
| `j_arrowhead` | Outside support | Chips for scoring Spades, including Wild, debuff, and retriggers. |
| `j_astronomer` | Outside support | Free individual Planets and Celestial packs, including repricing and removal. |
| `j_banner` | Supported | Remaining discards at scoring, including zero and resource modifiers. |
| `j_baron` | Outside support | Held Kings, held order, Red Seal and Mime, and debuffs. |
| `j_baseball` | Outside support | Each Uncommon Joker in scoring order, including debuffs and copied effects. |
| `j_blackboard` | Outside support | All held cards qualify as Spades or Clubs, including empty hand, Wild, and debuff. |
| `j_bloodstone` | Outside support | Independent seeded rolls for each qualifying Heart and retrigger. |
| `j_blue_joker` | Supported | Cards left in the draw pile after play selection, including deck changes. |
| `j_blueprint` | Outside support | Copy right neighbor, compatibility, chained copies, order changes, and recursion guard. |
| `j_bootstraps` | Outside support | Money in complete $5 steps and timing of money earned during scoring. |
| `j_brainstorm` | Outside support | Copy leftmost Joker, including self, incompatible targets, chains, and order changes. |
| `j_bull` | Supported | Current money, including cash gained earlier in the same scoring pass. |
| `j_burglar` | Outside support | On blind selection add hands and remove discards. Check reset and Boss resource order. |
| `j_burnt` | Outside support | First discard only, classify the discarded hand and level it before later scoring. |
| `j_business` | Outside support | Seeded payout for each scored face, including Pareidolia and retriggers. |
| `j_caino` | Outside support | Destroyed face-card growth, Glass shatter, and distinguishing removal from ordinary discard. |
| `j_campfire` | Supported | Growth on each qualifying sale and reset after Boss defeat. Cover item types and event order. |
| `j_card_sharp` | Outside support | Second and subsequent plays of the same hand in that round and round reset. |
| `j_cartomancer` | Outside support | Tarot on blind selection, capacity, pool suppression, and no duplicate event. |
| `j_castle` | Supported | Seeded suit rotation, matching discarded cards, cumulative Chips, and debuffed cards. |
| `j_cavendish` | Outside support | XMult, Gros Michel extinction gate, and seeded round-end destruction. |
| `j_ceremonial` | Outside support | Destroy right neighbor on blind selection and add twice its sell value. Cover empty and protected targets. |
| `j_certificate` | Outside support | Blind entry card with seeded rank, suit, and seal, including physical insertion and acquisition callbacks. |
| `j_chaos` | Outside support | First free reroll each shop, multiple copies, paid balance, prices on removal, and reset. |
| `j_chicot` | Outside support | Disable Boss at entry and verify its score, debuff, facing, or resource reversal. |
| `j_clever` | Supported | Pair classification and Chips, including stronger hands containing a Pair. |
| `j_cloud_9` | Supported | Round-end payout per owned 9 and updates after acquisition, destruction, or conversion. |
| `j_constellation` | Outside support | Growth on qualifying Planet use, use order, and retained state. |
| `j_crafty` | Supported | Flush predicate and Chips, including Wild and qualifying stronger hands. |
| `j_crazy` | Supported | Straight predicate and Mult, including Ace wrap and Shortcut. |
| `j_credit_card` | Outside support | Debt limit through purchases, rerolls and sale, including when already in debt. |
| `j_delayed_grat` | Outside support | No discards used, payout from remaining discards, and cash-out timing. |
| `j_devious` | Supported | Straight predicate and Chips, including Ace wrap and Shortcut. |
| `j_diet_cola` | Supported | Grant Double Tag on sale exactly once, with pending queue order. |
| `j_dna` | Supported | First play of one card, copied attributes, physical ownership, and insertion into hand. |
| `j_drivers_license` | Outside support | Count owned enhanced cards around the threshold, including replacements and destruction. |
| `j_droll` | Supported | Flush predicate and Mult, including Wild and qualifying stronger hands. |
| `j_drunkard` | Supported | Discard allowance on acquisition, next round, removal, and Boss overrides. |
| `j_duo` | Outside support | Pair predicate and XMult, including stronger hands containing a Pair. |
| `j_dusk` | Outside support | Retrigger each scoring card on the final hand, with resource changes and trigger order. |
| `j_egg` | Supported | Round-end sell-value growth, immediate sale value, and Temperance contribution. |
| `j_erosion` | Outside support | Compare permanent deck size against the starting deck, including additions and deletion. |
| `j_even_steven` | Supported | Scored 2?10 even ranks, excluding concealed Stone rank, with retriggers. |
| `j_faceless` | Supported | Pay for discarding enough face cards in one action, including Pareidolia and repeated discards. |
| `j_family` | Outside support | Four of a Kind predicate and XMult, including a larger qualifying group. |
| `j_fibonacci` | Supported | Scored A, 2, 3, 5 and 8, including Stone exclusion and retriggers. |
| `j_flash` | Supported | Growth for each shop reroll, including free rerolls and state across shops. |
| `j_flower_pot` | Outside support | Distinct scoring cards cover four suits, including Wild assignment and debuffs. |
| `j_fortune_teller` | Outside support | Tarot use counter, including uses before acquisition, and excluding Planet and Spectral uses. |
| `j_four_fingers` | Outside support | Four-card Straight and Flush eligibility, including Straight Flush with overlapping subsets. |
| `j_gift` | Outside support | Round-end sell value for owned Jokers and consumables, including sell and Temperance. |
| `j_glass` | Outside support | Growth from destroyed Glass, including shatter versus other removal and exact timing. |
| `j_gluttenous_joker` | Supported | Mult per scored Club, including Wild, debuff, and retriggers. |
| `j_golden` | Supported | Round-end $4 payout, disable state, and cash-out order. |
| `j_greedy_joker` | Supported | Mult per scored Diamond, including Wild, debuff, and retriggers. |
| `j_green_joker` | Supported | Grow on played hands and lose Mult on discards, with floor and event order. |
| `j_gros_michel` | Supported | Flat Mult, seeded extinction, removal, and later Cavendish eligibility. |
| `j_hack` | Outside support | Retrigger scored 2?5, including order with Red Seal and other repeat sources. |
| `j_half` | Supported | Three or fewer cards played, counting non-scoring cards and Stone. |
| `j_hallucination` | Supported | Seeded roll at pack open, Tarot capacity and generation, and multiple open paths. |
| `j_hanging_chad` | Outside support | First scoring card retriggers twice, including order with other repeat effects. |
| `j_hiker` | Outside support | Permanent Chips on the scoring physical card, repeat triggers, copies and restore. |
| `j_hit_the_road` | Outside support | Growth from discarded Jacks per round and reset, including debuffs and rank changes. |
| `j_hologram` | Outside support | Growth only when playing cards enter the permanent deck and once per added card. |
| `j_ice_cream` | Outside support | Chips decay on hands, timing relative to scoring, and removal at depletion. |
| `j_idol` | Outside support | Seeded rank and suit target from owned cards, empty or unusual pools, and scoring matches. |
| `j_invisible` | Outside support | Round counter, sell threshold, seeded copy target and state, including full slots and editions. |
| `j_joker` | Supported | Flat +4 Mult, scoring order, and disable/re-enable. |
| `j_jolly` | Supported | Pair predicate and Mult, including stronger hands containing a Pair. |
| `j_juggler` | Supported | Hand size on acquire and remove, draw capacity, and Boss/Voucher modifiers. |
| `j_loyalty_card` | Outside support | Hand countdown, payout activation, and reset boundaries. |
| `j_luchador` | Outside support | Sale during a Boss disables it immediately. Verify cleanup and sale outside Boss. |
| `j_lucky_cat` | Outside support | Grow per successful Lucky outcome, including both rolls and retriggers. |
| `j_lusty_joker` | Supported | Mult per scored Heart, including Wild, debuff, and retriggers. |
| `j_mad` | Supported | Two Pair predicate and Mult, including Full House and nonqualifying hands. |
| `j_madness` | Supported | Blind selection growth, non-Boss restriction, seeded destruction and protected targets. |
| `j_mail` | Supported | Seeded discard rank from owned deck, matching counts, and pool fallback. |
| `j_marble` | Outside support | Add one Stone on blind selection, including deck identity and acquisition callbacks. |
| `j_matador` | Outside support | Pay once when the played hand triggers the Boss ability. Check inert and disabled Bosses. |
| `j_merry_andy` | Outside support | Extra discards and smaller hand, including acquire/remove and round reset. |
| `j_midas_mask` | Supported | Convert qualifying played face cards to Gold, including Pareidolia, ordering and debuffs. |
| `j_mime` | Supported | Repeat held-card effects, including Steel, Gold and seals, with repeat order. |
| `j_misprint` | Outside support | Seeded Mult bounds and RNG timing, including copied evaluation. |
| `j_mr_bones` | Outside support | Prevent loss at the score threshold, destroy itself, and resolve win/cash-out once. |
| `j_mystic_summit` | Supported | Zero discards remaining gate, including Boss overrides. |
| `j_obelisk` | Outside support | Detect non-most-played hand and reset on most-played ties, including counter timing. |
| `j_odd_todd` | Supported | Scored odd ranks and Ace, excluding concealed Stone rank, with retriggers. |
| `j_onyx_agate` | Outside support | Mult per scored Club, including Wild, debuff, and retriggers. |
| `j_oops` | Outside support | Probability multiplier across seeded effects, stacking, removal and guaranteed outcomes. |
| `j_order` | Outside support | Straight predicate and XMult, including Ace wrap and Shortcut. |
| `j_pareidolia` | Outside support | Effective face status in scoring, discard, destruction, and Bosses, including Stone. |
| `j_perkeo` | Outside support | At shop exit select a held consumable and make a Negative copy. Verify RNG, capacity and selling. |
| `j_photograph` | Supported | First scored face only, including Pareidolia, debuff, and repeats. |
| `j_popcorn` | Outside support | Round-end Mult decay, timing and removal at depletion. |
| `j_raised_fist` | Supported | Lowest eligible held rank, including ties, debuffed cards, and Stone exclusion. |
| `j_ramen` | Outside support | Decay per discarded card, forced discards, and removal at depletion. |
| `j_red_card` | Outside support | Growth on pack skip, one callback per pack, including after a partial pick. |
| `j_reserved_parking` | Outside support | Seeded money rolls per held face card, including Mime, Pareidolia and debuffs. |
| `j_ride_the_bus` | Outside support | Grow on a hand with no scored faces and reset on a scored face. |
| `j_riff_raff` | Outside support | Generate up to two Common Jokers on blind selection, with pool and capacity limits. |
| `j_ring_master` | Outside support | Allow duplicate offers across pools, acquisition, and removal of the exception. |
| `j_rocket` | Supported | Round-end payout and Boss-clear growth, including whether growth affects that payout. |
| `j_rough_gem` | Outside support | Money per scored Diamond, including Wild, repeats and current-score payout order. |
| `j_runner` | Supported | Straight-qualified growth and which scoring pass first sees new Chips. |
| `j_satellite` | Outside support | Round-end payout per distinct Planet used, including prior use, repeats and Black Hole. |
| `j_scary_face` | Supported | Chips per scored face, including Pareidolia, Stone exclusion and repeats. |
| `j_scholar` | Supported | Chips and Mult per scored Ace, including repeats and Stone exclusion. |
| `j_seance` | Supported | Straight Flush creates a Spectral if space exists, including seeded pool and copy callbacks. |
| `j_seeing_double` | Outside support | Require a scored Club plus another suit, checking distinct card assignment and Wild. |
| `j_selzer` | Outside support | Repeat every scored card for a fixed number of hands, then expire with correct timing. |
| `j_shoot_the_moon` | Outside support | Mult per held Queen, including held repeats, debuffs and ordering. |
| `j_shortcut` | Supported | Straights with one-rank gaps, Ace treatment and Four Fingers composition. |
| `j_sixth_sense` | Supported | First hand of one 6, destroy the selected original or copy, then generate Spectral if space. |
| `j_sly` | Supported | Pair predicate and Chips, including stronger hands containing a Pair. |
| `j_smeared` | Outside support | Merge red suits and black suits for hand detection and suit effects, including Wild. |
| `j_smiley` | Supported | Mult per scored face, including Pareidolia, Stone exclusion and repeats. |
| `j_sock_and_buskin` | Outside support | Retrigger scoring face cards, including Pareidolia, Red Seal and order. |
| `j_space` | Outside support | Seeded level-up on the played hand, including miss, exact scoring timing and repeats. |
| `j_splash` | Supported | Every played card scores, including Boss rejection, debuffed cards and Stone. |
| `j_square` | Outside support | Growth only on four played cards and whether the current hand sees it. |
| `j_steel_joker` | Outside support | Count owned Steel cards after conversion, replacement, copy and destruction. |
| `j_stencil` | Outside support | Empty Joker slots and Stencil exceptions, including Negative capacity and multiple copies. |
| `j_stone` | Outside support | Count permanent Stone cards and update pool eligibility after first gain or last loss. |
| `j_stuntman` | Outside support | Flat Chips and reduced hand size, including acquire/remove, round entry and Boss order. |
| `j_supernova` | Supported | Current hand's total plays, whether current play counts, and persistence. |
| `j_superposition` | Outside support | Straight containing a scored Ace creates a Tarot, including Ace low and full slots. |
| `j_swashbuckler` | Outside support | Other Jokers' sell values, including editions, Egg/Gift growth and reorder. |
| `j_throwback` | Outside support | Count skipped Blinds before and after acquisition, including Boss and Tag progression. |
| `j_ticket` | Outside support | Money per scored Gold card, including repeats, debuffs and scoring payout order. |
| `j_to_the_moon` | Supported | Extra interest per $5 with cap, debt, rounding and multiple copies. |
| `j_todo_list` | Outside support | Seeded hand rotation, qualifying hand payout, hidden-hand eligibility and round reset. |
| `j_trading` | Outside support | First discard of one card, exact physical removal, Glass path, and money payout. |
| `j_tribe` | Outside support | Flush predicate and XMult, including Wild and qualifying stronger hands. |
| `j_triboulet` | The Soul effect verified for unedited Triboulet in [CI](https://github.com/LeafStardust/game-ai-framework/actions/runs/47530396024). Available from guarded Ethereal pack entry when The Soul resolves to this variant. | Scored Kings and Queens, including repeats, debuffs, and Stone exclusion. |
| `j_trio` | Outside support | Three of a Kind predicate and XMult, including stronger qualifying hands. |
| `j_troubadour` | Outside support | Increase hand size and reduce hands, including resource bounds and removal. |
| `j_trousers` | Outside support | Two Pair predicate, growth timing, and Full House interaction. |
| `j_turtle_bean` | Outside support | Current extra hand size, round decay, removal, and draw-capacity reset. |
| `j_vagabond` | Outside support | Tarot when money is at or below the threshold, checking scoring and payout timing. |
| `j_vampire` | Supported | Remove enhancements from scoring cards and grow XMult, including Stone base reveal and ordering. |
| `j_walkie_talkie` | Supported | Chips and Mult for scored 4 or 10, including repeats and debuffs. |
| `j_wee` | Outside support | Grow permanent Chips on each scored 2, including repeats and current scoring timing. |
| `j_wily` | Supported | Three of a Kind predicate and Chips, including stronger qualifying hands. |
| `j_wrathful_joker` | Supported | Mult per scored Spade, including Wild, debuff, and retriggers. |
| `j_yorick` | Outside support | Growth after each complete discard-card quota, including carryover and bulk discards. |
| `j_zany` | Supported | Three of a Kind predicate and Mult, including stronger qualifying hands. |
