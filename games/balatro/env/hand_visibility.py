"""Visible hand pool in the observed Lua table order."""

from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.hand import PokerHand
from games.balatro.planets import SECRET_PLANET_UNLOCK_HANDS


def visible_targets(run: HeadlessRunState) -> tuple[str, ...]:
    order = run.joker_hand_order
    visible = run.public.visible_poker_hands
    names = {hand.value for hand in PokerHand}
    if (
        type(order) is not tuple or len(order) != len(names)
        or any(type(name) is not str for name in order) or set(order) != names
        or not isinstance(visible, (list, tuple))
        or any(type(name) is not str for name in visible)
        or len(set(visible)) != len(visible)
        or not names - set(SECRET_PLANET_UNLOCK_HANDS.values()) <= set(visible) <= names
    ):
        raise HeadlessTransitionError("invalid Lua hand order or visibility")
    return tuple(name for name in order if name in visible)
