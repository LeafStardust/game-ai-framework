from games.balatro.boss_trigger import matador_boss_hand_triggered
from games.balatro.joker import Joker, JokerContext


class MatadorJoker(Joker):

    REWARD = 8

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger not in ("HAND_SCORED", "HAND_REJECTED"):
            return context

        if "matador_triggered" in context.data:
            if context.data["matador_triggered"] is not True:
                return context
            if context.score is not None:
                # Reserve at this Joker's position so only later economy
                # Jokers see the reward. The headless scorer settles it once.
                context.score.scored_card_dollars += self.REWARD
                return context
        else:
            result = matador_boss_hand_triggered(
                context.state, context.poker_hand, context.cards,
                scoring_cards=context.data.get("pre_score_scoring_cards"),
            )
            if not result.resolvable or not result.triggered:
                return context

        if context.state is not None:
            context.state.money = (
                int(getattr(context.state, "money", 0) or 0)
                + self.REWARD
            )
        context.data["money"] = (
            int(context.data.get("money", 0) or 0)
            + self.REWARD
        )
        return context
