"""Retain Ancient Joker's suit even when no copy is owned."""

from games.balatro.env.transition import HeadlessRunState
from games.balatro.jokers.ancient_joker import AncientJoker


def reset_ancient_round_suit(run: HeadlessRunState) -> None:
    """Use reset_ancient_card's ordered suit pool, independent of the deck."""
    suits = [suit for suit in ("Spades", "Hearts", "Clubs", "Diamonds") if suit != run.ancient_suit]
    index = run.rng.pseudorandom_element_index(len(suits), f"anc{run.public.ante}")
    run.ancient_suit = suits[index]
    for joker in run.public.jokers:
        if type(joker) is AncientJoker:
            joker.suit = run.ancient_suit
