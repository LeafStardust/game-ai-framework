import math

from games.balatro.joker import Joker, JokerContext


class ConstellationJoker(Joker):

    def __init__(self):
        self.x_mult = 1.0

    def on_planet_used(self) -> None:
        if not getattr(self, "debuffed", False):
            self.x_mult += 0.1

    def has_exact_growth(self) -> bool:
        """Recognize repeated Lua additions, including their binary rounding."""
        value = self.x_mult
        if type(value) is not float or not 1.0 <= value or math.ulp(value) > 0.1:
            return False
        current = 1.0
        # Within each power-of-two interval the rounded step is constant.
        # Jump to the last in-range step, then add normally across the boundary.
        while current < value:
            limit = 2.0 ** math.frexp(current)[1]
            step = (current + 0.1) - current
            last = min(value, math.nextafter(limit, current))
            current += ((last - current) // step) * step
            if current != value:
                current += 0.1
        return current == value

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger == "PLANET_USED":
            self.on_planet_used()
            return context

        if context.score is not None and not getattr(self, "debuffed", False):
            context.score.x_mult *= self.x_mult

        return context