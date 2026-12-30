import math

from games.balatro.events import BalatroEventType
from games.balatro.joker import Joker, JokerContext


class HologramJoker(Joker):

    def __init__(self):
        self.x_mult = 1.0

    def has_exact_growth(self) -> bool:
        value = getattr(self, "x_mult", None)
        return (
            type(value) is float and value >= 1.0
            and value % 0.25 == 0.0 and math.ulp(value) <= 0.25
        )

    def apply(self, context: JokerContext) -> JokerContext:

        if (
            context.event is not None
            and context.event.type == BalatroEventType.CARDS_ADDED
        ):
            self.x_mult += 0.25 * len(
                context.event.cards or []
            )

        if context.score is not None:
            context.score.x_mult *= self.x_mult

        return context