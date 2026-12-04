"""Apply the owned callbacks to a complete discard before moving the cards."""

from games.balatro.card import BalatroCard
from games.balatro.env.shop_consumable_generation_state import generate_held_tarot
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.events import BalatroEvent, BalatroEventType
from games.balatro.hand_rules import hand_rules_for_state
from games.balatro.joker import JokerContext
from games.balatro.jokers.castle import CastleJoker
from games.balatro.jokers.faceless_joker import FacelessJoker
from games.balatro.jokers.green_joker import GreenJoker
from games.balatro.jokers.mail_in_rebate import MailInRebateJoker


def apply_discard_callbacks(run: HeadlessRunState, cards: list[BalatroCard]) -> HeadlessRunState:
    """Resolve immediate discard callbacks and then their queued Tarot creation."""
    state = run.public
    purple = sum(card.seal == "Purple" and not card.debuffed for card in cards)
    reserved = 0
    if purple:
        if type(state.consumable_slots) is not int or state.consumable_slots < 0:
            raise HeadlessTransitionError("Purple Seal requires exact consumable capacity")
        reserved = min(purple, max(0, state.consumable_slots - len(state.consumables)))

    jokers = [
        joker for joker in run.public.jokers
        if type(joker) in (CastleJoker, FacelessJoker, GreenJoker, MailInRebateJoker)
    ]
    if jokers and cards:
        context = JokerContext(
            state=state,
            cards=cards,
            trigger="DISCARD",
            event=BalatroEvent(BalatroEventType.CARDS_DISCARDED, cards),
            data={"hand_rules": hand_rules_for_state(state)},
        )
        for joker in jokers:
            joker.apply(context)
    for _ in range(reserved):
        run = generate_held_tarot(run, key_append="8ba")
    return run
