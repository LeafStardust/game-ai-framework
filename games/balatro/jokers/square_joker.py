from games.balatro.joker import Joker, JokerContext


class SquareJoker(Joker):

    def __init__(self):
        self.chips = 0

    def advance(self, cards):
        if not self.debuffed and len(cards) == 4:
            self.chips += 4

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger != "HAND_SCORED":
            return context

        if not context.data.get("square_advanced"):
            self.advance(context.cards)

        if context.score is not None:
            context.score.chips += self.chips

        return context