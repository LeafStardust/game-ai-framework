from games.balatro.joker import Joker, JokerContext


class ObeliskJoker(Joker):

    INCREMENT = 0.2

    def __init__(self):
        self.x_mult = 1.0

    def has_exact_growth(self, max_plays: int) -> bool:
        value = getattr(self, "x_mult", None)
        if type(value) is not float or not 1.0 <= value <= 1 + max_plays:
            return False
        steps = round((value - 1.0) / self.INCREMENT)
        if steps > max_plays:
            return False
        # Adding 0.2 repeatedly can differ from multiplying by the count.
        expected = 1.0
        for _ in range(steps):
            expected += self.INCREMENT
        return value == expected

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger == "BEFORE_SCORE":
            self._advance(context.data["obelisk_resets"])
            return context
        if context.score is None:
            return context

        if "obelisk_resets" in context.data:
            # Headless Play advanced the physical Joker before any copies.
            context.score.x_mult *= self.x_mult
            return context

        most_played_hands = context.data.get("most_played_hands")
        if most_played_hands is None:
            most_played_hand = context.data.get("most_played_hand")
            most_played_hands = (
                {most_played_hand}
                if most_played_hand is not None
                else set()
            )

        self._advance(context.poker_hand in most_played_hands)
        context.score.x_mult *= self.x_mult
        return context

    def _advance(self, reset: bool) -> None:
        self.x_mult = 1.0 if reset else self.x_mult + self.INCREMENT
