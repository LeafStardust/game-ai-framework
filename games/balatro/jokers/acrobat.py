from games.balatro.joker import Joker, JokerContext


class AcrobatJoker(Joker):

    def apply(self, context: JokerContext) -> JokerContext:
        if context.score is None:
            return context

        # Projections see the pre-play counter. A committed play supplies its
        # post-spend status in the same context used for final-hand callbacks.
        if context.data.get("final_hand", getattr(context.state, "hands_remaining", None) == 1):
            context.score.x_mult *= 3

        return context
