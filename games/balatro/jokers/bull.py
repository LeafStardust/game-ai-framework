from games.balatro.joker import Joker, JokerContext


class BullJoker(Joker):

    def apply(self, context: JokerContext) -> JokerContext:
        if context.score is None:
            return context

        balance = int(getattr(context.state, "money", 0) or 0)
        # Scored cards reserve their payouts in vanilla?s dollar buffer before Joker scoring.
        balance += context.score.scored_card_dollars
        context.score.chips += max(0, balance) * 2

        return context
