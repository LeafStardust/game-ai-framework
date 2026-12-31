from games.balatro.joker import Joker, JokerContext


class JokerStencil(Joker):

    @staticmethod
    def multiplier(state):
        slots = max(0, int(getattr(state, "joker_slots", 5) or 0))
        non_stencil_jokers = sum(
            type(joker).__name__ != "JokerStencil"
            for joker in (getattr(state, "jokers", []) or [])
        )
        return max(slots - non_stencil_jokers, 1)

    def apply(self, context: JokerContext) -> JokerContext:
        if context.score is None:
            return context

        multiplier = context.data.get("stencil_multiplier")
        if multiplier is None:
            multiplier = self.multiplier(context.state)
        context.score.x_mult *= multiplier

        return context
