from games.balatro.joker import Joker, JokerContext


class CreditCardJoker(Joker):

    ALLOWANCE = 20

    def apply(self, context: JokerContext) -> JokerContext:
        context.data["max_debt"] = context.data.get("max_debt", 0) - self.ALLOWANCE

        return context