from games.balatro.joker import Joker, JokerContext


class ShowmanJoker(Joker):

    def apply(self, context: JokerContext) -> JokerContext:
        context.data["allow_duplicates"] = True

        return context

def showman_active(run) -> bool:
    return any(
        type(joker) is ShowmanJoker and not getattr(joker, "debuffed", False)
        for joker in run.public.jokers
    )
