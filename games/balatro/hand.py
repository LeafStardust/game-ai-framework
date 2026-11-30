from enum import Enum


class PokerHand(Enum):
    """
    Poker hand categories.
    """

    HIGH_CARD = "HIGH_CARD"
    PAIR = "PAIR"
    TWO_PAIR = "TWO_PAIR"
    THREE_OF_A_KIND = "THREE_OF_A_KIND"
    STRAIGHT = "STRAIGHT"
    FLUSH = "FLUSH"
    FULL_HOUSE = "FULL_HOUSE"
    FOUR_OF_A_KIND = "FOUR_OF_A_KIND"
    STRAIGHT_FLUSH = "STRAIGHT_FLUSH"
    FIVE_OF_A_KIND = "FIVE_OF_A_KIND"
    FLUSH_HOUSE = "FLUSH_HOUSE"
    FLUSH_FIVE = "FLUSH_FIVE"


def increase_hand_level(state, hand: str, levels: int = 1) -> None:
    """Apply a level increase to the canonical hand-level table."""
    state.hand_levels[hand] += levels
