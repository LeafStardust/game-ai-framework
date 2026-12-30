"""Own The Idol's hidden round target until an acquired Joker exposes it."""

from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.jokers.the_idol import TheIdolJoker, idol_target_is_exact


def reset_idol_target(run: HeadlessRunState) -> None:
    """Use creation order, preserving each non-Stone card's individual weight."""
    choices = [
        (card.rank, card.suit) for card in run.require_playing_card_order()
        if not card.is_stone
    ]
    if any(not idol_target_is_exact(choice) for choice in choices):
        raise HeadlessTransitionError("The Idol requires exact permanent ranks and suits")
    target = ("A", "Spades")
    if choices:
        target = choices[run.rng.pseudorandom_element_index(len(choices), f"idol{run.public.ante}")]
    run.idol_target = target
    for joker in run.public.jokers:
        if type(joker) is TheIdolJoker:
            joker.rank, joker.suit = target
