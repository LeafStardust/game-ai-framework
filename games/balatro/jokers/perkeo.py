from games.balatro.joker import Joker, JokerContext


class PerkeoJoker(Joker):
    """Select at shop exit, after any earlier Perkeo copies entered inventory."""

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger == "END_SHOP" and context.state.consumables:
            cards = context.state.consumables
            index = context.data["rng"].pseudorandom_element_index(len(cards), "perkeo")
            context.data["create_negative_copy"] = cards[index]
        return context
