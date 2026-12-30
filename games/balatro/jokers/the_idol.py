from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.hand_rules import card_matches_suit
from games.balatro.joker import Joker, JokerContext


def idol_target_is_exact(target: object) -> bool:
    return (
        type(target) is tuple and len(target) == 2
        and type(target[0]) is str and target[0] in HandEvaluator.RANK_ORDER
        and type(target[1]) is str and target[1] in ("Hearts", "Diamonds", "Clubs", "Spades")
    )


class TheIdolJoker(Joker):

    def __init__(
        self,
        rank: str,
        suit: str
    ):
        self.rank = rank
        self.suit = suit

    def apply(self, context: JokerContext) -> JokerContext:
        if context.score is None:
            return context

        rules = context.data.get("hand_rules", {})
        scoring_cards = context.data.get("scoring_cards", context.cards)
        matches = sum(
            not bool(getattr(card, "is_stone", False))
            and getattr(card, "enhancement", None) != "Stone"
            and str(getattr(card, "rank", "")) == self.rank
            and card_matches_suit(card, self.suit, rules)
            for card in scoring_cards
        )
        context.score.x_mult *= 2 ** matches
        return context
