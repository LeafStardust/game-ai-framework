"""Shared sale callbacks and proceeds for physical inventory cards."""

from games.balatro.env.transition import HeadlessTransitionError
from games.balatro.events import BalatroEvent, BalatroEventType
from games.balatro.joker import JokerContext
from games.balatro.jokers.campfire import CampfireJoker


def require_sale_callbacks(state, *, joker_index: int | None = None) -> None:
    if any(
        type(other) is CampfireJoker
        and index != joker_index
        and (
            type(other.debuffed) is not bool
            or type(other.x_mult) not in (int, float)
            or other.x_mult < 1
            or other.x_mult % 0.25 != 0
        )
        for index, other in enumerate(state.jokers)
    ):
        raise HeadlessTransitionError("Card sale requires exact retained Campfire state")


def settle_card_sale(state, sell_cost: int) -> None:
    for joker in state.jokers:
        if type(joker) is CampfireJoker:
            joker.apply(
                JokerContext(
                    state=state,
                    event=BalatroEvent(BalatroEventType.CARD_SOLD),
                )
            )
    state.money += sell_cost
