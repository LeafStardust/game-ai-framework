from games.balatro.joker import Joker, JokerContext


class MarbleJoker(Joker):
    """Request a permanent Stone. The deal owner draws its hidden base card."""

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger == "BLIND_SELECTED":
            context.data["marble_stones"] = context.data.get("marble_stones", 0) + 1
        return context
