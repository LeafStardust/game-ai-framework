"""Resolve discard callbacks and move the selected physical cards."""

from games.balatro.card import BalatroCard
from games.balatro.env.shop_consumable_generation_state import generate_held_tarot
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.events import BalatroEvent, BalatroEventType
from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.hand_rules import hand_rules_for_state
from games.balatro.joker import JokerContext
from games.balatro.jokers.burnt_joker import BurntJoker
from games.balatro.jokers.castle import CastleJoker
from games.balatro.jokers.faceless_joker import FacelessJoker
from games.balatro.jokers.yorick import YorickJoker
from games.balatro.jokers.trading_card import TradingCardJoker
from games.balatro.jokers.ramen import RamenJoker
from games.balatro.jokers.hit_the_road import HitTheRoadJoker
from games.balatro.jokers.green_joker import GreenJoker
from games.balatro.jokers.mail_in_rebate import MailInRebateJoker


def resolve_discard_cards(
    run: HeadlessRunState, cards: list[BalatroCard], *, hook: bool = False,
) -> HeadlessRunState:
    """Resolve seal and Joker triggers, move or destroy cards, then create Tarots."""
    state = run.public
    if cards and not hook and state.discards_used == 0:
        burnt = [joker for joker in state.jokers if type(joker) is BurntJoker and not joker.debuffed]
        if burnt:
            hand = HandEvaluator().evaluate(cards, hand_rules_for_state(state)).value
            level = state.hand_levels.get(hand)
            if type(level) is not int or level < 1:
                raise HeadlessTransitionError("Burnt Joker requires an exact discarded hand level")
            context = JokerContext(
                state=state, cards=cards, trigger="PRE_DISCARD",
                event=BalatroEvent(BalatroEventType.CARDS_DISCARDED, cards),
                data={"first_discard": True, "discarded_hand": hand},
            )
            for joker in burnt:
                joker.apply(context)
            for target in context.data["level_up_hands"]:
                state.hand_levels[target] += 1

    purple = sum(card.seal == "Purple" and not card.debuffed for card in cards)
    reserved = 0
    if purple:
        if type(state.consumable_slots) is not int or state.consumable_slots < 0:
            raise HeadlessTransitionError("Purple Seal requires exact consumable capacity")
        reserved = min(purple, max(0, state.consumable_slots - len(state.consumables)))

    jokers = [
        joker for joker in run.public.jokers
        if type(joker) in (
            CastleJoker, FacelessJoker, GreenJoker, HitTheRoadJoker, MailInRebateJoker,
            RamenJoker, TradingCardJoker, YorickJoker,
        )
        and not joker.debuffed
    ]
    removed = []
    if jokers and cards:
        if any(type(joker) is YorickJoker and not joker.has_exact_growth() for joker in jokers):
            raise HeadlessTransitionError("Yorick requires exact discard progress")
        if any(type(joker) is TradingCardJoker for joker in jokers) and (
            type(state.discards_used) is not int or state.discards_used < 0
            or type(state.money) is not int
        ):
            raise HeadlessTransitionError("Trading Card requires exact money and discard count")
        context = JokerContext(
            state=state,
            cards=cards,
            trigger="DISCARD",
            event=BalatroEvent(BalatroEventType.CARDS_DISCARDED, cards),
            data={
                "hand_rules": hand_rules_for_state(state),
                "first_discard": state.discards_used == 0,
                "destroyed_cards": removed,
            },
        )
        for joker in jokers:
            joker.apply(context)
    if removed:
        # Multiple Trading Cards each pay, but vanilla marks one card for
        # removal. All discard callbacks see it before it leaves the hand.
        from games.balatro.env.card_removal import remove_retained_hand_cards

        if len(cards) != 1 or any(card is not cards[0] for card in removed):
            raise HeadlessTransitionError("unsupported discard removal")
        remove_retained_hand_cards(
            run, cards, spectral=False, hook=hook,
            track_original_removals=run.has_bounded_base_copy_order(run.require_playing_card_order()),
        )
    else:
        selected_ids = {id(card) for card in cards}
        state.hand = [card for card in state.hand if id(card) not in selected_ids]
        run.discard_pile.extend(cards)
        state.discard_pile.extend(cards)

    if jokers and cards:
        expired = [
            i for i, joker in enumerate(state.jokers)
            if type(joker) is RamenJoker and not joker.debuffed and joker.x_mult == 1.0
        ]
        if expired:
            from games.balatro.env.joker_removal import destroy_inventory_only_joker_exact

            for index in reversed(expired):
                run = destroy_inventory_only_joker_exact(run, index)
    for _ in range(reserved):
        run = generate_held_tarot(run, key_append="8ba")
    return run
