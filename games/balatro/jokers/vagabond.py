from games.balatro.joker import Joker, JokerContext


class VagabondJoker(Joker):

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger != "HAND_SCORED":
            return context

        money = context.data.get(
            "money_at_hand_play",
            getattr(context.state, "money", 0),
        )
        if int(money or 0) > 4:
            return context

        # Live projection uses the category. Headless play also needs the RNG stream.
        reward = context.data.get("vagabond_reward", "Tarot")
        context.data.setdefault("created_consumables", []).append(reward)
        return context
