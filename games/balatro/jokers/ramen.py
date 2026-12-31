from games.balatro.events import BalatroEventType
from games.balatro.joker import Joker, JokerContext


def _active_values():
    # Card:calculate_joker subtracts once per discarded card. Subtracting
    # count * 0.01 in one operation can change the floor of a later score.
    value = 2.0
    while value > 1.0:
        yield value
        value -= 0.01


class RamenJoker(Joker):
    ACTIVE_VALUES = frozenset(_active_values())

    def __init__(self):
        self.x_mult = 2.0

    def apply(self, context: JokerContext) -> JokerContext:
        if context.event is not None and context.event.type == BalatroEventType.CARDS_DISCARDED:
            for _ in context.event.cards or ():
                self.x_mult -= 0.01
                if self.x_mult <= 1.0:
                    self.x_mult = 1.0
                    break
        if context.score is not None:
            context.score.x_mult *= self.x_mult
        return context
