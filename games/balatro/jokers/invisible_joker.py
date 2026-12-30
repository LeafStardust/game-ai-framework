from games.balatro.joker import Joker, JokerContext


class InvisibleJoker(Joker):

    def __init__(self):
        self.rounds = 0

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger != "ROUND_ENDED":
            return context

        self.rounds = min(2, self.rounds + 1)
        return context
