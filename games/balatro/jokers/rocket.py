from games.balatro.joker import Joker, JokerContext


class RocketJoker(Joker):

    def __init__(self):
        self.dollars = 1
        self.increase = 2

    def has_valid_payout(self) -> bool:
        return (
            type(self.dollars) is int and self.dollars >= 1 and self.dollars % 2 == 1
            and type(self.increase) is int and self.increase == 2
        )

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger != "ROUND_ENDED":
            return context

        if context.data.get("boss_blind") is True:
            self.dollars += self.increase
        context.data["money"] = context.data.get("money", 0) + self.dollars

        return context
