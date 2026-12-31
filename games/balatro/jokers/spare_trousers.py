from games.balatro.hand import PokerHand
from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.joker import Joker, JokerContext


class SpareTrousersJoker(Joker):

    def __init__(self):
        self.mult = 0

    def advance(self, cards, rules) -> None:
        # Two distinct pairs also occur in Full House and Flush House.
        if not self.debuffed and HandEvaluator().contains(cards, PokerHand.TWO_PAIR, rules=rules):
            self.mult += 2

    def apply(self, context: JokerContext) -> JokerContext:
        if self.debuffed or context.trigger != "HAND_SCORED":
            return context

        if not context.data.get("trousers_advanced"):
            self.advance(context.cards, context.data.get("hand_rules", {}))

        if context.score is not None:
            context.score.mult += self.mult

        return context