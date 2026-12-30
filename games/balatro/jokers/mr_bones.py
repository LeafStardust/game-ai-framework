from games.balatro.joker import Joker, JokerContext


class MrBonesJoker(Joker):

    @staticmethod
    def saves(score, requirement) -> bool:
        return requirement > 0 and score < requirement and score * 4 >= requirement

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger != "RUN_FAILED":
            return context

        score = context.data.get("score", 0)
        required_score = context.data.get("required_score", 0)

        if self.saves(score, required_score):
            context.data["prevented_loss"] = True

        return context