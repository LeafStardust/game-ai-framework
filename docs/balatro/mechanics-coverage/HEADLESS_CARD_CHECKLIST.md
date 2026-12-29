# Balatro cards and modifiers checklist

[Back to the progress overview](HEADLESS_MECHANICS_CHECKLIST.md)

A checked box marks the specific behavior verified within the stated scope.
Unchecked boxes show the remaining work for Red Deck / White Stake.


## Enhancements

Before auditing each entry, note which checks apply and which regressions already cover them. Record the starting state, action, and expected result for each gap. Across all eight entries, consider acquisition and target legality, the normal episode path, replacement and modifier preservation, scoring and triggers, Joker and Boss interactions, RNG and callbacks, deck identity and observation through restore and the next blind, and any effect on later offers. Checkboxes record verified coverage.

- **Bonus**. Check +30 Chips on each scored trigger, including retriggers, debuff, and replacement.
  - [x] Added Chips, replacement, and retriggers.
- **Mult**. Check +4 Mult on each scored trigger, including retriggers, debuff, replacement, and order relative to ?Mult.
  - [x] Added Mult, replacement, and retriggers.
- **Wild**. Check overlapping suit matches in Flush-family hands and interactions with suit-sensitive Jokers and Bosses. Cover debuffed fallback and the base suit after replacement or removal.
  - [x] Resolve suit-sensitive scoring on an active Wild card.
  - [x] Use the base suit for flush classification when Wild is debuffed, and apply all four static suit Boss debuffs.
- **Glass**. Check ?2 Mult and both seeded shatter outcomes, retriggers, destruction callbacks, removal of the correct physical copy, and the retained deck.
  - [x] Justice conversion, scoring, shatter, snapshot restore, cash-out reshuffle, and Pillar history. A seeded original Nine shatters while its identical copy survives.
- **Steel**. Check ?1.5 Mult while held, Red Seal and Mime repeats, held-card order, debuff, and moving the card from held to played.
  - [x] Held multiplier, retriggers, and effect order.
- **Stone**. Check +50 Chips and always-scoring membership in Stone-only and mixed hands with one or more Stones. Cover rank, suit, and face exclusions and exceptions, hidden base fields, ordering, copying, destruction, changing the base face, and revealing it on removal. Check Stone-dependent shop eligibility.
  - [x] Deal ordering, draw, discard identity, and single-Stone Play without Jokers in Small/Big Blinds, The Wall, and Violet Vessel.
  - [x] Base Joker +4 Mult and Raised Fist's held-card selection with one Stone.
  - [x] Splash, Photograph, and Scary Face scoring with one Stone.
  - [x] Even Steven, Fibonacci, Odd Todd, and Scholar ignore the underlying rank of one Stone.
  - [x] Greedy, Lusty, Wrathful, and Gluttonous Joker ignore the underlying suit of one Stone.
  - [x] The Psychic's five-card requirement and The Flint's base score reduction with one Stone.
  - [x] The Needle clears or ends the round on its only hand with one Stone.
  - [x] The Water scores one Stone and redraws while discards stay at zero.
  - [x] The Eye and The Mouth enforce hand-type restrictions on Stone-only High Card.
  - [x] Stone survives blind clear, snapshot restore, and cash-out in the permanent deck.
  - [x] 8 Ball skips the Tarot roll for a Stone with base rank 8.
  - [x] Stone ignores suit debuffs. The Plant applies and clears its face debuff using effective face status. Single-Stone Play scores with no Jokers.
  - [x] Stone facing and scoring under The Mark, The House, and The Fish.
  - [x] Single-Stone Play regressions for The Wheel, The Hook, The Manacle, The Pillar, and Verdant Leaf.
  - [x] Single-Stone tactical Joker scoring and callback regressions from CI run 48326198235.
  - [x] Two-Stone Play, DNA copy identity, and Mail-In Rebate's all-Stone fallback.
  - [x] Mixed-hand scoring ignores a Stone's underlying rank when checking for a Pair.
  - [x] Cryptid keeps Stone on both copies through pack cleanup.
  - [x] Immolate permanently removes a selected Stone.
  - [x] Supported Arcana picks replace Stone with Steel, Gold, or Glass on an eligible target.
  - [x] Standard Pack Stone offers expose visible modifiers while concealing rank and suit.
  - [x] Owned Stone observations conceal the base rank, suit, and original-suit metadata.
  - [x] Sigil and Ouija can change the concealed base card while keeping Stone.
  - [x] Familiar, Grim, and Incantation permanently remove a selected Stone.
  - [x] Vampire removes Stone and reveals the retained face. Policy scoring reports incomplete projections when the face is hidden.
  - [x] Acquire a plain Stone in Standard Pack, restore a snapshot, and score it in the next blind (CI 48731917212).
  - [x] Convert an eligible card with The Tower in an open Mega Arcana Pack.
  - [x] Restore an in-progress Arcana snapshot after The Tower.
  - [x] Score owned Stone with Foil, Holographic, Polychrome, Gold Seal, or Red Seal.
  - [x] Trigger Purple Seal on discard and Blue Seal at round end on owned Stone.
  - [x] Acquire unsealed Foil, Holographic, and Polychrome Stone from Standard Pack.
  - [x] Acquire unedited Gold Seal and Red Seal Stone from Standard Pack.
  - [x] Verify Tower conversion preserves supported editions and seals.
  - [x] Acquire Blue and Purple Seal Stone and resolve their callbacks.
  - [x] Acquire a Stone with both an edition and a seal and preserve both through restore and Play.
  - [x] Refresh Stone Joker pool eligibility when the permanent deck gains its first Stone or loses its last.
  - [x] Suppress duplicate Stone Joker offers during shop slot generation and extra-slot refill.
- **Gold**. Check $3 while held at round end, Red Seal and Mime repeats, debuff, played or discarded cards, and payout order relative to interest and other round-end effects.
  - [x] Pay held Gold and its Red Seal and Mime repeats before interest, including when Blue Seal Planet generation is capped.
- **Lucky**. Check seeded +20 Mult and $20 rolls separately, including neither, either, or both landing. Cover retriggers, debuff, Lucky Cat eligibility and growth, and Bull seeing money earned during scoring.
  - [x] Seeded Mult and money rolls, including Red Seal retriggers and debuffed cards.
  - [x] Include the current hand?s Lucky payout in Bull scoring.
  - [x] Update Lucky Cat pool eligibility from the owned deck.

## Seals

For each seal, check generated and applied sources, eligible targets, replacement, ownership through copying or destruction, and snapshot and observation behavior.

See the [technical coverage](HEADLESS_MECHANICS_CHECKLIST.md#technical-coverage) for the admitted transitions.

- **Gold**. Check scoring versus non-scoring placement, debuff, repeated payouts, and the effect on Bull and interest.
  - [x] Pay once per active scoring trigger and include that payout in Bull and round-end interest.
  - [x] Preserve the seal on a Glass original and its DNA copy so both pay independently.
- **Red**. Check order and stacking with other played and held retriggers, including no extra trigger for a debuffed card.
  - [x] Repeat played card effects and editions, including seeded Lucky rolls.
  - [x] Repeat held Steel and held Joker effects in activation order, including when Mime also retriggers the card.
- **Blue**. Check the final accepted hand, full slots, retriggers, generated Planet use, and no generation when the condition fails.
  - [x] Generate the last hand's Planet at round end, respecting capacity and Mime repeats.
  - [x] Select Mercury for the final Pair even when an original Glass card shatters.
  - [x] Restore duplicate generated Planets and use each in order.
- **Purple**. Check voluntary and forced discards, debuff, full inventory, exact generation order and suppression.
  - [x] Generate Tarot on ordinary and Hook-forced discards, subject to capacity and debuff.
  - [x] Resample a duplicate Tarot when two Purple Glass cards are discarded without a shatter roll.
  - [x] Restore the generated Tarot inventory and its pool suppression, then use the Hermit.

## Editions

For each edition, check every eligible source and pool exclusion, RNG and weights where applicable, pricing, activation order, copying, sale and destruction, and public observation and restore.

These boxes track the remaining lifecycle audits. See the [technical coverage](HEADLESS_MECHANICS_CHECKLIST.md#technical-coverage) for effects already verified in isolation.

- **Foil**. Check +50 Chips and its order for scored cards and Jokers, including Red Seal and the edition price.
  - [x] Apply Foil Chips on playing-card triggers, including Red Seal retriggers.
  - [x] Verify seeded base Joker shop pricing, Foil scoring, and sale.
  - [x] Preserve Foil on an Ankh copy of the base Joker.
- **Holographic**. Check +10 Mult and its order for scored cards and Jokers, including Red Seal and the edition price.
  - [x] Apply Holographic Mult on playing-card triggers, including Red Seal retriggers.
  - [x] Verify base Joker shop and Buffoon acquisition, scoring, and sale.
- **Polychrome**. Check ?1.5 Mult after additive effects, retriggers, edition pricing and destruction.
  - [x] Apply Polychrome after a playing card adds its own Mult.
  - [x] Verify base Joker pricing, scoring after its additive effect, sale, and Madness destruction.
- **Negative**. Check capacity changes for Joker and consumable areas, eligibility and independent copies, removing a slot grant, persistent Ectoplasm cost, and observation after restore.
  - [x] Fill a sixth slot with a Negative base Joker and release it on sale.
  - [x] Release capacity on destruction and clear Negative on an Ankh copy.
  - [x] Restore the edition, slot grant, and Joker order.
  - [x] Keep Ectoplasm hand penalties through pack exit, deal, cash-out, and sale.
  - [x] Exclude Negative from Standard Pack playing-card offers.
  - [ ] Negative consumables and Perkeo remain with their owning lifecycle.

## Tarot

For each Tarot, check shop, generation and pack acquisition where applicable, legal phase and targets, capacity, use and failure paths, usage history and discovery, and restoration of the affected cards and inventory.

- **The Fool**. Last eligible Tarot or Planet, self-exclusion, consumption order, and space after use.
  - [x] Copy the last Tarot or Planet into a free held slot. Held and immediate Arcana use verified within capacity guards.
  - [x] Copy the last Tarot from full held inventory during Arcana, using the slot released by The Fool and keeping both pack picks. CI 49066976328 passed.
  - [x] Use held Fool in Standard Pack and preserve its playing-card offers while copying the last Tarot. CI 49985585464 passed.
  - [x] Reapply held Empress to a Mult card in Mega Arcana, restore, then choose The Fool. Verify the new Empress, one remaining pick and two Tarot uses. Separately check Fortune Teller gains one Mult per use without restoring that Joker. CI 50037890530 passed.
  - [x] Start with two held Empress cards. Use one, take The Fool, and restore the two identical copies. Spend each copy separately. Return Empress to the generation pool exactly once after the last copy leaves inventory. CI 50038351040 passed.
  - [x] During an active blind, use The Fool without playing-card targets from a full inventory. Project and copy the last Tarot or Planet after restore. Preserve the other slot and RNG. Reject missing, self or Spectral history and any attached playing card without spending the item. CI 50039173008 passed.
- **The Magician**. One and two targets, replacement and retention, Lucky rolls after application, and held use.
  - [x] Apply Lucky to one visible card in an open Arcana pack.
  - [x] Apply the immediate effect atomically to two eligible cards through the pack transition.
  - [x] Expose two-card pack choices in the agent action mask and verify snapshot replay.
  - [x] Apply the held Tarot to eligible ordinary-hand targets through the tactical owner.
  - [x] Apply Lucky to a debuffed card under a suit Boss. Confirm the next Play keeps the debuff, scores only base High Card and skips both Lucky rolls. CI 50035403978 passed.
  - [x] Select a debuffed and an unaffected card together under each suit Boss and The Pillar. Compare the planner and restored execution. Clear selected Ante history, preserve other cards and suit debuffs, and verify Lucky rolls on the next Play. Play both as a Pair and check which cards score, RNG use and both history flags after redraw. CI 50094726684 passed.
  - [x] Under The Plant, enhance a debuffed Queen and a seven together. Play each alone and both as High Card. The Queen remains debuffed, and the seven only scores when played alone. Check the restored hand and RNG. CI 50095279533 passed.
- **The High Priestess**. Zero, one or two generated Planets, hidden-hand eligibility, and duplicate suppression.
  - [x] Generate up to two Planets. Held and immediate Arcana use verified within capacity guards.
  - [x] Use held High Priestess with one slot available after consumption during Arcana. Create one Planet and preserve all pack offers. CI 49066976328 passed.
  - [x] Generate held Planets during Ethereal and leave its spectral offers intact. CI 49985585464 passed.
  - [x] During an active blind, use the held card alone and with a second item. Generate two Planets or fill the one released slot. Check seeded order, duplicate suppression, discovery, history and replay. Offer the action without drawing or exposing future cards. Reject missing pool authority and playing-card targets. CI 50044657317 passed.
  - [x] Hide both generation actions when the Ante is missing or boolean. Hide generation and Wheel with invalid inflation even on a Wheel miss. A forced action must fail before RNG, inventory or history changes. CI 50045877778 passed.
- **The Empress**. One and two targets, Mult replacement and scoring, and held use.
  - [x] Apply Mult to one visible card in an open Arcana pack.
  - [x] Apply the immediate effect atomically to two eligible cards through the pack transition.
  - [x] Expose two-card pack choices in the agent action mask and verify snapshot replay.
  - [x] Apply the held Tarot to eligible ordinary-hand targets through the tactical owner.
  - [x] Select two temporary-hand cards for held Empress in Arcana. Restore after the first highlight, apply both together, and keep the pack's picks. CI 49112338752 passed.
  - [x] Apply Mult to a debuffed card under a suit Boss. Confirm the projected and executed debuff and no added Mult on Play. CI 50035403978 passed.
  - [x] Select a debuffed and an unaffected card together under each suit Boss and The Pillar. Compare the planner and restored execution. Clear selected Ante history, preserve other cards and suit debuffs, and verify Mult on the next Play. Play both as a Pair and check which cards score, RNG use and both history flags after redraw. CI 50094726684 passed.
  - [x] Under The Plant, enhance a debuffed Queen and a seven together. Play each alone and both as High Card. The Queen remains debuffed, and the seven only scores when played alone. Check the restored hand and RNG. CI 50095279533 passed.
- **The Emperor**. Available slots, use and offer suppression, generated Tarot order, and inventory restore.
  - [x] Generate up to two Tarots. Held and immediate Arcana use verified, including visible-offer suppression.
  - [x] Use held Emperor while the seeded first draw is a visible Arcana offer. Resample that draw and leave the open pack unchanged. CI 49066976328 passed.
  - [x] Generate held Tarots during Ethereal without consuming the pack pick. CI 49985585464 passed.
  - [x] During an active blind, use the held card alone and with a second item. Generate two Tarots or fill the one released slot. Check seeded order, duplicate suppression, discovery, history and replay. Offer the action without drawing or exposing future cards. Reject missing pool authority and playing-card targets. CI 50044657317 passed.
- **The Hierophant**. One and two targets, Bonus replacement and scoring, and held use.
  - [x] Apply Bonus to one visible card in an open Arcana pack.
  - [x] Apply the immediate effect atomically to two eligible cards through the pack transition.
  - [x] Expose two-card pack choices in the agent action mask and verify snapshot replay.
  - [x] Apply the held Tarot to eligible ordinary-hand targets through the tactical owner.
  - [x] Select a debuffed and an unaffected card together under each suit Boss and The Pillar. Compare the planner and restored execution. Clear selected Ante history, preserve other cards and suit debuffs, and verify Bonus Chips on the next Play. Play both as a Pair and check which cards score, RNG use and both history flags after redraw. CI 50094726684 passed.
  - [x] Under The Plant, enhance a debuffed Queen and a seven together. Play each alone and both as High Card. The Queen remains debuffed, and the seven only scores when played alone. Check the restored hand and RNG. CI 50095279533 passed.
- **The Lovers**. Wild replacement and debuffed suit behavior, pack restore, and held use.
  - [x] Under The Pillar with a Red Seal, replace a previously played Queen. Verify Wild scores the Queen twice for 25, only its history resets, and cash-out retains the seal and enhancement. CI 50102589190 passed.
  - [x] Apply Wild to one visible card in an open Arcana pack, including after restoring a Tower pick.
  - [x] Apply held Lovers through an exact ordinary-hand tactical decision.
  - [x] Use held Lovers through the production tactical planner when it enables an exact clear.
  - [x] Use held Lovers on one temporary-hand card in paid Arcana. Preserve the original pick count and restore and replay the same decision. CI 49067290935 passed.
  - [x] Use held one-, two-, and three-card Tarot effects on the temporary Ethereal hand. Preserve the spectral offers, restore between highlights, and retain the exact playing-card identities after closing the pack. CI 49985975853 passed.
  - [x] In a seeded Ethereal hand, verify all eight enhancement Tarots, all four suit conversions, Strength and Death. Apply the maximum target count, restore each staged choice, then check the changed physical cards after closing the pack. Preserve unrelated cards, offers, picks and RNG. CI 49988578741 passed.
  - [ ] Finish the held Boss audit within the shared Tarot target guard.
    - [x] Under The Plant, restore after held Lovers. Play a Wild Ace of Spades with four Hearts (seed 5, Flush for 228), a debuffed Wild Jack of Spades with four Diamonds (seed 11, High Card for 5), or a debuffed Wild King of Diamonds with four Diamonds (seed 32, Flush for 184). Check the projected debuff and the actual scoring hand. CI 50115098144 passed.
    - [x] Preserve The Wall and Violet Vessel requirements on held use and subsequent Play. CI 48993721330 passed.
    - [x] Preserve The Water's zero discards and The Manacle's smaller hand through use and subsequent Play. CI 48993928414 passed.
    - [x] Preserve The Needle's hands adjustment, The Flint's scoring modifier, The Tooth's charge, and the hand rules of The Psychic, The Eye, The Mouth and The Arm through use and subsequent Play. CI 49065035991 passed.
    - [x] Play after converting a visible card during The Hook. Compare the forced discard order and RNG snapshot with a Play of the same card without conversion. CI 49065035991 passed.
    - [x] Convert a face-up card while The Mark has hidden face cards. Preserve the facing map and RNG. Reject a face-down target without consuming the Tarot or publishing it to the planner. CI 49065035991 passed.
    - [x] With visible and face-down cards under The Mark, test Empress, Death and Sun on mixed groups. Reject the entire group before simulating private cards. Keep all eligible visible groups and preserve inventory, history and RNG on rejection. CI 49987423708 passed.
    - [x] In The House after one Play (seed 0), exchange the hidden ten and eight. Only slot 7 should be offered. Reject slot 0 without changing state. Compare the encoded observations before and after visible Lovers use, restore and Play. As a control, mark slot 0 Wild in each private copy and verify that only the permanent deck reveals the difference. CI 52500550907 passed.
    - [x] In The House, exchange the hidden ten of Clubs with the undrawn nine of Clubs. Compare both public decks and the encoded observation before and after visible Lovers use and restore. Keep the draw count at 43, expose neither physical membership nor deal history, and preserve the real draw pile. Check the same boundary after a hidden discard and verify ordinary face-up hands keep their deck view. CI 52505518380 passed.
    - [x] With one visible two and seven hidden cards, the production planner must never score the masked cards as a matching rank or sample the concealed pile. Only the two may enter a scored Play. With no visible cards, reject score-based planning before projection. Check that visible Stone is not treated as a face-down card. CI 52505518380 passed.
    - [x] On a completely masked opening hand, consume no Tarot and make no score prediction. Select a legal maximum-size discard when available, otherwise a legal maximum-size Play. Break ties by public selection order, execute through the normal transition, and re-observe. Check both actions and the fresh draw. CI 52505518380 passed.
    - [x] Check the same mixed hand with both the training planner and the path-aware planner. Neither may expand masked draw slots, including when the only concealed card is in discard. Ordinary visible hands must still use their own search schedules. CI 52505518380 passed.
    - [x] Repeat the hidden ten versus undrawn nine comparison across all 15 held targeted Tarots. Reject the hidden slot and preserve state. Fourteen can use the visible two alone. Death must wait for a second visible card after Discard. Compare targets, both deck views, RNG and restored observations. CI 52505518380 passed.
    - [x] With 200 required, seven masked cards and only the visible two, the discard evaluator must see 7 available points and no guaranteed clear. Three concealed cards contribute zero known rank or suit structure. Reject direct score projection on a hidden card. CI 52505518380 passed.
    - [x] Replay fixed episode 413 (DDE9AB93). The House starts at decision 12. After the hidden cards leave the hand, two flushes and a pair reach 612. Assert the Ante 2 shop, then end the shop and select the next blind. Verify the 15-decision rollout ends in a loss at 660. CI 52505518380 passed.
    - [ ] For seed 0 under The House, verify the full collection stays at 52. The first mixed hand has 43 cards in the draw pile and 50 unplayed. Discard one concealed card and expect 42 in the pile, 49 unplayed, and the discard still flagged. Play it instead and expect 42 in the pile, 48 unplayed, and the revealed card unflagged. Disable the Boss after Discard and expect 42 unplayed despite the back-facing discard. Check restore and next-round reset. For hidden Lovers, verify both flips, private reveal history and the cleared flag before exposing a target.
    - [ ] Restore a pre-marker v4 snapshot. Keep membership unknown through Play or Discard until a round reset or Boss disable clears all flags. Reject missing v5 fields, duplicates, out-of-range references and markers on revealed cards.
    - [ ] Check opening and replacement draws for The Mark, The Fish and The Wheel. Track the physical cards chosen at the draw event. A face-down discard keeps its membership. Do not expose these private references in observations or change RNG consumption.
    - [x] Use a visible target after The Fish, The Wheel, and The House reveal a mix of face-up and face-down cards. Compare the next redraw and RNG with a Play without conversion. CI 49065064056 passed.
    - [x] Use Lovers on an unaffected card during each suit Boss. The new Wild card becomes debuffed, contributes no card Chips in Play, and leaves other debuffs unchanged. CI 49065372737 passed.
    - [x] Use Tower on an affected card during each suit Boss. The new Stone loses the suit debuff, scores as Stone, and leaves other debuffs unchanged. CI 49065372737 passed.
    - [x] Use Hierophant on an affected card during each suit Boss. Its Bonus enhancement leaves the suit debuff in place, so it adds no card Chips. Compare the planner projection with execution for each enhancement case. CI 49065372737 passed.
    - [x] Convert three added copies to each Boss's matching suit. Verify all three become debuffed and their original cards survive unchanged. CI 49065600735 passed.
    - [x] Advance one affected copy with Strength. Verify the new rank retains the same suit and debuff. CI 49065600735 passed.
    - [x] Use Death with copies from different suits. Verify the left card takes the right card's suit and debuff, and the right card stays unchanged. CI 49065600735 passed.
    - [x] Destroy a debuffed copy with Hanged Man. Verify the physical survivor remains in the hand and deck in both projection and execution. CI 49065600735 passed.
    - [x] Replace an enhancement on a previously played card. Verify that the replacement clears only that card's Ante history, then deal The Pillar and check which cards are debuffed. CI 49065887686 passed.
    - [x] Replace an enhancement on a debuffed card during The Pillar. Verify that the card's history and owned debuff clear, the retained snapshot agrees, and the next Play uses the new enhancement. CI 49065887686 passed.
    - [x] Reapply each of the eight enhancements to an unplayed card in hand, including mixed two-card choices. Consume the Tarot once, update usage and the last-used center, retain editions and seals, and leave RNG unchanged. CI 50034281126 passed.
    - [x] Restore an open Arcana pack with an unplayed matching card. Repeat each enhancement from inventory and from an offer. Spend only the matching resource and record one use. For mixed pairs, change the other target and preserve both cards' modifiers. CI 50034281126 passed.
    - [x] Reapply the same enhancement to a previously played card to clear its Ante history, including an active Pillar debuff. Verify the available target and following Play. CI 49986213889 passed.
    - [x] Apply Strength or a suit conversion to an affected added copy during The Pillar. Preserve its Ante history, the original card, the owned debuff, and the next Play's scoring. CI 49066215610 passed.
    - [x] Use Death on two unplayed copies during The Pillar. Copy the right card onto the left and keep both undebuffed. Reject a donor whose Ante history is already set. CI 49066215610 passed.
    - [x] Destroy an affected and an unaffected copy during The Pillar. Remove their snapshot entries, preserve the third copy and its debuff, and play the surviving copy. CI 49066378295 passed.
    - [x] Apply Strength to a 10 during The Plant. Verify the new Jack is debuffed, unchanged cards retain their debuffs, and Play omits the Jack's card Chips. Audit Tower separately for The Plant's Stone face check. CI 49065996231 passed.
    - [x] Use Death to replace a debuffed face copy with a non-face donor during The Plant. Verify the converted card scores normally, the original face remains debuffed, and Tower stays unavailable. CI 49065996231 passed.
- **The Chariot**. Steel replacement and held-score order, with Red Seal or Mime, and held use.
  - [x] Apply Steel to one selected card. Immediate Arcana use verified for supported targets.
  - [x] Apply the held Tarot to an eligible ordinary-hand target.
  - [x] Apply Steel before the following held-score multiplier.
  - [x] Apply Steel to a debuffed card under a suit Boss. Hold it while playing another card and check that the held multiplier is suppressed. CI 50035403978 passed.
  - [x] Under The Plant, compare planner and execution. Apply Steel to a debuffed face card or an unaffected number card. Restore and play a different card. Only the number card multiplies the score. Check Steel survives cash-out. CI 50099955747 passed.
  - [x] Under The Plant with a Red Seal, play a ten with the enhanced card held. Verify two Steel multipliers on the number card and none on the debuffed face card. CI 50100750952 passed.
  - [x] Under The Pillar, compare projection and restore on two previously played cards, then hold the newly enhanced seven while playing a ten. Verify Steel scores after the selected history clears and a second debuffed card stays blocked until cash-out. CI 50101325832 passed.
- **Justice**. Glass scoring, seeded shatter or survival, identical copy identity, and held use.
  - [x] Start with prior Glass destruction history. Apply Justice under The Plant and The Pillar. After Play, add one per shattered card, even with Red Seal. Preserve the count on survival or debuff, after restore and through cash-out. CI 50117621748 passed.
  - [x] Apply Glass to one selected card. Immediate Arcana use verified on supported added cards.
  - [x] Verify seeded original-card shatter.
  - [x] Apply held Justice to an eligible ordinary-hand target on an exact deck.
  - [x] Apply Glass to a debuffed card under a suit Boss. Check the score, shatter eligibility, retained identity and RNG after Play. CI 50035403978 passed.
  - [x] Under The Plant, compare planner and execution. Apply Glass to a debuffed face card or an unaffected number card. Restore and play it. Verify no roll for the face card, seeded survival and shatter for the number card, and permanent deck identity. CI 50099955747 passed.
  - [x] Under The Plant with a Red Seal, play the enhanced card to clear. Verify two scoring triggers and one shatter roll on the seven, neither on the debuffed Queen, and the removal ledger after cash-out. CI 50100750952 passed.
  - [x] Under The Pillar, compare projection and restore on two previously played cards, then play the newly enhanced seven. Verify Glass survival and shatter through redraw and clear, including the remaining debuff's position after removal and cleanup after cash-out. CI 50101325832 passed.
- **The Hermit**. Balance at activation, cap at $20 gain, debt or zero balance, and held versus pack timing.
  - [x] Double money up to a gain of $20. Held and immediate Arcana use verified.
  - [x] Use a held Hermit in a paid Arcana pack. Remove it from inventory, cap the payout, and leave the pack offers, picks, hand and RNG intact through snapshot restore. CI 49066731363 passed.
  - [x] Use held Hermit through a tactical decision without selecting playing cards. Preserve score, hands, discards and RNG, and record the empty target list in public evidence. CI 49113466783 passed.
  - [x] Use held Hermit during Ethereal, Standard, and Buffoon packs. Preserve all offered cards and remaining picks, then close the pack with the updated money. CI 49985585464 passed.
- **The Wheel of Fortune**. No eligible Joker, chance and target streams, edited Jokers, odds modifiers, and sale price.
  - [x] Verified seeded held and immediate use on an exact editionless base Joker pool, including odds, price, and no Negative result.
  - [x] Use held Wheel during Arcana with a seeded Foil outcome. Verify price and preserved pack picks. CI 49066976328 passed.
  - [x] Use held Wheel in Standard Pack and preserve its playing-card offers while updating the eligible Joker edition. CI 49985585464 passed.
  - [x] Use held Wheel during an active blind with an editionless base Joker. Offer the same choice before misses and all three edition outcomes, with no preview. Verify price, sale value, next Play and restore. Reject an empty or edited pool without a draw. CI 50045433172 passed.
- **Strength**. One and two targets, face transitions, Ace wrap, retained identity and held use.
  - [x] Raise one or two eligible cards by one rank in an open Arcana pack, including Ace to 2.
  - [x] Advance the rank of eligible held targets while preserving exact deck composition.
  - [x] Change an original 10 to a Jack and an original Ace to a 2. Track both by their original creation positions, replay the snapshot, and verify face and Ante-history debuffs after the next deal. CI 49983240755 passed.
  - [x] Change an original rank during The Plant and The Pillar, retaining its physical identity and refreshing only the debuff that the active Boss owns. CI 49985585464 passed.
- **The Hanged Man**. One and two targets, ordinary removal versus Glass shatter, callbacks, and held use.
  - [x] With no Jokers, destroy one Glass, Glass plus an ordinary card, or two Glass cards. Verify held and offered use, surviving copies, exact removal history, restore, a single Tarot use and no scoring roll. Reject unsupported Joker callbacks without mutation. CI 50117621748 passed.
  - [x] With the ordinary +4 Mult Joker (j_joker), audit Hanged Man on Glass in hand and in Arcana. Check the action mask, exact removal count, restore, unchanged Joker and next Play. Keep Glass Joker and Canio unavailable pending their destruction callbacks. CI 50233764925 passed.
  - [x] Repeat the Glass Ace removal with each supported j_joker edition in hand and Arcana. Check that the edition survives restore and the King scores 325 with Foil, 225 with Holographic, 112 with Polychrome or 75 with Negative. Reject unsupported editions, non-integer Mult, wrong centers and debuffed Jokers. CI 50234405817 passed.
  - [x] With the ordinary +4 Mult Joker, destroy either the debuffed Glass Queen of Clubs or its identical copy under The Plant, The Pillar and The Club. Verify one shatter, unchanged RNG, original removal only when selected, the Pillar snapshot, and 25 points for the surviving debuffed Queen after restore. CI 50236070401 passed.
  - [x] Remove one or two eligible non-Glass cards while preserving an identical physical copy.
  - [x] Remove eligible held non-Glass copies and keep unselected physical cards.
  - [x] Audit a selected non-Glass original with an identical added copy in an ordinary blind. Record the original's identity, keep the copy, and verify Play, Discard, and the next exact deal. CI 49112338752 passed.
  - [x] Destroy two originals in paid Arcana with an immediate pick and with a staged held Tarot. Preserve the removal ledger when the pack returns to the shop. Spend a pick only when using the offered Tarot. CI 49112338752 passed.
  - [x] Start a suit Boss after a tracked ordinary Hanged Man removal. Deal only surviving physical cards and recompute the Boss debuffs from their suits. CI 49112338752 passed.
  - [x] Destroy a debuffed original while a suit Boss or The Pillar is active. Keep its identical copy and debuff, update the removal ledger and any retained Pillar entries, and play the copy. CI 49112470313 passed.
  - [x] Destroy a debuffed face card during The Plant. Preserve the identical copy and its debuff, then verify it contributes no card Chips on Play. CI 49112552708 passed.
  - [x] Destroy a visible original during The Hook and The Mark. Preserve the former's forced discard sequence and the latter's hidden-card restrictions on the next Play. Reject destruction of the last available hand cards while the tactical owner has no empty-hand continuation. CI 49112712216 passed.
  - [ ] Remaining deck, history, callback, or Boss variants where applicable.
- **Death**. Exactly two distinct cards, left-to-right selection, copied attributes, retained identity and held use.
  - [x] Copy the right card onto the left in an open Arcana pack within the verified card-history and deck guards.
  - [x] Copy the right card onto an eligible left copy in ordinary held use.
  - [x] Replace an original with a card whose current face matches a third original. Preserve both physical identities, and confirm removing the converted card records its own original identity. CI 49985585464 passed.
- **Temperance**. Current sell values, editions and accrued values, $50 cap, and no Jokers.
  - [x] Pay Joker sell value up to $50. Held and immediate Arcana use verified with exact sell values.
  - [x] Use held Temperance during Arcana. Pay exact current sell values and preserve the remaining pack picks. Reject use during a staged three-card choice. CI 49066731363 passed.
  - [x] Use held Temperance during a tactical hand. Pay the current Joker sell value and reject a decision that attaches a playing-card target. CI 49113466783 passed.
  - [x] Use Temperance with known Joker sale values during Ethereal, Standard and Buffoon. Verify the payout after restore, preserve offers and picks, and retain the money on exit. CI 49988274376 passed.
- **The Devil**. Gold replacement, held end-round payout and interest order, and held use.
  - [x] Apply Gold to one selected card. Immediate Arcana use verified for supported targets.
  - [x] Apply the held Tarot to an eligible ordinary-hand target.
  - [x] Pay $3 for held Gold before interest in the following cash-out.
  - [x] Apply Gold to a debuffed card under a suit Boss and hold it through a clear. Check the payout before the Boss debuff is removed. CI 50035403978 passed.
  - [x] Under The Plant, compare planner and execution. Apply Gold to a debuffed face card or an unaffected number card. Clear with a different card at $4. Verify only the number card pays $3 before interest and both retain Gold after cleanup. CI 50099955747 passed.
  - [x] Under The Plant with a Red Seal, clear with the enhanced card held at $4. Verify two Gold payouts before interest on the number card and neither on the debuffed face card. CI 50100750952 passed.
  - [x] Under The Pillar, compare projection and restore on two previously played cards, then hold the newly enhanced seven through clear. Verify Gold pays before interest after the selected history clears and the other debuff persists until cash-out. CI 50101325832 passed.
- **The Tower**. Stone replacement, hidden face, modifier retention, pack entry and held use.
  - [x] Under The Pillar with a Red Seal, replace a previously played Queen. Verify Stone ignores the Queen's rank and scores twice for 105, only its history resets, and cash-out retains the seal and enhancement. CI 50102589190 passed.
  - [x] Apply Stone to an eligible card in open Arcana, including supported editions and seals and snapshot restore.
  - [x] Apply held Tower to an eligible ordinary-hand target on an exact deck.
  - [x] In both explicit Charm variants, use the offered Tower on the Ace of Spades (seed 1). Restore with one pick left. Skip to retain Stone or choose Lovers on the same card to replace Stone with Wild. Verify the next deal. CI 50111408927 passed.
  - [x] In both explicit Charm variants, use Tower from inventory on the same Ace (seed 1). Verify that the offer list, two picks and RNG stay unchanged. Restore, skip and check Stone in the next deal. CI 50111408927 passed.
  - [x] Restore each seed 1 Charm variant through the headless environment. Check the visible offers and target mask for Tower in inventory versus Tower in the pack. After use, verify the spent action disappears or maps to the next offer, and restore the Stone before the final choice. Hide its rank and suit from the agent. Reuse the shifted slot to apply Devil and verify Gold on the original Ace. CI 50112160285 passed.
  - [ ] Keep automatic Charm entry unavailable until the exact variant draw is owned. Keep held Tower under The Plant blocked pending its Stone face check.
- **The Star**. One to three targets, Diamonds including same-suit picks, retained base order and held use.
  - [x] Under The Club, seed 0, use held The Star on hand indices 0, 2, 3 (zero-based). Include a matching suit, record only two original changes and restore. Verify that the converted debuffed card now scores 15 instead of 5 and an unselected card stays debuffed. CI 50240011538 passed.
  - [x] With seed 1, one hand, no discards and 200 required, compare the production planner without a Tarot (28 points) to holding The Star. Verify the planner uses it, restore before Play and check the Flush clears for 292. CI 50240132821 passed.
  - [x] Convert one or two eligible cards to Diamonds through public Arcana choices.
  - [x] Apply three-card conversion atomically in the pack transition.
  - [x] Select three cards through the public action mask and restore between highlights.
  - [x] Convert up to three eligible held cards to Diamonds within the deck guard.
  - [ ] Remaining deck, history, callback, or Boss variants where applicable.
- **The Moon**. One to three targets, Clubs including same-suit picks, retained base order and held use.
  - [x] Under The Window, seed 0, use held The Moon on hand indices 0, 2, 3 (zero-based). Include a matching suit, record only two original changes and restore. Verify that the converted debuffed card now scores 13 instead of 5 and an unselected card stays debuffed. CI 50240011538 passed.
  - [x] With seed 2, one hand, no discards and 200 required, compare the production planner without a Tarot (56 points) to holding The Moon. Verify the planner uses it, restore before Play and check the Flush clears for 324. CI 50240132821 passed.
  - [x] Convert one or two eligible cards to Clubs through public Arcana choices.
  - [x] Apply three-card conversion atomically in the pack transition.
  - [x] Select three cards through the public action mask and restore between highlights.
  - [x] Convert up to three eligible held cards to Clubs within the deck guard.
  - [x] Convert an original in a Charm pack with a known variant, remove it with held Hanged Man, restore the pack state and deal the surviving original identities. CI 49985585464 passed.
  - [ ] Remaining deck, history, callback, or Boss variants where applicable.
- **The Sun**. One to three targets, Hearts including same-suit picks, retained base order and held use.
  - [x] Repeat the seed 0 last-hand Sun decision with a simulated slow clock. With no wall-clock budget, preserve the same Tarot choice and Flush for 320. With an explicit deadline, keep the live search limits. CI 50244754454 passed.
  - [x] Under The Goad, seed 1, use held The Sun on hand indices 0, 1, 5 (zero-based). Include a matching suit, record only two original changes and restore. Verify that the converted debuffed card now scores 10 instead of 5 and an unselected card stays debuffed. CI 50240011538 passed.
  - [x] With seed 0, one hand, no discards and 200 required, compare the production planner without a Tarot (52 points) to holding The Sun. Verify the planner uses it, restore before Play and check the Flush clears for 320. CI 50240132821 passed.
  - [x] Convert one or two eligible cards to Hearts through public Arcana choices.
  - [x] Apply three-card conversion atomically in the pack transition.
  - [x] Select three cards through the public action mask and restore between highlights.
  - [x] Convert up to three eligible held cards to Hearts within the deck guard.
  - [x] Carry a Hearts-converted copy into The Head, The Plant and The Pillar. Preserve its original suit tiebreak, recompute each Boss debuff from the current card or its play history, and reject missing retained suit data. CI 49112952041 passed.
  - [x] Convert a surviving copy after Hanged Man removed its identical original. Preserve the original removal and verify the next deal. CI 49113184761 passed.
  - [x] Convert a surviving copy and an original in the same held action after Hanged Man. Preserve the removal and both current faces through the next deal. CI 49985585464 passed.
  - [x] Convert originals with different suits in one action. Retain their creation order and original suit tiebreaks through snapshot restore, Play, Discard and the next deal. CI 49985585464 passed.
  - [x] Convert an original during each suit Boss. Refresh the target's debuff, preserve the other cards, and check the next Play. CI 49985585464 passed.
  - [x] Convert original cards in a paid Arcana pack, through both an offered Tarot and the staged held selection. Return to the shop with their original creation identities and the correct remaining picks. CI 49985585464 passed.
  - [x] Start a three-card held Sun choice in Arcana only when an exact completion exists. Restore between both highlights and consume the held card only after the third highlight. CI 49112338752 passed.
  - [ ] Remaining deck, history, callback, or Boss variants where applicable.
- **Judgement**. Free slot, eligible rarity and center RNG, unsupported outcomes, editions and removal.
  - [x] Generate a Joker in a vacant slot. Held and immediate Arcana use verified for supported generated Jokers.
  - [x] Use held Judgement during Arcana. Acquire the seeded supported Joker without spending a pack pick. CI 49066976328 passed.
  - [x] Use held Judgement during Buffoon and preserve its offered Joker identities and picks, including duplicate suppression. CI 49985585464 passed.
- **The World**. One to three targets, Spades including same-suit picks, retained base order and held use.
  - [x] Under The Head, seed 0, use held The World on hand indices 0, 3, 4 (zero-based). Include a matching suit, record only two original changes and restore. Verify that the converted debuffed card now scores 12 instead of 5 and an unselected card stays debuffed. CI 50240011538 passed.
  - [x] With seed 0, one hand, no discards and 200 required, compare the production planner without a Tarot (52 points) to holding The World. Verify the planner uses it, restore before Play and check the Flush clears for 336. CI 50240132821 passed.
  - [x] Convert one or two eligible cards to Spades through public Arcana choices.
  - [x] Apply three-card conversion atomically in the pack transition.
  - [x] Select three cards through the public action mask and restore between highlights.
  - [x] Convert up to three eligible held cards to Spades within the deck guard.
  - [ ] Remaining deck, history, callback, or Boss variants where applicable.

## Spectrals

For each Spectral, check every eligible source, held and immediate boundaries, availability and slot limits, correct RNG and no-RNG rejection, edition or seal retention, callbacks, and restore.

- **Familiar**. Seeded destruction, three enhanced faces, identity, Glass and removal/acquisition callbacks.
  - [x] Guarded immediate use: Destroy one card and create three enhanced face cards.
  - [ ] Glass shatter and card callbacks.
- **Grim**. Seeded destruction, two enhanced Aces, identity, Glass and removal/acquisition callbacks.
  - [x] Guarded immediate use: Destroy one card and create two enhanced Aces.
  - [ ] Glass shatter and card callbacks.
- **Incantation**. Seeded destruction, four enhanced numbered cards, identity, Glass and callbacks.
  - [x] Guarded immediate use: Destroy one card and create four enhanced numbered cards.
  - [ ] Glass shatter and card callbacks.
- **Talisman**. Gold Seal replacement, Gold payout timing, target legality and held use.
  - [x] Guarded immediate use: Apply or replace Gold Seal.
  - [ ] Held targeting and downstream payouts.
- **Aura**. Editionless targets, seeded edition weights, Joker-only edition exclusions and held use.
  - [x] Guarded immediate use: Apply a seeded edition to one editionless card.
  - [ ] Held targeting and edition interactions.
- **Wraith**. Rare pool, zero cash, slot and unsupported roll guards, held and pack use.
  - [x] Guarded immediate use: Generate a supported Rare Joker and set cash to zero.
  - [ ] Unsupported Joker outcomes and editions.
- **Sigil**. Shared suit with exact seed, retained original suit and identity, hidden Stone bases and held use.
  - [x] Guarded immediate use: Convert hand suits to one seeded suit.
  - [ ] Unsupported targets and suit interactions.
- **Ouija**. Shared rank, cumulative capacity loss and bounds, retained identity and held use.
  - [x] Guarded immediate use: Convert hand ranks and reduce hand size.
  - [ ] Unsupported targets and capacity interactions.
- **Ectoplasm**. Editionless Joker pool, Negative capacity, cumulative hand penalty, sale and held use.
  - [x] Guarded immediate use: Apply Negative and increase the hand-size penalty.
  - [ ] Capacity limits, pricing, and Joker variants.
- **Immolate**. Seeded order and count, Glass and destruction callbacks, money and held use.
  - [x] Guarded immediate use: Destroy up to five seeded hand cards and pay $20.
  - [ ] Glass shatter and destruction callbacks.
- **Ankh**. Seeded copy target, copied state, edition rules, capacity and destruction order.
  - [x] Guarded immediate use: Copy a supported unedited Joker and destroy other non-Eternal Jokers.
  - [ ] Edition and removal variants and full-area cases.
- **Deja Vu**. Red Seal replacement, order with other repeats and held use.
  - [x] Guarded immediate use: Apply or replace Red Seal.
  - [ ] Held targeting and retrigger combinations.
- **Hex**. Seeded Polychrome target, selection eligibility, destruction order, and held use.
  - [x] Guarded immediate use: Apply Polychrome and destroy other non-Eternal Jokers.
  - [ ] Edited removals and unsupported lifecycles.
- **Trance**. Blue Seal replacement, final hand Planet, capacity and held use.
  - [x] Guarded immediate use: Apply or replace Blue Seal.
  - [ ] Held targeting and round-end Planet generation.
- **Medium**. Purple Seal replacement, discard ordering, Tarot capacity and held use.
  - [x] Guarded immediate use: Apply or replace Purple Seal.
  - [ ] Held targeting and discard Tarot generation.
- **Cryptid**. Two distinct physical copies, propagated modifiers, capacity, callbacks and held use.
  - [x] Guarded immediate use: Add two permanent copies of a supported card.
  - [ ] Unsupported sources and acquisition callbacks.
- **The Soul**. Legendary pool, uniqueness, pricing and capacity, unsupported outcomes, and acquisition sources.
  - [x] Guarded immediate use: Seeded Legendary acquisition, admitting unedited Triboulet.
  - [ ] Remaining Legendary outcomes and editions.
- **Black Hole**. All twelve hands, hidden-hand state, order versus other levels, and all use paths.
  - [x] Guarded immediate use: Level all twelve hands.
  - [ ] Audit remaining acquisition paths and interactions.
- [ ] Audit held-use parity across the Spectral pool. Wraith already has guarded held use.

## Planets and poker hands

For each Planet, verify the hand-to-center mapping, base values and per-level Chips and Mult, immediate and held use, repeated levels, acquisition, affordability, Observatory held/retrigger order, and restore. For each hand use a qualifying pattern and the nearest rejection. Check Stone scoring and applicable hand-detection Jokers or Boss restrictions, and test the first qualifying play for hidden hands and their later pool eligibility.

- **Pluto**. No higher hand qualifies. Include Stone-only play and scoring membership.
  - [x] Level High Card through supported Mega Celestial picks and held Planet use.
- **Mercury**. Exactly one pair for classification, with the pair distinct from non-scoring cards.
  - [x] Level Pair through supported Mega Celestial picks and held Planet use.
- **Uranus**. Two distinct pairs, including which cards score and rejecting a Full House.
  - [x] Level Two Pair through supported Mega Celestial picks and held Planet use.
- **Venus**. Three matching ranks, including extra non-scoring cards and higher hands.
  - [x] Level Three of a Kind through supported Mega Celestial picks and held Planet use.
- **Saturn**. Consecutive ranks, duplicates, Ace high and low, and Shortcut or Four Fingers.
  - [x] Level Straight through supported Mega Celestial picks and held Planet use.
- **Jupiter**. Suit membership, Wild and debuff, Smeared, and Four Fingers.
  - [x] Level Flush through supported Mega Celestial picks and held Planet use.
- **Earth**. Three plus two matching ranks, precedence, and scoring membership.
  - [x] Level Full House through supported Mega Celestial picks and held Planet use.
- **Mars**. Four matching ranks, excluding concealed Stone rank.
  - [x] Level Four of a Kind through supported Mega Celestial picks and held Planet use.
- **Neptune**. Straight and Flush composition, Royal Flush labeling, and Four Fingers.
  - [x] Level Straight Flush through supported Mega Celestial picks and held Planet use.
- **Planet X**. Five equal ranks, first hidden-hand unlock and exclusion when Flush Five qualifies.
  - [x] Level Five of a Kind through supported Mega Celestial picks and held Planet use.
- **Ceres**. Full House with shared suit, Wild and debuff, first unlock and pool publication.
  - [x] Level Flush House through supported Mega Celestial picks and held Planet use.
- **Eris**. Five equal ranks and shared suit, Wild and debuff, precedence and first unlock.
  - [x] Level Flush Five through supported Mega Celestial picks and held Planet use.
- [ ] Verify secret-hand unlocks, Observatory, and pack entry.
