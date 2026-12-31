"""To Do List uses the run's Lua table order, independent of display order."""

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
        raise HeadlessTransitionError("invalid To Do List hand order or visibility")
    return tuple(name for name in order if name in visible)


def validate_offers(run: HeadlessRunState) -> None:
    targets = visible_targets(run) if run.joker_hand_order is not None else ()
    from games.balatro.jokers.to_do_list import ToDoListJoker

    for joker in run.public.jokers:
        if type(joker) is ToDoListJoker and (
            not isinstance(joker.target_hand, PokerHand) or joker.target_hand.value not in targets
        ):
            raise HeadlessTransitionError("invalid owned To Do List target")
    for offer in (*run.public.shop_jokers, *run.pack_choices):
        if getattr(offer, "center_key", None) != "j_todo_list":
            continue
        target = getattr(offer, "target_hand", None)
        if (targets and target not in targets) or (not targets and target is not None):
            raise HeadlessTransitionError("To Do List offer lacks exact visible target authority")


def draw_target(run: HeadlessRunState, previous: str | None = None) -> str:
    targets = visible_targets(run)
    if previous is not None:
        if type(previous) is not str or previous not in targets:
            raise HeadlessTransitionError("invalid previous To Do List target")
        targets = tuple(name for name in targets if name != previous)
    return targets[run.rng.pseudorandom_element_index(len(targets), "to_do")]
